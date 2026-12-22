/* SPDX-License-Identifier: GPL-3.0-only */
#ifndef ZOVLINT_REPLACE_H
#define ZOVLINT_REPLACE_H

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* The caller retains both snapshots, the path and the temporary path buffer
 * until commit or discard. All file handles and cleanup belong to this unit. */
#ifdef _WIN32
#include <io.h>
#include <windows.h>
typedef HANDLE zovlint_file;
#define ZOVLINT_INVALID INVALID_HANDLE_VALUE
#define zovlint_close CloseHandle
#define zovlint_unlink DeleteFileA
#else
#include <errno.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
typedef int zovlint_file;
#define ZOVLINT_INVALID (-1)
#define zovlint_close close
#define zovlint_unlink unlink
#endif

typedef struct {
    const char *path;
    char *temp;
    const void *before, *after;
    size_t before_len, after_len;
    zovlint_file original, staged;
} zovlint_transaction;

#ifdef _WIN32
static inline int zovlint_same_regular(zovlint_file file, const char *path)
{
    BY_HANDLE_FILE_INFORMATION opened, current;
    HANDLE named = CreateFileA(path, 0, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                               NULL, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT, NULL);
    if (named == INVALID_HANDLE_VALUE) return 0;
    int ok = GetFileType(file) == FILE_TYPE_DISK &&
             GetFileInformationByHandle(file, &opened) &&
             GetFileInformationByHandle(named, &current) &&
             !(current.dwFileAttributes & (FILE_ATTRIBUTE_REPARSE_POINT |
                                            FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_READONLY)) &&
             current.nNumberOfLinks == 1 &&
             current.dwVolumeSerialNumber == opened.dwVolumeSerialNumber &&
             current.nFileIndexHigh == opened.nFileIndexHigh &&
             current.nFileIndexLow == opened.nFileIndexLow;
    CloseHandle(named);
    return ok;
}

static inline int zovlint_acquire(zovlint_transaction *txn)
{
    OVERLAPPED lock = {0};
    txn->original = CreateFileA(txn->path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_DELETE,
                                NULL, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT, NULL);
    return txn->original != INVALID_HANDLE_VALUE &&
           LockFileEx(txn->original, LOCKFILE_EXCLUSIVE_LOCK | LOCKFILE_FAIL_IMMEDIATELY,
                      0, 1, 0, &lock);
}

static inline int zovlint_save_temp(zovlint_transaction *txn, size_t cap)
{
    (void)cap;
    if (!_mktemp(txn->temp)) return 0;
    txn->staged = CreateFileA(txn->temp, GENERIC_READ | GENERIC_WRITE,
                              FILE_SHARE_READ | FILE_SHARE_DELETE, NULL, CREATE_NEW,
                              FILE_ATTRIBUTE_NORMAL, NULL);
    DWORD written;
    return txn->staged != INVALID_HANDLE_VALUE && txn->after_len <= MAXDWORD &&
           WriteFile(txn->staged, txn->after, (DWORD)txn->after_len, &written, NULL) &&
           written == txn->after_len && FlushFileBuffers(txn->staged);
}
#else
static inline int zovlint_same_regular(zovlint_file file, const char *path)
{
    struct stat opened, current;
    return !fstat(file, &opened) && !lstat(path, &current) &&
           S_ISREG(current.st_mode) && current.st_nlink == 1 &&
           current.st_dev == opened.st_dev && current.st_ino == opened.st_ino;
}

static inline int zovlint_acquire(zovlint_transaction *txn)
{
    struct stat st;
    struct flock lock = {0};
    lock.l_type = F_WRLCK;
    lock.l_whence = SEEK_SET;
    if (lstat(txn->path, &st) || !S_ISREG(st.st_mode) || st.st_nlink != 1) return 0;
    int flags = O_RDWR | O_NONBLOCK | O_CLOEXEC;
#ifdef O_NOFOLLOW
    flags |= O_NOFOLLOW;
#endif
    txn->original = open(txn->path, flags);
    return txn->original >= 0 && !fstat(txn->original, &st) && S_ISREG(st.st_mode) &&
           st.st_uid == geteuid() && (st.st_mode & 0222) &&
           !(st.st_mode & (S_ISUID | S_ISGID)) &&
           !fcntl(txn->original, F_SETLK, &lock);
}

static inline int zovlint_save_temp(zovlint_transaction *txn, size_t cap)
{
    (void)cap;
    txn->staged = mkstemp(txn->temp);
    if (txn->staged < 0 || fcntl(txn->staged, F_SETFD, FD_CLOEXEC) < 0) return 0;
    size_t off = 0;
    while (off < txn->after_len) {
        ssize_t n = write(txn->staged, (const char *)txn->after + off, txn->after_len - off);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return 0;
        off += (size_t)n;
    }
    return fsync(txn->staged) == 0;
}
#endif

