#!/usr/bin/env bash
# 仅在外部目录生成本机产物，重复执行时复核已有目录。
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
if [[ -n "${1:-}" ]]; then
    private="$1"
elif [[ -d "$root/../rtx-private" ]]; then
    private="$root/../rtx-private"
else
    private="$root/../../rtx-private"
fi
source "$private/env.sh"
cd "$root"
dest="${2:-$OUT}"
export RTX_APP_OUT="$dest/apps"
vendor="$dest/lineage24_vendor_htc_rtx"
if [[ ! -e "$vendor" ]]; then
    lineage24/device/htc/rtx/extract-files.sh --vendor-dump "$OUT/vendor_stock_dump" --output "$vendor"
fi
python3 -S lineage24/scripts/verify_vendor.py --vendor-dump "$OUT/vendor_stock_dump" --output "$vendor"
python3 -S lineage24/scripts/test_extract.py
apps/build.sh RtxHubConsole
apps/RtxHubConsole/verify.sh
