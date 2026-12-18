#!/usr/bin/env python3
"""去掉剩余 6 个类里的 RippleDrawable（API21+）引用，避免 4.4 进入相关页面时崩溃。

背景（docs/troubleshooting.md）：
  2.6.27 的 Material 组件用 RippleDrawable 构造水波纹。Dalvik 在类校验/执行到
  `new-instance Landroid/graphics/drawable/RippleDrawable;` 时会失败（该字段/类在
  API19 不存在），详情页的 x4/b 就因此 VerifyError（x4/b 等 4 处已在 tree.patch
  里处理）。搜索/输入/日期选择/芯片的 6 个类还留着 RippleDrawable：
    m5/a$a（RippleUtils 辅助：返回背景 ripple 包装）
    r5/x$a（某列表/标签 adapter 的行背景）
    com/google/android/material/chip/a（ChipDrawable，Y 字段 + O(Drawable)）
    com/google/android/material/chip/Chip（g 字段 + f()）
    com/google/android/material/textfield/TextInputLayout
    com/google/android/material/datepicker/a
  做法与 x4/b 一致：把 RippleDrawable 换回它包装的普通 Drawable（content/mask），
  不留任何 `RippleDrawable` 类型引用，保证 4.4 类校验通过；视觉上少一层波纹高亮，
  其余背景/图标不变。

幂等：已处理过的类会跳过。用法：python3 fix_ripples.py <dec目录>
"""
import os
import re
import sys

FILES = [
    "smali/m5/a$a.smali",
    "smali/r5/x$a.smali",
    "smali/com/google/android/material/chip/a.smali",
    "smali/com/google/android/material/chip/Chip.smali",
    "smali/com/google/android/material/textfield/TextInputLayout.smali",
    "smali/com/google/android/material/datepicker/a.smali",
]


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


def must_replace(s, old, new, path, count=1):
    n = s.count(old)
    if n != count:
        raise SystemExit("fix_ripples: %s 期望替换 %d 处，实际 %d 处:\n%s"
                         % (path, count, n, old[:200]))
    return s.replace(old, new)


def patch_simple(path, pairs):
    s = read(path)
    if "Landroid/graphics/drawable/RippleDrawable;" not in s:
        return False
    orig = s
    for old, new in pairs:
        if old not in s:
            raise SystemExit("fix_ripples: %s 找不到锚点:\n%s" % (path, old[:200]))
        s = s.replace(old, new)
    if "Landroid/graphics/drawable/RippleDrawable;" in s:
        left = [l.strip() for l in s.splitlines() if "RippleDrawable" in l]
        raise SystemExit("fix_ripples: %s 清理后仍有 RippleDrawable: %s"
                         % (path, left[:5]))
    write(path, s)
    return s != orig


