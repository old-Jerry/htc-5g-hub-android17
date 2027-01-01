#!/usr/bin/env bash
# 将 HTC 5G Hub (rtx) 纯 64 位 LineageOS 24.0 所需的标准补丁序列应用到 AOSP/LineageOS 源码根目录。
set -euo pipefail

if [[ $# -lt 1 ]]; then
    echo "用法: $0 <lineage-24.0-源码根目录>" >&2
    exit 1
fi

TOP="$(cd "$1" && pwd)"
PATCH_DIR="$(cd "$(dirname "$0")/../patches" && pwd)"

declare -a MAP=(
    "packages/modules/Wifi:01-packages_modules_Wifi-build-supplicant-from-source.patch"
    "packages/modules/Connectivity:02-packages_modules_Connectivity-4.14-ebpf-compat.patch"
    "system/bpf:03-system_bpf-4.14-nonfatal-loader.patch"
    "system/core:04-system_core-legacy-sar-2si-and-vndk-refbase.patch"
    "system/libhidl:05-system_libhidl-export-legacy-constructor-maps.patch"
    "frameworks/native:06-frameworks_native-vndservicemanager-dual-protocol.patch"
    "prebuilts/extract-tools:07-prebuilts_extract-tools-expose-patchelf-host.patch"
    "frameworks/base:08-frameworks_base-4.14-splice-fallback.patch"
    "packages/modules/Bluetooth:09-packages_modules_Bluetooth-4.14-vdso-disable-scs.patch"
    "system/core:10-system_core-init-ai-antidetect-props.patch"
    "packages/modules/adb:11-packages_modules_adb-ai-root-privilege.patch"
    "hardware/qcom-caf/sm8150/media:12-hardware_qcom-caf_sm8150_media-isolated-namespace.patch"
    "frameworks/base:13-frameworks_base-qs-volume-and-hide-adb-settings.patch"
    "frameworks/av:14-frameworks_av-pure64-omx-pointer-width.patch"
    "frameworks/native:15-frameworks_native-servicemanager-hide-rom-services.patch"
    "system/security:16-system_security-keystore2-km-compat-attestation-fallback.patch"
    "hardware/lineage/interfaces:17-hardware_lineage_interfaces-light-prefer-wled-backlight.patch"
    "bootable/recovery:18-bootable_recovery-single-key-wrap-around.patch"
)

for entry in "${MAP[@]}"; do
    proj="${entry%%:*}"
    patch_name="${entry#*:}"
    patch_file="$PATCH_DIR/$patch_name"
    echo "==> 应用 $patch_name -> $proj"
    if git -C "$TOP/$proj" apply --check "$patch_file" 2>/dev/null; then
        git -C "$TOP/$proj" apply "$patch_file"
    elif git -C "$TOP/$proj" apply --reverse --check "$patch_file" 2>/dev/null; then
        echo "    (已应用，跳过)"
    else
        echo "错误: 补丁无法干净应用: $patch_file" >&2
        exit 1
    fi
done

echo "全部 18 个标准补丁已就绪。"
