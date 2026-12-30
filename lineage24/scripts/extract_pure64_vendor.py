#!/usr/bin/env python3
"""从只读原厂目录或原始 ext4 镜像生成可审计的纯 64 位用户空间。"""
import argparse
import collections
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

DEAD = re.compile(r"wigig|wil6210|msm_11ad_proxy|ssgqmigd|ssgtzd|wifidisplayhalservice|"
                  r"vendor\.qti\.hardware\.(?:scve\.|vibrator@1\.2-service)|android\.hardware\.(?:audio@2\.0|"
                  r"camera\.provider@2\.4-external|cas@1\.0|configstore@1\.1|"
                  r"light@2\.0|media\.omx@1\.0|memtrack@1\.0)-service", re.I)
REPLACED = {"etc/permissions/handheld_core_hardware.xml", "etc/permissions/android.hardware.fingerprint.xml",
            "etc/permissions/android.hardware.ethernet.xml", "etc/permissions/android.hardware.location.gps.xml",
            "etc/permissions/android.hardware.screen.landscape.xml", "etc/permissions/android.hardware.audio.output.xml",
            "etc/init/manifest_sku.rc", "etc/fs_config_dirs", "etc/fs_config_files",
            "etc/passwd", "etc/group", "build.prop", "default.prop", "etc/fstab.htc_rtx", "etc/fstab.qcom",
            "etc/init/hw/init.htc_rtx.rc", "etc/seccomp_policy/mediacodec.policy",
            "etc/audio_policy_configuration.xml", "etc/media_codecs.xml", "etc/pnp.xml",
            "bin/toybox_vendor", "bin/toolbox", "bin/grep", "bin/awk", "bin/sh", "bin/logwrapper", "bin/dumpsys",
            "bin/hw/android.hardware.configstore@1.1-service", "bin/hw/android.hardware.light@2.0-service",
            "bin/hw/android.hardware.memtrack@1.0-service", "bin/hw/vendor.qti.hardware.vibrator@1.2-service",
            "lib64/hw/camera.qcom.so",
            # 以下路径由 LineageOS 24.0 / AOSP Soong 原生模块直接构建安装，禁止与 PRODUCT_COPY_FILES 冲突：
            "bin/cplay", "bin/hostapd_cli", "bin/hw/android.hardware.boot@1.0-service",
            "bin/hw/android.hardware.drm@1.0-service", "bin/hw/android.hardware.graphics.composer@2.2-service",
            "bin/hw/android.hardware.sensors@1.0-service", "bin/hw/android.hardware.thermal@1.0-service",
            "bin/hw/android.hardware.usb@1.0-service", "bin/hw/hostapd", "bin/hw/wpa_supplicant",
            "bin/vndservice", "bin/vndservicemanager", "etc/NOTICE.xml.gz",
            "etc/init/android.hardware.boot@1.0-service.rc", "etc/init/android.hardware.drm@1.0-service.rc",
            "etc/init/android.hardware.graphics.composer@2.2-service.rc",
            "etc/init/android.hardware.sensors@1.0-service.rc", "etc/init/android.hardware.thermal@1.0-service.rc",
            "etc/init/android.hardware.usb@1.0-service.rc", "etc/init/hostapd.android.rc",
            "etc/init/vndservicemanager.rc", "etc/mkshrc", "etc/wifi/wpa_supplicant.conf",
            "lib64/android.hidl.base@1.0.so", "lib64/camera.device@1.0-impl.so", "lib64/camera.device@3.2-impl.so",
            "lib64/camera.device@3.3-impl.so", "lib64/camera.device@3.4-external-impl.so",
            "lib64/camera.device@3.4-impl.so", "lib64/hw/android.hardware.audio.effect@2.0-impl.so",
            "lib64/hw/android.hardware.audio.effect@4.0-impl.so", "lib64/hw/android.hardware.audio@2.0-impl.so",
            "lib64/hw/android.hardware.audio@4.0-impl.so", "lib64/hw/android.hardware.boot@1.0-impl.so",
            "lib64/hw/android.hardware.broadcastradio@1.0-impl.so",
            "lib64/hw/android.hardware.camera.provider@2.4-impl.so", "lib64/hw/android.hardware.drm@1.0-impl.so",
            "lib64/hw/android.hardware.renderscript@1.0-impl.so", "lib64/hw/android.hardware.sensors@1.0-impl.so",
            "lib64/hw/android.hardware.thermal@1.0-impl.so", "lib64/hw/audio.primary.default.so",
            "lib64/hw/audio.r_submix.default.so", "lib64/hw/audio.usb.default.so", "lib64/hw/gralloc.default.so",
            "lib64/hw/local_time.default.so", "lib64/hw/power.default.so", "lib64/hw/vibrator.default.so",
            "lib64/libalsautils.so", "lib64/libcld80211.so", "lib64/libdrm.so", "lib64/libeffects.so",
            "lib64/libeffectsconfig.so", "lib64/libhwc2on1adapter.so", "lib64/libhwc2onfbadapter.so",
            "lib64/libhwminijail.so", "lib64/libjson.so", "lib64/libkeystore-engine-wifi-hidl.so",
            "lib64/libkeystore-wifi-hidl.so", "lib64/libnbaio_mono.so", "lib64/libnetfilter_conntrack.so",
            "lib64/libnfnetlink.so", "lib64/libreference-ril.so", "lib64/libril.so", "lib64/librilutils.so",
            "lib64/libtinycompress.so", "lib64/libtinyxml.so", "lib64/libwifi-hal-qcom.so", "lib64/libwifi-hal.so",
            "lib64/libwpa_client.so", "lib64/mediacas/libclearkeycasplugin.so",
            "lib64/mediadrm/libdrmclearkeyplugin.so", "lib64/soundfx/libaudiopreprocessing.so",
            "lib64/soundfx/libbundlewrapper.so", "lib64/soundfx/libdownmix.so", "lib64/soundfx/libdynproc.so",
            "lib64/soundfx/libeffectproxy.so", "lib64/soundfx/libldnhncr.so", "lib64/soundfx/libreverbwrapper.so",
            "lib64/soundfx/libvisualizer.so", "lib64/vendor.display.config@1.0.so",
            "lib64/vendor.display.config@1.1.so", "lib64/vendor.display.config@1.2.so",
            "lib64/vendor.display.config@1.3.so", "lib64/vendor.display.config@1.4.so",
            "lib64/vendor.display.config@1.5.so", "lib64/vendor.display.config@1.6.so",
            "lib64/vendor.display.config@1.7.so", "lib64/vendor.display.config@1.8.so",
            "lib64/vendor.qti.hardware.camera.device@1.0.so",
            "lib64/vendor.qti.hardware.perf@1.0.so", "lib64/vendor.qti.hardware.wifi.hostapd@1.0.so",
            "lib64/vendor.qti.hardware.wifi.supplicant@2.0.so", "lib64/vendor.qti.hardware.wifi@1.0.so"}
