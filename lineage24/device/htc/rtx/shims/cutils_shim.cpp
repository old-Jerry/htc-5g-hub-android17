// 为 API 28 闭源组件（libbinder_v28 / audio.primary.msmnile / libgps.utils）提供旧版 libcutils 符号。
#include <pthread.h>
#include <stdint.h>
#include <unistd.h>

#include <processgroup/processgroup.h>

extern "C" {

typedef void (*thread_store_destruct_t)(void* value);

typedef struct {
    pthread_mutex_t lock;
    int has_tls;
    pthread_key_t tls;
} thread_store_t;

void* thread_store_get(thread_store_t* store) {
    if (!store || !store->has_tls) {
        return nullptr;
    }
    return pthread_getspecific(store->tls);
}

void thread_store_set(thread_store_t* store, void* value, thread_store_destruct_t destroy) {
    if (!store) {
        return;
    }
    pthread_mutex_lock(&store->lock);
    if (!store->has_tls) {
        if (pthread_key_create(&store->tls, destroy) != 0) {
            pthread_mutex_unlock(&store->lock);
            return;
        }
        store->has_tls = 1;
    }
    pthread_mutex_unlock(&store->lock);
    pthread_setspecific(store->tls, value);
}

int set_sched_policy(int tid, int policy) {
    if (tid == 0) {
        tid = gettid();
    }
    // 映射旧版 SchedPolicy 枚举到新版 task_profiles，失败时保持非致命返回 0。
    const char* profile = (policy == 0 || policy == 2) ? "CPUSET_SP_BACKGROUND" : "CPUSET_SP_FOREGROUND";
    SetTaskProfiles(tid, {profile}, false);
    return 0;
}

int get_sched_policy(int /*tid*/, int* policy) {
    if (policy) {
        *policy = 1; // SP_FOREGROUND
    }
    return 0;
}

const char* get_sched_policy_name(int policy) {
    switch (policy) {
        case 0:
            return "bg";
        case 1:
            return "fg";
        case 2:
            return "system";
        case 3:
            return "audio-app";
        case 4:
            return "audio-sys";
        default:
            return "fg";
    }
}

} // extern "C"
