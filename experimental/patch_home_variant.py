#!/usr/bin/env python3
"""试验方案 A / B：在主页列表上关掉 dpadrecyclerview 的一个开关（幂等）。

背景见 experimental/README.md。主页的纵向列表是 DpadRecyclerView（dpadrecyclerview
1.3.0）。v1.5.2 上在这个列表里向下快按（相邻两次按键间隔约 120ms 以内），终点
可能不准。库在列表滚动进行中不转移焦点，而是把按键缓存成「待处理滚动」
（PendingScrollMovements，默认最多 10 步）。

两个方案都只做一件事：在 HomePageFragment.L()（onViewCreated）里，对主页列表
setAdapter 之后调用一个库方法。此时 p1 就是主页列表（绑定类 z6/c0 的字段 e），
v2 原来放 adapter，调用结束后可以复用。

  A: setSmoothFocusChangesEnabled(false)  按键引起的行间滚动不做动画，scrollBy 立即对齐
  B: setSmoothScrollMaxPendingMoves(0)    滚动进行中到达的按键不缓存

只影响主页这一个列表：应用代码里对主页列表 setAdapter 的调用点只有这一处。

用法：python3 patch_home_variant.py <smali 根目录> <A|B>
"""
import os
import sys

# 判断是否已应用只看调用指令：下面插入的注释行汇编成 dex 之后就没了，回读时找不到
CALLS = {
    'A': ('    invoke-virtual {p1, v2}, Lcom/rubensousa/dpadrecyclerview/DpadRecyclerView;'
          '->setSmoothFocusChangesEnabled(Z)V\n'),
    'B': ('    invoke-virtual {p1, v2}, Lcom/rubensousa/dpadrecyclerview/DpadRecyclerView;'
          '->setSmoothScrollMaxPendingMoves(I)V\n'),
}

COMMENTS = {
    'A': '# --- 试验方案 A：主页列表按键引起的行间滚动不做动画，立即对齐 ---\n',
    'B': '# --- 试验方案 B：主页列表滚动进行中到达的按键不缓存 ---\n',
}

ANCHOR = ('    invoke-virtual {p1, v2}, Lcom/rubensousa/dpadrecyclerview/DpadRecyclerView;'
          '->setAdapter(Landroidx/recyclerview/widget/RecyclerView$f;)V\n')


def main():
    if len(sys.argv) != 3 or sys.argv[2] not in CALLS:
        sys.exit(__doc__)
    root, variant = sys.argv[1], sys.argv[2]
    path = os.path.join(root, 'com/netease/filmlytv/fragment/HomePageFragment.smali')
    s = open(path, encoding='utf-8').read()

    if CALLS[variant] in s:
        print('  = already applied: variant %s' % variant)
        return
    other = 'B' if variant == 'A' else 'A'
    if CALLS[other] in s:
        sys.exit('  ! 已经应用了方案 %s，先换一个没打过试验补丁的 BASE' % other)
    if s.count(ANCHOR) != 1:
        sys.exit('  ! HomePageFragment.L() 里对主页列表的 setAdapter 调用应恰好出现一次，'
                 '实际 %d 次，中止' % s.count(ANCHOR))

    # v2 清 0，作为布尔值 false（方案 A）或整数 0（方案 B）
    insert = '\n    const/4 v2, 0x0\n\n    ' + COMMENTS[variant] + CALLS[variant]
    s = s.replace(ANCHOR, ANCHOR + insert)
    open(path, 'w', encoding='utf-8').write(s)
    print('  + HomePageFragment.L(): ' + CALLS[variant].strip())


if __name__ == '__main__':
    main()
