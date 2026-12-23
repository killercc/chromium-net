#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "$0")" && pwd)
config="$root/chromium"
read -r digest archive < "$config/source.sha256"
if [[ ! $digest =~ ^[0-9a-f]{64}$ || ! $archive =~ ^chromium-([0-9]+\.){3}[0-9]+\.tar\.xz$ ]]; then
  echo 'Invalid Chromium source pin' >&2
  exit 2
fi
jobs=${JOBS:-$(nproc)}
if [[ $(uname -sm) != 'Linux x86_64' || ! $jobs =~ ^[1-9][0-9]*$ ]]; then
  echo 'Use Linux x86-64 and a positive JOBS value' >&2
  exit 2
fi
offline=false
prepare=false
for arg in "$@"; do
  case "$arg" in
    --offline) offline=true ;;
    --prepare-only) prepare=true ;;
    *) echo 'Usage: ./build.sh [--offline] [--prepare-only]' >&2; exit 2 ;;
  esac
done

mkdir -p "$root/.work"
exec 9>"$root/.work/build.lock"
flock 9
key=$(cat "$config"/{source.sha256,files.txt,exclude.txt,linux-trust-store.patch} | sha256sum)
src="$root/.work/src-${key:0:16}"
if [[ ! -d $src ]]; then
  if $offline && [[ -z ${CHROMIUM_ARCHIVE:-} ]]; then
    echo 'No cached sources. Set CHROMIUM_ARCHIVE to use a local archive.' >&2
    exit 1
  fi
  stage=$(mktemp -d "$root/.work/download.XXXXXXXX")
  trap 'rm -r -- "$stage"' EXIT
  input=${CHROMIUM_ARCHIVE:-"$stage/$archive"}
  if [[ -z ${CHROMIUM_ARCHIVE:-} ]]; then
    echo "Downloading $archive"
    curl --proto '=https' -fsSL --retry 2 -o "$input" \
      "https://commondatastorage.googleapis.com/chromium-browser-official/$archive"
  fi
  actual=$(sha256sum < "$input")
  if [[ ${actual%% *} != "$digest" ]]; then
    echo "SHA-256 mismatch for $archive" >&2
    exit 1
  fi
  mkdir "$stage/src"
  sed "s|^|${archive%.tar.xz}/|" "$config/files.txt" > "$stage/files"
  tar -xJf "$input" --no-same-owner --strip-components=1 -C "$stage/src" \
    --exclude-from="$config/exclude.txt" --files-from="$stage/files"
  llvm="$stage/src/third_party/llvm-build/Release+Asserts"
  if ! grep -q '[^[:space:]]' "$llvm/cr_build_revision"; then
    tar -xOJf "$llvm"/.Linux_x64_clang-*.tar.xz cr_build_revision > "$llvm/cr_build_revision"
  fi
  patch -d "$stage/src" -p1 --batch --forward --fuzz=0 --no-backup-if-mismatch \
    < "$config/linux-trust-store.patch"
  mv -T "$stage/src" "$src"
  rm -r -- "$stage"
  trap - EXIT
fi

cd "$src"
printf '%s\n' "$src" > "$root/.work/source-path"
mkdir -p net/tools/net_sdk
for source in "$root"/example/{BUILD.gn,net_example.cc}; do
  dest="net/tools/net_sdk/${source##*/}"
  cmp -s "$source" "$dest" || cp "$source" "$dest"
done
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
