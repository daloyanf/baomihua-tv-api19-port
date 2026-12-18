#!/usr/bin/env python3
"""把设置页仍被框架 ImageView 直接加载的 vector drawable 换成同尺寸 PNG（幂等）。

背景：H1 真机点 设置 → 缓存总大小 崩：
  android.view.InflateException: Binary XML file line #5: Error inflating class ImageView
  Caused by: Resources$NotFoundException: File res/drawable/ic_radio_unchecked.xml
  Caused by: XmlPullParserException: invalid drawable tag vector
`item_cache_size` / `item_external_storage_card` 用 `android:src` 直接引用 <vector>，
4.4 框架 Resources 不认 vector；并且适配器/Activity 还在运行时用
`setImageResource(ic_radio_checked/unchecked, ic_storage_checked/unchecked)` 切换图标。
把 5 个设置为图标 + Sentry 弹窗 logo 共 6 个 vector 换成同尺寸 PNG（其余 vector 已走
app:srcCompat/ResCompat 或未被加载；tools/audit-vector-drawables.py 可复核），
资源名/ID 不变，无需改布局或 smali。

PNG 由 vector pathData 用 cairosvg 8x 超采样后 LANCZOS 缩回 1x（1px=1dp，与其它
ic_* PNG 做法一致）。用法：python3 fix_settings_vectors.py <dec目录>
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = [
    "ic_radio_unchecked",
    "ic_radio_checked",
    "ic_storage_unchecked",
    "ic_storage_checked",
    "ic_hard_drive",
    "sentry_logo_dark",
]


def main():
    if len(sys.argv) != 2:
        sys.exit("用法: fix_settings_vectors.py <dec目录>")
    dec = sys.argv[1]
    ddir = os.path.join(dec, "res/drawable")
    changed = []
    for name in NAMES:
        xml = os.path.join(ddir, name + ".xml")
        png_src = os.path.join(HERE, "res", name + ".png")
        png_dst = os.path.join(ddir, name + ".png")
        if not os.path.isfile(png_src):
            sys.exit("fix_settings_vectors: 缺少补丁 PNG: " + png_src)
        if os.path.isfile(xml):
            os.remove(xml)
            changed.append(name)
        shutil.copyfile(png_src, png_dst)
    if changed:
        print("fix_settings_vectors: 替换 %d 个 vector 为 PNG: %s" % (len(changed), ", ".join(changed)))
    else:
        print("fix_settings_vectors: 已替换为 PNG（跳过）")


if __name__ == "__main__":
    main()