# 这些接口由设备树或原生 AIDL 服务声明，避免两个清单同时注册或保留已废弃接口。
OWNED = {"android.hardware." + s for s in (
    "audio", "audio.effect", "camera.provider", "cas", "configstore", "light",
    "media.omx", "memtrack", "gnss", "radio", "radio.config",
    "tetheroffload.config", "tetheroffload.control", "usb", "vibrator",
    "wifi.hostapd", "wifi.supplicant")} | {
    "vendor.qti.hardware.wifi.hostapd", "vendor.qti.hardware.wifi.supplicant"}


def elf(path):
    with path.open("rb") as f:
        h = f.read(5)
    if h[:4] != b"\x7fELF":
        return 0
    if h[4:] not in (b"\1", b"\2"):
        raise ValueError(f"无法判断 ELF 位数：{path}")
    return h[4] * 32


def clean_rc(text, removed):
    # 以完整逻辑行和服务段为单位处理，避免遗留续行、用户组或触发器，并剔除 Android 17 init 已移除的私有指令。
    result = []
    skip = False
    for line in re.split(r"(?<!\\)\n", text.replace("\r\n", "\n")):
        header = re.match(r"^\s*(service|on|import)\s+", line)
        dead = DEAD.search(line) or any(p in line for p in removed)
        if header:
            skip = bool(dead)
        if skip or dead:
            continue
        if re.match(r"^\s*(?:cgroup\s+|restorecon_recursive_force\s+|load_system_props\b|chown\s+vte\s+)", line):
            continue
        line = re.sub(r"^(\s*(?:chown|chmod)\b.+?)\s+-p\s+\S+\s*$", r"\1", line)
        line = re.sub(r"\bnet_bt_stack\b", "", line)
        line = re.sub(r"\bgesture_motion\b", "system", line)
        result.append(line)
    return "\n".join(result).rstrip() + "\n"


