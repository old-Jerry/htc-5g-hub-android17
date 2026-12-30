#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")"

sdk="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Library/Android/sdk}}"
out="${RTX_APP_OUT:-$HOME/rtx-private/apps}"
if [[ -n "${JAVA_HOME:-}" ]]; then export PATH="$JAVA_HOME/bin:$PATH"; fi
tools="$sdk/build-tools/37.0.0"
platform="$sdk/platforms/android-37.0/android.jar"
if [[ ! -f "$platform" ]]; then platform="$sdk/platforms/android-37/android.jar"; fi
if [[ ! -f "$platform" || ! -x "$tools/aapt2" ]]; then
    echo "需要 SDK 37 和构建工具 37.0.0。" >&2
    exit 1
fi

keys="${RTX_HUB_KEY_DIR:-$HOME/.android/rtx-hub-console}"
# 签名前解析真实路径，密钥和产物不得写进仓库。
python3 - "$keys" "$out" "${TMPDIR:-/tmp}" <<'PYTHON'
from pathlib import Path
import sys
app = Path.cwd()
root = app.parent.parent if app.parent.name == "apps" else app
for arg in [*sys.argv[1:], Path(sys.argv[2]) / "RtxHubConsole.apk",
            Path(sys.argv[1]) / "release.p12", Path(sys.argv[1]) / "release.pass"]:
    directory = Path(arg).resolve()
    if root == directory or root in directory.parents:
        raise SystemExit("密钥、输出和临时目录必须位于仓库外")
PYTHON
mkdir -p "$out"
work="$(mktemp -d "${TMPDIR:-/tmp}/rtx-hub-console.XXXXXXXX")"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work"/{classes,gen,dex}
"$tools/aapt2" compile --dir res -o "$work/res.zip"
"$tools/aapt2" link -I "$platform" --manifest AndroidManifest.xml --java "$work/gen" \
    --compile-sdk-version-code 37 --compile-sdk-version-name 17 \
    -o "$work/app.apk" "$work/res.zip"
javac -encoding UTF-8 --release 17 -Xlint:deprecation -Werror -g:none \
    -cp "$platform" -sourcepath "$work/gen" -implicit:none -d "$work/classes" \
    src/dev/rtx/hub/*.java
"$tools/d8" --release --min-api 36 --lib "$platform" --output "$work/dex" \
    "$work/classes/dev/rtx/hub/"*.class
TZ=UTC touch -t 200901010000.00 "$work/dex/classes.dex"
TZ=UTC zip -qXj "$work/app.apk" "$work/dex/classes.dex"
"$tools/zipalign" -f 4 "$work/app.apk" "$work/aligned.apk"

# 独立构建沿用同一套应用密钥。
store="$keys/release.p12"
pass="$keys/release.pass"
if [[ ! -e "$store" && ! -e "$pass" ]]; then
    (
        umask 077
        mkdir -p "$keys"
        set -C
        openssl rand -hex 32 > "$pass"
        keytool -genkeypair -keystore "$store" -storetype PKCS12 -storepass:file "$pass" \
            -alias rtx-hub-console -keyalg RSA -keysize 3072 -validity 10950 \
            -dname "CN=RtxHubConsole" -noprompt
    )
fi
if [[ ! -s "$pass" || ! -s "$store" ]]; then
    echo "请检查 $keys 下的密钥和密码文件。" >&2
    exit 1
fi
# 使用第三版签名。
"$tools/apksigner" sign --ks "$store" --ks-key-alias rtx-hub-console \
    --ks-pass "file:$pass" --v1-signing-enabled false --v2-signing-enabled false \
    --v3-signing-enabled true --v4-signing-enabled false \
    --out "$work/RtxHubConsole.apk" "$work/aligned.apk"
"$tools/zipalign" -c 4 "$work/RtxHubConsole.apk"
"$tools/apksigner" verify --verbose --print-certs "$work/RtxHubConsole.apk"
mv "$work/RtxHubConsole.apk" "$out/RtxHubConsole.apk"
echo "已生成 $out/RtxHubConsole.apk"
