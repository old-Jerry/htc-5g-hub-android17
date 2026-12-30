#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd -P)
: "${ANDROID_NDK_HOME:?请加载 NDK r30 环境}" "${INPUT:?请指定私有输入目录}" "${OUT:?请指定私有输出目录}"
case $(uname -s) in
    Darwin) host=darwin-x86_64 ;;
    Linux) host=linux-x86_64 ;;
    *) exit 2 ;;
esac
llvm="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/${NDK_HOST_TAG:-$host}"
cxx="$llvm/bin/aarch64-linux-android35-clang++"
gen="$INPUT/hidl_gen_radio"
libs="$INPUT/gsi_system_lib64/lib64"
mkdir -p "$OUT"
out=$(cd "$OUT" && pwd -P)
case "$out/" in "$(cd "$here/.." && pwd -P)/"*) echo '请选择仓库外的私有目录' >&2; exit 2;; esac
stage=$(mktemp -d "$out/radio.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
# 平台 libc++ 使用 __1，必须在包含任何标准库头文件之前覆盖 NDK 配置。
sed 's/^#define _LIBCPP_ABI_NAMESPACE __ndk1$/#define _LIBCPP_ABI_NAMESPACE __1/' \
    "$llvm/sysroot/usr/include/c++/v1/__config_site" > "$stage/__config_site"
grep -qx '#define _LIBCPP_ABI_NAMESPACE __1' "$stage/__config_site"
mkdir "$stage/system"
printf '#pragma once\n#define HAL_PRIORITY_URGENT_DISPLAY (-8)\n' > "$stage/system/graphics.h"
flags=(-std=c++20 -O2 -fPIE -fno-rtti -fno-exceptions -DPAGE_SIZE=4096 -I"$stage" -isystem "$gen/include")
for inc in system/libfmq/base system/libfmq/include system/libhidl/base/include system/libhidl/transport/include system/libhwbinder/include \
    system/core/libutils/include system/core/libutils/binder/include system/core/libcutils/include \
    system/core/libsystem/include system/libbase/include system/logging/liblog/include \
    frameworks/native/libs/binder/include; do
    flags+=(-isystem "$INPUT/aosp_min/$inc")
done
# 只编译 GSI 缺少的版本，不引入 SAP、探针和第二个入口。
radio="$gen/src/android/hardware/radio"
sources=("$here/src/"{Helpers,Radio,RadioIndication,RadioResponse,RadioConfig,service}.cpp
         "$radio"/{1.2,1.3,1.4,config/1.0,config/1.1}/{Radio*All,types}.cpp)
objects=()
pids=()
for src in "${sources[@]}"; do
    obj="$stage/${#objects[@]}.o"
    objects+=("$obj")
    "$cxx" "${flags[@]}" -c "$src" -o "$obj" &
    pids+=("$!")
    if (( ${#pids[@]} >= ${JOBS:-6} || ${#objects[@]} == ${#sources[@]} )); then
        failed=0
        for pid in "${pids[@]}"; do wait "$pid" || failed=1; done
        (( failed == 0 )) || exit 1
        pids=()
    fi
done
exe=rtx_radio_hal_14_bridge
"$cxx" -fPIE -pie -nostdlib++ -Wl,-s,-z,defs,--as-needed "${objects[@]}" -o "$stage/$exe" \
    "$libs"/{android.hardware.radio@1.0,android.hardware.radio@1.1,android.hidl.safe_union@1.0,libhidlbase,libhwbinder,libutils,liblog,libbase,libcutils,libc++}.so -ldl -lm
python3 "$here/verify_elf.py" "$llvm/bin/llvm-readelf" "$stage/$exe" "$libs" "$INPUT/system.img"
mv "$stage/$exe" "$out/$exe"
echo "已生成 $out/$exe"
