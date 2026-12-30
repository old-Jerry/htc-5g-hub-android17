# HTC RTX 单卡 Radio HAL 桥与启动电源修复

`rtx_radio_hal_14_bridge` 是一个 ARM64 HIDL 守护进程。它把 Android 9 原厂 `qcrild` 接到 LineageOS 24.0 的 HIDL 回退路径。源码改自 [LineageOS 1.4 legacy](https://github.com/LineageOS/android_hardware_lineage_interfaces/tree/lineage-24.0/radio/1.4/legacy) 和 [Config 1.1 wrapper](https://github.com/LineageOS/android_hardware_lineage_interfaces/tree/lineage-24.0/radio/config/1.1-wrapper)，遵循 Apache-2.0。合并后的入口和死亡监听见 [service.cpp](src/service.cpp)。

| 实例 | 原厂继续持有 | 桥通过管理器 1.2 的 `addWithChain` 注册 |
| --- | --- | --- |
| `IRadio/slot1` | 1.0、1.1、1.2 | 1.4、1.3、IBase |
| `IRadioConfig/default` | 1.0 | 1.1、IBase |

进程每秒尝试获取两个原厂 1.0 实例，确认 Radio 可转换为 1.2，两个死亡监听均成功后才注册。两个注册调用都检查传输状态和返回值。任一原厂对象死亡时直接 `_exit(1)`，由 init 重新拉起。桥的完整 HIDL 继承关系用于客户端转换，注册链则只含表中新增版本和 IBase，避免重启时旧实例指向桥自身。

[Radio.cpp](src/Radio.cpp) 使用已验证的 1.2 代理，转换数据配置和网络模式。响应与主动上报由 [RadioResponse.cpp](src/RadioResponse.cpp)、[RadioIndication.cpp](src/RadioIndication.cpp) 和 [Helpers.cpp](src/Helpers.cpp) 适配。原厂无法表达的请求（包括 1.4 紧急拨号、1.3 调制解调器开关）会收到相应的 `REQUEST_NOT_SUPPORTED` 回调。不能依赖该测试版本进行紧急呼叫。

[RadioConfig.cpp](src/RadioConfig.cpp) 直接转发标准 Android 1.0 卡槽请求与回调，单卡能力按一个逻辑 modem、一个活动数据连接报告。首选数据 modem 只接受 ID 0，复用启动时捕获的 Radio 句柄调用 `setDataAllowed(-1, true)`。沿用上游的单向提交语义，Config 成功回复只确认事务提交，数据会话须另行验收。

## 编译和生成测试镜像

从本工作树根目录执行。私有环境提供 `INPUT`、`OUT`、NDK r30 和含 `debugfs`、`lz4` 的 PATH。脚本从 `$INPUT/hidl_gen_radio/{include,src}`、`$INPUT/aosp_min` 和 `$INPUT/gsi_system_lib64/lib64` 读取输入。构建使用 API 35 ARM64 PIE、平台 libc++ 的 `std::__1` 命名空间。Radio 1.2 至 1.4 和 Config 1.0、1.1 共 20 个生成单元直接链接进程序，排除 `SapAll.cpp`。生成的 HIDL 头文件与平台库均留在私有目录。

```bash
source ../../rtx-private/env.sh
bash radio-bridge/build_bridge.sh
python3 scripts/test_offline.py
args=(--gsi "$INPUT/system.img" --vendor "$INPUT/vendor.img"
      --bridge "$OUT/rtx_audio_hal_5_bridge" --radio-bridge "$OUT/rtx_radio_hal_14_bridge")
python3 scripts/build_boot_img.py "${args[@]}" --check-overlays
python3 scripts/build_boot_img.py "${args[@]}" --boot-template "$INPUT/boot-template.img" \
  --kernel "$OUT/kernel/Image" --busybox "$INPUT/busybox" --output "$OUT/boot_a_radio14_lpm.img"
```

目标镜像必须是新文件。省略 `--radio-bridge` 时保留原音频桥构建流程，不加入 Radio 服务、二进制和 HIDL 声明。传入时，检查模式与打包模式都验证 ELF 架构、入口、段范围、解释器和两个接口标志。构建阶段的 [verify_elf.py](verify_elf.py) 用 `llvm-readelf -d` 与 `--dyn-syms --wide` 核对直接依赖和符号版本。运行时 APEX 的绝对链接按同一份 `system.img` 中的 `com.android.runtime.apex` 解析。

## GSI 核验与启动条件

- 实测 `system/framework/telephony-common.jar` 的 SHA-256 为 `be22cc7bc90033975edfac2c2b09f275406e24d34caec1971e5362812d24ba8a`。SDK 37 的 `dexdump -d` 显示，`ServiceManager.isDeclared` 与 `waitForDeclaredService` 用于 AIDL。HIDL 分支在代理为空且版本条件满足时按 1.6、1.5、1.4 尝试。DEX 偏移 `0x12f7ea` 和 `0x12f7f6` 确认槽号 0 对应 `slot1`，`0x12bfdc`、`0x12d620` 调用 `V1_4.IRadio.getService(name, true)`。Config 在 `0x13bf64`、`0x13bfba` 先后调用 1.3、1.1 的 `getService(true)`。
- HIDL 客户端仍依赖传输类型查询。随输入提供的 `system/libhidl/transport/ServiceManagement.cpp` 在查找实例前调用 `getTransport`。原 GSI 的 `/system/etc/vintf/manifest.xml` 没有 Radio。仅在选择桥时向框架清单加入 `@1.4::IRadio/slot1` 和 `@1.1::IRadioConfig/default` 两条 hwbinder 声明。原厂 `/vendor/etc/vintf/manifest.xml` 保持 1.2 和 1.0。旧的七项 AIDL 探针片段仅供离线审计，不注入。
- Telstra 设备清单的目标级别为 3。GSI 的 `compatibility_matrix.device.xml` 没有 Radio 条目，分级矩阵 6 和 7 分别列出 IRadio 1.6 和 1.5–6，均列出 Config 1.1 和 1.3。8 及后续矩阵使用 AIDL Radio。框架兼容性矩阵约束设备侧 HAL，本桥在框架侧发布，不改矩阵、不提高设备目标级别。此次只核对了声明和调用路径，未做全机 VTS 或完整 VINTF 兼容性认证。
- Android init 的 `init.rc` 启动 `hwservicemanager` 并执行 `class_start hal`。桥由 `radio:radio` 执行，使用显式 `seclabel u:r:hal_radio_default:s0`。GSI 的 `plat_hwservice_contexts` 把两个接口都标为 `hal_telephony_hwservice`。`plat_sepolicy.cil` 允许 init 设置执行上下文，允许 `hal_telephony_server` 添加及查找该服务、添加 IBase、同组 Binder 调用。Telstra 的 `vendor_sepolicy.cil` 定义 `hal_radio_default` 和 `rild`，两者均在该组，且允许 `init_28_0` 转入前者。GSI 的 `mapping/28.0.cil` 将此属性映射到 init。
- **执行域限制**。原厂自动转换的入口标签是 `hal_radio_default_exec`。本桥从 tmpfs 的 `/system/lib64/hwasan/rtx_radio_hal_14_bridge` 运行，显式域标签并不会赋予 tmpfs 文件入口权限。参考设备记录为 Permissive。Enforcing 下的文件标签与执行权限、Sprint 设备上的实际域和 Binder 访问均须实机核验。本工程不在启动时改变 SELinux 模式。

## 实机与原厂证据

- `FA0611N00319` 的 2026-12-31 只读体检来自 Sprint `1.30.651.6`，GSI 为 LineageOS 24.0 / Android 17。体检记录显示 `qcrild` 运行中，`iccid_0` 已生成，框架各 Radio proxy 仍报 `-1.-1`，`mPhoneIdToSlotId=[-1]`。这说明故障位于框架到 HAL 的接入和卡槽枚举链路，实际 LTE 注册、数据会话与语音还需要单独验收。原始记录为项目目录下的 `实机Android17测试机FA0611N00319只读全量体检-20261231.txt`。
- `rtx-private/input/vendor.img` 来自 Telstra `1.30.841.3`，与实机报告分开核对。只读 `debugfs` 与 ELF 检查确认 `qcrild` 为 AArch64，`libril-qc-hal-qmi.so` 依赖 Radio HIDL 1.0、1.1、1.2 和 RadioConfig 1.0，导出了 `RadioConfigImpl::getSimSlotsStatus(int)`，并引用 1.2 的 response/indication `castFrom`。Telstra 库的 SHA-256 为 `9d5df778c65a2c45e013e9effc2ae622dfc2a0c8c72af2f9131b3df77ca3da3d`。
- LineageOS 24.0 的 `RIL.java` 从 `servicemanager` 查分拆的 AIDL HAL，保留的 HIDL Radio 回退到 1.4 为止。`RadioConfig.java` 的 HIDL 回退到 1.1 为止。老 vendor 的 `IRadio/slot1` 和 `IRadioConfig/default` 仍在独立的 `hwservicemanager`，改属性无法改变这两个接口版本。[RIL.java](https://github.com/LineageOS/android_frameworks_opt_telephony/blob/lineage-24.0/src/java/com/android/internal/telephony/RIL.java) · [RadioConfig.java](https://github.com/LineageOS/android_frameworks_opt_telephony/blob/lineage-24.0/src/java/com/android/internal/telephony/RadioConfig.java)

## 电源和 ADB

**LPM。** boot 模板带 `lpm_levels.sleep_disabled=1`。Telstra 的 `init.qcom.post_boot.sh` 按 `ro.board.platform` 选择分支，`msmnile` 在第 3875 行进入，第 3910 行设置 background cpuset，第 4052 行写 `0` 解锁 LPM。第 4182–4184 行属 `msm8998/apq8098_latv` 分支。实机的 `Y` 和 `0-1` 说明预期值未生效，报告缺少当次 `vendor.qcom-post-boot` 的启动与写入日志，无法区分服务未执行、写入被拒或后续覆盖。overlay 现在由 init 在 `sys.boot_completed=1` 时直接写两个 cpuset 为 `0-3` 并写 `sleep_disabled=N`，这条路径独立于厂商脚本。LPM 解锁之后，深睡驻留时间还要结合 cpuidle 计数与 SDX50M 的 MHI 唤醒验证。

**WiGig。** 原厂 `init.qcom.rc` 在 `early-init` 装载 `msm_11ad_proxy`，并因 `ro.boot.wigigsupport=1` 尝试启动 WiGig 用户服务。代理探测时为枚举而上电，注册 SSR 后经 `msm_11ad_suspend_power_off()` 挂起 WiGig PCIe，再由 `msm_11ad_turn_device_power_off()` 拉低控制 GPIO 并停用时钟和稳压器。HTC 内核的 `subsys_register()` 以前让 `kzalloc` 得到的 0 被解释为 `OFFLINING`。因此代理首次注册、功能驱动未启动时，单看 `OFFLINING` 无法判定供电状态。补丁在注册 sysfs 前把初态设为 `OFFLINE`。boot header 的 `module_blacklist=wil6210` 阻止功能驱动再次通过 `msm_11ad_modinit()` 获取 SSR 引用和上电，保留代理的探测关电顺序。验收时按 `name=WIGIG` 找状态节点，并核对探测日志、PCIe 挂起结果和电源状态。[SSR 补丁](../kernel/0011-subsys-initial-offline.patch)

**ADB。** 可向 boot 构建传 `--adb-pubkey-file /path/to/adbkey.pub`，或设置 `RTX_ADB_PUBKEY_FILE`。构建校验单个 Android 格式公钥，镜像只包含去掉备注的公钥。init 在 `post-fs-data` 预置到 `/data/misc/adb/adb_keys`，以原子替换保留原授权，同一公钥重复启动只登记一次，随后由 init 恢复 SELinux 标签。使用该选项的镜像设置 `ro.adb.secure=1`，预置主机凭匹配的私钥通过现有 ADB 认证。公钥授权写在 `/data`，更换镜像后仍可能保留，撤销时使用系统的 USB 调试授权管理。[adbd 读取公钥的实现](https://github.com/LineageOS/android_frameworks_native/blob/lineage-24.0/libs/adbd_auth/adbd_auth.cpp) · [adbd 认证开关](https://github.com/LineageOS/android_packages_modules_adb/blob/lineage-24.0/daemon/main.cpp)

## 附录：早期 AIDL 探针与两套 Binder 的契约

本节保留先前的接口研究。当前守护进程的两端均使用 HIDL。

查询侧应使用平台 `libbinder_ndk` 的 Stable AIDL 支持，HIDL 侧优先由 `hidl-gen` 生成代理及回调。前者在 `/dev/binder` 使用 Binder 请求头、UTF-16 接口令牌和 Strong Binder callback 引用。AIDL v3 的普通请求和回调均为 oneway。`getInterfaceVersion` 与 `getInterfaceHash` 同步，事务号分别为 `0xFFFFFF` 和 `0xFFFFFE`，回复先读 Binder 状态再读值。Typed parcelable 先写存在标志，内部写包含长度字段自身的字节长度，再依声明顺序写字段。类型数组写元素个数，每个元素走 typed object 编码。[Binder Parcel](https://github.com/LineageOS/android_frameworks_native/blob/lineage-24.0/libs/binder/Parcel.cpp) · [冻结的 Radio AIDL](https://github.com/LineageOS/android_hardware_interfaces/tree/lineage-24.0/radio/aidl/aidl_api)

HIDL 在 `/dev/hwbinder` 使用以 NUL 结尾的 C 字符串接口令牌。方法的令牌取其**声明版本**，即使代理取的是 `@1.2::IRadio`。事务号从 1 开始，继承版本接续父接口的用户方法编号。旧侧两个 `setResponseFunctions` 都是同步调用，需要两枚 HwBinder 引用和 HIDL 状态回复。复合值以 HwBinder buffer object 传递，字符串与向量再用带父对象句柄和偏移的 embedded buffer。桥接时应重新编码，AIDL 回调引用和 HIDL buffer 都比普通字节流多出 Binder 对象元数据。[HIDL 编号](https://github.com/LineageOS/android_system_tools_hidl/blob/lineage-18.1/Interface.cpp) · [HIDL 代理生成](https://github.com/LineageOS/android_system_tools_hidl/blob/lineage-18.1/generateCpp.cpp) · [HwBinder Parcel](https://github.com/LineageOS/android_system_libhwbinder/blob/lineage-19.1/Parcel.cpp)

| 功能 | AIDL v3 请求 / 回调号 | 旧 HIDL 请求 / 回调号 |
| --- | --- | --- |
| Config 注册回调 | `setResponseFunctions 7` | `IRadioConfig@1.0 1`，同步 |
| Config 卡槽 | `getSimSlotsStatus 4 / 4`，变化通知 `1` | `IRadioConfig@1.0 2 / 1`，变化通知 `1` |
| Modem 电源 | `setRadioPower 16 / 16` | `IRadio@1.0 24 / 23` |
| SIM 卡状态 | `getIccCardStatus 9 / 10` | `IRadio@1.0 2`，1.0 回调 `1` 或 1.2 回调 `137` |
| Network 数据注册 | `getDataRegistrationState 7 / 8` | `IRadio@1.0 22`，1.0 回调 `21` 或 1.2 回调 `143` |
| Data 建链 | `setupDataCall 13 / 12` | `setupDataCall_1_2 141` / `IRadioResponse@1.0 27` |
| Voice 通话列表 | `getCurrentCalls 12 / 13` | `IRadio@1.0 10`，1.0 回调 `9` 或 1.2 回调 `140` |
| Messaging GSM 短信 | `sendSms 14 / 15` | `IRadio@1.0 26 / 25` |

### 卡槽响应的布局与转换

- HIDL `getSimSlotsStatus(serial)` 的令牌为 `android.hardware.radio.config@1.0::IRadioConfig`，然后是有符号 32 位 serial。回调使用 `IRadioConfigResponse` 的令牌，先传 12 字节 `RadioResponseInfo` 缓冲区，字段 `type, serial, error` 位于 `0, 4, 8`，再传 16 字节 `hidl_vec` 头和元素缓冲区。每个 ARM64 `SimSlotStatus` 元素占 48 字节。`cardState, slotState, atr, logicalSlotId, iccid` 的偏移是 `0, 4, 8, 24, 32`。`atr` 和 `iccid` 各有一个 16 字节 `hidl_string` 头，字符数据为带 NUL 的嵌入缓冲区。[HIDL Config 1.0 类型](https://github.com/LineageOS/android_hardware_interfaces/blob/lineage-24.0/radio/config/1.0/types.hal) · [HIDL 容器布局](https://github.com/LineageOS/android_system_libhidl/blob/lineage-22.2/base/include/hidl/HidlSupport.h)
- AIDL 回调的令牌为 `android.hardware.radio.config.IRadioConfigResponse`。回复体顺序为 typed `RadioResponseInfo(type, serial, error)`，再写 typed `SimSlotStatus[]`。成功响应中 `RadioResponseInfo` 的长度值为 16。每个 `SimSlotStatus` 依次编码 `cardState, atr, eid, portInfo[], supportedMepMode`。旧 `iccid` 移入单端口的 `SimPortInfo(iccId, logicalSlotId, portActive)`，`ACTIVE` 映射为端口启用，未知逻辑槽使用 `-1`。对 RTX 的物理 UICC，使用空 EID 与 `NONE`，实体槽索引取外层数组位置。[AIDL Config v3](https://github.com/LineageOS/android_hardware_interfaces/tree/lineage-24.0/radio/aidl/aidl_api/android.hardware.radio.config/3/android/hardware/radio/config)
- SIM 的 1.2 回调还带 `physicalSlotId, atr, iccid`。AIDL `CardStatus` 将这些投影到 `slotMap.physicalSlotId`、`atr`、`iccid`，实体卡端口取 0。`CardStatus` 仍须传应用、PIN 和订阅索引。Config 的卡槽状态和 SIM 的应用状态各有独立回调。[HIDL Radio 1.2 类型](https://github.com/LineageOS/android_hardware_interfaces/blob/lineage-24.0/radio/1.2/types.hal) · [AIDL SIM v3](https://github.com/LineageOS/android_hardware_interfaces/tree/lineage-24.0/radio/aidl/aidl_api/android.hardware.radio.sim/3/android/hardware/radio/sim)

### 单卡启动属性

boot 当前注入单卡默认值 `persist.radio.multisim.config=ssss`、`ril.subscription.types=NV,RUIM` 和 LTE/GSM/WCDMA 模式 `ro.telephony.default_network=9`。AOSP 的 `22` 也是 LTE 模式，`24` 才是 NR/LTE。已保存的 persistent 属性和每卡网络偏好须在实机回读。[RILConstants.java](https://github.com/LineageOS/android_frameworks_base/blob/lineage-24.0/telephony/java/com/android/internal/telephony/RILConstants.java)

## 复核与结果

本轮使用 NDK 30.0.16248370 编译，并在真实 GSI 和 vendor 输入上分别验证两种开关状态。8 个直接依赖均可在 GSI 解析，914 个动态导入全部匹配，未发现 `__ndk1`。回读 boot v1 的摘要、内核、467,730 字节的双 DTB、ramdisk 中两个桥的字节及 0755 权限、init 服务、LPM 写入和框架清单均通过。该镜像复用已有 `kernel/Image`，未重新编译内核。

以下为原有探针与电源研究的复核方法。

从仓库根运行以下命令。`INTERFACES` 指向 LineageOS 24.0 的 `hardware/interfaces` 源码目录，`--aidl` 使用 SDK 37 Build-Tools 的编译器。

```sh
python3 scripts/test_offline.py
python3 radio-bridge/audit_wire.py "$INTERFACES" \
  --aidl "$ANDROID_HOME/build-tools/37.0.0/aidl" > /tmp/rtx-radio-wire.json
BRIDGE_OUT=/tmp/rtx-radio-probe sh radio-bridge/build_probe.sh
```

- 离线套件还覆盖 Radio 的可选注入、异常 ELF、注册链、服务重启配置、暂存权限和清单冲突。覆盖 boot v1 命令行、已有 blacklist 的合并、LPM/cpuset 的触发位置、ADB 输入与原子登记、Radio 属性、AIDL/HIDL 编号逻辑以及 VINTF 与探针的服务名一致性。Telstra boot 模板回读通过，命令行 367 字节，双 DTB 尾 467,730 字节。
- 从冻结 IDL 导出了 21 个 AIDL 接口的 436 个方法和 6 个 HIDL 接口的 344 个方法。SDK 37 AIDL 编译器交叉核对了 436 个事务号、oneway 标志、21 对元事务号和三个卡槽响应 parcelable 的字段写入顺序。HIDL 编号规则来自 `hidl-gen`，vendor ELF 覆盖接口依赖和回调版本，实机 Binder 抓包仍待核验。
- NDK r30 `30.0.16248370` 产物通过 ELF64 AArch64 PIE 检查。探针通过 `checkService` 查询现有服务并读取版本与哈希，运行时需要能访问 Radio 服务的 Android 执行域。它不接管 `qcrild` 回调。
- HTCdev 本地源码上，11 个补丁按序零 fuzz 应用通过。原 kernel 输出的配置确认 SSR 内建，代理和 `wil6210` 为模块。模板首个 DTB 的 WiGig `qcom,pcie-parent` 指向 PCI domain 0，Sprint 体检中的 SDX50M MHI 设备位于 domain 1。当前执行环境无法访问 Docker socket，所以这轮的内核验证到补丁应用为止。
- USB 枚举看到 `FA0611N00319`，当时的 ADB 检查受限。此次已核对 GSI 中的 framework JAR，设备上的 `sleep_disabled=N`、WiGig 电源、ADB 认证和 Radio 会话均待实机验收。

实机只读核验可以从以下字段开始。`OFFLINE` 要与 WiGig PCIe 挂起和电源证据对应。重复采样 cpuidle 的 `time` 与 `usage` 可核对 LPM 是否实际进入深层状态。

```sh
adb -s FA0611N00319 shell '
  getprop sys.boot_completed
  getprop init.svc.vendor.qcom-post-boot
  cat /sys/module/lpm_levels/parameters/sleep_disabled
  cat /dev/cpuset/background/cpus /dev/cpuset/system-background/cpus
  for d in /sys/bus/msm_subsys/devices/subsys*; do
    [ "$(cat "$d/name")" = WIGIG ] && cat "$d/state"
  done
  grep -E "^(msm_11ad_proxy|wil6210) " /proc/modules
  getprop ro.adb.secure
  getprop init.svc.rtx_radio_hal_14_bridge
  ps -AZ | grep -E "qcrild|rtx_radio"
  lshal | grep -E "android.hardware.radio(@|[.]config@)"
  logcat -b all -d -s rtx_radio_hal_14_bridge
  dumpsys phone | grep -E "mPhoneIdToSlotId|mHalVersion"
'
```

核对各版本的服务进程。原厂 1.0 至 1.2 和 Config 1.0 应继续归属 qcrild，新增版本归属同一个桥进程。还需观察原厂服务重启后桥的 PID 变化、卡槽映射、SIM 状态、网络注册与真实数据连接。
