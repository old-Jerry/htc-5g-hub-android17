#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Synthetic host tests. No phone, flash utility, image or proprietary fixture needed."""
import base64
import contextlib
import gzip
import hashlib
import io
import itertools
from pathlib import Path
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
import build_boot_img as boot
import overlays
import inject_vendor_modules as vendor
from overlays import patch_bt_scs, patch_mixer_xb
sys.path.insert(0, str(overlays.ROOT / "radio-bridge"))
import audit_wire
import verify_elf

INIT = b"""on early-init
    start example
on post-fs
    start another
on late-fs
on post-fs-data
    mkdir /data/misc 01771 system misc encryption=Require
    load_persist_props
    init_user0
on zygote-start
    wait_for_prop odsign.verification.done 1
    start zygote
"""
MIX = (b'<mixer><path name="other"><ctl name="DEC7 Volume" value="100"/></path>'
       b'<path name="handset-mic"><path name="dmic6"/>'
       b'<ctl name="DEC7 Volume" value="100"/></path></mixer>')
ADB_KEY = base64.b64encode(struct.pack("<I", 64) + bytes(516) + struct.pack("<I", 65537))


class Offline(unittest.TestCase):
    def test_mic(self):
        for gain in (0, 4, 8):
            out = patch_mixer_xb.patch(MIX, gain)
            self.assertEqual(out, MIX[:MIX.rindex(b"100")] + str(100 + gain).encode()
                             + MIX[MIX.rindex(b"100") + 3:])
        for bad in (MIX.replace(b"100", b"108"), MIX.replace(b"other", b"handset-mic")):
            with self.assertRaises(ValueError):
                patch_mixer_xb.patch(bad)

    def test_bt_fails_closed(self):
        with self.assertRaises(ValueError):
            patch_bt_scs.patch(b"unknown")

    def test_init_order(self):
        out = overlays.edit_init(INIT)
        self.assertNotIn(b"rtx_fix_data", out)
        self.assertIn(b"rtx_hide_dsu", out)
        order = [b"on early-init", b"ro.devicerev", b"on post-fs", b"rtx_mixer_fix",
                 b"on late-fs", b"odsign.", b"rtx_bt_fix", b"start zygote"]
        self.assertEqual(list(map(out.index, order)), sorted(map(out.index, order)))
        opt = overlays.edit_init(INIT, repair=True, hide=False)
        self.assertLess(opt.index(b"repair-empty"), opt.index(b"init_user0"))
        self.assertNotIn(b"rtx_hide_dsu", opt)
        for bad in (out, INIT * 2, INIT.replace(b"on late-fs", b"on boot")):
            with self.assertRaises(ValueError):
                overlays.edit_init(bad)

    def test_props(self):
        original = b"# comment\na.b=1\nother=7"
        once = overlays.properties(original, {"a.b": "3", "c": "ok"})
        self.assertEqual(once, b"# comment\na.b=3\nother=7\nc=ok\n")
        self.assertEqual(overlays.properties(once, {"c": "ok"}), once)
        with self.assertRaises(ValueError):
            overlays.properties(b"k=x\nk=x", {"k": "y"})

    def test_manifest(self):
        src = b'<manifest type="framework"><!-- keep --><hal format="aidl"/></manifest>'
        out = overlays.merge_manifest(src)
        self.assertIn(b"<!-- keep -->", out)
        self.assertEqual(len(ET.fromstring(out).findall("hal")), 3)
        with self.assertRaises(ValueError):
            overlays.merge_manifest(out)

    def test_archive(self):
        files = {"busybox": b"dummy", "test.rc": b"test"}
        rd = boot.newc(files)
        self.assertEqual(rd, boot.newc(files))
        archive = gzip.decompress(rd)
        names = subprocess.run(["cpio", "-it"], input=archive, capture_output=True,
                               check=True).stdout.splitlines()
        self.assertIn(b"bin/switch_root", names)
        self.assertIn(b"init", names)
        self.assertEqual(len(names), len(set(names)))

    def test_legacy_header(self):
        header = bytearray(4096)
        header[:8] = b"ANDROID!"
        struct.pack_into("<II", header, 36, 4096, 1)
        struct.pack_into("<I", header, 1644, 1648)
        header[64:68] = b"test"
        trees = (boot.FDT + struct.pack(">I", 40) + bytes(32)) * 2
        kernel = b"example" + trees
        image = boot.pack(header, kernel, b"ramdisk")
        self.assertEqual(len(image), 3 * 4096)
        hdr, recovered = boot.template(image)
        self.assertIn(b"dm_verity.prefetch_min_size=0", hdr)
        self.assertIn(b"module_blacklist=wil6210", hdr)
        self.assertNotIn(b"msm_11ad_proxy", hdr)
        rebuilt, _ = boot.template(boot.pack(hdr, kernel, b"ramdisk"))
        self.assertEqual(rebuilt.count(b"module_blacklist="), 1)
        for command, expected in (
            (b"test module_blacklist=existing", b"module_blacklist=existing,wil6210"),
            (b"test module_blacklist=existing,wil6210", b"module_blacklist=existing,wil6210"),
            (b"test module_blacklist=one module_blacklist=two", None),
            (b"test module_blacklist=", None),
            (b"test module_blacklist=msm_11ad_proxy", None),
        ):
            candidate_header = bytearray(header)
            candidate_header[64:576] = command.ljust(512, b"\0")
            candidate = boot.pack(candidate_header, kernel, b"ramdisk")
            if expected:
                self.assertIn(expected, boot.template(candidate)[0])
            else:
                with self.assertRaises(ValueError):
                    boot.template(candidate)
        self.assertEqual(recovered, trees)
        self.assertNotIn(b"rtx.disable_sdx50m", hdr)
        off, recovered = boot.template(image, disable_sdx50m=True)
        self.assertEqual(recovered, trees)
        self.assertIn(b" rtx.disable_sdx50m=1\0", off)
        with self.assertRaises(ValueError):
            boot.template(bytes(off) + image[4096:], disable_sdx50m=True)
        legacy_id = hashlib.sha1(kernel + struct.pack("<I", len(kernel)) +
                                 b"ramdisk" + struct.pack("<I", 7) + bytes(8)).digest()
        self.assertEqual(image[576:596], legacy_id)
        with self.assertRaises(ValueError):
            boot.template(b"bad" + image[3:])
        with self.assertRaises(ValueError):
            boot.dtb_tail(trees[40:])

    def test_lz4(self):
        raw = bytes(56) + b"ARM\x64skip_initramfs" + bytes(100)
        packed = boot.compress_kernel(raw, "lz4")
        actual = subprocess.check_output(["lz4", "-d", "-c"], input=packed)
        self.assertEqual(actual, raw.replace(b"skip", b"want"))
        with self.assertRaises(ValueError):
            boot.compress_kernel(raw + b"skip_initramfs", "lz4")

    def test_kernel_series(self):
        kernel = overlays.ROOT / "kernel"
        patches = sorted(p.name for p in kernel.glob("*.patch"))
        self.assertEqual([p[:4] for p in patches], [f"{i:04}" for i in range(1, 12)])
        self.assertEqual(re.findall(r'\d{4}-[\w.-]+\.patch', (kernel / "build_kernel.sh").read_text()),
                         patches)
        fan, phy, wifi, ssr = [(kernel / name).read_text() for name in patches[-4:]]
        self.assertIn("+\t\tdev_dbg(", fan)
        order = ["mutex_lock(", "msm_hsphy_enable_power(", "return ret;",
                 "msm_hsphy_enable_clocks(", "phy->suspended = false"]
        self.assertEqual(list(map(phy.index, order)), sorted(map(phy.index, order)))
        self.assertEqual(phy.count("mutex_unlock("), 2)
        self.assertEqual(wifi.count("+\ttmp.ts_boottime = ktime_get_boot_ns();"), 2)
        self.assertIn("+\tsubsys->track.state = SUBSYS_OFFLINE;", ssr)

    def test_daily_services(self):
        for guard in (False, True):
            rc = overlays.edit_init(INIT, hide=False, guard=guard).decode()
            for name in ("rtx_zram_tune", "rtx_charge_limit", "rtx_battery_guard_grant"):
                enabled = guard or name != "rtx_battery_guard_grant"
                self.assertEqual(rc.count(f"service {name} "), int(enabled))
                self.assertEqual(rc.count(f"start {name}\n"), int(enabled))
                if enabled:
                    block = rc.split(f"service {name} ")[1].split("\n\n")[0]
                    self.assertIn("disabled", block)
                    self.assertEqual("oneshot" in block, name != "rtx_charge_limit")
                    self.assertIn("on property:sys.boot_completed=1",
                                  rc.split(f"start {name}\n")[0].split("\n\n")[-1])
            self.assertEqual(set(re.findall(r"^ +stop (\S+)", rc, re.M)), {"wigighalsvc", "wigignpt"})
            power = rc.split("write /sys/module/lpm_levels/parameters/sleep_disabled N")[0].split("\n\n")[-1]
            self.assertTrue(power.startswith("on property:sys.boot_completed=1\n"))
            self.assertIn("write /dev/cpuset/background/cpus 0-3\n", power)
            self.assertIn("write /dev/cpuset/system-background/cpus 0-3\n", power)
            for key in ("persist.vendor.wigig.enable", "persist.vendor.wigig.npt.enable"):
                self.assertIn(f"on property:{key}=1", rc)
                self.assertIn(f"setprop {key} 0", rc)

    def test_optional_apk_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in {"system/etc/init/hw/init.rc": INIT, "system/build.prop": b"a=b",
                               "system/product/etc/build.prop": b"persist.vendor.wigig.enable=1",
                               "system/etc/vintf/manifest.xml": b'<manifest type="framework"> </manifest>',
                               "mixer": MIX, "bt": b"stub"}.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(data)
            for guard, wifi in itertools.product((False, True), repeat=2):
                if guard or wifi:
                    (root / "system/system_ext/app").mkdir(parents=True, exist_ok=True)
                args = SimpleNamespace(gsi=root, bt=root / "bt", mixer=root / "mixer", gain=8,
                                       keep_dsu_ui=False, repair_empty_data=False,
                                       adb_pubkey_file=None,
                                       battery_guard_apk=root / "guard.apk" if guard else None,
                                       wifi_region_apk=root / "wifi.apk" if wifi else None)
                with mock.patch.object(patch_bt_scs, "patch", return_value=b"stub"), \
                        mock.patch.object(overlays, "companion_apk",
                                          side_effect=lambda path, name: name.encode()) as check, \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    files = overlays.prepare(args)
                self.assertEqual(check.call_count, int(guard) + int(wifi))
                self.assertEqual("skipping system_ext/app" in output.getvalue(), not (guard or wifi))
                self.assertIn(b"persist.vendor.wigig.enable=0", files["product_build.prop"])
                self.assertIn(b"persist.vendor.wigig.npt.enable=0", files["product_build.prop"])
                self.assertIn(b"persist.radio.multisim.config=ssss", files["product_build.prop"])
                self.assertIn(b"ro.telephony.default_network=9", files["product_build.prop"])
                self.assertIn(b"ril.subscription.types=NV,RUIM", files["product_build.prop"])
                self.assertNotIn(b"ro.adb.secure", files["product_build.prop"])
                rc = files["init.rc"].decode()
                names = subprocess.check_output(["cpio", "-it"], stderr=subprocess.PIPE,
                                                input=gzip.decompress(boot.newc(files))).decode().splitlines()
                for app, enabled in (("RtxBatteryGuard", guard), ("RtxWifiRegion", wifi)):
                    self.assertEqual("bin/" + app + ".apk" in names, enabled)
                    if enabled:
                        self.assertEqual(files[app + ".apk"], app.encode())
                for service, enabled in (("rtx_battery_guard_grant", guard), ("rtx_wifi_region_grant", wifi),
                                         ("rtx_wifi_region", wifi), ("rtx_zram_tune", True), ("rtx_charge_limit", True)):
                    self.assertEqual("bin/" + service + ".sh" in names, enabled)
                    line = f"service {service} /system/bin/sh /system/lib64/hwasan/{service}.sh\n"
                    self.assertEqual(rc.count(line), int(enabled))
                    self.assertEqual(rc.count(f"start {service}\n"), int(enabled))
                    if enabled:
                        self.assertEqual(files[service + ".sh"],
                                         (overlays.OVERLAY / "scripts" / (service + ".sh")).read_bytes())
                        self.assertIn("on property:sys.boot_completed=1",
                                      rc.split(f"start {service}\n")[0].split("\n\n")[-1])
                if wifi:
                    self.assertIn("    group root system\n    disabled\n    ioprio idle 7",
                                  rc.split("service rtx_wifi_region ")[1].split("\n\n")[0])
                    self.assertIn("    oneshot\n    disabled",
                                  rc.split("service rtx_wifi_region_grant ")[1].split("\n\n")[0])

    def test_shared_app_limit(self):
        args = SimpleNamespace(gsi=Path("."), battery_guard_apk="a", wifi_region_apk="b",
                               adb_pubkey_file=None)
        with mock.patch.object(overlays, "companion_apk", side_effect=[bytes((4 << 20) - 1), b"x"]):
            with self.assertRaisesRegex(ValueError, "shared 4 MiB"):
                overlays.prepare(args)

    def test_adb_key_overlay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pub = root / "adbkey.pub"
            for bad in (b"private key", b"YQ==", ADB_KEY + b"\n" + ADB_KEY, bytes(4097)):
                pub.write_bytes(bad)
                with self.assertRaises(ValueError):
                    overlays.adb_public_key(pub)
            pub.write_bytes(ADB_KEY + b" host@test\r\n")
            for name, data in {"system/etc/init/hw/init.rc": INIT, "system/build.prop": b"a=b",
                               "system/product/etc/build.prop": b"ro.adb.secure=0\n",
                               "system/etc/vintf/manifest.xml": b'<manifest type="framework"> </manifest>',
                               "mixer": MIX, "bt": b"stub"}.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(data)
            args = SimpleNamespace(gsi=root, bt=root / "bt", mixer=root / "mixer", gain=8,
                                   keep_dsu_ui=False, repair_empty_data=True, adb_pubkey_file=pub,
                                   battery_guard_apk=None, wifi_region_apk=None)
            with mock.patch.object(patch_bt_scs, "patch", return_value=b"stub"), \
                    contextlib.redirect_stdout(io.StringIO()):
                files = overlays.prepare(args)
            self.assertEqual(files["rtx_adb_host.pub"], ADB_KEY + b"\n")
            self.assertIn(b"ro.adb.secure=1\n", files["product_build.prop"])
            names = subprocess.check_output(["cpio", "-it"], input=gzip.decompress(boot.newc(files)),
                                            stderr=subprocess.PIPE).splitlines()
            self.assertIn(b"bin/rtx_adb_host.pub", names)
            self.assertIn(b"bin/rtx_adb_enroll.sh", names)
            order = [b"mkdir /data/misc ", b"mkdir /data/misc/adb ", b"rtx_adb_enroll.sh",
                     b"restorecon /data/misc/adb/adb_keys", b"load_persist_props", b"init_user0"]
            self.assertEqual(list(map(files["init.rc"].index, order)), sorted(map(files["init.rc"].index, order)))
            with self.assertRaises(ValueError):
                overlays.edit_init(INIT.replace(b"    load_persist_props\n", b""), adb_key=True)

    def test_radio_abi_ids_and_tokens(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "interface"
            package = "android.hardware.radio.config"
            path.write_text(f"""package {package};
                @VintfStability interface IRadioConfig {{
                    oneway void getSimSlotsStatus(in int serial);
                    oneway void setSimSlotsMapping(in int serial, in SlotPortMapping[] slotMap);
                }}
            """)
            methods, _ = audit_wire.read_interface(path, package, "IRadioConfig", binder=True)
            self.assertEqual(methods["setSimSlotsMapping"],
                             {"code": 2, "oneway": True, "token": package + ".IRadioConfig",
                              "signature": "oneway void setSimSlotsMapping(in int serial, in SlotPortMapping[] slotMap)"})
            path.write_text("""package android.hardware.radio@1.2;
                interface IRadio extends @1.1::IRadio {
                    oneway getIccCardStatus_1_2(int32_t serial);
                    registerCallback(IRadioResponse response);
                };""")
            self.assertRaises(ValueError, audit_wire.read_interface, path, package, "IRadio", binder=False)
            methods, _ = audit_wire.read_interface(path, "android.hardware.radio@1.2", "IRadio",
                                                   binder=False, inherited=136)
            self.assertEqual(methods["getIccCardStatus_1_2"]["code"], 137)
            self.assertEqual(methods["registerCallback"]["token"], "android.hardware.radio@1.2::IRadio")
            self.assertFalse(methods["registerCallback"]["oneway"])
            self.assertEqual(audit_wire.java_transactions(
                "static final int TRANSACTION_getInterfaceVersion = "
                "(android.os.IBinder.FIRST_CALL_TRANSACTION + 16777214);"),
                {"getInterfaceVersion": 0xFFFFFF})

    def test_radio_manifest_and_probe_agree(self):
        declared = list(audit_wire.declarations())
        self.assertEqual(len(declared), 7)
        self.assertEqual(len({package for package, _, _ in declared}), 7)
        self.assertEqual({instance for _, _, instance in declared}, {"slot1", "default"})
        probe = (audit_wire.HERE / "src/rtx_radio_abi_probe.cpp").read_text()
        self.assertCountEqual(re.findall(r'"(android\.hardware\.radio\.[\w.]+/\w+)"', probe),
                              (f"{package}.{interface}/{instance}" for package, interface, instance in declared))
        self.assertNotIn(b"android.hardware.radio", overlays.merge_manifest(b'<manifest type="framework"></manifest>'))

    def test_incompatible_app_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            gsi = Path(tmp)
            apps = gsi / "system/system_ext/app"
            with self.assertRaises(ValueError):
                overlays.check_app_tree(gsi)
            apps.mkdir(parents=True)
            (apps / "Existing").mkdir()
            (apps / "Regular.apk").touch()
            overlays.check_app_tree(gsi)
            (apps / "Link").symlink_to("Existing")
            with self.assertRaises(ValueError):
                overlays.check_app_tree(gsi)
            (apps / "Link").unlink()
            (apps / "RtxBatteryGuard").mkdir()
            with self.assertRaises(ValueError):
                overlays.check_app_tree(gsi)
            overlays.check_app_tree(gsi, {"RtxWifiRegion"})
            (apps / "RtxWifiRegion").mkdir()
            with self.assertRaises(ValueError):
                overlays.check_app_tree(gsi, {"RtxWifiRegion"})
            with mock.patch("subprocess.check_output") as ls:
                ls.return_value = "/1/040755/0/0/.//\n/2/040755/0/0/Existing//\n"
                overlays.check_app_tree(gsi / "raw")
                ls.return_value += "/3/120777/0/0/Link//\n"
                with self.assertRaises(ValueError):
                    overlays.check_app_tree(gsi / "raw")

    def test_apk_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "candidate.apk"
            for size in (0, (4 << 20) + 1):
                path.write_bytes(bytes(size))
                with self.assertRaises(ValueError):
                    overlays.companion_apk(path, "RtxBatteryGuard")
            path.write_bytes(b"signed fixture")
            info = ("package: name='dev.rtx.batteryguard' versionCode='1'\n"
                    "uses-permission: name='android.permission.WRITE_SECURE_SETTINGS'\n")
            with mock.patch("subprocess.run") as verify, mock.patch("subprocess.check_output") as dump:
                dump.return_value = info
                self.assertEqual(overlays.companion_apk(path, "RtxBatteryGuard"), path.read_bytes())
                self.assertEqual(verify.call_args.args[0][:2], ["apksigner", "verify"])
                self.assertTrue(verify.call_args.kwargs["check"])
                for bad in (info.replace("batteryguard", "volumetile"),
                            info + "uses-permission: name='other'\n"):
                    dump.return_value = bad
                    with self.assertRaises(ValueError):
                        overlays.companion_apk(path, "RtxBatteryGuard")
                dump.return_value = info.replace("batteryguard", "wifiregion")
                self.assertEqual(overlays.companion_apk(path, "RtxWifiRegion"), path.read_bytes())
                for bad in (info, dump.return_value + "uses-permission: name='other'\n"):
                    dump.return_value = bad
                    with self.assertRaises(ValueError):
                        overlays.companion_apk(path, "RtxWifiRegion")
                verify.side_effect = subprocess.CalledProcessError(1, "apksigner")
                with self.assertRaises(subprocess.CalledProcessError):
                    overlays.companion_apk(path, "RtxBatteryGuard")


class RadioBridge(unittest.TestCase):
    @staticmethod
    def elf():
        # 三个程序头分别描述指令、动态表和 Android 解释器。
        buf = bytearray(512)
        buf[:7] = b"\x7fELF\x02\x01\x01"
        struct.pack_into("<HHIQQ", buf, 16, 3, 183, 1, 256, 64)
        struct.pack_into("<HHH", buf, 52, 64, 56, 3)
        interp = b"/system/bin/linker64\0"
        for i, (kind, start, size) in enumerate(((1, 0, 512), (2, 264, 16), (3, 280, len(interp)))):
            struct.pack_into("<II6Q", buf, 64 + 56 * i, kind, 5, start, start, 0, size, size, 8)
        buf[280:280 + len(interp)] = interp
        buf.extend(b"android.hardware.radio@1.4::IRadio\0android.hardware.radio.config@1.1::IRadioConfig\0")
        return bytes(buf)

    def test_radio_elf_rejects_wrong_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bridge"
            elf = self.elf()
            path.write_bytes(elf)
            self.assertEqual(boot.read_radio_bridge(path), elf)
            for offset, value in ((4, 1), (5, 2), (16, 2), (18, 62), (25, 0), (54, 8),
                                  (56, 255), (68, 4), (120, 0), (176, 0), (280, 0), (512, 0)):
                with self.subTest(offset=offset):
                    path.write_bytes(elf[:offset] + bytes([value]) + elf[offset + 1:])
                    with self.assertRaises(ValueError):
                        boot.read_radio_bridge(path)
            for data in (elf[:36], elf[:270], elf + b"__ndk1", elf.replace(b"Config", b"Broken")):
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    boot.read_radio_bridge(path)

    def test_check_overlays_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "radio"
            path.write_bytes(self.elf())
            argv = ["build_boot_img.py", "--check-overlays", "--gsi", tmp, "--mixer",
                    str(root / "mixer"), "--bt", str(root / "bt")]
            for name, data in {"system/etc/init/hw/init.rc": INIT, "system/build.prop": b"a=b",
                               "system/product/etc/build.prop": b"a=b", "bt": b"bt", "mixer": MIX,
                               "system/etc/vintf/manifest.xml": b'<manifest type="framework"></manifest>'}.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(data)
            for enabled in (False, True):
                option = ["--radio-bridge", str(path)] if enabled else []
                with mock.patch.object(sys, "argv", argv + option), \
                        mock.patch.object(patch_bt_scs, "patch", return_value=b"bt"), \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    boot.main()
                self.assertEqual(overlays.RADIO_BRIDGE in output.getvalue(), enabled)
            path.write_bytes(b"wrong")
            with mock.patch.object(sys, "argv", argv + option), self.assertRaises(ValueError):
                boot.main()

    def test_executable_archive(self):
        elf = self.elf()
        archive = gzip.decompress(boot.newc({overlays.RADIO_BRIDGE: elf}))
        name = b"bin/rtx_radio_hal_14_bridge\0"
        pos = archive.index(name)
        header = archive[pos - 110:pos]
        self.assertEqual(header[:6], b"070701")
        self.assertEqual(int(header[14:22], 16), 0o100755)
        self.assertEqual(int(header[54:62], 16), len(elf))
        start = (pos + len(name) + 3) & ~3
        self.assertEqual(archive[start:start + len(elf)], elf)

    def test_radio_manifest_and_init(self):
        src = b'<manifest type="framework"><!-- keep --></manifest>'
        self.assertNotIn(b"rtx_radio", overlays.edit_init(INIT))
        self.assertNotIn(b"android.hardware.radio", overlays.merge_manifest(src))
        merged = overlays.merge_manifest(src, radio=True)
        self.assertIn(b"<!-- keep -->", merged)
        nodes = ET.fromstring(merged).findall("hal")
        self.assertEqual(len(nodes), 4)
        self.assertCountEqual([(n.get("format"), n.findtext("name"), n.findtext("transport"),
                                n.findtext("fqname")) for n in nodes if "radio" in n.findtext("name")],
                              [("hidl", "android.hardware.radio", "hwbinder", "@1.4::IRadio/slot1"),
                               ("hidl", "android.hardware.radio.config", "hwbinder",
                                "@1.1::IRadioConfig/default")])
        rc = overlays.edit_init(INIT, radio=True).decode()
        service = "service rtx_radio_hal_14_bridge /system/lib64/hwasan/rtx_radio_hal_14_bridge\n"
        self.assertEqual(rc.count(service), 1)
        block = rc.split(service)[1].split("\n\n")[0]
        self.assertCountEqual([s.strip() for s in block.splitlines()], [
            "class hal", "user radio", "group radio", "seclabel u:r:hal_radio_default:s0",
            "interface android.hardware.radio@1.4::IRadio slot1",
            "interface android.hardware.radio@1.3::IRadio slot1",
            "interface android.hardware.radio.config@1.1::IRadioConfig default"])
        self.assertIn("service rtx_audio_hal_5_bridge ", rc)

    def test_radio_manifest_conflicts(self):
        for name, fmt in (("radio", "hidl"), ("radio.config", "hidl"), ("radio.sim", "aidl")):
            src = (f'<manifest type="framework"><hal format="{fmt}"><name>android.hardware.{name}'
                   '</name></hal></manifest>').encode()
            with self.assertRaisesRegex(ValueError, "Conflicting framework Radio"):
                overlays.merge_manifest(src, radio=True)

    def test_radio_registration_boundaries(self):
        src = audit_wire.HERE / "src"
        service = re.sub(r"\s+", "", (src / "service.cpp").read_text())
        self.assertNotIn("registerAsService(", service)
        self.assertIn('radio::V1_0::IRadio::tryGetService("slot1")', service)
        self.assertIn("radio::V1_2::IRadio::castFrom(base)", service)
        self.assertIn('config::V1_0::IRadioConfig::tryGetService("default")', service)
        self.assertIn("serviceDied(", service)
        self.assertIn("_exit(1)", service)
        self.assertEqual(service.count("->linkToDeath("), 2)
        self.assertLess(service.rindex("->linkToDeath("), service.index("->addWithChain("))
        self.assertEqual(re.findall(r'addWithChain\("([^"]+)",\w+,\{([^}]+)\}', service), [
            ("slot1", "radio::V1_4::IRadio::descriptor,radio::V1_3::IRadio::descriptor,IBase::descriptor"),
            ("default", "config::V1_1::IRadioConfig::descriptor,IBase::descriptor")])
        config = (src / "RadioConfig.cpp").read_text()
        self.assertNotIn("getService(", config)
        self.assertNotIn("lineage::", config)
        self.assertIn("mRadio->setDataAllowed(", config)
        self.assertIn("mConfig->setResponseFunctions(response, indication)", config)

    def test_versioned_symbols(self):
        text = """1: 0 0 FUNC GLOBAL DEFAULT UND memcpy@LIBC
2: 0 0 FUNC GLOBAL DEFAULT 12 memcpy@@LIBC
3: 0 0 FUNC GLOBAL DEFAULT 12 other@OLD
4: 0 0 FUNC GLOBAL HIDDEN 12 hidden
5: 0 0 FUNC WEAK DEFAULT UND optional"""
        with mock.patch.object(subprocess, "check_output", return_value=text):
            self.assertEqual(verify_elf.symbols("readelf", "dummy"),
                             ({"memcpy@LIBC", "optional"}, {"memcpy", "memcpy@LIBC", "other@OLD"}))

    def test_unresolved_radio_imports(self):
        dynamic = "(NEEDED) Shared library: [libexample.so]"
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(subprocess, "check_output", return_value=dynamic):
            for symbol, error in (("symbol@NEW", "无法解析"), ("__ndk1", "命名空间")):
                with mock.patch.object(verify_elf, "symbols", side_effect=[
                        ({symbol}, set()), (set(), {"symbol@OLD"})]), self.assertRaisesRegex(ValueError, error):
                    verify_elf.verify("readelf", Path("bridge"), Path(tmp), Path("system.img"))


class VendorModules(unittest.TestCase):
    @staticmethod
    def elf(name, release="4.14.84-perf", crc=7):
        # 仅包含解析器所需节的测试数据，不含可执行代码或有效签名。
        names = b"\0.shstrtab\0.modinfo\0__versions\0.symtab\0.strtab\0"
        info = f"name={name}\0vermagic={release} SMP modversions aarch64\0depends=\0".encode()
        data = bytearray(64)
        data[:6] = b"\x7fELF\x02\x01"
        struct.pack_into("<HH", data, 16, 1, 183)
        table = bytearray(64)
        for key, section, link in ((b".shstrtab", names, 0), (b".modinfo", info, 0),
                                   (b"__versions", struct.pack("<Q56s", crc, b"module_layout"), 0),
                                   (b".symtab", bytes(24), 5), (b".strtab", b"\0", 0)):
            table.extend(struct.pack("<IIQQQQIIQQ", names.index(key), 1, 0, 0,
                                     len(data), len(section), link, 0, 1, 0))
            data.extend(section)
        struct.pack_into("<Q", data, 40, len(data))
        struct.pack_into("<HHH", data, 58, 64, 6, 1)
        return bytes(data + table) + b"~Module signature appended~\n"

    def test_abi(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "kernel.release").write_text("4.14.84-perf\n")
            (root / "Module.symvers").write_text("0x7 module_layout vmlinux EXPORT_SYMBOL\n")
            (root / "external.symvers").touch()
            (root / "modules").mkdir()
            stock = {"audio_q6.ko": vendor.module(self.elf("q6_dlkm", "4.14.83-perf"))}
            ko = root / "modules/q6_dlkm.ko"
            with self.assertRaisesRegex(ValueError, "缺少"):
                vendor.validated(root, stock)
            for bad in (self.elf("q6_dlkm", crc=8), self.elf("q6_dlkm", "4.14.83-perf"),
                        self.elf("apr_dlkm"), self.elf("q6_dlkm")[:-1], b"bad"):
                ko.write_bytes(bad)
                with self.assertRaises(ValueError):
                    vendor.validated(root, stock)
            ko.write_bytes(self.elf("q6_dlkm"))
            with mock.patch.object(vendor, "verify_signatures") as verify:
                self.assertEqual(vendor.validated(root, stock), {"audio_q6.ko": ko.read_bytes()})
                verify.assert_called_once_with(root, {"q6_dlkm": ko.read_bytes()})

    def test_signature(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            key, cert = root / "key", root / "cert"
            data = self.elf("q6_dlkm").removesuffix(vendor.TRAILER)
            subprocess.run([vendor.OPENSSL, "req", "-new", "-x509", "-nodes", "-newkey", "rsa:2048",
                            "-subj", "/CN=RTX", "-keyout", key, "-out", cert], check=True, capture_output=True)
            der = subprocess.check_output([vendor.OPENSSL, "x509", "-in", cert, "-outform", "DER"])
            (root / "signing_key.x509").write_bytes(der)
            (root / "Image").write_bytes(b"RTX" + der)
            sig = subprocess.check_output([vendor.OPENSSL, "cms", "-sign", "-binary", "-noattr",
                                           "-nocerts", "-md", "sha512", "-signer", cert, "-inkey", key,
                                           "-outform", "DER"], input=data)
            signed = data + sig + struct.pack(">8sI", b"\0\0\2", len(sig)) + vendor.TRAILER
            vendor.verify_signatures(root, {"q6_dlkm": signed})
            for bad in (b"@" + signed[1:], data + vendor.TRAILER, signed[:-1]):
                with self.assertRaises(ValueError):
                    vendor.verify_signatures(root, {"q6_dlkm": bad})
            (root / "Image").write_bytes(b"RTX")
            with self.assertRaisesRegex(ValueError, "未嵌入"):
                vendor.verify_signatures(root, {"q6_dlkm": signed})

    def test_retire_texfat(self):
        mods = {"audio_mbhc.ko": vendor.Module("mbhc_dlkm", "", {"wcd_core_dlkm"}, {}),
                "audio_wcd_core.ko": vendor.Module("wcd_core_dlkm", "", set(), {})}
        idx = {"modules.dep": b"/vendor/lib/modules/audio_mbhc.ko: /vendor/lib/modules/texfat.ko\n"
                              b"/vendor/lib/modules/audio_wcd_core.ko:\n/vendor/lib/modules/texfat.ko:\n",
               "modules.alias": b"alias fs-texfat texfat # 1\nalias sound audio_wcd_core\n",
               "modules.load": b"texfat\naudio_wcd_core.ko\naudio_mbhc.ko\n"}
        result = vendor.indexes(idx, mods)
        self.assertNotIn(b"texfat", b"".join(result.values()))
        self.assertIn(b"audio_mbhc.ko: /vendor/lib/modules/audio_wcd_core.ko", result["modules.dep"])
        self.assertEqual(result["modules.load"], b"audio_wcd_core.ko\naudio_mbhc.ko\n")
        mods["audio_wcd_core.ko"].depends.add("texfat")
        with self.assertRaises(ValueError):
            vendor.indexes(idx, mods)
        keep = b"on boot\n    insmod /vendor/lib/modules/qca_cld3_wlan.ko\n"
        self.assertEqual(vendor.retire_texfat(keep + b"    insmod /vendor/lib/modules/texfat.ko x=1\n"), keep)
        with self.assertRaises(ValueError):
            vendor.retire_texfat(b"    exec -- /vendor/bin/modprobe texfat other\n")

    def test_wlan_target(self):
        data = b"pld_snoc_probe hif_snoc_enable_bus WCN3990_V1"
        info = vendor.Module("wlan", "", set(), {"__icnss_register_driver": 1, "icnss_wlan_enable": 2,
                                                 "icnss_ce_request_irq": 3})
        vendor.wlan_target(data, info)
        with self.assertRaises(ValueError):
            vendor.wlan_target(b"QCA6390", info)
        info.versions.clear()
        with self.assertRaises(ValueError):
            vendor.wlan_target(data, info)

    def test_mdm_guard(self):
        original = b'baseband=`getprop ro.baseband`\nstart vendor.mdm_helper\n'
        guarded = vendor.guard_mdm(original)
        with self.assertRaises(ValueError):
            vendor.guard_mdm(guarded)
        with tempfile.TemporaryDirectory() as temp:
            status = Path(temp) / "status"
            script = guarded.replace(b"/sys/module/rtx/parameters/sdx50m_reset_held", shlex.quote(str(status)).encode())
            for value in (None, "Y", "N"):
                if value:
                    status.write_text(value + "\n")
                result = subprocess.check_output(["sh"], input=(
                    b'getprop() { echo mdm; }\nstart() { echo "$1"; }\n' + script))
                self.assertEqual(result, b"" if value == "Y" else b"vendor.mdm_helper\n")

    def test_dependencies(self):
        mods = {"audio_q6.ko": vendor.Module("q6_dlkm", "", {"apr_dlkm"}, {}),
                "audio_apr.ko": vendor.Module("apr_dlkm", "", set(), {})}
        idx = {"modules.dep": b"/vendor/lib/modules/audio_q6.ko: /vendor/lib/modules/audio_apr.ko\n"
                              b"/vendor/lib/modules/audio_apr.ko:\n/vendor/lib/modules/wil6210.ko:\n",
               "modules.alias": b"alias wifi wil6210\nalias sound audio_apr\n"}
        result = vendor.indexes(idx, mods)
        self.assertNotIn("modules.load", result)
        self.assertNotIn(b"wil6210", result["modules.dep"])
        self.assertEqual(result["modules.alias"], b"alias sound audio_apr\n")
        idx["modules.load"] = b"# RTX\naudio_apr.ko\nwil6210.ko\naudio_q6.ko\n"
        self.assertEqual(vendor.indexes(idx, mods)["modules.load"], b"# RTX\naudio_apr.ko\naudio_q6.ko\n")
        idx["modules.load"] = b"audio_q6.ko\naudio_apr.ko\n"
        with self.assertRaises(ValueError):
            vendor.indexes(idx, mods)
        del idx["modules.load"]
        mods["audio_q6.ko"].depends.add("missing")
        with self.assertRaises(ValueError):
            vendor.indexes(idx, mods)

    @unittest.skipUnless(all(shutil.which(vendor.tool(t)) for t in ("debugfs", "e2fsck", "mke2fs")),
                         "未安装 e2fsprogs")
    def test_ext4_roundtrip(self):
        with tempfile.TemporaryDirectory(prefix="rtx test ") as tmp:
            root = Path(tmp)
            tree = root / "tree/lib/modules"
            tree.mkdir(parents=True)
            for name in [*vendor.DISABLED, "audio_q6.ko"]:
                (tree / name).write_bytes(b"old")
            source = root / "original.img"
            subprocess.run([vendor.tool("mke2fs"), "-q", "-t", "ext4", "-d", root / "tree",
                            "-F", source, "16M"], check=True, capture_output=True)
            fs = vendor.Ext4(source, root)
            path = vendor.DIRECTORY + "audio_q6.ko"
            fs.debug(f"ea_set {path} security.selinux u:object_r:vendor_file:s0", True)
            before = fs.metadata(path)
            original = hashlib.sha256(source.read_bytes()).digest()
            out = root / "new.img"
            with contextlib.redirect_stdout(io.StringIO()):
                vendor.repack(source, out, {path: b"new" * 4096}, {"audio_q6.ko"})
            self.assertEqual(vendor.Ext4(out, root).metadata(path), before)
            self.assertEqual(hashlib.sha256(source.read_bytes()).digest(), original)
            with self.assertRaises(ValueError):
                vendor.repack(source, out, {}, set())
            with self.assertRaises(ValueError):
                vendor.repack(source, source, {}, set())
            with self.assertRaises(ValueError):
                vendor.repack(source, root / "bad.img", {}, {"unknown.ko"})
            self.assertFalse((root / "bad.img").exists())


class Services(unittest.TestCase):
    """Run the shipping shell logic against disposable files and fake Android commands."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name, value=""):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(value) + "\n")

    def shell(self, source):
        return subprocess.run(["sh", "-c", source], cwd=self.root, timeout=10, check=True,
                              env={"PATH": "/usr/bin:/bin"}, text=True, stdout=subprocess.PIPE).stdout

    def script(self, name):
        source = (overlays.OVERLAY / "scripts" / f"rtx_{name}.sh").read_text()
        source = re.sub(r"^PATH=.*$", "", source, flags=re.M).replace("/system/bin/", "")
        return re.sub(r"(?<![\w.])/(?:sys|proc|data|dev/block)/", r".\g<0>", source)

    def test_radio_staging(self):
        init = (overlays.OVERLAY / "init").read_text()
        body = init[init.index("if [ -f /bin/rtx_radio"):init.index("if [ -f /bin/rtx_adb")]
        script = 'ram=ram; fail() { exit 11; }\n' + body.replace("/bin/", "bin/")
        target = self.root / "ram" / overlays.RADIO_BRIDGE
        target.parent.mkdir()
        self.shell(script)
        self.assertFalse(target.exists())
        self.write("bin/" + overlays.RADIO_BRIDGE, "bridge")
        self.shell(script)
        self.assertEqual(target.read_bytes(), b"bridge\n")
        self.assertEqual(target.stat().st_mode & 0o777, 0o755)

    def test_app_mounts(self):
        init = (overlays.OVERLAY / "init").read_text()
        body = init[init.index("if [ -f /bin/RtxBatteryGuard"):init.index("for fs in /sys")]
        body = body.replace("/newroot/", "newroot/").replace("/bin/", "bin/")
        # Emulate a saved bind tree and an empty tmpfs. Record each child bind.
        stub = """
ram=ram
fail() { exit 11; }
mount() {
    if [ "$2" = tmpfs ]; then mv "$apps" original && mkdir "$apps"
    elif [ "$4" = ram/sysext_app_orig ]; then cp -R "$3/." "$4/"
    else echo "$4"; fi
}
"""
        self.assertEqual(self.shell(stub + body), "")
        base = self.root
        for index, (guard, wifi) in enumerate(((True, False), (False, True), (True, True))):
            self.root = base / str(index)
            self.write("ram/placeholder")
            apps = "newroot/system/system_ext/app/"
            for child in ("One/base.apk", "Two Words/extra.apk", "Standalone.apk", ".hidden/file"):
                self.write(apps + child)
            scripts = {"rtx_battery_guard_grant": guard, "rtx_wifi_region": wifi, "rtx_wifi_region_grant": wifi}
            packages = {"RtxBatteryGuard": guard, "RtxWifiRegion": wifi}
            for name, enabled in packages.items():
                if enabled:
                    self.write("bin/" + name + ".apk", name)
            for name, enabled in scripts.items():
                if enabled:
                    self.write("bin/" + name + ".sh", name)
            self.assertCountEqual(self.shell(stub + body).splitlines(),
                                  [apps + n for n in ("One", "Two Words", "Standalone.apk", ".hidden")])
            for name, enabled in packages.items():
                apk = self.root / apps / name / (name + ".apk")
                self.assertEqual(apk.exists(), enabled)
                if enabled:
                    self.assertEqual(apk.read_text(), name + "\n")
                    self.assertEqual(apk.stat().st_mode & 0o777, 0o644)
            for name, enabled in scripts.items():
                script = self.root / "ram" / (name + ".sh")
                self.assertEqual(script.exists(), enabled)
                if enabled:
                    self.assertEqual(script.stat().st_mode & 0o777, 0o755)

    def test_grant(self):
        stub = """
timeout() { shift; "$@"; }
pm() {
    if [ "$1" = path ]; then echo "package:$location"
    else echo "$@" >>calls; fi
}
dumpsys() { [ -f calls ] && echo "$PERM: granted=true"; }
sleep() { :; }
setprop() { echo "$2"; }
"""
        source = stub + self.script("battery_guard_grant")
        for result in ("granted", "already-granted"):
            self.assertEqual(self.shell("location=/system_ext/app/RtxBatteryGuard/RtxBatteryGuard.apk\n"
                                        + source).strip(), result)
        with self.assertRaises(subprocess.CalledProcessError):
            self.shell("location=/data/app/other/base.apk\n" + source)
        self.assertEqual((self.root / "calls").read_text().splitlines(),
                         ["grant --user 0 dev.rtx.batteryguard android.permission.WRITE_SECURE_SETTINGS"])

    def test_adb_key_enrollment(self):
        pub = self.root / "system/lib64/hwasan/rtx_adb_host.pub"
        pub.parent.mkdir(parents=True)
        pub.write_bytes(ADB_KEY + b"\n")
        keys = self.root / "data/misc/adb/adb_keys"
        keys.parent.mkdir(parents=True)
        keys.write_bytes(b"oldKey comment")
        source = "chown() { [ \"$1\" = system:shell ]; }\n" + self.script("adb_enroll")
        source = source.replace("/system/lib64/", "./system/lib64/")
        for _ in range(2):
            self.shell(source)
            self.assertEqual(keys.read_bytes(), b"oldKey comment\n" + ADB_KEY + b"\n")
            self.assertEqual(keys.stat().st_mode & 0o777, 0o640)
        self.assertEqual(list(keys.parent.iterdir()), [keys])
        keys.unlink()
        keys.symlink_to(pub)
        with self.assertRaises(subprocess.CalledProcessError):
            self.shell(source)
        self.assertTrue(keys.is_symlink())

    def test_wifi_grant(self):
        source = """
pm() {
    if [ "$1" = path ]; then echo "package:$location"
    else echo "$@" >>calls; fi
}
dumpsys() { [ -f calls ] && echo "$PERM: granted=true"; }
sleep() { :; }
setprop() { echo "$1=$2"; }
""" + self.script("wifi_region_grant")
        prop = "rtx.wifiregion.grant="
        bad = self.shell("location=/data/app/other/base.apk\n" + source).splitlines()
        self.assertEqual(bad, [prop + "path-pending"] * 12 + [prop + "path-mismatch"])
        self.assertFalse((self.root / "calls").exists())
        exact = "location=/system/system_ext/app/RtxWifiRegion/RtxWifiRegion.apk\n"
        for result in ("granted", "already-granted"):
            self.assertEqual(self.shell(exact + source).strip(), prop + result)
        self.assertEqual((self.root / "calls").read_text().splitlines(),
                         ["grant dev.rtx.wifiregion android.permission.WRITE_SECURE_SETTINGS"])

    def wifi(self, changes="", config="CN", driver="CN", edge=2482, rc=0):
        self.write("sys/class/net/wlan0/flags", "0x1003")
        source = f"config={config}; driver={driver}; edge={edge}; result={rc}\n" + """
generation=1
tick=0
stat() { echo "$generation"; }
settings() { echo "$@" >>reads; echo "$config"; }
cmd() {
    echo "$@" >>calls
    case "$2" in
        force-country-code) return "$result" ;;
        get-country-code) echo "Wifi Country Code = $driver" ;;
    esac
}
iw() {
    echo "phy#0"
    echo "country ${radio:-$driver}:"
    echo "    (2402 - $edge @ 40)"
    echo "phy#1"
    echo "    (2402 - 2494 @ 40)"
}
dumpsys() { echo 'SupportedChannelListIn24g[1,2,3,4,5,6,7,8,9,10,11]'; }
setprop() { [ "$1" = rtx.wifi.region.state ] || exit 13; echo "$2"; }
sleep() {
    [ "$1" = 2 ] || return 0
    tick=$((tick+1))
    case "$tick" in
""" + changes + """
        *) exit 0 ;;
    esac
}
""" + self.script("wifi_region")
        return self.shell(source).splitlines()

    def test_wifi_country_list(self):
        path = overlays.ROOT / "apps/rtx-wifi-region/src/dev/rtx/wifiregion/RegionState.java"
        java = path.read_text().split("COUNTRIES = Set.of(", 1)[1].split(".split(", 1)[0]
        codes = re.findall(r"\b[A-Z]{2}\b", java)
        self.assertEqual(len(set(codes)), 249)
        self.assertEqual(self.script("wifi_region").split("COUNTRIES='")[1].split("'")[0].split(), codes)

    def test_wifi_state_and_reapply(self):
        states = self.wifi("""
        1) : ;;
        2) echo 0x1002 > "$WLAN_FLAGS" ;;
        3) : ;;
        4) echo 0x1003 > "$WLAN_FLAGS" ;;
        5) config=JP; driver=JP; edge=2494; generation=2 ;;
        6) config=ZZ; driver=US; edge=2472; generation=3 ;;
