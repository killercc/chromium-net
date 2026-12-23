#!/usr/bin/env bash
# Run from the Chromium source root. Only the extracted files are used.
set -euo pipefail
config=$(cd "$(dirname "$0")" && pwd)
jobs=${JOBS:-$(nproc)}
prepare=false
for arg in "$@"; do
  case "$arg" in
    --offline) ;;
    --prepare-only) prepare=true ;;
    *) echo 'Usage: chromium/build-net.sh [--prepare-only]' >&2; exit 2 ;;
  esac
done
[[ $jobs =~ ^[1-9][0-9]*$ ]] || exit 2
python3 "$config/gn.py" gen out/Release --fail-on-unused-args --args="$(cat "$config/args.gn")"
python3 "$config/gn.py" check out/Release '//net/tools/net_sdk:*'
LICENSES_GN_PATH="$config/gn.py" python3 tools/licenses/licenses.py license_file \
  --gn-out-dir out/Release --gn-target //net/tools/net_sdk:net_example --target-os linux \
  --extra-third-party-dirs='["third_party/libc++", "third_party/libc++abi", "third_party/libunwind", "third_party/lss"]' \
  out/Release/THIRD_PARTY_NOTICES.txt
ninja=(third_party/ninja/ninja -C out/Release -j "$jobs" net/tools/net_sdk:net_example)
if $prepare; then
  "${ninja[@]}" -n | tail -n 1
  exit
fi
# Retain the exact link response file for the static library packager.
if [[ ${CI:-} == true ]]; then ninja+=(--quiet); fi
"${ninja[@]}" -d keeprsp
out/Release/net_example
