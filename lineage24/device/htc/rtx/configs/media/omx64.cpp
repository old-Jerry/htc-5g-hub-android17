// 仅注册 64 位进程中的 OMX 工厂与组件目录。实际码流能力由板端验证。
#include <binder/ProcessState.h>
#include <csignal>
#include <hidl/HidlTransportSupport.h>
#include <media/stagefright/omx/1.0/Omx.h>
#include <media/stagefright/omx/1.0/OmxStore.h>
#include "minijail.h"

#include "../../shims/vndbinder_v28_init.h"

int main() {
    using namespace android;
    using namespace android::hardware::media::omx::V1_0;
    signal(SIGPIPE, SIG_IGN);
    // 在启用 seccomp 沙箱前预先为 libOmxVpp.so 等组件初始化隔离的 libbinder_v28.so (/dev/vndbinder)
    rtx::initVndBinderV28(4, true);
    SetUpMinijail("/system/etc/seccomp_policy/mediacodec.policy",
                  "/vendor/etc/seccomp_policy/mediacodec.policy");
    ProcessState::initWithDriver("/dev/vndbinder");
    ProcessState::self()->startThreadPool();
    hardware::configureRpcThreadpool(8, true);
    sp<IOmx> codec = new implementation::Omx();
    sp<IOmxStore> store = new implementation::OmxStore(codec);
    if (codec->registerAsService() != OK || store->registerAsService() != OK) return 1;
    hardware::joinRpcThreadpool();
    return 1;
}
