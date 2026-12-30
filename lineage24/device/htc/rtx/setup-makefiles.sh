#!/usr/bin/env bash
# 只在新的源码目录中安装，不覆盖已有项目。
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
top="${1:?请传入 LineageOS 源码根目录}"
vendor="${2:?请传入外部提取目录}"
app="$here/../../../../apps/RtxHubConsole"
test -f "$top/build/envsetup.sh" && test -f "$app/Android.bp" || { echo "请在原仓库执行并确认源码路径"; exit 1; }
for src in Android.bp BoardConfigVendor.mk rtx-vendor.mk audit.json; do test -f "$vendor/$src"; done
for path in device/htc/rtx vendor/htc/rtx packages/apps/RtxHubConsole; do
    if [[ -e "$top/$path" || -L "$top/$path" ]]; then echo "目标已存在 $path" >&2; exit 1; fi
done
mkdir -p "$top/device/htc" "$top/vendor/htc" "$top/packages/apps"
cp -R "$here" "$top/device/htc/rtx"
cp "$here/../../../scripts/extract_pure64_vendor.py" "$top/device/htc/rtx/"
cp -R "$app" "$top/packages/apps/RtxHubConsole"
cp -R "$vendor" "$top/vendor/htc/rtx"
