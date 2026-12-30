#!/usr/bin/env python3
"""独立复核 Telstra 原始目录与生成物；不执行原厂程序。"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET


def require(value, message):
    if not value:
        raise SystemExit(message)


def regular(root):
    return {p.relative_to(root).as_posix(): p for p in root.rglob("*")
            if not p.is_symlink() and p.is_file()}


def head(path):
    with path.open("rb") as f:
        return f.read(5)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--vendor-dump", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    audit = json.loads((args.output / "audit.json").read_text())
    dest = args.output / "proprietary"
    stock, built = regular(args.vendor_dump), regular(dest)
    blobs = {name for name, path in built.items() if head(path) == b"\x7fELF\x02"}
    require(not any(head(p) == b"\x7fELF\x01" for p in built.values()), "发现 ELF32 文件")
    require(len(blobs) == audit["elf64_kept"] and audit["elf32_remaining"] == 0, "位数记录不符")
    require(sum(head(p) == b"\x7fELF\x01" for p in stock.values()) == audit["elf32_removed"], "输入位数不符")
    require(sum(p.stat().st_size for p in stock.values()) -
            sum(p.stat().st_size for p in built.values()) == audit["bytes_saved"], "字节统计不符")
    for name in ("lib64/libacdbloader.so", "lib64/hw/audio.primary.msmnile.so",
                 "lib64/libOmxCore.so", "lib64/libOmxVdec.so", "lib64/libOmxVenc.so",
                 "bin/hw/qcrild", "lib64/libril-qc-hal-qmi.so", "bin/ipacm"):
        require(name in blobs, f"缺少 64 位组件 {name}")
    for name, p in stock.items():
        if name in audit["device_payloads_sha256"]:
            sha = hashlib.sha256(gzip.decompress(built[name + ".gz"].read_bytes())).hexdigest()
            require(sha == digest(p) == audit["device_payloads_sha256"][name], f"载荷有差异 {name}")
        elif name.startswith(("firmware/", "mbn/", "etc/acdbdata/")) or (
                head(p) == b"\x7fELF\x02" and not re.search("wigig|wil6210|msm_11ad_proxy", name, re.I)):
            require(name in built and digest(p) == digest(built[name]), f"原厂文件有差异 {name}")
    for p in dest.rglob("*"):
        name = p.relative_to(dest).as_posix()
        require(not re.search(r"wigig|wil6210|msm_11ad_proxy|^lib/.*\.so($|\.)", name, re.I), name)
        if p.is_symlink():
            require(os.readlink(p) == os.readlink(args.vendor_dump / name), f"链接已改变 {name}")
        elif p.suffix == ".rc":
            require(not re.search(r"ssgqmigd|ssgtzd|wigig|wil6210|msm_11ad_proxy|wifidisplayhalservice",
                                  p.read_text(), re.I), f"残留启动项 {name}")
    manifest = ET.parse(dest / "etc/vintf/manifest.xml")
    for hal in manifest.findall("hal"):
        require(hal.findtext("name") not in {"android.hardware.audio", "android.hardware.camera.provider",
                "android.hardware.cas", "android.hardware.media.omx"}, "残留原厂接口")
    bp = (args.output / "Android.bp").read_text()
    names = re.findall(r'name: "(rtx_blob_[0-9a-f]{20})"', bp)
    mk = (args.output / "rtx-vendor.mk").read_text()
    require(len(set(names)) == len(names) and names == re.findall(r"PRODUCT_PACKAGES \+= (\S+)", mk),
            "构建模块与产品列表不一致")
    for src in re.findall(r'"proprietary/([^"]+)"', bp):
        require(src in built, f"缺少构建输入 {src}")
    print(f"复核通过，共 {len(names)} 个安装模块、{len(blobs)} 个 ELF64、"
          f"{len(audit['device_payloads_sha256'])} 个无损载荷，未发现裸 ELF32。")


if __name__ == "__main__":
    main()
