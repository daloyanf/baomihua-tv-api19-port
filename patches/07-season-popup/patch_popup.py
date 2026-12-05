#!/usr/bin/env python3
"""选季弹窗在 API19 上被放到屏幕外（点「第X季」后弹窗不显示），幂等。

背景：`p6/u0.d()` 建好 PopupWindow 后，用
`c8/d.run()` -> `popup.showAsDropDown(anchor.getRootView())` 显示。弹窗自身是
MATCH_PARENT，条目列表靠 margin 定位到按钮下方，所以这里要的是「全屏窗口 + 内容
按 margin 摆位」。同时构造里调了 `PopupWindowCompat.setOverlapAnchor(popup, true)`
（`r0.f.a`），API 21+ 的 `showAsDropDown` 会按 overlap 把窗口放到 anchor 顶部
（root view 的顶部 = 0），窗口正好铺满屏幕。

API 19 的 `showAsDropDown(View)` 是 `showAtLocation(anchor, NO_GRAVITY, 0,
anchor.getBottom())`，既不看 `mOverlapAnchor`（那个字段是 API 21 才加的），
也不做屏幕内钳制 —— root view 的 bottom = 1080，窗口被放到 y=1080，
整块落在屏幕下面（真机 dumpsys：mFrame=[0,1080][1920,1080]）。

修法：改成 `showAtLocation(rootView, NO_GRAVITY, 0, 0)`，等价于 API 21+ 的
overlap 行为，窗口铺满屏幕，列表仍按 margin 落在「第X季」按钮下方。

用法：python3 patch_popup.py <smali 根目录>
"""
import os
import sys

root = sys.argv[1] if len(sys.argv) > 1 else 'dec'
p = os.path.join(root, 'c8/d.smali')
s = open(p, encoding='utf-8').read()

ANCHOR = ('    invoke-virtual {v1, v0}, '
          'Landroid/widget/PopupWindow;->showAsDropDown(Landroid/view/View;)V\n')

NEW = '''    # --- API19 修复：showAsDropDown 在 4.4 上把 MATCH_PARENT 弹窗放到 anchor
    # 底部（root view 的 bottom = 1080），整块落在屏幕外；mOverlapAnchor 不生效。
    # 改为铺满屏幕（等价于 API21+ 的 overlap 行为），列表仍按 margin 定位。
    const/4 v2, 0x0

    invoke-virtual {v1, v0, v2, v2, v2}, Landroid/widget/PopupWindow;->showAtLocation(Landroid/view/View;III)V
'''

if ANCHOR not in s:
    if '->showAtLocation(Landroid/view/View;III)V' in s:
        print('  = already applied: season popup position')
        sys.exit(0)
    sys.exit('  ! anchor not found: showAsDropDown in c8/d.run()')
if s.count(ANCHOR) != 1:
    sys.exit('  ! anchor not unique: %d' % s.count(ANCHOR))

s = s.replace(ANCHOR, NEW, 1)
open(p, 'w', encoding='utf-8').write(s)
print('  + patched: season popup showAtLocation(0,0) on API19')
