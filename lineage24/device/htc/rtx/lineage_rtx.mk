# 强制全部 Mainline APEX 模块按 BoardConfig.mk (armv8-2a) 从源码编译，根绝预编译 ARMv9 SVE 指令集污染。
MODULE_BUILD_FROM_SOURCE := true
PRODUCT_MODULE_BUILD_FROM_SOURCE := true
WITH_ADB_INSECURE := true

# 必须早于首次引入 core_minimal。
$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit_only.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base_telephony.mk)
$(call inherit-product, device/htc/rtx/device.mk)
$(call inherit-product, vendor/lineage/config/common_full_tablet.mk)

PRODUCT_NAME := lineage_rtx
PRODUCT_DEVICE := rtx
PRODUCT_BRAND := htc
PRODUCT_MANUFACTURER := HTC
PRODUCT_MODEL := HTC 5G Hub
PRODUCT_SHIPPING_API_LEVEL := 28
PRODUCT_CHARACTERISTICS := tablet
PRODUCT_GMS_CLIENTID_BASE := android-htc
