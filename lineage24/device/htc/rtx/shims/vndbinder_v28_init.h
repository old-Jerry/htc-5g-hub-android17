// 初始化隔离的 API 28 libbinder_v28.so 实例，使其绑定 /dev/vndbinder 并启动工作线程池。
#pragma once

#include <cstddef>
#include <dlfcn.h>
#include <log/log.h>

namespace rtx {

// 保持非平凡析构与拷贝构造，遵循 AAPCS64 以 x8 传递 sp<ProcessState> 返回缓冲区地址。
struct V28Sp {
    void* ptr = nullptr;
    V28Sp() = default;
    V28Sp(const V28Sp& other) : ptr(other.ptr) {}
    ~V28Sp() { asm volatile("" : : "r"(ptr) : "memory"); }
};

inline void initVndBinderV28(size_t maxThreads = 4, bool startPool = true) {
    void* handle = dlopen("libbinder_v28.so", RTLD_NOW | RTLD_LOCAL);
    if (!handle) {
        ALOGW("未加载 libbinder_v28.so: %s", dlerror());
        return;
    }
    using InitFn = V28Sp (*)(const char*);
    using SetMaxFn = int (*)(void*, size_t);
    using StartFn = void (*)(void*);

    auto initFn = reinterpret_cast<InitFn>(
            dlsym(handle, "_ZN7android12ProcessState14initWithDriverEPKc"));
    auto setMaxFn = reinterpret_cast<SetMaxFn>(
            dlsym(handle, "_ZN7android12ProcessState27setThreadPoolMaxThreadCountEm"));
    auto startFn = reinterpret_cast<StartFn>(
            dlsym(handle, "_ZN7android12ProcessState15startThreadPoolEv"));

    if (!initFn) {
        ALOGE("libbinder_v28.so 缺少 ProcessState::initWithDriver 符号");
        return;
    }
    V28Sp proc = initFn("/dev/vndbinder");
    if (proc.ptr) {
        if (setMaxFn && maxThreads > 0) {
            setMaxFn(proc.ptr, maxThreads);
        }
        if (startPool && startFn) {
            startFn(proc.ptr);
        }
        ALOGI("已完成 libbinder_v28.so (/dev/vndbinder, threads=%zu) 初始化", maxThreads);
    }
}

}  // namespace rtx
