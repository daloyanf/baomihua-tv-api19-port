#!/usr/bin/env python3
"""API19：把 TextView 默认样式的 parent 改回 4.4 有的 Widget.TextView（幂等）。

背景：4.4 上所有 TextView 都是「可聚焦 + 可点击」，遥控器焦点会落到行标题、
面板标题、封面下的剧名这些不该有焦点的文字上；同时每个 TextView 都被撑到
最小 64x48dp、左右各多 4dp 内边距、文字居中。

根因：主题里的 android:textViewStyle -> Widget.AppCompat.TextView ->
Base.Widget.AppCompat.TextView。官方包 minSdk 21，构建时只留下了这个样式的
-v21 变体，它的 parent 存的是裸 ID 0x01030287（API 21+ 的
android:Widget.Material.TextView）。框架样式的数字 ID 跨版本不稳定：在 4.4 上
0x01030287 是 Widget.Holo.Light.Button.Borderless，往上继承到 Widget.Button
（focusable/clickable=true、minWidth/minHeight、paddingStart/End、gravity=center）。

做法：只改 resources.arsc 里 Base.Widget.AppCompat.TextView 各配置变体的
parent 字段（每个 4 字节），0x01030287 -> 0x01030022
（android:Widget.TextView，API 1 起公开、各版本同 ID）。不重编资源，
资源 ID、布局、代码都不动，是 07 换 drawable 路径那种原位补丁。

用法：python3 patch_textview_style.py <in.apk> <out.apk>
"""
import struct
import sys
import zipfile

STYLE_KEY = 'Base.Widget.AppCompat.TextView'
PARENT_MATERIAL_TEXTVIEW = 0x01030287   # android:Widget.Material.TextView（API 21+）在包里的裸 ID
PARENT_WIDGET_TEXTVIEW = 0x01030022     # android:Widget.TextView（API 1 起公开）

SIGNATURE_SUFFIXES = ('.SF', '.RSA', '.DSA', '.EC')   # 与 is_signature_entry() 里的大写名比较


def _u16(b, o):
    return struct.unpack_from('<H', b, o)[0]


def _u32(b, o):
    return struct.unpack_from('<I', b, o)[0]


def _string_pool(b, off):
    """解码 ResStringPool；返回字符串列表。UTF-8 / UTF-16 两种编码都支持。"""
    header_size, count = _u16(b, off + 2), _u32(b, off + 8)
    flags, strings_start = _u32(b, off + 16), _u32(b, off + 20)
    utf8 = bool(flags & (1 << 8))
    out = []
    for i in range(count):
        p = off + strings_start + _u32(b, off + header_size + 4 * i)
        if utf8:
            n = b[p]
            p += 1
            if n & 0x80:
                n = ((n & 0x7f) << 8) | b[p]
                p += 1
            n = b[p]
            p += 1
            if n & 0x80:
                n = ((n & 0x7f) << 8) | b[p]
                p += 1
            out.append(bytes(b[p:p + n]).decode('utf-8', 'replace'))
        else:
            n = _u16(b, p)
            p += 2
            if n & 0x8000:
                n = ((n & 0x7fff) << 16) | _u16(b, p)
                p += 2
            out.append(bytes(b[p:p + 2 * n]).decode('utf-16-le', 'replace'))
    return out


def _entries(b):
    """遍历 resources.arsc，产出 (类型名, 键名, 配置的 sdkVersion, 条目偏移, 条目 flags)。"""
    off = _u16(b, 2)
    for _ in range(_u32(b, 8)):
        while _u16(b, off) != 0x0200:          # 跳过包之前的非 package 块
            off += _u32(b, off + 4)
        p_header, p_size = _u16(b, off + 2), _u32(b, off + 4)
        type_strings = _string_pool(b, off + _u32(b, off + 268))
        key_strings = _string_pool(b, off + _u32(b, off + 276))
        p = off + p_header
        while p < off + p_size:
            ctype, cheader, csize = _u16(b, p), _u16(b, p + 2), _u32(b, p + 4)
            if ctype == 0x0201:                # ResTable_type（0x0202 是 ResTable_typeSpec）
                tid, entry_count = b[p + 8], _u32(b, p + 12)
                entries_start = _u32(b, p + 16)
                cfg_size = _u32(b, p + 20)     # ResTable_config.size
                sdk = _u16(b, p + 20 + 24) if cfg_size >= 28 else 0
                for i in range(entry_count):
                    eo = _u32(b, p + cheader + 4 * i)
                    if eo == 0xffffffff:
                        continue
                    e = p + entries_start + eo
                    yield (type_strings[tid - 1], key_strings[_u32(b, e + 4)], sdk, e, _u16(b, e + 2))
            p += csize
        off += p_size


def is_signature_entry(name):
    upper = name.upper()
    if upper == 'META-INF/MANIFEST.MF':
        return True
    return (upper.startswith('META-INF/') and upper.count('/') == 1
            and upper.endswith(SIGNATURE_SUFFIXES))


def patch_arsc(arsc):
    """原位改 parent；返回改了几个条目。"""
    changed = 0
    for type_name, key, sdk, e, flags in _entries(arsc):
        if type_name != 'style' or key != STYLE_KEY:
            continue
        if not flags & 1:
            sys.exit('  ! %s 不是 style bag（flags=0x%x），中止' % (STYLE_KEY, flags))
        parent = _u32(arsc, e + 8)
        variant = 'v%d' % sdk if sdk else 'default'
        if parent == PARENT_WIDGET_TEXTVIEW:
            print('  = already applied: %s (%s)' % (STYLE_KEY, variant))
            continue
        if parent != PARENT_MATERIAL_TEXTVIEW:
            sys.exit('  ! %s (%s) 的 parent 是 0x%08x，不是预期的 0x%08x，中止'
                     % (STYLE_KEY, variant, parent, PARENT_MATERIAL_TEXTVIEW))
        struct.pack_into('<I', arsc, e + 8, PARENT_WIDGET_TEXTVIEW)
        changed += 1
        print('  + arsc +%d: %s (%s) parent 0x%08x -> 0x%08x'
              % (e + 8, STYLE_KEY, variant, PARENT_MATERIAL_TEXTVIEW, PARENT_WIDGET_TEXTVIEW))
    if not changed and not any(t == 'style' and k == STYLE_KEY for t, k, _, _, _ in _entries(arsc)):
        sys.exit('  ! resources.arsc 里找不到 style/%s，中止' % STYLE_KEY)
    return changed


def main(src, dst):
    with zipfile.ZipFile(src) as z:
        infos = z.infolist()
        arsc = bytearray(z.read('resources.arsc'))
    patch_arsc(arsc)

    # ZIP：只换 resources.arsc，去掉旧签名（由 build.sh 重新签）。
    # v1 签名文件按别名命名（META-INF/WALLDAV.SF/.RSA），不能只删 META-INF/CERT.*。
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, 'w') as zout:
        for it in infos:
            if is_signature_entry(it.filename):
                continue
            body = bytes(arsc) if it.filename == 'resources.arsc' else zin.read(it.filename)
            zi = zipfile.ZipInfo(it.filename, date_time=it.date_time)
            zi.compress_type = it.compress_type
            zi.external_attr = it.external_attr
            zi.create_system = it.create_system
            zout.writestr(zi, body)
    print('resource patch:', dst)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
