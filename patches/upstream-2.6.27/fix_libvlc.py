#!/usr/bin/env python3
"""修官方 VLC 3.6.2 libvlc.so 在 4.4 上的两个问题，并补根证书（v1.6.0）。

问题（详见 docs/native.md 的「libvlc.so 的原地补丁与伴生库」一节）：
  1. GnuTLS 3.6.16 的 gnutls_bye(GNUTLS_SHUT_RDWR) 会一直读到对端关闭为止。VLC 在
     HTTP/1.1 上每次 seek 都新开连接、再这样关旧连接，于是把旧连接里剩余的文件数据
     全部读完才返回——天翼 CDN 只支持 HTTP/1.1，表现为每次 seek 卡几分钟。
     修法：gnutls_bye 里判断 how == GNUTLS_SHUT_RDWR 的那条 bne 改成 b，RDWR 与
     WR 走同一条路径（发完 close_notify 就返回）。
  2. GnuTLS 的系统信任库只读 /system/etc/security/cacerts/ 和
     /data/misc/keychain/cacerts-added/。4.4 的 156 个根是 2013 年的集合，缺
     DigiCert Global Root G2、ISRG Root X1 等 94 个。修法：把 cacerts-added 那个字符串
     原地改成等长的应用数据目录 .../ca/，并带一个伴生库 librootca.so 在加载 libvlc.so
     时把缺的根写进去。另外 GnuTLS 读 cacerts-added 时把格式写成了 DER（Android 的这个
     目录实际是 PEM），把那条 mov r3,#0 改成 #1，目录里的 PEM 文件才读得进来。
     librootca.so 顶替 libvlc.so 已不需要的 libstdc++.so（两者都是 12 字节；libvlc 用到
     的 13 个 libstdc++ 符号 libc++_shared.so 都导出，做法同早期 libcompat.so）。

libvlc.so 的四处改动全是等长原地替换，每处先核对原始字节，最后核对 sha256。

需要 NDK（只用其中的 clang 编伴生库；产物 sha256 记在下面，对应 r28c 28.2.13676358。
换 NDK 版本要同步改 LIBROOTCA_SHA256 和 verify_tree.py 的 FIXED_DIGEST）。

用法：
  NDK=~/.local/share/android-sdk/ndk/28.2.13676358 \
  python3 fix_libvlc.py <dec目录>
"""
import argparse
import base64
import hashlib
import os
import platform
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from patch_libs import parse_elf32, sha256_file  # noqa: E402

LIBDIR = "lib/armeabi-v7a"
ROOTCA_DIR = os.path.join(HERE, "rootca")

# 官方 3.6.2（patch_libs.py 放进树里的那份）与打完补丁后
OFFICIAL_LIBVLC_SHA256 = "d0c4a408fbb3c9e01641e79885959f6d3cbb6f58d4efcc156eab3640e8a49bbf"
PATCHED_LIBVLC_SHA256 = "c41ca510cde1b8c36c26f2e0a38c2e5971d54207c296cc84e5ff55461311dec4"
LIBROOTCA_SHA256 = "cad9b031373260bc156010ad2ace3b647f4cdc401805e7e978f558362d8459b5"
NDK_REVISION = "28.2.13676358"

# 1) gnutls_bye+0x6c：BYE_STATE2 分支的 if (how == GNUTLS_SHUT_RDWR)（ARM 小端字节）
BYE_OLD = bytes.fromhex("0200a0e3000056e32c0185e52a00001a")  # mov r0,#2; cmp r6,#0; str r0,[r5,#0x12c]; bne
BYE_NEW = bytes.fromhex("0200a0e3000056e32c0185e52a0000ea")  # 同上，bne → b
BYE_OFFSET = 0x6c
# 2) GnuTLS 系统信任库的第二个目录（等长）
TRUST_OLD = b"/data/misc/keychain/cacerts-added/\0"
TRUST_NEW = b"/data/data/com.netease.filmlytv/ca/\0"
# 3) gnutls_x509_trust_list_add_system_trust+0x104：读 cacerts-added/ 的格式参数
#    mov r2,#0; mov r3,#0（GNUTLS_X509_FMT_DER）; add r1,pc,r1  →  r3 改成 1（PEM）
FMT_OFFSET = 0x104
FMT_OLD = bytes.fromhex("0020a0e30030a0e301108fe0")
FMT_NEW = bytes.fromhex("0020a0e30130a0e301108fe0")
# 4) 顶替 libstdc++.so（等长）
NEEDED_OLD = b"libstdc++.so"
NEEDED_NEW = b"librootca.so"

# 伴生库允许引用的全部符号（都是 API 1 就有的 bionic 函数）
ROOTCA_ALLOWED_UNDEF = {"mkdir", "open", "read", "write", "close", "access",
                        "rename", "memcmp", "strlen", "memcpy", "memset"}

PEM_RE = re.compile(rb"-----BEGIN CERTIFICATE-----\r?\n(.*?)\r?\n-----END CERTIFICATE-----", re.S)


