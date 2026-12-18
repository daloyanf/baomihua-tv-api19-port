#!/usr/bin/env python3
"""扫描 APK：哪些 style 的 parent 是框架样式的裸 ID，在 API 19 上会撞成别的样式。

背景：官方包 minSdk 21，构建时 -v21 变体被提升成默认值，style 的 parent 存成
裸 ID（如 0x01030287，在 API 21+ 上是 android:Widget.Material.TextView）。
公开（public）框架资源的 ID 各版本一致；私有样式的 ID 不保证，4.4 上同一个
数字往往是另一个无关样式。TextView 默认样式就是撞成了
Widget.Holo.Light.Button.Borderless（Holo 按钮），由
patches/upstream-2.6.27/patch_textview_style.py 修掉。

要显示 4.4 上私有样式叫什么，脚本会用 aapt 把 SDK 的 platforms/android-19
框架资源重新编一遍，得到含私有样式的完整 ID 表（第一次约 1~2 分钟，可用
--cache 存下来复用）。拿不到这张表时，私有 ID 只标成「非公开」。

依赖：aapt2（在 PATH 或 build-tools 里）；可选 aapt + platforms/android-19
用法：python3 tools/audit-style-parents.py <apk> [--cache <文件>] [--framework-res <目录>]
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile


def find_tool(name, extra_dirs=()):
    for d in extra_dirs:
        p = os.path.join(d, name)
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return shutil.which(name)


def build_api19_table(res_dir, aapt, work):
    """重新编 android-19 的框架资源，返回 {style id: name}（含私有样式）。"""
    src = os.path.join(work, 'src')
    shutil.copytree(res_dir, src)
    # symbols.xml 只给构建系统生成 R.java 用，aapt 不认
    symbols = os.path.join(src, 'values', 'symbols.xml')
    if os.path.exists(symbols):
        os.remove(symbols)
    with open(os.path.join(src, '..', 'AndroidManifest.xml'), 'w') as f:
        f.write('<?xml version="1.0" encoding="utf-8"?>\n'
                '<manifest xmlns:android="http://schemas.android.com/apk/res/android" '
                'package="android"><application/></manifest>\n')
    os.makedirs(os.path.join(work, 'out'))
    # aapt 对「声明为 public 但没定义」的符号报 error，stderr 噪声很大，只在失败时拿出来看
    res = subprocess.run([aapt, 'package', '-f', '-m', '-x', '-J', os.path.join(work, 'out'),
                          '-M', os.path.join(work, 'AndroidManifest.xml'), '-S', src],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        sys.exit('aapt 编译 %s 失败（rc=%d）：\n%s' % (res_dir, res.returncode,
                 res.stderr.decode('utf-8', 'replace').strip()[-600:]))
    rjava = open(os.path.join(work, 'out', 'android', 'R.java'), errors='replace').read()
    block = rjava[rjava.index('public static final class style {'):
                  rjava.index('public static final class styleable {')]
    return {int(h, 16): n for n, h in re.findall(r'int (\w+)=0x([0-9a-f]+);', block)}


def load_api19_table(cache, res_dir, aapt):
    if cache and os.path.exists(cache):
        table = {}
        for line in open(cache):
            h, name = line.split()
            table[int(h, 16)] = name
        return table
    if not (res_dir and os.path.isdir(res_dir) and aapt):
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        table = build_api19_table(res_dir, aapt, tmp)
    if cache:
        with open(cache, 'w') as f:
            for i in sorted(table):
                f.write('0x%08x %s\n' % (i, table[i]))
    return table


def apk_style_parents(aapt2, apk):
    """{框架 parent id: [用到它的 style 名]}，只收 0x01xxxxxx 的框架引用。"""
    dump = subprocess.check_output([aapt2, 'dump', 'resources', apk], stderr=subprocess.DEVNULL)
    refs, cur = {}, None
    for line in dump.decode('utf-8', 'replace').split('\n'):
        m = re.match(r'\s*resource 0x[0-9a-f]+ style/(\S+) PUBLIC', line)
        if m:
            cur = m.group(1)
            continue
        m = re.match(r'\s*(\([^)]*\) )?\(style\) size=\d+ parent=0x(01[0-9a-f]+)', line)
        if m and cur and cur not in refs.setdefault(int(m.group(2), 16), []):
            refs[int(m.group(2), 16)].append(cur)
    return refs


def main():
    args = sys.argv[1:]
    opts = {}
    positional = []
    i = 0
    while i < len(args):
        if args[i] in ('--cache', '--framework-res', '--aapt', '--aapt2'):
            opts[args[i]] = args[i + 1]
            i += 2
        else:
            positional.append(args[i])
            i += 1
    if not positional:
        sys.exit(__doc__)
    apk = positional[0]

    sdk = os.environ.get('ANDROID_HOME') or os.environ.get('ANDROID_SDK_ROOT') \
        or os.path.expanduser('~/.local/share/android-sdk')
    build_tools = sorted(glob.glob(os.path.join(sdk, 'build-tools', '*', '')), reverse=True)
    aapt2 = find_tool(opts.get('--aapt2', 'aapt2'), build_tools)
    aapt = find_tool(opts.get('--aapt', 'aapt'), build_tools)
    if not aapt2:
        sys.exit('找不到 aapt2（放到 PATH，或用 --aapt2 指定）')
    res_dir = opts.get('--framework-res', os.path.join(sdk, 'platforms', 'android-19', 'data', 'res'))
    table = load_api19_table(opts.get('--cache'), res_dir, aapt)

    pub = set()
    public_xml = os.path.join(res_dir, 'values', 'public.xml')
    if os.path.exists(public_xml):
        pub = {int(h, 16) for h in re.findall(r'<public type="style" name="[^"]+" id="0x([0-9a-f]+)"',
                                              open(public_xml).read())}

    refs = apk_style_parents(aapt2, apk)
    groups = {'public': [], 'private': [], 'missing': []}
    for pid in sorted(refs):
        if pid in pub:
            groups['public'].append((pid, table.get(pid, '(公开)')))
        elif pid in table:
            groups['private'].append((pid, table[pid]))
        else:
            groups['missing'].append((pid, None))

    print('%-48s %-8s %-44s %s' % ('APK 里的 parent', '在 4.4 上', '4.4 的样式名', '用到它的 style'))
    for title, key in (('公开样式：ID 各版本一致，没问题', 'public'),
                       ('私有样式：4.4 上是另一个东西', 'private'),
                       ('4.4 上不存在的 ID' if table else '拿不到 4.4 样式表，无法判断', 'missing')):
        print('\n## %s（%d 个）' % (title, len(groups[key])))
        for pid, name in groups[key]:
            users = refs[pid]
            print('0x%08x %-40s x%-3d %s' % (pid, name or '(无)', len(users), ', '.join(users[:3])))
    # 没有样式表时不能把「无法判断」当成冲突
    bad = len(groups['private']) + (len(groups['missing']) if table else 0)
    print('\n框架 parent 共 %d 个：公开 %d，撞到别的样式 %d，缺失 %d%s'
          % (len(refs), len(groups['public']), len(groups['private']), len(groups['missing']),
             '' if table else '（未拿到 4.4 私有样式表，非公开的 ID 无法进一步判断）'))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
