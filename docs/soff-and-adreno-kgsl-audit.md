# 2Q6U 安全边界与 Adreno 640 用户态兼容性审计

**结论。** 这份 HTCdev 4.14.83 包没有题述的两个驱动文件 `drivers/soc/qcom/scm-htc.c` 和 `drivers/soc/qcom/pil-q6v5-mss.c`。能够核实的是 Qualcomm 通用 PIL 调用链。当前材料不能证明存在可用的运行时 Temp S-OFF，也不能据此证明所有固件版本均不存在。Telstra 的 64 位 GLES 文件标识为 **V@374.0**。在所给材料中，**已证实可安全直接替换的 OnePlus 7T / Pixel 4 文件为 0 个**。

[输入散列及六组树的交叉核对](../mainline-6.12/PORTING_GUIDE_CN.md) 适用于本报告。源包 Makefile 为 4.14.83，目录名标记 gd2779062ad3c。没有证明测试机当前内核与这个发布包逐字节一致。通过 debugfs 只读访问 vendor，未挂载为可写，未修改分区、固件、供应商库或设备状态。

## 1. 可以核实的信任边界

| 对象 | 直接证据 | 结论范围 |
|---|---|---|
| HTC 专用接口 | 对源码包 68946 个归档条目核对文件名，另对 C、头文件、汇编 .S、DTS/DTSI、Kconfig、Makefile 与 defconfig 检索 scm_htc、htc_scm、htc_security、htc_tamper、htc_wp、htc_write_protect 前缀，未匹配 | 缺少专用实现，不能给它归属防篡改、写保护或设备状态控制能力。不能从通用 SCM 函数推导出 HTC 私有命令 |
| 供应商和测试机 | vendor 是 Android 9 的 rtx_00841。测试机备份有 boot、dtbo、vbmeta、persist 等，随附清单没有独立 tz 或完整 modem 镜像 | 备份可验证板级描述，不足以确认安全固件版本及内部策略。没有把用户数据或校准分区当作安全固件 |
| 通用加载器 | `drivers/soc/qcom/peripheral-loader.c:1211` 的 pil_boot 调用 init_image、mem_setup、auth_and_reset，分别见 1283、1291、1356 行 | 普通世界负责申请资源、组织镜像、传入元数据并检查返回值 |
| 可信加载路径 | `drivers/soc/qcom/subsys-pil-tz.c:617–730,818–821,931` 的可信操作表和启动调用，通用传输在 `drivers/soc/qcom/scm.c` | 客户端把认证与启动请求交给安全侧。Linux 源码无法确定具体校验在 EL3 监控器、其他安全执行环境还是专用硬件内部完成 |
| 内置基带 | 合成树 `/soc/qcom,mss@4080000` 的匹配名是 `qcom,pil-tz-generic`，固件名 modem | 在此包应追踪通用 PIL。外置 SDX50M 的 PCIe/MHI 路径单列，不能合并为一个驱动 |
| GPU | `sm8150-gpu.dtsi` 的 pil_gpu 使用同类匹配名，固件名 a640_zap。`adreno-gpulist.h:403–440` 与 `adreno_a6xx.c:979` 通过 zap_name 请求子系统 | 设备树的 PAS 外设编号、子系统枚举序号与 SMC 命令是三种不同的编号。看到子系统在线只能说明那次加载成功 |

Android 文件系统验证、普通世界的块设备写保护、HTC 厂商状态、PIL 对外设镜像的认证和 Android 密钥服务各有自己的判断条件。任何一项的状态都无法单独推导其余各项。这里未对安全固件做绕过性逆向，也不提供临时解除保护的命令或路径。

### GPU 固件实物核对

vendor 的 `/firmware` 对应设备的 `/vendor/firmware`。用 ELF 程序头核对原件，三个段对应文件偏移 0、0x1000、0x3000，长度分别为 148、6712、1968 字节。逐段比较与 b00、b01、b02 全部相同。b00 和 b01 顺序拼接也与 6860 字节的 mdt 相同。这是封装一致性检查，不能替代设备认证。GMU、SQE 在 KGSL 列表中走各自的固件名称，不能由 ZAP 路径断言二者采用相同签名流程。

