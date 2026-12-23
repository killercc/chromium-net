"""Export a relocatable C++ driver and static archive from the example's link."""

from pathlib import Path
import json
import shlex
import subprocess

TARGET = "net_example"
LLVM = "third_party/llvm-build/Release+Asserts/bin"


def relocate(arg):
    """The compile database uses paths relative to out/Release."""
    if arg.startswith("-Igen"):
        return "-I@ROOT@/out/Release/" + arg[2:]
    if arg.endswith("../.."):
        return arg[:-5] + "@ROOT@"
    if "../../" in arg:
        return arg.replace("../../", "@ROOT@/")
    if arg.startswith("/") or "../" in arg:
        raise ValueError(f"Unexpected local path: {arg}")
    return arg


def compile_flags(command):
    # Chromium's internal lint plugins use checkout-specific policy files.
    # Preserve the allocator, standard library, sanitizer and ABI options.
    inputs = iter(command[1:])
    flags = []
    for arg in inputs:
        if arg in ("-MF", "-c", "-o"):
            next(inputs)
        elif arg.startswith(("-MMD", "-fmodule-name=", "-fcrash-diagnostics-dir=",
                             "--warning-suppression-mappings=")):
            continue
        elif arg == "-Xclang":
            value = next(inputs)
            if value == "-add-plugin" or value.startswith("-plugin-arg-"):
                if next(inputs) != "-Xclang":
                    raise ValueError("Unknown plugin argument format")
                next(inputs)
            else:
                flags.extend([arg, relocate(value)])
        elif arg.startswith("-I"):
            # Do not apply Chromium's in-tree diagnostics to SDK headers.
            flags.append("-isystem" + relocate(arg)[2:])
        else:
            flags.append(relocate(arg))
    return flags


def commands(ninja, out):
    entries = json.loads(subprocess.check_output([ninja, "-t", "compdb", "-x"], cwd=out))
    compile_entry, = [e for e in entries if e["file"].endswith("/net_sdk/net_example.cc")]
    link_entry, = [e for e in entries if e["output"].removeprefix("./") == TARGET]
    cc = shlex.split(compile_entry["command"])
    link = shlex.split(link_entry["command"])
    link = link[link.index("--") + 1:]
    if cc[0] != link[0] or not cc[0].endswith("/clang++"):
        raise ValueError("Unexpected Chromium toolchain")
    return cc, link


def link_inputs(command, out):
    flags, objects = [], []
    tokens = iter(command[1:])
    for arg in tokens:
        if arg == "-o":
            next(tokens)
            continue
        if arg.startswith("@"):
            rsp = (out / arg[1:]).read_text()
            objects.extend(shlex.split(rsp))
        elif arg.endswith((".rlib", ".a", ".o")) and not arg.startswith("../../"):
            objects.append(arg)
        else:
            flags.append(relocate(arg))
    main, = [f for f in objects if f.endswith("/net_example.o")]
    objects.remove(main)
    if not objects or any(not p.endswith((".o", ".a", ".rlib")) for p in objects):
        raise ValueError("Unexpected linker inputs")
    start = flags.index("-Wl,--start-group")
    flags[start + 1:start + 1] = ["-Wl,--whole-archive", "@ROOT@/lib/libchromium_net.a",
                                 "-Wl,--no-whole-archive"]
    return flags, objects


def make_library(src, dest):
    out = src / "out/Release"
    cc, ld = commands(src / "third_party/ninja/ninja", out)
    flags, objects = link_inputs(ld, out)
    lib = dest / "lib"
    lib.mkdir(parents=True)
    ar = src / LLVM / "llvm-ar"
    archive = lib / "libchromium_net.a"
    # L flattens input archives, including the thin archives produced by GN.
    # q keeps members with colliding basenames from different directories.
    subprocess.run([ar, "qcL", archive, *objects], cwd=out, check=True)
    members = subprocess.check_output([ar, "t", archive], text=True).splitlines()
    metadata = [f for f in members if f.endswith((".rmeta", ".rmeta-link"))]
    if metadata:
        subprocess.run([ar, "d", archive, *metadata], check=True)
    subprocess.run([ar, "s", archive], check=True)
    names = subprocess.check_output([ar, "t", archive], text=True).splitlines()
    invalid = [m for m in names if not m.endswith(".o") or Path(m).name == "net_example.o"]
    if invalid:
        raise ValueError(f"Unexpected archive members: {sorted(set(invalid))[:8]}")
    config = {"compiler": relocate(cc[0]), "compile": compile_flags(cc), "link": flags}
    (lib / "net-flags.json").write_text(json.dumps(config, indent=2) + "\n")
    print(f"Static library: {len(names)} objects ({archive.stat().st_size:,} bytes)")
