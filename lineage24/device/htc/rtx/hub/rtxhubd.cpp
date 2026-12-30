// 只接收主用户专属应用域的请求；单进程串行执行，避免两个规则集交错提交。
#include <cerrno>
#include <cstdlib>
#include <cstring>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>

static bool authorized(int fd) {
    ucred peer{};
    socklen_t len = sizeof(peer);
    if (getsockopt(fd, SOL_SOCKET, SO_PEERCRED, &peer, &len) ||
        peer.uid < 10000 || peer.uid >= 20000) return false;
    char context[256]{};
    len = sizeof(context) - 1;
    constexpr char domain[] = "u:r:rtxhub_app:s0";
    return !getsockopt(fd, SOL_SOCKET, SO_PEERSEC, context, &len) &&
           !strncmp(context, domain, sizeof(domain) - 1) &&
           (context[sizeof(domain) - 1] == ':' || context[sizeof(domain) - 1] == 0);
}

int main() {
    const char* socketFd = getenv("ANDROID_SOCKET_rtxhub");
    if (!socketFd) return 1;
    int listener = atoi(socketFd);
    if (listen(listener, 4)) return 1;
    for (;;) {
        int client = accept4(listener, nullptr, nullptr, SOCK_CLOEXEC);
        if (client < 0) {
            if (errno == EINTR) continue;
            return 1;
        }
        if (!authorized(client)) {
            close(client);
            continue;
        }
        pid_t pid = fork();
        if (!pid) {
            alarm(8);
            close(listener);
            if (dup2(client, STDIN_FILENO) < 0 || dup2(client, STDOUT_FILENO) < 0) _exit(1);
            close(client);
            execl("/system/bin/sh", "sh", "/system/bin/rtx-hub", nullptr);
            _exit(1);
        }
        close(client);
        if (pid > 0) while (waitpid(pid, nullptr, 0) < 0 && errno == EINTR) {}
    }
}
