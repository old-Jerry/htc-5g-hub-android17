#!/system/bin/sh
# SPDX-License-Identifier: Apache-2.0
set -eu
PATH=/system/bin

dir=/data/misc/adb
keys=$dir/adb_keys
pub=/system/lib64/hwasan/rtx_adb_host.pub
[ -d "$dir" ] && [ ! -L "$dir" ] && [ ! -L "$keys" ] || exit 1
[ ! -e "$keys" ] || [ -f "$keys" ] || exit 1
IFS= read -r key < "$pub"
[ -n "$key" ] || exit 1

if [ -f "$keys" ] && awk -v key="$key" '$1 == key { found=1 } END { exit !found }' "$keys"; then
    exit 0
fi

# 同目录原子替换，保留此前授权的各行及其备注。
umask 077
tmp=$(mktemp "$dir/.rtx_adb_keys.XXXXXX")
trap 'rm -f "$tmp"' EXIT
if [ -f "$keys" ]; then
    awk '1' "$keys" > "$tmp"
fi
cat "$pub" >> "$tmp"
chown system:shell "$tmp"
chmod 0640 "$tmp"
mv -f "$tmp" "$keys"
