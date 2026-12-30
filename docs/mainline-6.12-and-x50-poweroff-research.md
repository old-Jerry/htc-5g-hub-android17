# HTC 5G Hub 的全模块构建、X50 复位与 Linux 6.12 移植

## 结论与验证范围

**全模块模式从源码重建 29 个原厂路径下的模块。** HTCdev 内核树提供 4 个，SM8150 CAF 提供 22 个音频模块、WLAN 和两个 RMNET 模块。另有两个 WiGig 模块按原方案停用，闭源 texfat 由内建的开源 exFAT 替代。默认冻结 ABI 构建和 abi-plus 不接入这套外部源码。

**仅保留内部基带有明确的代码路径，LTE 可用性待测。** 板级复位、PCIe 枚举、QMI 服务发现、SIM 注册、数据链路、Android 框架连接是六个独立检查点。保持复位不代表已经测到 X50 供电轨为零。当前没有实机功耗、驻网或 Android 17 电话服务通过的结论。

### 输入指纹

| 本地文件 | SHA-256 |
|---|---|
| HTCdev `kernel.tar.gz`，根目录直接含 Makefile | `ae2b91ba5384117e335f1aed2055b9d87d7238c5922ad097fcff4023102ebed4` |
| 同目录 `platform.tar.gz` | `e2703fee878eff1b788dc87122777678a3d794f7d0ccd69237fdf0b30d12650e` |
| `input/vendor.img` | `1f91a0825999429767851c62eaf564807fbd0a3ab9f5ec2c717e0a349a9dad70` |
| `input/boot-template.img` | `131de8178ab04f4035d4fd1aaae640e1674bcbda76c1e8370261317a8657c15b` |

检查了两个压缩包的 68,946 和 31,022 个路径，以及 vendor 内各 ELF 的 `.modinfo`、`__versions`、初始化脚本和模块索引。源码包 README 提到的通用 defconfig 与仓库不同。这里沿用仓库的 `vendor/sm8150-perf_defconfig` 和 0001–0011 补丁。

### 模块对照

| 原厂文件 | 内部模块名及来源 | 数量 |
|---|---|---:|
| `rdbg.ko`、`tspp.ko`、`mpq-adapter.ko`、`mpq-dmx-hw-plugin.ko` | `drivers/char/rdbg.c`、`drivers/media/platform/msm/broadcast/tspp.c`、`msm/dvb/{adapter,demux}/Makefile`。内部名将连字符换成下划线 | 4 |
| `wil6210.ko`、`msm_11ad_proxy.ko` | `drivers/net/wireless/ath/wil6210/`、`drivers/platform/msm/msm_11ad/`。全模块模式禁用 | 2 |
| `audio_*.ko` | 使用 SM8150 音频 DLKM。通常 `audio_X.ko` 对应 `X_dlkm`，其中 `audio_machine_msmnile.ko` 对应 `machine_dlkm` | 22 |
| `qca_cld3_wlan.ko` | 内部名 `wlan`。原厂 ELF 引用 `__icnss_register_driver`、`icnss_ce_request_irq`，含 `pld_snoc_probe` 和 WCN3990 版本串。使用 qcacld-3.0 的 default 配置和 SNOC 总线 | 1 |
| `rmnet_perf.ko`、`rmnet_shs.ko` | 使用 CAF 的 SKB 解聚合、第一版下行标记和调度接口，沿用 HTC 树内 RMNET 基础驱动 | 2 |
| `texfat.ko` | 移除商业模块及其加载项。内建 `CONFIG_EXFAT_FS=y`，默认字符集为 UTF-8，文件系统名为 `exfat`。依赖 `texfat` 名称或私有选项的用户空间需要另行核实 | 1 |

22 个音频文件去掉 `audio_` 和 `.ko` 后依次为 `adsp_loader`、`apr`、`hdmi`、`machine_msmnile`、`mbhc`、`native`、`pinctrl_wcd`、`platform`、`q6`、`q6_notifier`、`q6_pdr`、`stub`、`swr`、`swr_ctrl`、`usf`、`wcd934x`、`wcd9360`、`wcd9xxx`、`wcd_core`、`wcd_spi`、`wglink`、`wsa881x`。注入时实际读取原厂 ELF 做映射。