| 原件，全部保持不变 | 字节 | SHA-256 |
|---|---:|---|
| `a630_sqe.fw` | 31880 | `7ad4c270623cc3865b208eeb10be56bca0da5af496207e78dc2e274766e75818` |
| `a640_gmu.bin` | 37680 | `3ff0c02708bbe78641db887fa62f3a7f9337934d0c2ce0b961ef7c43172591d2` |
| `a640_zap.b00` | 148 | `c9e39868fb6edcc30fc3574657f10dd1dfe22c9cd79e53de213a69703582091f` |
| `a640_zap.b01` | 6712 | `6690a2cbe29cf4efb85aff454f228819e45502bcd399aa25ffd1a9cc22a0beb0` |
| `a640_zap.b02` | 1968 | `e24a4f483b71ea19715910f01e1abf94280756df731cad05df48fd7714e34198` |
| `a640_zap.elf` | 14256 | `2a0f406ac3cc37d128c1d2fb779f2e48375f2c77908a63f4c657264d63e06b40` |
| `a640_zap.mdt` | 6860 | `ffc05d31995ebd7141e049ef40591f06bcc705a13bcd288b1509c7d34d6878b0` |

vendor 的 `/etc/vintf/manifest.xml` 实际声明 android.hardware.keymaster 4.0、android.hardware.gatekeeper 1.0，传输均为 hwbinder。镜像另有 qseecomd 与 qseecomd_static。保留这些服务、依赖、可信应用、设备配置及原有固件。升级图形库不需要替换它们。

## 2. KGSL 的真实 ABI

- `include/uapi/linux/msm_kgsl.h:7–15,454` 定义 **KGSL_VERSION_MAJOR = 3、KGSL_VERSION_MINOR = 14、KGSL_IOC_TYPE = 0x09**。头部注释说明版本号已冻结。驱动 `drivers/gpu/msm/kgsl.c:1427–1428` 返回这两个宏。它们不能表达补丁集合，更不能与 V@502、V@615 作版本大小比较。
- `arch/arm64/configs/vendor/sm8150-perf_defconfig` 启用 CONFIG_QCOM_KGSL、CONFIG_COMPAT、CONFIG_ION。下游 ABI 还包含属性编号、结构体内部字段、内存标志、mmap、事件、时间戳和同步语义。实际运行内核的配置及补丁仍需另验。
- 55 个 UAPI 宏。原生表为 `kgsl_ioctl.c` 37 项加 `adreno_ioctl.c` 5 项，兼容表为 `kgsl_compat.c` 36 项加 `adreno_compat.c` 4 项。通用表先按命令序号分派，未识别时再进设备表。复制长度取双方尺寸的较小值并检查方向，不能仅凭完整编码不同断言不兼容，也不能只按低八位断言可用。
- 下表编码通过 Clang 对同一 UAPI 分别按 `aarch64-linux-android` 与 `armv7a-linux-androideabi` 编译常量取得，使用包内 asm-generic ioctl 定义、标准整数和 size_t 类型，去除内核专用 __user 注记。ARM32 栏是用户头文件编码。兼容处理函数按驱动的独立表核对，未对所有内部字段做运行时覆盖。表中破折号表示无该名称的直接登记。旧宏可能共用序号，例如 CFF_USER_EVENT 与 TIMESTAMP_EVENT_OLD 在 ARM64 上连完整编码都相同。

<details>
<summary>全部 55 个 IOCTL_KGSL_* 宏、十六进制请求值及处理函数</summary>

