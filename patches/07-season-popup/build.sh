#!/bin/bash
# =============================================================================
# 07-season-popup: 修复详情页点「第X季」退回主界面 / 选季弹窗不显示
# =============================================================================
#
# 两个叠加的问题（真机证据见 docs/troubleshooting.md「选季弹窗崩溃」一节）：
#
#   A. 崩溃：弹窗条目布局 item_season_selector / item_season_version 用
#      android:background / android:src 直接引用 <vector>（ic_right_arrow、
#      ic_checked_default），API 19 框架 Resources 不认识 <vector>，RecyclerView
#      一 inflate 条目就抛 Resources$NotFoundException -> 进程崩 -> 回到主界面。
#      修法：两个 vector 换同尺寸 PNG（只改 resources.arsc 路径 + ZIP 条目）。
#
#   B. 弹窗被放到屏幕外：p6/u0.d() 用 showAsDropDown(anchor.getRootView()) 显示
#      MATCH_PARENT 的弹窗，API 21+ 靠 setOverlapAnchor(true) 把窗口放到 anchor
#      顶部（= 0）；API 19 的 showAsDropDown 是 showAtLocation(..., anchor.getBottom())，
#      不看 mOverlapAnchor，窗口被放到 y=1080，整块在屏幕下面（弹窗「没出来」）。
#      修法：改成 showAtLocation(rootView, NO_GRAVITY, 0, 0)（只改 c8/d.smali）。
#
# 用法:
#   BASE=release/baomihua-tv-2.6.22-api19-1.5.0.apk \
#   OUT=release/baomihua-tv-2.6.22-api19-<新版本>.apk \
#   KS_PASS=$(cat ~/.android-keys/walldav.pass) ./patches/07-season-popup/build.sh
#
# 前置：baksmali / smali 在 PATH（或用 BAKSMALI= / SMALI= 指定命令）；
#       Android build-tools（zipalign/apksigner）在 $BT；密钥库 $KS。
#       重新生成 PNG 才需要 cairosvg + Pillow（gen_png.py），补丁本身不需要。
# =============================================================================
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
BASE=${BASE:-$ROOT/release/baomihua-tv-2.6.22-api19-1.5.0.apk}
KS=${KEYSTORE:-$HOME/.android-keys/walldav.jks}
KS_ALIAS=${KS_ALIAS:-walldav}
BT=${BUILD_TOOLS:-$HOME/android-sdk/build-tools/33.0.1}
BAKSMALI=${BAKSMALI:-baksmali}
SMALI=${SMALI:-smali}
OUT=${OUT:?OUT=输出apk}
: "${KS_PASS:?KS_PASS=签名口令}"

[ -f "$BASE" ] || { echo "FATAL: BASE 不存在: $BASE"; exit 1; }
mkdir -p "$(dirname "$OUT")"

W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT

echo "== 1. 资源补丁（ic_right_arrow / ic_checked_default: vector -> PNG）"
python3 "$HERE/patch_resources.py" "$BASE" "$W/res.apk"

echo "== 2. 取 classes.dex 并反汇编"
unzip -o -q "$W/res.apk" classes.dex -d "$W/apk"
"$BAKSMALI" d "$W/apk/classes.dex" -o "$W/dec"

echo "== 3. 打补丁（c8/d.smali：弹窗 showAtLocation(0,0)）"
python3 "$HERE/patch_popup.py" "$W/dec"

echo "== 4. 汇编 dex"
"$SMALI" a --api 19 "$W/dec" -o "$W/classes-new.dex"

echo "== 5. 落地校验（smali 失败不报错会静默留旧 dex）"
"$BAKSMALI" d "$W/classes-new.dex" -o "$W/verify"
python3 - "$W/verify/c8/d.smali" <<'PYEOF'
import sys
s = open(sys.argv[1], encoding='utf-8').read()
assert 'Landroid/widget/PopupWindow;->showAtLocation(Landroid/view/View;III)V' in s, \
    '弹窗定位补丁未进 dex'
assert 'Landroid/widget/PopupWindow;->showAsDropDown(Landroid/view/View;)V' not in s, \
    'showAsDropDown 仍在'
print('verified: season popup showAtLocation')
PYEOF

echo "== 6. 重打包（只换 classes.dex，其余原样）"
python3 - "$W/res.apk" "$W/classes-new.dex" "$W/patched.apk" <<'PYEOF'
import sys, zipfile
base, dex, out = sys.argv[1:4]
data = open(dex, 'rb').read()
drop = {'META-INF/CERT.RSA', 'META-INF/CERT.SF', 'META-INF/MANIFEST.MF'}
with zipfile.ZipFile(base) as zin, zipfile.ZipFile(out, 'w') as zout:
    for it in zin.infolist():
        if it.filename in drop:
            continue
        body = data if it.filename == 'classes.dex' else zin.read(it.filename)
        zi = zipfile.ZipInfo(it.filename, date_time=it.date_time)
        zi.compress_type = it.compress_type
        zi.external_attr = it.external_attr
        zi.create_system = it.create_system
        zout.writestr(zi, body)
print('packed:', out)
PYEOF

echo "== 7. 资源落地校验：arsc 指向 PNG、ZIP 里是 PNG、vector XML 已移除"
python3 - "$W/patched.apk" <<'PYEOF'
import sys, zipfile
apk = sys.argv[1]
need = ['res/drawable/ic_right_arrow.png', 'res/drawable/ic_checked_default.png']
gone = ['res/drawable/ic_right_arrow.xml', 'res/drawable/ic_checked_default.xml']
with zipfile.ZipFile(apk) as z:
    names = set(z.namelist())
    arsc = z.read('resources.arsc')
    for n in need:
        assert n in names, 'ZIP 缺少 ' + n
        assert n.encode() in arsc, 'arsc 未指向 ' + n
        assert z.read(n)[:8] == b'\x89PNG\r\n\x1a\n', n + ' 不是 PNG'
    for n in gone:
        assert n not in names, 'ZIP 仍含 ' + n
        assert n.encode() not in arsc, 'arsc 仍指向 ' + n
print('verified: 选季弹窗两个 drawable 已是 PNG')
PYEOF

echo "== 8. 对齐 + 签名"
"$BT/zipalign" -f 4 "$W/patched.apk" "$W/aligned.apk"
"$BT/apksigner" sign --ks "$KS" --ks-key-alias "$KS_ALIAS" \
    --ks-pass env:KS_PASS --key-pass env:KS_PASS \
    --min-sdk-version 19 --v1-signing-enabled true --v2-signing-enabled true \
    --v3-signing-enabled false \
    --out "$OUT" "$W/aligned.apk"
"$BT/apksigner" verify --print-certs "$OUT" | head -2
ls -l "$OUT"