原厂 vermagic 为 `4.14.83-perf-gd2779062ad3c SMP preempt mod_unload modversions aarch64`。原厂 `module_layout` 的 CRC 为 `0x2b0e1c8b`，与已有冻结构建一致。单个 CRC 相同不能证明新内核兼容。原厂五个音频模块甚至有未列入版本节的强引用，例如 `audio_apr.ko` 的 `audio_notifier_register`。审计允许读取这类样本，新产物必须通过完整检查。

## 构建与镜像检查

从工作树根目录执行。宿主端使用 Python 3.10+，优先调用 Homebrew 的 `/opt/homebrew/opt/e2fsprogs/sbin/{debugfs,e2fsck}`。Docker 镜像沿用 `rtx-kernel:4.14.84`，只读挂载当前 `kernel/` 覆盖容器的旧脚本。两个压缩包独立解析绝对路径，兼容私有目录中的符号链接。

```sh
export INPUT="$(cd ../../rtx-private/input && pwd)"
scripts/build_kernel_and_modules.sh audit
# 首次组装时执行，已有 external 时跳过，脚本拒绝覆盖。
python3 -B scripts/prepare_caf_external.py "$INPUT/kernel/caf_sm8150"
scripts/build_kernel_and_modules.sh check
OUTPUT="$PWD/out/kernel-only" scripts/build_kernel_and_modules.sh kernel
RTX_EXTERNAL="$INPUT/kernel/external" OUTPUT="$PWD/out/full" scripts/build_kernel_and_modules.sh build
```

