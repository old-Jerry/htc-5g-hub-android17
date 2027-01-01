RTX_PATH := device/htc/rtx
$(call inherit-product, frameworks/native/build/phone-xhdpi-4096-dalvik-heap.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/updatable_apex.mk)
$(call inherit-product, hardware/qcom-caf/common/common.mk)
DEVICE_PACKAGE_OVERLAYS += $(RTX_PATH)/overlay
PRODUCT_ENFORCE_RRO_TARGETS := *
PRODUCT_OTA_ENFORCE_VINTF_KERNEL_REQUIREMENTS := false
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
    android.hardware.bluetooth.audio-impl \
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
    rtx.graphics.composer@2.2-service \
    android.hardware.graphics.composer@2.2.vendor \
    android.hardware.graphics.mapper@2.0.vendor \
    android.hardware.graphics.mapper@2.1.vendor \
    android.hardware.health@1.0.vendor \
    android.hardware.health@2.0.vendor \
    android.hardware.keymaster@3.0.vendor \
    android.hardware.keymaster@4.0.vendor \
    android.hardware.neuralnetworks@1.0.vendor \
    android.hardware.neuralnetworks@1.1.vendor \
    android.hardware.power@1.0.vendor \
    android.hardware.power@1.1.vendor \
    android.hardware.power@1.2.vendor \
    android.hardware.power-service.lineage-libperfmgr \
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
    android.hardware.wifi-service \
    android.hardware.wifi.supplicant@1.0.vendor \
    android.hardware.wifi.supplicant@1.1.vendor \
    android.hidl.allocator@1.0.vendor \
    android.hidl.base@1.0.vendor \
    android.hidl.memory@1.0.vendor \
    android.system.net.netd@1.1.vendor \
    audio.bluetooth.default \
    audio.r_submix.default \
    audio.usb.default \
    cplay \
    hostapd \
    hostapd_cli \
    libalsautils.vendor \
    libarbitrarybytes \
    libaudiopreprocessing \
    libaudioroute.vendor \
    libaudioutils.vendor \
    libbase.vendor \
    libbinder.vendor \
    libbundlewrapper \
    libc++.vendor \
    libc2dcolorconvert \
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
    libOmxCore \
    libOmxVdec \
    libOmxVenc \
    libplatformconfig \
    libpng.vendor \
    libprotobuf-cpp-full-vendorcompat \
    libprotobuf-cpp-lite-vendorcompat \
    libreverbwrapper \
    libril \
    librilutils \
    libshim_rtx_v28 \
    libsqlite.vendor \
    libssl.vendor \
    libstagefright_foundation.vendor \
    libstagefrighthw \
    libtinyalsa.vendor \
    libtinycompress \
    libtinyxml \
    libtinyxml2.vendor \
    libui.vendor \
    libutils.vendor \
    libvisualizer \
    libwifi-hal \
    libwifi-hal-ctrl \
    libwifi-hal-qcom \
    libwifi-system-iface.vendor \
    libwpa_client \
    libxml2.vendor \
    mkshrc_vendor \
    NcmTetheringOverlay \
    TetheringOverlayRtx \
    WifiOverlayRtx \
    vendor.display.config@1.0.vendor \
    vendor.display.config@1.1.vendor \
    vendor.display.config@1.2.vendor \
    vendor.display.config@1.3.vendor \
    vendor.display.config@1.4.vendor \
    vendor.display.config@1.5.vendor \
    vendor.display.config@1.6.vendor \
    vendor.display.config@1.7.vendor \
    vendor.display.config@1.8.vendor \
    vendor.qti.hardware.capabilityconfigstore@1.0.vendor \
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
$(call soong_config_set_bool,android_hardware_audio,skip_speaker_layout_channel_mask_field,true)
$(call soong_config_set_bool,libion,legacy_impl,true)
$(call soong_config_set_bool,libui,legacy_gralloc,true)
$(call soong_config_set_bool,recovery,target_recovery_uses_qti_drm,true)
$(call soong_config_set,lineage_health,charging_control_charging_path,/sys/class/power_supply/battery/charger_control)
$(call soong_config_set,lineage_health,charging_control_charging_enabled,1)
$(call soong_config_set,lineage_health,charging_control_charging_disabled,0)
$(call soong_config_set_bool,lineage_health,charging_control_supports_toggle,true)
$(call soong_config_set_bool,lineage_health,charging_control_supports_bypass,true)