def fail(msg):
    sys.exit("fix_libvlc: " + msg)


def vaddr_to_offset(secs, addr):
    for s in secs:
        if s["type"] != 8 and s["addr"] <= addr < s["addr"] + s["size"]:  # 排除 SHT_NOBITS
            return s["offset"] + (addr - s["addr"])
    fail("地址 0x%x 不在任何节里" % addr)


def cstr(data, off):
    """data[off:] 处的 NUL 结尾字符串。"""
    return bytes(data[off:data.index(b"\0", off)])


def dynsyms(data, secs, dynsym, dynstr):
    """返回 [(name, st_value)]。"""
    out = []
    for off in range(dynsym["offset"], dynsym["offset"] + dynsym["size"], dynsym["entsize"] or 16):
        st_name, st_value, _size, _info, _other, _shndx = struct.unpack_from("<IIIBBH", data, off)
        if st_name:
            out.append((cstr(data, dynstr["offset"] + st_name), st_value))
    return out


def dyn_entries(data, dynsec):
    return [struct.unpack_from("<II", data, off)
            for off in range(dynsec["offset"], dynsec["offset"] + dynsec["size"], 8)]


def patch_libvlc(path):
    """原地打四处补丁；已打过返回 None。"""
    got = sha256_file(path)
    if got == PATCHED_LIBVLC_SHA256:
        return None
    if got != OFFICIAL_LIBVLC_SHA256:
        fail("libvlc.so 不是官方 3.6.2（sha256 %s）" % got)

    data = bytearray(open(path, "rb").read())
    notes = []
    secs, dynsec, dynsym, dynstr = parse_elf32(data)

    # 1) gnutls_bye：从 dynsym 找入口，不硬编码文件偏移
    bye = [v for n, v in dynsyms(data, secs, dynsym, dynstr) if n == b"gnutls_bye"]
    if len(bye) != 1 or bye[0] == 0:
        fail("找不到 gnutls_bye 符号")
    off = vaddr_to_offset(secs, bye[0]) + BYE_OFFSET
    if bytes(data[off:off + len(BYE_OLD)]) != BYE_OLD:
        fail("gnutls_bye+0x%x 处的字节与预期不符: %s" % (BYE_OFFSET, bytes(data[off:off + 16]).hex()))
    data[off:off + len(BYE_NEW)] = BYE_NEW
    notes.append("gnutls_bye: RDWR 不再读空旧连接（文件偏移 0x%x）" % off)

    # 2) 信任目录
    if data.count(TRUST_OLD) != 1:
        fail("cacerts-added 字符串出现 %d 次，期望 1 次" % data.count(TRUST_OLD))
    off = data.index(TRUST_OLD)
    data[off:off + len(TRUST_NEW)] = TRUST_NEW
    notes.append("GnuTLS 信任目录 %s -> %s" % (TRUST_OLD[:-1].decode(), TRUST_NEW[:-1].decode()))

    # 3) 该目录按 PEM 读（原来写死 DER）
    fn = [v for n, v in dynsyms(data, secs, dynsym, dynstr) if n == b"gnutls_x509_trust_list_add_system_trust"]
    if len(fn) != 1 or fn[0] == 0:
        fail("找不到 gnutls_x509_trust_list_add_system_trust 符号")
    off = vaddr_to_offset(secs, fn[0]) + FMT_OFFSET
    if bytes(data[off:off + len(FMT_OLD)]) != FMT_OLD:
        fail("add_system_trust+0x%x 处的字节与预期不符: %s" % (FMT_OFFSET, bytes(data[off:off + 12]).hex()))
    data[off:off + len(FMT_NEW)] = FMT_NEW
    notes.append("cacerts-added 目录改按 PEM 读（DER → PEM，文件偏移 0x%x）" % off)

    # 4) NEEDED libstdc++.so → librootca.so（只改 DT_NEEDED 指向的那个字符串）
    hit = [v for t, v in dyn_entries(data, dynsec) if t == 1 and cstr(data, dynstr["offset"] + v) == NEEDED_OLD]
    if len(hit) != 1:
        fail("DT_NEEDED libstdc++.so 数量不是 1")
    off = dynstr["offset"] + hit[0]
    data[off:off + len(NEEDED_NEW)] = NEEDED_NEW
    if data[off + len(NEEDED_NEW)] != 0:
        fail("NEEDED 改名后没有 NUL 结尾")
    notes.append("NEEDED libstdc++.so -> librootca.so")

    got = hashlib.sha256(data).hexdigest()
    if got != PATCHED_LIBVLC_SHA256:
        fail("补丁后 libvlc.so sha256 %s 与记录不符" % got)
    open(path, "wb").write(data)
    return notes


def c_literal(bs):
    out = []
    for c in bs:
        if c in (34, 92):        # " 和 \
            out.append("\\" + chr(c))
        elif c == 63:            # ?（避免 ??) 之类的三连字符）
            out.append("\\?")
        elif 32 <= c < 127:
            out.append(chr(c))
        else:
            out.append("\\%03o" % c)
    return "".join(out)


