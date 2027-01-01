// 为 API 28 闭源组件（health@2.0-service / libOmxSwVencMpeg4.so）提供已移除的 libbase、String8 与 GraphicBuffer 重载符号。
#include <cctype>
#include <errno.h>
#include <stdint.h>
#include <unistd.h>

#include <new>
#include <string>

#include <ui/GraphicBuffer.h>
#include <utils/Errors.h>
#include <utils/String8.h>

namespace android {
namespace base {

bool WriteStringToFd(const std::string& content, int fd) {
    const char* p = content.data();
    size_t left = content.size();
    while (left > 0) {
        ssize_t n = TEMP_FAILURE_RETRY(::write(fd, p, left));
        if (n < 0) {
            return false;
        }
        p += n;
        left -= static_cast<size_t>(n);
    }
    return true;
}

std::string Trim(const std::string& s) {
    size_t start = 0;
    while (start < s.size() && std::isspace(static_cast<unsigned char>(s[start]))) {
        ++start;
    }
    size_t end = s.size();
    while (end > start && std::isspace(static_cast<unsigned char>(s[end - 1]))) {
        --end;
    }
    return s.substr(start, end - start);
}

}  // namespace base
}  // namespace android

extern "C" {

// android::String8::String8(android::String8::StaticLinkage)
void _ZN7android7String8C1ENS0_13StaticLinkageE(void* self) {
    new (self) android::String8();
}

// android::GraphicBuffer::lock(uint32_t inUsage, void** vaddr)
android::status_t _ZN7android13GraphicBuffer4lockEjPPv(
        android::GraphicBuffer* self, uint32_t inUsage, void** vaddr) {
    return self->lock(inUsage, vaddr, nullptr, nullptr);
}

} // extern "C"
