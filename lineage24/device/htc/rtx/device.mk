RTX_PATH := device/htc/rtx
$(call inherit-product, vendor/htc/rtx/rtx-vendor.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/updatable_apex.mk)
DEVICE_PACKAGE_OVERLAYS += $(RTX_PATH)/overlay
PRODUCT_AAPT_CONFIG := normal large xlarge hdpi xhdpi
PRODUCT_AAPT_PREF_CONFIG := hdpi
PRODUCT_USE_DYNAMIC_PARTITIONS := false
PRODUCT_BUILD_SUPER_PARTITION := false
PRODUCT_PACKAGES += update_engine update_engine_sideload update_verifier otapreopt_script
PRODUCT_PACKAGES += RtxHubConsole rtxhubd rtx-hub iptables ip
PRODUCT_PACKAGES += android.hardware.audio.service android.hardware.audio@7.0-impl \
    android.hardware.audio.effect@7.0-impl rtx.media.omx64 vendor.lineage.health-service.default
# 原厂 ipacm 和音频主库所需的外部依赖。
PRODUCT_PACKAGES += android.hardware.tetheroffload.config@1.0.vendor \
    android.hardware.tetheroffload.control@1.0.vendor libaudioroute.vendor
RTX_RADIO_BRIDGE ?= rtx_radio_hal_14_bridge
PRODUCT_PACKAGES += $(RTX_RADIO_BRIDGE) $(RTX_C2_SERVICE)

$(call soong_config_set_bool,android_hardware_audio,run_64bit,true)
$(call soong_config_set,lineage_health,charging_control_charging_path,/sys/class/power_supply/battery/charger_control)
$(call soong_config_set,lineage_health,charging_control_charging_enabled,1)
$(call soong_config_set,lineage_health,charging_control_charging_disabled,0)
$(call soong_config_set_bool,lineage_health,charging_control_supports_toggle,true)
$(call soong_config_set_bool,lineage_health,charging_control_supports_bypass,true)

PRODUCT_SYSTEM_PROPERTIES += persist.radio.multisim.config=ssss ro.telephony.default_network=9
PRODUCT_VENDOR_PROPERTIES += ro.hardware.audio.primary=msmnile ro.hardware.egl=adreno \
    ro.hardware.vulkan=adreno ro.vendor.audio.sdk.fluencetype=none vendor.audio_hal.period_size=192 \
    vendor.audio_hal.in_period_size=144 vendor.media.omx=1 ro.opengles.version=196610
PRODUCT_COPY_FILES += \
    $(RTX_PATH)/rootdir/etc/fstab.htc_rtx:$(TARGET_COPY_OUT_RAMDISK)/fstab.htc_rtx \
    $(RTX_PATH)/rootdir/etc/fstab.htc_rtx:$(TARGET_COPY_OUT_VENDOR)/etc/fstab.htc_rtx \
    $(RTX_PATH)/rootdir/etc/fstab.htc_rtx:$(TARGET_COPY_OUT_VENDOR)/etc/fstab.qcom \
    $(RTX_PATH)/rootdir/etc/init.htc_rtx.rc:$(TARGET_COPY_OUT_VENDOR)/etc/init/hw/init.htc_rtx.rc \
    $(RTX_PATH)/configs/audio/audio_policy_configuration.xml:$(TARGET_COPY_OUT_VENDOR)/etc/audio_policy_configuration.xml \
    $(RTX_PATH)/configs/media/media_codecs.xml:$(TARGET_COPY_OUT_VENDOR)/etc/media_codecs.xml \
    $(RTX_PATH)/configs/media/mediacodec.policy:$(TARGET_COPY_OUT_VENDOR)/etc/seccomp_policy/mediacodec.policy
$(foreach f,android.hardware.ethernet android.hardware.location.gps android.hardware.screen.landscape android.hardware.audio.output,\
    $(eval PRODUCT_COPY_FILES += frameworks/native/data/etc/$(f).xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/$(f).xml))
