package dev.rtx.hub;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.graphics.Insets;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.TetheringInterface;
import android.net.TetheringManager;
import android.os.BatteryManager;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.Toast;

import java.io.IOException;
import java.io.StringReader;
import java.util.Properties;
import java.util.Set;
import java.util.stream.Collectors;

public final class HubActivity extends Activity {
    private static final int INK = 0xffedf6f7, MUTED = 0xffa2bbc4, MINT = 0xff65e4bf;
    private final Properties state = new Properties();
    private final Button[] tabs = new Button[3];
    private LinearLayout content;
    private TextView status, wifi, ipa;
    private String ap = "等待读取", offload = "未知";
    private int page;
    private boolean registered;
    private TetheringManager manager;
    private final TetheringManager.TetheringEventCallback callback =
            new TetheringManager.TetheringEventCallback() {
        @Override public void onTetheredInterfacesChanged(Set<TetheringInterface> interfaces) {
            ap = interfaces.stream().filter(i -> i.getType() == TetheringManager.TETHERING_WIFI)
                    .map(TetheringInterface::getInterface).collect(Collectors.joining("、"));
            if (ap.isEmpty()) ap = "未共享";
            if (wifi != null) wifi.setText(ap);
        }
        // 系统接口包含此回调，公开版 SDK 仅暴露共享接口变化回调。
        public void onOffloadStatusChanged(int value) {
            offload = switch (value) {
                case 0 -> "已停止";
                case 1 -> "硬件卸载已启动";
                case 2 -> "启动失败";
                default -> "未知";
            };
            if (ipa != null) ipa.setText(offload);
        }
    };

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private LinearLayout box(boolean row) {
        LinearLayout b = new LinearLayout(this);
        b.setOrientation(row ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        b.setGravity(Gravity.CENTER_VERTICAL);
        return b;
    }
    private LinearLayout.LayoutParams flex() {
        return new LinearLayout.LayoutParams(0, -2, 1);
    }
    private GradientDrawable surface(int color) {
        GradientDrawable bg = new GradientDrawable();
        bg.setCornerRadius(dp(12));
        bg.setColor(color);
        return bg;
    }
    private TextView label(String value, int size, int color) {
        TextView t = new TextView(this);
        t.setText(value);
        t.setTextSize(size);
        t.setTextColor(color);
        t.setPadding(dp(8), dp(5), dp(8), dp(5));
        return t;
    }
    private Button button(String name, Runnable action) {
        Button b = new Button(this);
        b.setText(name);
        b.setAllCaps(false);
        b.setTextColor(MINT);
        b.setMinWidth(0);
        b.setMinimumWidth(0);
        b.setBackground(surface(0xff173d44));
        b.setOnClickListener(v -> action.run());
        return b;
    }
    private TextView cell(LinearLayout row, String title, String value) {
        LinearLayout card = box(false);
        card.setPadding(dp(9), dp(6), dp(9), dp(8));
        card.setBackground(surface(0xff152c38));
        card.addView(label(title, 13, MUTED));
        TextView v = label(value, 18, INK);
        v.setTypeface(Typeface.DEFAULT_BOLD);
        card.addView(v);
        LinearLayout.LayoutParams lp = flex();
        lp.setMargins(dp(4), dp(4), dp(4), dp(4));
        row.addView(card, lp);
        return v;
    }
    private LinearLayout row() {
        LinearLayout r = box(true);
        content.addView(r);
        return r;
    }
    @Override protected void onCreate(Bundle bundle) {
        super.onCreate(bundle);
        manager = getSystemService(TetheringManager.class);
        LinearLayout root = box(false);
        root.setGravity(Gravity.TOP);
        root.setBackgroundColor(0xff091c26);
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            Insets i = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout()
                    | WindowInsets.Type.ime());
            v.setPadding(i.left + dp(12), i.top + dp(8), i.right + dp(12), i.bottom + dp(8));
            return insets;
        });
        LinearLayout top = box(true);
        top.addView(label("5G HUB", 19, MINT));
        String[] names = {"网络", "端口转发", "散热与供电"};
        for (int i = 0; i < names.length; i++) {
            int index = i;
            tabs[i] = button(names[i], () -> show(index));
            top.addView(tabs[i], flex());
        }
        top.addView(button("刷新", this::refresh));
        root.addView(top);
        status = label("正在读取设备", 13, MUTED);
        root.addView(status);
        ScrollView scroll = new ScrollView(this);
        content = box(false);
        scroll.addView(content);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(root);
        show(0);
    }
    @Override protected void onStart() {
        super.onStart();
        try {
            manager.registerTetheringEventCallback(getMainExecutor(), callback);
            registered = true;
        } catch (SecurityException e) {
            ap = "权限不足";
        }
        refresh();
    }
    @Override protected void onStop() {
        if (registered) manager.unregisterTetheringEventCallback(callback);
        registered = false;
        super.onStop();
    }
    private void refresh() {
        Restore.IO.execute(() -> {
            Properties next = new Properties();
            try {
                next.load(new StringReader(Restore.request("status\n")));
            } catch (IOException ignored) { }
            runOnUiThread(() -> {
                state.clear();
                state.putAll(next);
                status.setText(next.isEmpty() ? "系统助手不可用 · 部分读数未知" :
                        "设备读数更新于 " + java.time.LocalTime.now().withNano(0));
                if (page != 1) show(page);
            });
        });
    }
    private String read(String key) { return state.getProperty(key, "未知"); }
    private void show(int index) {
        page = index;
        for (int i = 0; i < tabs.length; i++) {
            tabs[i].setTextColor(i == page ? 0xff09212b : MUTED);
            tabs[i].setBackground(surface(i == page ? MINT : 0xff091c26));
        }
        content.removeAllViews();
        ((ScrollView) content.getParent()).scrollTo(0, 0);
        if (page == 1) { forwarding(); return; }
        if (page == 2) { hardware(); return; }
        LinearLayout pair = row();
        cell(pair, "蜂窝 WAN  /  rmnet_data0", read("wan"));
        cell(pair, "千兆以太网  /  eth0", read("eth") + "  " + state.getProperty("speed", ""));
        pair = row();
        wifi = cell(pair, "Wi-Fi 热点", ap);
        ipa = cell(pair, "IPA 硬件卸载", offload);
        pair = row();
        cell(pair, "X50  /  PCIe 运行时电源", read("x50"));
        cell(pair, "IPA 固件  /  ipa_fws", read("ipa"));
    }
    private EditText field(String hint, boolean address) {
        EditText e = new EditText(this);
        e.setHint(hint);
        e.setSingleLine();
        e.setTextSize(15);
        e.setInputType(address ? InputType.TYPE_CLASS_PHONE : InputType.TYPE_CLASS_NUMBER);
        return e;
    }
    private void forwarding() {
        SharedPreferences p = Restore.prefs(this);
        Rules rules = new Rules(p.getString("rules", ""));
        LinearLayout header = row();
        header.addView(label("蜂窝入站  ·  " + (p.getBoolean("active", false)
                ? "上次应用成功" : "尚未确认应用"), 15, INK), flex());
        header.addView(button("重新应用", () -> apply(rules)));
        LinearLayout inputs = row();
        Button protocol = button("TCP", () -> {});
        protocol.setOnClickListener(v -> protocol.setText(protocol.getText().equals("TCP") ? "UDP" : "TCP"));
        inputs.addView(protocol);
        EditText from = field("外部端口", false), ip = field("内网 IPv4", true), to = field("内部端口", false);
        inputs.addView(from, flex());
        inputs.addView(ip, new LinearLayout.LayoutParams(0, -2, 1.7f));
        inputs.addView(to, flex());
        inputs.addView(button("添加", () -> {
            try {
                Rules next = new Rules(rules.save());
                next.add(protocol.getText().toString().toLowerCase(java.util.Locale.ROOT),
                        from.getText().toString(), ip.getText().toString(), to.getText().toString());
                confirm("允许蜂窝网络访问 " + ip.getText() + ":" + to.getText() + "？", next);
            } catch (IllegalArgumentException e) { message(e.getMessage()); }
        }));
        content.addView(label("只转发到私有 IPv4 地址。运营商共享公网地址可能阻止入站连接。", 13, MUTED));
        for (String line : rules.entries()) {
            String[] f = line.split(" ");
            LinearLayout entry = row();
            entry.addView(label(f[0].toUpperCase(java.util.Locale.ROOT) + "   " + f[1] +
                    "    →    " + f[2] + ":" + f[3], 16, INK), flex());
            entry.addView(button("删除", () -> {
                Rules next = new Rules(rules.save());
                next.remove(line);
                confirm("删除 " + f[0] + " 端口 " + f[1] + " 的映射？", next);
            }));
        }
    }
    private void confirm(String title, Rules next) {
        new AlertDialog.Builder(this).setMessage(title).setNegativeButton("取消", null)
                .setPositiveButton("保存并应用", (dialog, which) -> apply(next)).show();
    }
    private boolean busy;
    private void apply(Rules rules) {
        if (busy) return;
        busy = true;
        Restore.IO.execute(() -> {
            String result = Restore.apply(this, rules);
            runOnUiThread(() -> {
                busy = false;
                if (page == 1) show(1);
                message(result);
            });
        });
    }
    private void message(String s) { Toast.makeText(this, s, Toast.LENGTH_LONG).show(); }
    private void fan(String value) {
        Restore.IO.execute(() -> {
            try { Restore.request("fan " + value + "\n"); }
            catch (IOException e) { runOnUiThread(() -> message("风扇设置未确认，请检查回读")); }
            refresh();
        });
    }
    private void hardware() {
        Intent b = registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        int percent = getSystemService(BatteryManager.class).getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY);
        String power = b == null ? "未知" : Rules.battery(b.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) != 0,
                read("charging"));
        LinearLayout pair = row();
        cell(pair, "电池  " + (percent >= 0 ? percent + "%" : "") + "  /  默认上限 70%", power);
        cell(pair, "MAX31760  /  " + read("mode"), read("rpm") + " RPM · PWM " + read("pwm"));
        content.addView(label("外部温度 " + read("temp") + "  ·  基带温控标记 " + read("thermal"), 14, MUTED));
        LinearLayout controls = row();
        controls.addView(button("自动温控", () -> fan("auto")));
        SeekBar pwm = new SeekBar(this);
        pwm.setMin(64);
        pwm.setMax(255);
        pwm.setProgress(160);
        controls.addView(pwm, flex());
        Button set = button("手动 160", () -> fan(Integer.toString(pwm.getProgress())));
        controls.addView(set);
        pwm.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar bar, int n, boolean user) { set.setText("手动 " + n); }
            public void onStartTrackingTouch(SeekBar bar) {}
            public void onStopTrackingTouch(SeekBar bar) {}
        });
        content.addView(label("手动模式会接管风扇，请留意温度并在测试后恢复自动。充电上限由系统电池设置管理。", 13, MUTED));
    }
}
