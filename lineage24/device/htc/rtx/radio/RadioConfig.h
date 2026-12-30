/*
 * Copyright (C) 2024 The LineageOS Project
 * SPDX-License-Identifier: Apache-2.0
 * RTX 修改：仅连接原厂标准 1.0 接口，复用单卡无线电代理。
 */
#pragma once

#include <android/hardware/radio/1.0/IRadio.h>
#include <android/hardware/radio/config/1.1/IRadioConfig.h>
#include <android/hardware/radio/config/1.1/IRadioConfigResponse.h>

namespace android::hardware::radio::config::implementation {

struct RadioConfig final : V1_1::IRadioConfig {
    RadioConfig(const sp<V1_0::IRadioConfig>& config, const sp<radio::V1_0::IRadio>& radio)
        : mConfig(config), mRadio(radio) {}

    Return<void> setResponseFunctions(const sp<V1_0::IRadioConfigResponse>& response,
                                      const sp<V1_0::IRadioConfigIndication>& indication) override;
    Return<void> getSimSlotsStatus(int32_t serial) override;
    Return<void> setSimSlotsMapping(int32_t serial, const hidl_vec<uint32_t>& slots) override;
    Return<void> getPhoneCapability(int32_t serial) override;
    Return<void> setPreferredDataModem(int32_t serial, uint8_t modemId) override;
    Return<void> setModemsConfig(int32_t serial, const V1_1::ModemsConfig& config) override;
    Return<void> getModemsConfig(int32_t serial) override;

   private:
    const sp<V1_0::IRadioConfig> mConfig;
    const sp<radio::V1_0::IRadio> mRadio;
    sp<V1_1::IRadioConfigResponse> mResponse;
};

}
