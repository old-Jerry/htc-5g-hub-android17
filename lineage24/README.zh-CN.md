# HTC 5G Hub 的 LineageOS 24.0 原生移植

本目录对应 `htc_rtx`（SM8150、外挂 SDX50M），产品名为 `lineage_rtx`。已完成 Mac 端提取、SDK 37 构建和宿主测试。还没有通过 Linux 整树编译、VINTF 合并、SELinux 编译和实机开机验收。这里不提供可直接安装的系统镜像。

## 从本仓库根目录复现

在有权写入私有构建区的终端运行下面的脚本。它会自行加载外部环境，始终从当前工作树选取源码。

```bash
private="/Users/oldjerry/Documents/DIY/HTC 5G Hub 刷机/rtx-private"
lineage24/scripts/build-local.sh "$private"
```

默认生成 `$private/output/lineage24_vendor_htc_rtx/` 和 `$private/output/apps/RtxHubConsole.apk`。可用第二个参数改写输出根目录。已有提取目录只做复核，更新提取器后请使用新目录。独立签名身份在 `RTX_HUB_KEY_DIR` 或 `~/.android/rtx-hub-console`，请保留密钥以便同签升级。任何私有目录均应放在本仓库之外。

也可分别运行以下命令。两个输入选项互斥，镜像方式使用只读的 debugfs，输入必须是原始 ext4 镜像。

```bash
source "$private/env.sh"
device=lineage24/device/htc/rtx
vendor="$OUT/lineage24_vendor_htc_rtx"
"$device/extract-files.sh" --vendor-dump "$OUT/vendor_stock_dump" --output "$vendor"
"$device/extract-files.sh" --vendor-img "$INPUT/vendor.img" --output "$OUT/rtx-by-image"
python3 -S lineage24/scripts/verify_vendor.py --vendor-dump "$OUT/vendor_stock_dump" --output "$vendor"
python3 -S lineage24/scripts/test_extract.py
apps/build.sh RtxHubConsole
apps/RtxHubConsole/verify.sh
```

不传应用名时，`apps/build.sh` 依次构建原有三个应用和控制台。公开 SDK 的独立包用于验证界面、编译与签名。系统内构建使用平台证书、专属应用域和配套服务。两种证书不能相互覆盖安装。清单最低及目标版本均为 37，D8 的字节码兼容下限设为 36，以适配本机 Build Tools 37.0.0 中的 D8。

## 原厂提取和审计

Telstra 1.30.841.3 的目录输入与镜像输入已经过逐文件、逐链接比较。审计记录在输出根目录的 `audit.json`。

| 项目 | 实测结果 |
|---|---:|
| 原始 bin 中 ELF64 / ELF32 | 153 / 11 |
| 提取目录保留的裸 ELF64 | 708 |
| 从裸文件集合移出的 ELF32 | 583 |
| 其中直接排除 / 转存为设备载荷 | 541 / 42 |
| 提取目录复扫出的裸 ELF32 | 0 |
| 保留的内核模块 / ACDB 文件 | 30 / 36 |
| 原始文件总字节数减去提取后总字节数 | 183,111,004 |

原厂的 GPU、Venus、IPA、DSP 等固件、运营商 MBN 和一个模型也带有 ELF32 文件头。提取器将 42 个外设载荷无损压缩，逐项记录原始 SHA-256。构建时 Soong 按原路径还原这些载荷。因此，**裸 ELF32 为零只适用于提取目录**。镜像中需要这些原始设备文件，不能把整张镜像报告为零 ELF32。用户空间只使用 arm64。旧 lib 下所有 .so 均剔除，其中包括 17 个 Hexagon 库，涉及的 DSP 功能仍需验证。节省字节数不含生成的构建文件、链接和文件系统开销。

输出保留原有软链接，不跟随指向设备文件系统的链接。WiGig 模块、服务、引用及废弃启动段已移除。固件、ACDB、保留的 64 位文件按原字节复核。旧版应用、资源覆盖、预编译 SELinux 策略及被新配置替代的文件仅留作对照，不直接安装。新机型清单与清理后的原厂清单合并。旧属性文件不作为系统属性源。

## 接入完整源码

需要 Linux x86_64 的 LineageOS 24.0 源码、对应的高通通用接口和策略、Lineage 硬件接口以及匹配的内核。下列操作仅准备新目录，不覆盖已有设备树。私有文件须留在独立的本地 vendor 目录，禁止提交。

```bash
top=/path/to/lineage
"$device/setup-makefiles.sh" "$top" "$vendor"
mkdir -p "$top/vendor/htc/rtx/kernel"
cp "$OUT/kernel/Image.lz4-dtb" "$top/vendor/htc/rtx/kernel/"
cd "$top"
source build/envsetup.sh
breakfast rtx
m RtxHubConsole rtxhubd rtx-hub rtx.media.omx64
m bootimage systemimage vendorimage
```

