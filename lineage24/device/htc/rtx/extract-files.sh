#!/usr/bin/env bash
# 原始目录和镜像均由同一提取器处理。
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
tool="$here/../../../scripts/extract_pure64_vendor.py"
if [[ -f "$here/extract_pure64_vendor.py" ]]; then tool="$here/extract_pure64_vendor.py"; fi
exec python3 "${RTX_EXTRACTOR:-$tool}" "$@"
