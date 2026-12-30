#!/system/bin/sh
# 套接字由守护进程鉴权；输入永远只作为数据，不传给命令解释器。
set -efu
PATH=/system/bin
fan=/sys/class/htc_fan/max31760
battery=/sys/class/power_supply/battery
read_node() {
    if [ -r "$1" ] && read -r value < "$1" && [ -n "$value" ]; then
        printf '%s' "$value"
    else
        printf '未知'
    fi
}
link_state() {
    ipaddr=$(ip -4 -o addr show dev "$1" 2>/dev/null | tr -s ' ' | cut -d ' ' -f 4 | cut -d / -f 1)
    if [ -n "$ipaddr" ]; then printf '%s' "$ipaddr"; else read_node "/sys/class/net/$1/operstate"; fi
}
status() {
    printf 'OK\nwan=%s\neth=%s\n' "$(link_state rmnet_data0)" "$(link_state eth0)"
    speed=$(read_node /sys/class/net/eth0/speed)
    case "$speed" in 10|100|1000|2500) printf 'speed=%s Mb/s\n' "$speed";; esac
    printf 'x50=%s\n' "$(read_node /sys/bus/pci/devices/0001:01:00.0/power/runtime_status)"
    if [ "$(read_node /sys/bus/msm_subsys/devices/subsys7/name)" = ipa_fws ]; then
        printf 'ipa=%s\n' "$(read_node /sys/bus/msm_subsys/devices/subsys7/state)"
    fi
    printf 'charging=%s\nthermal=%s\n' "$(read_node "$battery/battery_charging_enabled")" "$(read_node "$fan/thermal_flag")"
    case "$(read_node "$fan/control_mode")" in
        Auto*) echo mode=自动;; Direct*) echo mode=手动;; *OFF*) echo mode=断电;; *) return 0;;
    esac
    [ "$(read_node "$fan/power_control")" = 1 ] || return 0
    printf 'rpm=%s\npwm=%s\n' "$(read_node "$fan/fan_rpm")" "$(read_node "$fan/pwm_control")"
    temp=$(read_node "$fan/remote_temp")
    case "$temp" in ''|*[!0-9]*) ;; *) printf 'temp=%s °C\n' "$((temp / 1000))";; esac
}
decimal() {
    case "$1" in ''|*[!0-9]*|0?*|??????*) return 1;; esac
    [ "$1" -ge "$2" ] && [ "$1" -le "$3" ]
}
private_ip() {
    case "$1" in *[!0-9.]*|.*|*.|*..*) return 1;; esac
    local IFS=.
    set -- $1
    [ "$#" -eq 4 ] && decimal "$1" 0 255 && decimal "$2" 0 255 &&
        decimal "$3" 0 255 && decimal "$4" 1 254 || return 1
    [ "$1" = 10 ] || { [ "$1" = 172 ] && decimal "$2" 16 31; } ||
        { [ "$1" = 192 ] && [ "$2" = 168 ]; }
}
set_fan() {
    if [ "$1" != auto ]; then decimal "$1" 64 255 || return 1; fi
    if [ "$(read_node "$fan/power_control")" != 1 ]; then
        echo 1 > "$fan/power_control"
        sleep 0.1
    fi
    [ "$(read_node "$fan/power_control")" = 1 ] || return 1
    # 先预置占空比，再切手动。驱动按十六进制写入，十进制回读。
    if [ "$1" = auto ]; then
        echo 0 > "$fan/control_mode"
        [ "$(read_node "$fan/control_mode")" = "Auto Fan control" ]
    else
        printf '%02x\n' "$1" > "$fan/pwm_control"
        echo 1 > "$fan/control_mode"
        sleep 0.2
        if [ "$(read_node "$fan/control_mode")" != "Direct Fan control" ] ||
           [ "$(read_node "$fan/pwm_control")" != "$1" ]; then
            echo 0 > "$fan/control_mode"
            return 1
        fi
    fi
}
apply_rules() {
    changes=''
    keys=' '
    count=0
    while :; do
        IFS=' ' read -r proto ext addr port extra || return 1
        if [ "$proto" = end ] && [ -z "$ext$addr$port$extra" ]; then break; fi
        case "$proto" in tcp|udp) ;; *) return 1;; esac
        [ -z "$extra" ] && decimal "$ext" 1 65535 && private_ip "$addr" &&
            decimal "$port" 1 65535 || return 1
        case "$keys" in *" $proto/$ext "*) return 1;; esac
        keys="$keys$proto/$ext "
        count=$((count + 1))
        [ "$count" -le 64 ] || return 1
        changes="$changes
-A RTX_HUB -p $proto --dport $ext -j CONNMARK --set-xmark 0x40000000/0x40000000
-A RTX_HUB -p $proto --dport $ext -j DNAT --to-destination $addr:$port"
    done
    # 仅允许本服务标记并完成 DNAT 的连接，避免放行其他服务的映射。
    # 只占用连接标记的第 30 位，不改系统路由使用的数据包标记。
    if [ "$count" -gt 0 ]; then
        for lan in eth0 wlan+ ap+; do
            set -- FORWARD -i rmnet_data0 -o "$lan" -m conntrack --ctstate DNAT \
                -m connmark --mark 0x40000000/0x40000000 -j ACCEPT
            iptables -w 1 -C "$@" 2>/dev/null || iptables -w 1 -I "$@" || return 1
        done
    fi
    hook=''
    if ! iptables -w 1 -t nat -C PREROUTING -i rmnet_data0 -j RTX_HUB 2>/dev/null; then
        hook='-I PREROUTING 1 -i rmnet_data0 -j RTX_HUB'
    fi
    # 在一次 COMMIT 内替换专属链和首次挂钩，空集合即清空映射。
    iptables-restore -w 3 --noflush <<RULES
*nat
:RTX_HUB - [0:0]
-F RTX_HUB
$hook$changes
COMMIT
RULES
}
IFS=' ' read -r command value rest || exit 1
[ -z "$rest" ] || exit 1
case "$command" in
    status) status; exit 0;;
    fan) set_fan "$value";;
    apply) [ -z "$value" ] || exit 1; apply_rules;;
    *) exit 1;;
esac
printf 'OK\n'