| 宏后缀 | ARM64 | ARM32 | 原生分派 | 兼容分派 |
|---|---|---|---|---|
| `DEVICE_GETPROPERTY` | `c0180902` | `c00c0902` | kgsl_ioctl_device_getproperty | kgsl_ioctl_device_getproperty_compat |
| `DEVICE_WAITTIMESTAMP` | `40080906` | `40080906` | — | — |
| `DEVICE_WAITTIMESTAMP_CTXTID` | `400c0907` | `400c0907` | kgsl_ioctl_device_waittimestamp_ctxtid | kgsl_ioctl_device_waittimestamp_ctxtid |
| `RINGBUFFER_ISSUEIBCMDS` | `c0200910` | `c0140910` | kgsl_ioctl_rb_issueibcmds | kgsl_ioctl_rb_issueibcmds_compat |
| `CMDSTREAM_READTIMESTAMP_OLD` | `80080911` | `80080911` | — | — |
| `CMDSTREAM_READTIMESTAMP` | `c0080911` | `c0080911` | — | — |
| `CMDSTREAM_FREEMEMONTIMESTAMP` | `40100912` | `400c0912` | — | — |
| `CMDSTREAM_FREEMEMONTIMESTAMP_OLD` | `80100912` | `800c0912` | — | — |
| `DRAWCTXT_CREATE` | `c0080913` | `c0080913` | kgsl_ioctl_drawctxt_create | kgsl_ioctl_drawctxt_create |
| `DRAWCTXT_DESTROY` | `40040914` | `40040914` | kgsl_ioctl_drawctxt_destroy | kgsl_ioctl_drawctxt_destroy |
| `MAP_USER_MEM` | `c0300915` | `c01c0915` | kgsl_ioctl_map_user_mem | kgsl_ioctl_map_user_mem_compat |
| `CMDSTREAM_READTIMESTAMP_CTXTID` | `c00c0916` | `c00c0916` | kgsl_ioctl_cmdstream_readtimestamp_ctxtid | kgsl_ioctl_cmdstream_readtimestamp_ctxtid |
| `CMDSTREAM_FREEMEMONTIMESTAMP_CTXTID` | `40180917` | `40100917` | kgsl_ioctl_cmdstream_freememontimestamp_ctxtid | kgsl_ioctl_cmdstream_freememontimestamp_ctxtid_compat |
| `SHAREDMEM_FROM_PMEM` | `c0180920` | `c0100920` | kgsl_ioctl_map_user_mem | — |
| `SHAREDMEM_FREE` | `40080921` | `40040921` | kgsl_ioctl_sharedmem_free | kgsl_ioctl_sharedmem_free_compat |
| `CFF_USER_EVENT` | `40200931` | `40200931` | — | — |
| `DRAWCTXT_BIND_GMEM_SHADOW` | `40480922` | `403c0922` | — | — |
| `SHAREDMEM_FROM_VMALLOC` | `c0100923` | `c00c0923` | — | — |
| `SHAREDMEM_FLUSH_CACHE` | `40080924` | `40040924` | kgsl_ioctl_sharedmem_flush_cache | kgsl_ioctl_sharedmem_flush_cache_compat |
| `DRAWCTXT_SET_BIN_BASE_OFFSET` | `40080925` | `40080925` | — | — |
| `CMDWINDOW_WRITE` | `400c092e` | `400c092e` | — | — |
| `GPUMEM_ALLOC` | `c018092f` | `c00c092f` | kgsl_ioctl_gpumem_alloc | kgsl_ioctl_gpumem_alloc_compat |
| `CFF_SYNCMEM` | `40180930` | `40100930` | — | — |
| `TIMESTAMP_EVENT_OLD` | `40200931` | `40140931` | — | — |
| `SETPROPERTY` | `40180932` | `400c0932` | kgsl_ioctl_device_setproperty | kgsl_ioctl_device_setproperty_compat |
| `TIMESTAMP_EVENT` | `c0200933` | `c0140933` | kgsl_ioctl_timestamp_event | kgsl_ioctl_timestamp_event_compat |
| `GPUMEM_ALLOC_ID` | `c0300934` | `c01c0934` | kgsl_ioctl_gpumem_alloc_id | kgsl_ioctl_gpumem_alloc_id_compat |
| `GPUMEM_FREE_ID` | `c0080935` | `c0080935` | kgsl_ioctl_gpumem_free_id | kgsl_ioctl_gpumem_free_id |
| `GPUMEM_GET_INFO` | `c0480936` | `c0280936` | kgsl_ioctl_gpumem_get_info | kgsl_ioctl_gpumem_get_info_compat |
| `GPUMEM_SYNC_CACHE` | `40200937` | `40140937` | kgsl_ioctl_gpumem_sync_cache | kgsl_ioctl_gpumem_sync_cache_compat |
| `PERFCOUNTER_GET` | `c0140938` | `c0140938` | adreno_ioctl_perfcounter_get | adreno_ioctl_perfcounter_get |
| `PERFCOUNTER_PUT` | `40100939` | `40100939` | adreno_ioctl_perfcounter_put | adreno_ioctl_perfcounter_put |
| `PERFCOUNTER_QUERY` | `c020093a` | `c018093a` | adreno_ioctl_perfcounter_query | adreno_ioctl_perfcounter_query_compat |
| `PERFCOUNTER_READ` | `c018093b` | `c010093b` | adreno_ioctl_perfcounter_read | adreno_ioctl_perfcounter_read_compat |
| `GPUMEM_SYNC_CACHE_BULK` | `c018093c` | `c014093c` | kgsl_ioctl_gpumem_sync_cache_bulk | kgsl_ioctl_gpumem_sync_cache_bulk_compat |
| `SUBMIT_COMMANDS` | `c038093d` | `c02c093d` | kgsl_ioctl_submit_commands | kgsl_ioctl_submit_commands_compat |
| `SYNCSOURCE_CREATE` | `c0100940` | `c0100940` | kgsl_ioctl_syncsource_create | kgsl_ioctl_syncsource_create |
| `SYNCSOURCE_DESTROY` | `c0100941` | `c0100941` | kgsl_ioctl_syncsource_destroy | kgsl_ioctl_syncsource_destroy |
| `SYNCSOURCE_CREATE_FENCE` | `c0180942` | `c0180942` | kgsl_ioctl_syncsource_create_fence | kgsl_ioctl_syncsource_create_fence |
| `SYNCSOURCE_SIGNAL_FENCE` | `c0180943` | `c0180943` | kgsl_ioctl_syncsource_signal_fence | kgsl_ioctl_syncsource_signal_fence |
| `CFF_SYNC_GPUOBJ` | `40180944` | `40180944` | — | — |
| `GPUOBJ_ALLOC` | `c0300945` | `c0300945` | kgsl_ioctl_gpuobj_alloc | kgsl_ioctl_gpuobj_alloc |
| `GPUOBJ_FREE` | `40200946` | `40200946` | kgsl_ioctl_gpuobj_free | kgsl_ioctl_gpuobj_free |
| `GPUOBJ_INFO` | `c0300947` | `c0300947` | kgsl_ioctl_gpuobj_info | kgsl_ioctl_gpuobj_info |
| `GPUOBJ_IMPORT` | `c0200948` | `c0200948` | kgsl_ioctl_gpuobj_import | kgsl_ioctl_gpuobj_import |
| `GPUOBJ_SYNC` | `40100949` | `40100949` | kgsl_ioctl_gpuobj_sync | kgsl_ioctl_gpuobj_sync |
| `GPU_COMMAND` | `c040094a` | `c040094a` | kgsl_ioctl_gpu_command | kgsl_ioctl_gpu_command |
| `PREEMPTIONCOUNTER_QUERY` | `c018094b` | `c018094b` | adreno_ioctl_preemption_counters_query | — |
| `GPUOBJ_SET_INFO` | `4020094c` | `4020094c` | kgsl_ioctl_gpuobj_set_info | kgsl_ioctl_gpuobj_set_info |
| `SPARSE_PHYS_ALLOC` | `c0200950` | `c0200950` | kgsl_ioctl_sparse_phys_alloc | kgsl_ioctl_sparse_phys_alloc |
| `SPARSE_PHYS_FREE` | `40040951` | `40040951` | kgsl_ioctl_sparse_phys_free | kgsl_ioctl_sparse_phys_free |
| `SPARSE_VIRT_ALLOC` | `c0280952` | `c0280952` | kgsl_ioctl_sparse_virt_alloc | kgsl_ioctl_sparse_virt_alloc |
| `SPARSE_VIRT_FREE` | `40040953` | `40040953` | kgsl_ioctl_sparse_virt_free | kgsl_ioctl_sparse_virt_free |
| `SPARSE_BIND` | `40180954` | `40180954` | kgsl_ioctl_sparse_bind | kgsl_ioctl_sparse_bind |
| `GPU_SPARSE_COMMAND` | `c0380955` | `c0380955` | kgsl_ioctl_gpu_sparse_command | kgsl_ioctl_gpu_sparse_command |

