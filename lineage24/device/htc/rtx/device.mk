RTX_PATH := device/htc/rtx
$(call inherit-product, $(SRC_TARGET_DIR)/product/updatable_apex.mk)
DEVICE_PACKAGE_OVERLAYS += $(RTX_PATH)/overlay
PRODUCT_AAPT_CONFIG := normal large xlarge hdpi xhdpi
PRODUCT_AAPT_PREF_CONFIG := hdpi
PRODUCT_USE_DYNAMIC_PARTITIONS := false
PRODUCT_BUILD_SUPER_PARTITION := false
PRODUCT_PACKAGES += update_engine update_engine_sideload update_verifier otapreopt_script
PRODUCT_PACKAGES += RtxHubConsole rtxhubd rtx-hub iptables ip
PRODUCT_PACKAGES += android.hardware.audio.service android.hardware.audio@7.0-impl \
    android.hardware.audio.effect@7.0-impl rtx.media.omx64 vendor.lineage.health-service.default \
    android.hardware.light-service.lineage vendor.qti.hardware.memtrack-service
# 由 Soong 原生构建的 64 位 Vendor 服务、音效插件及原厂 64 位闭源库所需的 Vendor 共享库。
PRODUCT_PACKAGES += \
    android.frameworks.sensorservice@1.0.vendor \
    android.hardware.bluetooth@1.0.vendor \
    android.hardware.boot@1.0-impl \
    android.hardware.boot@1.0-service \
    android.hardware.drm@1.0-impl \
    android.hardware.drm@1.0-service \
    android.hardware.drm@1.0.vendor \
    android.hardware.drm@1.1.vendor \
    android.hardware.gatekeeper@1.0.vendor \
    android.hardware.gnss@1.0.vendor \
    android.hardware.gnss@1.1.vendor \
    android.hardware.graphics.allocator@2.0.vendor \
    android.hardware.graphics.composer@2.2-service \
    android.hardware.graphics.composer@2.2.vendor \
    android.hardware.graphics.mapper@2.0.vendor \
    android.hardware.graphics.mapper@2.1.vendor \
    android.hardware.health@1.0.vendor \
    android.hardware.health@2.0.vendor \
    android.hardware.keymaster@3.0.vendor \
    android.hardware.keymaster@4.0.vendor \
    android.hardware.neuralnetworks@1.0.vendor \
    android.hardware.neuralnetworks@1.1.vendor \
    android.hardware.power@1.2.vendor \
    android.hardware.radio.config@1.0.vendor \
    android.hardware.radio.deprecated@1.0.vendor \
    android.hardware.radio@1.0.vendor \
    android.hardware.radio@1.1.vendor \
    android.hardware.radio@1.2.vendor \
    android.hardware.secure_element@1.0.vendor \
    android.hardware.sensors@1.0-impl \
    android.hardware.sensors@1.0-service \
    android.hardware.tetheroffload.config@1.0.vendor \
    android.hardware.tetheroffload.control@1.0.vendor \
    android.hardware.thermal@1.0-impl \
    android.hardware.thermal@1.0-service \
    android.hardware.usb@1.0-service \
    android.hardware.wifi.supplicant@1.0.vendor \
    android.hardware.wifi.supplicant@1.1.vendor \
    android.hardware.wifi@1.0.vendor \
    android.hardware.wifi@1.1.vendor \
    android.hardware.wifi@1.2.vendor \
    android.hidl.allocator@1.0.vendor \
    android.hidl.base@1.0.vendor \
    android.hidl.memory@1.0.vendor \
    android.system.net.netd@1.1.vendor \
    audio.r_submix.default \
    audio.usb.default \
    cplay \
    hostapd \
    hostapd_cli \
    libalsautils.vendor \
    libaudiopreprocessing \
    libaudioroute.vendor \
    libaudioutils.vendor \
    libbase.vendor \
    libbinder.vendor \
    libbundlewrapper \
    libc++.vendor \
    libcld80211 \
    libclearkeycasplugin \
    libcrypto.vendor \
    libcurl.vendor \
    libcutils.vendor \
    libdownmix \
    libdrm.vendor \
    libdrmclearkeyplugin \
    libdynproc \
    libeffectproxy \
    libeffects \
    libeffectsconfig.vendor \
    libexpat.vendor \
    libhardware.vendor \
    libhardware_legacy.vendor \
    libhidlbase.vendor \
    libhidlmemory.vendor \
    libhidltransport.vendor \
    libhwbinder.vendor \
    libhwc2on1adapter \
    libhwc2onfbadapter \
    libhwminijail \
    libion.vendor \
    libjpeg.vendor \
    libjson \
    libkeystore-engine-wifi-hidl \
    libkeystore-wifi-hidl \
    libldnhncr \
    libnbaio_mono \
    libnetfilter_conntrack \
    libnetutils.vendor \
    libnfnetlink \
    libnl.vendor \
    libpng.vendor \
    libprotobuf-cpp-full-vendorcompat \
    libprotobuf-cpp-lite-vendorcompat \
    libreverbwrapper \
    libril \
    librilutils \
    libsqlite.vendor \
    libssl.vendor \
    libstagefright_foundation.vendor \
    libtinyalsa.vendor \
    libtinycompress \
    libtinyxml \
    libtinyxml2.vendor \
    libui.vendor \
    libutils.vendor \
    libvisualizer \
    libwifi-hal \
    libwifi-hal-qcom \
    libwifi-system-iface.vendor \
    libwpa_client \
    libxml2.vendor \
    mkshrc_vendor \
    notice_xml_vendor \
    vendor.display.config@1.0.vendor \
    vendor.display.config@1.1.vendor \
    vendor.display.config@1.2.vendor \
    vendor.display.config@1.3.vendor \
    vendor.display.config@1.4.vendor \
    vendor.display.config@1.5.vendor \
    vendor.display.config@1.6.vendor \
    vendor.display.config@1.7.vendor \
    vendor.display.config@1.8.vendor \
    vendor.qti.hardware.perf@1.0.vendor \
    vendor.qti.hardware.wifi.hostapd@1.0.vendor \
    vendor.qti.hardware.wifi.supplicant@2.0.vendor \
    vendor.qti.hardware.wifi@1.0.vendor \
    vndservice \
    vndservicemanager \
    wpa_supplicant \
    wpa_supplicant.conf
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
$(call inherit-product, vendor/htc/rtx/rtx-vendor.mk)
