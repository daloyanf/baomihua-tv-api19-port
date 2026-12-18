/*
 * librootca.so —— 随 libvlc.so 一起加载的伴生库（v1.6.0）。
 *
 * 背景：官方 VLC 3.6.2 的 libvlc.so 里静态链接着 GnuTLS 3.6.16，它的系统信任库只认
 * 两个目录：/system/etc/security/cacerts/ 和 /data/misc/keychain/cacerts-added/。
 * Android 4.4 的系统根证书是 2013 年的 156 个，没有 DigiCert Global Root G2、
 * ISRG Root X1 这些后来才加入的根，天翼网盘等 CDN 的证书因此被判为“不可信”。
 *
 * 做法：fix_libvlc.py 把 libvlc.so 里 cacerts-added 那个字符串原地改成下面这个目录
 * （字符串等长，34 字节），再用本库顶替 libvlc.so 已不需要的 libstdc++.so 依赖
 * （名字也等长，12 字节）。于是每次加载 libvlc.so 之前，本库的构造函数都会保证
 * <数据目录>/ca/roots.pem 是最新的一份。GnuTLS 的目录加载器把单个文件里的多张
 * PEM 证书整包导入。
 *
 * 约束（Android 4.4 / 海思裁剪版 bionic）：
 *   - 只用 API 1 就有的 libc 函数（open/read/write/close/mkdir/rename/memcmp）；
 *   - 不带 crt、C++、栈保护，也不做任何分配；构造函数里任何一步失败都直接返回，
 *     最坏结果是证书没写上（与修复前一致），不能影响 libvlc.so 加载。
 */
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#ifndef ROOTCA_BASE
#define ROOTCA_BASE "/data/data/com.netease.filmlytv/"
#endif

#define ROOTCA_DIR ROOTCA_BASE "ca"
#define ROOTCA_PEM ROOTCA_DIR "/roots.pem"
#define ROOTCA_TMP ROOTCA_BASE "ca.tmp"
#define ROOTCA_VER ROOTCA_BASE "ca.ver"

/* 由 fix_libvlc.py 生成：补哪些根证书（只含 4.4 系统库里没有的）及其摘要 */
#include "rootca_bundle.h"

static int write_all(const char *path, const char *data, size_t len)
{
    int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (fd < 0)
        return -1;

    while (len > 0) {
        ssize_t n = write(fd, data, len);
        if (n <= 0) {
            close(fd);
            return -1;
        }
        data += n;
        len -= (size_t)n;
    }
    return close(fd);
}

__attribute__((constructor)) static void rootca_install(void)
{
    static const size_t verlen = sizeof(rootca_ver) - 1;
    char buf[sizeof(rootca_ver) - 1];
    int fd;
    ssize_t n;

    mkdir(ROOTCA_DIR, 0700); /* 已存在时失败无所谓，后面的 open 会说明问题 */

    fd = open(ROOTCA_VER, O_RDONLY);
    if (fd >= 0) {
        n = read(fd, buf, sizeof(buf));
        close(fd);
        if (n == (ssize_t)verlen && memcmp(buf, rootca_ver, verlen) == 0
            && access(ROOTCA_PEM, R_OK) == 0)
            return; /* 已经是这一份 */
    }

    /* 先写临时文件再改名，避免 GnuTLS 读到写了一半的证书 */
    if (write_all(ROOTCA_TMP, rootca_pem, sizeof(rootca_pem) - 1) != 0)
        return;
    if (rename(ROOTCA_TMP, ROOTCA_PEM) != 0)
        return;

    /* 记录最后写：只有证书完整落盘才会留下标记 */
    write_all(ROOTCA_VER, rootca_ver, verlen);
}
