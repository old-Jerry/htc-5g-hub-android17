#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""将私有 SM8150 源码组装为 HTC 4.14 的树外工程。"""
from pathlib import Path
import argparse
import re
import shutil
import subprocess
import tempfile

AUDIO = ("soc", "ipc", "dsp", "dsp/codecs", "asoc", "asoc/codecs",
         "asoc/codecs/wcd934x", "asoc/codecs/wcd9360")
RMNET = "techpack/data/drivers/rmnet"
WLAN = "drivers/staging/qcacld-3.0"


def edit(path, before, after):
    text = path.read_text()
    if before not in text:
        raise ValueError(f"源码版本不符：{path} 缺少 {before}")
    path.write_text(text.replace(before, after))


def assemble(source, dest):
    for part in ("techpack/audio", "techpack/stub", RMNET + "/perf", RMNET + "/shs",
                 WLAN, "drivers/staging/fw-api", "drivers/staging/qca-wifi-host-cmn", "fs/exfat"):
        shutil.copytree(source / part, dest / part, symlinks=True)
    for path in dest.rglob("*"):
        if path.is_symlink() and (path.readlink().is_absolute() or not path.resolve().is_relative_to(dest)):
            raise ValueError(f"源码链接越界：{path}")
        if path.suffix in (".o", ".ko", ".a") or path.name == "Module.symvers":
            raise ValueError(f"混有编译产物：{path}")
    # 旧版内核没有这两个独立的配置项。
    for key in ("BUFFER_HEAD", "LEGACY_DIRECT_IO"):
        edit(dest / "fs/exfat/Kconfig", f"\tselect {key}\n", "")
    audio = dest / "techpack/audio"
    # RTX 的音频加载表没有独立的 CPE 模块。
    edit(audio / "config/sm8150auto.conf", "CONFIG_SND_SOC_WCD_CPE=y\n", "")
    edit(audio / "config/sm8150autoconf.h", "#define CONFIG_SND_SOC_WCD_CPE 1\n", "")
    targets = []
    for part in AUDIO:
        path = audio / part / "Kbuild"
        text = re.sub(r"(?m)^\s*KBUILD_EXTRA_SYMBOLS[^\n]*", "", path.read_text())
        text = re.sub(r"(?m)^obj-\$\((CONFIG_\w+)\)", r"obj-$(patsubst y,m,$(\1))", text)
        path.write_text("MODNAME := audio\nAUDIO_ROOT := $(KBUILD_EXTMOD)/techpack/audio\n" + text)
        targets.append("techpack/audio/" + part)
    for part in ("perf", "shs"):
        targets.append(RMNET + "/" + part)
        edit(dest / targets[-1] / "Kbuild", f"obj-$(CONFIG_RMNET_{part.upper()})", "obj-m")
    path = dest / WLAN / "Kbuild"
    # 绝对源码路径不能再加内核前缀。旧版 Kbuild 会去重独立的 -I 参数。
    edit(path, "$(srctree)/$(", "$(")
    edit(path, "-I $(WLAN_COMMON_INC)/$(UMAC_TARGET_GPIO_INC)", "$(UMAC_TARGET_GPIO_INC)")
    edit(path, "-I ", "-I")
    # 只保留 HTC 现有的 SKB 解聚合与第一版下行标记，适配旧版 ICNSS 和音频接口。
    adapt(dest)
    patch = Path(__file__).resolve().parents[1] / "kernel/full/caf-4.14.patch"
    subprocess.run(["patch", "-s", "-f", "-F", "0", "-p1", "-i", str(patch)],
                   cwd=dest, check=True)
    path.write_text("MODNAME := wlan\nWLAN_ROOT := $(src)\nCONFIG_ROME_IF := snoc\n"
                    "CONFIG_QCA_CLD_WLAN := m\nWLAN_PROFILE := default\n" + path.read_text())
    targets.append(WLAN)
    (dest / "Kbuild").write_text("".join(f"obj-m += {part}/\n" for part in targets))


def adapt(dest):
    voice = dest / "techpack/audio/dsp/voice_mhi.c"
    edit(voice, ",\n\t\t\t\t\tMHI_VOTE_DEVICE", "")
    edit(voice, ", MHI_VOTE_DEVICE", "")
    edit(dest / "drivers/staging/qca-wifi-host-cmn/qdf/linux/src/i_qdf_time.h",
         "ktime_get_boottime_ns()", "ktime_get_boot_ns()")
    edit(dest / WLAN / "core/mac/src/pe/sch/sch_api.c",
         "tDot11fTimingAdvertisementFrame frame = {0}", "tDot11fTimingAdvertisementFrame frame = {}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="已提取的 caf_sm8150 目录")
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    target = source.parent / "external"
    if target.exists() or target.is_symlink():
        parser.error(f"拒绝覆盖已有目录：{target}")
    target.mkdir()
    with tempfile.TemporaryDirectory(dir=target) as tmp:
        work = Path(tmp)
        assemble(source, work)
        for part in work.iterdir():
            part.rename(target / part.name)
    print(f"已组装树外源码：{target}")


if __name__ == "__main__":
    main()
