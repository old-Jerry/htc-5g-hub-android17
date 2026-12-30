#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build an HTC RTX legacy v1 boot image from private local inputs, offline."""
import argparse
import gzip
import hashlib
import os
from pathlib import Path
import re
from xml.parsers.expat import ExpatError
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
from overlays import ROOT, OVERLAY, RADIO_BRIDGE, prepare

PAGE = 4096
LIMIT = 96 * 1024 * 1024
FDT = b"\xd0\x0d\xfe\xed"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pad(data, length):
    return data + bytes(-len(data) % length)


def newc(files):
    """A deterministic root-owned newc archive with BusyBox applet links."""
    buf = bytearray()
    inode = 0

    def add(name, mode, data=b"", major=0, minor=0):
        nonlocal inode
        inode += 1
        path = name.encode("ascii") + b"\0"
        fields = (inode, mode, 0, 0, 2 if mode & 0o170000 == 0o040000 else 1, 0,
                  len(data), 0, 0, major, minor, len(path), 0)
        header = "070701" + "".join(f"{v:08x}" for v in fields)
        buf.extend(pad(header.encode() + path, 4))
        buf.extend(pad(data, 4))

    for name in ("bin", "proc", "sys", "dev", "tmp", "newroot"):
        add(name, 0o040755)
    add("dev/console", 0o020600, major=5, minor=1)
    add("dev/null", 0o020666, major=1, minor=3)
    add("init", 0o100755, (OVERLAY / "init").read_bytes())
    for name, data in sorted(files.items()):
        executable = name.endswith(".sh") or name in ("busybox", "rtx_audio_hal_5_bridge", RADIO_BRIDGE)
        add("bin/" + name, 0o100755 if executable else 0o100644, data)
    for applet in "sh mount mknod mkdir cat cp chmod sleep umount switch_root readlink".split():
        add("bin/" + applet, 0o120777, b"busybox")
    add("TRAILER!!!", 0)
    return gzip.compress(bytes(pad(buf, 512)), compresslevel=9, mtime=0)


def read_elf(path, static):
    data = path.read_bytes()
    require(len(data) >= 64 and data[:6] == b"\x7fELF\x02\x01" and data[18:20] == b"\xb7\0",
            "Expected an AArch64 ELF64 executable")
    offset, = struct.unpack_from("<Q", data, 32)
    size, count = struct.unpack_from("<HH", data, 54)
    require(count and size >= 56 and offset + size * count <= len(data), "Invalid ELF headers")
    types = {struct.unpack_from("<I", data, offset + i * size)[0] for i in range(count)}
    require(1 in types and (3 in types) != static, "Check static BusyBox or dynamic bridge input")
    return data


def read_radio_bridge(path):
    data = read_elf(path, False)
    entry, offset = struct.unpack_from("<QQ", data, 24)
    size, count = struct.unpack_from("<HH", data, 54)
    require(data[16:18] == b"\x03\0" and entry and len(data) < 31 << 20,
            "Expected a Radio PIE within the overlay budget")
    interpreters = []
    dynamic = executable = False
    for i in range(count):
        kind, flags, start, addr, _, length, memsz, _ = struct.unpack_from(
            "<II6Q", data, offset + i * size)
        require(start + length <= len(data), "Truncated Radio ELF segment")
        if kind == 1 and flags & 1 and length <= memsz and addr <= entry < addr + length:
            executable = True
        elif kind == 2 and length >= 16:
            dynamic = True
        elif kind == 3:
            interpreters.append(data[start:start + length])
    require(executable and dynamic and interpreters == [b"/system/bin/linker64\0"],
            "Expected an executable Android Radio PIE")
    # 防止误传音频桥、旧探针或使用 NDK 私有命名空间的程序。
    require(b"__ndk1" not in data and all(tag + b"\0" in data for tag in (
        b"android.hardware.radio@1.4::IRadio", b"android.hardware.radio.config@1.1::IRadioConfig")),
        "Expected a platform ABI Radio 1.4 and Config 1.1 bridge")
    return data


