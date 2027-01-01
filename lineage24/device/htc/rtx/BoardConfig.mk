DEVICE_PATH := device/htc/rtx
TARGET_BOARD_PLATFORM := msmnile
TARGET_BOOTLOADER_BOARD_NAME := htc_rtx
TARGET_NO_BOOTLOADER := true
TARGET_ARCH := arm64
TARGET_ARCH_VARIANT := armv8-2a
TARGET_CPU_VARIANT := generic
TARGET_CPU_VARIANT_RUNTIME := cortex-a76
TARGET_CPU_ABI := arm64-v8a
TARGET_SUPPORTS_32_BIT_APPS := false
TARGET_SUPPORTS_64_BIT_APPS := true
TARGET_SCREEN_DENSITY := 240

# 保留原机固定分区和附带设备树的内核布局。
AB_OTA_UPDATER := true
AB_OTA_PARTITIONS := boot system vendor vbmeta
BOARD_AVB_ENABLE := true
BOARD_USES_METADATA_PARTITION := true
BOARD_BOOTIMAGE_PARTITION_SIZE := 100663296
BOARD_DTBOIMG_PARTITION_SIZE := 25165824
BOARD_SYSTEMIMAGE_PARTITION_SIZE := 3938451456
BOARD_VENDORIMAGE_PARTITION_SIZE := 1073741824
BOARD_USERDATAIMAGE_PARTITION_SIZE := 19990052864
BOARD_FLASH_BLOCK_SIZE := 262144
BOARD_SYSTEMIMAGE_FILE_SYSTEM_TYPE := ext4
BOARD_VENDORIMAGE_FILE_SYSTEM_TYPE := ext4
TARGET_USERIMAGES_USE_EXT4 := true
TARGET_COPY_OUT_VENDOR := vendor
BOARD_USES_RECOVERY_AS_BOOT := true
TARGET_RECOVERY_FSTAB := $(DEVICE_PATH)/rootdir/etc/fstab.htc_rtx
TARGET_RECOVERY_PIXEL_FORMAT := RGBX_8888
BOARD_BOOT_HEADER_VERSION := 1
BOARD_KERNEL_BASE := 0x00000000
BOARD_KERNEL_PAGESIZE := 4096
BOARD_KERNEL_OFFSET := 0x00008000
BOARD_RAMDISK_OFFSET := 0x02000000
BOARD_KERNEL_TAGS_OFFSET := 0x01e00000
BOARD_MKBOOTIMG_ARGS := --header_version $(BOARD_BOOT_HEADER_VERSION) --board boot:0
BOARD_MKBOOTIMG_ARGS += --kernel_offset $(BOARD_KERNEL_OFFSET) --ramdisk_offset $(BOARD_RAMDISK_OFFSET)
BOARD_MKBOOTIMG_ARGS += --tags_offset $(BOARD_KERNEL_TAGS_OFFSET) --second_offset 0x00f00000
BOARD_KERNEL_CMDLINE := androidboot.hardware=htc_rtx androidboot.boot_devices=soc/1d84000.ufshc
BOARD_KERNEL_CMDLINE += androidboot.memcg=1 lpm_levels.sleep_disabled=1 printk.devkmsg=on
BOARD_KERNEL_CMDLINE += video=vfb:640x400,bpp=32,memsize=3072000 service_locator.enable=1 swiotlb=2048
BOARD_KERNEL_CMDLINE += firmware_class.path=/vendor/firmware_mnt/image loop.max_part=7 androidboot.usbcontroller=a600000.dwc3
BOARD_KERNEL_CMDLINE += dm_verity.prefetch_min_size=0 module_blacklist=wil6210
BOARD_KERNEL_CMDLINE += androidboot.selinux=permissive androidboot.init_fatal_reboot_target=recovery
# 默认保持外挂 SDX50M 处于硬件复位断电态，仅由内置 X24 驱动 4G+ 蜂窝并实现低功耗待机。
RTX_DISABLE_SDX50M ?= 1
ifneq ($(RTX_DISABLE_SDX50M),)
BOARD_KERNEL_CMDLINE += rtx.disable_sdx50m=1
endif
BOARD_KERNEL_IMAGE_NAME := Image.lz4-dtb
TARGET_KERNEL_VERSION := 4.14
ifneq ($(wildcard vendor/htc/rtx/kernel/Image.lz4-dtb),)
TARGET_PREBUILT_KERNEL := vendor/htc/rtx/kernel/Image.lz4-dtb
TARGET_FORCE_PREBUILT_KERNEL := true
else
TARGET_KERNEL_SOURCE := kernel/htc/rtx
TARGET_KERNEL_CONFIG := vendor/sm8150-perf_defconfig
endif
ifneq ($(wildcard vendor/htc/rtx/kernel/dtbo.img),)
BOARD_PREBUILT_DTBOIMAGE := vendor/htc/rtx/kernel/dtbo.img
AB_OTA_PARTITIONS += dtbo
endif