""")
        self.assertEqual(states[:2], ["pending:cfg=CN:active=UNKNOWN:ch24=UNKNOWN:err=none",
                                      "override:cfg=CN:active=CN:ch24=1-13:err=none"])
        self.assertEqual(states[2], "error:cfg=CN:active=UNKNOWN:ch24=UNKNOWN:err=wifi_off")
        self.assertEqual(states[3:5], states[:2])
        self.assertEqual(states[6], "override:cfg=JP:active=JP:ch24=1-14:err=none")
        self.assertEqual(states[-1], "auto:cfg=AUTO:active=US:ch24=1-11:err=none")
        self.assertEqual((self.root / "reads").read_text().splitlines(), ["get global rtx_wifi_country_code"] * 3)
        calls = (self.root / "calls").read_text().splitlines()
        self.assertEqual(calls.count("wifi force-country-code enabled CN"), 2)
        self.assertIn("wifi force-country-code enabled JP", calls)
        self.assertIn("wifi force-country-code disabled", calls)
        self.assertEqual(calls.count("wifi start-scan"), 4)

    def test_wifi_failures(self):
        self.assertTrue(self.wifi(rc=1)[-1].endswith("err=apply_failed"))
        self.assertTrue(self.wifi(driver="US")[-1].endswith("err=verify_timeout"))
        mismatch = self.wifi("        1) radio=US; generation=2; config=FR ;;")
        self.assertEqual(mismatch[-1], "error:cfg=FR:active=UNKNOWN:ch24=UNKNOWN:err=verify_timeout")
        for cfg in ("null", "AUTO", "00", "zz"):
            self.assertEqual(self.wifi(config=cfg)[-1], "auto:cfg=AUTO:active=CN:ch24=1-13:err=none")

    def test_zram(self):
        self.write("dev/block/zram0")
        self.write("sys/block/zram0/disksize", 1073741824)
        self.write("sys/block/zram0/comp_algorithm", "[lzo] lz4")
        self.write("proc/swaps", "./dev/block/zram0\tpartition 1048572 1024 1")
        self.write("proc/meminfo", "MemAvailable: 262144 kB")
        self.write("proc/sys/vm/swappiness", 190)
        source = """