def clean_xml(text):
    # 将高通置于注释后的 <?xml ...?> 声明移回首行以满足 xmllint 规范。
    m = re.search(r"^\s*(<\?xml[^?]*\?>)\s*$", text, re.M)
    if m and m.start() > 0:
        decl = m.group(1)
        rest = (text[:m.start()] + text[m.end():]).lstrip("\r\n")
        return decl + "\n" + rest
    return text


def clean_manifest(path):
    root = ET.parse(path).getroot()
    for child in list(root):
        name = child.findtext("name", "")
        if (child.tag != "hal" or name in OWNED or DEAD.search(name)
                or name == "com.qualcomm.qti.wifidisplayhal"):
            root.remove(child)
    for transport in root.findall("hal/transport"):
        if transport.text == "passthrough":
            transport.set("arch", "64")
    root.attrib.pop("target-level", None)
    ET.ElementTree(root).write(path, encoding="utf-8")


def data_payload(rel):
    # 只对已知外设载荷保留原始字节，绝不把普通程序当成固件重新安装。
    return bool(re.fullmatch(r"firmware/(?:[^/]+/)*[^/]+\.(?:mdt|b\d\d|elf|mbn|sig)|"
                             r"mbn/mcfg/.+/mcfg_sw\.mbn|etc/face3d/qcnn_concat_file_model-0324_2_encrypted", rel))


def generate(root, paths, packed):
    bp = ["// 此文件由提取器生成，禁止手工修改。\n"]
    packages = []
    copy_files = []
    if packed:
        (root / "unpack.py").write_text(
            'import gzip, pathlib, sys\n'
            'pathlib.Path(sys.argv[2]).write_bytes(gzip.decompress(pathlib.Path(sys.argv[1]).read_bytes()))\n')
        bp.append('python_binary_host { name: "rtx_unpack", main: "unpack.py", srcs: ["unpack.py"], }')
    for rel in sorted(paths):
        p = Path(rel)
        # 旧版策略、预优化包及整机配置只保留作比对，不覆盖新构建产物。
        if rel in REPLACED or rel.startswith(("etc/permissions/android.hardware.camera.", "app/",
                                              "overlay/", "etc/selinux/", "etc/vintf/", "rfs/")):
            continue
        if rel.startswith("bin/") and paths[rel] in ("toybox_vendor", "toolbox", "grep"):
            continue
        name = "rtx_blob_" + hashlib.sha256(rel.encode()).hexdigest()[:20]
        if paths[rel] is not None or rel.endswith("/rtx_mount"):
            target = paths[rel] if paths[rel] is not None else ".empty"
            packages.append(name)
            bp.append(f'install_symlink {{ name: "{name}", soc_specific: true, '
                      f'installed_location: "{rel}", symlink_target: {json.dumps(target)}, }}')
            continue
        if rel not in packed:
            copy_files.append(f"    vendor/htc/rtx/proprietary/{rel}:$(TARGET_COPY_OUT_VENDOR)/{rel}")
            continue
        src = "proprietary/" + rel
        bp.append(f'genrule {{ name: "{name}_raw", tools: ["rtx_unpack"], '
                  f'srcs: ["{src}.gz"], out: ["{p.name}"], '
                  'cmd: "$(location rtx_unpack) $(in) $(out)", }')
        if rel.startswith("firmware/"):
            sub = p.parent.relative_to("firmware").as_posix()
            sub_prop = f' sub_dir: "{sub}",' if sub != "." else ""
            packages.append(name)
            bp.append(f'prebuilt_firmware {{ name: "{name}", soc_specific: true, '
                      f'src: ":{name}_raw", filename: "{p.name}",{sub_prop} }}')
        elif rel.startswith("etc/"):
            sub = p.parent.relative_to("etc").as_posix()
            sub_prop = f' sub_dir: "{sub}",' if sub != "." else ""
            packages.append(name)
            bp.append(f'prebuilt_etc {{ name: "{name}", soc_specific: true, '
                      f'src: ":{name}_raw", filename: "{p.name}",{sub_prop} }}')
        else:
            fw_name = "rtx_blob_" + hashlib.sha256((rel + ":fw").encode()).hexdigest()[:20]
            sub = "_rtx_payload/" + p.parent.as_posix()
            packages.extend([fw_name, name])
            bp.append(f'prebuilt_firmware {{ name: "{fw_name}", soc_specific: true, '
                      f'src: ":{name}_raw", filename: "{p.name}", sub_dir: "{sub}", }}')
            bp.append(f'install_symlink {{ name: "{name}", soc_specific: true, '
                      f'installed_location: "{rel}", symlink_target: "/vendor/firmware/{sub}/{p.name}", }}')
    (root / "Android.bp").write_text("\n".join(bp) + "\n")
    mk_lines = ["# 由提取器生成，安装原厂文件与链接。"]
    mk_lines.extend(f"PRODUCT_PACKAGES += {n}" for n in packages)
    if copy_files:
        mk_lines.append("PRODUCT_COPY_FILES += \\")
        mk_lines.append(" \\\n".join(copy_files))
    (root / "rtx-vendor.mk").write_text("\n".join(mk_lines) + "\n")
    (root / "BoardConfigVendor.mk").write_text(
        "# 保留未被设备树替代的原厂接口，允许直接复制已审计的原厂 64 位 ELF。\n"
        "BUILD_BROKEN_ELF_PREBUILT_PRODUCT_COPY_FILES := true\n" +
        ("DEVICE_MANIFEST_FILE += vendor/htc/rtx/proprietary/etc/vintf/manifest.xml\n"
         if "etc/vintf/manifest.xml" in paths else ""))


