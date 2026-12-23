"""Check the packager on small fixtures without downloading or compiling."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import package
import sdk
import selection


class Flags(unittest.TestCase):
    def test_compile_flags_preserve_abi_and_remove_in_tree_lint(self):
        flags = sdk.compile_flags([
            "clang++", "-std=c++23", "-D_LIBCPP_ABI_VERSION=2", "-I../..", "-Igen",
            "-I../../third_party/icu", "--sysroot=../../sysroot", "-Xclang", "-add-plugin",
            "-Xclang", "chromium-check", "-Xclang", "-plugin-arg-chromium-check",
            "-Xclang", "check-base-classes", "-Xclang", "-fdebug-compilation-dir=.",
            "-MMD", "-MF", "example.d", "-c", "../../example.cc", "-o", "example.o",
        ])
        self.assertEqual(flags, [
            "-std=c++23", "-D_LIBCPP_ABI_VERSION=2", "-isystem@ROOT@",
            "-isystem@ROOT@/out/Release/gen", "-isystem@ROOT@/third_party/icu",
            "--sysroot=@ROOT@/sysroot", "-Xclang", "-fdebug-compilation-dir=.",
        ])

    def test_reject_unknown_paths(self):
        for arg in ("/some/compiler", "../other"):
            with self.subTest(arg=arg), self.assertRaises(ValueError):
                sdk.relocate(arg)

    def test_link_inputs_keep_runtime_and_discard_only_example_main(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            (out / "example.rsp").write_text("obj/memory.o obj/net_example.o obj/net.a")
            flags, objects = sdk.link_inputs([
                "clang++", "-o", "net_example", "-Wl,--start-group",
                "@./example.rsp", "obj/rust.rlib", "-Wl,--end-group", "-lpthread",
            ], out)
        self.assertEqual(objects, ["obj/memory.o", "obj/net.a", "obj/rust.rlib"])
        self.assertEqual(flags, ["-Wl,--start-group", "-Wl,--whole-archive",
                                 "@ROOT@/lib/libchromium_net.a", "-Wl,--no-whole-archive",
                                 "-Wl,--end-group", "-lpthread"])


class Files(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.src = self.root / "src"
        self.src.mkdir()

    def test_source_and_sdk_are_independent(self):
        source = {"net/socket.cc", "net/api.h", "net/BUILD.gn", "third_party/a/LICENSE",
                  "base/test/needed.h", "third_party/libc++/src/include/vector"}
        unused = {"net/test/unrelated.cc", "net/socket_unittest.cc", "base/test/unused.h",
                  "net/win/platform.cc", "out/Release/obj/foo.o", "build/__pycache__/x.pyc"}
        generated = "out/Release/gen/net/flags.h"
        clang = {"third_party/ninja/ninja", sdk.LLVM + "/clang++"}
        tools = {"buildtools/linux64/gn", "third_party/rust-toolchain/bin/rustc"}
        for name in source | unused | clang | tools | {generated}:
            path = self.src / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        used = {"net/socket.cc", "base/test/needed.h", "third_party/rust-toolchain/bin/rustc"}
        with patch.object(selection, "graph", return_value=used):
            parts = selection.choose(self.src, self.root)
        self.assertEqual(parts["source"], source)
        self.assertEqual(parts["sdk"], {
            "net/api.h", "base/test/needed.h", generated, "third_party/libc++/src/include/vector",
        })
        self.assertEqual(parts["clang"], clang)
        self.assertEqual(parts["tools"], tools)

    def test_only_invoked_compiler_tools_and_sdk_helpers_are_shipped(self):
        ar = sdk.LLVM + "/llvm-ar"
        rustc = "third_party/rust-toolchain/bin/rustc"
        line = f"../../{ar} rcs obj/lib.a --compiler=../../{rustc} --flag"
        invoked = set(selection.BIN_PATH.findall(line))
        self.assertEqual(invoked, {ar, rustc})
        unused = {sdk.LLVM + "/llvm-ml", "third_party/rust-toolchain/bin/rs_bindings_from_cc"}
        for name in invoked | unused | selection.SDK_TOOLS:
            path = self.src / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        with patch.object(selection, "graph", return_value=invoked):
            parts = selection.choose(self.src, self.root)
        self.assertEqual(parts["clang"], selection.SDK_TOOLS)
        self.assertEqual(parts["tools"], invoked)

    def test_host_rust_library_keeps_its_metadata(self):
        root = "third_party/rust-toolchain/lib/rustlib/x86_64-unknown-linux-gnu/lib/"
        keep = {root + "libstd.rlib", root + "libstd.rmeta"}
        for name in keep | {root + "librustc_middle.rmeta"}:
            path = self.src / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        with patch.object(selection, "graph", return_value=set()):
            self.assertEqual(selection.choose(self.src, self.root)["tools"], keep)

    def test_links_must_stay_in_package_tree(self):
        (self.src / "unsafe").symlink_to("../outside")
        with self.assertRaises(ValueError):
            package.copy_tree(self.src, ["unsafe"], self.root / "dest")
        (self.src / "original").write_text("data")
        (self.src / "alias").symlink_to("original")
        package.copy_tree(self.src, ["original", "alias"], self.root / "dest")
        self.assertEqual((self.root / "dest/alias").read_text(), "data")


if __name__ == "__main__":
    unittest.main()