</details>

可复核的最小办法是让同一编译单元包含导出的 `linux/msm_kgsl.h`，对每个宏生成形如 `const unsigned int v_GETPROPERTY = IOCTL_KGSL_DEVICE_GETPROPERTY;` 的定义，以两种目标分别输出 LLVM IR。将每个 i32 常量按无符号 32 位格式化。再分别核对 KGSL_IOCTL_FUNC、adreno_ioctl_funcs 和 adreno_compat_ioctl_funcs。示例 GETPROPERTY 的结构体为 24 / 12 字节，GPU_COMMAND 均为 64 字节。

## 3. Telstra 图形库与替换判定

只读提取自 `/vendor/lib64/egl/libGLESv2_adreno.so` 的完整版本串为 `V@374.0 (GIT@026fa27, I3763001aef) (Date:03/13/19)`。build.prop 的 `ro.opengles.version=196610` 表示声明 GLES 3.2，无法据此确定 Vulkan 驱动版本。libgsl.so 中可见 `/dev/kgsl-3d0` 与 `/dev/ion`。这里没有提供两个供体的实际文件、构建指纹、动态符号及运行结果，所以 Android 12/13、V@502、V@615 仅为待验证候选标签。不能直接推定某台供体恰好具有该组合。

**候选范围均相对于 /vendor/lib64/。** 以下是隔离评估时需要同时核查的原机文件，不能当作覆盖清单。供体实际路径和依赖必须重新提取。

