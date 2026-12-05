#!/bin/bash
# =============================================================================
# 08-toolbar-tint: API19 上让 app:tint 生效（修主界面右上角按钮聚焦时图标消失）
# =============================================================================
#
# 根因（真机复现见 docs/troubleshooting.md「主界面右上角按钮图标被白色色块盖住」）：
#   上游把 AppCompatImageHelper.loadFromAttributes() 里的
#   ImageViewCompat.setImageTintList() 换成了自己的
#   com.netease.filmlytv.compat.TintCompat.a()，它在 SDK < 21 时是空实现。
#   4.4 上 app:tint 因此完全不生效，图标保持自身颜色（工具栏那几个都是白色），
#   而 item_homepage_toolbar 的按钮背景 focused 时是白色 -> 白底白图标，
#   焦点落上去图标就“消失”在一块白色圆形色块里。
#
# 修法：SDK < 21 时把 tint 存进 AppCompatImageHelper 的内部 TintInfo（o/n 字段 b），
#   applySupportImageTint() 会在每次 drawableStateChanged 时按当前状态重算颜色
#   并 setColorFilter（focused -> 深色图标压在白底上），与 API 21+ 行为一致。
#   只改 classes.dex 的 o/n.smali 一个方法。
#
# 用法:
#   BASE=release/baomihua-tv-2.6.22-api19-1.5.0.apk \
#   OUT=release/baomihua-tv-2.6.22-api19-<新版本>.apk \
#   KS_PASS=$(cat ~/.android-keys/walldav.pass) ./patches/08-toolbar-tint/build.sh
#
# 前置：baksmali / smali 在 PATH（或用 BAKSMALI= / SMALI= 指定命令）；
#       Android build-tools（zipalign/apksigner）在 $BT；密钥库 $KS
#       （与 v1.0.0~v1.5.0 同一把，可直接覆盖安装）。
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

echo "== 1. 取 classes.dex 并反汇编"
unzip -o -q "$BASE" classes.dex -d "$W/apk"
"$BAKSMALI" d "$W/apk/classes.dex" -o "$W/dec"

echo "== 2. 打补丁（o/n.smali：AppCompatImageHelper 保留 app:tint）"
python3 "$HERE/patch_tint.py" "$W/dec"

echo "== 3. 汇编 dex"
"$SMALI" a --api 19 "$W/dec" -o "$W/classes-new.dex"

echo "== 4. 落地校验（smali 失败不报错会静默留旧 dex）"
"$BAKSMALI" d "$W/classes-new.dex" -o "$W/verify"
python3 - "$W/verify/o/n.smali" <<'PYEOF'
import sys
s = open(sys.argv[1], encoding='utf-8').read()
need = [
    'iput-object p1, v4, Lo/t0;->a:Landroid/content/res/ColorStateList;',
    'iput-boolean v5, v4, Lo/t0;->d:Z',
    'iput-object v4, p0, Lo/n;->b:Lo/t0;',
]
for n in need:
    assert n in s, '补丁未进 dex: ' + n
print('verified: app:tint -> AppCompatImageHelper TintInfo (API19)')
PYEOF

echo "== 5. 重打包（只换 classes.dex，其余原样）"
python3 - "$BASE" "$W/classes-new.dex" "$W/patched.apk" <<'PYEOF'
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

echo "== 6. 对齐 + 签名（与 v1.0.0~v1.5.0 同证书，可直接覆盖安装）"
"$BT/zipalign" -f 4 "$W/patched.apk" "$W/aligned.apk"
"$BT/apksigner" sign --ks "$KS" --ks-key-alias "$KS_ALIAS" \
    --ks-pass env:KS_PASS --key-pass env:KS_PASS \
    --min-sdk-version 19 --v1-signing-enabled true --v2-signing-enabled true \
    --v3-signing-enabled false \
    --out "$OUT" "$W/aligned.apk"
"$BT/apksigner" verify --print-certs "$OUT" | head -2
ls -l "$OUT"