getprop() { echo 1; }
setprop() { echo "$2"; }
sleep() { :; }
swapoff() { echo off >>calls; : > proc/swaps; echo 0 > "$SYS/disksize"; }
mkswap() { echo format >>calls; }
swapon() {
    echo on >>calls
    echo "$ZDEV partition 2621436 0 32758" > proc/swaps
    echo "[lz4]" > "$SYS/comp_algorithm"
}
""" + self.script("zram_tune").replace('! -b "$ZDEV"', '! -f "$ZDEV"')
        self.assertIn("deferred", self.shell(source))
        self.assertFalse((self.root / "calls").exists())
        self.write("proc/meminfo", "MemAvailable: 263168 kB")
        self.assertIn("active size=2684354560 algo=lz4 swap_kb=2621436 swappiness=120", self.shell(source))
        self.assertIn("already size=2684354560", self.shell(source))
        self.assertEqual((self.root / "calls").read_text(), "off\nformat\non\n")

    def charge(self, changes="", last=0, now=1800000000):
        self.write("sys/class/power_supply/usb/online", 1)
        for key, value in {"capacity": 70, "battery_charging_enabled": 0, "status": "Not charging"}.items():
            self.write("sys/class/power_supply/battery/" + key, value)
        self.write("proc/sys/vm/swappiness", 190)
        self.write("data/misc/rtx_battery/last_full_epoch", last)
        self.write("rtx_charge_maint_now", 0)
        source = f"clock={now}\n" + """
