# SPDX-License-Identifier: Apache-2.0
# 由 build_kernel.sh 引入。树外代码在独立目录统一进行符号检查。
mkdir "$out/modules"
if [ "$mode" = full-build ]; then
    ext="$work/external"
    cp -R /external "$ext"
    if find "$ext" \( -name '*.ko' -o -name '*.o' -o -name Module.symvers \) | grep -q .; then
        echo '外部源码含旧编译产物，拒绝混用' >&2
        exit 1
    fi
    # 音频源码的相对链接指向同版内核的私有头文件。
    ln -s "$src/drivers/base" "$ext/drivers/base"
    ln -s "$src/drivers/pinctrl" "$ext/drivers/pinctrl"
    cp "$obj/certs/signing_key.x509" "$out/"
    kmake headers_install INSTALL_HDR_PATH="$obj/usr"
    kmake M="$ext" modules
    cp "$ext/Module.symvers" "$out/external.symvers"
fi
# 按内核实际模块名收集，先去调试段，再用本次内核的证书签名。
collect_modules() {
    find "$1" -type f -name '*.ko' -print > "$work/files"
    while IFS= read -r ko; do
        name=$(modinfo -F name "$ko")
        name=$(printf '%s' "$name" | tr - _)
        case "$name" in
            ''|*[!a-zA-Z0-9_-]*|wil6210|msm_11ad_proxy) echo "异常模块：$name" >&2; exit 1 ;;
        esac
        dest="$out/modules/$name.ko"
        [ ! -e "$dest" ] || { echo "模块重名：$name" >&2; exit 1; }
        aarch64-linux-gnu-strip --strip-debug -o "$dest" "$ko"
        "$obj/scripts/sign-file" sha512 "$obj/certs/signing_key.pem" "$obj/certs/signing_key.x509" "$dest"
    done < "$work/files"
}
collect_modules "$obj"
if [ "$mode" = full-build ]; then collect_modules "$ext"; fi
for name in rdbg tspp mpq_adapter mpq_dmx_hw_plugin; do
    [ -s "$out/modules/$name.ko" ] || { echo "缺少树内模块：$name" >&2; exit 1; }
done
(cd "$out" && sha256sum modules/*.ko > modules.sha256)