def dtb_tail(kernel):
    # Preserve both concatenated device trees verbatim, including order.
    pos = kernel.rfind(FDT)
    require(pos >= 0 and pos + 8 <= len(kernel), "Missing appended FDT")
    last = pos
    while pos > 0:
        pos = kernel.rfind(FDT, 0, pos)
        if pos < 0:
            break
        if pos + struct.unpack_from(">I", kernel, pos + 4)[0] != last:
            continue
        length, = struct.unpack_from(">I", kernel, last + 4)
        if last + length == len(kernel) and min(length, last - pos) >= 40:
            return kernel[pos:]
    raise ValueError("Expected two consecutive, unpadded HTC DTBs at end of kernel")


def template(data, disable_sdx50m=False):
    require(len(data) >= PAGE and data[:8] == b"ANDROID!", "Missing Android boot header")
    size, = struct.unpack_from("<I", data, 8)
    require(0 < size <= len(data) - PAGE and len(data) <= LIMIT, "Invalid kernel length")
    require(struct.unpack_from("<I", data, 24)[0] == 0 and
            struct.unpack_from("<II", data, 36) == (PAGE, 1) and
            struct.unpack_from("<IQI", data, 1632) == (0, 0, 1648),
            "Only 4096-byte v1 headers without second stage or recovery DTBO are supported")
    header = bytearray(data[:1648]) + bytes(PAGE - 1648)
    cmd = bytes(header[64:576]).split(b"\0", 1)[0]
    require(cmd and not any(header[608:1632]), "Unexpected empty or extended command line")
    key = b"dm_verity.prefetch_min_size="
    args = [arg for arg in cmd.split() if arg.startswith(key)]
    require(args in ([], [key + b"0"]), "Conflicting prefetch parameter")
    if not args:
        cmd += b" " + key + b"0"
    # 保留代理探测时的关电流程，只阻止 wil6210 再次上电。
    key = b"module_blacklist="
    matches = list(re.finditer(rb"(?<!\S)module_blacklist=([^\s]*)", cmd))
    require(len(matches) <= 1, "Conflicting module blacklist parameters")
    modules = matches[0][1].split(b",") if matches else []
    require(all(modules), "Empty name in module blacklist")
    require(b"msm_11ad_proxy" not in modules, "WiGig power-off requires the platform proxy")
    if b"wil6210" not in modules:
        modules.append(b"wil6210")
    blacklist = key + b",".join(modules)
    if matches:
        start, end = matches[0].span()
        cmd = cmd[:start] + blacklist + cmd[end:]
    else:
        cmd += b" " + blacklist
    if disable_sdx50m:
        require(not any(a.split(b"=")[0] == b"rtx.disable_sdx50m" for a in cmd.split()),
                "模板已指定 X50 启动参数")
        cmd += b" rtx.disable_sdx50m=1"
    require(len(cmd) < 512, "Command line too long")
    header[64:576] = cmd.ljust(512, b"\0")
    return header, dtb_tail(data[PAGE:PAGE + size])


def compress_kernel(raw, lz4):
    require(raw[56:60] == b"ARM\x64", "Expected an uncompressed arm64 Image")
    # HTC passes skip_initramfs. Retain the ramdisk on this kernel build.
    require(raw.count(b"skip_initramfs") == 1 and b"want_initramfs" not in raw,
            "Expected exactly one original initramfs parameter")
    raw = raw.replace(b"skip_initramfs", b"want_initramfs")
    packed = subprocess.run([lz4, "-9", "-c"], input=raw, stdout=subprocess.PIPE, check=True).stdout
    check = subprocess.run([lz4, "-d", "-c"], input=packed, stdout=subprocess.PIPE, check=True)
    require(check.stdout == raw, "Kernel compression round trip failed")
    return packed


