#!/usr/bin/env python3
"""选季弹窗的 vector drawable 换成同尺寸 PNG（API19 兼容），幂等。

背景：item_season_selector / item_season_version 用 android:background /
android:src 直接引用 <vector>（ic_right_arrow、ic_checked_default）。
API 19 的框架 Resources 不认识 <vector>，inflate 条目时抛
Resources$NotFoundException（invalid drawable tag vector），选季弹窗一建条目
就崩，表现为点详情页「第X季」按钮后直接退回主界面。

做法与 v1.3.0 的 ic_chevron_down 相同：只改 resources.arsc 里的文件路径
xml->png（等长，原位替换），并把 ZIP 里的对应条目换成 PNG。资源 ID、布局、
代码都不动；PNG 放在 res/drawable/（mdpi，1px = 1dp），与原 vector 的
android:width/height 一致。

用法：python3 patch_resources.py <in.apk> <out.apk>
"""
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))

# 需要换 PNG 的 drawable（名字同时是 res/ 下的文件名）
DRAWABLES = ['ic_right_arrow', 'ic_checked_default']

SIGNATURE_FILES = {'META-INF/CERT.RSA', 'META-INF/CERT.SF', 'META-INF/MANIFEST.MF'}


def main(src, dst):
    pngs = {}
    for name in DRAWABLES:
        p = os.path.join(HERE, 'res', name + '.png')
        if not os.path.exists(p):
            sys.exit('missing ' + p + '（先跑 gen_png.py 生成）')
        with open(p, 'rb') as f:
            pngs[name] = f.read()

    with zipfile.ZipFile(src) as z:
        arsc = bytearray(z.read('resources.arsc'))
        names = set(z.namelist())

    # 1) resources.arsc：res/drawable/<name>.xml -> .png（原位，等长）
    for name in DRAWABLES:
        xml = ('res/drawable/%s.xml' % name).encode()
        png = ('res/drawable/%s.png' % name).encode()
        pos = arsc.find(xml)
        if pos < 0:
            if png in arsc:
                print('  = already applied:', name)
                continue
            sys.exit('  ! path not found in resources.arsc: ' + name)
        if arsc.find(xml, pos + 1) >= 0:
            sys.exit('  ! path duplicated in resources.arsc, aborting: ' + name)
        arsc[pos + len(xml) - 3:pos + len(xml)] = b'png'
        if xml.decode() not in names:
            sys.exit('  ! zip entry missing: ' + xml.decode())
        print('  + arsc: %s.xml -> %s.png' % (name, name))

    # 2) ZIP：换条目 + 换 arsc，去掉旧签名（由 build.sh 重新签）
    replace = {('res/drawable/%s.xml' % n): ('res/drawable/%s.png' % n, pngs[n]) for n in DRAWABLES}
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, 'w') as zout:
        for it in zin.infolist():
            if it.filename in SIGNATURE_FILES:
                continue
            name, data, ctype = it.filename, None, it.compress_type
            if name in replace:
                name, data = replace[name]
                ctype = zipfile.ZIP_DEFLATED
            elif name == 'resources.arsc':
                data = bytes(arsc)
            else:
                data = zin.read(name)
            zi = zipfile.ZipInfo(name, date_time=it.date_time)
            zi.compress_type = ctype
            zi.external_attr = it.external_attr
            zi.create_system = it.create_system
            zout.writestr(zi, data)
    print('resource patch:', dst)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