def extra_roots_pem():
    """ca-certificates.crt 里 4.4 系统库没有的根，按固定格式重新排版（可复现）。"""
    bundle = open(os.path.join(ROOTCA_DIR, "ca-certificates.crt"), "rb").read()
    system = set(open(os.path.join(ROOTCA_DIR, "android-4.4-system-ca.sha256")).read().split())
    out = []
    for m in PEM_RE.finditer(bundle):
        der = base64.b64decode(b"".join(m.group(1).split()))
        if hashlib.sha256(der).hexdigest() in system:
            continue
        b64 = base64.b64encode(der)
        lines = b"\n".join(b64[i:i + 64] for i in range(0, len(b64), 64))
        out.append(b"-----BEGIN CERTIFICATE-----\n" + lines + b"\n-----END CERTIFICATE-----\n")
    if not out:
        fail("没有算出任何要补的根证书")
    return b"".join(out)


def build_librootca(out_path):
    ndk = (os.environ.get("NDK") or os.environ.get("ANDROID_NDK_HOME")
           or os.environ.get("ANDROID_NDK_ROOT"))
    if not ndk:
        fail("请设置 NDK=<NDK 目录>（记录产物的版本是 %s）" % NDK_REVISION)
    tag = {"Linux": "linux-x86_64", "Darwin": "darwin-x86_64",
           "Windows": "windows-x86_64"}[platform.system()]
    tc = os.path.join(ndk, "toolchains", "llvm", "prebuilt", tag)
    clang = os.path.join(tc, "bin", "clang")
    sysroot = os.path.join(tc, "sysroot")
    stub_dir = os.path.join(sysroot, "usr", "lib", "arm-linux-androideabi", "21")
    for p in (clang, os.path.join(stub_dir, "libc.so")):
        if not os.path.exists(p):
            fail("NDK 里找不到 %s" % p)

    pem = extra_roots_pem()
    ver = hashlib.sha256(pem).hexdigest()
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "rootca_bundle.h"), "w") as f:
            f.write("/* 由 fix_libvlc.py 生成，勿改 */\n")
            f.write('static const char rootca_pem[] = "%s";\n' % c_literal(pem))
            f.write('static const char rootca_ver[] = "%s";\n' % ver)
        cmd = [clang, "-target", "armv7a-linux-androideabi19", "--sysroot=" + sysroot,
               "-nostdlib", "-fPIC", "-shared", "-Os", "-fno-stack-protector",
               "-fvisibility=hidden", "-fno-builtin",
               "-fno-asynchronous-unwind-tables", "-fno-unwind-tables",
               "-Wall", "-Wextra", "-Werror",
               "-I", tmp,
               "-Wl,-soname,librootca.so", "-Wl,--build-id=sha1", "-Wl,--no-undefined",
               "-Wl,-z,relro", "-Wl,-z,noexecstack",
               os.path.join(ROOTCA_DIR, "librootca.c"),
               "-L", stub_dir, "-l:libc.so", "-o", out_path]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            sys.stderr.write(r.stderr)
            fail("编译 librootca.so 失败")

    # 校验产物：只依赖 libc.so，只引用允许清单里的符号，字节与记录一致
    data = bytearray(open(out_path, "rb").read())
    secs, dynsec, dynsym, dynstr = parse_elf32(data)
    ents = dyn_entries(data, dynsec)
    needed = [cstr(data, dynstr["offset"] + v).decode() for t, v in ents if t == 1]
    soname = [cstr(data, dynstr["offset"] + v).decode() for t, v in ents if t == 14]
    if needed != ["libc.so"] or soname != ["librootca.so"]:
        fail("librootca.so 的 NEEDED/SONAME 不对: %s %s" % (needed, soname))
    for name, _v in dynsyms(data, secs, dynsym, dynstr):
        if name.split(b"@")[0].decode("latin1") not in ROOTCA_ALLOWED_UNDEF:
            fail("librootca.so 引用了允许清单以外的符号: %s" % name.decode("latin1"))
    got = sha256_file(out_path)
    if got != LIBROOTCA_SHA256:
        fail("librootca.so sha256 %s 与记录不符（记录的是 NDK %s 的产物）" % (got, NDK_REVISION))
    return pem.count(b"BEGIN CERTIFICATE"), ver


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dec")
    args = ap.parse_args()
    libdir = os.path.join(args.dec, LIBDIR)
    vlc = os.path.join(libdir, "libvlc.so")
    out = os.path.join(libdir, "librootca.so")
    if not os.path.isfile(vlc):
        fail("找不到 " + vlc)

    notes = patch_libvlc(vlc)
    if notes is None and os.path.isfile(out) and sha256_file(out) == LIBROOTCA_SHA256:
        print("fix_libvlc: 已经打过补丁")
        return
    for n in notes or []:
        print("  " + n)
    count, ver = build_librootca(out)
    print("  librootca.so: 补 %d 个根证书，sha256 %s…" % (count, ver[:16]))
    print("fix_libvlc: 完成")


if __name__ == "__main__":
    main()
