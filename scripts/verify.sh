#!/usr/bin/env bash
# Verify the assembled packages on a fresh runner without the producer tree.
set -euo pipefail
packages=$(cd "$1" && pwd)
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
(
  cd "$packages"
  sha256sum -c SHA256SUMS
  # Consumers use manifest.json directly. Check it independently of SHA256SUMS.
  python3 - <<'PYTHON'
import json
from pathlib import Path

sums = dict(line.split()[::-1] for line in Path("SHA256SUMS").read_text().splitlines())
packages = json.loads(Path("manifest.json").read_text())["packages"]
assert set(packages) == {"sdk", "source", "clang", "tools"}
for part, item in packages.items():
    name = f"chromium-net-{part}-linux-x64.tar.xz"
    assert item["name"] == name and item["sha256"] == sums[name]
    assert item["size"] == Path(name).stat().st_size
PYTHON
)

extract() {
  tar -xJf "$packages/chromium-net-$1-linux-x64.tar.xz" -C "$2" --no-same-owner
}

mkdir -p "$work/sdk" "$work/source"
extract clang "$work/sdk"
extract sdk "$work/sdk"
(
  cd "$work/sdk"
  test ! -e third_party/rust-toolchain
  test ! -e base/process/memory.cc
  test -s lib/libchromium_net.a
  cmp THIRD_PARTY_NOTICES.txt "$packages/THIRD_PARTY_NOTICES.txt"
  bin/net-cxx -c example/net_example.cc -o net_example.o
  bin/net-cxx net_example.o -o demo
  ./demo
)
extract clang "$work/source"
extract tools "$work/source"
extract source "$work/source"
(
  cd "$work/source"
  test ! -d out
  test ! -e lib/libchromium_net.a
  test ! -d third_party/blink
  ./chromium/build-net.sh --offline > "$work/rebuild.log" 2>&1 || {
    head -40 "$work/rebuild.log" | cut -c1-300
    tail -20 "$work/rebuild.log" | cut -c1-300
    exit 1
  }
  tail -4 "$work/rebuild.log"
  cmp out/Release/THIRD_PARTY_NOTICES.txt "$packages/THIRD_PARTY_NOTICES.txt"
)
