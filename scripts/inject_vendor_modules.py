#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""核对 RTX 原厂模块和本次构建，生成新的裸 ext4 文件系统。"""
import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

DIRECTORY = "/lib/modules/"
INIT = "/etc/init/hw/init.qcom.rc"
MDM = "/bin/init.mdm.sh"
DISABLED = {"msm_11ad_proxy.ko", "wil6210.ko"}
SBIN = Path("/opt/homebrew/opt/e2fsprogs/sbin")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def cstr(data, offset=0):
    return data[offset:data.index(b"\0", offset)].decode("ascii")


@dataclass
class Module:
    name: str
    magic: str
    depends: set
    versions: dict
    aliases: frozenset = frozenset()


def module(data, *, stock=False):
    """读取 ARM64 ELF 的模块信息及版本，查出 modpost 仅警告的未解析引用。"""
    require(data[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<HH", data, 16) == (1, 183),
            "需要小端 AArch64 可重定位 ELF")
    offset, = struct.unpack_from("<Q", data, 40)
    size, count, names = struct.unpack_from("<HHH", data, 58)
    require(size == 64 and names < count and offset + count * size <= len(data), "节表无效")
    headers = list(struct.iter_unpack("<IIQQQQIIQQ", data[offset:offset + count * size]))

    def section(index):
        start, length = headers[index][4:6]
        require(start + length <= len(data), "节越界")
        return data[start:start + length]

    strings = section(names)
    sections = {cstr(strings, header[0]): i for i, header in enumerate(headers)}
    fields = section(sections[".modinfo"]).split(b"\0")
    info = dict(item.split(b"=", 1) for item in fields if b"=" in item)
    aliases = frozenset(item[6:] for item in fields if item.startswith(b"alias="))
    versions = {cstr(symbol): crc for crc, symbol in
                struct.iter_unpack("<Q56s", section(sections["__versions"]))}
    require("module_layout" in versions, "缺少模块布局版本")
    symtab = sections[".symtab"]
    strings = section(headers[symtab][6])
    for index, flags, _, shndx, _, _ in struct.iter_unpack("<IBBHQQ", section(symtab)):
        if not stock and shndx == 0 and flags >> 4 == 1:
            symbol = cstr(strings, index)
            require(symbol in versions, f"未解析或缺少版本的符号 {symbol}")
    name = info[b"name"].decode("ascii")
    require(re.fullmatch(r"[A-Za-z0-9_]+", name), "非法模块名")
    deps = info[b"depends"].decode("ascii").replace("-", "_").split(",")
    return Module(name, info[b"vermagic"].decode("ascii").strip(), set(deps) - {""}, versions, aliases)


def validated(build, stock):
    release = (build / "kernel.release").read_text().strip()
    require(release == "4.14.84-perf", f"内核版本异常 {release}")
    symbols = {}
    for table in ("Module.symvers", "external.symvers"):
        for line in (build / table).read_text().splitlines():
            crc, symbol, owner, *_ = line.split()
            value = int(crc, 16), Path(owner).name.replace("-", "_")
            require(symbols.setdefault(symbol, value) == value, f"重复导出 {symbol}")
    files = {}
    missing = []
    for filename, old in stock.items():
        if filename in DISABLED:
            continue
        path = build / "modules" / (old.name + ".ko")
        if not path.is_file():
            missing.append(path.name)
            continue
        data = path.read_bytes()
        new = module(data)
        require(new.name == old.name and new.magic == release + " " + old.magic.split(" ", 1)[1],
                f"{filename} 的名称或版本不匹配")
        require(new.aliases == old.aliases, f"{filename} 的设备别名已变化，需复核 modules.alias")
        require(data.endswith(b"~Module signature appended~\n"), f"{filename} 缺少签名尾标")
        for symbol, crc in new.versions.items():
            actual, owner = symbols.get(symbol, (None, None))
            require(crc == actual, f"{filename} 的 {symbol} 版本不匹配或未导出")
            require(owner == "vmlinux" or owner in new.depends,
                    f"{filename} 缺少提供 {symbol} 的模块 {owner}")
        files[filename] = data
    require(not missing, "缺少本次构建的模块：" + ", ".join(missing))
    return files


def indexes(original, modules):
    """原厂的依赖表含传递依赖，沿用其顺序，拒绝新增但未列出的依赖。"""
    names = {m.name: f for f, m in modules.items()}
    require(len(names) == len(modules), "模块内部名称重复")
    result = {}
    deps = {}
    kept = []
    for line in original["modules.dep"].splitlines(keepends=True):
        target, items = line.decode().strip().split(":", 1)
        if Path(target).name in DISABLED:
            continue
        paths = [target, *items.split()]
        require(all(p == "/vendor/lib/modules/" + Path(p).name for p in paths), "模块路径异常")
        f, *others = [Path(p).name for p in paths]
        require(f in modules and f not in deps and set(others) <= modules.keys(), f"依赖表异常 {f}")
        require(modules[f].depends <= names.keys() and
                {names[n] for n in modules[f].depends} <= set(others), f"新增依赖未满足 {f}")
        deps[f] = others
        kept.append(line)
    require(deps.keys() == modules.keys(), "依赖表与模块不一致")
    # Android modprobe 逆序装载依赖列表，逐个检查先决条件。
    for f, others in deps.items():
        ready = set()
        for item in [*reversed(others), f]:
            require(item not in ready and set(deps[item]) <= ready, f"依赖顺序冲突 {f} -> {item}")
            ready.add(item)
    result["modules.dep"] = b"".join(kept)
    result["modules.alias"] = b"".join(
        line for line in original["modules.alias"].splitlines(keepends=True)
        if not line.split() or line.split()[-1].decode() + ".ko" not in DISABLED)
    if "modules.load" in original:
        kept = []
        order = []
        for line in original["modules.load"].splitlines(keepends=True):
            token = line.decode().split("#", 1)[0].strip()
            if token:
                f = Path(token).name.removesuffix(".ko") + ".ko"
                if f in DISABLED:
                    continue
                require(f in modules and f not in order, f"加载表异常 {f}")
                order.append(f)
            kept.append(line)
        for i, f in enumerate(order):
            require(not set(deps[f]).intersection(order[i:]), f"加载顺序冲突 {f}")
        result["modules.load"] = b"".join(kept)
    return result


def disable_wigig(data):
    for line in (b"    exec u:r:vendor_modprobe:s0 -- /vendor/bin/modprobe -a -d /vendor/lib/modules msm_11ad_proxy\n",
                 b"on property:persist.vendor.wigig.enable=1\n    start wigighalsvc\n",
                 b"on property:persist.vendor.wigig.npt.enable=1\n    start wigignpt\n"):
        require(data.count(line) == 1, "WiGig 初始化规则与样本不符")
        data = data.replace(line, b"")
    for key in (b"persist.vendor.wigig.enable", b"persist.vendor.wigig.npt.enable"):
        rule = b"    setprop " + key + b" 1\n"
        require(data.count(rule) == 1, "WiGig 属性规则与样本不符")
        data = data.replace(rule, b"    setprop " + key + b" 0\n")
    return data


def guard_mdm(data):
    # 内核明确报告已保持复位时才跳过外置基带助手。读取失败仍沿用原逻辑。
    anchor = b"baseband=`getprop ro.baseband`\n"
    status = b"/sys/module/rtx/parameters/sdx50m_reset_held"
    require(data.count(anchor) == 1 and status not in data, "基带启动脚本与样本不符")
    guard = (b'if [ -r ' + status + b' ] && read -r held < ' + status +
             b' && [ "$held" = Y ]; then\n    exit 0\nfi\n')
    return data.replace(anchor, guard + anchor)


def tool(name):
    path = SBIN / name
    return str(path) if path.is_file() else name


def check(image):
    subprocess.run([tool("e2fsck"), "-fn", image], check=True, stdout=subprocess.DEVNULL)


class Ext4:
    def __init__(self, image, work):
        self.image, self.work = image.absolute(), work

    def debug(self, command, write=False):
        # debugfs 某些指令失败仍返回零，检查诊断并在结束前重新打开文件验证。
        proc = subprocess.run([tool("debugfs"), *(["-w"] if write else []),
                               "-R", command, self.image], cwd=self.work,
                              env={**os.environ, "LC_ALL": "C"}, capture_output=True, text=True)
        errors = [s for s in proc.stderr.splitlines() if not s.startswith("debugfs ")]
        require(not proc.returncode and not errors, f"{command} 失败 {proc.stderr}")
        return proc.stdout

    def inventory(self):
        result = set()
        for line in self.debug("ls -p " + DIRECTORY).splitlines():
            if not line:
                continue
            fields = line.split("/")
            name = fields[5]
            if name in (".", ".."):
                continue
            require(fields[2] == "100644" and re.fullmatch(r"[a-zA-Z0-9_-]+\.ko|modules\.(dep|alias|load)", name),
                    f"未支持的模块目录项 {name}")
            result.add(name)
        return result

    def read(self, path):
        dest = self.work / "readback"
        dest.unlink(missing_ok=True)
        self.debug(f"dump {path} readback")
        return dest.read_bytes()

    def metadata(self, path):
        stat = self.debug("stat " + path)
        require("Type: regular" in stat and re.search(r"Links:\s+1\s", stat), f"非独立文件 {path}")
        mode = re.search(r"Mode:\s+([0-7]+)", stat)[1]
        uid, gid = re.search(r"User:\s+(\d+)\s+Group:\s+(\d+)", stat).groups()
        attrs = self.debug("ea_list " + path)
        require(re.findall(r"^  (\S+) \(", attrs, re.M) == ["security.selinux"], f"扩展属性异常 {path}")
        (self.work / "label").unlink(missing_ok=True)
        self.debug(f"ea_get -f label {path} security.selinux")
        return mode, uid, gid, (self.work / "label").read_bytes()

    def replace(self, path, data):
        mode, uid, gid, label = self.metadata(path)
        (self.work / "payload").write_bytes(data)
        self.debug("rm " + path, True)
        self.debug("write payload " + path, True)
        for field, value in (("mode", "0100" + mode[-3:]), ("uid", uid), ("gid", gid)):
            self.debug(f"set_inode_field {path} {field} {value}", True)
        self.debug(f"ea_set -f label {path} security.selinux", True)
        require(self.metadata(path) == (mode, uid, gid, label), f"元数据回读失败 {path}")


def raw_size(path):
    with path.open("rb") as stream:
        stream.seek(1024)
        sb = stream.read(1024)
        require(sb[56:58] == b"\x53\xef", "需要非稀疏 ext4 镜像")
        shift, = struct.unpack_from("<I", sb, 24)
        require(shift <= 6, "块大小异常")
        length = struct.unpack_from("<I", sb, 4)[0] * (1024 << shift)
        require(0 < length <= path.stat().st_size, "文件系统超出镜像范围")
        stream.seek(-64, 2)
        footer = stream.read(64)
        if footer[:4] == b"AVBf":
            require(struct.unpack_from(">Q", footer, 12)[0] == length, "AVB 与 ext4 长度不一致")
        else:
            require(path.stat().st_size == length, "文件系统尾部存在未知数据")
        return length


def repack(source, output, changes, expected):
    require(not output.exists() and not output.is_symlink(), "拒绝覆盖已有文件")
    length = raw_size(source)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        work = Path(temp)
        image = work / "vendor.raw"
        shutil.copyfile(source, image)
        # 修改后原来的校验树、纠错数据与签名均不再有效，只发布裸文件系统。
        with image.open("r+b") as stream:
            stream.truncate(length)
        fs = Ext4(image, work)
        for filename in sorted(DISABLED):
            fs.debug("rm " + DIRECTORY + filename, True)
        for path, data in changes.items():
            fs.replace(path, data)
        check(image)
        require(fs.inventory() == expected, "回读目录不一致")
        for path, data in changes.items():
            require(fs.read(path) == data, f"内容回读失败 {path}")
        os.link(image, output)
    print(f"已验证 {output}，裸 ext4，不含 AVB 尾部，不能直接视作可部署镜像")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vendor", type=Path, required=True)
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--build", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if (args.audit and (args.build or args.output)) or (not args.audit and not (args.build and args.output)):
        parser.error("请选择 --audit 或同时提供 --build 和 --output")
    check(args.vendor)
    with tempfile.TemporaryDirectory() as temp:
        fs = Ext4(args.vendor, Path(temp))
        entries = fs.inventory()
        stock = {f: module(fs.read(DIRECTORY + f), stock=True) for f in sorted(entries) if f.endswith(".ko")}
        require(len(stock) == 32 and DISABLED <= stock.keys(), "预期 RTX 原厂 32 个模块")
        original = {f: fs.read(DIRECTORY + f) for f in entries - stock.keys()}
        if args.audit:
            for f, m in stock.items():
                print(f"{f:32} {m.name:25} {m.magic.split()[0]}")
            print(f"{len(stock)} 个模块，索引 {', '.join(sorted(original))}，文件系统 {raw_size(args.vendor)} 字节")
            return
        files = validated(args.build, stock)
        files.update(indexes(original, {f: module(data) for f, data in files.items()}))
        changes = {DIRECTORY + f: data for f, data in files.items()}
        changes[INIT] = disable_wigig(fs.read(INIT))
        changes[MDM] = guard_mdm(fs.read(MDM))
        repack(args.vendor, args.output, changes, entries - DISABLED)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, IndexError, struct.error, subprocess.CalledProcessError) as exc:
        sys.exit(f"停止处理：{exc}")
