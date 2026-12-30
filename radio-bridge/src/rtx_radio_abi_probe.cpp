// SPDX-License-Identifier: Apache-2.0
#include <android/binder_ibinder.h>
#include <android/binder_parcel.h>
#include <android/binder_status.h>
#include <dlfcn.h>

#include <cstdio>
#include <memory>
#include <string>

namespace {

constexpr const char* kServices[] = {
    "android.hardware.radio.config.IRadioConfig/default",
    "android.hardware.radio.modem.IRadioModem/slot1",
    "android.hardware.radio.sim.IRadioSim/slot1",
    "android.hardware.radio.network.IRadioNetwork/slot1",
    "android.hardware.radio.data.IRadioData/slot1",
    "android.hardware.radio.voice.IRadioVoice/slot1",
    "android.hardware.radio.messaging.IRadioMessaging/slot1",
};

constexpr transaction_code_t kGetVersion = LAST_CALL_TRANSACTION;
constexpr transaction_code_t kGetHash = LAST_CALL_TRANSACTION - 1;
using Parcel = std::unique_ptr<AParcel, decltype(&AParcel_delete)>;
using CheckService = AIBinder* (*)(const char*);
using IsDeclared = bool (*)(const char*);

binder_status_t call(AIBinder* binder, transaction_code_t code, Parcel& reply) {
    AParcel* request = nullptr;
    binder_status_t result = AIBinder_prepareTransaction(binder, &request);
    if (result != STATUS_OK) return result;
    AParcel* output = nullptr;
    result = AIBinder_transact(binder, code, &request, &output, 0);
    reply.reset(output);
    if (result != STATUS_OK) return result;

    AStatus* status = nullptr;
    result = AParcel_readStatusHeader(reply.get(), &status);
    if (result != STATUS_OK) return result;
    const bool ok = AStatus_isOk(status);
    AStatus_delete(status);
    return ok ? STATUS_OK : STATUS_FAILED_TRANSACTION;
}

bool probe(const char* name, CheckService check, IsDeclared declared) {
    const bool exists = declared(name);
    std::printf("%s declared=%s", name, exists ? "yes" : "no");
    std::unique_ptr<AIBinder, decltype(&AIBinder_decStrong)> binder(check(name), AIBinder_decStrong);
    if (!binder) {
        std::puts(" service=unavailable");
        return false;
    }

    const std::string descriptor = std::string(name).substr(0, std::string(name).find('/'));
    const AIBinder_Class* type = AIBinder_Class_define(
        descriptor.c_str(), [](void*) -> void* { return nullptr; }, [](void*) {},
        [](AIBinder*, transaction_code_t, const AParcel*, AParcel*) -> binder_status_t {
            return STATUS_UNKNOWN_TRANSACTION;
        });
    if (!type || !AIBinder_associateClass(binder.get(), type)) {
        std::puts(" service=descriptor-mismatch");
        return false;
    }

    Parcel reply(nullptr, AParcel_delete);
    int32_t version = 0;
    char hash[128] = {};
    binder_status_t result = call(binder.get(), kGetVersion, reply);
    if (result == STATUS_OK) result = AParcel_readInt32(reply.get(), &version);
    if (result == STATUS_OK) result = call(binder.get(), kGetHash, reply);
    if (result == STATUS_OK) {
        result = AParcel_readString(reply.get(), hash, [](void* data, int32_t length, char** out) {
            if (length < 1 || length > 128) return false;
            *out = static_cast<char*>(data);
            return true;
        });
    }
    if (result != STATUS_OK) {
        std::printf(" service=error status=%d\n", result);
        return false;
    }
    std::printf(" service=available version=%d hash=%s\n", version, hash);
    return exists;
}

}  // 命名空间

int main() {
    // Android 的服务管理 API 由平台库导出，r30 的公开 NDK 头文件没有声明它。
    void* library = dlopen("libbinder_ndk.so", RTLD_NOW | RTLD_LOCAL);
    if (!library) {
        std::fprintf(stderr, "libbinder_ndk: %s\n", dlerror());
        return 2;
    }
    const auto check = reinterpret_cast<CheckService>(dlsym(library, "AServiceManager_checkService"));
    const auto declared = reinterpret_cast<IsDeclared>(dlsym(library, "AServiceManager_isDeclared"));
    if (!check || !declared) {
        std::fputs("Missing Android platform service manager APIs\n", stderr);
        return 2;
    }
    bool allAvailable = true;
    for (const char* name : kServices) {
        if (!probe(name, check, declared)) allAvailable = false;
    }
    return allAvailable ? 0 : 1;
}
