// HTC 5G Hub (rtx) 显示合成器宿主服务：同时初始化原生与 v28 的 /dev/vndbinder 线程池，供 display.qservice 注册与响应。
#define LOG_TAG "ComposerHalRtx"

#include <sched.h>

#include <android/hardware/graphics/composer/2.2/IComposer.h>
#include <binder/ProcessState.h>
#include <composer-passthrough/2.2/HwcLoader.h>
#include <hidl/HidlTransportSupport.h>
#include <log/log.h>

#include "../shims/vndbinder_v28_init.h"

using android::hardware::graphics::composer::V2_2::IComposer;
using android::hardware::graphics::composer::V2_2::passthrough::HwcLoader;

int main() {
    // 先初始化原厂 hwcomposer.msmnile.so -> libqservice.so 依赖的 libbinder_v28.so (/dev/vndbinder)
    rtx::initVndBinderV28(4, true);

    // 同步初始化当前宿主进程的原生 vndbinder
    android::ProcessState::initWithDriver("/dev/vndbinder");
    android::ProcessState::self()->setThreadPoolMaxThreadCount(4);
    android::ProcessState::self()->startThreadPool();

    struct sched_param param = {0};
    param.sched_priority = 2;
    if (sched_setscheduler(0, SCHED_FIFO | SCHED_RESET_ON_FORK, &param) != 0) {
        ALOGW("设置 SCHED_FIFO 失败: %d", errno);
    }

    android::hardware::configureRpcThreadpool(4, true /* callerWillJoin */);

    android::sp<IComposer> composer = HwcLoader::load();
    if (composer == nullptr) {
        ALOGE("加载 hwcomposer.msmnile.so 失败");
        return 1;
    }
    if (composer->registerAsService() != android::NO_ERROR) {
        ALOGE("注册 IComposer@2.2 服务失败");
        return 1;
    }

    android::hardware::joinRpcThreadpool();
    ALOGE("Composer 服务异常退出");
    return 1;
}
