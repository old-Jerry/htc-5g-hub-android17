package dev.rtx.hub;

public final class RulesTest {
    private static void reject(String value) {
        try {
            new Rules(value);
            throw new AssertionError(value);
        } catch (IllegalArgumentException expected) { }
    }

    public static void main(String[] args) {
        String lines = "tcp 1 192.168.1.22 65535\nudp 1 172.31.0.1 53";
        Rules rules = new Rules(lines);
        assert rules.save().equals(lines);
        assert rules.request().equals("apply\n" + lines + "\nend\n");
        rules.remove(rules.entries().get(0));
        assert rules.entries().size() == 1;
        assert new Rules("").request().equals("apply\nend\n");
        for (String ip : new String[]{"8.8.8.8", "10.0.0.0", "10.0.1.255", "10.0.256.2",
                "10.1.0", "172.32.0.1", "172.15.0.1", "10.01.0.1", "10.0.1.1;id", "::1"})
            reject("tcp 1 " + ip + " 2");
        for (String port : new String[]{"0", "01", "65536", "+1", "1;id", "1\nCOMMIT", "$(id)", "123456789012345"})
            reject("udp " + port + " 10.1.2.3 1");
        reject(lines + "\ntcp 1 10.9.0.1 80");
        reject("ip 80 192.168.1.9 80");
        StringBuilder many = new StringBuilder();
        for (int i = 1; i <= 65; i++) many.append("tcp ").append(i).append(" 10.1.2.3 9\n");
        reject(many.toString().trim());
        assert Rules.battery(true, "0").contains("暂停");
        assert Rules.battery(true, "1").contains("允许");
        assert Rules.battery(true, "").contains("未知");
        assert Rules.battery(false, "0").equals("电池供电");
        System.out.println("规则校验、持久化格式和供电状态测试通过");
    }
}
