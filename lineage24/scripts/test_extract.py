"""用人工样本检查提取、链接、路径隔离和构建清单。"""
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).with_name("extract_pure64_vendor.py")
ELF32 = b"\x7fELF\x01" + bytes(64)
ELF64 = b"\x7fELF\x02" + bytes(64)


class ExtractionTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.src = self.base / "source"
        for name, data in {
            "lib/hw/fake.so": b"data",
            "bin/old": ELF32, "bin/hw/new": ELF64, "bin/wigignpt": ELF64,
            "lib/modules/wil6210.ko": ELF64, "lib/modules/good.ko": ELF64,
            "firmware/a640_zap.mdt": ELF32, "etc/foreign": ELF32,
            "etc/init/old.rc": b"service obsolete /vendor/bin/old\n    user root\n",
            "etc/init/hw/init.qcom.rc": (
                b"service vendor.wigig /vendor/bin/whatever \\\n    -a x\n    group radio\n"
                b"on boot\n    start ssgtzd\n    start good\nservice good /vendor/bin/hw/new\n    user system\n")
        }.items():
            p = self.src / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        (self.src / "bin/link").symlink_to("hw/new")
        (self.src / "bin/stale").symlink_to("old")

    def extract(self, out):
        return subprocess.run([sys.executable, "-S", str(TOOL), "--vendor-dump", str(self.src),
                               "--output", str(out)], capture_output=True, text=True)

    def test_contents(self):
        for name in ("one", "two"):
            out = self.base / name
            result = self.extract(out)
            self.assertEqual(result.returncode, 0, result.stderr)
            dest = out / "proprietary"
            audit = json.loads((out / "audit.json").read_text())
            self.assertEqual(audit["elf32_remaining"], 0)
            self.assertEqual(audit["elf32_removed"], 3)
            self.assertEqual(audit["elf64_kept"], 2)
            self.assertEqual((dest / "bin/link").read_bytes(), ELF64)
            self.assertFalse((dest / "bin/stale").is_symlink())
            self.assertFalse((dest / "etc/init/old.rc").exists())
            rc = (dest / "etc/init/hw/init.qcom.rc").read_text()
            self.assertEqual(rc, "on boot\n    start good\nservice good /vendor/bin/hw/new\n    user system\n")
            self.assertEqual(gzip.decompress((dest / "firmware/a640_zap.mdt.gz").read_bytes()), ELF32)
            self.assertEqual((self.src / "bin/old").read_bytes(), ELF32)
            self.assertNotIn("fake.so", (out / "Android.bp").read_text())
        for p in (self.base / "one").rglob("*"):
            if p.is_file():
                self.assertEqual(p.read_bytes(), (self.base / "two" / p.relative_to(self.base / "one")).read_bytes())

    def test_protect_source(self):
        for target in (self.src, self.src / "out", self.base):
            self.assertNotEqual(self.extract(target).returncode, 0)
        self.assertFalse((self.src / "out").exists())

    def test_bad_input(self):
        (self.src / "broken").write_bytes(b"\x7fELF\0")
        self.assertNotEqual(self.extract(self.base / "broken-out").returncode, 0)
        self.assertFalse((self.base / "broken-out").exists())


if __name__ == "__main__":
    unittest.main()
