#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""核对桥的直接依赖、平台 C++ ABI 和带版本的动态符号。"""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile


def symbols(tool, path):
    table = subprocess.check_output([tool, "--dyn-syms", "--wide", path], text=True)
    imports, exports = set(), set()
    for line in table.splitlines():
        fields = line.split()
        if len(fields) < 8 or fields[4] not in ("GLOBAL", "WEAK"):
            continue
        name = fields[7]
        if fields[6] == "UND":
            imports.add(name)
        elif fields[5] in ("DEFAULT", "PROTECTED"):
            exports.add(name.replace("@@", "@"))
            if "@@" in name:
                exports.add(name.split("@@")[0])
    return imports, exports


def resolve(lib, gsi, tmp):
    if not lib.is_symlink():
        return lib
    # Mac 上的绝对链接指向 Android 的运行时挂载点，须从同一份镜像取真实导出。
    if str(lib.readlink()) != "/apex/com.android.runtime/lib64/bionic/" + lib.name:
        raise ValueError(f"未知平台链接 {lib}")
    payload = tmp / "runtime.img"
    if not payload.exists():
        apex = tmp / "runtime.apex"
        with apex.open("wb") as stream:
            subprocess.run(["debugfs", "-R", "cat /system/apex/com.android.runtime.apex", gsi],
                           stdout=stream, check=True)
        with zipfile.ZipFile(apex) as archive:
            payload.write_bytes(archive.read("apex_payload.img"))
    target = tmp / lib.name
    with target.open("wb") as stream:
        subprocess.run(["debugfs", "-R", f"cat /lib64/bionic/{lib.name}", payload],
                       stdout=stream, check=True)
    return target


def verify(tool, exe, libs, gsi):
    dynamic = subprocess.check_output([tool, "-d", exe], text=True)
    needed = re.findall(r"\(NEEDED\).*?\[([^\]]+)\]", dynamic)
    imports, exports = symbols(tool, exe)
    if not needed or not imports or any("__ndk1" in s for s in imports | exports):
        raise ValueError("动态依赖、导入表或 C++ 命名空间异常")
    missing = imports.copy()
    with tempfile.TemporaryDirectory() as scratch:
        for name in needed:
            if Path(name).name != name:
                raise ValueError(f"非法依赖路径 {name}")
            path = resolve(libs / name, gsi, Path(scratch))
            missing -= symbols(tool, path)[1]
    if missing:
        raise ValueError("GSI 无法解析：" + ", ".join(sorted(missing)))
    print(f"直接依赖 {len(needed)} 个：", *needed)
    print(f"已解析全部 {len(imports)} 个动态导入，__ndk1 为零")


if __name__ == "__main__":
    verify(sys.argv[1], *map(Path, sys.argv[2:]))
