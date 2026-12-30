package dev.rtx.hub;

import java.util.ArrayList;
import java.util.List;

final class Rules {
    private final List<String> lines = new ArrayList<>();

    Rules(String saved) {
        if (!saved.isEmpty()) {
            for (String line : saved.split("\n", -1)) {
                String[] fields = line.split(" ", -1);
                if (fields.length != 4) throw new IllegalArgumentException("规则格式错误");
                add(fields[0], fields[1], fields[2], fields[3]);
            }
        }
    }

    private static int number(String s, int max) {
        if (!s.matches("0|[1-9][0-9]{0,4}") || Integer.parseInt(s) > max)
            throw new IllegalArgumentException("请检查端口和 IPv4 地址");
        return Integer.parseInt(s);
    }

    void add(String proto, String external, String address, String internal) {
        if (!proto.equals("tcp") && !proto.equals("udp"))
            throw new IllegalArgumentException("仅支持 TCP 或 UDP");
        if (number(external, 65535) == 0 || number(internal, 65535) == 0)
            throw new IllegalArgumentException("端口范围为 1 到 65535");
        String[] ip = address.split("\\.", -1);
        if (ip.length != 4) throw new IllegalArgumentException("请输入完整的 IPv4 地址");
        int a = number(ip[0], 255), b = number(ip[1], 255);
        number(ip[2], 255);
        int host = number(ip[3], 255);
        if (!(a == 10 || a == 172 && b >= 16 && b <= 31 || a == 192 && b == 168)
                || host == 0 || host == 255)
            throw new IllegalArgumentException("请输入局域网主机地址，末段 1 到 254");
        String key = proto + " " + external + " ";
        if (lines.size() >= 64) throw new IllegalArgumentException("最多 64 条规则");
        for (String line : lines) {
            if (line.startsWith(key)) throw new IllegalArgumentException("同协议外部端口已占用");
        }
        lines.add(key + address + " " + internal);
    }

    List<String> entries() { return List.copyOf(lines); }
    void remove(String line) { lines.remove(line); }
    String save() { return String.join("\n", lines); }
    String request() { return "apply\n" + (lines.isEmpty() ? "" : save() + "\n") + "end\n"; }

    static String battery(boolean plugged, String enabled) {
        if (!plugged) return "电池供电";
        return switch (enabled) {
            case "0" -> "外接供电 · 充电已暂停";
            case "1" -> "外接供电 · 允许充电";
            default -> "外接供电 · 旁路状态未知";
        };
    }
}
