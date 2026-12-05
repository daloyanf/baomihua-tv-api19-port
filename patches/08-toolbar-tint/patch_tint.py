#!/usr/bin/env python3
"""API19：让 app:tint 在 AppCompatImageView / AppCompatImageButton 上真正生效（幂等）。

背景：上游把 AppCompatImageHelper.loadFromAttributes() 里的
ImageViewCompat.setImageTintList() 换成了自己的
com.netease.filmlytv.compat.TintCompat.a()，而 TintCompat 在 SDK < 21 时是
空实现（`if (SDK_INT >= 21) view.setImageTintList(...)`）。结果 4.4 上
app:tint 完全不生效：图标保持自身颜色，AppCompatImageHelper 的内部
TintInfo（字段 b）也一直是 null，applySupportImageTint() 什么都不做。

主界面工具栏（item_homepage_toolbar）的 5 个 ImageButton 就是这个写法：
  android:background="@drawable/bg_mainpage_corner_btn"  focused -> 白色
  app:tint="@color/tint_mainpage_corner_btn"             focused -> 深色
图标本身是白色，4.4 上 tint 不生效 -> 焦点落上去就变成「白底 + 白图标」，
图标整个“消失”在一块白色圆形色块里（未聚焦时是白图标 + 18% 白圆底，正常）。

修法：SDK < 21 时把 tint 存进 AppCompatImageHelper 的内部 TintInfo。
applySupportImageTint()（o/n.a()，AppCompatImageView.drawableStateChanged()
每次都会调）会按当前 drawable state 重算颜色并 setColorFilter，
与 API 21+ 的行为一致（focused -> 深色图标压在白底上）。

影响面：全包只有 9 处 app:tint（5 个工具栏 ImageButton、3 个「查看全部」
箭头 ShapeableImageView、1 个 doopoo 圆点 ImageView），都是原本就该着色的。

用法：python3 patch_tint.py <smali 根目录>
"""
import os
import sys

root = sys.argv[1] if len(sys.argv) > 1 else 'dec'
p = os.path.join(root, 'o/n.smali')
s = open(p, encoding='utf-8').read()

ANCHOR = ('    invoke-static {v0, p1}, '
          'Lcom/netease/filmlytv/compat/TintCompat;->a('
          'Landroid/widget/ImageView;Landroid/content/res/ColorStateList;)V\n')

PATCH = '''
    # --- API19 修复：TintCompat 在 21 以下是空实现，app:tint 不生效 ---
    # 把 tint 存进 AppCompatImageHelper 的内部 TintInfo（字段 b：a=ColorStateList，
    # d=hasTintList）。applySupportImageTint() 会在每次 drawableStateChanged
    # 时按当前状态重算颜色并 setColorFilter，行为与 API21+ 一致。
    #
    # 寄存器：必须用 v4（对象）/ v5（int），不能用 v3 —— v3 在这个方法前面是
    # AttributeSet（move-object v3, p1），补丁里又当 int 用，Dalvik 校验器在
    # :tint_api21 汇合点看到「引用类型 vs int」会直接抛 VerifyError: o/n
    # （v4/v5 在 invoke-static/range {v0 .. v5} 之后就不再被使用，且两条路径上
    # 类型一致：v4 都是引用、v5 都是 int）。
    if-ge v1, v2, :tint_api21

    iget-object v4, p0, Lo/n;->b:Lo/t0;

    if-nez v4, :tint_have

    new-instance v4, Lo/t0;

    invoke-direct {v4}, Lo/t0;-><init>()V

    iput-object v4, p0, Lo/n;->b:Lo/t0;

    :tint_have
    iput-object p1, v4, Lo/t0;->a:Landroid/content/res/ColorStateList;

    const/4 v5, 0x1

    iput-boolean v5, v4, Lo/t0;->d:Z

    :tint_api21
    # --- end API19 修复 ---
'''

if ANCHOR not in s:
    sys.exit('  ! anchor not found: TintCompat.a() call in o/n.b()')
if s.count(ANCHOR) != 1:
    sys.exit('  ! anchor not unique: %d' % s.count(ANCHOR))
# 幂等：补丁是「在锚点后面插一段」，锚点本身不会消失，所以要先看标记。
# （第一版只判断锚点在不在，结果重复执行会把整段插两遍、标签重复。）
MARKER = 'iput-boolean v5, v4, Lo/t0;->d:Z'
if MARKER in s:
    print('  = already applied: app:tint on API19')
    sys.exit(0)

s = s.replace(ANCHOR, ANCHOR + PATCH, 1)
open(p, 'w', encoding='utf-8').write(s)
print('  + patched: AppCompatImageHelper keeps app:tint on API19 (state-aware)')
