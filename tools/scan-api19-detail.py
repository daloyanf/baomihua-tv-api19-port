#!/usr/bin/env python3
"""按文件列出 API19 上不存在的 android.* 成员/类的使用点。

是 tools/scan-api19-missing.py 的「按文件展开」版本：前者按类聚合，这里给出
每个 smali 文件、每个方法里的具体调用点，外加 API19 jar 里根本没有的类。

用法：
  python3 tools/scan-api19-detail.py [--tree work/27/dec] [--jar <android-19.jar>]

注意：已经加了 SDK guard 的调用同样会被列出，必须人工看调用路径。
"""

import argparse
import collections
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIBLING = os.path.join(HERE, 'scan-api19-missing.py')


def load_base():
    spec = importlib.util.spec_from_file_location('scan_api19_missing', SIBLING)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


base = load_base()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--tree', default=base.DEFAULT_TREE, help='apktool 解码树（默认 %(default)s）')
    ap.add_argument('--jar', default=base.DEFAULT_JAR, help='android-19 android.jar（默认 %(default)s）')
    args = ap.parse_args(argv)

    classes = base.load_jar(args.jar)
    print('api19 classes', len(classes), file=sys.stderr)
    app_classes = base.collect_app_classes(args.tree)

    missing_method = []
    missing_field = []
    missing_class = collections.defaultdict(list)

    for rel, p in base.iter_smali(args.tree):
        cur = None
        for line in base.read_text(p).splitlines():
            st = line.split('#', 1)[0].strip()
            if st.startswith('.method'):
                cur = st
            elif st.startswith('.end method'):
                cur = None
            if st.startswith('invoke-'):
                m = base.METHOD_RE.search(st)
                if not m:
                    continue
                c, me, d = m.group(1), m.group(2), m.group(3)
                if not c.startswith('android/') or c in app_classes:
                    continue
                if c in classes:
                    if base.resolve_method(classes, c, me, d) is None:
                        missing_method.append((rel, cur, c, me, d))
                else:
                    missing_class[c].append((rel, cur, 'invoke', me + d))
            elif st.startswith(('sget', 'sput', 'iget', 'iput')):
                m = base.FIELD_RE.search(st)
                if not m:
                    continue
                c, f, d = m.group(1), m.group(2), m.group(3)
                if not c.startswith('android/') or c in app_classes:
                    continue
                if c in classes:
                    if base.resolve_field(classes, c, f, d) is None:
                        missing_field.append((rel, cur, c, f, d))
                else:
                    missing_class[c].append((rel, cur, 'field', f))

    by = collections.defaultdict(list)
    for rec in missing_method:
        by[rec[0]].append(rec)
    print('FILES_WITH_MISSING_MEMBERS', len(by))
    for rel in sorted(by, key=lambda r: (-len(by[r]), r)):
        print('\n###', rel, len(by[rel]))
        for rec in by[rel]:
            print(rec[2] + '.' + rec[3] + rec[4], '\t', rec[1])

    print('\nMISSING_CLASSES_TOTAL', len(missing_class))
    for c, uses in sorted(missing_class.items(), key=lambda kv: -len(kv[1])):
        print('\n@@', c, len(uses))
        for u in uses[:12]:
            print('  ', u[0], u[1], u[3])

    print('\nFIELDS', len(missing_field))
    for rec in missing_field:
        print(rec[0], rec[2] + '.' + rec[3] + ':' + rec[4], 'in', rec[1])
    return 0


if __name__ == '__main__':
    sys.exit(main())
