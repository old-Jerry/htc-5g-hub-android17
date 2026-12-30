#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
set -eu
here=$(CDPATH='' cd -- "$(dirname "$0")" && pwd)
: "${ANDROID_NDK_HOME:?set ANDROID_NDK_HOME to the NDK r30 root}"
: "${BRIDGE_OUT:?choose a private output directory outside the repository}"
case $(uname -s) in
    Darwin) host=darwin-x86_64 ;;
    Linux) host=linux-x86_64 ;;
    *) echo 'Unsupported NDK host' >&2; exit 2 ;;
esac
llvm="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/${NDK_HOST_TAG:-$host}"
mkdir -p "$BRIDGE_OUT"
out=$(cd "$BRIDGE_OUT" && pwd -P)
case "$out/" in "$(cd "$here/.." && pwd -P)/"*) echo 'Use an external output directory' >&2; exit 2;; esac
stage=$(mktemp -d "$out/probe.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
exe=rtx_radio_abi_probe
"$llvm/bin/aarch64-linux-android35-clang++" -std=c++17 -O2 -Wall -Wextra -Werror \
    -fPIE -pie -static-libstdc++ "$here/src/$exe.cpp" -o "$stage/$exe" -lbinder_ndk -ldl
mv "$stage/$exe" "$out/$exe"
echo "Built $out/$exe"
