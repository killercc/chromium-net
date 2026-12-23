**Chromium Net** 为 Linux x86-64 提供 Chromium 的 C++ 网络栈。开发 HTTP、TLS 和套接字应用时无需下载完整浏览器源码。

[English](README.md) · [下载版本](https://github.com/killercc/chromium-net/releases)

## 选择构建方式

在**同一版本**中下载 `SHA256SUMS` 和下表指定的 `.tar.xz` 文件。需要 Bash、GNU tar、xz 和 Python 3.11+。

| 用途 | 下载包 | 包含内容 |
|---|---|---|
| 开发 C++ 应用 | `sdk` + `clang` | 静态库、头文件、编译参数、Clang、链接器、sysroot 和 Ninja |
| 修改 Chromium Net | `source` + `clang` + `tools` | 精简源码、C++ 工具链、GN、Rust 和构建工具 |

### 使用 SDK

在下载目录中校验文件，并将两个包解压到同一目录。

```sh
sha256sum --check --ignore-missing SHA256SUMS &&
mkdir sdk &&
tar -xf chromium-net-sdk-linux-x64.tar.xz -C sdk &&
tar -xf chromium-net-clang-linux-x64.tar.xz -C sdk &&
cd sdk &&
bin/net-cxx example/net_example.cc -o demo && ./demo
```

示例会离线检查 HTTP 请求头并输出 `https://xn--bcher-kva.test/`。编译和链接都使用 `bin/net-cxx`，它会读取 `lib/net-flags.json` 并链接 `lib/libchromium_net.a`。编译器、libc++、生成的头文件和编译参数须配套使用。

### 从精简源码构建

在下载目录中将源码和工具解压到单独的目录。

```sh
sha256sum --check --ignore-missing SHA256SUMS &&
mkdir src &&
tar -xf chromium-net-source-linux-x64.tar.xz -C src &&
tar -xf chromium-net-clang-linux-x64.tar.xz -C src &&
tar -xf chromium-net-tools-linux-x64.tar.xz -C src &&
cd src &&
./chromium/build-net.sh
```

脚本会离线编译并运行 `out/Release/net_example`。修改 `net/tools/net_sdk/` 或包内的 Chromium 源码后，重新执行最后一条命令。可用 `JOBS` 限制并行度，或用 `--prepare-only` 只检查构建图。其他平台和 GN 目标可能需要额外源码。

## 维护发布包

[仓库](https://github.com/killercc/chromium-net)保存构建脚本，只有制作发布包才需要完整的 Chromium 官方源码包。安装 curl、patch 和 flock，在仓库根目录依次运行 `./build.sh` 和 `python3 scripts/package.py`。可用 `CHROMIUM_ARCHIVE` 指定本地源码包，或用 `--offline` 禁止下载。打包脚本根据 GN 和 Ninja 依赖筛选文件，将压缩包、校验值、版本清单和第三方声明写入 `dist/`。

运行 `python3 chromium/update.py` 对比当前固定版本和 Chromium Linux 稳定版，加上 `--write` 更新版本。发布前检查[编译参数](https://github.com/killercc/chromium-net/blob/main/chromium/args.gn)和 Linux 根证书库补丁。版本标签格式为 `<Chromium 版本>-r<修订号>`。GitHub Actions 会在全新环境中测试 SDK 并从精简源码重新构建，通过后才发布。
