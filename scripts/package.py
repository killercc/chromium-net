#!/usr/bin/env python3
"""Package the pinned Linux build into relocatable, independently usable parts."""

import argparse
import filecmp
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from sdk import make_library
from selection import choose

RECIPE = Path(__file__).resolve().parents[1]
PARTS = ("source", "sdk", "clang", "tools")


def copy_tree(src, paths, dest):
    # Toolchains can contain identical copies of large executables. GNU tar
    # records a hard link instead of compressing the same bytes twice.
    binaries = {}
    for path in sorted(paths):
        source, target = src / path, dest / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_symlink():
            link = os.readlink(source)
            if os.path.isabs(link) or not (source.parent / link).resolve().is_relative_to(src):
                raise ValueError(f"Non-relocatable link: {path}")
            target.symlink_to(link)
        else:
            info = source.stat()
            if info.st_size >= 1024 * 1024:
                previous = binaries.setdefault((info.st_size, info.st_mode), source)
                if previous != source and filecmp.cmp(source, previous, shallow=False):
                    source = previous
            os.link(source, target)


def prepare(src, dest, files, name):
    copy_tree(src, files, dest)
    if name == "sdk":
        make_library(src, dest)
        (dest / "bin").mkdir()
        shutil.copy2(RECIPE / "scripts/net-cxx", dest / "bin/net-cxx")
        (dest / "example").mkdir()
        shutil.copy2(RECIPE / "example/net_example.cc", dest / "example/net_example.cc")
        shutil.copy2(src / "LICENSE", dest)
    if name == "source":
        (dest / "chromium").mkdir()
        for item in ("args.gn", "gn.py", "build-net.sh", "source.sha256", "linux-trust-store.patch"):
            shutil.copy2(RECIPE / "chromium" / item, dest / "chromium")
    if name in ("sdk", "source"):
        shutil.copy2(src / "out/Release/THIRD_PARTY_NOTICES.txt", dest)
        for item in ("README.md", "README.zh-CN.md"):
            shutil.copy2(RECIPE / item, dest)
    if name in ("clang", "tools"):
        # LLVM's license covers the bundled compilers, tools and runtimes.
        shutil.copy2(src / "third_party/llvm-libc/src/LICENSE.TXT", dest / f"LICENSE-LLVM-{name}")


def archive(root, output):
    subprocess.run(
        ["tar", "--sort=name", "--mtime=@1735689600", "--owner=0", "--group=0", "--numeric-owner",
         "-cJf", output, "-C", root, "."],
        env={**os.environ, "XZ_OPT": "-T4 -3"}, check=True)
    print(output.name, output.stat().st_size, "bytes", flush=True)


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", help="release tag, e.g. 159.0.8154.112-r1")
    parser.add_argument("--src", type=Path, help="prepared source directory")
    parser.add_argument("--stage", type=Path, help="stage uncompressed packages for inspection")
    args = parser.parse_args()
    digest, upstream = (RECIPE / "chromium/source.sha256").read_text().split()
    version = upstream.removeprefix("chromium-").removesuffix(".tar.xz")
    if args.tag and not re.fullmatch(rf"{re.escape(version)}-r[1-9][0-9]*", args.tag):
        parser.error(f"Use a tag such as {version}-r1 for this Chromium release")
    src = (args.src or Path((RECIPE / ".work/source-path").read_text().strip())).resolve()
    if not (src / "out/Release/net_example.rsp").is_file():
        parser.error("Run ./build.sh first to capture the link inputs")
    parts = choose(src, RECIPE)
    output = RECIPE / "dist"
    output.mkdir(exist_ok=True)
    manifest = {}
    for name in PARTS:
        if args.stage:
            prepare(src, args.stage / name, parts[name], name)
            continue
        path = output / f"chromium-net-{name}-linux-x64.tar.xz"
        with tempfile.TemporaryDirectory(dir=output) as tmp:
            prepare(src, Path(tmp), parts[name], name)
            archive(Path(tmp), path)
        manifest[name] = {"name": path.name, "size": path.stat().st_size, "sha256": sha256(path)}
    if not args.stage:
        metadata = {"version": version, "source_sha256": digest, "packages": manifest}
        if args.tag:
            metadata["tag"] = args.tag
        (output / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n")
        shutil.copy2(src / "out/Release/THIRD_PARTY_NOTICES.txt", output)
        paths = [output / p["name"] for p in manifest.values()]
        paths.extend([output / "manifest.json", output / "THIRD_PARTY_NOTICES.txt"])
        (output / "SHA256SUMS").write_text("".join(f"{sha256(p)}  {p.name}\n" for p in paths))


if __name__ == "__main__":
    main()
