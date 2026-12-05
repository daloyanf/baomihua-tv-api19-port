#!/usr/bin/env python3
"""把选季弹窗用到的两个 vector drawable 渲染成 1x PNG（供 patch_resources.py 换包用）。

为什么需要：item_season_selector / item_season_version 用
android:background / android:src 直接引用 <vector>，API 19 的框架 Resources
不认识 <vector>，inflate 条目时抛 Resources$NotFoundException
（invalid drawable tag vector），弹窗一建条目就崩，表现为点「第X季」退回主界面。

渲染方式：把 Android pathData 逐条转成等价 SVG，用 cairosvg 以 8x 超采样渲染，
再用 PIL LANCZOS 缩回 1x（1px = 1dp，放 res/drawable/ 即 mdpi，与 v1.3.0
ic_chevron_down 的做法一致）。

依赖：cairosvg、Pillow（只在重新生成 PNG 时需要；补丁本身只用现成 PNG）。
用法：python3 gen_png.py [输出目录]   默认输出到 ./res
"""
import io
import os
import sys

import cairosvg
from PIL import Image

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'res')

# 与 APK 内 res/drawable/ic_right_arrow.xml / ic_checked_default.xml 一一对应。
# Android 的 A 指令写成 "A rx,ry rot,large,sweep x y"，SVG 需要用空格分隔参数。
ICONS = {
    'ic_right_arrow': {
        'w': 8, 'h': 14,
        'paths': [
            {
                'd': 'M0.293,0.293C0.683,-0.098 1.317,-0.098 1.707,0.293L7.707,6.293'
                     'C8.098,6.683 8.098,7.317 7.707,7.707L1.707,13.707'
                     'C1.317,14.098 0.683,14.098 0.293,13.707'
                     'C-0.098,13.317 -0.098,12.683 0.293,12.293L5.586,7L0.293,1.707'
                     'C-0.098,1.317 -0.098,0.683 0.293,0.293Z',
                'fill': '#FFFFFF',
            },
        ],
    },
    'ic_checked_default': {
        'w': 21, 'h': 20,
        'paths': [
            {
                'd': 'M10.5,1.111L10.5,1.111A8.889 8.889 0 0 1 19.389 10L19.389,10'
                     'A8.889 8.889 0 0 1 10.5 18.889L10.5,18.889'
                     'A8.889 8.889 0 0 1 1.611 10L1.611,10'
                     'A8.889 8.889 0 0 1 10.5 1.111z',
                'fill': '#5980FF',
            },
            {
                'd': 'M15.315,6.991L8.694,13.611L5.685,10.602',
                'fill': 'none',
                'stroke': '#FFFFFF',
                'stroke-width': 1.7,
                'stroke-linecap': 'round',
                'stroke-linejoin': 'round',
            },
        ],
    },
}

S = 8  # 超采样倍数


def svg_of(icon):
    body = []
    for p in icon['paths']:
        attrs = ' '.join('%s="%s"' % (k, v) for k, v in p.items() if k != 'd')
        body.append('<path %s d="%s"/>' % (attrs, p['d']))
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">%s</svg>'
        % (icon['w'] * S, icon['h'] * S, icon['w'], icon['h'], ''.join(body))
    )


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, icon in ICONS.items():
        png = cairosvg.svg2png(bytestring=svg_of(icon).encode('utf-8'))
        im = Image.open(io.BytesIO(png)).convert('RGBA')
        im = im.resize((icon['w'], icon['h']), Image.LANCZOS)
        path = os.path.join(OUT, name + '.png')
        im.save(path, 'PNG', optimize=True)
        alpha = im.getchannel('A')
        print('%-22s %dx%d  alpha=%s  %d bytes' % (name, im.width, im.height, alpha.getextrema(), os.path.getsize(path)))


if __name__ == '__main__':
    main()
