#!/usr/bin/env python3
"""扫解码树里 API19（android-19 android.jar）上不存在的 android.* 成员。

用途：官方包 minSdk 21，直接跑在 4.4 上会 NoSuchMethodError / NoSuchFieldError /
NoClassDefFoundError / VerifyError。这个脚本按 android-19 的 jar 解析出类层级
（含继承与接口），再扫 smali 里的 invoke-*/sget/sput/iget/iput 引用，列出
API19 上解析不到的成员。

另外两个脚本会 import 本文件里的解析函数：
  tools/scan-api19-detail.py   按文件列出使用点
  tools/scan-api21-usage.py    只看 API21 引入的成员/类

用法：
  python3 tools/scan-api19-missing.py [--tree work/27/dec] [--jar <android-19.jar>]

注意：扫描会把「已经加了 SDK guard 的调用」也报出来，必须人工看调用路径。
"""

import argparse
import collections
import os
import re
import struct
import sys
import zipfile

DEFAULT_SDK = (
    os.environ.get('ANDROID_SDK_ROOT')
    or os.environ.get('ANDROID_HOME')
    or os.path.expanduser('~/.local/share/android-sdk')
)
DEFAULT_JAR = os.path.join(DEFAULT_SDK, 'platforms', 'android-19', 'android.jar')
DEFAULT_TREE = 'work/27/dec'
SMALI_DIRS = ('smali', 'smali_classes2', 'smali_classes3')

CLASS_RE = re.compile(r'^\.class.*?(L[^;]+);', re.M)
METHOD_RE = re.compile(r'L([^;\s]+);->([^(\s:]+)(\([^)]*\)\S+)')
FIELD_RE = re.compile(r'L([^;\s]+);->([^:\s]+):([^\s]+)')


def parse_class(data):
    """解析一个 .class 的常量池 + 字段/方法表（只需要层级与成员签名）。"""
    assert data[:4] == b'\xca\xfe\xba\xbe', 'not a class file'
    p = 8
    cp_count = struct.unpack_from('>H', data, p)[0]
    p += 2
    cp = [None] * cp_count
    i = 1
    while i < cp_count:
        tag = data[p]
        p += 1
        if tag == 1:
            ln = struct.unpack_from('>H', data, p)[0]
            p += 2
            cp[i] = ('utf8', data[p:p + ln].decode('utf-8', 'replace'))
            p += ln
        elif tag in (3, 4):
            cp[i] = (tag, data[p:p + 4])
            p += 4
        elif tag in (5, 6):
            cp[i] = (tag, data[p:p + 8])
            p += 8
            i += 1
        elif tag in (7, 8, 16, 19, 20):
            cp[i] = (tag, struct.unpack_from('>H', data, p)[0])
            p += 2
        elif tag in (9, 10, 11, 12, 17, 18):
            cp[i] = (tag, struct.unpack_from('>HH', data, p))
            p += 4
        elif tag == 15:
            cp[i] = (tag, data[p:p + 3])
            p += 3
        else:
            raise ValueError('unknown constant pool tag %d' % tag)
        i += 1

    _access, this, sup, ifc = struct.unpack_from('>HHHH', data, p)
    p += 8

    def cname(idx):
        if idx == 0:
            return None
        ent = cp[idx]
        assert ent[0] == 7, ent
        return cp[ent[1]][1]

    def utf(idx):
        return cp[idx][1]

    interfaces = []
    for _ in range(ifc):
        interfaces.append(cname(struct.unpack_from('>H', data, p)[0]))
        p += 2

    methods = []
    fields = []
    for kind in ('fields', 'methods'):
        cnt = struct.unpack_from('>H', data, p)[0]
        p += 2
        arr = []
        for _ in range(cnt):
            _acc, nidx, didx, ac = struct.unpack_from('>HHHH', data, p)
            p += 8
            arr.append((utf(nidx), utf(didx)))
            for _ in range(ac):
                _anidx, alen = struct.unpack_from('>HI', data, p)
                p += 6 + alen
        if kind == 'fields':
            fields = arr
        else:
            methods = arr
    return {
        'name': cname(this),
        'super': cname(sup),
        'interfaces': interfaces,
        'methods': methods,
        'fields': fields,
    }


def load_jar(jar_path=DEFAULT_JAR):
    """返回 {类名: 解析结果}。"""
    classes = {}
    with zipfile.ZipFile(jar_path) as z:
        for n in z.namelist():
            if n.endswith('.class'):
                classes[n[:-6]] = parse_class(z.read(n))
    return classes


