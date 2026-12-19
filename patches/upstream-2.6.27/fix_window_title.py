#!/usr/bin/env python3
"""给 Theme.Filmly 明确加上 android:windowNoTitle=true（幂等）。

背景：4.4（API19）上 Theme.Filmly 的父样式链解析不到 framework 的
android:windowNoTitle，而 `android:windowActionBar=false` 只关掉 ActionBar，
不会关掉 PhoneWindow 的旧式 25dp 标题栏（R.layout.screen_title 里的
TextView @android:id/title，文字是应用名「网易爆米花」）。结果是每个
Activity 的 decor 顶部多出一条约 38px 的透明标题栏：
  - 主界面左上角多一行纯白文字「网易爆米花」；
  - 内容区从 y=38 开始变成 1920x1042，播放器的 16:9 画面只能按 1852x1042
    居中，左右各留 34px 黑边。
v1.5.2（2.6.22）的 Theme.Filmly 里有这条；2.6.27 重做适配时漏掉了，
tree.patch 只补了 android:windowActionBar=false。

用法：python3 fix_window_title.py <dec目录>
"""
import re
import sys

STYLES = "res/values/styles.xml"


def main():
    if len(sys.argv) != 2:
        sys.exit("用法: fix_window_title.py <dec目录>")
    path = sys.argv[1].rstrip("/") + "/" + STYLES
    s = open(path, encoding="utf-8").read()
    m = re.search(
        r'(<style name="Theme\.Filmly" parent="@style/Theme\.MaterialComponents\.DayNight\.NoActionBar">\n)(.*?)(    </style>)',
        s,
        re.S,
    )
    if not m:
        sys.exit("fix_window_title: 找不到 Theme.Filmly 样式块")
    body = m.group(2)
    if 'name="android:windowNoTitle"' in body:
        print("fix_window_title: 已存在 android:windowNoTitle，跳过")
        return
    anchor = '        <item name="android:windowActionBar">false</item>\n'
    if anchor not in body:
        sys.exit("fix_window_title: Theme.Filmly 里找不到 android:windowActionBar")
    body = body.replace(
        anchor,
        anchor + '        <item name="android:windowNoTitle">true</item>\n',
        1,
    )
    s = s[: m.start(2)] + body + s[m.end(2):]
    open(path, "w", encoding="utf-8").write(s)
    print("fix_window_title: Theme.Filmly 已加 android:windowNoTitle=true")


if __name__ == "__main__":
    main()
