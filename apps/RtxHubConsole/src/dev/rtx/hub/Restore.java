package dev.rtx.hub;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.LocalSocket;
import android.net.LocalSocketAddress;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class Restore extends BroadcastReceiver {
    static final ExecutorService IO = Executors.newSingleThreadExecutor();

    static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences("forwarding", Context.MODE_PRIVATE);
    }

    static String request(String command) throws IOException {
        try (LocalSocket sock = new LocalSocket()) {
            sock.connect(new LocalSocketAddress("rtxhub", LocalSocketAddress.Namespace.RESERVED));
            sock.setSoTimeout(8000);
            sock.getOutputStream().write(command.getBytes(StandardCharsets.US_ASCII));
            sock.shutdownOutput();
            String result = new String(sock.getInputStream().readNBytes(4096), StandardCharsets.UTF_8);
            if (!result.startsWith("OK\n")) throw new IOException("操作失败，请检查系统服务和节点权限");
            return result.substring(3).trim();
        }
    }

    static String apply(Context context, Rules rules) {
        SharedPreferences p = prefs(context);
        if (!p.edit().putString("rules", rules.save()).putBoolean("active", false).commit())
            return "保存失败，未执行";
        try {
            request(rules.request());
            p.edit().putBoolean("active", true).apply();
            return "已应用 " + rules.entries().size() + " 条规则";
        } catch (IOException e) {
            return "已保存，应用失败。旧规则可能仍有效";
        }
    }

    @Override public void onReceive(Context context, Intent intent) {
        if (!prefs(context).contains("rules")) return;
        PendingResult result = goAsync();
        IO.execute(() -> {
            try {
                apply(context, new Rules(prefs(context).getString("rules", "")));
            } finally {
                result.finish();
            }
        });
    }
}
