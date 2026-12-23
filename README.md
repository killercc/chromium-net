**Chromium Net** builds the Chromium network stack for Linux x86-64 without the browser.

[简体中文](README.zh-CN.md)

## Build

Use Linux x86-64 with Bash, curl, GNU tar, xz, patch, flock and Python 3.11+. The first build verifies the [pinned official archive](chromium/source.sha256) and extracts [selected sources and tools](chromium/files.txt). Set `CHROMIUM_ARCHIVE` to use an existing archive and `JOBS` to limit parallelism.

```sh
./build.sh
```

The [example](example/net_example.cc) checks HTTP headers and URL normalization without a network request. Use `--offline --prepare-only` to check a cached build without downloading or compiling.
