/* SPDX-License-Identifier: GPL-3.0-only */
#ifndef ZOVLINT_SYNTAX_H
#define ZOVLINT_SYNTAX_H

#include <stdio.h>
#include <stdlib.h>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#include <sys/stat.h>
#include <windows.h>
#else
#include <unistd.h>
#endif

/* Temporary report files are the transport boundary for the shell-free
 * compiler invocation. Protocol parsing remains in the Zov application. */
static inline int zovlint_make_temp(char *path, size_t cap,
                                    const char *prefix)
{
#ifdef _WIN32
    char directory[MAX_PATH];
    DWORD length = GetTempPathA((DWORD)sizeof(directory), directory);
    if (length == 0 || length >= sizeof(directory))
        return -1;
    int written = snprintf(path, cap, "%s%sXXXXXX", directory, prefix);
    if (written < 0 || (size_t)written >= cap || !_mktemp(path))
        return -1;
    return _open(path, _O_CREAT | _O_EXCL | _O_RDWR | _O_BINARY | _O_NOINHERIT,
                 _S_IREAD | _S_IWRITE);
#else
    const char *directory = getenv("TMPDIR");
    if (directory == NULL || directory[0] == '\0')
        directory = "/tmp";
    int written = snprintf(path, cap, "%s/%sXXXXXX", directory, prefix);
    if (written < 0 || (size_t)written >= cap)
        return -1;
    return mkstemp(path);
#endif
}

static inline void zovlint_close_temp(int fd)
{
#ifdef _WIN32
    _close(fd);
#else
    close(fd);
#endif
}

static inline void zovlint_remove_temp(const char *path)
{
#ifdef _WIN32
    _unlink(path);
#else
    unlink(path);
#endif
}

#endif
