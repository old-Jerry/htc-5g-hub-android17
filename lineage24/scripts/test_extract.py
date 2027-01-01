"""用人工样本检查提取、链接、路径隔离、LLNDK 黑名单、rc 规范化与 patchelf 构建清单。"""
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
            "lib64/libselinux.so": ELF64,
            "lib64/libgps.utils.so": ELF64,
            "etc/bpf/filterPowerSupplyEvents.o": ELF64,
            "ueventd.rc": b"/dev/qseecom 0660 system drmrpc\n",
            "bin/old": ELF32, "bin/hw/new": ELF64, "bin/wigignpt": ELF64,
            "lib/modules/wil6210.ko": ELF64, "lib/modules/good.ko": ELF64,
            "firmware/a640_zap.mdt": ELF32, "etc/foreign": ELF32,
            "etc/init/old.rc": b"service obsolete /vendor/bin/old\n    user root\n",
            "etc/init/qcrild.rc": (
                b"service vendor.qcrild /vendor/bin/hw/qcrild\n    class main\n"
                b"service vendor.qcrild2 /vendor/bin/hw/qcrild -c 2\n    class main\n"
                b"service vendor.qcrild3 /vendor/bin/hw/qcrild -c 3\n    class main\n"),
            "etc/init/hw/init.htc.usb.rc": (
                b"on boot\n    mkdir /dev/usb-ffs/adb 0770 shell shell\n"
                b"    mount functionfs adb /dev/usb-ffs/adb\n"),
            "etc/init/hw/init.qcom.rc": (
                b"service vendor.wigig /vendor/bin/whatever \\\n    -a x\n    group radio\n"
                b"on early-boot\n    exec u:r:qti_init_shell:s0 -- /vendor/bin/init.qcom.early_boot.sh\n"
                b"on boot\n    start ssgtzd\n    start good\nservice good /vendor/bin/hw/new\n"
                b"    reboot_on_failure reboot,boringssl-self-check-failed\n    user system\n")
        }.items():
            p = self.src / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        (self.src / "bin/link").symlink_to("hw/new")
        (self.src / "bin/stale").symlink_to("old")
        (self.src / "rfs/msm/mpss").mkdir(parents=True, exist_ok=True)
        (self.src / "rfs/msm/mpss/shared").symlink_to("/mnt/vendor/persist/rfs/shared")

    def extract(self, out, extra=()):
        return subprocess.run([sys.executable, "-S", str(TOOL), "--vendor-dump", str(self.src),
                               "--output", str(out), *extra], capture_output=True, text=True)

    def test_contents(self):
        vndk = self.base / "vndk28"
        vndk.mkdir()
        (vndk / "libbinder.so").write_bytes(ELF64)
        for name in ("one", "two"):
            out = self.base / name
            result = self.extract(out, ("--vndk28-dir", str(vndk)))
            self.assertEqual(result.returncode, 0, result.stderr)
            dest = out / "proprietary"
            audit = json.loads((out / "audit.json").read_text())
            self.assertEqual(audit["elf32_remaining"], 0)
            self.assertEqual(audit["elf32_removed"], 3)
            self.assertEqual(audit["elf64_kept"], 4)
            self.assertFalse((dest / "lib64/libselinux.so").exists())
            self.assertFalse((dest / "etc/bpf/filterPowerSupplyEvents.o").exists())
            self.assertEqual((dest / "bin/link").read_bytes(), ELF64)
            self.assertFalse((dest / "bin/stale").is_symlink())
            self.assertFalse((dest / "etc/init/old.rc").exists())
            rc = (dest / "etc/init/hw/init.qcom.rc").read_text()
            self.assertIn("u:r:vendor_qti_init_shell:s0", rc)
            self.assertNotIn("u:r:qti_init_shell:s0", rc)
            self.assertNotIn("reboot_on_failure", rc)
            qcrild_rc = (dest / "etc/init/qcrild.rc").read_text()
            self.assertIn("service vendor.qcrild ", qcrild_rc)
            self.assertNotIn("qcrild2", qcrild_rc)
            self.assertNotIn("qcrild3", qcrild_rc)
            usb_rc = (dest / "etc/init/hw/init.htc.usb.rc").read_text()
            self.assertNotIn("mount functionfs adb", usb_rc)
            self.assertEqual(gzip.decompress((dest / "firmware/a640_zap.mdt.gz").read_bytes()), ELF32)
            bp = (out / "Android.bp").read_text()
            mk = (out / "rtx-vendor.mk").read_text()
            self.assertNotIn("fake.so", bp)
            self.assertNotIn('installed_location: "rfs/msm/mpss/shared"', bp)
            self.assertIn("patchelf-0_18_host", bp)
            self.assertIn("--set-soname libbinder_v28.so --add-needed libshim_rtx_v28.so", bp)
            self.assertIn("$(TARGET_COPY_OUT_VENDOR)/etc/ueventd.rc", mk)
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
