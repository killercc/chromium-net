**Chromium Net** 为 Linux x86-64 构建独立的 Chromium 网络栈，无需编译浏览器。

[English](README.md)

## 构建

需要 Linux x86-64、Bash、curl、GNU tar、xz、patch、flock 和 Python 3.11+。首次构建会校验[固定版本的官方源码包](chromium/source.sha256)，仅提取[所需源码和工具](chromium/files.txt)。可用 `CHROMIUM_ARCHIVE` 指定已有源码包，用 `JOBS` 限制并行度。

```sh
./build.sh
```

[示例程序](example/net_example.cc)会离线验证 HTTP 请求头和网址规范化。可用 `--offline --prepare-only` 检查已有构建缓存，不下载或编译。