renice() { :; }
ionice() { :; }
getprop() { echo null; }
date() { echo "$clock"; }
stat() { echo "$generation"; }
settings() {
    if [ "$1" = get ]; then echo "$3" >>reads; cat "$3" || echo null
    else echo "$4" > "$3"; fi
}
setprop() { echo "$2"; }
generation=1
tick=0
sleep() {
    case "$1" in
        3) return ;;
        0.2) cp "$CTRLF" "$CHGF"; return ;;
    esac
    tick=$((tick+1))
    case "$tick" in
""" + changes + """
        *) exit 0 ;;
    esac
}
""" + self.script("charge_limit")
        return self.shell(source).splitlines()

    def test_charge_hysteresis_and_cache(self):
        states = self.charge("""
        1) echo 66 > "$CAPF" ;;
        2) echo 65 > "$CAPF" ;;
        3) echo 0 > "$USBF" ;;
        4) echo 1 > "$USBF"; echo 100 > rtx_charge_limit; generation=2 ;;
""")
        self.assertIn("hold:lim=70:res=65:pt=1:cap=70:chg=0:maint=0:last=1800000000:days=14", states)
        self.assertEqual([s.split(":")[0] for s in states], ["hold", "hold", "charge", "idle", "disabled"])
        self.assertEqual((self.root / "proc/sys/vm/swappiness").read_text().strip(), "120")
        self.assertEqual(len((self.root / "reads").read_text().splitlines()), 6)

    def test_auto_maintenance_and_cancel(self):
        states = self.charge("""
        1) echo 0 > rtx_charge_maint_now; generation=2 ;;
