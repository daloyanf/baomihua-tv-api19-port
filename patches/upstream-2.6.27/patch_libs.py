#!/usr/bin/env python3
"""native 库阶段：官方 VLC 3.6.2 三库 + 历史垫片 + NEEDED 注入（v1.6.0）。

两套垫片的来源（docs/native.md）：
  - libvlc.so / libvlcjni.so / libc++_shared.so：官方 VLC for Android 3.6.2 armeabi-v7a
    构建（从 v1.5.2 发布包或 SWAPLIB 目录取）；
  - libcompat.so / libcompatshim.so：v1.5.2 包里已有的历史垫片（早期垫片的源码只在
    legacy/2.6.22-api19 分支；为与已验证产物逐字节一致，默认从 v1.5.2 包取）。

随后只对 8 个仍需要 libcompatshim.so 的库注入 NEEDED（libvlc/libvlcjni 用官方库，
不需要）。注入方法沿用早期 libcompat 的做法：在 .dynstr 里把一个独占的、足够长的非 Java 符号名
原地改成 `libcompatshim.so`，再把一个空/废弃的动态标签指过去（详见 docs/native.md）。
每库指定固定符号（prefer），保证与 v1.6.0 的二进制一致；改完校验 sha256。

用法：
  python3 patch_libs.py <dec目录> [--prev152 <1.5.2发布包.apk>] [--swaplib <目录>]

默认 prev152：仓库根 release/baomihua-tv-2.6.22-api19-1.5.2.apk
"""
import argparse
import hashlib
import os
import struct
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

LIBDIR = "lib/armeabi-v7a"

# 从 v1.5.2（官方 VLC 3.6.2 + 垫片）取的文件与期望 sha256
FROM_PREV = {
    "libvlc.so": "d0c4a408fbb3c9e01641e79885959f6d3cbb6f58d4efcc156eab3640e8a49bbf",
    "libvlcjni.so": "8a3a4fbf8b200f87ef0c13b479c2f70449030aaa56ea6e8e40e1c6f42d1b6f55",
    "libc++_shared.so": "092a44574c247982e265743acb1227e11a2f079a765814fef1b627dbfb2b79d5",
    "libcompat.so": "37da23503625859936df96de0b18f67684ea353e9734a873c5388e14b4b5550f",
    "libcompatshim.so": "2b40bdc747631ed14d7beb6b7e2f82be6f0056360dcae678bbd176c2e0be9939",
}

# 8 个注入 libcompatshim.so 的库：文件名 -> (选定符号的 prefer 子串, 期望注入后 sha256)
NEEDED_LIBS = {
    "liblsplant.so": ("_ZN7lsplant2v218MakeDexFileTrustedEP7_JNIEnvP8_job", None),
    "libmarsxlog.so": ("appender_getfilepath_from_timespan", None),
    "libmmkv.so": ("_ZNSt6__ndk112basic_stringIcNS_11char_traitsIcEENS", None),
    "libnative.so": ("NativeUtils_getSecretKey", None),
    "libsecsdk.so": ("__aeabi_unwind_cpp_pr0", None),
    "libsentry-android.so": ("Java_io_sentry_ndk_NativeScope_nativeSetTrace", None),
    "libsentry.so": ("sentry_set_trace_n", None),
    "libtailor.so": ("_ZTSN10__cxxabiv117__array_type_infoE", None),
}

# 注入后的期望 sha256（来自已验证的 work/27/dec）
EXPECTED_AFTER = {
    "liblsplant.so": "844de543ef231d70666b7e5198d34abfbd7493dc4f6df7c8403b274f8fd6033d",
    "libmarsxlog.so": "f1fd2d5a186927b457179ea3c7aaae15b8db8d5e4c48c09a6bfa2e4e0359be02",
    "libmmkv.so": "53f02566915aa225eae1be987765df15343caef9d89048b4bee188133927c32e",
    "libnative.so": "cf5abfda26cf37f7eb263d0b00f4f826fdacde418299a4a205919cb4086d6a98",
    "libsecsdk.so": "164344a6099c99174b06918c76299bb981a205c814753ff4d9ddf0c1ba377068",
    "libsentry-android.so": "a58280a1f6422dfeaebac4304ff0836568cd199481d3b5ed7a4b6cbf181bd911",
    "libsentry.so": "770aa3dc89312209ad6117e6e01e41053a6301b0ea7cad6236ab9ffd247db36f",
    "libtailor.so": "423fd5b6908deb92bb36fa607fb84c5c79b00f0f08ce39d1856167df3fcc6ba1",
}


