/* SPDX-License-Identifier: GPL-3.0-only */
#ifndef ZOVLINT_PROCESS_H
#define ZOVLINT_PROCESS_H

#include <stddef.h>
#include <stdlib.h>
#include <string.h>

#ifndef ZOVLINT_TIMEOUT_MS
#define ZOVLINT_TIMEOUT_MS 30000
#endif
#ifndef ZOVLINT_REPORT_LIMIT
#define ZOVLINT_REPORT_LIMIT (64u * 1024u * 1024u)
#endif

#ifdef _WIN32
#include <io.h>
#include <windows.h>

/* Quote one complete argument using the Windows CRT backslash rules. */
static inline int zovlint_quote_arg(char *out, size_t cap, const char *arg,
                                    size_t *used)
{
    size_t n = *used;
#define ZOVLINT_PUT(c) do { if (n + 1 >= cap) return -1; out[n++] = (c); } while (0)
    if (n) ZOVLINT_PUT(' ');
    ZOVLINT_PUT('"');
    while (*arg) {
        size_t slashes = 0;
        while (*arg == '\\') { ++slashes; ++arg; }
        if (*arg == '"' || !*arg) {
            for (size_t i = 0; i < slashes; ++i) ZOVLINT_PUT('\\');
        }
        for (size_t i = 0; i < slashes; ++i) ZOVLINT_PUT('\\');
        if (*arg == '"') ZOVLINT_PUT('\\');
        if (*arg) ZOVLINT_PUT(*arg++);
    }
    ZOVLINT_PUT('"');
#undef ZOVLINT_PUT
    out[n] = '\0';
    *used = n;
    return 0;
}

static inline int zovlint_spawn(char *const argv[], int fd)
{
    char cmd[32768];
    size_t n = 0;
    for (size_t i = 0; argv[i]; ++i)
        if (zovlint_quote_arg(cmd, sizeof(cmd), argv[i], &n)) return -1;
    HANDLE out = (HANDLE)_get_osfhandle(fd), child_out;
    if (out == INVALID_HANDLE_VALUE || !DuplicateHandle(GetCurrentProcess(), out,
        GetCurrentProcess(), &child_out, 0, TRUE, DUPLICATE_SAME_ACCESS)) return -1;
    STARTUPINFOA si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    ZeroMemory(&pi, sizeof(pi));
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdOutput = child_out;
    si.hStdError = GetStdHandle(STD_ERROR_HANDLE);
    si.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
    BOOL ok = CreateProcessA(NULL, cmd, NULL, NULL, TRUE, CREATE_NO_WINDOW,
                             NULL, NULL, &si, &pi);
    CloseHandle(child_out);
    if (!ok) return -1;
    DWORD start = GetTickCount();
    int result = -1;
    for (;;) {
        DWORD wait = WaitForSingleObject(pi.hProcess, 20);
        LARGE_INTEGER size;
        int bounded = GetFileSizeEx(out, &size) && size.QuadPart <= ZOVLINT_REPORT_LIMIT;
        if (wait == WAIT_OBJECT_0) {
            DWORD code;
            if (bounded && GetExitCodeProcess(pi.hProcess, &code) && !code) result = 0;
            break;
        }
        if (!bounded || wait != WAIT_TIMEOUT || GetTickCount() - start >= ZOVLINT_TIMEOUT_MS) {
            TerminateProcess(pi.hProcess, 1);
            WaitForSingleObject(pi.hProcess, INFINITE);
            break;
        }
    }
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return result;
}
#else
#include <errno.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

extern char **environ;

static inline long long zovlint_millis(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) return -1;
    return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

static inline int zovlint_spawn(char *const argv[], int fd)
{
    long long start = zovlint_millis();
    posix_spawn_file_actions_t actions;
    if (start < 0 || posix_spawn_file_actions_init(&actions)) return -1;
    pid_t pid;
    int rc = posix_spawn_file_actions_adddup2(&actions, fd, STDOUT_FILENO);
    if (!rc && fd != STDOUT_FILENO)
        rc = posix_spawn_file_actions_addclose(&actions, fd);
    if (!rc) rc = posix_spawnp(&pid, argv[0], &actions, NULL, argv, environ);
    posix_spawn_file_actions_destroy(&actions);
    if (rc) return -1;

    int status;
    for (;;) {
        struct stat st;
        pid_t done = waitpid(pid, &status, WNOHANG);
        if (done < 0) {
            if (errno == EINTR) continue;
            return -1;
        }
        int bounded = !fstat(fd, &st) && st.st_size <= (off_t)ZOVLINT_REPORT_LIMIT;
        if (done == pid)
            return bounded && WIFEXITED(status) && !WEXITSTATUS(status) ? 0 : -1;
        long long now = zovlint_millis();
        if (!bounded || now < 0 || now - start >= ZOVLINT_TIMEOUT_MS) {
            kill(pid, SIGKILL);
            while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {}
            return -1;
        }
        (void)poll(NULL, 0, 5);
    }
}
#endif

/* Both modes write only a versioned report to the fresh descriptor. */
static inline int zovlint_run(const char *compiler, const char *path,
                              int report_fd, int semantic)
{
    char *prefixed = NULL;
    if (semantic && path[0] == '-') {
        prefixed = malloc(strlen(path) + 3);
        if (!prefixed) return -1;
        strcpy(prefixed, "./");
        strcat(prefixed, path);
        path = prefixed;
    }
    char *argv[] = { (char *)compiler, semantic ? "--check" : "syntax",
                     semantic ? "--test" : "--view-v3",
                     semantic ? "--analysis-v1" : "--input", (char *)path, NULL };
    int rc = zovlint_spawn(argv, report_fd);
    free(prefixed);
    return rc;
}

#endif