def patch_all(dec):
    changed = []

    # 1) m5/a$a：b(Context,int) 返回 RippleDrawable(color, null, inset)；
    #    API19 返回被包住的 inset drawable v0。
    p = os.path.join(dec, FILES[0])
    if patch_simple(p, [
        ("    new-instance p1, Landroid/graphics/drawable/RippleDrawable;",
         "    nop"),
        ("    invoke-direct {p1, v1, v3, v0}, Landroid/graphics/drawable/RippleDrawable;-><init>(Landroid/content/res/ColorStateList;Landroid/graphics/drawable/Drawable;Landroid/graphics/drawable/Drawable;)V",
         "    move-object p1, v0"),
    ]):
        changed.append(FILES[0])

    # 2) r5/x$a：getView 里 RippleDrawable(color, content=ColorDrawable v0, null)；
    #    API19 直接用 v0。
    p = os.path.join(dec, FILES[1])
    if patch_simple(p, [
        ("    new-instance p3, Landroid/graphics/drawable/RippleDrawable;",
         "    nop"),
        ("    invoke-direct {p3, v2, v0, v1}, Landroid/graphics/drawable/RippleDrawable;-><init>(Landroid/content/res/ColorStateList;Landroid/graphics/drawable/Drawable;Landroid/graphics/drawable/Drawable;)V",
         "    move-object p3, v0"),
    ]):
        changed.append(FILES[1])

    # 3) datepicker/a：b(TextView) 里 RippleDrawable(color.withAlpha, content=v0,
    #    mask=v1) 再包 InsetDrawable；API19 直接把 content v0 包进 InsetDrawable。
    #    同时去掉 API23 的 ColorStateList.withAlpha 调用。
    p = os.path.join(dec, FILES[5])
    s = read(p)
    if "RippleDrawable" in s:
        block = re.compile(
            r"    new-instance v4, Landroid/graphics/drawable/RippleDrawable;\n"
            r"\n    \.line 57\n    \.line 58\n    const/16 v3, 0x1e\n\n"
            r"    \.line 59\n    \.line 60\n"
            r"    invoke-virtual \{v2, v3\}, Landroid/content/res/ColorStateList;->withAlpha\(I\)Landroid/content/res/ColorStateList;\n"
            r"\n    \.line 61\n    \.line 62\n    \.line 63\n"
            r"    move-result-object v2\n\n"
            r"    \.line 64\n"
            r"    invoke-direct \{v4, v2, v0, v1\}, Landroid/graphics/drawable/RippleDrawable;-><init>\(Landroid/content/res/ColorStateList;Landroid/graphics/drawable/Drawable;Landroid/graphics/drawable/Drawable;\)V\n",
            re.S)
        s2, n = block.subn("    move-object v4, v0\n", s)
        if n != 1:
            raise SystemExit("fix_ripples: datepicker 锚点匹配 %d 次" % n)
        if "RippleDrawable" in s2:
            raise SystemExit("fix_ripples: datepicker 清理后仍有 RippleDrawable")
        write(p, s2)
        changed.append(FILES[5])

    # 4) chip/a：字段 Y 改为 Drawable；O(Drawable) 里不再 new RippleDrawable，
    #    直接把 X（被 ripple 包裹的 content drawable）赋给 Y。
    p = os.path.join(dec, FILES[2])
    s = read(p)
    if "RippleDrawable" in s:
        s = must_replace(
            s, ".field public Y:Landroid/graphics/drawable/RippleDrawable;",
            ".field public Y:Landroid/graphics/drawable/Drawable;", p)
        block = re.compile(
            r"    new-instance p1, Landroid/graphics/drawable/RippleDrawable;\n"
            r".*?"
            r"    iput-object p1, p0, Lcom/google/android/material/chip/a;->Y:Landroid/graphics/drawable/RippleDrawable;\n",
            re.S)
        repl = ("    iget-object p1, p0, Lcom/google/android/material/chip/a;->X:Landroid/graphics/drawable/Drawable;\n"
                "\n    iput-object p1, p0, Lcom/google/android/material/chip/a;->Y:Landroid/graphics/drawable/Drawable;\n")
        s2, n = block.subn(repl, s)
        if n != 1:
            raise SystemExit("fix_ripples: chip/a 构造块匹配 %d 次" % n)
        s = s2
        s = s.replace("Lcom/google/android/material/chip/a;->Y:Landroid/graphics/drawable/RippleDrawable;",
                      "Lcom/google/android/material/chip/a;->Y:Landroid/graphics/drawable/Drawable;")
        if "RippleDrawable" in s:
            left = [l.strip() for l in s.splitlines() if "RippleDrawable" in l]
            raise SystemExit("fix_ripples: chip/a 清理后仍有: %s" % left[:5])
        write(p, s)
        changed.append(FILES[2])

    # 5) Chip：字段 g 改为 Drawable；f() 里直接把 getBackgroundDrawable() 设为背景。
    p = os.path.join(dec, FILES[3])
    s = read(p)
    if "RippleDrawable" in s:
        s = must_replace(
            s, ".field public g:Landroid/graphics/drawable/RippleDrawable;",
            ".field public g:Landroid/graphics/drawable/Drawable;", p)
        block = re.compile(
            r"    new-instance v0, Landroid/graphics/drawable/RippleDrawable;\n"
            r".*?"
            r"    iput-object v0, p0, Lcom/google/android/material/chip/Chip;->g:Landroid/graphics/drawable/RippleDrawable;\n",
            re.S)
        repl = ("    invoke-virtual {p0}, Lcom/google/android/material/chip/Chip;->getBackgroundDrawable()Landroid/graphics/drawable/Drawable;\n"
                "\n    move-result-object v0\n\n"
                "    iput-object v0, p0, Lcom/google/android/material/chip/Chip;->g:Landroid/graphics/drawable/Drawable;\n")
        s2, n = block.subn(repl, s)
        if n != 1:
            raise SystemExit("fix_ripples: Chip.f 构造块匹配 %d 次" % n)
        s = s2
        s = s.replace("Lcom/google/android/material/chip/Chip;->g:Landroid/graphics/drawable/RippleDrawable;",
                      "Lcom/google/android/material/chip/Chip;->g:Landroid/graphics/drawable/Drawable;")
        if "RippleDrawable" in s:
            left = [l.strip() for l in s.splitlines() if "RippleDrawable" in l]
            raise SystemExit("fix_ripples: Chip 清理后仍有: %s" % left[:5])
        write(p, s)
        changed.append(FILES[3])

    # 6) TextInputLayout：两处 RippleDrawable 都换成其 content drawable。
    p = os.path.join(dec, FILES[4])
    s = read(p)
    if "RippleDrawable" in s:
        s = must_replace(
            s, "    new-instance v5, Landroid/graphics/drawable/RippleDrawable;",
            "    move-object v5, v7", p, 1)
        s = must_replace(
            s,
            "    invoke-direct {v5, v1, v7, v0}, Landroid/graphics/drawable/RippleDrawable;-><init>(Landroid/content/res/ColorStateList;Landroid/graphics/drawable/Drawable;Landroid/graphics/drawable/Drawable;)V\n",
            "", p, 1)
        s = must_replace(
            s, "    new-instance v0, Landroid/graphics/drawable/RippleDrawable;",
            "    move-object v0, v1", p, 1)
        s = must_replace(
            s,
            "    invoke-direct {v0, v2, v1, v1}, Landroid/graphics/drawable/RippleDrawable;-><init>(Landroid/content/res/ColorStateList;Landroid/graphics/drawable/Drawable;Landroid/graphics/drawable/Drawable;)V\n",
            "", p, 1)
        if "RippleDrawable" in s:
            left = [l.strip() for l in s.splitlines() if "RippleDrawable" in l]
            raise SystemExit("fix_ripples: TextInputLayout 清理后仍有: %s" % left[:5])
        write(p, s)
        changed.append(FILES[4])

    return changed


def main():
    if len(sys.argv) != 2:
        sys.exit("用法: fix_ripples.py <dec目录>")
    dec = sys.argv[1]
    changed = patch_all(dec)
    if changed:
        print("fix_ripples: 已处理 %d 个类: %s" % (len(changed), ", ".join(changed)))
    else:
        print("fix_ripples: 目标类里没有 RippleDrawable（已经处理过）")


if __name__ == "__main__":
    main()