PRODUCT_SYSTEM_PROPERTIES += \
    persist.radio.multisim.config=ssss \
    ro.telephony.default_network=9 \
    ro.adb.secure=0 \
    ro.sf.lcd_density=240 \
    ro.surface_flinger.primary_display_orientation=ORIENTATION_90 \
    debug.sf.no_vsyncs_on_screen_off=false \
    ro.lmk.critical_upgrade=false \
    ro.lmk.kill_heaviest_task=true \
    dalvik.vm.heapgrowthlimit?=256m \
    dalvik.vm.heapsize?=512m \
    persist.bluetooth.system_audio_hal.enabled=true \
    bluetooth.device.class_of_device=90,2,12 \
    bluetooth.profile.a2dp.source.enabled?=true \
    bluetooth.profile.asha.central.enabled?=true \
    bluetooth.profile.avrcp.target.enabled?=true \
    bluetooth.profile.bas.client.enabled?=true \
    bluetooth.profile.gatt.enabled?=true \
    bluetooth.profile.hfp.ag.enabled?=true \
    bluetooth.profile.hid.device.enabled?=true \
    bluetooth.profile.hid.host.enabled?=true \
    bluetooth.profile.map.server.enabled?=true \
    bluetooth.profile.opp.enabled?=true \
    bluetooth.profile.pan.nap.enabled?=true \
    bluetooth.profile.pan.panu.enabled?=true \
    bluetooth.profile.pbap.server.enabled?=true \
    bluetooth.profile.sap.server.enabled?=true

PRODUCT_SYSTEM_DEFAULT_PROPERTIES += \
    persist.sys.adb.root=1 \
    persist.sys.usb.config=adb

# SM8150 原厂硬件、显示、音频、TEE 与单卡射频运行属性。
PRODUCT_VENDOR_PROPERTIES += \
    ro.hardware.audio.primary=msmnile \
    ro.hardware.egl=adreno \
    ro.hardware.vulkan=adreno \
    ro.opengles.version=196610 \
    ro.hardware.keystore_desede=true \
    vendor.gatekeeper.disable_spu=true \
    ro.crypto.volume.filenames_mode=aes-256-cts \
    ro.crypto.allow_encrypt_override=true \
    drm.service.enabled=true \
    ro.hardware.power=qcom \
    vendor.power.pasr.enabled=true \
    ro.vendor.extension_library=libqti-perfd-client.so \
    ro.frp.pst=/dev/block/by-name/frp \
    ro.vendor.display.cabl=2 \
    vendor.gralloc.disable_ubwc=0 \
    vendor.display.disable_scaler=0 \
    vendor.display.disable_inline_rotator=1 \
    vendor.display.disable_decimation=1 \
    vendor.display.enable_null_display=0 \
    vendor.display.disable_excl_rect=0 \
    vendor.display.comp_mask=0 \
    vendor.display.enable_default_color_mode=1 \
    vendor.display.enable_optimize_refresh=1 \
    vendor.display.disable_hw_recovery_dump=1 \
    vendor.display.dataspace_saturation_matrix=1.0,0.0,0.0,0.0,1.0,0.0,0.0,0.0,1.0 \
    vendor.media.omx=1 \
    debug.stagefright.ccodec=1 \
    persist.vendor.usb.config=adb \
    af.fast_track_multiplier=1 \
    ro.vendor.audio.sdk.fluencetype=none \
    vendor.audio_hal.period_size=192 \
    vendor.audio_hal.in_period_size=144 \
    persist.vendor.audio.fluence.voicecall=true \
    persist.vendor.audio.fluence.voicerec=false \
    persist.vendor.audio.fluence.speaker=true \
    persist.vendor.audio.fluence.tmic.enabled=false \
    persist.vendor.audio.spv3.enable=true \
    persist.vendor.audio.avs.afe_api_version=2 \
    vendor.audio.tunnel.encode=false \
    persist.vendor.audio.ras.enabled=false \
    vendor.audio.offload.buffer.size.kb=1024 \
    audio.offload.video=true \
    vendor.audio.offload.track.enable=true \
    audio.deep_buffer.media=true \
    vendor.voice.path.for.pcm.voip=true \
    vendor.audio.offload.multiaac.enable=true \
    vendor.audio.offload.multiple.enabled=true \
    vendor.audio.offload.passthrough=false \
    ro.vendor.audio.sdk.ssr=false \
    vendor.audio.offload.gapless.enabled=false \
    vendor.audio.safx.pbe.enabled=true \
    vendor.audio.parser.ip.buffer.size=262144 \
    vendor.audio.flac.sw.decoder.24bit=true \
    persist.vendor.bt.a2dp_offload_cap=sbc-aptx-aptxtws-aptxhd-aac-ldac \
    vendor.audio.use.sw.alac.decoder=true \
    vendor.audio.use.sw.ape.decoder=true \
    vendor.audio.hw.aac.encoder=true \
    vendor.audio.noisy.broadcast.delay=600 \
    vendor.audio.offload.pstimeout.secs=3 \
    ro.af.client_heap_size_kbyte=7168 \
    vendor.audio.adm.buffering.ms=2 \
    vendor.audio.hal.output.suspend.supported=true \
    aaudio.mmap_policy=2 \
    aaudio.mmap_exclusive_policy=2 \
    aaudio.hw_burst_min_usec=2000 \
    persist.vendor.audio.voicecall.speaker.stereo=true \
    persist.vendor.bt.aac_frm_ctl.enabled=true \
    vendor.qcom.bluetooth.soc=cherokee \
    persist.vendor.wigig.enable=0 \
    persist.vendor.wigig.npt.enable=0 \
    persist.radio.multisim.config=ssss \
    ro.telephony.default_network=9 \
    ril.subscription.types=NV,RUIM

