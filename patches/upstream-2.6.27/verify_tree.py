#!/usr/bin/env python3
"""校验重放后的解码树与验证过的参考树一致（忽略 build/ 和 smali 注释）。

smali 注释（如 `const v0, 0x...  # -8.2930312E7f` 的浮点字面量提示）会被 smali
汇编器忽略，而且不同 apktool/JDK 对 float 的十进制显示可能差最后一位；因此校验时
剥掉引号外的 `#` 注释再算 sha256。代码、资源、manifest、native 库均逐字节比较。

模式：
  baseline  重放基线（apply_tree + patch_libs 之后、修复脚本之前），19283 个文件
  fixed     再应用 fix_ripples / fix_popup / fix_settings_vectors / fix_libvlc 之后，
            19284 个文件（多一个 librootca.so）

用法：python3 verify_tree.py <dec目录> [--baseline|--fixed]
"""
import hashlib
import os
import sys

BASELINE_DIGEST = "4ac57c309229d496e51ae2c36a12a9a3a9f063938741e00fe3c45b864fa42091"
FIXED_DIGEST = "bb09936fcfd0efd883baff89fb8de7123fbf5a60dbba1bf2e637ed4f7d042b4a"
# librootca.so 由 NDK clang 编出，下面的摘要对应 r28c（28.2.13676358）
EXPECTED_FILES = {"--baseline": 19283, "--fixed": 19284}


def strip_smali_comments(text):
    out = []
    for line in text.splitlines(True):
        in_str = False
        esc = False
        cut = len(line)
        for i, ch in enumerate(line):
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "#":
                    cut = i
                    break
        if cut < len(line):
            out.append(line[:cut].rstrip() + "\n")
        else:
            out.append(line)
    return "".join(out)


def digest_tree(root):
    h = hashlib.sha256()
    n = 0
    for dp, dns, fs in os.walk(root):
        dns.sort()
        fs.sort()
        if os.path.relpath(dp, root).split(os.sep)[0] == "build":
            continue
        for f in fs:
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, root)
            if rel.split(os.sep)[0] == "build":
                continue
            data = open(p, "rb").read()
            if f.endswith(".smali"):
                data = strip_smali_comments(data.decode("utf-8", "replace")).encode("utf-8")
            hx = hashlib.sha256(data).hexdigest()
            h.update(rel.encode() + b"\0" + hx.encode() + b"\n")
            n += 1
    return h.hexdigest(), n


def main():
    args = sys.argv[1:]
    mode = "--fixed"
    paths = []
    for a in args:
        if a in ("--baseline", "--fixed"):
            mode = a
        else:
            paths.append(a)
    if len(paths) != 1:
        sys.exit("用法: verify_tree.py <dec目录> [--baseline|--fixed]")
    root = paths[0]
    expected = BASELINE_DIGEST if mode == "--baseline" else FIXED_DIGEST
    files = EXPECTED_FILES[mode]
    got, n = digest_tree(root)
    print("verify_tree[%s]: files=%d digest=%s" % (mode[2:], n, got))
    if got != expected or n != files:
        sys.exit("verify_tree[%s]: 解码树不一致（期望 files=%d digest=%s）"
                 % (mode[2:], files, expected))
    print("verify_tree[%s]: OK" % mode[2:])


if __name__ == "__main__":
    main()