/* Retain the original identity across baseline analysis. Do not lock yet:
 * the compiler still needs to read this path on Windows. */
static inline void *zovlint_watch(const char *path)
{
    zovlint_file *file = malloc(sizeof(*file));
    if (!file) return NULL;
#ifdef _WIN32
    *file = CreateFileA(path, 0, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                        NULL, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT, NULL);
#else
    int flags = O_RDONLY | O_NONBLOCK | O_CLOEXEC;
#ifdef O_NOFOLLOW
    flags |= O_NOFOLLOW;
#endif
    *file = open(path, flags);
#endif
    if (*file != ZOVLINT_INVALID && zovlint_same_regular(*file, path)) return file;
    if (*file != ZOVLINT_INVALID) zovlint_close(*file);
    free(file);
    return NULL;
}

static inline void zovlint_unwatch(void *identity)
{
    if (identity) zovlint_close(*(zovlint_file *)identity);
    free(identity);
}

static inline int zovlint_matches(zovlint_file file, const char *path,
                                  const void *bytes, size_t len)
{
    if (!zovlint_same_regular(file, path)) return 0;
#ifdef _WIN32
    LARGE_INTEGER zero = {0};
    if (!SetFilePointerEx(file, zero, NULL, FILE_BEGIN)) return 0;
#else
    if (lseek(file, 0, SEEK_SET) < 0) return 0;
#endif
    unsigned char buf[8192];
    size_t off = 0;
    for (;;) {
#ifdef _WIN32
        DWORD got;
        if (!ReadFile(file, buf, sizeof(buf), &got, NULL)) return 0;
#else
        ssize_t got = read(file, buf, sizeof(buf));
        if (got < 0 && errno == EINTR) continue;
        if (got < 0) return 0;
#endif
        if (!got) return off == len;
        if ((size_t)got > len - off || memcmp(buf, (const char *)bytes + off, (size_t)got))
            return 0;
        off += (size_t)got;
    }
}

static inline void zovlint_discard(void *opaque)
{
    zovlint_transaction *txn = opaque;
    if (!txn) return;
    if (txn->staged != ZOVLINT_INVALID) {
        /* Never remove a file another writer substituted at the temp name. */
        if (zovlint_same_regular(txn->staged, txn->temp)) zovlint_unlink(txn->temp);
        zovlint_close(txn->staged);
    }
    if (txn->original != ZOVLINT_INVALID) zovlint_close(txn->original);
    free(txn);
}

static inline void *zovlint_stage(const char *path, const void *before, size_t before_len,
                                  const void *after, size_t after_len,
                                  char *candidate_path, size_t cap, const void *identity)
{
    zovlint_transaction *txn = calloc(1, sizeof(*txn));
    if (!txn) return NULL;
    txn->path = path;
    txn->temp = candidate_path;
    txn->original = txn->staged = ZOVLINT_INVALID;
    txn->before = before;
    txn->before_len = before_len;
    txn->after = after;
    txn->after_len = after_len;
    int size = snprintf(candidate_path, cap, "%s.zovlint-XXXXXX", path);
    if (size < 0 || (size_t)size >= cap || !zovlint_acquire(txn) ||
        !identity || !zovlint_same_regular(*(const zovlint_file *)identity, path) ||
        !zovlint_matches(txn->original, path, before, before_len) ||
        !zovlint_save_temp(txn, cap)) {
        zovlint_discard(txn);
        return NULL;
    }
    return txn;
}

static inline int zovlint_commit(void *opaque)
{
    zovlint_transaction *txn = opaque;
    int rc = -1;
    if (!txn) return -1;
    if (zovlint_matches(txn->staged, txn->temp, txn->after, txn->after_len) &&
        zovlint_matches(txn->original, txn->path, txn->before, txn->before_len)) {
#ifdef _WIN32
        /* ReplaceFile preserves the destination ACL. No copying fallback. */
        CloseHandle(txn->staged);
        txn->staged = INVALID_HANDLE_VALUE;
        if (ReplaceFileA(txn->path, txn->temp, NULL, 0, NULL, NULL)) rc = 0;
        else DeleteFileA(txn->temp);
#else
        struct stat src, dst;
        if (!fstat(txn->original, &src) && !fstat(txn->staged, &dst) &&
            src.st_uid == dst.st_uid && !(src.st_mode & (S_ISUID | S_ISGID)) &&
            (src.st_gid == dst.st_gid || !fchown(txn->staged, (uid_t)-1, src.st_gid)) &&
            !fchmod(txn->staged, src.st_mode & 0777) && !fsync(txn->staged))
            rc = rename(txn->temp, txn->path);
#endif
    }
    zovlint_discard(txn);
    return rc;
}
#endif