# 保持原厂 64 位 LA.UM.7.1.r1 显示/视频/音频/IPA 硬件路由栈 ABI 一致，仅启用通用 WLAN/Bootctrl/Memtrack 命名空间。
BOARD_USES_ADRENO := true
TARGET_USES_HARDWARE_QCOM_WLAN := false
PRODUCT_SOONG_NAMESPACES += \
    hardware/google/interfaces \
    hardware/google/pixel/power-libperfmgr \
    hardware/lineage/interfaces/power-libperfmgr \
    hardware/qcom-caf/bootctrl \
    hardware/qcom-caf/common/memtrack \
    hardware/qcom-caf/sm8150/media \
    hardware/qcom-caf/wlan \
    hardware/qcom-caf/wlan/qcwcn \
    vendor/qcom/opensource/commonsys-intf/display
BOARD_AVB_SYSTEM_ADD_HASHTREE_FOOTER_ARGS += --hash_algorithm sha256
BOARD_AVB_VENDOR_ADD_HASHTREE_FOOTER_ARGS += --hash_algorithm sha256
TARGET_USES_ION := true
USE_CUSTOM_AUDIO_POLICY := 1
BOARD_USES_ALSA_AUDIO := true
BOARD_HAS_QCOM_WLAN := true
BOARD_WLAN_DEVICE := qcwcn
BOARD_WPA_SUPPLICANT_DRIVER := NL80211
BOARD_WPA_SUPPLICANT_PRIVATE_LIB := lib_driver_cmd_$(BOARD_WLAN_DEVICE)
BOARD_WPA_SUPPLICANT_PRIVATE_LIB_EVENT := "ON"
BOARD_HOSTAPD_DRIVER := NL80211
BOARD_HOSTAPD_PRIVATE_LIB := lib_driver_cmd_$(BOARD_WLAN_DEVICE)
WIFI_DRIVER_DEFAULT := qca_cld3
WIFI_DRIVER_STATE_CTRL_PARAM := "/dev/wlan"
WIFI_DRIVER_STATE_OFF := "OFF"
WIFI_DRIVER_STATE_ON := "ON"
WIFI_HIDL_FEATURE_AWARE := true
WIFI_HIDL_FEATURE_DUAL_INTERFACE := true
WIFI_HIDL_UNIFIED_SUPPLICANT_SERVICE_RC_ENTRY := true
WPA_SUPPLICANT_VERSION := VER_0_8_X
TARGET_FS_CONFIG_GEN += $(DEVICE_PATH)/config.fs
include device/lineage/sepolicy/libion/sepolicy.mk
include device/lineage/sepolicy/libperfmgr/sepolicy.mk
include device/qcom/sepolicy_vndr/SEPolicy.mk
BOARD_VENDOR_SEPOLICY_DIRS += $(DEVICE_PATH)/sepolicy/vendor
SYSTEM_EXT_PRIVATE_SEPOLICY_DIRS += $(DEVICE_PATH)/sepolicy/private
DEVICE_MANIFEST_FILE := $(DEVICE_PATH)/vintf/manifest.xml
DEVICE_MATRIX_FILE := hardware/qcom-caf/common/compatibility_matrix.xml
DEVICE_FRAMEWORK_COMPATIBILITY_MATRIX_FILE += hardware/qcom-caf/common/vendor_framework_compatibility_matrix.xml
DEVICE_FRAMEWORK_COMPATIBILITY_MATRIX_FILE += $(DEVICE_PATH)/vintf/framework_compatibility_matrix.xml
# 默认启用单卡 HIDL Radio 1.4 / RadioConfig 1.1 桥，也可通过 RTX_RADIO_BRIDGE:= 关闭。
RTX_RADIO_BRIDGE ?= rtx_radio_hal_14_bridge
ifneq ($(RTX_RADIO_BRIDGE),)
DEVICE_MANIFEST_FILE += $(DEVICE_PATH)/vintf/radio.xml
endif
ifneq ($(RTX_C2_SERVICE),)
DEVICE_MANIFEST_FILE += $(DEVICE_PATH)/vintf/codec2.xml
endif
include vendor/htc/rtx/BoardConfigVendor.mk