| 类别 | 原机路径 | 决策 |
|---|---|---|
| 图形入口 | `egl/libEGL_adreno.so`、`egl/libGLESv1_CM_adreno.so`、`egl/libGLESv2_adreno.so`、`hw/vulkan.msmnile.so` | 分别测试 EGL、GLES1、GLES2/3 与 Vulkan。核对 HAL 入口、平台后缀与加载路径 |
| 共用库 | `libgsl.so`、`libadreno_utils.so`、`libllvm-glnext.so` | 优先在进程私有目录试验同一供体的完整依赖集合。libgsl 影响范围超出图形入口 |
| 辅助与调试 | `egl/eglSubDriverAndroid.so`、`egl/libq3dtools_adreno.so`、`egl/libq3dtools_esx.so`、`egl/libQTapGLES.so` | 默认保留原件。验证动态加载和符号兼容后再决定是否包含 |
| 其他消费者与系统接口 | `libllvm-qcom.so`、`libOpenCL.so`、`libC2D2.so`、`libCB.so`、`libc2d30_bltlib.so`、`hw/gralloc.msmnile.so`、`hw/android.hardware.graphics.mapper@2.0-impl-qti-display.so` | 不随驱动批量覆盖。保留 HWC、分配器、mapper、libion、libsync 和系统 C/C++ 运行库 |