def pack(header, kernel, ramdisk):
    struct.pack_into("<I", header, 8, len(kernel))
    struct.pack_into("<I", header, 16, len(ramdisk))
    # Legacy mkbootimg v1 ID covers sizes of both empty trailing sections too.
    digest = hashlib.sha1(kernel + struct.pack("<I", len(kernel)) +
                          ramdisk + struct.pack("<III", len(ramdisk), 0, 0)).digest()
    header[576:608] = digest.ljust(32, b"\0")
    result = bytes(header) + pad(kernel, PAGE) + pad(ramdisk, PAGE)
    require(len(result) <= LIMIT, "Image exceeds the 96 MiB reference limit")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gsi", type=Path, required=True, help="raw ext4 GSI or its root containing system/")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--vendor", type=Path, help="raw ext4 vendor or root containing etc/")
    group.add_argument("--mixer", type=Path, help="original vendor mixer XML")
    parser.add_argument("--bt", type=Path, help="original JNI library, otherwise extract the GSI CAPEX")
    parser.add_argument("--battery-guard-apk", type=Path, metavar="PATH",
                        help="inject a trusted local Battery Guard build into system_ext/app")
    parser.add_argument("--wifi-region-apk", type=Path, metavar="PATH",
                        help="inject a trusted local RtxWifiRegion build and enable its grant and daemon")
    parser.add_argument("--adb-pubkey-file", type=Path, metavar="PATH",
                        default=os.environ.get("RTX_ADB_PUBKEY_FILE") or None,
                        help="enroll one trusted ADB host public key with authentication enabled")
    parser.add_argument("--gain", type=int, choices=(0, 4, 8), default=8)
    parser.add_argument("--repair-empty-data", action="store_true", help="allow one empty CE directory rename")
    parser.add_argument("--keep-dsu-ui", action="store_true", help="skip disabling the DSU UI package")
    parser.add_argument("--check-overlays", action="store_true", help="validate in memory and exit")
    parser.add_argument("--boot-template", type=Path, help="matching HTC v1 boot header and appended DTBs")
    parser.add_argument("--disable-sdx50m", action="store_true", help="全模块内核启动时保持 X50 复位")
    parser.add_argument("--kernel", type=Path, help="uncompressed arm64 Image")
    parser.add_argument("--bridge", type=Path)
    parser.add_argument("--radio-bridge", type=Path, metavar="PATH",
                        help="可选的 ARM64 Radio 1.4 和 RadioConfig 1.1 桥")
    parser.add_argument("--busybox", type=Path, help="static arm64 BusyBox")
    parser.add_argument("--lz4", default="lz4")
    parser.add_argument("--output", type=Path, help="new external boot image")
    args = parser.parse_args()
    if not args.check_overlays:
        for key in ("boot_template", "kernel", "bridge", "busybox", "output"):
            if getattr(args, key) is None:
                parser.error("missing --" + key.replace("_", "-"))
        out = args.output.resolve()
        require(ROOT not in out.parents and not out.exists() and not args.output.is_symlink(),
                "Choose a new private output file outside the repository")
    radio = read_radio_bridge(args.radio_bridge) if args.radio_bridge is not None else None
    files = prepare(args, radio)
    if args.check_overlays:
        return
    files["busybox"] = read_elf(args.busybox, True)
    files["rtx_audio_hal_5_bridge"] = read_elf(args.bridge, False)
    require(sum(map(len, files.values())) < 31 << 20, "Overlay exceeds tmpfs budget")
    header, dtbs = template(args.boot_template.read_bytes(), args.disable_sdx50m)
    raw = args.kernel.read_bytes()
    if args.disable_sdx50m:
        require(b"rtx.disable_sdx50m\0" in raw, "内核未提供 X50 启动参数")
    kernel = compress_kernel(raw, args.lz4) + dtbs
    image = pack(header, kernel, newc(files))
    with out.open("xb") as stream:
        stream.write(image)
    print(hashlib.sha256(image).hexdigest(), out.name, len(image), "bytes")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, struct.error, subprocess.CalledProcessError,
            ExpatError, ParseError, BadZipFile) as exc:
        sys.exit(f"Build stopped. {exc}")