def fail(msg):
    sys.exit("patch_libs: " + msg)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def parse_elf32(data):
    if data[:4] != b"\x7fELF" or data[4] != 1:
        fail("只支持 ELF32 动态库")
    e_phoff = struct.unpack_from("<I", data, 0x1C)[0]
    e_phentsize = struct.unpack_from("<H", data, 0x2A)[0]
    e_phnum = struct.unpack_from("<H", data, 0x2C)[0]
    e_shoff = struct.unpack_from("<I", data, 0x20)[0]
    e_shentsize = struct.unpack_from("<H", data, 0x2E)[0]
    e_shnum = struct.unpack_from("<H", data, 0x30)[0]
    e_shstrndx = struct.unpack_from("<H", data, 0x32)[0]
    secs = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        vals = struct.unpack_from("<IIIIIIIIII", data, off)
        secs.append({
            "name_off": vals[0], "type": vals[1], "addr": vals[3],
            "offset": vals[4], "size": vals[5], "link": vals[6],
            "entsize": vals[9],
        })
    shstr_off = secs[e_shstrndx]["offset"]
    for s in secs:
        end = data.index(b"\0", shstr_off + s["name_off"])
        s["name"] = data[shstr_off + s["name_off"]:end].decode("latin1")
    dynsec = next(s for s in secs if s["name"] == ".dynamic")
    dynsym = next(s for s in secs if s["name"] == ".dynsym")
    dynstr = secs[dynsym["link"]]
    return secs, dynsec, dynsym, dynstr


def add_needed(path, prefer):
    """把 .dynstr 中一个独占符号名改成 libcompatshim.so 并注入 DT_NEEDED。返回选中原名。"""
    needed = b"libcompatshim.so"
    data = bytearray(open(path, "rb").read())
    _, dynsec, dynsym, dynstr = parse_elf32(data)

    ents = []
    for off in range(dynsec["offset"], dynsec["offset"] + dynsec["size"], 8):
        tag, val = struct.unpack_from("<II", data, off)
        ents.append((tag, val, off))
    # 已有 libcompatshim.so 就视为完成
    droff = dynstr["offset"]
    for tag, val, _ in ents:
        if tag == 1:
            end = data.index(b"\0", droff + val)
            if data[droff + val:end] == needed:
                return None

    null_tail = 0
    for t, v, o in reversed(ents):
        if t == 0:
            null_tail += 1
        else:
            break
    if null_tail >= 2:
        slot_idx = len(ents) - null_tail
        action = "null-slot"
    else:
        slot_idx = None
        for i, (t, v, o) in enumerate(ents):
            if t == 0x6FFFFFF0:  # DT_VERSYM：可牺牲
                slot_idx = i
                action = "overwrite-VERSYM"
                break
        if slot_idx is None:
            fail("找不到可用的动态标签槽: " + path)

    syms = []
    for off in range(dynsym["offset"], dynsym["offset"] + dynsym["size"], dynsym["entsize"] or 16):
        st_name, st_value, st_size, st_info, st_other, st_shndx = struct.unpack_from("<IIIBBH", data, off)
        if st_name == 0:
            continue
        end = data.index(b"\0", droff + st_name)
        name = data[droff + st_name:end].decode("latin1")
        syms.append((st_name, name, st_shndx))
    from collections import Counter
    namecnt = Counter(s[0] for s in syms)

    # 外部未定义符号集合（同一目录其他 .so），避免把别人依赖的符号改名
    ext_und = set()
    d = os.path.dirname(path)
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".so") or os.path.abspath(os.path.join(d, fn)) == os.path.abspath(path):
            continue
        try:
            out = subprocess.run(["readelf", "-sW", os.path.join(d, fn)],
                                 capture_output=True, text=True, timeout=15).stdout
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 8 and parts[6] == "UND":
                    ext_und.add(parts[7].split("@")[0])
        except Exception:
            pass

    cands = []
    for st_name, name, shndx in syms:
        if shndx == 0 or name in ext_und or len(name) < len(needed):
            continue
        if namecnt[st_name] != 1:
            continue
        cands.append((st_name, name))
    chosen = next((c for c in cands if prefer and prefer in c[1]), None)
    if chosen is None:
        chosen = next((c for c in cands if not c[1].startswith("Java_")), None)
    if chosen is None and cands:
        chosen = cands[0]
    if chosen is None:
        fail("找不到可改名的 dynstr 符号: " + path)
    st_name, oldname = chosen

    str_off = droff + st_name
    end = data.index(b"\0", str_off)
    if end - str_off < len(needed):
        fail("符号名空间不足: %s (%s)" % (path, oldname))
    data[str_off:str_off + len(needed)] = needed
    data[str_off + len(needed):end + 1] = b"\0" * (end + 1 - str_off - len(needed))
    struct.pack_into("<II", data, ents[slot_idx][2], 1, st_name)
    open(path, "wb").write(data)
    return "%s %s -> %s" % (action, oldname[:48], needed.decode())