根目录的 `libEGL_adreno.so`、`libGLESv2_adreno.so`、`libq3dtools_adreno.so` 是分别指向 `egl/` 同名文件的相对符号链接。不要把它们当成独立副本。镜像的 `/vendor/lib/egl` 与 `/vendor/lib/hw` 也有 32 位图形入口，64 位评估不能代表 32 位进程。

### 哪些库会受影响

递归读取镜像 `/lib64` 与 `/bin` 的普通文件，共解析 667 个有动态节的 ELF64 文件。按 DT_NEEDED 反查，未重复计算符号链接。运行时 dlopen、系统分区和进程命名空间仍可能增加依赖。

| 被依赖库 | 直接引用它的原机文件，路径相对 /vendor/lib64/ |
|---|---|
| libgsl.so | `egl/eglSubDriverAndroid.so`、`egl/libEGL_adreno.so`、`egl/libGLESv1_CM_adreno.so`、`egl/libGLESv2_adreno.so`、`egl/libq3dtools_adreno.so`、`hw/vulkan.msmnile.so`、`libC2D2.so`、`libCB.so`、`libadreno_utils.so`、`libc2d30_bltlib.so`、`libllvm-glnext.so` |
| libadreno_utils.so | `egl/libEGL_adreno.so`、`egl/libGLESv2_adreno.so`、`hw/vulkan.msmnile.so` |
| libllvm-glnext.so | `egl/libGLESv2_adreno.so`、`hw/vulkan.msmnile.so` |
| libEGL_adreno.so | `egl/eglSubDriverAndroid.so` |

<details>
<summary>抽取的 15 个原机 AArch64 库及其直接依赖</summary>

```text
egl/libq3dtools_adreno.so  860936 字节
  SHA-256  0b3fd4f9c7541d648ae8372a8dbf4f9983f5e129ea84a23df92642a61a3732cf
  依赖  libcutils.so, liblog.so, libgsl.so, libc++.so, libc.so, libm.so, libdl.so
egl/libQTapGLES.so  14848 字节
  SHA-256  6c196ba8aa2c9dc1aae1ce2f1bc216e6277a5226e8e2e5cba406c4c258a19f97
  依赖  libcutils.so, libdl.so, libz.so, liblog.so, libc++.so, libc.so, libm.so
egl/libEGL_adreno.so  39632 字节
  SHA-256  e7d7d0a8d39e761ad30a00096ba076be16f2ac1480695d4b5620448ed0150af1
  依赖  libadreno_utils.so, libgsl.so, libcutils.so, libdl.so, libz.so, liblog.so, libc++.so, libc.so, libm.so
egl/libGLESv1_CM_adreno.so  250144 字节
  SHA-256  ad6ddae449ac98776c530302b21a422235fa6313845ea873f4fa8030fc7cb4e6
  依赖  libgsl.so, libcutils.so, libdl.so, libz.so, liblog.so, libc++.so, libc.so, libm.so
egl/libq3dtools_esx.so  314312 字节
  SHA-256  f559d535e55b748f798bfbead090658e601ebb69d72ea39c70a4b8c41a3df676
  依赖  libcutils.so, libdl.so, libz.so, liblog.so, libc++.so, libc.so, libm.so
egl/libGLESv2_adreno.so  4314176 字节
  SHA-256  7170bbcf6b71801aaef25015119cfef410c9a5a3cbdfcdc51fc23b7af007dad9
  依赖  libadreno_utils.so, libgsl.so, libllvm-glnext.so, libcutils.so, libdl.so, libz.so, liblog.so, libc++.so, libc.so, libm.so
egl/eglSubDriverAndroid.so  48312 字节
  SHA-256  eebe829af30ad9a03711fa944ad1cca712767bad8b76515993e3bff0d7392d70
  依赖  libEGL_adreno.so, libcutils.so, libhardware.so, libgsl.so, libdl.so, libz.so, liblog.so, libc++.so, libc.so, libm.so
hw/vulkan.msmnile.so  2926816 字节
  SHA-256  c375f34e77569ac12f525f52e5d3b14484e44c4c0fd7de7fbedc673937256f75
  依赖  libadreno_utils.so, libgsl.so, libz.so, liblog.so, libllvm-glnext.so, libcutils.so, libhardware.so, libnativewindow.so, libc++.so, libc.so, libm.so, libdl.so
libadreno_utils.so  76336 字节
  SHA-256  0e524b3e8f2e36a6b3ebb66875ddd48f4611d62b4ffa5dc48af88b74e4dff565
  依赖  libgsl.so, libc++.so, libc.so, libm.so, libdl.so
libgsl.so  1460824 字节
  SHA-256  578da24e82a9f8b8dfaad57f215d31a7168122bb1a2426e7ba3d329b0e6b7599
  依赖  libcutils.so, liblog.so, libz.so, libsync.so, libion.so, libc++.so, libc.so, libm.so, libdl.so
libllvm-glnext.so  16354128 字节
  SHA-256  4461a44cd7baee7c3ef853b9550a96599a856349537d714850d73527b7d51c04
  依赖  libgsl.so, liblog.so, libc++.so, libc.so, libm.so, libdl.so
libllvm-qcom.so  32658360 字节
  SHA-256  227f8c400dde6ba2251e0879801051eb793047770d8fa561cdee8cc1c5194927
  依赖  libc++.so, libc.so, libm.so, libdl.so
libOpenCL.so  104656 字节
  SHA-256  2041c1a2c82d7ed3892d3333b62cc9e90f1129bd3e30ce15c7796c1e3c18485e
  依赖  libcutils.so, libc++.so, libc.so, libm.so, libdl.so
libC2D2.so  192256 字节
  SHA-256  c7c7632f269b0fa98c9ca7227e656120a26b781e076422a6982b584993b9932c
  依赖  libgsl.so, libcutils.so, libutils.so, libc++.so, libc.so, libm.so, libdl.so
libc2d30_bltlib.so  979456 字节
  SHA-256  1f7a51540343daf1de98b5a08cd93e0e6a5b51c5dd97767d1825df60095151fd
  依赖  libgsl.so, libcutils.so, libutils.so, libc++.so, libc.so, libm.so, libdl.so
```

