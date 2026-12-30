#!/usr/bin/env bash
# 只执行宿主测试，不连接设备。
set -euo pipefail
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
apk="${RTX_APP_OUT:-$HOME/rtx-private/apps}/RtxHubConsole.apk"
export PATH="$JAVA_HOME/bin:$ANDROID_HOME/build-tools/37.0.0:$PATH"
javac --release 17 -encoding UTF-8 -Xlint:all -Werror -d "$work" src/dev/rtx/hub/Rules.java tests/RulesTest.java
java -ea -cp "$work" dev.rtx.hub.RulesTest
python3 -S tests/helper_test.py
zipalign -c 4 "$apk"
apksigner verify --verbose "$apk"
aapt2 dump badging "$apk" > "$work/badging"
grep -F "package: name='dev.rtx.hub'" "$work/badging"
grep -F "targetSdkVersion:'37'" "$work/badging"
grep -F "launchable-activity: name='dev.rtx.hub.HubActivity'" "$work/badging"
shasum -a 256 "$apk"