- `audit` 只读扫描 vendor。镜像挂载后路径为 `/vendor/lib/modules`，在 debugfs 内从 `/lib/modules` 访问。
- `check` 只做解包、补丁、DTC、配置合并和逐项校验。`kernel` 可独立生成 Image、Image.lz4-dtb、配置、版本、Module.symvers 及树内模块，不能据此将原厂 vendor 与新内核配对。
- `full-*` 从 `external/fs/exfat` 接入开源驱动。`build` 将外部源码复制进容器临时目录，使用同一个内核输出目录执行一次树外模块构建，由 modpost 处理交叉引用。组装输入来自 [LineageOS SM8150 lineage-20](https://github.com/LineageOS/android_kernel_qcom_sm8150/tree/lineage-20)，保留源码中的相对链接。补丁按零模糊度应用。
- `kernel/full/caf-4.14.patch` 移除 HTC 未提供的分片描述符、第二版下行标记、聚合统计和频率跟踪点。非线性 SKB 通过 `skb_header_pointer` 读取包头。旧版 ICNSS 没有空闲重启和关闭接口，改由 SNOC 直接调用对应驱动回调。音频使用旧版 MHI 投票接口，移除其他机型的 hana55 匹配项，不生成原厂未加载的独立 CPE 模块。
- 输出目录必须尚不存在。树内和外部模块先去调试段，再用本次临时私钥签名。仅导出公钥证书，注入器核实其字节位于 Image 中，再用 OpenSSL CMS 逐个核验模块签名。校验还覆盖模块内部名、版本、设备别名、强引用、导出方和符号 CRC。构建另产出 7 个未列入原厂目录的树内模块，只校验和留存。
- 原厂目录只有 `modules.dep`、`modules.alias`，**没有 `modules.load`**。依赖表以绝对路径列出传递依赖，按逆序检查先决条件。例如 q6 的顺序为 pdr → notifier → apr → q6。保留原厂索引顺序，移除 WiGig 和 texfat 项，按新模块依赖为 audio_mbhc 补入 audio_wcd_core。检查根目录和 /etc/init 下的初始化文件，若遇独立的 texfat 加载行则清理，遇复杂引用则停止。若输入另有 `modules.load`，仅删停用项并核对其余先后关系。没有新增开机全量加载动作。原有 RMNET 按属性加载的行为保留。
- 在副本上更新模块、索引、`init.qcom.rc` 和 `init.mdm.sh`，保留 UID、GID、权限和 SELinux 标签。对原始及输出文件系统运行 `e2fsck -fn`，回读内容和目录后才发布。原始镜像有 `AVBf` 尾部，文件系统长度为 1,056,714,752 字节。输出 `vendor.img` 是去掉旧校验树和尾部的裸 ext4，**尚未完成目标分区所需的完整性封装，不可直接作为部署镜像**。没有修改原始文件，也未写设备。

### 全模块模式独有改动

`kernel/full/router.config` 启用 IPv4 NAT 链、地址伪装、重定向、连接跟踪、集合、计数、限速和 IPv4/IPv6 过滤。在 4.14 上使用 `ip` 家族的 NAT 链，不假设新版 `inet` NAT 或 NAT66 存在。仍需匹配的 nft 用户空间及转发策略，需单独检查 Android netd、热点和 IPA 卸载的影响。BPF 在原有 JIT、系统调用、cgroup、tc 基础上增加 STREAM_PARSER，保留解释器。此改动不提供新内核全部 BPF 接口。

该树有 `lib/zstd`，没有 Zstd 的 Crypto API 适配器。`router.patch` 在 zcomp 每 CPU 流建立时预分配编解码上下文，按页压缩，解压必须正好一页。原有 `overlay/scripts/rtx_zram_tune.sh` 仍选 LZ4。Zstd 可在初始化 zram 前选择，不在运行中强制重置交换空间。补丁另修正了树内 `mpq_sdmx.c` 版本日志参数顺序。

## X50 的启动、复位和休眠

以下相对路径从 HTCdev 内核根目录起算。将 `arch/arm64/boot/dts/htc/sm8150-htc_rtx-{xa,xa02,xb,xc01,xc02,a}-overlay.dts` 分别预处理并编译，六个覆盖层都能用 fdtoverlay 合并到本地模板第一个 467,557 字节的 SM8150 v2 DTB。第二段 173 字节只有 RTIC 数据。六次合并的 `mhi0/esoc-0` 均指向同一棵树的 mdm3，复位引脚均为 9，WiGig 使能均为 131。该实验验证设备树组合，不能据此判断机器最终选中哪一版。

1. `qcom/sdx5xm-external-soc.dtsi:14–46` 定义节点名 `qcom,mdm3`。真正用于匹配的 compatible 来自 `qcom/sm8150-sdx50m.dtsi:13–32` 的 `qcom,ext-sdx50m`，链路标识为 `0305_01.01.00`。PM8150L GPIO9 的 flags 为 0。AP→MDM 状态线为 TLMM135，反向状态为 142，错误线为 141 和 53。应分别核对 GPIO 和 interrupt-map，不能从 IRQ 序号反推布线。
2. `drivers/esoc/esoc-mdm-4x.c` 的 `mdm_probe` 选择 `sdx50m_ops`。`sdx50m_setup_hw` 解析 GPIO、PON、pinctrl 和 IPC，注册 SDX50M/PCIe 链路。`esoc-mdm-drv.c:525` 的 `mdm_subsys_powerup` 等请求处理端就绪，发 `ESOC_PWR_ON`，随后调用链路钩子。保留一个永远等不到助手的 eSOC 设备有阻塞风险。
3. `drivers/esoc/esoc-mdm-pon.c:45–116,148–175,194–212` 显示普通启动断言复位 80–180 ms，释放后等 150 ms，拉高 AP 状态；无 PBLRDY 时请求加载镜像。强制关机路径先在 `mdm_cmd_exe` 撤销 AP 状态，再保持软复位。原厂常规等待 300 ms，启动失败分支等待 3 s。冷复位则在 600 ms 后释放。三种动作不可混用。
4. `sm8150-pcie.dtsi:284,557` 与 `sm8150-mhi.dtsi:14–18` 对应 `/soc/qcom,pcie@1c08000/pcie_rc1/qcom,mhi@0`，WAKE 为 GPIO104。`drivers/bus/mhi/controllers/mhi_qcom.c:37,414,622` 将设备号 0x305 映射到 `sdx50m/sbl1.mbn` 并处理 PCI 探测和 MHI 上电。`mhi_arch_qcom.c:118–188,350–369` 注册 eSOC 钩子，恢复时重启 PCIe，关机时执行 MHI 下电、PCI 释放、链路和 IOMMU 清理。不要全局停 MHI。
5. 内部 X24 的 `sm8150.dtsi:1652` 是 `qcom,mss@4080000`，绑定 `drivers/soc/qcom/subsys-pil-tz.c`。覆盖层给它加了 `qcom,poff-depends-on = "esoc0"`。`drivers/soc/qcom/subsystem_restart.c:1142,1361,1999` 在释放时查找依赖，仅找到才递归调用。这里没有要求先启动 esoc0。不能依赖 `subsys0` 的固定编号，应读取 `name`。
6. `sm8150.dtsi:3822` 中 WiGig 单独指向 PCIe0。`drivers/platform/msm/msm_11ad/msm_11ad.c:522,563` 将使能低电平用于关闭，高电平用于上电。全模块配置禁用两个模块，用轻量驱动持续拉低使能，移除 vendor 对代理的无条件加载与两个启动动作。保留共享供电和普通 WLAN。

### 如何启用和判断

运行原有 `scripts/build_boot_img.py` 时可加 `--disable-sdx50m`，它要求原始 Image 包含对应参数，并向启动头加入 `rtx.disable_sdx50m=1`。默认不加。切换需要重启。打包器继续沿用模板设备树，因此 `kernel/full/rtx.c` 在平台设备创建前检查实际树上的 PCIe1、MHI 父链、eSOC 引用、链路和代理。只有匹配才禁用该根端口及 `qcom,ipa-mhi-proxy`。保留主 IPA、内部 MSS 及它们的保留内存。外部基带探测时申请状态和复位 GPIO 并保持低电平，跳过 eSOC 注册。GPIO 操作失败时不会假报成功。

下列节点均只读。第一项表示已接受启动请求，第二项表示 GPIO 申请和输出成功，第三项对应 WiGig。它们都不能代替电压或电流测量。

```sh
cat /sys/module/rtx/parameters/disable_sdx50m
cat /sys/module/rtx/parameters/sdx50m_reset_held
cat /sys/module/rtx/parameters/wigig_en_low
ls /sys/bus/esoc/devices /sys/bus/pci/devices
grep . /sys/bus/msm_subsys/devices/*/name /sys/bus/msm_subsys/devices/*/state
```

## 原厂 RIL 在 X50 缺席时的行为

以 debugfs 提取的 ELF 为准。使用 LLVM 的 readelf、nm、strings 和 objdump 做静态分析，地址为该版本虚拟地址。没有运行二进制或改动 RIL。

| 文件及 SHA-256 前 16 位 | 证据与含义 |
|---|---|
| `bin/hw/qcrild` · `9a1bcfc47026d231` | 动态依赖直接列出 `libril-qc-hal-qmi.so`。`etc/init/qcrild.rc` 定义独立的 radio 用户服务。 |
| `lib64/libmdmdetect.so` · `ca425b4468a9cbd5` | `get_system_info` 在 0x1ab8 检查 eSOC 目录，失败仍跳到 0x1b44 枚举 `/sys/bus/msm_subsys/devices`。`get_subsystem_info` 在 0x1904 比较 `modem`，0x19c0 分支填入 `SMD`，0x19fc 写类型 1。外置计数与内部发现可分开。 |
| `bin/mdm_helper` · `bfcb3e9dd1ee36f6` | 0x1688 检测框架，0x16fc 调用 `get_system_info`。0x1868–187c 只统计类型 0，0x1ac0 跳过类型非零的条目。仅有内部设备时可出现“发现 1 个、支持 0 个”。0x225c–2260 的零计数分支进入 0x2140 的长睡眠循环。完全没有条目时另走 0x1798 和 0x1f00 的错误路径。进程存在不能证明外置基带在线。 |
| `lib64/libril-qc-hal-qmi.so` · `9d5df778c65a2c45` | `qcril_qmi_load_esoc_info` 在 0x33e114 取系统信息。0x33e228 区分双设备与单设备，双设备要求类型不同，0x33e2b4–2c4 将内部设备排为主设备。单设备使用索引 0，0x33e448 复制主设备。0x33e790 和 0x33e834 分别注册主次电源管理客户端。0x33ed88、0x33ed98 先检查节点和可访问性，0x33ee24 跳到内部设备无需打开 eSOC 的分支。路径缺失仍有独立错误处理。 |

`etc/init/hw/init.target.rc:249–257` 定义助手和一次性启动器。`bin/init.mdm.sh` 看到 `ro.baseband=mdm` 或 `mdm2` 会启动助手。注入器仅在读到 `sdx50m_reset_held=Y` 时让启动器提前返回。若 SELinux 不允许读取则保留原厂逻辑。没有修改 `ro.baseband`、停止 QCRIL 或关闭整个外设管理服务。

**可推断的上限**是内部设备单独被发现时存在选主路径。不能从字符串、进程、SIM 缓存或选主成功推断 NAS 注册和数据呼叫成功。尤其需要核对 QMI 实例、固件配置及 Android 17 与旧 Radio HAL 的版本适配。

### 同机对照验收

使用同一组匹配的内核与模块，仅改变 X50 参数，保持 SIM、信号、Wi-Fi、充电与屏幕条件一致。每组冷启动后分别记录至少 10 分钟空闲和一次连续上下行传输。

- 先对比启动参数、三个只读节点、PCI 地址 `0001:01:00.0`、eSOC、名称为 modem 的内部子系统、IPA 及 RMNET。查 GPIO 申请错误、SSR、模块加载错误和 SELinux 拒绝。
- 比较带时间戳的 MHI 日志、唤醒源增量、深睡驻留和外部功率计均值。10.24 s 是既有观测，不能仅据运行时恢复日志认定其为唤醒源。若周期不变，继续按中断源核对。
- 记录主次设备日志、QMI UIM/NAS/WDS、SIM 就绪、LTE 驻网、地址分配、DNS、实测双向数据和热点 NAT，再单独检查框架 Radio 服务。出现内部 modem 重启、无卡或数据中断时，使用未加参数的配对产物回到对照组。

## Linux 6.12 的逐文件迁移路线

以下链接固定在上游 v6.12。优先打通可观测的最小启动和内部基带，再决定保留哪些下游用户态接口。没有将 4.14 模块用于 6.12 的兼容假设。

### 1. 板级设备树和基础启动

- 以 [sm8150.dtsi](https://github.com/torvalds/linux/blob/v6.12/arch/arm64/boot/dts/qcom/sm8150.dtsi) 和同目录 `sm8150-mtp.dts` 为参照。在 [qcom/Makefile](https://github.com/torvalds/linux/blob/v6.12/arch/arm64/boot/dts/qcom/Makefile#L238) 新增板型目标，建议用 `sm8150-htc-rtx.dtsi` 放共用资源，`sm8150-htc-rtx-{xb,xc02}.dts` 等放版本差异。新增板名时同步 `Documentation/devicetree/bindings/arm/qcom.yaml`。保留 HTC 型号、板号和实际选树记录，先对照启动后导出的最终树。
- 从 `sm8150-htc-common.dtsi`、`sm8150-htc_rtx.dtsi` 和各覆盖层拆出 PMIC、稳压器、UFS、串口、USB、按键、保留内存。换成上游 RPMh、ICC、GDSC、TLMM 和 SMMU 绑定。逐项核对中断和内存区间，先过 `dtbs_check`、串口、存储只读枚举、USB 与正常重启，再接显示。初期保留固件占用区和温控，外部 PCIe 节点维持禁用。
- 面板从 `dsi-panel-ft8607-truly-hd-video.dtsi` 和 RTX 主文件提取上电时序、复位 GPIO6、TE GPIO8、DSI 参数。对应 `drivers/gpu/drm/panel/` 与 `drivers/gpu/drm/msm/dsi/`。分别核对 `sm8150-htc_rt5-fan.dtsi` 和 `sm8150-htc_rtx-xc_fan.dtsi` 的 MAX31760 地址 0x50、风扇转速和失效保护，再做持续负载。触控、供电、音频按 XA/XB/XC 的独立 dtsi 迁移。

### 2. X24、MPSS 和通信

- 下游 `drivers/soc/qcom/subsys-pil-tz.c` 的 `pil_boot`、`subsys_register` 对应上游 [sm8150.dtsi 的 remoteproc_mpss](https://github.com/torvalds/linux/blob/v6.12/arch/arm64/boot/dts/qcom/sm8150.dtsi#L2731) 及 [qcom_q6v5_pas.c](https://github.com/torvalds/linux/blob/v6.12/drivers/remoteproc/qcom_q6v5_pas.c#L1453)。该机应先用 `qcom,sm8150-mpss-pas`，无需从另一类平台的 `qcom_q6v5_mss.c` 开始移植。
- 两边保留内存起始 0x8d800000、长 0x09600000，PAS ID 4、SMEM 421、SSCTL 0x12 相符。确认运行树无覆盖后再启用节点，核对 `modem.mdt` 和分段固件、CX/MSS 电源域、SMP2P、SMEM 与 QMP。上游 `mpss_resource_init.auto_boot=false`，要明确启动请求来源。
- 按 `drivers/remoteproc/qcom_q6v5.c`、`drivers/soc/qcom/smp2p.c`、`drivers/rpmsg/qcom_glink_{smem,native}.c`、`net/qrtr/{af_qrtr,ns,smd,mhi}.c` 区分内部 GLINK 与外部 MHI 传输。先查 ready、崩溃原因与 QRTR 服务，再测 UIM/NAS/WDS。旧 libmdmdetect 依赖下游 sysfs 目录，需迁移设备发现与投票，另行适配 Radio HAL。

### 3. IPA 4.1 与 /dev/ipa

- 下游 `sm8150.dtsi:3572` 标明版本值 15 即 **IPA 4.1**，IPA 0x01e00000、GSI 0x01e04000、SPI 311/432。上游 [IPA Makefile](https://github.com/torvalds/linux/blob/v6.12/drivers/net/ipa/Makefile) 与 [匹配表](https://github.com/torvalds/linux/blob/v6.12/drivers/net/ipa/ipa_main.c#L647) 没有对应 4.1 数据或 SM8150 匹配项。不可直接宣称 4.2 兼容。
- 先对照 `drivers/platform/msm/gsi/{gsi.c,gsi_reg_v2.h}`、`drivers/platform/msm/ipa/ipa_v3/{ipa.c,ipa_rt.c,ipa_flt.c,ipa_nat.c,ipa_qmi_service.c,rmnet_ipa.c}` 和板级 SMMU、固件加载路径。按上游 [qcom,ipa.yaml](https://github.com/torvalds/linux/blob/v6.12/Documentation/devicetree/bindings/net/qcom,ipa.yaml) 新增绑定和设备节点，复核寄存器窗口偏移、GSI 通道和事件环、端点方向、内存分区、ICC 峰值、时钟和中断。
- 在 `drivers/net/ipa/` 补齐 `ipa_version.h`、`ipa_data.h`、`data/ipa_data-v4.1.c`、`ipa_main.c` 和 Makefile。根据逐字段对照决定是否需要 `reg/ipa_reg-v4.1.c` 与独立的 GSI 表。检查 `ipa_reg.c`、`gsi_reg.c`、`ipa_endpoint.c`、`ipa_modem.c`、`ipa_qmi.c`、`ipa_smp2p.c`。依次验收固件就绪、QMI 初始化、MAP 数据收发、MTU、SSR 后重建和挂起恢复。
- 旧 `/dev/ipa` 来自 `ipa_v3/ipa.c` 的字符设备与 `ipa3_ioctl`，用户态契约见 `include/uapi/linux/msm_ipa.h`。上游网络驱动不承诺这一接口。先用原生网络接口和软件转发验证数据面。若保留旧 ipacm 或硬件卸载服务，需按真实调用清单移植所需 ioctl、兼容结构、消息队列和资源生命周期，未支持的命令明确返回错误。同一 IPA 只能由一套驱动管理。

### 4. Adreno 640 与 /dev/kgsl-3d0

- 下游 `sm8150-gpu.dtsi:66`、`drivers/gpu/msm/{adreno.c,adreno_a6xx.c,adreno_a6xx_gmu.c,kgsl.c,kgsl_ioctl.c,kgsl_iommu.c}` 负责 GPU、GMU 和字符设备。ABI 见 `include/uapi/linux/msm_kgsl.h`。上游 [gpu@2c00000](https://github.com/torvalds/linux/blob/v6.12/arch/arm64/boot/dts/qcom/sm8150.dtsi#L2242) 已给出 `qcom,adreno-640.1`、SMMU、OPP、速度分档和 GMU 关联，默认禁用。
- 先启用匹配的 GPU/GMU，检查 GPUCC、电源域、固件与 zap-shader 保留区。沿 `drivers/gpu/drm/msm/adreno/{adreno_device.c,a6xx_gpu.c,a6xx_gmu.c}`、`msm_gem.c`、`msm_gem_submit.c` 验证 DRM 渲染节点、Mesa Freedreno、同步栅栏、挂起恢复和显示合成。
- 原厂 EGL/Vulkan 若要求 KGSL，必须选择改用匹配的 DRM 图形栈，或另行移植 KGSL 的内存映射、上下文、提交、时间戳、同步和电源管理。设备文件改名无法提供 ioctl 语义。不要让两套 GPU 驱动争用同一硬件。最终分别验证无界面路由负载、面板合成、图形压力和热稳定性。

## 全模块离线验证（2026-12-31）

使用 `rtx-kernel:4.14.84` 和 8 路并行完成构建。全模块配置 SHA-256 为 `104a3667091f87d03cf5a1aefe8e59c9f472f7a322e9f2d169b39d677c1018f8`。内核符号表含 `init_exfat_fs`、`nf_tables_module_init`。压缩帧解压后与 Image 逐字节一致，后接两段设备树。设备树编译仍报告原节点格式、中断属性等警告。

36 个签名模块共 2975 条符号版本记录全部核验通过。镜像回读比对了 29 个模块、两个索引、61 个初始化文件及基带启动脚本，`e2fsck -fn` 返回 0。未连接硬件，音频、无线、数据转发及挂载行为待实机验证。每次完整构建生成新的签名密钥，二进制哈希仅用于核对此次产物。

## 早期封装试验记录（未接入 CAF）

- 原 10 个补丁和全模块补丁均按零模糊度应用。用树内 Kconfig 工具复现冻结配置 SHA-256 `2cf257b70973590408bdac02361639c55e59f0ad9fdea2d62fc83af04c4f0902`，全模块配置为 `107c0309175e3a32cc0b1838942446c949dd75ae6c32057734627150dcb5026f`。
- 在 Mac 用 Clang 23 交叉编译改动文件、Zstd、部分 nftables、sockmap 和四个树内模块的源文件。用 LLD 分别对 eSOC 和 zcomp 相关对象做可重定位链接。此检查未执行完整 Kbuild、modpost 和最终 Image 链接。
- 用真实 vendor 副本及原厂模块做文件系统回写试验，移除两个 WiGig 文件，核对 30 个保留文件、索引、初始化脚本、元数据和文件系统，删除测试副本。原镜像前后哈希一致。该试验只验证封装层。另用合成 ELF 测试错误 CRC、缺件、名称、版本、签名尾标和依赖顺序。合成 ext4 的完整命令行试验中，缺少 wlan.ko 时拒绝发布，补齐测试数据后由 32 项输入得到 30 个文件并回读两份启动脚本。合成 ELF 不含可运行代码。
- 本次执行环境拒绝访问 Colima 的 Docker 套接字。未执行容器内完整编译，未取得上述 26 个模块的配套源码，未生成配套的新内核与 vendor，也没有实机测试。
