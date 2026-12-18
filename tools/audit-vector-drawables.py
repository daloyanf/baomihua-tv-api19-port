#!/usr/bin/env python3
"""扫描 APK：哪些布局在 API 19 上会因为 <vector> 崩（invalid drawable tag vector）。

API 19 的框架 Resources 不认识 <vector>。布局里通过
android:background / android:src / android:foreground 直接引用一个只存在于
res/drawable/*.xml 的 <vector> 时，View 构造阶段（TypedArray.getDrawable）
会抛 Resources$NotFoundException，inflate 该布局即崩。

app:srcCompat / app:drawableStartCompat 不会踩（AppCompat 用
VectorDrawableCompat 加载）；带 -v21 及以上限定符的 vector 在 4.4 上不会被选中；
有同密度位图兜底的也不会。

依赖：androguard（pip install androguard）
用法：python3 tools/audit-vector-drawables.py <apk> [--all]
      --all  同时列出 res/layout-v22 等 API 19 用不到的限定符目录
"""
import re
import sys
import zipfile

from androguard.core.apk import APK
from androguard.core.axml import AXMLPrinter

RISKY_ATTRS = ('android:background', 'android:src', 'android:foreground')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        sys.exit(__doc__)
    apk_path = args[0]
    show_all = '--all' in sys.argv

    apk = APK(apk_path)
    arsc = apk.get_android_resources()
    zf = zipfile.ZipFile(apk_path)
    names = set(zf.namelist())
    pkg = arsc.get_packages_names()[0]

    root_cache = {}

    def root_tag(path):
        if path not in root_cache:
            try:
                xml = AXMLPrinter(zf.read(path)).get_xml().decode('utf-8', 'replace')
                m = re.search(r'<([\w.:-]+)', xml.split('?>', 1)[-1])
                root_cache[path] = m.group(1) if m else '?'
            except Exception as e:  # noqa
                root_cache[path] = '?%s' % e
        return root_cache[path]

    def files_for(rid):
        tname, kname = arsc.get_id(pkg, rid)[:2]
        out = []
        for cfg, _entry in arsc.get_res_configs(rid):
            q = cfg.get_qualifier()
            d = 'res/%s%s/' % (tname, ('-' + q) if q else '')
            for ext in ('.xml', '.png', '.webp', '.9.png', '.jpg'):
                if d + kname + ext in names:
                    out.append(d + kname + ext)
                    break
        return tname, kname, out

    def is_vector_on_19(paths):
        for p in paths:
            if not p.endswith('.xml'):
                return False  # 有位图兜底
            if re.search(r'-v(2[1-9]|[3-9]\d)\b', p):
                continue  # 只在 API 21+ 生效
            return root_tag(p) == 'vector'
        return False

    rows = []
    for n in sorted(names):
        if not re.match(r'res/layout[^/]*/.*\.xml$', n):
            continue
        if not show_all and not re.match(r'res/layout/', n):
            continue  # API 19 只用 res/layout/
        try:
            xml = AXMLPrinter(zf.read(n)).get_xml().decode('utf-8', 'replace')
        except Exception as e:  # noqa
            print('!! cannot decode', n, e)
            continue
        for m in re.finditer(r'<([\w.]+)([^>]*)>', xml):
            tag, attrs = m.group(1), m.group(2)
            for attr in RISKY_ATTRS:
                am = re.search(r'\b' + re.escape(attr) + r'="@7F([0-9A-Fa-f]{6})"', attrs)
                if not am:
                    continue
                rid = int('7F' + am.group(1), 16)
                tname, kname, paths = files_for(rid)
                if tname != 'drawable' or not is_vector_on_19(paths):
                    continue
                rows.append((n, tag.split('.')[-1], attr, kname, paths))

    print('%-46s %-26s %-20s %-24s %s' % ('layout', 'view', 'attr', 'drawable', 'files'))
    for r in rows:
        print('%-46s %-26s %-20s %-24s %s' % r)
    print()
    print('risky references:', len(rows))
    print('distinct drawables:', sorted({r[3] for r in rows}))
    print('distinct layouts:', len({r[0] for r in rows}))
    return 1 if rows else 0


if __name__ == '__main__':
    sys.exit(main())