def ancestor_names(name, classes, include_self=True):
    out = []
    stack = [name] if include_self else []
    while stack:
        n = stack.pop()
        if n in out:
            continue
        out.append(n)
        c = classes.get(n)
        if not c:
            continue
        if c['super']:
            stack.append(c['super'])
        for i in c['interfaces']:
            stack.append(i)
    return out


def resolve_method(classes, cname, meth, desc):
    """返回声明该方法的类名；API19 上找不到返回 None。"""
    for n in ancestor_names(cname, classes):
        c = classes.get(n)
        if not c:
            continue
        for mn, md in c['methods']:
            if mn == meth and md == desc:
                return n
    return None


def resolve_field(classes, cname, fname, desc):
    for n in ancestor_names(cname, classes):
        c = classes.get(n)
        if not c:
            continue
        for fn, fd in c['fields']:
            if fn == fname and fd == desc:
                return n
    return None


def iter_smali(tree=DEFAULT_TREE):
    """产出 (相对 tree 的路径, 绝对/相对路径)。"""
    for d in SMALI_DIRS:
        root = os.path.join(tree, d)
        if not os.path.isdir(root):
            continue
        for dp, _dirs, files in os.walk(root):
            for fn in sorted(files):
                if fn.endswith('.smali'):
                    p = os.path.join(dp, fn)
                    yield os.path.relpath(p, tree), p


def read_text(path):
    with open(path, encoding='utf-8', errors='ignore') as f:
        return f.read()


def collect_app_classes(tree=DEFAULT_TREE):
    """应用自己定义的类名（避免把应用类当成平台类）。"""
    app = set()
    for _rel, p in iter_smali(tree):
        m = CLASS_RE.search(read_text(p))
        if m:
            app.add(m.group(1)[1:])
    return app


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--tree', default=DEFAULT_TREE, help='apktool 解码树（默认 %(default)s）')
    ap.add_argument('--jar', default=DEFAULT_JAR, help='android-19 android.jar（默认 %(default)s）')
    args = ap.parse_args(argv)

    classes = load_jar(args.jar)
    print('api19 classes', len(classes), file=sys.stderr)
    app_classes = collect_app_classes(args.tree)

    miss_methods = collections.Counter()
    miss_method_ex = collections.defaultdict(list)
    miss_fields = collections.Counter()
    miss_field_ex = collections.defaultdict(list)

    for rel, p in iter_smali(args.tree):
        cur = None
        for line in read_text(p).splitlines():
            st = line.split('#', 1)[0].strip()
            if st.startswith('.method'):
                cur = st
            elif st.startswith('.end method'):
                cur = None
            if not st.startswith(('invoke-', 'sget', 'sput', 'iget', 'iput')):
                continue
            if st.startswith('invoke-'):
                m = METHOD_RE.search(st)
                if not m:
                    continue
                c, me, d = m.group(1), m.group(2), m.group(3)
                if not c.startswith('android/') or c in app_classes or c not in classes:
                    continue
                if resolve_method(classes, c, me, d) is None:
                    key = (c, me, d)
                    miss_methods[key] += 1
                    if len(miss_method_ex[key]) < 3:
                        miss_method_ex[key].append((rel, cur))
            else:
                m = FIELD_RE.search(st)
                if not m:
                    continue
                c, f, d = m.group(1), m.group(2), m.group(3)
                if not c.startswith('android/') or c in app_classes or c not in classes:
                    continue
                if resolve_field(classes, c, f, d) is None:
                    key = (c, f, d)
                    miss_fields[key] += 1
                    if len(miss_field_ex[key]) < 3:
                        miss_field_ex[key].append((rel, cur))

    print('MISSING METHODS', len(miss_methods))
    by = collections.defaultdict(list)
    for (c, me, d), n in miss_methods.items():
        by[c].append((n, me, d, miss_method_ex[(c, me, d)]))
    for c in sorted(by, key=lambda k: -sum(x[0] for x in by[k])):
        print('\n==', c)
        for n, me, d, ex in sorted(by[c], key=lambda x: -x[0])[:15]:
            print(' %3d %s%s  e.g. %s' % (n, me, d, ex[:2]))

    print('\nMISSING FIELDS', len(miss_fields))
    by = collections.defaultdict(list)
    for (c, f, d), n in miss_fields.items():
        by[c].append((n, f, d, miss_field_ex[(c, f, d)]))
    for c in sorted(by, key=lambda k: -sum(x[0] for x in by[k])):
        print('\n==', c)
        for n, f, d, ex in sorted(by[c], key=lambda x: -x[0])[:10]:
            print(' %3d %s:%s  e.g. %s' % (n, f, d, ex[:2]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