内核也可由 `kernel/htc/rtx` 的已打补丁源码构建，必须核对模块符号和驱动版本。只有提供匹配的 `vendor/htc/rtx/kernel/dtbo.img` 才把 DTBO 加到增量更新分区。分区固定为 A/B，启动头 v1，页长 4096，boot、dtbo、system、vendor、userdata 依次为 100663296、25165824、3938451456、1073741824、19990052864 字节。启动参数保留早期休眠限制，开机完成和 HTC 后处理结束均写入 0，后台两组 CPU 设为 0–3。前台不强制限核。

### 接口与验证边界

- **音频**使用 64 位 Audio HIDL 7.0 服务和效果工厂，接入原厂 `audio.primary.msmnile.so`。主策略与三份设备策略、音量表展开后已通过 7.0 XSD 校验。A2DP 旧列表分隔符在提取时转换。仍需验证实际播放、录音、路由和通话。
- **媒体**由 `rtx.media.omx64` 实现和注册 OMX 1.0 双接口。上游同名服务固定编译 32 位，因此保留接口协议，替换进程。原厂有 Venus 编解码库，尚未验证码流或 4K 性能。硬件 C2 的 AIDL 清单位于 `vintf/codec2.xml`，仅在指定真实的 `RTX_C2_SERVICE` 产品模块后合并。原厂未提供对应硬件组件存储服务。
- **蜂窝**保留 qcrild 的单卡 HIDL 1.2 和配置 1.0，默认网络 9，单卡属性 ssss。七个 Stable AIDL V3 接口由 `vintf/radio.xml` 提供。仅在有可注册这七个接口的供应商实现时设置 `RTX_RADIO_BRIDGE` 为其模块名。自带清单的实现应避免重复声明。本机看到的上游兼容服务会请求 IRadio 1.5 和 IRadioConfig 1.1，不能直接接入这套旧接口。两个可选变量需在产品解析和 BoardConfig 中均可见。当前未交付射频协议桥或硬件 C2 实现。
- **网络**保留双 HIDL 1.0 卸载接口与 ipacm，Lineage 24 的 OffloadHardwareInterface 默认未禁用硬件卸载。BPF 开关单独配置。热点允许 5 GHz，频段仍受地区限制。eth0 交给系统 Ethernet 服务，需在系统中启用网络共享。控制台区分 IPA 固件状态与共享框架卸载回调；X50 读取 PCIe 运行时电源状态，不能据此推断当前 NR 注册状态。
- **供电与散热**由 Lineage Health 自带的 V2 清单注册 IChargingControl/default，充电路径为 `/sys/class/power_supply/battery/charger_control`，1 允许、0 暂停，默认上限 70%。控制台把外部供电与 `battery_charging_enabled` 回读一起显示。MAX31760 模式节点是 `control_mode`，0 自动、1 手动；`thermal_flag` 仅读。手动范围保守限制为 64–255，十六进制写入，十进制回读，不一致时尝试回退自动。测试后应恢复自动温控。
- **系统集成**仍须核实原厂目标级别 3 与当前框架矩阵、旧版库依赖和链接命名空间、原厂 init 语法、厂商 SELinux 域、文件加密与元数据挂载、镜像大小和引导链。XML 可解析及独立 APK 验签均无法覆盖这些测试。完整源码构建后须运行 checkvintf、核对拒绝日志和实际服务注册，确认 zygote64、休眠开关、后台核组及板端外设行为。

## 端口转发

主用户的系统应用通过本地套接字请求 `rtxhubd`。服务检查对端 UID 范围和 SELinux 域，串行调用固定助手，不拼接执行用户命令。Java 和助手独立检查协议、端口、地址和冲突。最多 64 条 IPv4 TCP/UDP 规则，目标限于私网地址且末段 1–254。新增和删除都需在界面确认。规则在启动或应用更新后重放；失败时保留待应用列表，界面显示上次执行结果。可手动重新应用。

内核未启用 nftables，采用 iptables。仅处理 rmnet_data0 入站，转发许可限于有指定连接标记的 DNAT 流量，出口为 eth0、wlan 或 ap 接口。连接标记使用掩码 0x40000000，部署时应与系统网络策略核对。固定 FORWARD 许可单独建立，动态映射由一次 `iptables-restore --noflush` 的 nat 表 COMMIT 替换，清空仅刷新 RTX_HUB 链。原子性覆盖映射集合，不覆盖跨表操作、应用存储或已有连接。宿主测试使用替代命令，没有改动本机或设备防火墙。实机仍需验证外网入站、共享重启、规则删除、连接跟踪和运营商 NAT 限制。