</details>

### 从候选到可用的验收条件

1. **静态比较。** 每台供体单独建清单，记录原始路径、版本、SHA-256、ELF 类别、SONAME、DT_NEEDED、未定义动态符号与版本要求。用 `llvm-readelf -h -d -V --dyn-syms` 核对目标进程实际可见的导出符号，尤其是 Bionic、VNDK、libnativewindow、libion 与 libsync。不同供体不混装。缺少依赖、要求替换系统库或要求不同固件时淘汰该组合。
2. **隔离执行。** 保留原厂镜像和系统合成器，先让独立测试进程在受控的 Android 链接器命名空间中加载候选。回读其映射文件以排除退回原驱动或软件渲染的情况。分别记录 32/64 位、基线和候选的加载错误及图形版本。
3. **KGSL 兼容。** 用测试程序的系统调用记录对照上表，检查属性查询、上下文创建、GPUOBJ_ALLOC/IMPORT、GPU_COMMAND、时间戳、栅栏、缓冲区映射与释放。对 ENOTTY、EINVAL、缺失属性和超时分别定位。确有依赖缺口时，按原接口语义评估最小的驱动改动，并重跑旧用户态测试。单改版本宏没有兼容效果。
4. **跨进程和稳定性。** 先离屏渲染及读回校验，再验证交换链、共享 DMA-BUF、格式修饰符、同步、旋转、视频合成、C2D、休眠恢复和热稳定。核对实际物理设备的 Vulkan 版本、扩展和相应 CTS。任何 GPU 重置、IOMMU 错误、合成器异常或原有消费者回归均不通过。未完成这些步骤前，保留 V@374.0 为基线。

主线的 msm DRM 与 Mesa 路径单独验证，参见[移植指南](../mainline-6.12/PORTING_GUIDE_CN.md)。上述检查没有将任何候选写入设备。
