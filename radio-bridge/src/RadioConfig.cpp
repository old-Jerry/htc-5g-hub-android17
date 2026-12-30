/*
 * Copyright (C) 2024 The LineageOS Project
 * SPDX-License-Identifier: Apache-2.0
 * RTX 修改：直通 1.0 卡槽回调，在本地处理单卡 1.1 方法。
 */
#include "RadioConfig.h"

namespace android::hardware::radio::config::implementation {

using radio::V1_0::RadioError;
using radio::V1_0::RadioResponseInfo;
using radio::V1_0::RadioResponseType;

static RadioResponseInfo reply(int32_t serial, RadioError error) {
    return {RadioResponseType::SOLICITED, serial, error};
}

Return<void> RadioConfig::setResponseFunctions(const sp<V1_0::IRadioConfigResponse>& response,
                                               const sp<V1_0::IRadioConfigIndication>& indication) {
    auto client = V1_1::IRadioConfigResponse::castFrom(response).withDefault(nullptr);
    if (!client || !indication) return Status::fromExceptionCode(Status::EX_ILLEGAL_ARGUMENT);
    auto result = mConfig->setResponseFunctions(response, indication);
    if (result.isOk()) mResponse = client;
    return result;
}

Return<void> RadioConfig::getSimSlotsStatus(int32_t serial) {
    return mConfig->getSimSlotsStatus(serial);
}

Return<void> RadioConfig::setSimSlotsMapping(int32_t serial, const hidl_vec<uint32_t>& slots) {
    return mConfig->setSimSlotsMapping(serial, slots);
}

Return<void> RadioConfig::getPhoneCapability(int32_t serial) {
    if (!mResponse) return Status::fromExceptionCode(Status::EX_ILLEGAL_STATE);
    V1_1::PhoneCapability capability{};
    capability.maxActiveData = capability.maxActiveInternetData = 1;
    capability.logicalModemList = {V1_1::ModemInfo{0}};
    return mResponse->getPhoneCapabilityResponse(reply(serial, RadioError::NONE), capability);
}

Return<void> RadioConfig::setPreferredDataModem(int32_t serial, uint8_t modemId) {
    if (!mResponse) return Status::fromExceptionCode(Status::EX_ILLEGAL_STATE);
    // 沿用上游的内部序号，成功只表示单向事务已提交。
    auto error = RadioError::INVALID_ARGUMENTS;
    if (modemId == 0) {
        error = mRadio->setDataAllowed(-1, true).isOk() ? RadioError::NONE
                                                        : RadioError::RADIO_NOT_AVAILABLE;
    }
    return mResponse->setPreferredDataModemResponse(reply(serial, error));
}

Return<void> RadioConfig::setModemsConfig(int32_t serial, const V1_1::ModemsConfig&) {
    if (!mResponse) return Status::fromExceptionCode(Status::EX_ILLEGAL_STATE);
    return mResponse->setModemsConfigResponse(reply(serial, RadioError::REQUEST_NOT_SUPPORTED));
}

Return<void> RadioConfig::getModemsConfig(int32_t serial) {
    if (!mResponse) return Status::fromExceptionCode(Status::EX_ILLEGAL_STATE);
    return mResponse->getModemsConfigResponse(reply(serial, RadioError::REQUEST_NOT_SUPPORTED), {});
}

}
