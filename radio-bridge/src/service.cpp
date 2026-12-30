/*
 * Copyright (C) 2024 The LineageOS Project
 * Copyright (C) 2021 The Android Open Source Project
 * SPDX-License-Identifier: Apache-2.0
 * RTX 修改：合并两个服务入口与死亡监听，只发布新增的接口版本。
 */
#define LOG_TAG "rtx_radio_hal_14_bridge"
#include <android/hidl/manager/1.2/IServiceManager.h>
#include <hidl/HidlTransportSupport.h>
#include <log/log.h>
#include <unistd.h>

#include "Radio.h"
#include "RadioConfig.h"

using android::sp;
using android::hidl::base::V1_0::IBase;
using android::hidl::manager::V1_2::IServiceManager;
namespace radio = android::hardware::radio;
namespace config = radio::config;

namespace {
struct Death final : android::hardware::hidl_death_recipient {
    void serviceDied(uint64_t, const android::wp<IBase>&) override { _exit(1); }
};
}

int main() {
    // 与上游一致，单线程串行处理回调更换与无线电状态更新。
    android::hardware::configureRpcThreadpool(1, true);
    const auto manager = IServiceManager::getService();
    if (!manager) {
        ALOGE("无法连接 hwservicemanager");
        return 1;
    }

    const sp<Death> death = new Death;
    sp<radio::V1_2::IRadio> modem;
    sp<config::V1_0::IRadioConfig> slots;
    for (unsigned attempt = 0;; ++attempt) {
        auto base = radio::V1_0::IRadio::tryGetService("slot1");
        if (base) modem = radio::V1_2::IRadio::castFrom(base).withDefault(nullptr);
        slots = config::V1_0::IRadioConfig::tryGetService("default");
        if (modem && slots) break;
        if (attempt % 30 == 0) ALOGI("等待 qcrild：Radio 1.2=%d Config 1.0=%d", !!modem, !!slots);
        modem.clear();
        sleep(1);
    }
    if (!modem->linkToDeath(death, 1).withDefault(false) ||
        !slots->linkToDeath(death, 2).withDefault(false)) {
        ALOGE("无法监听原厂服务");
        return 1;
    }

    const sp<radio::implementation::Radio> bridge = new radio::implementation::Radio(modem);
    const sp<config::implementation::RadioConfig> cfg =
        new config::implementation::RadioConfig(slots, modem);
    // 绝不发布旧版本，否则桥重启时可能把自己当作下游。
    if (!manager
             ->addWithChain("slot1", bridge,
                            {radio::V1_4::IRadio::descriptor, radio::V1_3::IRadio::descriptor,
                             IBase::descriptor})
             .withDefault(false) ||
        !manager
             ->addWithChain("default", cfg,
                            {config::V1_1::IRadioConfig::descriptor, IBase::descriptor})
             .withDefault(false)) {
        ALOGE("Radio 或 RadioConfig 注册失败");
        return 1;
    }
    ALOGI("Radio 1.4/slot1 与 RadioConfig 1.1/default 已注册");
    android::hardware::joinRpcThreadpool();
    return 1;
}