PRODUCT_COPY_FILES += \
    $(RTX_PATH)/rootdir/etc/fstab.htc_rtx:$(TARGET_COPY_OUT_RECOVERY)/root/first_stage_ramdisk/fstab.htc_rtx \
    $(RTX_PATH)/rootdir/etc/fstab.htc_rtx:$(TARGET_COPY_OUT_RECOVERY)/root/first_stage_ramdisk/fstab.qcom \
    $(RTX_PATH)/rootdir/etc/fstab.htc_rtx:$(TARGET_COPY_OUT_RAMDISK)/fstab.htc_rtx \
    $(RTX_PATH)/rootdir/etc/fstab.htc_rtx:$(TARGET_COPY_OUT_RAMDISK)/fstab.qcom \
    $(RTX_PATH)/rootdir/etc/fstab.htc_rtx:$(TARGET_COPY_OUT_VENDOR)/etc/fstab.htc_rtx \
    $(RTX_PATH)/rootdir/etc/fstab.htc_rtx:$(TARGET_COPY_OUT_VENDOR)/etc/fstab.qcom \
    $(RTX_PATH)/rootdir/etc/init.recovery.htc_rtx.rc:$(TARGET_COPY_OUT_RECOVERY)/root/init.recovery.htc_rtx.rc \
    $(RTX_PATH)/rootdir/etc/init.recovery.htc_rtx.rc:$(TARGET_COPY_OUT_RECOVERY)/root/init.recovery.qcom.rc \
    $(RTX_PATH)/rootdir/etc/init.rtx.system.rc:$(TARGET_COPY_OUT_SYSTEM)/etc/init/init.rtx.system.rc \
    $(RTX_PATH)/rootdir/etc/init.htc_rtx.rc:$(TARGET_COPY_OUT_VENDOR)/etc/init/hw/init.htc_rtx.rc \
    $(RTX_PATH)/rootdir/etc/rtx_sensors_override.rc:$(TARGET_COPY_OUT_VENDOR)/etc/init/rtx_sensors_override.rc \
    $(RTX_PATH)/configs/audio/audio_policy_configuration.xml:$(TARGET_COPY_OUT_VENDOR)/etc/audio_policy_configuration.xml \
    frameworks/av/services/audiopolicy/config/audio_policy_volumes.xml:$(TARGET_COPY_OUT_VENDOR)/etc/audio_policy_volumes.xml \
    frameworks/av/services/audiopolicy/config/default_volume_tables.xml:$(TARGET_COPY_OUT_VENDOR)/etc/default_volume_tables.xml \
    frameworks/av/services/audiopolicy/config/bluetooth_audio_policy_configuration_7_0.xml:$(TARGET_COPY_OUT_VENDOR)/etc/bluetooth_audio_policy_configuration_7_0.xml \
    $(RTX_PATH)/configs/media/media_codecs.xml:$(TARGET_COPY_OUT_VENDOR)/etc/media_codecs.xml \
    $(RTX_PATH)/configs/media/mediacodec.policy:$(TARGET_COPY_OUT_VENDOR)/etc/seccomp_policy/mediacodec.policy \
    $(RTX_PATH)/configs/powerhint.json:$(TARGET_COPY_OUT_VENDOR)/etc/powerhint.json
$(foreach f,android.hardware.audio.low_latency android.hardware.audio.output android.hardware.ethernet android.hardware.location.gps android.hardware.screen.landscape android.hardware.wifi.passpoint android.software.ipsec_tunnels android.software.verified_boot,\
    $(eval PRODUCT_COPY_FILES += frameworks/native/data/etc/$(f).xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/$(f).xml))
$(call inherit-product, vendor/htc/rtx/rtx-vendor.mk)
