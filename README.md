**Chromium Net** packages Chromium's C++ network stack for Linux x86-64. Build HTTP, TLS and socket applications without downloading the full browser source.

[简体中文](README.zh-CN.md) · [Releases](https://github.com/killercc/chromium-net/releases)

## Choose a build

Download `SHA256SUMS` and the indicated `.tar.xz` files from **one release**. Use Bash, GNU tar, xz and Python 3.11+.

| Goal | Packages | Contents |
|---|---|---|
| Develop a C++ application | `sdk` + `clang` | Static library, headers, flags, Clang, linker, sysroot and Ninja |
| Modify Chromium Net | `source` + `clang` + `tools` | Selected sources, C++ toolchain, GN, Rust and build tools |

### Link the SDK

In the download directory, verify the files and extract both packages together.

```sh
sha256sum --check --ignore-missing SHA256SUMS &&
mkdir sdk &&
tar -xf chromium-net-sdk-linux-x64.tar.xz -C sdk &&
tar -xf chromium-net-clang-linux-x64.tar.xz -C sdk &&
cd sdk &&
bin/net-cxx example/net_example.cc -o demo && ./demo
```

The example checks HTTP headers and prints `https://xn--bcher-kva.test/` offline. Use `bin/net-cxx` for both compilation and linking. It reads `lib/net-flags.json` and links `lib/libchromium_net.a`. Keep the matching compiler, libc++, generated headers and flags together.

### Rebuild from selected sources

In the download directory, use a separate tree for the source build.

```sh
sha256sum --check --ignore-missing SHA256SUMS &&
mkdir src &&
tar -xf chromium-net-source-linux-x64.tar.xz -C src &&
tar -xf chromium-net-clang-linux-x64.tar.xz -C src &&
tar -xf chromium-net-tools-linux-x64.tar.xz -C src &&
cd src &&
./chromium/build-net.sh
```

This builds and runs `out/Release/net_example` offline. Edit `net/tools/net_sdk/` or the included Chromium sources and rerun the last command. Set `JOBS` to limit parallelism or use `--prepare-only` to check the build graph. Other platforms and GN targets may require additional sources.

## Maintain the packages

The [repository](https://github.com/killercc/chromium-net) holds the build recipe. Only this step needs the full official Chromium archive. Run `./build.sh` in a checkout with curl, patch and flock installed, then `python3 scripts/package.py`. Use `CHROMIUM_ARCHIVE` for a local archive or `--offline` to forbid downloads. The packager uses GN and Ninja dependencies to select files and writes the archives, checksums, manifest and third-party notices to `dist/`.

Run `python3 chromium/update.py` to compare the pin with Chromium Stable for Linux. Add `--write` to update it. Review the [build flags](https://github.com/killercc/chromium-net/blob/main/chromium/args.gn) and Linux trust store patch before publishing. Release tags use `<Chromium version>-r<revision>`. GitHub Actions tests the SDK and rebuilds the selected sources on a fresh runner before publishing.
