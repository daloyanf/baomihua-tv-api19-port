#!/usr/bin/env python3
"""把官方 2.6.27 的 apktool 解码树打成 v1.6.0 验证过的 work/27/dec 状态（不含 native 库）。

来源：tree.patch 由 work/27/dec 与官方 2.6.27 解码树的逐文件 diff 生成（2.6.27 经 R8
重混淆，几千个类名/方法改动无法用 2.6.22 的锚点脚本直接复用，因此把验证过的精确
改动固化成统一 diff）。apply 顺序：

  1. 结构重命名：把 model 包移到 smali_classes3（dex 均衡）；res 下 `$xxx.xml`
     改名 `xxxx.xml`（aapt2 不接受 `$` 开头的资源名）。
  2. `patch -p1` 应用 tree.patch（全部 smali 语义改动、manifest/apktool.yml、
     resources xml/public.xml、multidex/compat 新类、删除三个 vector xml）。
  3. 拷入 3 个替换用的 PNG（ic_chevron_down / ic_right_arrow / ic_checked_default）。

native 库由 patch_libs.py 处理；全部完成后由 verify_tree.py 校验整树 sha256。

用法：python3 apply_tree.py <apktool解码目录>
"""
import hashlib
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def fail(msg):
    sys.exit("apply_tree: " + msg)


def rename_structure(dec):
    model_src = os.path.join(dec, "smali/com/netease/filmlytv/model")
    model_dst = os.path.join(dec, "smali_classes3/com/netease/filmlytv/model")
    if not os.path.isdir(model_src):
        fail("找不到 smali/com/netease/filmlytv/model（不是官方 2.6.27 解码树？）")
    if os.path.exists(model_dst):
        fail("目标 %s 已存在（看起来已经打过补丁）" % model_dst)
    os.makedirs(os.path.dirname(model_dst), exist_ok=True)
    shutil.move(model_src, model_dst)

    renamed = 0
    for dp, _, fs in os.walk(os.path.join(dec, "res")):
        for f in fs:
            if not f.startswith("$"):
                continue
            src = os.path.join(dp, f)
            dst = os.path.join(dp, "x" + f[1:])
            if os.path.exists(dst):
                fail("重命名冲突: " + dst)
            os.rename(src, dst)
            renamed += 1
    if renamed == 0:
        fail("res 下没有找到 `$` 开头的资源文件（解码树可能不对）")
    print("apply_tree: 结构重命名完成（model 移到 classes3，资源改名 %d 个）" % renamed)


def run_patch(dec):
    cmd = [
        "patch", "-p1", "--batch", "--forward",
        "--no-backup-if-mismatch", "-d", dec,
        "-i", os.path.join(HERE, "tree.patch"),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stdout)
        sys.stderr.write(r.stderr)
        fail("patch 应用失败（rc=%d）" % r.returncode)
    # patch 输出会列出每个文件；只打印汇总，避免刷屏
    lines = [l for l in r.stdout.splitlines() if "FAILED" in l or "reject" in l]
    if lines:
        sys.stderr.write("\n".join(lines) + "\n")
        fail("patch 有失败/冲突")
    if r.stderr.strip():
        sys.stderr.write(r.stderr)
    for dp, _, fs in os.walk(dec):
        for f in fs:
            if f.endswith(".rej") or f.endswith(".orig"):
                fail("残留补丁冲突文件: " + os.path.join(dp, f))
    n = sum(1 for l in r.stdout.splitlines() if l.startswith("patching file "))
    print("apply_tree: tree.patch 已应用（%d 个文件）" % n)


def copy_pngs(dec):
    dst_dir = os.path.join(dec, "res/drawable")
    for name in ("ic_chevron_down.png", "ic_right_arrow.png", "ic_checked_default.png"):
        src = os.path.join(HERE, "res", name)
        shutil.copyfile(src, os.path.join(dst_dir, name))
    print("apply_tree: 已拷入 3 个 PNG 资源")


def digest_tree(root):
    h = hashlib.sha256()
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
            hx = hashlib.sha256(open(p, "rb").read()).hexdigest()
            h.update(rel.encode() + b"\0" + hx.encode() + b"\n")
    return h.hexdigest()


# work/27/dec 与官方 2.6.27 解码树对齐后的最终整树摘要（含 native 库，不含 build/）
EXPECTED_FINAL_DIGEST = "ab3e823e011af3b8bc39802b7c3ddb27f1b37892260f7016a339fa60b6d96de8"


def main():
    if len(sys.argv) != 2:
        fail("用法: apply_tree.py <dec目录>")
    dec = sys.argv[1]
    apktool_yml = os.path.join(dec, "apktool.yml")
    if not os.path.isfile(apktool_yml):
        fail("不是 apktool 解码目录: " + dec)
    txt = open(apktool_yml, encoding="utf-8", errors="ignore").read()
    if "versionName: 2.6.27" not in txt:
        fail("apktool.yml 不是 2.6.27（需要官方 BaoMiHua-TV-2.6.27.apk 解码树）")
    if "minSdkVersion: '21'" not in txt:
        fail("apktool.yml 的 minSdkVersion 不是 '21'（已经打过补丁或解码树不对）")

    rename_structure(dec)
    run_patch(dec)
    copy_pngs(dec)
    print("apply_tree: 完成（运行 patch_libs.py 后再 verify_tree.py）")


if __name__ == "__main__":
    main()
