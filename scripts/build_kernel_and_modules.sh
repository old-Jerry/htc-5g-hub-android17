#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# 在宿主机运行。仅容器内的临时目录保存区分大小写的源码及私钥。
set -eu
root=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd -P)
if [ -n "${INPUT:-}" ]; then
    input=$INPUT
elif [ -d "$root/../rtx-private/input" ]; then
    input="$root/../rtx-private/input"
else
    input="$root/../../rtx-private/input"
fi
out=${OUTPUT:-"$root/out/full"}
external=${RTX_EXTERNAL:-"$input/kernel/external"}
image=${RTX_IMAGE:-rtx-kernel:4.14.84}
mode=${1:-build}
case "$mode" in
    audit) exec python3 -B "$root/scripts/inject_vendor_modules.py" --vendor "$input/vendor.img" --audit ;;
    check|kernel|build) target="full-$mode" ;;
    abi-plus|abi-plus-check) target="$mode" ;;
    *) echo '用法：build_kernel_and_modules.sh [audit|check|kernel|build|abi-plus-check|abi-plus]' >&2; exit 2 ;;
esac
# 分别挂载实际文件，避免容器内无法解析指向下载目录的绝对符号链接。
resolve() { python3 -c 'from pathlib import Path; import sys; print(Path(sys.argv[1]).resolve(strict=True))' "$1"; }
src=$(resolve "${HTC_KERNEL:-$input/kernel/htc.tar.gz}")
dtc=$(resolve "$input/kernel/dtc-1.7.2.tar.xz")
set -- docker run --rm --network none -e "JOBS=${JOBS:-4}" \
    -v "$root/kernel:/port:ro" -v "$src:/inputs/htc.tar.gz:ro" \
    -v "$dtc:/inputs/dtc-1.7.2.tar.xz:ro" --entrypoint /bin/sh
case "$target" in
    full-*)
        [ -f "$external/fs/exfat/Kconfig" ] || { echo '缺少开源 exFAT，请先运行 prepare_caf_external.py' >&2; exit 1; }
        set -- "$@" -v "$(resolve "$external"):/external:ro"
        ;;
esac
if [ "$mode" = build ]; then
    [ -f "$external/Kbuild" ] || {
        echo "缺少 $external/Kbuild 和对应的音频、WLAN、RMNET 源码。可用 kernel 单独编译内核及树内模块。" >&2
        exit 1
    }
    [ -f "$input/vendor.img" ] || { echo '缺少原厂 vendor.img' >&2; exit 1; }
fi
case "$mode" in
    *check) ;;
    *)
        mkdir -p "$(dirname "$out")"
        mkdir "$out" || { echo '请指定未使用的 OUTPUT 目录' >&2; exit 1; }
        out=$(resolve "$out")
        set -- "$@" -v "$out:/out"
        ;;
esac
"$@" "$image" /port/build_kernel.sh "$target"
if [ "$mode" = build ]; then
    python3 -B "$root/scripts/inject_vendor_modules.py" --vendor "$input/vendor.img" \
        --build "$out" --output "$out/vendor.img"
fi
