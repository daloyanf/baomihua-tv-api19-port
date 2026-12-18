#!/usr/bin/env python3
"""只列 API21 引入、API19 上不存在的 android.* 成员/类（含使用点行号）。

官方包 minSdk 21，R8 可能把 SDK guard 优化掉，所以「上游能跑」不代表 4.4 能跑。
这个脚本用 SDK 的 api-versions.xml 判定成员的 since，只报 since <= 21 的缺口：

- 成员 since 会沿 android-19 jar 的类层级向上找声明类（api-versions.xml 没有
  extends 信息），避免把继承来的成员误报成 since 1。
- 类 since 直接取 api-versions.xml 的 <class since>。

成员/类在 api-versions.xml 里查不到 since 的（无法判定是不是 API21 引入）会单独
列在「未知 since」一节，不会被悄悄丢掉。

用法：
  python3 tools/scan-api21-usage.py [--tree work/27/dec]
                                    [--jar <android-19.jar>]
                                    [--api-versions <android-34/data/api-versions.xml>]

注意：已经加了 SDK guard 的调用同样会被列出，必须人工看调用路径。
"""

import argparse
import collections
import importlib.util
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SIBLING = os.path.join(HERE, 'scan-api19-missing.py')


def load_base():
    spec = importlib.util.spec_from_file_location('scan_api19_missing', SIBLING)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


base = load_base()

DEFAULT_API_VERSIONS = os.path.join(
    base.DEFAULT_SDK, 'platforms', 'android-34', 'data', 'api-versions.xml'
)
MAX_SINCE = 21

INVOKE_RE = re.compile(r'L([^;\s]+);->([^(\s:]+)(\([^)]*\)\S+)')
FIELD_RE = base.FIELD_RE
CLASS_TOKEN_RE = re.compile(r'\bL(android/[^;\s]+);')
INSTRUCTION_PREFIXES = (
    'invoke-', 'new-instance', 'instance-of', 'check-cast',
    'sget', 'sput', 'iget', 'iput', 'filled-new-array', 'const-class',
)


def load_api_versions(path):
    """返回 (class_since, method_since, field_since)。

    method_since 的键是 (类名, "name(desc)")，field_since 的键是 (类名, 字段名)，
    与 api-versions.xml 的写法一致。
    """
    root = ET.parse(path).getroot()
    class_since = {}
    method_since = {}
    field_since = {}
    for c in root.findall('class'):
        cn = c.get('name')
        cs = int(c.get('since') or 1)
        class_since[cn] = cs
        for m in c.findall('method'):
            method_since[(cn, m.get('name'))] = int(m.get('since') or cs)
        for f in c.findall('field'):
            field_since[(cn, f.get('name'))] = int(f.get('since') or cs)
    return class_since, method_since, field_since


def member_since(classes, since_map, cname, member_key):
    """沿 android-19 jar 的层级找声明类，取它的 since；找不到返回 None。"""
    for anc in base.ancestor_names(cname, classes):
        v = since_map.get((anc, member_key))
        if v is not None:
            return v
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--tree', default=base.DEFAULT_TREE, help='apktool 解码树（默认 %(default)s）')
    ap.add_argument('--jar', default=base.DEFAULT_JAR, help='android-19 android.jar（默认 %(default)s）')
    ap.add_argument('--api-versions', default=DEFAULT_API_VERSIONS,
                    help='api-versions.xml（默认 %(default)s）')
    args = ap.parse_args(argv)

    api19 = base.load_jar(args.jar)
    print('api19 classes', len(api19), file=sys.stderr)
    class_since, method_since, field_since = load_api_versions(args.api_versions)
    app_classes = base.collect_app_classes(args.tree)

    methods = collections.defaultdict(list)   # (cls, meth, desc, since) -> uses
    fields = collections.defaultdict(list)    # (cls, field, desc, since) -> uses
    klass = collections.defaultdict(list)     # cls -> uses
    unknown = collections.defaultdict(list)   # (cls, 成员签名) -> uses，since 查不到

    for rel, p in base.iter_smali(args.tree):
        cur = None
        for lineno, line in enumerate(base.read_text(p).splitlines(), 1):
            st = line.split('#', 1)[0].strip()
            if st.startswith('.method'):
                cur = st
            elif st.startswith('.end method'):
                cur = None
            if not st.startswith(INSTRUCTION_PREFIXES):
                continue

            if st.startswith('invoke-'):
                m = INVOKE_RE.search(st)
                if m:
                    c, me, d = m.groups()
                    if c.startswith('android/') and c not in app_classes:
                        if c in api19:
                            if base.resolve_method(api19, c, me, d) is None:
                                since = member_since(api19, method_since, c, me + d)
                                if since is None:
                                    unknown[(c, me + d)].append((rel, cur, lineno))
                                elif since <= MAX_SINCE:
                                    methods[(c, me, d, since)].append((rel, cur, lineno))
                        else:
                            since = class_since.get(c)
                            if since is None:
                                unknown[(c, 'class')].append((rel, cur, lineno))
                            elif since <= MAX_SINCE:
                                klass[c].append((rel, cur, lineno, 'invoke ' + me + d, since))

            for m in FIELD_RE.finditer(st):
                c, f, d = m.groups()
                if not c.startswith('android/') or c in app_classes:
                    continue
                if c in api19:
                    if base.resolve_field(api19, c, f, d) is None:
                        since = member_since(api19, field_since, c, f)
                        if since is None:
                            unknown[(c, f + ':' + d)].append((rel, cur, lineno))
                        elif since <= MAX_SINCE:
                            fields[(c, f, d, since)].append((rel, cur, lineno))
                else:
                    since = class_since.get(c)
                    if since is None:
                        unknown[(c, 'class')].append((rel, cur, lineno))
                    elif since <= MAX_SINCE:
                        klass[c].append((rel, cur, lineno, 'field ' + f + ':' + d, since))

            for m in CLASS_TOKEN_RE.finditer(st):
                c = m.group(1)
                if c in api19 or c in app_classes:
                    continue
                since = class_since.get(c)
                if since is None:
                    unknown[(c, 'class')].append((rel, cur, lineno))
                elif since <= MAX_SINCE:
                    klass[c].append((rel, cur, lineno, st.split()[0], since))

    print('=== API21 METHODS', len(methods))
    for (c, me, d, since), uses in sorted(methods.items(), key=lambda kv: -len(kv[1])):
        print('\n', c + '.' + me + d, 'since', since, 'uses', len(uses))
        for u in uses:
            print('  ', u[0], u[1], 'line', u[2])

    print('\n=== API21 FIELDS', len(fields))
    for (c, f, d, since), uses in sorted(fields.items(), key=lambda kv: -len(kv[1])):
        print('\n', c + '.' + f + ':' + d, 'since', since, 'uses', len(uses))
        for u in uses:
            print('  ', u[0], u[1], 'line', u[2])

    print('\n=== API21 CLASSES', len(klass))
    for c, uses in sorted(klass.items(), key=lambda kv: -len(kv[1])):
        print('\n', c, 'uses', len(uses), 'since', uses[0][4])
        for u in uses[:60]:
            print('  ', u[0], u[1], 'line', u[2], u[3])

    print('\n=== 未知 since（API19 上缺失，但 api-versions.xml 查不到）', len(unknown))
    for (c, member), uses in sorted(unknown.items(), key=lambda kv: -len(kv[1])):
        print('\n', c + '.' + member, 'uses', len(uses))
        for u in uses[:20]:
            print('  ', u[0], u[1], 'line', u[2])
    return 0


if __name__ == '__main__':
    sys.exit(main())
