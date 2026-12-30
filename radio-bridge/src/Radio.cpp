/*
 * Copyright (C) 2024 The LineageOS Project
 *
 * SPDX-License-Identifier: Apache-2.0
 * RTX 修改：固定使用已验证的 1.2 代理，校验回调并明确回复不支持的请求。
 */

#define LOG_TAG "android.hardware.radio@1.4-service.legacy"

#include "Radio.h"
#include "Helpers.h"
#include <vector>
#include <string>

namespace android::hardware::radio::implementation {

Radio::Radio(const sp<V1_2::IRadio>& realRadio) : mRealRadio(realRadio) {}

// IRadio 1.0 接口。
Return<void> Radio::setResponseFunctions(const sp<V1_0::IRadioResponse>& radioResponse,
                                         const sp<V1_0::IRadioIndication>& radioIndication) {
    auto response = V1_4::IRadioResponse::castFrom(radioResponse).withDefault(nullptr);
    auto indication = V1_4::IRadioIndication::castFrom(radioIndication).withDefault(nullptr);
    if (!response || !indication) return Status::fromExceptionCode(Status::EX_ILLEGAL_ARGUMENT);
    mRadioResponse->mRealRadioResponse = response;
    mRadioIndication->mRealRadioIndication = indication;
    return mRealRadio->setResponseFunctions(mRadioResponse, mRadioIndication);
}

Return<void> Radio::getIccCardStatus(int32_t serial) {
    return mRealRadio->getIccCardStatus(serial);
}

Return<void> Radio::supplyIccPinForApp(int32_t serial, const hidl_string& pin,
                                       const hidl_string& aid) {
    return mRealRadio->supplyIccPinForApp(serial, pin, aid);
}

Return<void> Radio::supplyIccPukForApp(int32_t serial, const hidl_string& puk,
                                       const hidl_string& pin, const hidl_string& aid) {
    return mRealRadio->supplyIccPukForApp(serial, puk, pin, aid);
}

Return<void> Radio::supplyIccPin2ForApp(int32_t serial, const hidl_string& pin2,
                                        const hidl_string& aid) {
    return mRealRadio->supplyIccPin2ForApp(serial, pin2, aid);
}

Return<void> Radio::supplyIccPuk2ForApp(int32_t serial, const hidl_string& puk2,
                                        const hidl_string& pin2, const hidl_string& aid) {
    return mRealRadio->supplyIccPuk2ForApp(serial, puk2, pin2, aid);
}

Return<void> Radio::changeIccPinForApp(int32_t serial, const hidl_string& oldPin,
                                       const hidl_string& newPin, const hidl_string& aid) {
    return mRealRadio->changeIccPinForApp(serial, oldPin, newPin, aid);
}

Return<void> Radio::changeIccPin2ForApp(int32_t serial, const hidl_string& oldPin2,
                                        const hidl_string& newPin2, const hidl_string& aid) {
    return mRealRadio->changeIccPin2ForApp(serial, oldPin2, newPin2, aid);
}

Return<void> Radio::supplyNetworkDepersonalization(int32_t serial, const hidl_string& netPin) {
    return mRealRadio->supplyNetworkDepersonalization(serial, netPin);
}

Return<void> Radio::getCurrentCalls(int32_t serial) { return mRealRadio->getCurrentCalls(serial); }

Return<void> Radio::dial(int32_t serial, const V1_0::Dial& dialInfo) {
    return mRealRadio->dial(serial, dialInfo);
}

Return<void> Radio::getImsiForApp(int32_t serial, const hidl_string& aid) {
    return mRealRadio->getImsiForApp(serial, aid);
}

Return<void> Radio::hangup(int32_t serial, int32_t gsmIndex) {
    return mRealRadio->hangup(serial, gsmIndex);
}

Return<void> Radio::hangupWaitingOrBackground(int32_t serial) {
    return mRealRadio->hangupWaitingOrBackground(serial);
}

Return<void> Radio::hangupForegroundResumeBackground(int32_t serial) {
    return mRealRadio->hangupForegroundResumeBackground(serial);
}

Return<void> Radio::switchWaitingOrHoldingAndActive(int32_t serial) {
    return mRealRadio->switchWaitingOrHoldingAndActive(serial);
}

Return<void> Radio::conference(int32_t serial) { return mRealRadio->conference(serial); }

Return<void> Radio::rejectCall(int32_t serial) { return mRealRadio->rejectCall(serial); }

Return<void> Radio::getLastCallFailCause(int32_t serial) {
    return mRealRadio->getLastCallFailCause(serial);
}

Return<void> Radio::getSignalStrength(int32_t serial) {
    return mRealRadio->getSignalStrength(serial);
}

Return<void> Radio::getVoiceRegistrationState(int32_t serial) {
    return mRealRadio->getVoiceRegistrationState(serial);
}

Return<void> Radio::getDataRegistrationState(int32_t serial) {
    return mRealRadio->getDataRegistrationState(serial);
}

Return<void> Radio::getOperator(int32_t serial) { return mRealRadio->getOperator(serial); }

Return<void> Radio::setRadioPower(int32_t serial, bool on) {
    return mRealRadio->setRadioPower(serial, on);
}

Return<void> Radio::sendDtmf(int32_t serial, const hidl_string& s) {
    return mRealRadio->sendDtmf(serial, s);
}

Return<void> Radio::sendSms(int32_t serial, const V1_0::GsmSmsMessage& message) {
    return mRealRadio->sendSms(serial, message);
}

Return<void> Radio::sendSMSExpectMore(int32_t serial, const V1_0::GsmSmsMessage& message) {
    return mRealRadio->sendSMSExpectMore(serial, message);
}

Return<void> Radio::setupDataCall(int32_t serial, V1_0::RadioTechnology radioTechnology,
                                  const V1_0::DataProfileInfo& dataProfileInfo, bool modemCognitive,
                                  bool roamingAllowed, bool isRoaming) {
    return mRealRadio->setupDataCall(serial, radioTechnology, dataProfileInfo, modemCognitive,
                                     roamingAllowed, isRoaming);
}

Return<void> Radio::iccIOForApp(int32_t serial, const V1_0::IccIo& iccIo) {
    return mRealRadio->iccIOForApp(serial, iccIo);
}

Return<void> Radio::sendUssd(int32_t serial, const hidl_string& ussd) {
    return mRealRadio->sendUssd(serial, ussd);
}

Return<void> Radio::cancelPendingUssd(int32_t serial) {
    return mRealRadio->cancelPendingUssd(serial);
}

Return<void> Radio::getClir(int32_t serial) { return mRealRadio->getClir(serial); }

Return<void> Radio::setClir(int32_t serial, int32_t status) {
    return mRealRadio->setClir(serial, status);
}

Return<void> Radio::getCallForwardStatus(int32_t serial, const V1_0::CallForwardInfo& callInfo) {
    return mRealRadio->getCallForwardStatus(serial, callInfo);
}

Return<void> Radio::setCallForward(int32_t serial, const V1_0::CallForwardInfo& callInfo) {
    return mRealRadio->setCallForward(serial, callInfo);
}

Return<void> Radio::getCallWaiting(int32_t serial, int32_t serviceClass) {
    return mRealRadio->getCallWaiting(serial, serviceClass);
}

Return<void> Radio::setCallWaiting(int32_t serial, bool enable, int32_t serviceClass) {
    return mRealRadio->setCallWaiting(serial, enable, serviceClass);
}

Return<void> Radio::acknowledgeLastIncomingGsmSms(int32_t serial, bool success,
                                                  V1_0::SmsAcknowledgeFailCause cause) {
    return mRealRadio->acknowledgeLastIncomingGsmSms(serial, success, cause);
}

Return<void> Radio::acceptCall(int32_t serial) { return mRealRadio->acceptCall(serial); }

Return<void> Radio::deactivateDataCall(int32_t serial, int32_t cid, bool reasonRadioShutDown) {
    return mRealRadio->deactivateDataCall(serial, cid, reasonRadioShutDown);
}

Return<void> Radio::getFacilityLockForApp(int32_t serial, const hidl_string& facility,
                                          const hidl_string& password, int32_t serviceClass,
                                          const hidl_string& appId) {
    return mRealRadio->getFacilityLockForApp(serial, facility, password, serviceClass, appId);
}

Return<void> Radio::setFacilityLockForApp(int32_t serial, const hidl_string& facility,
                                          bool lockState, const hidl_string& password,
                                          int32_t serviceClass, const hidl_string& appId) {
    return mRealRadio->setFacilityLockForApp(serial, facility, lockState, password, serviceClass,
                                             appId);
}

Return<void> Radio::setBarringPassword(int32_t serial, const hidl_string& facility,
                                       const hidl_string& oldPassword,
                                       const hidl_string& newPassword) {
    return mRealRadio->setBarringPassword(serial, facility, oldPassword, newPassword);
}

Return<void> Radio::getNetworkSelectionMode(int32_t serial) {
    return mRealRadio->getNetworkSelectionMode(serial);
}

Return<void> Radio::setNetworkSelectionModeAutomatic(int32_t serial) {
    return mRealRadio->setNetworkSelectionModeAutomatic(serial);
}

Return<void> Radio::setNetworkSelectionModeManual(int32_t serial,
                                                  const hidl_string& operatorNumeric) {
    return mRealRadio->setNetworkSelectionModeManual(serial, operatorNumeric);
}

Return<void> Radio::getAvailableNetworks(int32_t serial) {
    return mRealRadio->getAvailableNetworks(serial);
}

Return<void> Radio::startDtmf(int32_t serial, const hidl_string& s) {
    return mRealRadio->startDtmf(serial, s);
}

Return<void> Radio::stopDtmf(int32_t serial) { return mRealRadio->stopDtmf(serial); }

Return<void> Radio::getBasebandVersion(int32_t serial) {
    return mRealRadio->getBasebandVersion(serial);
}

Return<void> Radio::separateConnection(int32_t serial, int32_t gsmIndex) {
    return mRealRadio->separateConnection(serial, gsmIndex);
}

Return<void> Radio::setMute(int32_t serial, bool enable) {
    return mRealRadio->setMute(serial, enable);
}

Return<void> Radio::getMute(int32_t serial) { return mRealRadio->getMute(serial); }

Return<void> Radio::getClip(int32_t serial) { return mRealRadio->getClip(serial); }

Return<void> Radio::getDataCallList(int32_t serial) { return mRealRadio->getDataCallList(serial); }

Return<void> Radio::setSuppServiceNotifications(int32_t serial, bool enable) {
    return mRealRadio->setSuppServiceNotifications(serial, enable);
}

Return<void> Radio::writeSmsToSim(int32_t serial, const V1_0::SmsWriteArgs& smsWriteArgs) {
    return mRealRadio->writeSmsToSim(serial, smsWriteArgs);
}

Return<void> Radio::deleteSmsOnSim(int32_t serial, int32_t index) {
    return mRealRadio->deleteSmsOnSim(serial, index);
}

Return<void> Radio::setBandMode(int32_t serial, V1_0::RadioBandMode mode) {
    return mRealRadio->setBandMode(serial, mode);
}

Return<void> Radio::getAvailableBandModes(int32_t serial) {
    return mRealRadio->getAvailableBandModes(serial);
}

Return<void> Radio::sendEnvelope(int32_t serial, const hidl_string& command) {
    return mRealRadio->sendEnvelope(serial, command);
}

Return<void> Radio::sendTerminalResponseToSim(int32_t serial, const hidl_string& commandResponse) {
    return mRealRadio->sendTerminalResponseToSim(serial, commandResponse);
}

Return<void> Radio::handleStkCallSetupRequestFromSim(int32_t serial, bool accept) {
    return mRealRadio->handleStkCallSetupRequestFromSim(serial, accept);
}

Return<void> Radio::explicitCallTransfer(int32_t serial) {
    return mRealRadio->explicitCallTransfer(serial);
}

Return<void> Radio::setPreferredNetworkType(int32_t serial, V1_0::PreferredNetworkType nwType) {
    return mRealRadio->setPreferredNetworkType(serial, nwType);
}

Return<void> Radio::getPreferredNetworkType(int32_t serial) {
    return mRealRadio->getPreferredNetworkType(serial);
}

Return<void> Radio::getNeighboringCids(int32_t serial) {
    return mRealRadio->getNeighboringCids(serial);
}

Return<void> Radio::setLocationUpdates(int32_t serial, bool enable) {
    return mRealRadio->setLocationUpdates(serial, enable);
}

Return<void> Radio::setCdmaSubscriptionSource(int32_t serial,
                                              V1_0::CdmaSubscriptionSource cdmaSub) {
    return mRealRadio->setCdmaSubscriptionSource(serial, cdmaSub);
}

Return<void> Radio::setCdmaRoamingPreference(int32_t serial, V1_0::CdmaRoamingType type) {
    return mRealRadio->setCdmaRoamingPreference(serial, type);
}

Return<void> Radio::getCdmaRoamingPreference(int32_t serial) {
    return mRealRadio->getCdmaRoamingPreference(serial);
}

Return<void> Radio::setTTYMode(int32_t serial, V1_0::TtyMode mode) {
    return mRealRadio->setTTYMode(serial, mode);
}

Return<void> Radio::getTTYMode(int32_t serial) { return mRealRadio->getTTYMode(serial); }

Return<void> Radio::setPreferredVoicePrivacy(int32_t serial, bool enable) {
    return mRealRadio->setPreferredVoicePrivacy(serial, enable);
}

Return<void> Radio::getPreferredVoicePrivacy(int32_t serial) {
    return mRealRadio->getPreferredVoicePrivacy(serial);
}

Return<void> Radio::sendCDMAFeatureCode(int32_t serial, const hidl_string& featureCode) {
    return mRealRadio->sendCDMAFeatureCode(serial, featureCode);
}

Return<void> Radio::sendBurstDtmf(int32_t serial, const hidl_string& dtmf, int32_t on,
                                  int32_t off) {
    return mRealRadio->sendBurstDtmf(serial, dtmf, on, off);
}

Return<void> Radio::sendCdmaSms(int32_t serial, const V1_0::CdmaSmsMessage& sms) {
    return mRealRadio->sendCdmaSms(serial, sms);
}

Return<void> Radio::acknowledgeLastIncomingCdmaSms(int32_t serial, const V1_0::CdmaSmsAck& smsAck) {
    return mRealRadio->acknowledgeLastIncomingCdmaSms(serial, smsAck);
}

Return<void> Radio::getGsmBroadcastConfig(int32_t serial) {
    return mRealRadio->getGsmBroadcastConfig(serial);
}

Return<void> Radio::setGsmBroadcastConfig(
    int32_t serial, const hidl_vec<V1_0::GsmBroadcastSmsConfigInfo>& configInfo) {
    return mRealRadio->setGsmBroadcastConfig(serial, configInfo);
}

Return<void> Radio::setGsmBroadcastActivation(int32_t serial, bool activate) {
    return mRealRadio->setGsmBroadcastActivation(serial, activate);
}

Return<void> Radio::getCdmaBroadcastConfig(int32_t serial) {
    return mRealRadio->getCdmaBroadcastConfig(serial);
}

Return<void> Radio::setCdmaBroadcastConfig(
    int32_t serial, const hidl_vec<V1_0::CdmaBroadcastSmsConfigInfo>& configInfo) {
    return mRealRadio->setCdmaBroadcastConfig(serial, configInfo);
}

Return<void> Radio::setCdmaBroadcastActivation(int32_t serial, bool activate) {
    return mRealRadio->setCdmaBroadcastActivation(serial, activate);
}

Return<void> Radio::getCDMASubscription(int32_t serial) {
    return mRealRadio->getCDMASubscription(serial);
}

Return<void> Radio::writeSmsToRuim(int32_t serial, const V1_0::CdmaSmsWriteArgs& cdmaSms) {
    return mRealRadio->writeSmsToRuim(serial, cdmaSms);
}

Return<void> Radio::deleteSmsOnRuim(int32_t serial, int32_t index) {
    return mRealRadio->deleteSmsOnRuim(serial, index);
}

Return<void> Radio::getDeviceIdentity(int32_t serial) {
    return mRealRadio->getDeviceIdentity(serial);
}

Return<void> Radio::exitEmergencyCallbackMode(int32_t serial) {
    return mRealRadio->exitEmergencyCallbackMode(serial);
}

Return<void> Radio::getSmscAddress(int32_t serial) { return mRealRadio->getSmscAddress(serial); }

Return<void> Radio::setSmscAddress(int32_t serial, const hidl_string& smsc) {
    return mRealRadio->setSmscAddress(serial, smsc);
}

Return<void> Radio::reportSmsMemoryStatus(int32_t serial, bool available) {
    return mRealRadio->reportSmsMemoryStatus(serial, available);
}

Return<void> Radio::reportStkServiceIsRunning(int32_t serial) {
    return mRealRadio->reportStkServiceIsRunning(serial);
}

Return<void> Radio::getCdmaSubscriptionSource(int32_t serial) {
    return mRealRadio->getCdmaSubscriptionSource(serial);
}

Return<void> Radio::requestIsimAuthentication(int32_t serial, const hidl_string& challenge) {
    return mRealRadio->requestIsimAuthentication(serial, challenge);
}

Return<void> Radio::acknowledgeIncomingGsmSmsWithPdu(int32_t serial, bool success,
                                                     const hidl_string& ackPdu) {
    return mRealRadio->acknowledgeIncomingGsmSmsWithPdu(serial, success, ackPdu);
}

Return<void> Radio::sendEnvelopeWithStatus(int32_t serial, const hidl_string& contents) {
    return mRealRadio->sendEnvelopeWithStatus(serial, contents);
}

Return<void> Radio::getVoiceRadioTechnology(int32_t serial) {
    return mRealRadio->getVoiceRadioTechnology(serial);
}

Return<void> Radio::getCellInfoList(int32_t serial) { return mRealRadio->getCellInfoList(serial); }

Return<void> Radio::setCellInfoListRate(int32_t serial, int32_t rate) {
    return mRealRadio->setCellInfoListRate(serial, rate);
}

Return<void> Radio::setInitialAttachApn(int32_t serial,
                                        const V1_0::DataProfileInfo& dataProfileInfo,
                                        bool modemCognitive, bool isRoaming) {
    return mRealRadio->setInitialAttachApn(serial, dataProfileInfo, modemCognitive, isRoaming);
}

Return<void> Radio::getImsRegistrationState(int32_t serial) {
    return mRealRadio->getImsRegistrationState(serial);
}

Return<void> Radio::sendImsSms(int32_t serial, const V1_0::ImsSmsMessage& message) {
    return mRealRadio->sendImsSms(serial, message);
}

Return<void> Radio::iccTransmitApduBasicChannel(int32_t serial, const V1_0::SimApdu& message) {
    return mRealRadio->iccTransmitApduBasicChannel(serial, message);
}

Return<void> Radio::iccOpenLogicalChannel(int32_t serial, const hidl_string& aid, int32_t p2) {
    return mRealRadio->iccOpenLogicalChannel(serial, aid, p2);
}

Return<void> Radio::iccCloseLogicalChannel(int32_t serial, int32_t channelId) {
    return mRealRadio->iccCloseLogicalChannel(serial, channelId);
}

Return<void> Radio::iccTransmitApduLogicalChannel(int32_t serial, const V1_0::SimApdu& message) {
    return mRealRadio->iccTransmitApduLogicalChannel(serial, message);
}

Return<void> Radio::nvReadItem(int32_t serial, V1_0::NvItem itemId) {
    return mRealRadio->nvReadItem(serial, itemId);
}

Return<void> Radio::nvWriteItem(int32_t serial, const V1_0::NvWriteItem& item) {
    return mRealRadio->nvWriteItem(serial, item);
}

Return<void> Radio::nvWriteCdmaPrl(int32_t serial, const hidl_vec<uint8_t>& prl) {
    return mRealRadio->nvWriteCdmaPrl(serial, prl);
}

Return<void> Radio::nvResetConfig(int32_t serial, V1_0::ResetNvType resetType) {
    return mRealRadio->nvResetConfig(serial, resetType);
}

Return<void> Radio::setUiccSubscription(int32_t serial, const V1_0::SelectUiccSub& uiccSub) {
    return mRealRadio->setUiccSubscription(serial, uiccSub);
}

Return<void> Radio::setDataAllowed(int32_t serial, bool allow) {
    return mRealRadio->setDataAllowed(serial, allow);
}

Return<void> Radio::getHardwareConfig(int32_t serial) {
    return mRealRadio->getHardwareConfig(serial);
}

Return<void> Radio::requestIccSimAuthentication(int32_t serial, int32_t authContext,
                                                const hidl_string& authData,
                                                const hidl_string& aid) {
    return mRealRadio->requestIccSimAuthentication(serial, authContext, authData, aid);
}

Return<void> Radio::setDataProfile(int32_t serial, const hidl_vec<V1_0::DataProfileInfo>& profiles,
                                   bool isRoaming) {
    return mRealRadio->setDataProfile(serial, profiles, isRoaming);
}

Return<void> Radio::requestShutdown(int32_t serial) { return mRealRadio->requestShutdown(serial); }

Return<void> Radio::getRadioCapability(int32_t serial) {
    return mRealRadio->getRadioCapability(serial);
}

Return<void> Radio::setRadioCapability(int32_t serial, const V1_0::RadioCapability& rc) {
    return mRealRadio->setRadioCapability(serial, rc);
}

Return<void> Radio::startLceService(int32_t serial, int32_t reportInterval, bool pullMode) {
    return mRealRadio->startLceService(serial, reportInterval, pullMode);
}

Return<void> Radio::stopLceService(int32_t serial) { return mRealRadio->stopLceService(serial); }

Return<void> Radio::pullLceData(int32_t serial) { return mRealRadio->pullLceData(serial); }

Return<void> Radio::getModemActivityInfo(int32_t serial) {
    return mRealRadio->getModemActivityInfo(serial);
}

Return<void> Radio::setAllowedCarriers(int32_t serial, bool allAllowed,
                                       const V1_0::CarrierRestrictions& carriers) {
    return mRealRadio->setAllowedCarriers(serial, allAllowed, carriers);
}

Return<void> Radio::getAllowedCarriers(int32_t serial) {
    return mRealRadio->getAllowedCarriers(serial);
}

Return<void> Radio::sendDeviceState(int32_t serial, V1_0::DeviceStateType deviceStateType,
                                    bool state) {
    return mRealRadio->sendDeviceState(serial, deviceStateType, state);
}

Return<void> Radio::setIndicationFilter(int32_t serial,
                                        hidl_bitfield<V1_0::IndicationFilter> indicationFilter) {
    return mRealRadio->setIndicationFilter(serial, indicationFilter);
}

Return<void> Radio::setSimCardPower(int32_t serial, bool powerUp) {
    return mRealRadio->setSimCardPower(serial, powerUp);
}

Return<void> Radio::responseAcknowledgement() { return mRealRadio->responseAcknowledgement(); }

// IRadio 1.1 接口。
Return<void> Radio::setCarrierInfoForImsiEncryption(
    int32_t serial, const V1_1::ImsiEncryptionInfo& imsiEncryptionInfo) {
    return mRealRadio->setCarrierInfoForImsiEncryption(serial, imsiEncryptionInfo);
}

Return<void> Radio::setSimCardPower_1_1(int32_t serial, V1_1::CardPowerState powerUp) {
    return mRealRadio->setSimCardPower_1_1(serial, powerUp);
}

Return<void> Radio::startNetworkScan(int32_t serial, const V1_1::NetworkScanRequest& request) {
    return mRealRadio->startNetworkScan(serial, request);
}

Return<void> Radio::stopNetworkScan(int32_t serial) { return mRealRadio->stopNetworkScan(serial); }

Return<void> Radio::startKeepalive(int32_t serial, const V1_1::KeepaliveRequest& keepalive) {
    return mRealRadio->startKeepalive(serial, keepalive);
}

Return<void> Radio::stopKeepalive(int32_t serial, int32_t sessionHandle) {
    return mRealRadio->stopKeepalive(serial, sessionHandle);
}

// IRadio 1.2 接口。
Return<void> Radio::startNetworkScan_1_2(int32_t serial, const V1_2::NetworkScanRequest& request) {
    return mRealRadio->startNetworkScan_1_2(serial, request);
}

Return<void> Radio::setIndicationFilter_1_2(
    int32_t serial, hidl_bitfield<V1_2::IndicationFilter> indicationFilter) {
    return mRealRadio->setIndicationFilter_1_2(serial, indicationFilter);
}

Return<void> Radio::setSignalStrengthReportingCriteria(int32_t serial, int32_t hysteresisMs,
                                                       int32_t hysteresisDb,
                                                       const hidl_vec<int32_t>& thresholdsDbm,
                                                       V1_2::AccessNetwork accessNetwork) {
    return mRealRadio->setSignalStrengthReportingCriteria(serial, hysteresisMs, hysteresisDb,
                                                          thresholdsDbm, accessNetwork);
}

Return<void> Radio::setLinkCapacityReportingCriteria(
    int32_t serial, int32_t hysteresisMs, int32_t hysteresisDlKbps, int32_t hysteresisUlKbps,
    const hidl_vec<int32_t>& thresholdsDownlinkKbps, const hidl_vec<int32_t>& thresholdsUplinkKbps,
    V1_2::AccessNetwork accessNetwork) {
    return mRealRadio->setLinkCapacityReportingCriteria(serial, hysteresisMs, hysteresisDlKbps,
                                                        hysteresisUlKbps, thresholdsDownlinkKbps,
                                                        thresholdsUplinkKbps, accessNetwork);
}

Return<void> Radio::setupDataCall_1_2(int32_t serial, V1_2::AccessNetwork accessNetwork,
                                      const V1_0::DataProfileInfo& dataProfileInfo,
                                      bool modemCognitive, bool roamingAllowed, bool isRoaming,
                                      V1_2::DataRequestReason reason,
                                      const hidl_vec<hidl_string>& addresses,
                                      const hidl_vec<hidl_string>& dnses) {
    return mRealRadio->setupDataCall_1_2(serial, accessNetwork, dataProfileInfo, modemCognitive,
                                         roamingAllowed, isRoaming, reason, addresses, dnses);
}

Return<void> Radio::deactivateDataCall_1_2(int32_t serial, int32_t cid,
                                           V1_2::DataRequestReason reason) {
    return mRealRadio->deactivateDataCall_1_2(serial, cid, reason);
}

// IRadio 1.3 接口。
static V1_0::RadioResponseInfo unsupported(int32_t serial) {
    return {V1_0::RadioResponseType::SOLICITED, serial, V1_0::RadioError::REQUEST_NOT_SUPPORTED};
}

Return<void> Radio::setSystemSelectionChannels(
    int32_t serial, bool specifyChannels, const hidl_vec<V1_1::RadioAccessSpecifier>& specifiers) {
    if (!mRadioResponse->mRealRadioResponse)
        return Status::fromExceptionCode(Status::EX_ILLEGAL_STATE);
    return mRadioResponse->setSystemSelectionChannelsResponse(unsupported(serial));
}

Return<void> Radio::enableModem(int32_t serial, bool on) {
    if (!mRadioResponse->mRealRadioResponse)
        return Status::fromExceptionCode(Status::EX_ILLEGAL_STATE);
    return mRadioResponse->enableModemResponse(unsupported(serial));
}

Return<void> Radio::getModemStackStatus(int32_t serial) {
    if (!mRadioResponse->mRealRadioResponse)
        return Status::fromExceptionCode(Status::EX_ILLEGAL_STATE);
    return mRadioResponse->getModemStackStatusResponse(unsupported(serial), false);
}

hidl_string getProtocolStringFromInt(const V1_4::PdpProtocolType protocol) {
    const hidl_string protocolStrings[] = {hidl_string("IP"),     hidl_string("IPV6"),
                                           hidl_string("IPV4V6"), hidl_string("PPP"),
                                           hidl_string("NON-IP"), hidl_string("UNSTRUCTURED")};

    if (protocol >= V1_4::PdpProtocolType::IP && protocol <= V1_4::PdpProtocolType::UNSTRUCTURED)
        return protocolStrings[(int)protocol];

    return hidl_string("");
}

V1_0::DataProfileInfo Get1_0DataProfileInfo(const V1_4::DataProfileInfo& dataProfileInfo) {
    V1_0::DataProfileInfo legacyProfile = {};
    legacyProfile.profileId = dataProfileInfo.profileId;
    legacyProfile.apn = dataProfileInfo.apn;
    legacyProfile.protocol = getProtocolStringFromInt(dataProfileInfo.protocol);
    legacyProfile.roamingProtocol = getProtocolStringFromInt(dataProfileInfo.roamingProtocol);
    legacyProfile.authType = dataProfileInfo.authType;
    legacyProfile.user = dataProfileInfo.user;
    legacyProfile.password = dataProfileInfo.password;
    legacyProfile.type = dataProfileInfo.type;
    legacyProfile.maxConnsTime = dataProfileInfo.maxConnsTime;
    legacyProfile.maxConns = dataProfileInfo.maxConns;
    legacyProfile.waitTime = dataProfileInfo.waitTime;
    legacyProfile.enabled = dataProfileInfo.enabled;
    legacyProfile.supportedApnTypesBitmap = dataProfileInfo.supportedApnTypesBitmap;
    legacyProfile.bearerBitmap = dataProfileInfo.bearerBitmap;
    legacyProfile.mtu = dataProfileInfo.mtu;
    legacyProfile.mvnoType = V1_0::MvnoType::NONE;

    return legacyProfile;
}

// IRadio 1.4 接口。
Return<void> Radio::setupDataCall_1_4(int32_t serial, V1_4::AccessNetwork accessNetwork,
                                      const V1_4::DataProfileInfo& dataProfileInfo,
                                      bool roamingAllowed, V1_2::DataRequestReason reason,
                                      const hidl_vec<hidl_string>& addresses,
                                      const hidl_vec<hidl_string>& dnses) {
    return mRealRadio->setupDataCall_1_2(serial, (V1_2::AccessNetwork)accessNetwork,
                                         Get1_0DataProfileInfo(dataProfileInfo),
                                         dataProfileInfo.persistent, roamingAllowed,
                                         mRadioResponse->mDataRoaming, reason, addresses, dnses);
}

Return<void> Radio::setInitialAttachApn_1_4(int32_t serial,
                                            const V1_4::DataProfileInfo& dataProfileInfo) {
    return mRealRadio->setInitialAttachApn(serial, Get1_0DataProfileInfo(dataProfileInfo),
                                           dataProfileInfo.persistent,
                                           mRadioResponse->mDataRoaming);
}

Return<void> Radio::setDataProfile_1_4(int32_t serial,
                                       const hidl_vec<V1_4::DataProfileInfo>& profiles) {
    std::vector<V1_0::DataProfileInfo> legacyProfiles;
    for (const V1_4::DataProfileInfo& profile : profiles) {
        if (profile.persistent) legacyProfiles.push_back(Get1_0DataProfileInfo(profile));
    }

    if (legacyProfiles.size())
        return mRealRadio->setDataProfile(serial, hidl_vec(legacyProfiles),
                                          mRadioResponse->mDataRoaming);

    if (!mRadioResponse->mRealRadioResponse)
        return Status::fromExceptionCode(Status::EX_ILLEGAL_STATE);
    return mRadioResponse->setDataProfileResponse(unsupported(serial));
}

Return<void> Radio::emergencyDial(int32_t serial, const V1_0::Dial& dialInfo,
                                  hidl_bitfield<V1_4::EmergencyServiceCategory> categories,
                                  const hidl_vec<hidl_string>& urns,
                                  V1_4::EmergencyCallRouting routing,
                                  bool hasKnownUserIntentEmergency, bool isTesting) {
    if (!mRadioResponse->mRealRadioResponse)
        return Status::fromExceptionCode(Status::EX_ILLEGAL_STATE);
    return mRadioResponse->emergencyDialResponse(unsupported(serial));
}

Return<void> Radio::startNetworkScan_1_4(int32_t serial, const V1_2::NetworkScanRequest& request) {
    return mRealRadio->startNetworkScan_1_2(serial, request);
}

Return<void> Radio::getPreferredNetworkTypeBitmap(int32_t serial) {
    return mRealRadio->getPreferredNetworkType(serial);
}

Return<void> Radio::setPreferredNetworkTypeBitmap(
    int32_t serial, hidl_bitfield<V1_4::RadioAccessFamily> networkTypeBitmap) {
    if (networkTypeBitmap & GSMBITS) networkTypeBitmap |= GSMBITS;
    if (networkTypeBitmap & CDMABITS) networkTypeBitmap |= CDMABITS;
    if (networkTypeBitmap & EVDOBITS) networkTypeBitmap |= EVDOBITS;
    if (networkTypeBitmap & WCDMABITS) networkTypeBitmap |= WCDMABITS;
    if (networkTypeBitmap & LTEBITS) networkTypeBitmap |= LTEBITS;

    V1_0::PreferredNetworkType nwType;
    switch (networkTypeBitmap) {
        case (GSMBITS | WCDMABITS):
            nwType = V1_0::PreferredNetworkType::GSM_WCDMA_AUTO;
            break;
        case GSMBITS:
            nwType = V1_0::PreferredNetworkType::GSM_ONLY;
            break;
        case WCDMABITS:
            nwType = V1_0::PreferredNetworkType::WCDMA;
            break;
        case (CDMABITS | EVDOBITS):
            nwType = V1_0::PreferredNetworkType::CDMA_EVDO_AUTO;
            break;
        case CDMABITS:
            nwType = V1_0::PreferredNetworkType::CDMA_ONLY;
            break;
        case EVDOBITS:
            nwType = V1_0::PreferredNetworkType::EVDO_ONLY;
            break;
        case (GSMBITS | WCDMABITS | CDMABITS | EVDOBITS):
            nwType = V1_0::PreferredNetworkType::GSM_WCDMA_CDMA_EVDO_AUTO;
            break;
        case (LTEBITS | CDMABITS | EVDOBITS):
            nwType = V1_0::PreferredNetworkType::LTE_CDMA_EVDO;
            break;
        case (LTEBITS | GSMBITS | WCDMABITS):
            nwType = V1_0::PreferredNetworkType::LTE_GSM_WCDMA;
            break;
        case (LTEBITS | CDMABITS | EVDOBITS | GSMBITS | WCDMABITS):
            nwType = V1_0::PreferredNetworkType::LTE_CMDA_EVDO_GSM_WCDMA;
            break;
        case LTEBITS:
            nwType = V1_0::PreferredNetworkType::LTE_ONLY;
            break;
        case (LTEBITS | WCDMABITS):
            nwType = V1_0::PreferredNetworkType::LTE_WCDMA;
            break;
        case TDSCDMABIT:
            nwType = V1_0::PreferredNetworkType::TD_SCDMA_ONLY;
            break;
        case (TDSCDMABIT | WCDMABITS):
            nwType = V1_0::PreferredNetworkType::TD_SCDMA_WCDMA;
            break;
        case (TDSCDMABIT | LTEBITS):
            nwType = V1_0::PreferredNetworkType::TD_SCDMA_LTE;
            break;
        case (TDSCDMABIT | GSMBITS):
            nwType = V1_0::PreferredNetworkType::TD_SCDMA_GSM;
            break;
        case (TDSCDMABIT | GSMBITS | LTEBITS):
            nwType = V1_0::PreferredNetworkType::TD_SCDMA_GSM_LTE;
            break;
        case (TDSCDMABIT | GSMBITS | WCDMABITS):
            nwType = V1_0::PreferredNetworkType::TD_SCDMA_GSM_WCDMA;
            break;
        case (TDSCDMABIT | WCDMABITS | LTEBITS):
            nwType = V1_0::PreferredNetworkType::TD_SCDMA_WCDMA_LTE;
            break;
        case (TDSCDMABIT | GSMBITS | WCDMABITS | LTEBITS):
            nwType = V1_0::PreferredNetworkType::TD_SCDMA_GSM_WCDMA_LTE;
            break;
        case (TDSCDMABIT | GSMBITS | WCDMABITS | CDMABITS | EVDOBITS):
            nwType = V1_0::PreferredNetworkType::TD_SCDMA_GSM_WCDMA_CDMA_EVDO_AUTO;
            break;
        case (TDSCDMABIT | LTEBITS | CDMABITS | EVDOBITS | GSMBITS | WCDMABITS):
            nwType = V1_0::PreferredNetworkType::TD_SCDMA_LTE_CDMA_EVDO_GSM_WCDMA;
            break;
        default:
            nwType = V1_0::PreferredNetworkType::LTE_CMDA_EVDO_GSM_WCDMA;
    }
    return mRealRadio->setPreferredNetworkType(serial, nwType);
}

Return<void> Radio::setAllowedCarriers_1_4(int32_t serial,
                                           const V1_4::CarrierRestrictionsWithPriority& carriers,
                                           V1_4::SimLockMultiSimPolicy multiSimPolicy) {
    bool isAllCarriersAllowed = carriers.allowedCarriers.size() == 0 &&
                                carriers.excludedCarriers.size() == 0 &&
                                !carriers.allowedCarriersPrioritized;

    bool supported = (isAllCarriersAllowed || (carriers.excludedCarriers.size() == 0 &&
                                               carriers.allowedCarriersPrioritized)) &&
                     multiSimPolicy == V1_4::SimLockMultiSimPolicy::NO_MULTISIM_POLICY;

    if (supported) {
        V1_0::CarrierRestrictions legacyCarriers = {};
        legacyCarriers.allowedCarriers = carriers.allowedCarriers;
        return mRealRadio->setAllowedCarriers(serial, isAllCarriersAllowed, legacyCarriers);
    }

    if (!mRadioResponse->mRealRadioResponse)
        return Status::fromExceptionCode(Status::EX_ILLEGAL_STATE);
    return mRadioResponse->setAllowedCarriersResponse_1_4(unsupported(serial));
}

Return<void> Radio::getAllowedCarriers_1_4(int32_t serial) {
    return mRealRadio->getAllowedCarriers(serial);
}

Return<void> Radio::getSignalStrength_1_4(int32_t serial) {
    return mRealRadio->getSignalStrength(serial);
}

}
