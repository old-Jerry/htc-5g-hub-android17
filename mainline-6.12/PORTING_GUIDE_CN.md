# HTC 5G Hub 主线 Linux 6.12 移植指南

[配套设备树](sm8150-htc-rtx.dts) 以 **RTX XC01、XC02 和 A** 的共同接线为目标。首个验证目标是只读识别 UFS、按键、主 USB 设备口、风扇和加速度计。显示、触摸、功放、次 USB 主机、PD、GPU、ADSP、MPSS 和外置基带尚未启用。**未上机，不能据此判定可启动、可散热或可拨号。** 编译产物不含固件、内核或启动镜像。

## 1. 先判板，再选树

HTCdev 包顶层 Makefile 为 4.14.83。下文所有下游相对路径从该包根目录起算，设备树缩写从 `arch/arm64/boot/dts/` 起算。对照源码固定为 [Linux v6.12](https://github.com/torvalds/linux/tree/v6.12/arch/arm64/boot/dts/qcom)，包括原始 `sm8150.dtsi`、三个 PMIC 文件及其头文件。文末附完整包含关系、命名电源和引脚索引。

| 只读输入 | SHA-256 |
|---|---|
| HTCdev `rtx-4.14.83-perf-gd2779062ad3c/kernel.tar.gz` | `ae2b91ba5384117e335f1aed2055b9d87d7238c5922ad097fcff4023102ebed4` |
| Telstra 标注的 `rtx-private/input/vendor.img` | `1f91a0825999429767851c62eaf564807fbd0a3ab9f5ec2c717e0a349a9dad70` |
| 测试机备份 `boot_a.img` | `45e414a203d5b050aa1a02146c20b2836a0634a7079151c10565206bb938718c` |
| 测试机备份 `dtbo_a.img` | `75a34026453ce207c3f7f39f69b36fc23badccdbeab211b3752d13365604ebab` |

两份备份散列与随附清单吻合。备份来自另一台测试机，项目体检记录的 Sprint 指纹尾号为 1107380.6，当前 vendor 镜像读到的是 `htc/rtx_00841/htc_rtx:9/PPRL.190605.003/1106658.3:user/release-keys`。不能按运营商、序列号或最后一个表项选板。优先从原厂运行树读取 `model`、`qcom,board-id`、`qcom,msm-id`，用设备修订号和实际 I²C 父节点复核。备份中有多组候选，无法证明本次启动选了哪组。

| DTBO 索引 | 板型 | board-id 两单元 | msm-id 第二单元 | 对照基树 | 风扇 | 音频 / 电池 |
|---:|---|---|---|---|---|---|
| 1 | XA | 0 0 | 0x10000 | v1 | SE17 | XA / 公共 |
| 2 | XA02 | 0 0 | 0x20000 | v2 | SE17 | XA / 公共 |
| 4 | XB | 1 0 | 0x20001 | v2 | SE17 | XB / XB |
| 6 | XC01 | 2 0 | 0x20001 | v2 | SE9 | XB / XC |
| 3 | XC02 | 2 0 | 0x20002 | v2 | SE9 | XB / XC |
| 7 | A | 0x80 0 | 0x20002 | v2 | SE9 | XB / XC |

每个 RTX 表项的第一单元均覆盖 485、486、487、492、493、499。0 和 5 是 EVM。下游 `htc/Makefile` 将两棵基树都列为候选。备份 boot 的文件偏移 14220666 和 14686077 处分别读出 465411 和 467553 字节的 v1、v2 FDT。按表中组合，将 6 组源文件分别预处理、用 `dtc -@` 编译并用 `fdtoverlay` 合成，再与备份按同组合成的树比较。六对反编译文本各仅一行内容不同，即 vendor 的 `fsmgr_flags`。没有把挂载策略移入主线板级树。

**注意合成语义。** 独立编译的覆盖层不能靠源文件里的 `/delete-node/` 删除基树中的所有对象。合成后 SE9 仍有 `nq@28`，旧 `gpio_keys` 仍带 `vol_up`，但父节点已停用。CCI0 已关闭。不能把继承的摄像头、指纹、NFC 或参考板电源一律视为已装器件。

## 2. 离线构建与验收

设置 `LINUX` 指向干净的 v6.12 源码树，从本仓库根目录执行。下列命令只生成临时 DTB，使用实际主线符号，不需要改动内核目录。

```sh
set -eu
q="$LINUX/arch/arm64/boot/dts/qcom"
o=$(mktemp -d)
clang -E -nostdinc -I"$LINUX/include" -I"$q" -undef -D__DTS__ \
  -x assembler-with-cpp mainline-6.12/sm8150-htc-rtx.dts > "$o/rtx.i"
dtc -I dts -O dtb -o "$o/rtx.dtb" "$o/rtx.i"
fdtget "$o/rtx.dtb" / model
fdtget -t x "$o/rtx.dtb" /soc@0/geniqup@ac0000/i2c@a84000/fan-controller@50 reg
fdtget -t u "$o/rtx.dtb" /soc@0/ufshc@1d84000 vcc-max-microamp
```

本轮使用 GitHub 上 v6.12 的实际依赖子集和 dtc 1.8.1。RTX 编译成功，回读风扇地址 0x50、UFS VCC 电流上限 750000 µA。27 个有固定 reg 的保留区互不重叠。33 条警告全部包含在同参数的 `sm8150-mtp.dts` 的 34 条警告内，涉及基树串行引擎复用地址、地址单元和 PCIe 中断表。未运行完整内核构建或 `dtbs_check`。集成时把文件放进上述 qcom 目录，在其 Makefile 添加 `dtb-$(CONFIG_ARCH_QCOM) += sm8150-htc-rtx.dtb`，先构建 `make ARCH=arm64 LLVM=1 qcom/sm8150-htc-rtx.dtb`，再运行 `make ARCH=arm64 LLVM=1 dtbs_check`。需补充板名和两个 FT8607 绑定，当前匹配名均为提案。无硬件依据的控制器未伪造节点。

1. 先确认固件实际填写了 DRAM 范围、保留区、启动参数和控制台。不要将 MTP 的 UART2 直接套到保留引脚上。先从内存根文件系统启动，核对 `/proc/iomem`、时钟、延迟探测列表和温度，再只读检查块设备容量与 GPT。
2. 下游 0x86200000 至 0x8b700000 的半开区间包含主线 TZ 和 RMTFS，板级树只补尾段。两个显示区重叠，仅保留一次。核对引导固件动态修正的显示区、XBL/AOP 边界和 MHI 分配后才能使用这些缓冲。主线 RMTFS 的位置沿用 SoC 描述，尚未证实 HTC 固件采用同一共享约定。
3. 普通 LDO 按合成树设范围。父供电分组参考主线 MTP 与 `drivers/regulator/qcom-rpmh-regulator.c`，需用原理图或实际调压器状态确认。S4A 下游是固定 1.8 V，主线按固定常开电源建模。PM8150B 走 SPMI 充电与 Type-C，未发现可照搬的独立 B 组 RPMh LDO 表。下游 L8C 是 XOB 开关，主线 PM8150L 表按 LDO8 建模，应核对命令数据库和电源读回。
4. 初次运行先确认风扇转速和过温保护，禁止在无散热反馈时进行持续 GPU、CPU 或无线负载。每次只开放一个完整的供电及驱动组合，保留前一组可用 DTB。

## 3. 硬件映射与驱动差距

下文 GPIO 默认属于 TLMM。A、B、C 分别表示 PM8150、PM8150B、PM8150L。PMIC 的 GPIO 从 1 编号，与同号 TLMM 不同。下游禁止使用的 PMIC GPIO 分别为 A 的 2/5/7/8、B 的 3/4/7、C 的 7。主线板级树保留 MTP 的 TLMM 0–3、126–129，属保守假设。XA 的次级音频会和它冲突。

### UFS、按键与总线

- `qcom/sm8150.dtsi:ufshc_mem` 为 0x1d84000、双通道，`dev-ref-clk-freq = <0>` 表示 19.2 MHz。v6.12 的 `ref_clk` 已接 RPMH_CXO_CLK，[clk-rpmh.c](https://github.com/torvalds/linux/blob/v6.12/drivers/clk/qcom/clk-rpmh.c#L466) 选择 div2，板振 38.4 MHz。核对 `ufshcd_parse_dev_ref_clk_freq()` 和时钟树，不能将整板晶振改成 19.2 MHz。专用 `ufs_reset` 低有效，主线 TLMM 175。下游写入的驱动强度 8 对应该焊盘的 3.1 mA 编码。
- `qcom/sm8150-mtp.dtsi` 的 VCC 为 L10A，器件档位 2504000 / 2950000 µV，调压器上限 2960000 µV，750000 µA。VCCQ 为 L9A 1.2 V、700000 µA，VCCQ2 为 S4A 1.8 V、750000 µA。参考缓冲另投票 L9A 100 µA。PHY 为 L5A 880000 µV、90200 µA 和 L3C 1200000 µV、19000 µA。验证冷启动和恢复的链路档位、错误计数、参考电源保持及低功耗切换。
- `htc/sm8150-htc_rtx-key.dtsi` 只定义电源 9 和音量减 12，低有效、20 ms、可唤醒。NC 表将 25、34、79、80、82、94、115、116 设为 2 mA 下拉，板型未复核前不强占。四条总线工作态无上下拉，休眠态 GPIO 上拉，均为 8 mA。总线号按寄存器地址映射，Linux 的动态适配器编号可能不同。

| 下游 SE / 主线 | 地址 | 引脚 | 设备 |
|---|---|---|---|
| 4 / i2c4 | 0x890000 | 51、52 | TAS2557 左 0x4c、右 0x4d，共用复位 18 |
| 7 / i2c7 | 0x89c000 | 98、99 | 加速度计 0x18 |
| 9 / i2c9 | 0xa84000 | 39、40 | XC/A 风扇 0x50 |
| 17 / i2c17 | 0xc80000 | 55、56 | 触控 0x38，XA/XB 另有风扇 0x50 |

### FT8607 显示与触控

`htc/dsi-panel-ft8607-truly-hd-video.dtsi` 与 `sm8150-htc_rtx.dtsi` 给出 DSI0、PHY0、虚拟通道 0、四线、RGB888、非突发同步事件、LP11，61 × 110 mm。原生 **720 × 1280 @ 60 Hz**，横置逻辑画面为 1280 × 720。水平前肩/同步/后肩为 76/20/52，垂直为 40/3/22。由 868 × 1345 × 60 得 70.0476 MHz，约 420.286 Mbit/s/线的像素等效速率，实际 PLL 和协议开销需另核。

1. 在 `drivers/gpu/drm/panel/` 新增板级 MIPI DSI 驱动。控制器取 L3C，PHY 取 L5A。面板先启 L14A 的 1.8 V（62000 µA），再启 L17A 的 2.8 V（857000 µA），等 2 ms。GPIO6 的**物理电平**依次高 1 ms、低 1 ms、高 20 ms。GPIO8 为 TE，`mdp_vsync`、2 mA 下拉。关 VDD 前后各等 5、3 ms，按逆序释放。
2. 逐包转换原厂七字节包头（类型、末包、通道、应答、等待毫秒、两字节大端长度），保留包类型、页切换及载荷。开屏 LP 59 包 1341 字节，SHA-256 为 `509b5e24144a96a3169148b430ea32923bff66ac8d4cc1bd75f6afa779256919`。0x11 后等 160 ms，仍有 C3/C4，再发 0x29 等 5 ms。关屏 HS 两包 18 字节，0x28、0x10 后各等 5、9 ms。不要把下游 PHY 原始字节直接喂给主线 PHY。
3. WLED 的 `string-cfg=3` 是位图，启用 0、1 两串，每串 6 颗，满量程 25000 µA。亮度 1–4095，HTC 映射 10→15、128→1019、255→3276。先验证面板链路和暗屏休眠，再开放背光。逐步启用 MDSS、DSI0、PHY、面板和 WLED。
4. `htc/sm8150-htc_rt5-xa_touch.dtsi` 与 `drivers/input/touchscreen/focaltech_htc/focaltech_config.h` 对应 FT8607，最多十点。复位 54 低有效，IRQ 122 上拉。DTS 写 0x2008，`focaltech_core.c` 却从另一属性取 0x02 并与 IRQF_ONESHOT 组合。暂按下降沿描述并停用，测波形确认。移植触点帧解析、槽位、坐标和休眠唤醒，核实四角、双指和十点。旋转方向由四角实测选择，避免框架与驱动重复旋转。

### 风扇与加速度计

- `htc/sm8150-htc_rtx-xc_fan.dtsi` 和 `sm8150-htc_rt5-fan.dtsi` 的差别是父总线。16 为电源使能，15 为 3.3 V 使能，工作高 8 mA，休眠低 2 mA。主线 [MAX31760](https://github.com/torvalds/linux/blob/v6.12/drivers/hwmon/max31760.c) 匹配 `adi,max31760`。HTC `drivers/misc/max31760.c` 设置 25 kHz、48 字节 LUT、故障占空比 0x4c、转速门限 0x0bb8。PWM 写 0x50、回读 0x51，TACH1 为 0x52/53，非零时 RPM = 3000000 / 计数。核对 hwmon 的 pwm1、pwm1_enable、fan1_input 与独立测速。上游挂起只置待机位，声明 sleep 状态不会自动还原失电后的 LUT。恢复时须核对电源时序、寄存器和失速保护，另外实现热管理策略。
- `sm8150-htc_rt5-sensor.dtsi` 声明 BMA250 系列，132 为 INT1，133 仅配置引脚。L7C、L8C 常开，仅 L8C 被明确引用为 SR_1v8，归入 vddio 是移植假设。原驱动 `drivers/i2c/sensors/bma255_without_Ecompass.c` 接受 0x03、0xf9、0xfa，申请上升沿。项目体检报告称 BMA253，vendor 的 `bma2x2_0.json` 只说明家族。用 `bmc150-accel-i2c` 核对 ID、量程、静置重力和六面方向，不能单凭 0xfa 排除同族型号。矩阵为 diag(−1,−1,+1)。

### USB、PD、DP 与以太网

`qcom/sm8150-usb.dtsi` 的 usb0 / usb1 分别对应主线 usb_1 / usb_2（DWC3 0xa600000 / 0xa800000）。两路 HS PHY 都取 L5A、L12A、L2A，SS PHY 取 L3C 和 L5A。下游主 HS 调节序列为 0x43/0x70、0x67/0x6c，需结合 PHY 驱动及眼图重新验证。

| 位置 | 已有证据 | 6.12 实现及验收 |
|---|---|---|
| 主 VBUS / VCONN | TLMM 120 下拉、23 无偏置，均 2 mA，高有效。SMB5 先置低，切换后等 10 ms | 先走外围设备模式。对照 `smb5-lib.c` 和 `qcom_pmic_typec_port.c` 处理外部开关与过流，不能只打开 PMIC 内置升压 |
| 供电检测 | B5 为 USB ACOK，XB 起 B2 为 DC OVP，XC 起 B12 控制 DC 切换，均高有效 | 联调直流、USB、两者同时插拔及掉电回退，确认无反灌。B8 为高阻配置，连接器温感用 AMUX_THM3_PU2，11ad 用 ADC_GPIO4_PU2 |
| PD 与 AUX | PD PHY 取 L2A，VCONN 外供。FSA3030 选择线按 20、19 排列，11 高阻、10 CC1、01 CC2、00 UART | 用 Type-C switch/mux 实现双位状态机，换向先回高阻。连接 TCPM、DWC3 角色、QMP USB/DP、MDSS DP 与连接器端点。核对双方向 PD 合约、HPD、AUX 读取 EDID、DP 训练与 USB 并发 |
| 次口 | GPIO125 是 `htc,usb1_otg_vbus_en`，2 mA 下拉。下游 `dwc3-msm.c` 驱动该线 | 启用次口前接入受控 VBUS 消费者。实测端口路径和 VBUS，再用 `lsusb -t`、`ethtool -i`、链路协商及双向吞吐确认 |

[项目记录](../README.zh-CN.md) 曾识别 RTL8153，当时未接网线。使用 `CONFIG_USB_RTL8152` 和 USB 枚举。下游次口还引用 MTP 的 extcon_usb1，A10 检测 VBUS、A9 控制 VBUS 输出、TLMM 101 为 ID，三者均标高有效。DP 继承 GPIO38 的 usbplug-cc 声明，合成后的 AUX 开关指向 FSA3030。应分别确认这些参考板信号的实际接线。**没有从这六棵树证实独立 Hub 复位脚、型号或 RTL8153 的物理上游端口**。125 不能直接标成 Hub RESET。读取 USB 拓扑、正反插及次口断电对照后，再决定是否需要板载 Hub 的电源时序节点。

充电参数不能直接照抄为主线策略。原 `batterydata-rtx-id1.dtsi` 指定 ID 1、原始范围 0–47000、最高 4400000 µV 和快充 3800 mA。`sm8150-htc_rtx-batt-common.dtsi` 另有温区限流、QC2/QC3 1700 mA、92% 再充和关机阈值 3320 mV。必须先核实电芯配置、测温、输入限流和直流切换，不能把这些上限当成实测工作点。

### 音频

`qcom/sm8150-audio-overlay.dtsi` 的 SLIMbus 控制器在 0x171c0000，Tavil PGD 地址为 `00 01 50 02 17 02`，IFD 为 `00 00 50 02 17 02`。WCD934x 中断 123、低有效复位 143，MCLK 9.6 MHz，四路麦偏压 1.8 V，S4A 供五路 1.8 V，BOB 供 3.3 V。树中证据到 WCD934x 家族，具体 WCD9340 后缀需读器件 ID。

- 基树缺少可直接挂接该板的完整 SLIMbus 声卡。先让 ADSP、APR、Q6AFE/ASM、SLIM 控制器和 WCD934x MFD/codec 依次就绪，再补 ASoC 机器驱动、时钟、DAI 链路和路由。用原始 PCM 回环验证采样率和时钟，之后才接 Android 音频层。
- XA 为 SEC MI2S，126/127 时钟、128/129 数据。XB 起改成 QUAT MI2S，137/138 时钟、139/140 数据，DAI 3、RX 2、TX 1、slave 0。对照 [现有音频记录](../docs/ARCHITECTURE.md) 的 AFE 0x1006，vendor 同时有 `mixer_paths_tavil_xa.xml` 和 `mixer_paths_tavil_xb.xml`。
- `htc/sm8150-audio-rt5-xb.dtsi` 关闭 9360，WSA 数为 0。TAS2557 两声道共用 18，C1/C2 分别中断，16 位、8 Ω、右声道回声参考。核对 `tas2557s_uCDSP.bin` 与 `tas2557s_uCDSP_PG21.bin` 的硬件代际。校准、温限和故障静音先就绪，再低电平分左右声道测试。禁止仅凭 I²C 应答判断发声正常。

## 4. X24 与 SDX50M 分开验证

| 层次 | HTC 4.14.83 | 主线 6.12 的切入点 |
|---|---|---|
| 内置 MSS | `pil_modem`，0x04080000，固件名 modem，依赖 esoc0 的关机顺序 | `remoteproc_mpss` 匹配 `qcom,sm8150-mpss-pas`，由 `drivers/remoteproc/qcom_q6v5_pas.c` 的 `mpss_resource_init` 管理。保留区 0x8d800000 长 0x09600000 |
| 控制通道 | SMEM 435/428、SMP2P、GLINK、QMI | 基树已描述 `smp2p-mpss` 与 `glink-edge`。检查 SMEM、SMP2P、RPMSG、QRTR 和远端服务，另补 IPA 的 SMP2P 条目 |
| 外置 SDX50M | `sdx5xm-external-soc.dtsi` 和 `sm8150-sdx50m.dtsi`，mdm3、MHI_0、PCIe1 0x1c08000，链路串 0305_01.01.00 | 先实现板级供电、状态、错误及关机顺序，再按真实 PCI ID、通道和事件环匹配 MHI。不要直接套用 SDX55 配置 |

外置基带的 PERST、CLKREQ、WAKE 分别是 102、103、104。MDM→AP 故障 53、状态 142，AP→MDM 故障 141、状态 135，软复位 C9。下游 `interrupt-map` 的第 1 项却指向 135，与属性名的方向有歧义，移植前需用原驱动和波形复核。MHI 地址窗口 0xa0000000–0xa4bfffff，池 0xa3c00000 长 16 MiB。不能把该窗口当作内置 MPSS 的固件区。

**主线用户空间的验证顺序**

1. 从同一设备及相符版本的授权固件源核实 `modem.mdt` 及其所有分段、ADSP 固件、远端文件系统约定。当前 vendor 顶层 firmware 中的 `modemuw.jsn` 不能替代基带，备份清单没有完整 modem 分区。DTS 中的子目录是拟议安装路径。保持校准、运营商配置和设备特有数据原样，不跨机复用。
2. 启用 QCOM_Q6V5_PAS、QCOM_SMEM、QCOM_SMP2P、RPMSG_QCOM_GLINK_SMEM、QRTR、QRTR_SMD 和所需 RMTFS 支持。确认实际需要的 rmtfs、pd-mapper、tqftpserv 及分区映射后再开放 MPSS。检查 `/sys/class/remoteproc/remoteproc*/{name,state,firmware}`，按名称定位，记录启动、崩溃、关机和恢复。只出现 running 不能证明数据通道可用。
3. 用 `qrtr-lookup` 核对节点和 QMI 服务，确认 UIM、DMS、NAS、WDS、WDA 各自归属。使用具备 QRTR 支持的 libqmi 先查询卡状态、信号、注册和数据格式。确认 ModemManager 的版本与插件能将 QRTR 节点匹配至实际数据网口，再用 `mmcli -L` 和调制解调器状态复核。不要假定固定节点号、固定 SIM 所有者或天然存在 cdc-wdm。
4. IPA 可传输后再配 QMAP、mux ID、MTU、承载与路由。验收分为注册、取得 IPv4/IPv6、双向传输、重拨和挂起恢复。之后单独验证 PCIe/MHI 对 5G 的影响，再联测关机依赖。控制面成功不说明有蜂窝数据。
5. 若保留 Android，vendor 的 `etc/init/qcrild.rc` 启动 `/vendor/bin/hw/qcrild`，VINTF 声明 Radio 1.2 和 RadioConfig 1.0。先在已工作的旧内核上确认服务注册、实例名、回调和死亡重连。Android 17 若只接受新版接口，需要实现 AIDL 适配，分别处理 SIM、网络、数据、配置、异步应答及错误语义。仅改 VINTF 版本无效。避免 qcrild 和 ModemManager 同时管理同一承载。

## 5. IPA 4.1 与 /dev/ipa

**工作量集中在新增硬件支持。** HTC 的 `qcom,ipa-hw-ver = <15>` 与 `include/uapi/linux/msm_ipa.h` 的 `IPA_HW_v4_1` 相符。上游 [ipa_version.h](https://github.com/torvalds/linux/blob/v6.12/drivers/net/ipa/ipa_version.h) 有 4.1 / GSI 2.0 枚举，但 [Makefile](https://github.com/torvalds/linux/blob/v6.12/drivers/net/ipa/Makefile) 无 4.1 数据文件，[ipa_main.c](https://github.com/torvalds/linux/blob/v6.12/drivers/net/ipa/ipa_main.c) 也无 SM8150 匹配。不能靠修改 compatible 或创建同名设备文件解决。

### 推荐路径：优先打通 Linux 网络设备

1. **资源。** 下游 `qcom/sm8150.dtsi:3572` 的 IPA 窗口为 0x01e00000 + 0x34000，GSI 为 0x01e04000 + 0x28000，SPI 311、432，AP EE 0。两窗口重叠。按 [qcom,ipa.yaml](https://github.com/torvalds/linux/blob/v6.12/Documentation/devicetree/bindings/net/qcom%2Cipa.yaml) 确认寄存器、共享 SRAM、GSI 三个区域的真实边界后再写 DTS。核实 core 时钟提供者、AOSS、memory/config 及可选 imem 路径。下游 msm-bus 投票需换算为 ICC 带宽。主线互连头有 MASTER_IPA 和 SLAVE_IPA_CFG，仍需验证路径及时钟提供者。
2. **地址空间。** 下游 AP、WLAN、uC 的 SID 为 0x520、0x521、0x522。AP IOVA 起点 0x20000000 长 0x40000000，uC 起点 0x40400000 长 0x1fc00000，属于不同上下文。逐一核对 DMA 一致性、IMEM 表和 uC 映射，不能将三个域简单并在一起。原树 IPA FW 为 0x98700000 长 0x10000，GSI 为 0x98710000 长 0x5000，两者在上游已有保留。
3. **版本表。** 对照 `drivers/platform/msm/ipa/ipa_v3/ipa_utils.c` 的 `ipa3_ep_mapping[IPA_4_1]`、`ipahal/` 和 `include/linux/ipa.h:1161`。以主线 `data/ipa_data-v4.2.c` 的结构为模板编写独立 4.1 数据，逐字段核对共享内存布局、资源组、序列类型、过滤能力、通道方向、事件环与聚合。下表是原始配置，TLV/AOS 不能直接填作主线环深度。

| AP 客户端 | IPA 端点 | GSI 通道 | TLV | AOS |
|---|---:|---:|---:|---:|
| APPS_CMD_PROD | 5 | 4 | 20 | 24 |
| APPS_LAN_PROD | 8 | 10 | 8 | 16 |
| APPS_LAN_CONS | 10 | 5 | 9 | 9 |
| APPS_WAN_PROD | 2 | 3 | 16 | 32 |
| APPS_WAN_CONS | 11 | 6 | 9 | 9 |

4. **驱动与握手。** 增补 Makefile 数据项、声明、IPA/GSI 版本分派、OF 匹配和绑定。按字段比较 4.0 GSI 与 4.1 所需寄存器，不能因枚举存在就假定寄存器兼容。下游 `sm8150-smp2p.dtsi` 的双向条目名为 ipa，主线基树未声明它们。确认 clock-query、setup-ready 和两个时钟状态位。Telstra 有 `ipa_fws.mdt`、b00–b04 与 ELF，按原加载方和固件格式核对 `qcom,gsi-loader`、memory-region 与 firmware-name，保留原平台的认证流程。
5. **验收。** 启用 QCOM_IPA 与 RMNET，先验证 DMA 命令通道、端点计数、固件就绪和 QMI 握手，再看 `ipa_modem.c` 创建的 `rmnet_ipa%d`。确认 mux 封装及硬件校验和后，测小包、大包、双向吞吐、丢包、重连、休眠唤醒和错误恢复。第一阶段用普通路由和 nftables，不把硬件 NAT 或 Wi-Fi 卸载当拨号前提。

### Android 旧接口的成本

下游 `ipa_v3/ipa.c` 注册字符设备，`ipa_i.h` 定义名称 ipa。用户协议包括 magic 0xcf 的 `ipa3_ioctl`、`compat_ipa3_ioctl`、异步事件、接口查询和句柄生命周期。vendor 中实际存在 ipacm、netmgrd、IPACM_cfg.xml、libipanat.so 与 librmnetctl.so。主线网络接口不能直接供旧二进制打开。

- 先用授权测试程序记录启动、拨号、共享和断线分别需要的命令、尺寸、返回值和事件顺序。将 GET_HW_VERSION、QUERY_INTF、ADD_HDR、ADD_RT_RULE、ADD_FLT_RULE 与 `ipa_hdr.c`、`ipa_rt.c`、`ipa_flt.c` 逐项对齐。另核对 `rmnet_ipa.c`、`rmnet_ipa_fd_ioctl.c` 与 `ipa_qmi_service.c`。冻结 ILP32、LP64 的结构布局和异步消息测试。
- 可修改调用方时，以 rtnetlink、QMI 和内核网络栈替换相应功能。必须运行旧二进制时，需独立兼容层实现已证实的查询、句柄、事务提交、通知和资源清理。未实现命令明确报错，不能伪报卸载成功。若必须整体前移旧驱动，则同时移植 GSI、DMA/IOMMU、ICC、电源、QMI 和网络设备接口。同一硬件只能由一个驱动管理。

## 6. Adreno 640 与图形栈

[KGSL 审计和完整 ioctl 表](../docs/soff-and-adreno-kgsl-audit.md) 给出 HTC 4.14 的实际边界。XA 对照树的 chipid 为 0x06040000，v2 合成树为 0x06040001。上游 [A6xx 表](https://github.com/torvalds/linux/blob/v6.12/drivers/gpu/drm/msm/adreno/a6xx_catalog.c#L905) 的 A640 项为后者，匹配 1 MiB GMEM、a630_sqe.fw、a640_gmu.bin、a640_zap.mdt。不要把相邻 A680 项算作 A640。

1. **主线方案。** 核实本机 GPU 修订和原厂固件完整性。按 `adreno_gpu.c` 的 zap-shader 子节点加载同一版本的分段文件，核对 GPU 保留区 0x98715000 长 0x2000、SMMU、时钟、GMU、电源域和 OPP 后一起启用 gmu、gpu。内核选 DRM_MSM 和 A6xx 所需依赖，在用户空间按所选 Mesa 版本构建 Freedreno Gallium（OpenGL ES）与 Turnip（Vulkan），选择 MSM DRM 后端。
2. **逐层测试。** 用 `drm_info` 定位 msm 渲染节点，确认无 IOMMU、固件或调频错误。先跑无窗口 EGL 和 Vulkan，再接 KMS、窗口系统及显示合成。用 `eglinfo`、`vulkaninfo --summary` 排除软件渲染，读取物理设备的 apiVersion 和 driverName。Vulkan 1.3 是验收目标，需相应特性、扩展和 CTS 结果。Android 还需 Vulkan HAL、分配器、合成器、DMA-BUF、格式修饰符与同步栅栏互通。
3. **保留 KGSL 的代价。** 旧 libgsl 依赖 /dev/kgsl-3d0。若整体前移，要适配 GPU 地址空间、页固定和回收、ION 到 DMA-BUF、上下文、命令提交、时间戳、dma_fence、调频及故障恢复，并回归 32 位兼容。不能用设备软链接模拟 DRM，不能令 KGSL 和 msm 同时绑定同一 GPU。若目标只是评估闭源库升级，应先在原内核隔离测试，避免同时改变两个变量。

## 7. 证据索引与复核

下游编译需保留目录关系和 `include/dt-bindings/input/linux-event-codes.h` 指向的 UAPI 文件。下面以 A 为例，`HTC` 指向解开的 HTC 源码，临时目录变量沿用前文。其余五版按表替换根文件即可。

```sh
d="$HTC/arch/arm64/boot/dts"
for f in "$d/qcom/sm8150-v2.dts" "$d/htc/sm8150-htc_rtx-a-overlay.dts"; do
  n=$(basename "$f" .dts)
  clang -E -nostdinc -I"$HTC/include" -I"$d" -D__DTS__ -x assembler-with-cpp "$f" > "$o/$n.i"
  dtc -@ -I dts -O dtb -o "$o/$n.dtb" "$o/$n.i"
done
fdtoverlay -i "$o/sm8150-v2.dtb" -o "$o/a.dtb" "$o/sm8150-htc_rtx-a-overlay.dtb"
dtc -I dtb -O dts -o "$o/a.dts" "$o/a.dtb"
```

按预处理行标志统计，共 95 个 DTS/DTSI 文件。六组合成树的 97 个命名电源节点在最小值、最大值、初值、常开与启动标记上相同。下列清单合并 705 条 pins 声明、124 条 GPIO 引用和 3 条直接中断声明。它们说明软件配置，无法从中还原未写入树的 PCB 网络。

<details>
<summary>附表一　编译器实际展开的下游包含关系</summary>

相对 arch/arm64/boot/dts。按父文件合并重复边，子文件名从左至右为展开顺序。只列设备树文件，宏头文件由同一源码包提供。

~~~
htc/sm8150-htc_rtx-a-overlay.dts
  → qcom/sm8150-mtp.dtsi
  → qcom/sm8150-mtp-audio-overlay.dtsi
  → qcom/sdx5xm-external-soc.dtsi
  → qcom/sm8150-sdx50m.dtsi
  → htc/sm8150-htc-common.dtsi
  → htc/sm8150-htc_rtx.dtsi
  → htc/sm8150-htc_rtx-batt-xc.dtsi
  → htc/sm8150-htc_rtx-usb.dtsi
  → htc/sm8150-audio-rt5-xb.dtsi
  → htc/sm8150-htc_rt5-sensor.dtsi
  → htc/sm8150-htc_rtx-key.dtsi
  → htc/sm8150-htc_rt5-xa-nc-pins.dtsi
  → htc/sm8150-htc_rt5-xa_touch.dtsi
  → htc/sm8150-htc_rtx-xc_fan.dtsi
  → htc/sm8150-htc_rtx-fingerprint.dtsi
htc/sm8150-htc_rtx-batt-common.dtsi
  → htc/batterydata-rtx-id1.dtsi
htc/sm8150-htc_rtx-batt-xb.dtsi
  → htc/sm8150-htc_rtx-batt-common.dtsi
htc/sm8150-htc_rtx-batt-xc.dtsi
  → htc/sm8150-htc_rtx-batt-xb.dtsi
htc/sm8150-htc_rtx-xa-overlay.dts
  → qcom/sm8150-mtp.dtsi
  → qcom/sm8150-mtp-audio-overlay.dtsi
  → qcom/sdx5xm-external-soc.dtsi
  → qcom/sm8150-sdx50m.dtsi
  → htc/sm8150-htc-common.dtsi
  → htc/sm8150-htc_rtx.dtsi
  → htc/sm8150-htc_rtx-batt-common.dtsi
  → htc/sm8150-htc_rtx-usb.dtsi
  → htc/sm8150-audio-rt5-xa.dtsi
  → htc/sm8150-htc_rt5-sensor.dtsi
  → htc/sm8150-htc_rtx-key.dtsi
  → htc/sm8150-htc_rt5-xa-nc-pins.dtsi
  → htc/sm8150-htc_rt5-xa_touch.dtsi
  → htc/sm8150-htc_rt5-fan.dtsi
htc/sm8150-htc_rtx-xa02-overlay.dts
  → qcom/sm8150-mtp.dtsi
  → qcom/sm8150-mtp-audio-overlay.dtsi
  → qcom/sdx5xm-external-soc.dtsi
  → qcom/sm8150-sdx50m.dtsi
  → htc/sm8150-htc-common.dtsi
  → htc/sm8150-htc_rtx.dtsi
  → htc/sm8150-htc_rtx-batt-common.dtsi
  → htc/sm8150-htc_rtx-usb.dtsi
  → htc/sm8150-audio-rt5-xa.dtsi
  → htc/sm8150-htc_rt5-sensor.dtsi
  → htc/sm8150-htc_rtx-key.dtsi
  → htc/sm8150-htc_rt5-xa-nc-pins.dtsi
  → htc/sm8150-htc_rt5-xa_touch.dtsi
  → htc/sm8150-htc_rt5-fan.dtsi
htc/sm8150-htc_rtx-xb-overlay.dts
  → qcom/sm8150-mtp.dtsi
  → qcom/sm8150-mtp-audio-overlay.dtsi
  → qcom/sdx5xm-external-soc.dtsi
  → qcom/sm8150-sdx50m.dtsi
  → htc/sm8150-htc-common.dtsi
  → htc/sm8150-htc_rtx.dtsi
  → htc/sm8150-htc_rtx-batt-xb.dtsi
  → htc/sm8150-htc_rtx-usb.dtsi
  → htc/sm8150-audio-rt5-xb.dtsi
  → htc/sm8150-htc_rt5-sensor.dtsi
  → htc/sm8150-htc_rtx-key.dtsi
  → htc/sm8150-htc_rt5-xa-nc-pins.dtsi
  → htc/sm8150-htc_rt5-xa_touch.dtsi
  → htc/sm8150-htc_rt5-fan.dtsi
  → htc/sm8150-htc_rtx-fingerprint.dtsi
htc/sm8150-htc_rtx-xc01-overlay.dts
  → qcom/sm8150-mtp.dtsi
  → qcom/sm8150-mtp-audio-overlay.dtsi
  → qcom/sdx5xm-external-soc.dtsi
  → qcom/sm8150-sdx50m.dtsi
  → htc/sm8150-htc-common.dtsi
  → htc/sm8150-htc_rtx.dtsi
  → htc/sm8150-htc_rtx-batt-xc.dtsi
  → htc/sm8150-htc_rtx-usb.dtsi
  → htc/sm8150-audio-rt5-xb.dtsi
  → htc/sm8150-htc_rt5-sensor.dtsi
  → htc/sm8150-htc_rtx-key.dtsi
  → htc/sm8150-htc_rt5-xa-nc-pins.dtsi
  → htc/sm8150-htc_rt5-xa_touch.dtsi
  → htc/sm8150-htc_rtx-xc_fan.dtsi
  → htc/sm8150-htc_rtx-fingerprint.dtsi
htc/sm8150-htc_rtx-xc02-overlay.dts
  → qcom/sm8150-mtp.dtsi
  → qcom/sm8150-mtp-audio-overlay.dtsi
  → qcom/sdx5xm-external-soc.dtsi
  → qcom/sm8150-sdx50m.dtsi
  → htc/sm8150-htc-common.dtsi
  → htc/sm8150-htc_rtx.dtsi
  → htc/sm8150-htc_rtx-batt-xc.dtsi
  → htc/sm8150-htc_rtx-usb.dtsi
  → htc/sm8150-audio-rt5-xb.dtsi
  → htc/sm8150-htc_rt5-sensor.dtsi
  → htc/sm8150-htc_rtx-key.dtsi
  → htc/sm8150-htc_rt5-xa-nc-pins.dtsi
  → htc/sm8150-htc_rt5-xa_touch.dtsi
  → htc/sm8150-htc_rtx-xc_fan.dtsi
  → htc/sm8150-htc_rtx-fingerprint.dtsi
htc/sm8150-htc_rtx.dtsi
  → htc/dsi-panel-ft8607-truly-hd-video.dtsi
qcom/sm8150-audio-overlay.dtsi
  → qcom/sm8150-wcd.dtsi
  → qcom/msm-wsa881x.dtsi
qcom/sm8150-audio.dtsi
  → qcom/msm-audio-lpass.dtsi
qcom/sm8150-mtp-audio-overlay.dtsi
  → qcom/sm8150-audio-overlay.dtsi
qcom/sm8150-mtp.dtsi
  → qcom/sm8150-pmic-overlay.dtsi
  → qcom/sm8150-sde-display.dtsi
  → qcom/sm8150-camera-sensor-mtp.dtsi
  → qcom/sm8150-thermal-overlay.dtsi
  → qcom/smb1390.dtsi
  → qcom/smb1355.dtsi
  → qcom/fg-gen4-batterydata-alium-3600mah.dtsi
qcom/sm8150-pmic-overlay.dtsi
  → qcom/pm8150.dtsi
  → qcom/pm8150b.dtsi
  → qcom/pm8150l.dtsi
qcom/sm8150-sde-display.dtsi
  → qcom/dsi-panel-sim-video.dtsi
  → qcom/dsi-panel-sim-cmd.dtsi
  → qcom/dsi-panel-sim-dsc375-cmd.dtsi
  → qcom/dsi-panel-sim-dualmipi-video.dtsi
  → qcom/dsi-panel-sim-dualmipi-cmd.dtsi
  → qcom/dsi-panel-sim-dualmipi-dsc375-cmd.dtsi
  → qcom/dsi-panel-sim-sec-hd-cmd.dtsi
  → qcom/dsi-panel-sharp-dsc-4k-video.dtsi
  → qcom/dsi-panel-sharp-dsc-4k-cmd.dtsi
  → qcom/dsi-panel-nt35597-truly-dualmipi-wqxga-video.dtsi
  → qcom/dsi-panel-nt35597-truly-dualmipi-wqxga-cmd.dtsi
  → qcom/dsi-panel-nt35597-truly-dsc-wqxga-cmd.dtsi
  → qcom/dsi-panel-nt35597-truly-dsc-wqxga-video.dtsi
  → qcom/dsi-panel-nt35695b-truly-fhd-video.dtsi
  → qcom/dsi-panel-nt35695b-truly-fhd-cmd.dtsi
  → qcom/dsi-panel-sharp-1080p-cmd.dtsi
  → qcom/dsi-panel-sharp-dualmipi-1080p-120hz.dtsi
  → qcom/dsi-panel-s6e3ha3-amoled-dualmipi-wqhd-cmd.dtsi
  → qcom/dsi-panel-sw43404-amoled-dsc-wqhd-cmd.dtsi
  → qcom/dsi-panel-sw43404-amoled-dsc-wqhd-video.dtsi
  → qcom/dsi-panel-sw43404-amoled-dsc-fhd-plus-cmd.dtsi
  → qcom/dsi-panel-nt36850-truly-dualmipi-wqhd-cmd.dtsi
qcom/sm8150-v2.dts
  → qcom/sm8150-v2.dtsi
qcom/sm8150-v2.dtsi
  → qcom/sm8150.dtsi
  → qcom/sm8150-v2-camera.dtsi
  → qcom/msm-arm-smmu-sm8150-v2.dtsi
  → qcom/sm8150-gpu-v2.dtsi
qcom/sm8150.dts
  → qcom/sm8150.dtsi
qcom/sm8150.dtsi
  → qcom/skeleton64.dtsi
  → qcom/sm8150-gdsc.dtsi
  → qcom/sm8150-sde-pll.dtsi
  → qcom/sm8150-sde.dtsi
  → qcom/msm-rdbg.dtsi
  → qcom/sm8150-camera.dtsi
  → qcom/msm-qvr-external.dtsi
  → qcom/sm8150-pinctrl.dtsi
  → qcom/sm8150-slpi-pinctrl.dtsi
  → qcom/sm8150-regulator.dtsi
  → qcom/sm8150-ion.dtsi
  → qcom/sm8150-bus.dtsi
  → qcom/sm8150-pcie.dtsi
  → qcom/sm8150-smp2p.dtsi
  → qcom/sm8150-coresight.dtsi
  → qcom/msm-arm-smmu-sm8150.dtsi
  → qcom/sm8150-qupv3.dtsi
  → qcom/sm8150-npu.dtsi
  → qcom/sm8150-pm.dtsi
  → qcom/sm8150-audio.dtsi
  → qcom/sm8150-vidc.dtsi
  → qcom/sm8150-thermal.dtsi
  → qcom/sm8150-usb.dtsi
  → qcom/sm8150-gpu.dtsi
  → qcom/sm8150-mhi.dtsi
~~~

</details>

<details>
<summary>附表二　合成树 A 的全部命名电源、投票与供电引用</summary>

最小、最大、初值取 regulator-min-microvolt、regulator-max-microvolt、qcom,init-voltage。普通电压单位为 µV，含 level 的行为下游等级编码。AO、SO 是同轨投票。末列按 phandle 反查直接引用的节点和属性，包含停用和参考设计节点。空项不推断为零。

| 名称 | 最小 | 最大 | 初值 | 常开 / 启动 | 直接引用 |
|---|---:|---:|---:|---|---|
| `actuator_triple_rear_aux2_regulator` | 3300000 | 3300000 | — | — / — | `actuator_triple_rear_aux2.cam_vaf` |
| `actuator_triple_rear_aux_regulator` | 3300000 | 3300000 | — | — / — | `actuator_triple_rear_aux.cam_vaf` |
| `actuator_triple_rear_regulator` | 3300000 | 3300000 | — | — / — | `actuator_triple_rear.cam_vaf` |
| `display_panel_avdd_eldo` | 1800000 | 1800000 | — | — / 是 | `sde_dsi1.vdd` |
| `emac_gdsc` | — | — | — | — / — | — |
| `pcie_0_gdsc` | — | — | — | — / — | `pcie0.gdsc-vdd` |
| `pcie_1_gdsc` | — | — | — | — / — | `pcie1.gdsc-vdd` |
| `ufs_card_gdsc` | — | — | — | — / — | — |
| `ufs_phy_gdsc` | — | — | — | — / — | `ufs_ice.vdd-hba`、`ufshc_mem.vdd-hba` |
| `usb30_prim_gdsc` | — | — | — | — / — | `usb0.USB3_GDSC` |
| `usb30_sec_gdsc` | — | — | — | — / — | `usb1.USB3_GDSC` |
| `hlos1_vote_aggre_noc_mmu_audio_tbu_gdsc` | — | — | — | — / — | `adsp_tbu.vdd` |
| `hlos1_vote_aggre_noc_mmu_tbu1_gdsc` | — | — | — | — / — | `anoc_1_tbu.vdd` |
| `hlos1_vote_aggre_noc_mmu_tbu2_gdsc` | — | — | — | — / — | `anoc_2_tbu.vdd` |
| `hlos1_vote_aggre_noc_mmu_pcie_tbu_gdsc` | — | — | — | — / — | `anoc_1_pcie_tbu.vdd` |
| `hlos1_vote_mmnoc_mmu_tbu_hf0_gdsc` | — | — | — | — / — | `mnoc_hf_0_tbu.vdd` |
| `hlos1_vote_mmnoc_mmu_tbu_sf_gdsc` | — | — | — | — / — | `mnoc_sf_0_tbu.vdd` |
| `hlos1_vote_mmnoc_mmu_tbu_hf1_gdsc` | — | — | — | — / — | `mnoc_hf_1_tbu.vdd` |
| `hlos1_vote_turing_mmu_tbu0_gdsc` | — | — | — | — / — | — |
| `hlos1_vote_turing_mmu_tbu1_gdsc` | — | — | — | — / — | — |
| `bps_gdsc` | — | — | — | — / — | `cam_bps.bps-vdd` |
| `ipe_0_gdsc` | — | — | — | — / — | `cam_ipe0.ipe0-vdd` |
| `ipe_1_gdsc` | — | — | — | — / — | `cam_ipe1.ipe1-vdd` |
| `ife_0_gdsc` | — | — | — | — / — | `cam_csid0.ife0`、`cam_vfe0.ife0` |
| `ife_1_gdsc` | — | — | — | — / — | `cam_csid1.ife1`、`cam_vfe1.ife1` |
| `titan_top_gdsc` | — | — | — | — / — | `cam_csiphy0.gdscr`、`cam_csiphy1.gdscr`、`cam_csiphy2.gdscr`、`cam_csiphy3.gdscr`、`cam_cci0.gdscr`、`cam_cci0/qcom,cam-sensor@6.cam_clk`、`cam_cci0/qcom,cam-sensor@5.cam_clk`、`cam_cci0/qcom,cam-sensor@4.cam_clk`、`cam_cci0/qcom,cam-sensor@3.cam_clk`、`cam_cci0/qcom,cam-sensor@2.cam_clk`、`cam_cci0/qcom,cam-sensor@1.cam_clk`、`cam_cci0/qcom,cam-sensor@0.cam_clk`、`eeprom_triple_rear_aux2.cam_clk`、`eeprom_triple_rear_aux.cam_clk`、`eeprom_triple_rear.cam_clk`、`eeprom_front.cam_clk`、`eeprom_rear_aux.cam_clk`、`eeprom_rear.cam_clk`、`cam_cci1.gdscr`、`soc/qcom,cam-cpas@ac40000.camss-vdd`、`soc/qcom,cpas-cdm0@ac48000.camss`、`cam_csid0.camss`、`cam_vfe0.camss`、`cam_csid1.camss`、`cam_vfe1.camss`、`cam_csid_lite0.camss`、`cam_vfe_lite0.camss`、`cam_csid_lite1.camss`、`cam_vfe_lite1.camss`、`cam_a5.camss-vdd`、`cam_jpeg_enc.camss-vdd`、`cam_jpeg_dma.camss-vdd`、`cam_fd.camss-vdd`、`cam_lrme.camss` |
| `mdss_core_gdsc` | — | — | — | — / — | `mdss_core_gdsc.proxy`、`mdss_dsi0_pll.gdsc`、`mdss_dsi1_pll.gdsc`、`mdss_mdp.sde-vdd`、`sde_rscc.vdd`、`mdss_rotator.rot-vdd` |
| `gpu_cx_gdsc` | — | — | — | — / — | `msm_gpu.vddcx`、`gmu.vddcx`、`kgsl_smmu.vdd` |
| `gpu_gx_gdsc` | — | — | — | — / — | `msm_gpu.vdd`、`gmu.vdd` |
| `mvsc_gdsc` | — | — | — | — / — | `soc/qcom,venus@aae0000.vdd`、`msm_vidc.iris-ctl` |
| `mvs0_gdsc` | — | — | — | — / — | `msm_vidc.vcodec` |
| `mvs1_gdsc` | — | — | — | — / — | `msm_vidc.cvp` |
| `npu_core_gdsc` | — | — | — | — / — | `clock_npucc.vdd_gdsc`、`tpdm_npu.vdd`、`msm_npu.vdd` |
| `ibb` | 800000 | 5400000 | — | — / — | — |
| `ab` | 4600000 | 6100000 | — | — / — | — |
| `oledb` | 4925000 | 8100000 | — | — / — | — |
| `lcdb_bst` | 4700000 | 6275000 | — | — / — | — |
| `lcdb_ncp` | 4000000 | 6000000 | — | — / — | `sde_dsi1.ibb`、`sde_dsi.ibb` |
| `lcdb_ldo` | 4000000 | 6000000 | — | — / — | `sde_dsi1.lab`、`sde_dsi.lab` |
| `smb5-vbus` | — | — | — | — / — | `pm8150b_pdphy.vbus` |
| `smb5-vconn` | — | — | — | — / — | `pm8150b_pdphy.vconn` |
| `pm8150_s4` | 1800000 | 1800000 | — | — / — | `ufshc_mem.vccq2`、`wcd9360_cdc.cdc-vdd-px`、`wcd9360_cdc.cdc-vdd-buck-sido`、`wcd934x_cdc.cdc-vddpx-1`、`wcd934x_cdc.cdc-vdd-rx-h`、`wcd934x_cdc.cdc-vdd-tx-h`、`wcd934x_cdc.cdc-buck-sido`、`wcd934x_cdc.cdc-vdd-buck`、`aqt1000_cdc.cdc-vdd-buck`、`aqt1000_cdc.cdc-vdd-rxtx` |
| `pm8150_s1_level` | 17 | 65536 | — | — / — | `pil_modem.vdd_mss` |
| `pm8150_s2` | 600000 | 600000 | 600000 | — / — | — |
| `pm8150_s3_level` | 17 | 65536 | — | — / — | — |
| `pm8150_s5` | 1904000 | 2040000 | 1904000 | — / — | `wcd9360_cdc.cdc-vdd-ldo-rxtx`、`wil6210.vddio` |
| `pm8150_s6` | 920000 | 1128000 | 920000 | — / — | — |
| `pm8150_l1` | 752000 | 752000 | 752000 | — / — | `icnss.vdd-cx-mx` |
| `pm8150_l2` | 3072000 | 3072000 | 3072000 | — / — | `pm8150b_pdphy.vdd-pdphy`、`usb2_phy0.vdda33`、`usb2_phy1.vdda33` |
| `pm8150_l3` | 480000 | 932000 | 480000 | — / — | — |
| `pm8150_l4_level` | 17 | 65536 | — | — / — | `pil_ssc.vdd_mx` |
| `pm8150_l5` | 880000 | 880000 | 880000 | — / — | `mdss_dsi_phy0.vdda-0p9`、`mdss_dsi_phy1.vdda-0p9`、`sde_dp.vdda-0p9`、`ufsphy_mem.vdda-phy`、`soc/rpmh-regulator-ldoa5.proxy`、`pcie0.vreg-0.9`、`pcie1.vreg-0.9`、`usb2_phy0.vdd`、`usb_qmp_dp_phy.vdd`、`usb2_phy1.vdd`、`usb_qmp_phy.vdd` |
| `pm8150_l5_ao` | 880000 | 880000 | 880000 | — / — | `lmh_dcvs1.isens_vref_0p8` |
| `pm8150_l5_so` | 880000 | 880000 | 880000 | — / — | — |
| `pm8150_l6` | 1200000 | 1200000 | 1200000 | — / — | — |
| `pm8150_l7` | 1800000 | 1800000 | 1800000 | — / — | `icnss.vdd-1.8-xo`、`bluetooth.qca,bt-vdd-core` |
| `pm8150_l8_level` | 17 | 65536 | — | — / — | `clock_scc.vdd_scc_cx`、`pil_ssc.vdd_cx` |
| `pm8150_l9` | 1200000 | 1200000 | 1200000 | — / — | `ufshc_mem.qcom,vddp-ref-clk`、`ufshc_mem.vccq` |
| `pm8150_l10` | 2504000 | 2960000 | 2504000 | — / — | `ufshc_mem.vcc` |
| `pm8150_l11` | 800000 | 800000 | 800000 | — / — | — |
| `pm8150_l12` | 1800000 | 1800000 | 1800000 | — / — | `usb2_phy0.vdda18`、`usb2_phy1.vdda18` |
| `pm8150_l12_ao` | 1800000 | 1800000 | 1800000 | — / — | `lmh_dcvs1.isens_vref_1p8` |
| `pm8150_l12_so` | 1800000 | 1800000 | 1800000 | — / — | — |
| `pm8150_l13` | 2704000 | 2704000 | 2704000 | — / — | — |
| `pm8150_l14` | 1800000 | 1880000 | 1800000 | — / — | `sde_dsi1.vddio`、`sde_dsi.vddio`、`soc/rpmh-regulator-ldoa14.proxy` |
| `pm8150_l15` | 1704000 | 1704000 | 1704000 | — / — | — |
| `pm8150_l16` | 2704000 | 2960000 | 2704000 | — / — | — |
| `pm8150_l17` | 2800000 | 2800000 | 2800000 | — / — | `sde_dsi.vdd` |
| `pm8150_l18` | 880000 | 912000 | 880000 | — / — | — |
| `pm8150l_s1` | 1128000 | 1128000 | 1128000 | — / — | — |
| `pm8150l_s2_level` | 17 | 65536 | — | — / — | `gpu_gx_gdsc.parent`、`gpu_gx_gdsc.vdd_parent` |
| `pm8150l_s4_level` | 17 | 65536 | — | — / — | `clock_camcc.vdd_mx`、`clock_gpucc.vdd_mx`、`soc/qcom,spss@1880000.vdd_mx`、`mx_cdev.regulator-cdev`、`soc/rpmh-regulator-cxlvl.pm8150l_s6_level-parent` |
| `pm8150l_s4_level_ao` | 17 | 65536 | — | — / — | `soc/rpmh-regulator-cxlvl.pm8150l_s6_level_ao-parent` |
| `pm8150l_s5_level` | 65 | 65536 | — | — / — | `bps_gdsc.parent`、`bps_gdsc.vdd_parent`、`ipe_0_gdsc.parent`、`ipe_0_gdsc.vdd_parent`、`ipe_1_gdsc.parent`、`ipe_1_gdsc.vdd_parent`、`ife_0_gdsc.parent`、`ife_0_gdsc.vdd_parent`、`ife_1_gdsc.parent`、`ife_1_gdsc.vdd_parent`、`titan_top_gdsc.parent`、`titan_top_gdsc.vdd_parent`、`mdss_core_gdsc.parent`、`mdss_core_gdsc.vdd_parent`、`mvsc_gdsc.parent`、`mvsc_gdsc.vdd_parent`、`mvs0_gdsc.parent`、`mvs0_gdsc.vdd_parent`、`mvs1_gdsc.parent`、`mvs1_gdsc.vdd_parent`、`mdss_mdp.mmcx`、`clock_gcc.vdd_mm`、`clock_videocc.vdd_mm`、`clock_camcc.vdd_mm`、`clock_dispcc.vdd_mm`、`slv_qhs_camera_cfg.mmcx`、`slv_qhs_display_cfg.mmcx`、`slv_qhs_venus_cfg.mmcx` |
| `pm8150l_s5_level_ao` | 65 | 65536 | — | — / — | `mm_cx_cdev.regulator-cdev` |
| `pm8150l_s5_level_so` | 65 | 65536 | — | — / — | — |
| `pm8150l_s6_level` | 17 | 65536 | — | — / — | `gpu_cx_gdsc.parent`、`clock_gcc.vdd_cx`、`clock_npucc.vdd_cx`、`clock_gpucc.vdd_cx`、`pil_modem.vdd_cx`、`soc/qcom,lpass@17300000.vdd_cx`、`soc/qcom,spss@1880000.vdd_cx`、`soc/qcom,turing@8300000.vdd_cx`、`pcie0.vreg-cx`、`pcie1.vreg-cx`、`tpdm_npu.vdd_cx`、`msm_npu.vdd_cx` |
| `pm8150l_s6_level_ao` | 17 | 65536 | — | — / — | `clock_gcc.vdd_cx_ao` |
| `pm8150l_s8` | 1352000 | 1352000 | 1352000 | — / — | — |
| `pm8150l_l1` | 1800000 | 1800000 | — | — / — | `cam_cci0/qcom,cam-sensor@6.cam_vio`、`cam_cci0/qcom,cam-sensor@5.cam_vio`、`cam_cci0/qcom,cam-sensor@4.cam_vio`、`cam_cci0/qcom,cam-sensor@3.cam_vio`、`cam_cci0/qcom,cam-sensor@2.cam_vio`、`cam_cci0/qcom,cam-sensor@1.cam_vio`、`cam_cci0/qcom,cam-sensor@0.cam_vio`、`eeprom_triple_rear_aux2.cam_vio`、`eeprom_triple_rear_aux.cam_vio`、`eeprom_triple_rear.cam_vio`、`eeprom_front.cam_vio`、`eeprom_rear_aux.cam_vio`、`eeprom_rear.cam_vio` |
| `pm8150l_l2` | 1304000 | 1304000 | 1304000 | — / — | `icnss.vdd-1.3-rfa`、`bluetooth.qca,bt-vdd-pa` |
| `pm8150l_l3` | 1200000 | 1200000 | 1200000 | — / — | `mdss_dsi0.vdda-1p2`、`mdss_dsi1.vdda-1p2`、`sde_dp.vdda-1p2`、`cam_csiphy0.mipi-csi-vdd`、`cam_csiphy1.mipi-csi-vdd`、`cam_csiphy2.mipi-csi-vdd`、`cam_csiphy3.mipi-csi-vdd`、`ufsphy_mem.vdda-pll`、`soc/rpmh-regulator-ldoc3.proxy`、`pcie0.vreg-1.8`、`pcie1.vreg-1.8`、`usb_qmp_dp_phy.core`、`usb_qmp_phy.core` |
| `pm8150l_l4` | 1704000 | 2928000 | 1704000 | — / — | — |
| `pm8150l_l5` | 1704000 | 2928000 | 1704000 | — / — | — |
| `pm8150l_l6` | 1800000 | 2960000 | 1800000 | — / — | `sdhc_2.vdd-io` |
| `pm8150l_l7` | 2856000 | 3104000 | 2856000 | 是 / 是 | — |
| `pm8150l_l8` | 1800000 | 1800000 | — | 是 / 是 | `qupv3_se7_i2c/g_sensor_bma250@18.SR_1v8` |
| `pm8150l_l9` | 2704000 | 2960000 | 2704000 | — / — | `sdhc_2.vdd` |
| `pm8150l_l10` | 3000000 | 3312000 | 3000000 | — / — | — |
| `pm8150l_l11` | 3000000 | 3312000 | 3000000 | — / — | `icnss.vdd-3.3-ch0`、`bluetooth.qca,bt-vdd-ldo` |
| `pm8150l_bob` | 3008000 | 4000000 | 3312000 | — / — | `actuator_triple_rear_aux2_regulator.vin`、`actuator_triple_rear_aux_regulator.vin`、`actuator_triple_rear_regulator.vin`、`cam_cci0/qcom,cam-sensor@6.cam_vana`、`cam_cci0/qcom,cam-sensor@5.cam_vana`、`cam_cci0/qcom,cam-sensor@4.cam_vana`、`cam_cci0/qcom,cam-sensor@3.cam_bob`、`cam_cci0/qcom,cam-sensor@2.cam_bob`、`cam_cci0/qcom,cam-sensor@1.cam_bob`、`cam_cci0/qcom,cam-sensor@0.cam_bob`、`eeprom_triple_rear_aux2.cam_vana`、`eeprom_triple_rear_aux.cam_vana`、`eeprom_triple_rear.cam_vana`、`wcd9360_cdc.cdc-vdd-pa`、`wcd9360_cdc.cdc-vdd-mic-bias`、`wcd934x_cdc.cdc-vdd-3v3`、`aqt1000_cdc.cdc-vdd-vbat` |
| `pm8150l_bob_ao` | 3008000 | 4000000 | 3008000 | — / — | — |
| `pm8009_s2` | 2856000 | 2856000 | — | — / — | `cam_cci0/qcom,cam-sensor@6.cam_vdig`、`cam_cci0/qcom,cam-sensor@5.cam_vdig`、`cam_cci0/qcom,cam-sensor@4.cam_vdig`、`eeprom_triple_rear_aux2.cam_vdig`、`eeprom_triple_rear_aux.cam_vdig`、`eeprom_triple_rear.cam_vdig`、`eeprom_front.cam_vaf`、`eeprom_rear_aux.cam_vaf`、`eeprom_rear.cam_vaf`、`ois_rear.cam_vaf`、`actuator_front.cam_vaf`、`actuator_rear_aux.cam_vaf`、`actuator_rear.cam_vaf` |
| `pm8009_l2` | 1200000 | 1200000 | — | — / — | `cam_cci0/qcom,cam-sensor@3.cam_vdig`、`cam_cci0/qcom,cam-sensor@2.cam_vdig`、`cam_cci0/qcom,cam-sensor@1.cam_vdig`、`cam_cci0/qcom,cam-sensor@0.cam_vdig`、`eeprom_front.cam_vdig`、`eeprom_rear_aux.cam_vdig`、`eeprom_rear.cam_vdig` |
| `pm8009_l5` | 2800000 | 2800000 | — | — / — | `cam_cci0/qcom,cam-sensor@3.cam_vana`、`cam_cci0/qcom,cam-sensor@0.cam_vana`、`eeprom_rear.cam_vana` |
| `pm8009_l6` | 2856000 | 2856000 | — | — / — | `cam_cci0/qcom,cam-sensor@2.cam_vana`、`cam_cci0/qcom,cam-sensor@1.cam_vana`、`eeprom_front.cam_vana`、`eeprom_rear_aux.cam_vana` |
| `refgen` | — | — | — | — / — | — |

</details>

<details>
<summary>附表三　GPIO 引用清单（六版合并）</summary>

全指六版都有这条声明。位置用最近的 DTS 符号加相对路径，或完整路径。保留下游属性名和原始标志，驱动强度单位为 mA。引脚组包含互斥功能、无消费者的模板及关闭节点，不表示全部同时生效。引用收录 GPIO 三元组，中断单列直接指定 GPIO 控制器的两单元中断，复合 interrupt-map 见正文。

~~~
板型  控制器  引脚  位置  属性
全  pm8150_gpios  1  soc/qcom,qbt1000  qcom,finger-detect-gpio 0x0
全  pm8150_gpios  6  soc/gpio_keys/vol_up  gpios 0x1
全  pm8150_gpios  9  extcon_usb1  vbus-out-gpio 0x0
全  pm8150_gpios  10  extcon_usb1  vbus-gpio 0x0
XB/XC01/XC02/A  pm8150b_gpios  2  pm8150b_charger  htc,acok-dcjack-ovp-gpio 0x0
全  pm8150b_gpios  5  pm8150b_charger  htc,acok-usb-gpio 0x0
XC01/XC02/A  pm8150b_gpios  12  pm8150b_charger  htc,acok-dcjack-switch-gpio 0x0
全  pm8150l_gpios  1  qupv3_se4_i2c/tas2557s@4c  ti,irq-gpio-left 0x0
全  pm8150l_gpios  2  qupv3_se4_i2c/tas2557s@4c  ti,irq-gpio-right 0x0
全  pm8150l_gpios  9  mdm3  qcom,ap2mdm-soft-reset-gpio 0x0
全  tlmm  6  dsi_dual_nt35597_truly_cmd  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_dual_nt35597_truly_video  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_dual_sim_cmd  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_dual_sim_dsc_375_cmd  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_dual_sim_vid  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_ft8607_video  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_nt35597_truly_dsc_cmd  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_nt35597_truly_dsc_video  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_nt35695b_truly_fhd_cmd  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_nt35695b_truly_fhd_video  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_sharp_4k_dsc_cmd  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_sharp_4k_dsc_video  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_sim_cmd  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_sim_dsc_375_cmd  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_sim_sec_hd_cmd  qcom,platform-reset-gpio 0x0
全  tlmm  6  dsi_sim_vid  qcom,platform-reset-gpio 0x0
全  tlmm  7  dsi_dual_nt35597_truly_cmd  qcom,panel-mode-gpio 0x0
全  tlmm  7  dsi_dual_nt35597_truly_video  qcom,panel-mode-gpio 0x0
全  tlmm  7  dsi_nt35597_truly_dsc_cmd  qcom,panel-mode-gpio 0x0
全  tlmm  7  dsi_nt35597_truly_dsc_video  qcom,panel-mode-gpio 0x0
全  tlmm  7  dsi_nt35695b_truly_fhd_cmd  qcom,panel-mode-gpio 0x0
全  tlmm  7  dsi_nt35695b_truly_fhd_video  qcom,panel-mode-gpio 0x0
全  tlmm  7  dsi_sharp_4k_dsc_cmd  qcom,panel-mode-gpio 0x0
全  tlmm  7  dsi_sharp_4k_dsc_video  qcom,panel-mode-gpio 0x0
全  tlmm  7  dsi_sim_sec_hd_cmd  qcom,panel-mode-gpio 0x0
全  tlmm  8  dsi_dual_nt35597_truly_cmd  qcom,platform-te-gpio 0x0
全  tlmm  8  dsi_dual_nt35597_truly_video  qcom,platform-te-gpio 0x0
全  tlmm  8  dsi_ft8607_video  qcom,platform-te-gpio 0x0
全  tlmm  8  dsi_nt35597_truly_dsc_cmd  qcom,platform-te-gpio 0x0
全  tlmm  8  dsi_nt35597_truly_dsc_video  qcom,platform-te-gpio 0x0
全  tlmm  8  dsi_nt35695b_truly_fhd_cmd  qcom,platform-te-gpio 0x0
全  tlmm  8  dsi_nt35695b_truly_fhd_video  qcom,platform-te-gpio 0x0
全  tlmm  8  dsi_sharp_4k_dsc_cmd  qcom,platform-te-gpio 0x0
全  tlmm  8  dsi_sharp_4k_dsc_video  qcom,platform-te-gpio 0x0
全  tlmm  8  sde_dsi  qcom,platform-te-gpio 0x0
全  tlmm  9  sde_dsi1  qcom,platform-te-gpio 0x0
全  tlmm  9  soc/htc_gpio_keys/power_key  gpios 0x1
全  tlmm  12  cam_cci0/qcom,cam-sensor@2  gpios 0x0
全  tlmm  12  eeprom_front  gpios 0x0
全  tlmm  12  soc/htc_gpio_keys/vol_down  gpios 0x1
全  tlmm  13  cam_cci0/qcom,cam-sensor@0  gpios 0x0
全  tlmm  13  cam_cci0/qcom,cam-sensor@6  gpios 0x0
全  tlmm  13  eeprom_rear  gpios 0x0
全  tlmm  14  cam_cci0/qcom,cam-sensor@1  gpios 0x0
全  tlmm  14  cam_cci0/qcom,cam-sensor@4  gpios 0x0
全  tlmm  14  eeprom_rear_aux  gpios 0x0
全  tlmm  14  eeprom_triple_rear  gpios 0x0
全  tlmm  14  eeprom_triple_rear_aux  gpios 0x0
全  tlmm  14  eeprom_triple_rear_aux2  gpios 0x0
全  tlmm  15  cam_cci0/qcom,cam-sensor@2  gpios 0x0
全  tlmm  15  eeprom_front  gpios 0x0
全  tlmm  16  cam_cci0/qcom,cam-sensor@3  gpios 0x0
全  tlmm  16  cam_cci0/qcom,cam-sensor@5  gpios 0x0
全  tlmm  17  cam_cci0  gpios 0x0
全  tlmm  18  cam_cci0  gpios 0x0
全  tlmm  18  qupv3_se4_i2c/tas2557s@4c  ti,cdc-reset-gpio 0x0
全  tlmm  19  cam_cci0  gpios 0x0
全  tlmm  20  cam_cci0  gpios 0x0
全  tlmm  23  cam_cci0/qcom,cam-sensor@3  gpios 0x0
全  tlmm  23  cam_cci0/qcom,cam-sensor@5  gpios 0x0
全  tlmm  23  pm8150b_charger  htc,usb0_otg_vconn 0x0
全  tlmm  24  actuator_triple_rear_aux2_regulator  gpio 0x0
全  tlmm  25  cam_cci0/qcom,cam-sensor@6  gpios 0x0
全  tlmm  26  cam_cci0/qcom,cam-sensor@3  gpios 0x0
全  tlmm  28  cam_cci0/qcom,cam-sensor@0  gpios 0x0
全  tlmm  28  cam_cci0/qcom,cam-sensor@6  gpios 0x0
全  tlmm  28  eeprom_rear  gpios 0x0
全  tlmm  30  cam_cci0/qcom,cam-sensor@1  gpios 0x0
全  tlmm  30  cam_cci0/qcom,cam-sensor@4  gpios 0x0
全  tlmm  30  eeprom_rear_aux  gpios 0x0
全  tlmm  30  eeprom_triple_rear  gpios 0x0
全  tlmm  30  eeprom_triple_rear_aux  gpios 0x0
全  tlmm  30  eeprom_triple_rear_aux2  gpios 0x0
全  tlmm  31  cam_cci1  gpios 0x0
全  tlmm  32  cam_cci1  gpios 0x0
全  tlmm  33  cam_cci1  gpios 0x0
全  tlmm  34  cam_cci1  gpios 0x0
全  tlmm  35  pcie0  perst-gpio 0x0
全  tlmm  37  pcie0  wake-gpio 0x0
全  tlmm  38  sde_dp  qcom,usbplug-cc-gpio 0x0
全  tlmm  41  qupv3_se9_i2c/nq@28  qcom,nq-ven 0x0
全  tlmm  42  qupv3_se9_i2c/nq@28  qcom,nq-esepwr 0x0
全  tlmm  47  qupv3_se9_i2c/nq@28  qcom,nq-irq 0x0
全  tlmm  48  qupv3_se9_i2c/nq@28  qcom,nq-firm 0x0
全  tlmm  53  mdm3  qcom,mdm2ap-errfatal-gpio 0x0
全  tlmm  54  qupv3_se17_i2c/focaltech@38  focaltech,reset-gpio 0x1
全  tlmm  66  dsi_sim_sec_hd_cmd  qcom,platform-sec-reset-gpio 0x0
全  tlmm  77  dsi_sim_sec_hd_cmd  qcom,panel-sec-mode-gpio 0x0
全  tlmm  96  sdhc_2  cd-gpios 0x1
全  tlmm  101  extcon_usb1  id-gpio 0x0
全  tlmm  102  pcie1  perst-gpio 0x0
全  tlmm  104  pcie1  wake-gpio 0x0
全  tlmm  113  qupv3_se9_i2c/nq@28  qcom,nq-clkreq 0x0
全  tlmm  118  soc/qcom,qbt1000  qcom,ipc-gpio 0x0
全  tlmm  120  pm8150b_charger  htc,usb0_otg_vbus 0x0
全  tlmm  122  qupv3_se17_i2c/focaltech@38  focaltech,irq-gpio 0x2
全  tlmm  123  wcd9xxx_intc  qcom,gpio-connect 0x0
全  tlmm  125  aqt1000_cdc  qcom,gpio-connect 0x0
全  tlmm  125  usb1  htc,usb1_otg_vbus_en 0x0
全  tlmm  130  display_panel_avdd_eldo  gpio 0x0
全  tlmm  131  wil6210  qcom,wigig-en 0x0
全  tlmm  132  qupv3_se7_i2c/g_sensor_bma250@18  g_sensor_bma250,intr 0x0
全  tlmm  135  mdm3  qcom,ap2mdm-status-gpio 0x0
全  tlmm  141  mdm3  qcom,ap2mdm-errfatal-gpio 0x0
全  tlmm  142  mdm3  qcom,mdm2ap-status-gpio 0x0
全  tlmm  143  wcd_rst_gpio  qcom,cdc-rst-n-gpio 0x0
全  tlmm  157  cam_cci0/qcom,cam-sensor@4  gpios 0x0
全  tlmm  157  eeprom_triple_rear  gpios 0x0
全  tlmm  157  eeprom_triple_rear_aux  gpios 0x0
全  tlmm  157  eeprom_triple_rear_aux2  gpios 0x0
全  tlmm  158  actuator_triple_rear_regulator  gpio 0x0
全  tlmm  159  cam_cci0/qcom,cam-sensor@5  gpios 0x0
全  tlmm  160  actuator_triple_rear_aux_regulator  gpio 0x0
全  tlmm  169  soc/qcom,cnss-qca6390@a0000000  wlan-en-gpio 0x0
~~~

</details>

<details>
<summary>附表四　中断清单（六版合并）</summary>

全指六版都有这条声明。位置用最近的 DTS 符号加相对路径，或完整路径。保留下游属性名和原始标志，驱动强度单位为 mA。引脚组包含互斥功能、无消费者的模板及关闭节点，不表示全部同时生效。引用收录 GPIO 三元组，中断单列直接指定 GPIO 控制器的两单元中断，复合 interrupt-map 见正文。

~~~
板型  控制器  引脚  位置  属性
全  tlmm  47  qupv3_se9_i2c/nq@28  interrupts 0x0
全  tlmm  122  qupv3_se17_i2c/focaltech@38  interrupts 0x2008
全  tlmm  132  qupv3_se7_i2c/g_sensor_bma250@18  interrupts 0x0
~~~

</details>

<details>
<summary>附表五　引脚清单（六版合并）</summary>

全指六版都有这条声明。位置用最近的 DTS 符号加相对路径，或完整路径。保留下游属性名和原始标志，驱动强度单位为 mA。引脚组包含互斥功能、无消费者的模板及关闭节点，不表示全部同时生效。引用收录 GPIO 三元组，中断单列直接指定 GPIO 控制器的两单元中断，复合 interrupt-map 见正文。

~~~
板型  控制器  引脚  位置  属性
全  pm8150_gpios  gpio1  key_home_default  power-source=0, bias-pull-up, input-enable, function=normal
全  pm8150_gpios  gpio6  key_vol_up_default  power-source=1, bias-pull-up, input-enable, function=normal
全  pm8150_gpios  gpio9  usb2_vbus_boost_default  power-source=1, output-low, function=normal
全  pm8150_gpios  gpio10  usb2_vbus_det_default  power-source=1, bias-pull-down, input-enable, function=normal
XB/XC01/XC02/A  pm8150b_gpios  gpio2  acok_dcjack_ovp_default  power-source=0, qcom,pull-up-strength=0, bias-pull-up, input-enable, function=normal
全  pm8150b_gpios  gpio5  acok_usb_default  power-source=0, qcom,pull-up-strength=0, bias-pull-up, input-enable, function=normal
全  pm8150b_gpios  gpio6  smb_stat_default  power-source=0, qcom,pull-up-strength=0, bias-pull-up, input-enable, function=normal
全  pm8150b_gpios  gpio8  gpio8_adc_default  bias-high-impedance, function=normal
全  pm8150b_gpios  gpio8  qnovo_fet_ctrl_state1  power-source=0, bias-disable, output-disable, input-enable, function=normal
全  pm8150b_gpios  gpio8  qnovo_fet_ctrl_state2  power-source=0, bias-pull-down, output-disable, input-enable, function=normal
XC01/XC02/A  pm8150b_gpios  gpio12  acok_dcjack_switch_default  input-disable, output-enable, function=normal
全  pm8150l_gpios  gpio1  aud_tas2557_irq1_default  power-source=0, bias-disable, input-enable, function=normal
全  pm8150l_gpios  gpio2  aud_tas2557_irq2_default  power-source=0, bias-disable, input-enable, function=normal
全  pm8150l_gpios  gpio3  cam_sensor_eldo4_default  output-low, power-source=0, function=normal
全  pm8150l_gpios  gpio4  cam_sensor_eldo3_default  output-low, power-source=0, function=normal
全  pm8150l_gpios  gpio9  ap2mdm_pon_reset_default  power-source=1, function=normal
全  tavil_wcd  gpio1  us_euro_sw_active/config  output-high
全  tavil_wcd  gpio1  us_euro_sw_active/mux  —
全  tavil_wcd  gpio1  us_euro_sw_sleep/config  output-low
全  tavil_wcd  gpio1  us_euro_sw_sleep/mux  —
全  tavil_wcd  gpio2  spk_1_wcd_en_active/config  output-high
全  tavil_wcd  gpio2  spk_1_wcd_en_active/mux  —
全  tavil_wcd  gpio2  spk_1_wcd_en_sleep/config  input-enable
全  tavil_wcd  gpio2  spk_1_wcd_en_sleep/mux  —
全  tavil_wcd  gpio3  spk_2_wcd_en_active/config  output-high
全  tavil_wcd  gpio3  spk_2_wcd_en_active/mux  —
全  tavil_wcd  gpio3  spk_2_wcd_en_sleep/config  input-enable
全  tavil_wcd  gpio3  spk_2_wcd_en_sleep/mux  —
全  tavil_wcd  gpio4  hph_en0_wcd_active/config  output-high
全  tavil_wcd  gpio4  hph_en0_wcd_active/mux  —
全  tavil_wcd  gpio4  hph_en0_wcd_sleep/config  output-low
全  tavil_wcd  gpio4  hph_en0_wcd_sleep/mux  —
全  tavil_wcd  gpio5  hph_en1_wcd_active/config  output-high
全  tavil_wcd  gpio5  hph_en1_wcd_active/mux  —
全  tavil_wcd  gpio5  hph_en1_wcd_sleep/config  output-low
全  tavil_wcd  gpio5  hph_en1_wcd_sleep/mux  —
全  tlmm  gpio0,gpio1  qupv3_se0_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio0,gpio1  qupv3_se0_i2c_active/mux  function=qup0
全  tlmm  gpio0,gpio1  qupv3_se0_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio0,gpio1  qupv3_se0_i2c_sleep/mux  function=gpio
全  tlmm  gpio0,gpio1,gpio2,gpio3  qupv3_se0_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio0,gpio1,gpio2,gpio3  qupv3_se0_spi_active/mux  function=qup0
全  tlmm  gpio0,gpio1,gpio2,gpio3  qupv3_se0_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio0,gpio1,gpio2,gpio3  qupv3_se0_spi_sleep/mux  function=gpio
全  tlmm  sdc2_clk  sdc2_clk_ds_100MHz/config  bias-disable, drive-strength=14
全  tlmm  sdc2_clk  sdc2_clk_ds_200MHz/config  bias-disable, drive-strength=14
全  tlmm  sdc2_clk  sdc2_clk_ds_400KHz/config  bias-disable, drive-strength=14
全  tlmm  sdc2_clk  sdc2_clk_ds_50MHz/config  bias-disable, drive-strength=14
全  tlmm  sdc2_clk  sdc2_clk_off/config  bias-disable, drive-strength=2
全  tlmm  sdc2_clk  sdc2_clk_on/config  bias-disable, drive-strength=14
全  tlmm  sdc2_cmd  sdc2_cmd_ds_100MHz/config  bias-pull-up, drive-strength=10
全  tlmm  sdc2_cmd  sdc2_cmd_ds_200MHz/config  bias-pull-up, drive-strength=10
全  tlmm  sdc2_cmd  sdc2_cmd_ds_400KHz/config  bias-pull-up, drive-strength=10
全  tlmm  sdc2_cmd  sdc2_cmd_ds_50MHz/config  bias-pull-up, drive-strength=10
全  tlmm  sdc2_cmd  sdc2_cmd_off/config  bias-pull-up, drive-strength=2
全  tlmm  sdc2_cmd  sdc2_cmd_on/config  bias-pull-up, drive-strength=10
全  tlmm  sdc2_data  sdc2_data_ds_100MHz/config  bias-pull-up, drive-strength=10
全  tlmm  sdc2_data  sdc2_data_ds_200MHz/config  bias-pull-up, drive-strength=10
全  tlmm  sdc2_data  sdc2_data_ds_400KHz/config  bias-pull-up, drive-strength=10
全  tlmm  sdc2_data  sdc2_data_ds_50MHz/config  bias-pull-up, drive-strength=10
全  tlmm  sdc2_data  sdc2_data_off/config  bias-pull-up, drive-strength=2
全  tlmm  sdc2_data  sdc2_data_on/config  bias-pull-up, drive-strength=10
全  tlmm  gpio4  emac_rgmii_txd1/config  bias-pull-up, drive-strength=16
全  tlmm  gpio4  emac_rgmii_txd1/mux  function=rgmii_txd1
全  tlmm  gpio4,gpio5,gpio6,gpio7  qupv3_se6_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio4,gpio5,gpio6,gpio7  qupv3_se6_spi_active/mux  function=qup6
全  tlmm  gpio4,gpio5,gpio6,gpio7  qupv3_se6_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio4,gpio5,gpio6,gpio7  qupv3_se6_spi_sleep/mux  function=gpio
全  tlmm  gpio5  emac_rgmii_txd2/config  bias-pull-up, drive-strength=16
全  tlmm  gpio5  emac_rgmii_txd2/mux  function=rgmii_txd2
全  tlmm  gpio6  emac_rgmii_txd3/config  bias-pull-up, drive-strength=16
全  tlmm  gpio6  emac_rgmii_txd3/mux  function=rgmii_txd3
全  tlmm  gpio6,gpio7  qupv3_se6_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio6,gpio7  qupv3_se6_i2c_active/mux  function=qup6
全  tlmm  gpio6,gpio7  qupv3_se6_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio6,gpio7  qupv3_se6_i2c_sleep/mux  function=gpio
全  tlmm  gpio6  sde_dsi_active/config  drive-strength=8, bias-disable=0
全  tlmm  gpio6  sde_dsi_active/mux  function=gpio
全  tlmm  gpio6  sde_dsi_suspend/config  drive-strength=2, bias-pull-down
全  tlmm  gpio6  sde_dsi_suspend/mux  function=gpio
全  tlmm  gpio7  emac_mdc/config  bias-pull-up
全  tlmm  gpio7  emac_mdc/mux  function=rgmii_mdc
全  tlmm  gpio8  sde_te_active/config  drive-strength=2, bias-pull-down
全  tlmm  gpio8  sde_te_active/mux  function=mdp_vsync
全  tlmm  gpio8  sde_te_suspend/config  drive-strength=2, bias-pull-down
全  tlmm  gpio8  sde_te_suspend/mux  function=mdp_vsync
全  tlmm  gpio9,gpio12  gpio_key_default/config  bias-disable, drive-strength=2
全  tlmm  gpio9,gpio12  gpio_key_default/mux  function=gpio
全  tlmm  gpio9,gpio10  qupv3_se10_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio9,gpio10  qupv3_se10_i2c_active/mux  function=qup10
全  tlmm  gpio9,gpio10  qupv3_se10_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio9,gpio10  qupv3_se10_i2c_sleep/mux  function=gpio
全  tlmm  gpio9,gpio10,gpio11,gpio12  qupv3_se10_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio9,gpio10,gpio11,gpio12  qupv3_se10_spi_active/mux  function=qup10
全  tlmm  gpio9,gpio10,gpio11,gpio12  qupv3_se10_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio9,gpio10,gpio11,gpio12  qupv3_se10_spi_sleep/mux  function=gpio
全  tlmm  gpio9  sde_te1_active/config  drive-strength=2, bias-pull-down
全  tlmm  gpio9  sde_te1_active/mux  function=mdp_vsync
全  tlmm  gpio9  sde_te1_suspend/config  drive-strength=2, bias-pull-down
全  tlmm  gpio9  sde_te1_suspend/mux  function=mdp_vsync
全  tlmm  gpio11  cam_sensor_eldo2_default/config  bias-disable, drive-strength=2
全  tlmm  gpio11  cam_sensor_eldo2_default/mux  function=gpio
全  tlmm  gpio11  camera_vana_en_default/config  bias-disable, drive-strength=2
全  tlmm  gpio11  camera_vana_en_default/mux  function=gpio
全  tlmm  gpio12  cam_sensor_active_front/config  bias-disable, drive-strength=2
全  tlmm  gpio12  cam_sensor_active_front/mux  function=gpio
全  tlmm  gpio12  cam_sensor_suspend_front/config  bias-pull-down, drive-strength=2, output-low
全  tlmm  gpio12  cam_sensor_suspend_front/mux  function=gpio
全  tlmm  gpio13  cam_sensor_mclk0_active/config  bias-disable, drive-strength=2
全  tlmm  gpio13  cam_sensor_mclk0_active/mux  function=cam_mclk
全  tlmm  gpio13  cam_sensor_mclk0_suspend/config  bias-pull-down, drive-strength=2
全  tlmm  gpio13  cam_sensor_mclk0_suspend/mux  function=cam_mclk
全  tlmm  gpio14  cam_sensor_mclk1_active/config  bias-disable, drive-strength=2
全  tlmm  gpio14  cam_sensor_mclk1_active/mux  function=cam_mclk
全  tlmm  gpio14  cam_sensor_mclk1_suspend/config  bias-pull-down, drive-strength=2
全  tlmm  gpio14  cam_sensor_mclk1_suspend/mux  function=cam_mclk
全  tlmm  gpio15  cam_sensor_mclk2_active/config  bias-disable, drive-strength=2
全  tlmm  gpio15  cam_sensor_mclk2_active/mux  function=cam_mclk
全  tlmm  gpio15  cam_sensor_mclk2_suspend/config  bias-pull-down, drive-strength=2
全  tlmm  gpio15  cam_sensor_mclk2_suspend/mux  function=cam_mclk
全  tlmm  gpio15  max31760_3v3_active/config  output-high, bias-disable, drive-strength=8, function=gpio
全  tlmm  gpio15  max31760_3v3_sleep/config  output-low, bias-disable, drive-strength=2, function=gpio
全  tlmm  gpio16  cam_sensor_mclk3_active/config  bias-disable, drive-strength=2
全  tlmm  gpio16  cam_sensor_mclk3_active/mux  function=cam_mclk
全  tlmm  gpio16  cam_sensor_mclk3_suspend/config  bias-pull-down, drive-strength=2
全  tlmm  gpio16  cam_sensor_mclk3_suspend/mux  function=cam_mclk
全  tlmm  gpio16  max31760_pwr_active/config  output-high, bias-disable, drive-strength=8, function=gpio
全  tlmm  gpio16  max31760_pwr_sleep/config  output-low, bias-disable, drive-strength=2, function=gpio
全  tlmm  gpio17,gpio18  cci0_active/config  bias-pull-up, drive-strength=2
全  tlmm  gpio17,gpio18  cci0_active/mux  function=cci_i2c
全  tlmm  gpio17,gpio18  cci0_suspend/config  bias-pull-down, drive-strength=2
全  tlmm  gpio17,gpio18  cci0_suspend/mux  function=cci_i2c
全  tlmm  gpio18  aud_spk_amp_rst_default/config  output-high, bias-disable, drive-strength=2, function=gpio
全  tlmm  gpio19,gpio20  cci1_active/config  bias-pull-up, drive-strength=2
全  tlmm  gpio19,gpio20  cci1_active/mux  function=cci_i2c
全  tlmm  gpio19,gpio20  cci1_suspend/config  bias-pull-down, drive-strength=2
全  tlmm  gpio19,gpio20  cci1_suspend/mux  function=cci_i2c
全  tlmm  gpio19  usb_hph_fsa3030_sel1_high/config  drive-strength=2, output-high, bias-disable
全  tlmm  gpio19  usb_hph_fsa3030_sel1_high/mux  function=gpio
全  tlmm  gpio19  usb_hph_fsa3030_sel1_low/config  drive-strength=2, output-low, bias-disable
全  tlmm  gpio19  usb_hph_fsa3030_sel1_low/mux  function=gpio
全  tlmm  gpio20  usb_hph_fsa3030_sel0_high/config  drive-strength=2, output-high, bias-disable
全  tlmm  gpio20  usb_hph_fsa3030_sel0_high/mux  function=gpio
全  tlmm  gpio20  usb_hph_fsa3030_sel0_low/config  drive-strength=2, output-low, bias-disable
全  tlmm  gpio20  usb_hph_fsa3030_sel0_low/mux  function=gpio
全  tlmm  gpio23,gpio26  cam_sensor_active_iris/config  bias-disable, drive-strength=2
全  tlmm  gpio23,gpio26  cam_sensor_active_iris/mux  function=gpio
全  tlmm  gpio23,gpio159,gpio160  cam_sensor_active_triple_rear_aux/config  bias-disable, drive-strength=2
全  tlmm  gpio23,gpio159,gpio160  cam_sensor_active_triple_rear_aux/mux  function=gpio
全  tlmm  gpio23,gpio26  cam_sensor_suspend_iris/config  bias-pull-down, drive-strength=2, output-low
全  tlmm  gpio23,gpio26  cam_sensor_suspend_iris/mux  function=gpio
全  tlmm  gpio23,gpio159,gpio160  cam_sensor_suspend_triple_rear_aux/config  bias-pull-down, drive-strength=2, output-low
全  tlmm  gpio23,gpio159,gpio160  cam_sensor_suspend_triple_rear_aux/mux  function=gpio
全  tlmm  gpio23,gpio24  qupv3_se18_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio23,gpio24  qupv3_se18_i2c_active/mux  function=qup18
全  tlmm  gpio23,gpio24  qupv3_se18_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio23,gpio24  qupv3_se18_i2c_sleep/mux  function=gpio
全  tlmm  gpio23,gpio24,gpio25,gpio26  qupv3_se18_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio23,gpio24,gpio25,gpio26  qupv3_se18_spi_active/mux  function=qup18
全  tlmm  gpio23,gpio24,gpio25,gpio26  qupv3_se18_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio23,gpio24,gpio25,gpio26  qupv3_se18_spi_sleep/mux  function=gpio
全  tlmm  gpio23  usb0_otg_vconn/config  drive-strength=2, bias-disable, function=gpio
全  tlmm  gpio25,gpio34,gpio79,gpio80,gpio82,gpio94,gpio115,gpio116  nc_pins_input_pd/config  bias-pull-down, drive-strength=2
全  tlmm  gpio25,gpio34,gpio79,gpio80,gpio82,gpio94,gpio115,gpio116  nc_pins_input_pd/mux  function=gpio
全  tlmm  gpio27,gpio28  qupv3_se15_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio27,gpio28  qupv3_se15_i2c_active/mux  function=qup15
全  tlmm  gpio27,gpio28  qupv3_se15_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio27,gpio28  qupv3_se15_i2c_sleep/mux  function=gpio
全  tlmm  gpio27,gpio28,gpio29,gpio30  qupv3_se15_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio27,gpio28,gpio29,gpio30  qupv3_se15_spi_active/mux  function=qup15
全  tlmm  gpio27,gpio28,gpio29,gpio30  qupv3_se15_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio27,gpio28,gpio29,gpio30  qupv3_se15_spi_sleep/mux  function=gpio
全  tlmm  gpio28  cam_sensor_active_rear/config  bias-disable, drive-strength=2
全  tlmm  gpio28  cam_sensor_active_rear/mux  function=gpio
全  tlmm  gpio28,gpio24,gpio25  cam_sensor_active_triple_rear_aux2/config  bias-disable, drive-strength=2
全  tlmm  gpio28,gpio24,gpio25  cam_sensor_active_triple_rear_aux2/mux  function=gpio
全  tlmm  gpio28  cam_sensor_suspend_rear/config  bias-pull-down, drive-strength=2, output-low
全  tlmm  gpio28  cam_sensor_suspend_rear/mux  function=gpio
全  tlmm  gpio28,gpio24,gpio25  cam_sensor_suspend_triple_rear_aux2/config  bias-pull-down, drive-strength=2, output-low
全  tlmm  gpio28,gpio24,gpio25  cam_sensor_suspend_triple_rear_aux2/mux  function=gpio
全  tlmm  gpio29  camera_vaf_en_default/config  bias-disable, drive-strength=2
全  tlmm  gpio29  camera_vaf_en_default/mux  function=gpio
全  tlmm  gpio30  cam_sensor_active_rear_aux/config  bias-disable, drive-strength=2
全  tlmm  gpio30  cam_sensor_active_rear_aux/mux  function=gpio
全  tlmm  gpio30,gpio157,gpio158  cam_sensor_active_triple_rear/config  bias-disable, drive-strength=2
全  tlmm  gpio30,gpio157,gpio158  cam_sensor_active_triple_rear/mux  function=gpio
全  tlmm  gpio30  cam_sensor_suspend_rear_aux/config  bias-pull-down, drive-strength=2, output-low
全  tlmm  gpio30  cam_sensor_suspend_rear_aux/mux  function=gpio
全  tlmm  gpio30,gpio157,gpio158  cam_sensor_suspend_triple_rear/config  bias-pull-down, drive-strength=2, output-low
全  tlmm  gpio30,gpio157,gpio158  cam_sensor_suspend_triple_rear/mux  function=gpio
全  tlmm  gpio31,gpio32  cci2_active/config  bias-pull-up, drive-strength=2
全  tlmm  gpio31,gpio32  cci2_active/mux  function=cci_i2c
全  tlmm  gpio31,gpio32  cci2_suspend/config  bias-pull-down, drive-strength=2
全  tlmm  gpio31,gpio32  cci2_suspend/mux  function=cci_i2c
全  tlmm  gpio33,gpio34  cci3_active/config  bias-pull-up, drive-strength=2
全  tlmm  gpio33,gpio34  cci3_active/mux  function=cci_i2c
全  tlmm  gpio33,gpio34  cci3_suspend/config  bias-pull-down, drive-strength=2
全  tlmm  gpio33,gpio34  cci3_suspend/mux  function=cci_i2c
全  tlmm  gpio35  pcie0_perst_default/config  drive-strength=2, bias-pull-down
全  tlmm  gpio35  pcie0_perst_default/mux  function=gpio
全  tlmm  gpio36  pcie0_clkreq_default/config  drive-strength=2, bias-pull-up
全  tlmm  gpio36  pcie0_clkreq_default/mux  function=pci_e0
全  tlmm  gpio37  pcie0_wake_default/config  drive-strength=2, bias-pull-up
全  tlmm  gpio37  pcie0_wake_default/mux  function=gpio
全  tlmm  gpio38  sde_dp_usbplug_cc_active/config  bias-disable, drive-strength=16
全  tlmm  gpio38  sde_dp_usbplug_cc_active/mux  function=gpio
全  tlmm  gpio38  sde_dp_usbplug_cc_suspend/config  bias-pull-down, drive-strength=2
全  tlmm  gpio38  sde_dp_usbplug_cc_suspend/mux  function=gpio
全  tlmm  gpio39,gpio40  qupv3_se9_i2c_active/config  drive-strength=8, bias-disable
全  tlmm  gpio39,gpio40  qupv3_se9_i2c_active/mux  function=qup9
全  tlmm  gpio39,gpio40  qupv3_se9_i2c_sleep/config  drive-strength=8, bias-pull-up
全  tlmm  gpio39,gpio40  qupv3_se9_i2c_sleep/mux  function=gpio
全  tlmm  gpio39,gpio40,gpio41,gpio42  qupv3_se9_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio39,gpio40,gpio41,gpio42  qupv3_se9_spi_active/mux  function=qup9
全  tlmm  gpio39,gpio40,gpio41,gpio42  qupv3_se9_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio39,gpio40,gpio41,gpio42  qupv3_se9_spi_sleep/mux  function=gpio
全  tlmm  gpio41,gpio42,gpio48  nfc_enable_active/config  drive-strength=2, bias-pull-up
全  tlmm  gpio41,gpio42,gpio48  nfc_enable_active/mux  function=gpio
全  tlmm  gpio41,gpio42,gpio48  nfc_enable_suspend/config  drive-strength=2, bias-disable
全  tlmm  gpio41,gpio42,gpio48  nfc_enable_suspend/mux  function=gpio
全  tlmm  gpio43,gpio46  qupv3_se13_ctsrx/config  drive-strength=2, bias-disable
全  tlmm  gpio43,gpio46  qupv3_se13_ctsrx/mux  function=qup13
全  tlmm  gpio43,gpio44  qupv3_se13_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio43,gpio44  qupv3_se13_i2c_active/mux  function=qup13
全  tlmm  gpio43,gpio44  qupv3_se13_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio43,gpio44  qupv3_se13_i2c_sleep/mux  function=gpio
全  tlmm  gpio43,gpio44,gpio45,gpio46  qupv3_se13_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio43,gpio44,gpio45,gpio46  qupv3_se13_spi_active/mux  function=qup13
全  tlmm  gpio43,gpio44,gpio45,gpio46  qupv3_se13_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio43,gpio44,gpio45,gpio46  qupv3_se13_spi_sleep/mux  function=gpio
全  tlmm  gpio44  qupv3_se13_rts/config  drive-strength=2, bias-pull-down
全  tlmm  gpio44  qupv3_se13_rts/mux  function=qup13
全  tlmm  gpio45  qupv3_se13_tx/config  drive-strength=2, bias-pull-up
全  tlmm  gpio45  qupv3_se13_tx/mux  function=qup13
全  tlmm  gpio47  nfc_int_active/config  drive-strength=2, bias-pull-up
全  tlmm  gpio47  nfc_int_active/mux  function=gpio
全  tlmm  gpio47  nfc_int_suspend/config  drive-strength=2, bias-pull-up
全  tlmm  gpio47  nfc_int_suspend/mux  function=gpio
全  tlmm  gpio47,gpio48  qupv3_se14_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio47,gpio48  qupv3_se14_i2c_active/mux  function=qup14
全  tlmm  gpio47,gpio48  qupv3_se14_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio47,gpio48  qupv3_se14_i2c_sleep/mux  function=gpio
全  tlmm  gpio47,gpio48,gpio49,gpio50  qupv3_se14_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio47,gpio48,gpio49,gpio50  qupv3_se14_spi_active/mux  function=qup14
全  tlmm  gpio47,gpio48,gpio49,gpio50  qupv3_se14_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio47,gpio48,gpio49,gpio50  qupv3_se14_spi_sleep/mux  function=gpio
全  tlmm  gpio49  trigout_a/config  drive-strength=2, bias-disable
全  tlmm  gpio49  trigout_a/mux  function=qdss_cti
全  tlmm  gpio51,gpio52  qupv3_se4_i2c_active/config  drive-strength=8, bias-disable
全  tlmm  gpio51,gpio52  qupv3_se4_i2c_active/mux  function=qup4
全  tlmm  gpio51,gpio52  qupv3_se4_i2c_sleep/config  drive-strength=8, bias-pull-up
全  tlmm  gpio51,gpio52  qupv3_se4_i2c_sleep/mux  function=gpio
全  tlmm  gpio51,gpio52,gpio53,gpio54  qupv3_se4_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio51,gpio52,gpio53,gpio54  qupv3_se4_spi_active/mux  function=qup4
全  tlmm  gpio51,gpio52,gpio53,gpio54  qupv3_se4_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio51,gpio52,gpio53,gpio54  qupv3_se4_spi_sleep/mux  function=gpio
全  tlmm  gpio54  ts_reset_suspend/config  drive-strength=2, bias-pull-down
全  tlmm  gpio54  ts_reset_suspend/mux  function=gpio
全  tlmm  gpio54  ts_rst_default/config  output-low, bias-disable, drive-strength=2
全  tlmm  gpio54  ts_rst_default/mux  function=gpio
全  tlmm  gpio55,gpio56  qupv3_se17_i2c_active/config  drive-strength=8, bias-disable
全  tlmm  gpio55,gpio56  qupv3_se17_i2c_active/mux  function=qup17
全  tlmm  gpio55,gpio56  qupv3_se17_i2c_sleep/config  drive-strength=8, bias-pull-up
全  tlmm  gpio55,gpio56  qupv3_se17_i2c_sleep/mux  function=gpio
全  tlmm  gpio55,gpio56,gpio57,gpio58  qupv3_se17_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio55,gpio56,gpio57,gpio58  qupv3_se17_spi_active/mux  function=qup17
全  tlmm  gpio55,gpio56,gpio57,gpio58  qupv3_se17_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio55,gpio56,gpio57,gpio58  qupv3_se17_spi_sleep/mux  function=gpio
全  tlmm  gpio55,gpio56,gpio57,gpio58  qupv3_se19_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio55,gpio56,gpio57,gpio58  qupv3_se19_spi_active/mux  function=qup19
全  tlmm  gpio55,gpio56,gpio57,gpio58  qupv3_se19_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio55,gpio56,gpio57,gpio58  qupv3_se19_spi_sleep/mux  function=gpio
全  tlmm  gpio57,gpio58  qupv3_se19_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio57,gpio58  qupv3_se19_i2c_active/mux  function=qup19
全  tlmm  gpio57,gpio58  qupv3_se19_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio57,gpio58  qupv3_se19_i2c_sleep/mux  function=gpio
全  tlmm  gpio59  emac_mdio/config  bias-pull-up
全  tlmm  gpio59  emac_mdio/mux  function=rgmii_mdio
全  tlmm  gpio79  emac_phy_reset_state/config  bias-pull-up, drive-strength=16
全  tlmm  gpio79  emac_phy_reset_state/mux  function=gpio
全  tlmm  gpio81  emac_pin_pps_0/config  drive-strength=8, bias-disable
全  tlmm  gpio81  emac_pin_pps_0/mux  function=emac_pps
全  tlmm  gpio83,gpio84  qupv3_se12_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio83,gpio84  qupv3_se12_i2c_active/mux  function=qup12
全  tlmm  gpio83,gpio84  qupv3_se12_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio83,gpio84  qupv3_se12_i2c_sleep/mux  function=gpio
全  tlmm  gpio83,gpio84,gpio85,gpio86  qupv3_se12_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio83,gpio84,gpio85,gpio86  qupv3_se12_spi_active/mux  function=qup12
全  tlmm  gpio83,gpio84,gpio85,gpio86  qupv3_se12_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio83,gpio84,gpio85,gpio86  qupv3_se12_spi_sleep/mux  function=gpio
全  tlmm  gpio83,gpio84,gpio85,gpio86  qupv3_se16_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio83,gpio84,gpio85,gpio86  qupv3_se16_spi_active/mux  function=qup16
全  tlmm  gpio83,gpio84,gpio85,gpio86  qupv3_se16_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio83,gpio84,gpio85,gpio86  qupv3_se16_spi_sleep/mux  function=gpio
全  tlmm  gpio85,gpio86  qupv3_se12_2uart_active/config  drive-strength=2, bias-disable
全  tlmm  gpio85,gpio86  qupv3_se12_2uart_active/mux  function=qup12
全  tlmm  gpio85,gpio86  qupv3_se12_2uart_sleep/config  drive-strength=2, bias-pull-down
全  tlmm  gpio85,gpio86  qupv3_se12_2uart_sleep/mux  function=gpio
全  tlmm  gpio86,gpio85  qupv3_se16_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio86,gpio85  qupv3_se16_i2c_active/mux  function=qup16
全  tlmm  gpio86,gpio85  qupv3_se16_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio86,gpio85  qupv3_se16_i2c_sleep/mux  function=gpio
全  tlmm  gpio87  wil6210_refclk3_en_pin/config  bias-pull-down, drive-strength=2
全  tlmm  gpio87  wil6210_refclk3_en_pin/mux  function=gpio
全  tlmm  gpio88,gpio89  qupv3_se8_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio88,gpio89  qupv3_se8_i2c_active/mux  function=qup8
全  tlmm  gpio88,gpio89  qupv3_se8_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio88,gpio89  qupv3_se8_i2c_sleep/mux  function=gpio
全  tlmm  gpio88,gpio89,gpio90,gpio91  qupv3_se8_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio88,gpio89,gpio90,gpio91  qupv3_se8_spi_active/mux  function=qup8
全  tlmm  gpio88,gpio89,gpio90,gpio91  qupv3_se8_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio88,gpio89,gpio90,gpio91  qupv3_se8_spi_sleep/mux  function=gpio
全  tlmm  gpio88,gpio89,gpio90  tsif0_signals_active/signals_cfg  drive_strength=2, bias-pull-down
全  tlmm  gpio88  tsif0_signals_active/tsif1_clk  function=tsif1_clk
全  tlmm  gpio89  tsif0_signals_active/tsif1_en  function=tsif1_en
全  tlmm  gpio90  tsif0_signals_active/tsif1_data  function=tsif1_data
全  tlmm  gpio91  tsif0_sync_active/tsif1_sync  function=tsif1_sync, drive_strength=2, bias-pull-down
全  tlmm  gpio92,gpio93,gpio94,gpio95  qupv3_se11_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio92,gpio93,gpio94,gpio95  qupv3_se11_spi_active/mux  function=qup11
全  tlmm  gpio92,gpio93,gpio94,gpio95  qupv3_se11_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio92,gpio93,gpio94,gpio95  qupv3_se11_spi_sleep/mux  function=gpio
全  tlmm  gpio92,gpio93,gpio94  tsif1_signals_active/signals_cfg  drive_strength=2, bias-pull-down
全  tlmm  gpio92  tsif1_signals_active/tsif2_clk  function=tsif2_clk
全  tlmm  gpio93  tsif1_signals_active/tsif2_en  function=tsif2_en
全  tlmm  gpio94,gpio95  qupv3_se11_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio94,gpio95  qupv3_se11_i2c_active/mux  function=qup11
全  tlmm  gpio94,gpio95  qupv3_se11_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio94,gpio95  qupv3_se11_i2c_sleep/mux  function=gpio
全  tlmm  gpio94  tsif1_signals_active/tsif2_data  function=tsif2_data
全  tlmm  gpio95  tsif1_sync_active/tsif2_sync  function=tsif2_sync, drive_strength=2, bias-pull-down
全  tlmm  gpio96  storage_cd/config  bias-pull-up, drive-strength=2
全  tlmm  gpio96  storage_cd/mux  function=gpio
全  tlmm  gpio98,gpio99  qupv3_se7_i2c_active/config  drive-strength=8, bias-disable
全  tlmm  gpio98,gpio99  qupv3_se7_i2c_active/mux  function=qup7
全  tlmm  gpio98,gpio99  qupv3_se7_i2c_sleep/config  drive-strength=8, bias-pull-up
全  tlmm  gpio98,gpio99  qupv3_se7_i2c_sleep/mux  function=gpio
全  tlmm  gpio98,gpio99,gpio100,gpio101  qupv3_se7_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio98,gpio99,gpio100,gpio101  qupv3_se7_spi_active/mux  function=qup7
全  tlmm  gpio98,gpio99,gpio100,gpio101  qupv3_se7_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio98,gpio99,gpio100,gpio101  qupv3_se7_spi_sleep/mux  function=gpio
全  tlmm  gpio100  fsa_usbc_ana_en/config  drive-strength=2, bias-disable, output-low
全  tlmm  gpio100  fsa_usbc_ana_en/mux  function=gpio
全  tlmm  gpio101  usb2_id_det_default/config  function=gpio, input-low, bias-pull-down
全  tlmm  gpio102  pcie1_perst_default/config  drive-strength=2, bias-pull-down
全  tlmm  gpio102  pcie1_perst_default/mux  function=gpio
全  tlmm  gpio103  pcie1_clkreq_default/config  drive-strength=2, bias-pull-up
全  tlmm  gpio103  pcie1_clkreq_default/mux  function=pci_e1
全  tlmm  gpio104  pcie1_sdx50m_wake_default/config  bias-disable, drive-strength=2
全  tlmm  gpio104  pcie1_sdx50m_wake_default/mux  function=gpio
全  tlmm  gpio104  pcie1_wake_default/config  drive-strength=2, bias-pull-up
全  tlmm  gpio104  pcie1_wake_default/mux  function=gpio
全  tlmm  gpio113  nfc_clk_req_active/config  drive-strength=2, bias-pull-up
全  tlmm  gpio113  nfc_clk_req_active/mux  function=gpio
全  tlmm  gpio113  nfc_clk_req_suspend/config  drive-strength=2, bias-disable
全  tlmm  gpio113  nfc_clk_req_suspend/mux  function=gpio
全  tlmm  gpio114  emac_rgmii_txc/config  bias-pull-up, drive-strength=16
全  tlmm  gpio114  emac_rgmii_txc/mux  function=rgmii_txc
全  tlmm  gpio114,gpio115  qupv3_se1_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio114,gpio115  qupv3_se1_i2c_active/mux  function=qup1
全  tlmm  gpio114,gpio115  qupv3_se1_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio114,gpio115  qupv3_se1_i2c_sleep/mux  function=gpio
全  tlmm  gpio114,gpio115,gpio116,gpio117  qupv3_se1_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio114,gpio115,gpio116,gpio117  qupv3_se1_spi_active/mux  function=qup1
全  tlmm  gpio114,gpio115,gpio116,gpio117  qupv3_se1_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio114,gpio115,gpio116,gpio117  qupv3_se1_spi_sleep/mux  function=gpio
全  tlmm  gpio115  emac_rgmii_rxc/config  bias-disable, drive-strength=2
全  tlmm  gpio115  emac_rgmii_rxc/mux  function=rgmii_rxc
全  tlmm  gpio116  emac_rgmii_rx_ctl/config  bias-disable, drive-strength=2
全  tlmm  gpio116  emac_rgmii_rx_ctl/mux  function=rgmii_rx
全  tlmm  gpio117  emac_rgmii_rxd0/config  bias-disable, drive-strength=2
全  tlmm  gpio117  emac_rgmii_rxd0/mux  function=rgmii_rxd0
全  tlmm  gpio118  emac_rgmii_rxd1/config  bias-disable, drive-strength=2
全  tlmm  gpio118  emac_rgmii_rxd1/mux  function=rgmii_rxd1
全  tlmm  gpio119  emac_rgmii_rxd2/config  bias-disable, drive-strength=2
全  tlmm  gpio119  emac_rgmii_rxd2/mux  function=rgmii_rxd2
全  tlmm  gpio119,gpio120,gpio121,gpio122  qupv3_se5_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio119,gpio120,gpio121,gpio122  qupv3_se5_spi_active/mux  function=qup5
全  tlmm  gpio119,gpio120,gpio121,gpio122  qupv3_se5_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio119,gpio120,gpio121,gpio122  qupv3_se5_spi_sleep/mux  function=gpio
全  tlmm  gpio120  emac_rgmii_rxd3/config  bias-disable, drive-strength=2
全  tlmm  gpio120  emac_rgmii_rxd3/mux  function=rgmii_rxd3
全  tlmm  gpio120  usb0_otg_vbus/config  drive-strength=2, bias-pull-down, function=gpio
全  tlmm  gpio121  emac_rgmii_tx_ctl/config  bias-pull-up, drive-strength=16
全  tlmm  gpio121  emac_rgmii_tx_ctl/mux  function=rgmii_tx
全  tlmm  gpio121,gpio122  qupv3_se5_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio121,gpio122  qupv3_se5_i2c_active/mux  function=qup5
全  tlmm  gpio121,gpio122  qupv3_se5_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio121,gpio122  qupv3_se5_i2c_sleep/mux  function=gpio
全  tlmm  gpio122  emac_rgmii_txd0/config  bias-pull-up, drive-strength=16
全  tlmm  gpio122  emac_rgmii_txd0/mux  function=rgmii_txd0
全  tlmm  gpio122,gpio54  ts_active/config  drive-strength=8, bias-pull-up
全  tlmm  gpio122,gpio54  ts_active/mux  function=gpio
全  tlmm  gpio122  ts_int_suspend/config  drive-strength=2, bias-pull-down
全  tlmm  gpio122  ts_int_suspend/mux  function=gpio
全  tlmm  gpio122  ts_intr_default/config  bias-pull-up, drive-strength=2
全  tlmm  gpio122  ts_intr_default/mux  function=gpio
全  tlmm  gpio123  wcd_intr_default/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio123  wcd_intr_default/mux  function=gpio
全  tlmm  gpio124  emac_phy_intr/config  bias-disable, drive-strength=8
全  tlmm  gpio124  emac_phy_intr/mux  function=emac_phy
全  tlmm  gpio125  aqt_intr_default/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio125  aqt_intr_default/mux  function=gpio
全  tlmm  gpio125  usb1_otg_vbus_en/config  drive-strength=2, bias-pull-down, function=gpio
全  tlmm  gpio126,gpio127  qupv3_se2_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio126,gpio127  qupv3_se2_i2c_active/mux  function=qup2
全  tlmm  gpio126,gpio127  qupv3_se2_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio126,gpio127  qupv3_se2_i2c_sleep/mux  function=gpio
全  tlmm  gpio126,gpio127,gpio128,gpio129  qupv3_se2_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio126,gpio127,gpio128,gpio129  qupv3_se2_spi_active/mux  function=qup2
全  tlmm  gpio126,gpio127,gpio128,gpio129  qupv3_se2_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio126,gpio127,gpio128,gpio129  qupv3_se2_spi_sleep/mux  function=gpio
全  tlmm  gpio126,gpio127  sec_aux_pcm_active/config  drive-strength=8, bias-disable
全  tlmm  gpio126,gpio127  sec_aux_pcm_active/mux  function=sec_mi2s
全  tlmm  gpio126,gpio127  sec_aux_pcm_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio126,gpio127  sec_aux_pcm_sleep/mux  function=gpio
全  tlmm  gpio126,gpio127  sec_mi2s_active/config  drive-strength=8, bias-disable
全  tlmm  gpio126,gpio127  sec_mi2s_active/mux  function=sec_mi2s
全  tlmm  gpio126,gpio127  sec_mi2s_sleep/config  drive-strength=2, bias-disable, input-enable
全  tlmm  gpio126,gpio127  sec_mi2s_sleep/mux  function=gpio
全  tlmm  gpio126,gpio127  sec_tdm_active/config  drive-strength=8, bias-disable
全  tlmm  gpio126,gpio127  sec_tdm_active/mux  function=sec_mi2s
全  tlmm  gpio126,gpio127  sec_tdm_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio126,gpio127  sec_tdm_sleep/mux  function=gpio
全  tlmm  gpio128  sec_aux_pcm_din_active/config  drive-strength=8, bias-disable
全  tlmm  gpio128  sec_aux_pcm_din_active/mux  function=sec_mi2s
全  tlmm  gpio128  sec_aux_pcm_din_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio128  sec_aux_pcm_din_sleep/mux  function=gpio
全  tlmm  gpio128  sec_mi2s_sd0_active/config  drive-strength=8, bias-disable
全  tlmm  gpio128  sec_mi2s_sd0_active/mux  function=sec_mi2s
全  tlmm  gpio128  sec_mi2s_sd0_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio128  sec_mi2s_sd0_sleep/mux  function=gpio
全  tlmm  gpio128  sec_tdm_din_active/config  drive-strength=8, bias-disable
全  tlmm  gpio128  sec_tdm_din_active/mux  function=sec_mi2s
全  tlmm  gpio128  sec_tdm_din_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio128  sec_tdm_din_sleep/mux  function=gpio
全  tlmm  gpio129  sec_aux_pcm_dout_active/config  drive-strength=8, bias-disable
全  tlmm  gpio129  sec_aux_pcm_dout_active/mux  function=sec_mi2s
全  tlmm  gpio129  sec_aux_pcm_dout_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio129  sec_aux_pcm_dout_sleep/mux  function=gpio
全  tlmm  gpio129  sec_mi2s_sd1_active/config  drive-strength=8, bias-disable
全  tlmm  gpio129  sec_mi2s_sd1_active/mux  function=sec_mi2s
全  tlmm  gpio129  sec_mi2s_sd1_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio129  sec_mi2s_sd1_sleep/mux  function=gpio
全  tlmm  gpio129  sec_tdm_dout_active/config  drive-strength=8, bias-disable
全  tlmm  gpio129  sec_tdm_dout_active/mux  function=sec_mi2s
全  tlmm  gpio129  sec_tdm_dout_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio129  sec_tdm_dout_sleep/mux  function=gpio
全  tlmm  gpio130  display_panel_avdd_eldo_default/config  output-high, bias-disable=0, drive-strength=8
全  tlmm  gpio130  display_panel_avdd_eldo_default/mux  function=gpio
全  tlmm  gpio130  sde_dsi1_active/config  drive-strength=8, bias-disable=0
全  tlmm  gpio130  sde_dsi1_active/mux  function=gpio
全  tlmm  gpio130  sde_dsi1_suspend/config  drive-strength=2, bias-pull-down
全  tlmm  gpio130  sde_dsi1_suspend/mux  function=gpio
全  tlmm  gpio130  sec_mi2s_mclk_active/config  drive-strength=8, bias-disable
全  tlmm  gpio130  sec_mi2s_mclk_active/mux  function=sec_mi2s
全  tlmm  gpio130  sec_mi2s_mclk_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio130  sec_mi2s_mclk_sleep/mux  function=gpio
全  tlmm  gpio131  tert_aux_pcm_dout_active/config  drive-strength=8, bias-disable
全  tlmm  gpio131  tert_aux_pcm_dout_active/mux  function=ter_mi2s
全  tlmm  gpio131  tert_aux_pcm_dout_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio131  tert_aux_pcm_dout_sleep/mux  function=gpio
全  tlmm  gpio131  tert_mi2s_sd1_active/config  drive-strength=8, bias-disable
全  tlmm  gpio131  tert_mi2s_sd1_active/mux  function=ter_mi2s
全  tlmm  gpio131  tert_mi2s_sd1_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio131  tert_mi2s_sd1_sleep/mux  function=gpio
全  tlmm  gpio131  tert_tdm_dout_active/config  drive-strength=8, bias-disable
全  tlmm  gpio131  tert_tdm_dout_active/mux  function=ter_mi2s
全  tlmm  gpio131  tert_tdm_dout_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio131  tert_tdm_dout_sleep/mux  function=gpio
全  tlmm  gpio132,gpio133  bma255_acc_int/config  bias-disable, drive-strength=2
全  tlmm  gpio132,gpio133  bma255_acc_int/mux  function=gpio
全  tlmm  gpio132  tert_mi2s_mclk_active/config  drive-strength=8, bias-disable
全  tlmm  gpio132  tert_mi2s_mclk_active/mux  function=ter_mi2s
全  tlmm  gpio132  tert_mi2s_mclk_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio132  tert_mi2s_mclk_sleep/mux  function=gpio
全  tlmm  gpio133,gpio134  tert_aux_pcm_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio133,gpio134  tert_aux_pcm_active/mux  function=ter_mi2s
全  tlmm  gpio133,gpio134  tert_aux_pcm_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio133,gpio134  tert_aux_pcm_sleep/mux  function=gpio
全  tlmm  gpio133,gpio134  tert_mi2s_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio133,gpio134  tert_mi2s_active/mux  function=ter_mi2s
全  tlmm  gpio133,gpio134  tert_mi2s_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio133,gpio134  tert_mi2s_sleep/mux  function=gpio
全  tlmm  gpio133,gpio134  tert_tdm_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio133,gpio134  tert_tdm_active/mux  function=ter_mi2s
全  tlmm  gpio133,gpio134  tert_tdm_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio133,gpio134  tert_tdm_sleep/mux  function=gpio
全  tlmm  gpio135,gpio141  ap2mdm_active/config  drive-strength=16, bias-disable
全  tlmm  gpio135,gpio141  ap2mdm_active/mux  function=gpio
全  tlmm  gpio135,gpio141  ap2mdm_sleep/config  drive-strength=8, bias-disable
全  tlmm  gpio135,gpio141  ap2mdm_sleep/mux  function=gpio
全  tlmm  gpio135  tert_aux_pcm_din_active/config  drive-strength=8, bias-disable
全  tlmm  gpio135  tert_aux_pcm_din_active/mux  function=ter_mi2s
全  tlmm  gpio135  tert_aux_pcm_din_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio135  tert_aux_pcm_din_sleep/mux  function=gpio
全  tlmm  gpio135  tert_mi2s_sd0_active/config  drive-strength=8, bias-disable
全  tlmm  gpio135  tert_mi2s_sd0_active/mux  function=ter_mi2s
全  tlmm  gpio135  tert_mi2s_sd0_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio135  tert_mi2s_sd0_sleep/mux  function=gpio
全  tlmm  gpio135  tert_tdm_din_active/config  drive-strength=8, bias-disable
全  tlmm  gpio135  tert_tdm_din_active/mux  function=ter_mi2s
全  tlmm  gpio135  tert_tdm_din_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio135  tert_tdm_din_sleep/mux  function=gpio
全  tlmm  gpio136  quat_mi2s_mclk_active/config  drive-strength=8, bias-disable
全  tlmm  gpio136  quat_mi2s_mclk_active/mux  function=qua_mi2s
全  tlmm  gpio136  quat_mi2s_mclk_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio136  quat_mi2s_mclk_sleep/mux  function=gpio
全  tlmm  gpio137,gpio138  quat_aux_pcm_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio137,gpio138  quat_aux_pcm_active/mux  function=qua_mi2s
全  tlmm  gpio137,gpio138  quat_aux_pcm_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio137,gpio138  quat_aux_pcm_sleep/mux  function=gpio
全  tlmm  gpio137,gpio138  quat_mi2s_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio137,gpio138  quat_mi2s_active/mux  function=qua_mi2s
全  tlmm  gpio137,gpio138  quat_mi2s_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio137,gpio138  quat_mi2s_sleep/mux  function=gpio
全  tlmm  gpio137,gpio138  quat_tdm_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio137,gpio138  quat_tdm_active/mux  function=qua_mi2s
全  tlmm  gpio137,gpio138  quat_tdm_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio137,gpio138  quat_tdm_sleep/mux  function=gpio
全  tlmm  gpio139  quat_aux_pcm_din_active/config  drive-strength=8, bias-disable
全  tlmm  gpio139  quat_aux_pcm_din_active/mux  function=qua_mi2s
全  tlmm  gpio139  quat_aux_pcm_din_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio139  quat_aux_pcm_din_sleep/mux  function=gpio
全  tlmm  gpio139  quat_mi2s_sd0_active/config  drive-strength=8, bias-disable
全  tlmm  gpio139  quat_mi2s_sd0_active/mux  function=qua_mi2s
全  tlmm  gpio139  quat_mi2s_sd0_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio139  quat_mi2s_sd0_sleep/mux  function=gpio
全  tlmm  gpio139  quat_tdm_din_active/config  drive-strength=8, bias-disable
全  tlmm  gpio139  quat_tdm_din_active/mux  function=qua_mi2s
全  tlmm  gpio139  quat_tdm_din_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio139  quat_tdm_din_sleep/mux  function=gpio
全  tlmm  gpio140  quat_aux_pcm_dout_active/config  drive-strength=8, bias-disable
全  tlmm  gpio140  quat_aux_pcm_dout_active/mux  function=qua_mi2s
全  tlmm  gpio140  quat_aux_pcm_dout_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio140  quat_aux_pcm_dout_sleep/mux  function=gpio
全  tlmm  gpio140  quat_mi2s_sd1_active/config  drive-strength=8, bias-disable
全  tlmm  gpio140  quat_mi2s_sd1_active/mux  function=qua_mi2s
全  tlmm  gpio140  quat_mi2s_sd1_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio140  quat_mi2s_sd1_sleep/mux  function=gpio
全  tlmm  gpio140  quat_tdm_dout_active/config  drive-strength=8, bias-disable
全  tlmm  gpio140  quat_tdm_dout_active/mux  function=qua_mi2s
全  tlmm  gpio140  quat_tdm_dout_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio140  quat_tdm_dout_sleep/mux  function=gpio
全  tlmm  gpio141  quat_mi2s_sd2_active/config  drive-strength=8, bias-disable
全  tlmm  gpio141  quat_mi2s_sd2_active/mux  function=qua_mi2s
全  tlmm  gpio141  quat_mi2s_sd2_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio141  quat_mi2s_sd2_sleep/mux  function=gpio
全  tlmm  gpio142,gpio53  mdm2ap_active/config  drive-strength=8, bias-disable
全  tlmm  gpio142,gpio53  mdm2ap_active/mux  function=gpio
全  tlmm  gpio142,gpio53  mdm2ap_sleep/config  drive-strength=8, bias-disable
全  tlmm  gpio142,gpio53  mdm2ap_sleep/mux  function=gpio
全  tlmm  gpio142  quat_mi2s_sd3_active/config  drive-strength=8, bias-disable
全  tlmm  gpio142  quat_mi2s_sd3_active/mux  function=qua_mi2s
全  tlmm  gpio142  quat_mi2s_sd3_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio142  quat_mi2s_sd3_sleep/mux  function=gpio
全  tlmm  gpio143  cdc_reset_active/config  drive-strength=8, bias-pull-down, output-high
全  tlmm  gpio143  cdc_reset_active/mux  function=gpio
全  tlmm  gpio143  cdc_reset_sleep/config  drive-strength=2, bias-disable, output-low
全  tlmm  gpio143  cdc_reset_sleep/mux  function=gpio
全  tlmm  gpio143  pri_mi2s_mclk_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio143  pri_mi2s_mclk_active/mux  function=pri_mi2s
全  tlmm  gpio143  pri_mi2s_mclk_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio143  pri_mi2s_mclk_sleep/mux  function=gpio
全  tlmm  gpio144  pri_aux_pcm_clk_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio144  pri_aux_pcm_clk_active/mux  function=pri_mi2s
全  tlmm  gpio144  pri_aux_pcm_clk_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio144  pri_aux_pcm_clk_sleep/mux  function=gpio
全  tlmm  gpio144  pri_mi2s_sck_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio144  pri_mi2s_sck_active/mux  function=pri_mi2s
全  tlmm  gpio144  pri_mi2s_sck_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio144  pri_mi2s_sck_sleep/mux  function=gpio
全  tlmm  gpio144  pri_tdm_clk_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio144  pri_tdm_clk_active/mux  function=pri_mi2s
全  tlmm  gpio144  pri_tdm_clk_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio144  pri_tdm_clk_sleep/mux  function=gpio
全  tlmm  gpio144,gpio145  qupv3_se3_i2c_active/config  drive-strength=2, bias-disable
全  tlmm  gpio144,gpio145  qupv3_se3_i2c_active/mux  function=qup3
全  tlmm  gpio144,gpio145  qupv3_se3_i2c_sleep/config  drive-strength=2, bias-pull-up
全  tlmm  gpio144,gpio145  qupv3_se3_i2c_sleep/mux  function=gpio
全  tlmm  gpio144,gpio145,gpio146,gpio147  qupv3_se3_spi_active/config  drive-strength=6, bias-disable
全  tlmm  gpio144,gpio145,gpio146,gpio147  qupv3_se3_spi_active/mux  function=qup3
全  tlmm  gpio144  qupv3_se3_spi_miso_sleep/config  drive-strength=6, bias-pull-down
全  tlmm  gpio144  qupv3_se3_spi_miso_sleep/mux  function=qup3
全  tlmm  gpio145  pri_aux_pcm_sync_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio145  pri_aux_pcm_sync_active/mux  function=pri_mi2s_ws
全  tlmm  gpio145  pri_aux_pcm_sync_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio145  pri_aux_pcm_sync_sleep/mux  function=gpio
全  tlmm  gpio145  pri_mi2s_ws_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio145  pri_mi2s_ws_active/mux  function=pri_mi2s_ws
全  tlmm  gpio145  pri_mi2s_ws_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio145  pri_mi2s_ws_sleep/mux  function=gpio
全  tlmm  gpio145  pri_tdm_sync_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio145  pri_tdm_sync_active/mux  function=pri_mi2s_ws
全  tlmm  gpio145  pri_tdm_sync_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio145  pri_tdm_sync_sleep/mux  function=gpio
全  tlmm  gpio145,gpio146,gpio147  qupv3_se3_spi_sleep/config  drive-strength=6, bias-disable
全  tlmm  gpio145,gpio146,gpio147  qupv3_se3_spi_sleep/mux  function=qup3
全  tlmm  gpio146  pri_aux_pcm_din_active/config  drive-strength=8, bias-disable
全  tlmm  gpio146  pri_aux_pcm_din_active/mux  function=pri_mi2s
全  tlmm  gpio146  pri_aux_pcm_din_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio146  pri_aux_pcm_din_sleep/mux  function=gpio
全  tlmm  gpio146  pri_mi2s_sd0_active/config  drive-strength=8, bias-disable
全  tlmm  gpio146  pri_mi2s_sd0_active/mux  function=pri_mi2s
全  tlmm  gpio146  pri_mi2s_sd0_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio146  pri_mi2s_sd0_sleep/mux  function=gpio
全  tlmm  gpio146  pri_tdm_din_active/config  drive-strength=8, bias-disable
全  tlmm  gpio146  pri_tdm_din_active/mux  function=pri_mi2s
全  tlmm  gpio146  pri_tdm_din_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio146  pri_tdm_din_sleep/mux  function=gpio
全  tlmm  gpio147  pri_aux_pcm_dout_active/config  drive-strength=8, bias-disable
全  tlmm  gpio147  pri_aux_pcm_dout_active/mux  function=pri_mi2s
全  tlmm  gpio147  pri_aux_pcm_dout_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio147  pri_aux_pcm_dout_sleep/mux  function=gpio
全  tlmm  gpio147  pri_mi2s_sd1_active/config  drive-strength=8, bias-disable
全  tlmm  gpio147  pri_mi2s_sd1_active/mux  function=pri_mi2s
全  tlmm  gpio147  pri_mi2s_sd1_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio147  pri_mi2s_sd1_sleep/mux  function=gpio
全  tlmm  gpio147  pri_tdm_dout_active/config  drive-strength=8, bias-disable
全  tlmm  gpio147  pri_tdm_dout_active/mux  function=pri_mi2s
全  tlmm  gpio147  pri_tdm_dout_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio147  pri_tdm_dout_sleep/mux  function=gpio
全  tlmm  gpio148  quin_mi2s_mclk_active/config  drive-strength=8, bias-disable
全  tlmm  gpio148  quin_mi2s_mclk_active/mux  function=spkr_i2s
全  tlmm  gpio148  quin_mi2s_mclk_sleep/config  drive-strength=2, bias-pull-down
全  tlmm  gpio148  quin_mi2s_mclk_sleep/mux  function=gpio
全  tlmm  gpio149,gpio151  quin_aux_pcm_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio149,gpio151  quin_aux_pcm_active/mux  function=spkr_i2s
全  tlmm  gpio149,gpio151  quin_aux_pcm_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio149,gpio151  quin_aux_pcm_sleep/mux  function=gpio
全  tlmm  gpio149,gpio151  quin_mi2s_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio149,gpio151  quin_mi2s_active/mux  function=spkr_i2s
全  tlmm  gpio149,gpio151  quin_mi2s_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio149,gpio151  quin_mi2s_sleep/mux  function=gpio
全  tlmm  gpio149,gpio151  quin_tdm_active/config  drive-strength=8, bias-disable, output-high
全  tlmm  gpio149,gpio151  quin_tdm_active/mux  function=spkr_i2s
全  tlmm  gpio149,gpio151  quin_tdm_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio149,gpio151  quin_tdm_sleep/mux  function=gpio
全  tlmm  gpio150  quin_aux_pcm_din_active/config  drive-strength=8, bias-disable
全  tlmm  gpio150  quin_aux_pcm_din_active/mux  function=spkr_i2s
全  tlmm  gpio150  quin_aux_pcm_din_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio150  quin_aux_pcm_din_sleep/mux  function=gpio
全  tlmm  gpio150  quin_mi2s_sd0_active/config  drive-strength=8, bias-disable
全  tlmm  gpio150  quin_mi2s_sd0_active/mux  function=spkr_i2s
全  tlmm  gpio150  quin_mi2s_sd0_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio150  quin_mi2s_sd0_sleep/mux  function=gpio
全  tlmm  gpio150  quin_tdm_din_active/config  drive-strength=8, bias-disable
全  tlmm  gpio150  quin_tdm_din_active/mux  function=spkr_i2s
全  tlmm  gpio150  quin_tdm_din_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio150  quin_tdm_din_sleep/mux  function=gpio
全  tlmm  gpio152  quin_aux_pcm_dout_active/config  drive-strength=8, bias-disable
全  tlmm  gpio152  quin_aux_pcm_dout_active/mux  function=spkr_i2s
全  tlmm  gpio152  quin_aux_pcm_dout_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio152  quin_aux_pcm_dout_sleep/mux  function=gpio
全  tlmm  gpio152  quin_mi2s_sd1_active/config  drive-strength=8, bias-disable
全  tlmm  gpio152  quin_mi2s_sd1_active/mux  function=spkr_i2s
全  tlmm  gpio152  quin_mi2s_sd1_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio152  quin_mi2s_sd1_sleep/mux  function=gpio
全  tlmm  gpio152  quin_tdm_dout_active/config  drive-strength=8, bias-disable
全  tlmm  gpio152  quin_tdm_dout_active/mux  function=spkr_i2s
全  tlmm  gpio152  quin_tdm_dout_sleep/config  drive-strength=2, bias-pull-down, input-enable
全  tlmm  gpio152  quin_tdm_dout_sleep/mux  function=gpio
全  tlmm  gpio169  cnss_wlan_en_active/config  drive-strength=16, output-high, bias-pull-up
全  tlmm  gpio169  cnss_wlan_en_active/mux  function=gpio
全  tlmm  gpio169  cnss_wlan_en_sleep/config  drive-strength=2, output-low, bias-pull-down
全  tlmm  gpio169  cnss_wlan_en_sleep/mux  function=gpio
全  tlmm  gpio172  bt_en_active/config  drive-strength=2, bias-pull-down
全  tlmm  gpio172  bt_en_active/mux  function=gpio
全  tlmm  gpio173  conn_power_1p8_active/config  drive-strength=2, bias-pull-up
全  tlmm  gpio173  conn_power_1p8_active/mux  function=gpio
全  tlmm  gpio174  conn_power_pa_active/config  drive-strength=2, bias-pull-up
全  tlmm  gpio174  conn_power_pa_active/mux  function=gpio
全  tlmm  ufs_reset  ufs_dev_reset_assert/config  bias-pull-down, drive-strength=8, output-low
全  tlmm  ufs_reset  ufs_dev_reset_deassert/config  bias-pull-down, drive-strength=8, output-high
全  wcd  gpio2  spkr_1_wcd_en_active/config  output-high
全  wcd  gpio2  spkr_1_wcd_en_active/mux  —
全  wcd  gpio2  spkr_1_wcd_en_sleep/config  input-enable
全  wcd  gpio2  spkr_1_wcd_en_sleep/mux  —
全  wcd  gpio3  spkr_2_wcd_en_active/config  output-high
全  wcd  gpio3  spkr_2_wcd_en_active/mux  —
全  wcd  gpio3  spkr_2_wcd_en_sleep/config  input-enable
全  wcd  gpio3  spkr_2_wcd_en_sleep/mux  —
全  其他  gpio0,gpio1  qupv3_se20_i2c_active/config  drive-strength=2, bias-disable
全  其他  gpio0,gpio1  qupv3_se20_i2c_active/mux  function=func1
全  其他  gpio0,gpio1  qupv3_se20_i2c_sleep/config  drive-strength=2, bias-pull-up
全  其他  gpio0,gpio1  qupv3_se20_i2c_sleep/mux  function=gpio
全  其他  gpio2,gpio3  qupv3_se21_i2c_active/config  drive-strength=2, bias-disable
全  其他  gpi2,gpio3  qupv3_se21_i2c_active/mux  function=func1
全  其他  gpio2,gpio3  qupv3_se21_i2c_sleep/config  drive-strength=2, bias-pull-up
全  其他  gpio2,gpio3  qupv3_se21_i2c_sleep/mux  function=gpio
全  其他  gpio2,gpio3,gpio4,gpio5  qupv3_se21_spi_active/config  drive-strength=6, bias-disable
全  其他  gpio2,gpio3,gpio4,gpio5  qupv3_se21_spi_active/mux  function=func1
全  其他  gpio2,gpio3,gpio4,gpio5  qupv3_se21_spi_sleep/config  drive-strength=6, bias-disable
全  其他  gpio2,gpio3,gpio4,gpio5  qupv3_se21_spi_sleep/mux  function=gpio
全  其他  gpio6,gpio7  qupv3_se22_i2c_active/config  drive-strength=2, bias-disable
全  其他  gpio6,gpio7  qupv3_se22_i2c_active/mux  function=func1
全  其他  gpio6,gpio7  qupv3_se22_i2c_sleep/config  drive-strength=2, bias-pull-up
全  其他  gpio6,gpio7  qupv3_se22_i2c_sleep/mux  function=gpio
全  其他  gpio6,gpio7,gpio8,gpio9  qupv3_se22_spi_active/config  drive-strength=6, bias-disable
全  其他  gpio6,gpio7,gpio8,gpio9  qupv3_se22_spi_active/mux  function=func1
全  其他  gpio6,gpio7,gpio8,gpio9  qupv3_se22_spi_sleep/config  drive-strength=6, bias-disable
全  其他  gpio6,gpio7,gpio8,gpio9  qupv3_se22_spi_sleep/mux  function=gpio
全  其他  gpio8,gpio9  qupv3_se23_i2c_active/config  drive-strength=2, bias-disable
全  其他  gpio8,gpio9  qupv3_se23_i2c_active/mux  function=func3
全  其他  gpio8,gpio9  qupv3_se23_i2c_sleep/config  drive-strength=2, bias-pull-up
全  其他  gpio8,gpio9  qupv3_se23_i2c_sleep/mux  function=gpio
~~~

</details>

## 项目联合记录待追加原文

2026-12-31 03:09（北京时间）· Codex · 已完成独立工作树的静态复核。对照 HTCdev 4.14.83、测试机 boot_a 与 dtbo_a、Telstra vendor 和上游 v6.12。六种 RTX 合成树的硬件声明一致性已按各自板型核对。XC/A 主线 DTS 通过 dtc，未上机。IPA 4.1 缺少主线 SM8150 配置，原厂 KGSL 3.14 为冻结号，GLES 为 V@374.0。供体未验，不能判定可直接替换。证据见本指南与同分支的 docs/soff-and-adreno-kgsl-audit.md。