def extract(src, root):
    out = root / "proprietary"
    out.mkdir()
    files = {}
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src).as_posix()
        if not re.fullmatch(r"[a-zA-Z0-9_+@./=-]+", rel) or p.name in ("Android.bp", "Android.mk"):
            raise ValueError(f"不支持的构建路径：{rel}")
        if p.is_symlink():
            files[rel] = (p, None)
        elif p.is_file():
            files[rel] = (p, elf(p))
        elif not p.is_dir():
            raise ValueError(f"无法处理特殊文件：{rel}")
    if not files:
        raise ValueError("未读取到文件")
    removed = {"/vendor/" + r for r, (_, bits) in files.items() if bits == 32 and r.startswith("bin/")}
    paths, packed, excluded = {}, {}, {}
    counts = collections.Counter()
    original = 0
    for rel, (p, bits) in files.items():
        dest = out / rel
        if bits is not None:
            original += p.stat().st_size
            counts[bits] += 1
        if DEAD.search(p.name) and ("wigig" in p.name.lower() or p.suffix in (".ko", ".rc")):
            excluded[rel] = "停用的服务或模块"
            continue
        if rel.startswith("lib/") and re.search(r"\.so(?:\.|$)", p.name):
            excluded[rel] = "旧库目录"
            continue
        if bits == 32 and not data_payload(rel):
            excluded[rel] = "ELF32"
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        if bits is None:
            target = os.readlink(p)
            if not re.fullmatch(r"[a-zA-Z0-9_+@./=-]+", target) or ".." in Path(target).parts:
                raise ValueError(f"链接目标异常：{rel}")
            local = target[8:] if target.startswith("/vendor/") else (p.parent.relative_to(src) / target).as_posix()
            if DEAD.search(target) or files.get(local, (None, 0))[1] == 32:
                excluded[rel] = "目标已移除"
                continue
            dest.symlink_to(target)
            paths[rel] = target
            continue
        if bits == 32:
            data = p.read_bytes()
            dest = Path(str(dest) + ".gz")
            if rel + ".gz" in files:
                raise ValueError(f"载荷路径冲突：{rel}")
            with dest.open("xb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as z:
                z.write(data)
            if gzip.decompress(dest.read_bytes()) != data:
                raise ValueError(f"无法还原：{rel}")
            packed[rel] = hashlib.sha256(data).hexdigest()
        elif p.suffix == ".rc":
            content = clean_rc(p.read_text(), removed)
            if not any(l.strip() and not l.lstrip().startswith("#") for l in content.splitlines()):
                excluded[rel] = "空启动文件"
                continue
            dest.write_text(content)
        elif rel in ("lib/modules/modules.alias", "lib/modules/modules.dep"):
            dest.write_text("".join(l for l in p.read_text().splitlines(True) if not DEAD.search(l)))
        elif rel == "etc/vintf/manifest.xml":
            shutil.copyfile(p, dest)
            clean_manifest(dest)
        elif rel == "etc/a2dp_audio_policy_configuration.xml":
            # 版本 7 的列表属性改用空格分隔，路由名中的逗号不动。
            dest.write_text(clean_xml(re.sub(r'(?:samplingRates|channelMasks)="[^"]*"',
                                             lambda m: m[0].replace(",", " "), p.read_text())))
        elif p.suffix == ".xml" and rel != "etc/pnp.xml":
            dest.write_text(clean_xml(p.read_text()))
        elif rel == "build.prop":
            dest.write_text(re.sub(r"(?m)^(ro\.vendor\.product\.cpu\.abilist)(32)?=.*$",
                                   lambda m: m[1] + ("32=" if m[2] else "=arm64-v8a"), p.read_text()))
        elif rel == "default.prop":
            dest.write_text(re.sub(r"(?m)^ro\.zygote=.*$", "ro.zygote=zygote64", p.read_text()))
        else:
            shutil.copyfile(p, dest)
        dest.chmod(0o755 if rel.startswith("bin/") else 0o644)
        paths[rel] = None
    for mount in ("firmware_mnt", "dsp", "bt_firmware"):
        if (src / mount).is_dir() and not (src / mount).is_symlink() and not (out / mount).exists():
            (out / mount).mkdir()
            (out / mount / "rtx_mount").touch()
            paths[mount + "/rtx_mount"] = None
    generate(root, paths, packed)
    actual = [p for p in out.rglob("*") if not p.is_symlink() and p.is_file()]
    verified = collections.Counter(elf(p) for p in actual)
    if verified[32]:
        raise ValueError("输出仍有 ELF32 文件")
    report = dict(elf64_kept=verified[64], elf32_removed=counts[32], elf32_remaining=verified[32],
                  elf32_discarded=counts[32] - len(packed), device_payloads_sha256=packed,
                  device_payload_count=len(packed),
                  bytes_saved=original - sum(p.stat().st_size for p in actual),
                  files_kept=len(actual), symlinks_kept=sum(v is not None for v in paths.values()),
                  excluded=excluded)
    (root / "audit.json").write_text(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in report.items() if isinstance(v, int)}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--vendor-dump", type=Path)
    source.add_argument("--vendor-img", type=Path)
    parser.add_argument("--output", "--out", required=True, type=Path)
    args = parser.parse_args()
    dest = args.output.resolve()
    src = (args.vendor_dump or args.vendor_img).resolve(strict=True)
    repo = Path(__file__).resolve().parents[2]
    if (repo / ".git").exists() and (dest == repo or repo in dest.parents):
        parser.error("闭源文件必须输出到仓库外")
    if src == dest or src in dest.parents or dest in src.parents or dest.exists():
        parser.error("请使用与输入隔离且尚不存在的输出目录")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        if args.vendor_img:
            result = subprocess.run(["debugfs", "-R", "rdump / .", str(src)], cwd=tmp,
                                    check=True, capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"})
            # 非特权宿主无法恢复 Android 原始属主，安装属主由目标系统定义。
            errors = [line for line in result.stderr.splitlines() if line and
                      not line.startswith("debugfs ") and not re.match(
                          r"^(?:rdump|dump_file): Operation not permitted while changing ownership of ", line)]
            if errors:
                raise RuntimeError("\n".join(errors[:10]))
            src = Path(tmp)
        with tempfile.TemporaryDirectory(dir=dest.parent) as stage:
            tree = Path(stage) / "rtx"
            tree.mkdir()
            extract(src, tree)
            tree.rename(dest)


if __name__ == "__main__":
    main()