""", last=1800000000 - 14 * 86400)
        self.assertTrue(states[0].startswith("maint:lim=100"))
        self.assertIn("hold:lim=70", states[1])
        self.assertIn("last=1800000000", states[1])

    def test_manual_maintenance(self):
        states = self.charge("""
        1) echo 1 > rtx_charge_maint_now; generation=2 ;;
        2) echo 0 > rtx_charge_maint_now; generation=3 ;;
        3) echo 1 > rtx_charge_maint_now; generation=4 ;;
        4) echo 100 > "$CAPF"; echo Full > "$STATUSF"; clock=1800000600 ;;
""")
        self.assertEqual([s.split(":")[0] for s in states], ["hold", "maint", "hold", "maint", "hold"])
        self.assertIn("last=1800000600", states[-1])
        self.assertEqual((self.root / "rtx_charge_maint_now").read_text().strip(), "0")

    def test_dwell_completion(self):
        states = self.charge("""
        1) echo 100 > "$CAPF"; echo 1 > rtx_charge_maint_now; generation=2 ;;
        2) clock=1800000599 ;;
        3) clock=1800000600 ;;
""")
        self.assertIn("maint:lim=100", states[1])
        self.assertIn("last=1800000600", states[-1])
        self.assertTrue(states[-1].startswith("hold:"))

    def test_maintenance_disabled(self):
        self.write("rtx_charge_maint_days", 0)
        states = self.charge(last=1800000000 - 30 * 86400)
        self.assertIn("hold:lim=70", states[0])
        self.assertIn("days=0", states[0])

    def test_epoch_and_invalid_capacity(self):
        for last in ("1700000000000", "6044967296", "2147483648", "invalid", "0100000000"):
            self.assertIn("last=1800000000", self.charge(last=last)[0])
        self.assertIn("last=2147483647", self.charge(now=2147483647)[0])
        self.assertIn("last=0", self.charge(now=2147483648)[0])
        self.assertTrue(self.charge('        1) echo bad > "$CAPF" ;;')[-1].startswith("error:"))


if __name__ == "__main__":
    unittest.main()
