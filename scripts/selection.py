"""Select files for the Linux Net distribution using the actual GN/Ninja graph."""

from pathlib import Path
import os
import re
import subprocess
import sys

from sdk import LLVM

TARGET = "net/tools/net_sdk:net_example"
INCLUDE_TREES = ("third_party/libc++/src/include/", "third_party/libc++abi/src/include/",
                 "buildtools/third_party/libc++/")
HEADER_EXTENSIONS = (".h", ".hh", ".hpp", ".inc", ".inl", ".def", ".ipp", ".tcc")
CORE = ("base/", "net/", "crypto/", "url/", "components/")
SCRIPT_EXTENSIONS = (".py", ".pyl", ".gni", ".gn", ".tmpl", ".jinja", ".jinja2")
VENDOR = "third_party/rust/chromium_crates_io/vendor/"
BIN_DIRS = (LLVM + "/", "third_party/rust-toolchain/bin/")
BIN_PATH = re.compile(r"(?:" + "|".join(map(re.escape, BIN_DIRS)) + r")[a-zA-Z0-9.+_-]+")
SDK_TOOLS = {f"{LLVM}/{tool}" for tool in ("clang", "clang++", "llvm-objcopy", "llvm-strip")}
SKIP = {".git", "__pycache__", ".cipd", ".svn", ".cache"}


def graph(src, recipe):
    out = src / "out/Release"
    ninja = src / "third_party/ninja/ninja"
    gn = [sys.executable, recipe / "chromium/gn.py"]
    build_files = subprocess.check_output(
        [*gn, "desc", "out/Release", "//" + TARGET, "deps", "--all", "--as=buildfile"],
        cwd=src, text=True)
    files = {str(Path(s).relative_to(src)) for s in build_files.splitlines()
             if s.endswith("BUILD.gn") and Path(s).is_relative_to(src)}
    files.update(s[6:] for s in (out / "build.ninja.d").read_text().split()
                 if s.startswith("../../"))
    for args in (["inputs", TARGET], ["deps"]):
        lines = subprocess.check_output([ninja, "-t", *args], cwd=out, text=True)
        for raw in lines.splitlines():
            name = raw.strip()
            if name.startswith("../../"):
                files.add(os.path.normpath(name[6:]))
    # Ninja does not always list the compiler itself as a declared input.
    # Collect executable paths from the commands, including tools passed to
    # wrappers. Stream the output so repeated C++ flags do not fill memory.
    with subprocess.Popen([ninja, "-t", "commands", TARGET], cwd=out,
                          stdout=subprocess.PIPE, text=True) as commands:
        for line in commands.stdout:
            files.update(BIN_PATH.findall(line))
            if "-fuse-ld=lld" in line:
                files.add(f"{LLVM}/ld.lld")
        if commands.wait():
            raise RuntimeError("Cannot read Ninja tool invocations")
    files.update(SDK_TOOLS)
    for name in list(files):
        if name.startswith(BIN_DIRS) and (src / name).is_symlink():
            files.add(str((src / name).resolve().relative_to(src)))
    return files


def walk(src):
    for folder, dirs, names in os.walk(src):
        base = Path(folder).relative_to(src)
        for name in list(dirs):
            if name in SKIP or (base == Path(".") and name == "out"):
                dirs.remove(name)
            elif (src / base / name).is_symlink():
                dirs.remove(name)
                names.append(name)
        for name in sorted(names):
            if not name.endswith((".pyc", ".tar.xz", ".tar.gz", ".log")):
                yield str(base / name)


def tooling(path):
    """The C++ compiler is shared by SDK and source consumers."""
    if path.startswith(("build/linux/debian_bullseye_amd64-sysroot/",
                        "buildtools/third_party/mold/", "third_party/ninja/")):
        return "clang"
    if path in SDK_TOOLS:
        return "clang"
    if path.startswith("third_party/llvm-build/Release+Asserts/lib/clang/"):
        return "clang"
    if path.startswith(("third_party/llvm-build/", "third_party/llvm-libclang/",
                        "third_party/rust-toolchain/", "third_party/cpython3/",
                        "buildtools/linux64/")):
        return "tools"
    return None


def choose(src, recipe):
    used = graph(src, recipe)
    print(f"GN and Ninja reference {len(used):,} source paths")
    crates = {p[len(VENDOR):].split('/')[0] for p in used if p.startswith(VENDOR)}
    result = {k: set() for k in ("source", "sdk", "clang", "tools")}
    for path in walk(src):
        if path not in used:
            if path.startswith(BIN_DIRS) and path not in SDK_TOOLS:
                continue
            if path.startswith("net/tools/") and not path.startswith("net/tools/net_sdk/"):
                continue
        # Host build scripts use Rust's prebuilt standard library before GN
        # builds Chromium's own. Its .rlib files need their matching metadata.
        if path.startswith("third_party/rust-toolchain/lib/rustlib/") and path not in used:
            if "/rustc-src/" in path:
                continue
            if path.endswith(".rmeta") and not (src / path).with_suffix(".rlib").is_file():
                continue
        tool = tooling(path)
        if tool:
            result[tool].add(path)
            continue
        name = path.rsplit('/', 1)[-1]
        notice = name.startswith(("LICENSE", "NOTICE", "COPYING", "README.chromium",
                                  "AUTHORS", "PATENTS", "COPYRIGHT"))
        include = path.startswith(INCLUDE_TREES)
        header = path.endswith(HEADER_EXTENSIONS)
        test = any(part in ("test", "tests", "unittests", "fuzzing", "examples", "benchmarks")
                   for part in path.split('/'))
        if path.startswith(VENDOR):
            keep = path[len(VENDOR):].split('/')[0] in crates and not test
        elif path.startswith(CORE):
            keep = (header and not test) or path.endswith(SCRIPT_EXTENSIONS)
        else:
            keep = (not path.startswith("third_party/") or include or
                    (header and not test) or path.endswith(SCRIPT_EXTENSIONS))
        if not (path in used or keep or notice):
            continue
        result["source"].add(path)
        if include or (header and not path.startswith(("tools/", "third_party/rust/"))):
            result["sdk"].add(path)

    for item in (src / "out/Release/gen").rglob("*"):
        if item.is_file() and item.name.endswith(HEADER_EXTENSIONS):
            result["sdk"].add(str(item.relative_to(src)))
    for name, paths in result.items():
        print(f"{name}: {len(paths):,} files")
    return result
