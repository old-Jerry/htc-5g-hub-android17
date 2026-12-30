#!/usr/bin/env bash
# 无参数构建全部应用，也可按目录名单独选择。
set -euo pipefail
cd "$(dirname "$0")"
if (( $# == 0 )); then set -- rtx-volume-tile rtx-battery-guard rtx-wifi-region RtxHubConsole; fi
for app in "$@"; do
    case "$app" in
        rtx-volume-tile|rtx-battery-guard|rtx-wifi-region|RtxHubConsole) "./$app/build.sh" ;;
        *) echo "未知应用 $app" >&2; exit 2 ;;
    esac
done