def extract_prev(apk, tmpdir):
    names = ["%s/%s" % (LIBDIR, n) for n in FROM_PREV]
    with zipfile.ZipFile(apk) as z:
        for n in names:
            try:
                info = z.getinfo(n)
            except KeyError:
                fail("v1.5.2 包缺少 %s: %s" % (n, apk))
            out = os.path.join(tmpdir, os.path.basename(n))
            with open(out, "wb") as f:
                f.write(z.read(info))
    return tmpdir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dec")
    ap.add_argument("--prev152", default=os.path.join(ROOT, "release/baomihua-tv-2.6.22-api19-1.5.2.apk"))
    ap.add_argument("--swaplib", default=None,
                    help="可选：含官方 VLC 3.6.2 armeabi-v7a 三库的目录；libcompat(s)him 仍从 prev152 取")
    args = ap.parse_args()
    dec = args.dec
    libdir = os.path.join(dec, LIBDIR)
    if not os.path.isdir(libdir):
        fail("找不到 %s" % libdir)
    if not os.path.isfile(args.prev152):
        fail("找不到 v1.5.2 发布包: %s（可用 --prev152 指定）" % args.prev152)

    for name, (prefer, _) in NEEDED_LIBS.items():
        p = os.path.join(libdir, name)
        if not os.path.isfile(p):
            fail("缺少 native 库: " + p)
        msg = add_needed(p, prefer)
        print("  %-22s %s" % (name, msg or "already has NEEDED libcompatshim.so"))

    with tempfile.TemporaryDirectory() as tmp:
        extract_prev(args.prev152, tmp)
        for name in ("libvlc.so", "libvlcjni.so", "libc++_shared.so", "libcompat.so", "libcompatshim.so"):
            src = os.path.join(tmp, name)
            if args.swaplib and name in ("libvlc.so", "libvlcjni.so", "libc++_shared.so"):
                src = os.path.join(args.swaplib, name)
            if not os.path.isfile(src):
                fail("缺少 %s" % src)
            got = sha256_file(src)
            if got != FROM_PREV[name]:
                fail("%s 的 sha256 不符（期望 %s，实际 %s；来源 %s）" % (name, FROM_PREV[name], got, src))
            dst = os.path.join(libdir, name)
            open(dst, "wb").write(open(src, "rb").read())
    print("patch_libs: 已替换 VLC 3.6.2 三库并拷入 libcompat/libcompatshim")

    for name, exp in EXPECTED_AFTER.items():
        got = sha256_file(os.path.join(libdir, name))
        if got != exp:
            fail("%s 注入后 sha256 不符（期望 %s，实际 %s）" % (name, exp, got))
    print("patch_libs: native 库完成并校验通过")


if __name__ == "__main__":
    main()
