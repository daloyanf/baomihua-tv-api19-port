#!/usr/bin/env python3
"""修 2.6.27 选季弹窗在 API19 上被放到屏幕外的问题（幂等）。

背景：2.6.27 有两条选季弹窗路径，在 API19 上都依赖 API21+ 的 showAsDropDown /
setOverlapAnchor：

1) 本地/片库详情（实测崩溃路径）：`p6/s0` 构造 `c8/k`（PopupWindow，内容
   `window_season_selector.xml` 是全屏容器，列表按 anchor 的 left/top 写进
   MarginLayoutParams），然后 post `androidx/lifecycle/e0`（R8 合并的 lambda）；
   `e0.run()` 的 `:pswitch_2` 调 `showAsDropDown(anchor.getRootView())`。
   4.4 上 rootView bottom=1080，弹窗被放到 y=1080（dumpsys 实测窗口
   Surface rect=(0,1080) 1920x1），整块在屏幕外；2.6.27 的 R8 把这段显示逻辑
   合并进了 `androidx/lifecycle/e0`。
2) Emby 详情：`p6/y` 根据弹窗高度选 `p6/t` 或 `p6/u`（`window_season_selector_emby.xml`
   是 391dp 浮动面板，依赖 overlapAnchor 定位）。4.4 上 `p6/t` 的
   `showAsDropDown(anchor)` 落到 (0,0)，`p6/u` 的 `showAsDropDown(anchor, 0, yoff)`
   也不看 overlapAnchor，anchor 是 buttons_container，位置不对；需要在 API19 上
   手工复刻 API21+ 的坐标：
   - `p6/t`：x/y = anchor.getLocationOnScreen()（重叠锚点顶部）；
   - `p6/u`：y = anchorTop - b = screenHeight - popupHeight - 10（底部留 10px）。

修法：
  - `androidx/lifecycle/e0` 的 `:pswitch_2` 改 `showAtLocation(rootView, 0, 0, 0)`
    （列表靠 margin 定位到 anchor 下方）；
  - `p6/t`、`p6/u` 改 `showAtLocation` 并计算坐标（gravity TOP|START = 0x800033）。

用法：python3 fix_popup.py <dec目录>
"""
import os
import sys

PT = "smali/p6/t.smali"
PU = "smali/p6/u.smali"
E0 = "smali/androidx/lifecycle/e0.smali"


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


def patch_t(path):
    s = read(path)
    if "showAsDropDown(Landroid/view/View;)V" not in s and "showAtLocation" in s:
        # either a bare showAtLocation(0,0,0) attempt or our fixed version;
        # detect our fixed version by getLocationOnScreen
        if "getLocationOnScreen" in s:
            return False
    if "getLocationOnScreen" in s:
        return False
    old_locals = ".method public final run()V\n    .locals 4\n"
    if old_locals not in s:
        raise SystemExit("fix_popup: p6/t 找不到 run() .locals 4")
    s = s.replace(old_locals, ".method public final run()V\n    .locals 6\n", 1)
    # bare showAtLocation(0,0,0) variant OR pristine showAsDropDown(anchor)
    old1 = (
        "    const/4 v2, 0x0\n\n"
        "    const/4 v3, 0x0\n\n"
        "    invoke-virtual {v0, v1, v2, v3, v3}, Landroid/widget/PopupWindow;->showAtLocation(Landroid/view/View;III)V\n"
    )
    old2 = "    invoke-virtual {v0, v1}, Landroid/widget/PopupWindow;->showAsDropDown(Landroid/view/View;)V\n"
    new = (
        "    const/4 v2, 0x2\n\n"
        "    new-array v2, v2, [I\n\n"
        "    invoke-virtual {v1, v2}, Landroid/view/View;->getLocationOnScreen([I)V\n\n"
        "    const/4 v3, 0x0\n\n"
        "    aget v3, v2, v3\n\n"
        "    const/4 v4, 0x1\n\n"
        "    aget v4, v2, v4\n\n"
        "    const v5, 0x800033\n\n"
        "    invoke-virtual {v0, v1, v5, v3, v4}, Landroid/widget/PopupWindow;->showAtLocation(Landroid/view/View;III)V\n"
    )
    if old1 in s:
        s = s.replace(old1, new, 1)
    elif old2 in s:
        s = s.replace(old2, new, 1)
    else:
        raise SystemExit("fix_popup: p6/t 找不到 show 调用锚点")
    write(path, s)
    return True


def patch_u(path):
    s = read(path)
    if "getLocationOnScreen" in s:
        return False
    old_locals = ".method public final run()V\n    .locals 4\n"
    if old_locals not in s:
        raise SystemExit("fix_popup: p6/u 找不到 run() .locals 4")
    s = s.replace(old_locals, ".method public final run()V\n    .locals 6\n", 1)
    old = (
        "    const/4 v2, 0x0\n\n"
        "    .line 31\n"
        "    iget v3, p0, Lp6/u;->b:I\n\n"
        "    .line 32\n"
        "    .line 33\n"
        "    neg-int v3, v3\n\n"
        "    .line 34\n"
        "    invoke-virtual {v0, v1, v2, v3}, Landroid/widget/PopupWindow;->showAsDropDown(Landroid/view/View;II)V\n"
    )
    new = (
        "    const/4 v2, 0x2\n\n"
        "    new-array v2, v2, [I\n\n"
        "    invoke-virtual {v1, v2}, Landroid/view/View;->getLocationOnScreen([I)V\n\n"
        "    const/4 v3, 0x0\n\n"
        "    aget v3, v2, v3\n\n"
        "    const/4 v4, 0x1\n\n"
        "    aget v4, v2, v4\n\n"
        "    iget v5, p0, Lp6/u;->b:I\n\n"
        "    neg-int v5, v5\n\n"
        "    add-int/2addr v4, v5\n\n"
        "    const v5, 0x800033\n\n"
        "    invoke-virtual {v0, v1, v5, v3, v4}, Landroid/widget/PopupWindow;->showAtLocation(Landroid/view/View;III)V\n"
    )
    if old not in s:
        raise SystemExit("fix_popup: p6/u 找不到 showAsDropDown 锚点")
    s = s.replace(old, new, 1)
    write(path, s)
    return True


def patch_e0(path):
    s = read(path)
    old = "    invoke-virtual {v2, v0}, Landroid/widget/PopupWindow;->showAsDropDown(Landroid/view/View;)V\n"
    if old not in s:
        if "Landroid/widget/PopupWindow;->showAtLocation(Landroid/view/View;III)V" in s:
            return False
        raise SystemExit("fix_popup: e0 找不到 showAsDropDown(anchor) 锚点")
    new = (
        "    const/4 v3, 0x0\n\n"
        "    invoke-virtual {v2, v0, v3, v3, v3}, Landroid/widget/PopupWindow;->showAtLocation(Landroid/view/View;III)V\n"
    )
    s = s.replace(old, new, 1)
    write(path, s)
    return True


def main():
    if len(sys.argv) != 2:
        sys.exit("用法: fix_popup.py <dec目录>")
    dec = sys.argv[1]
    changed = []
    if patch_e0(os.path.join(dec, E0)):
        changed.append(E0)
    if patch_t(os.path.join(dec, PT)):
        changed.append(PT)
    if patch_u(os.path.join(dec, PU)):
        changed.append(PU)
    if changed:
        print("fix_popup: 已修 %s" % ", ".join(changed))
    else:
        print("fix_popup: e0、p6/t、p6/u 已修（跳过）")


if __name__ == "__main__":
    main()
