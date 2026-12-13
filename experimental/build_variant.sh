#!/bin/bash
# 试验方案构建：在一个发布包上应用 experimental/ 的一个方案。
# 产物不是发布版本，只用于在真机上比较行为；不要把它放进 release/ 的版本流程。
#
# 用法：
#   VARIANT=A OUT=<输出 apk> KS_PASS=$(cat ~/.android-keys/walldav.pass) ./experimental/build_variant.sh
# 前置：baksmali / smali 在 PATH（或用 BAKSMALI= / SMALI= 指定命令）；
#       Android build-tools（zipalign/apksigner）在 $BUILD_TOOLS；密钥库 $KS
#
# 环境变量：
#   VARIANT      A 或 B，必填（各方案改什么、实测结果见 experimental/README.md）
#   BASE         输入 APK，默认 release/ 里的 v1.5.2
#   OUT          输出 APK，必填
#   KS / KS_ALIAS / KS_PASS   签名密钥库、别名、口令（口令只从环境变量读，不落盘）
#   BUILD_TOOLS  zipalign / apksigner 所在目录
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)
BASE=${BASE:-$ROOT/release/baomihua-tv-2.6.22-api19-1.5.2.apk}
KS=${KEYSTORE:-$HOME/.android-keys/walldav.jks}
KS_ALIAS=${KS_ALIAS:-walldav}
BT=${BUILD_TOOLS:-$HOME/android-sdk/build-tools/33.0.1}
BAKSMALI=${BAKSMALI:-baksmali}
SMALI=${SMALI:-smali}
VARIANT=${VARIANT:?VARIANT=A|B}
OUT=${OUT:?OUT=输出apk}
: "${KS_PASS:?KS_PASS=签名口令}"

case "$VARIANT" in A|B) ;; *) echo "FATAL: VARIANT 只能是 A 或 B: $VARIANT"; exit 1 ;; esac
[ -f "$BASE" ] || { echo "FATAL: BASE 不存在: $BASE"; exit 1; }
mkdir -p "$(dirname "$OUT")"

W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT

echo "== 1. 取 classes.dex 并反汇编"
unzip -o -q "$BASE" classes.dex -d "$W/apk"
"$BAKSMALI" d "$W/apk/classes.dex" -o "$W/dec"

echo "== 2. 打补丁（HomePageFragment.smali，方案 $VARIANT）"
python3 "$HERE/patch_home_variant.py" "$W/dec" "$VARIANT"

echo "== 3. 汇编 dex"
"$SMALI" a --api 19 "$W/dec" -o "$W/classes-new.dex"

echo "== 4. 落地校验（smali 失败不报错会静默留旧 dex）"
"$BAKSMALI" d "$W/classes-new.dex" -o "$W/verify"
VARIANT="$VARIANT" python3 - "$W/verify/com/netease/filmlytv/fragment/HomePageFragment.smali" <<'PYEOF'
import os, sys
variant = os.environ['VARIANT']
s = open(sys.argv[1], encoding='utf-8').read()
hooks = {'A': '->setSmoothFocusChangesEnabled(Z)V', 'B': '->setSmoothScrollMaxPendingMoves(I)V'}
assert s.count(hooks[variant]) == 1, '补丁未进 dex: ' + hooks[variant]
assert s.count(hooks['B' if variant == 'A' else 'A']) == 0, 'BASE 里已经带了另一个方案'
print('verified: HomePageFragment.L() 已带方案 %s 的调用' % variant)
PYEOF

echo "== 5. 重打包（只换 classes.dex，去掉旧签名文件，由下一步重新签）"
python3 - "$BASE" "$W/classes-new.dex" "$W/patched.apk" <<'PYEOF'
import sys, zipfile
base, dex, out = sys.argv[1:4]
data = open(dex, 'rb').read()
def is_signature(name):
    upper = name.upper()
    if upper == 'META-INF/MANIFEST.MF':
        return True
    # v1 签名文件按别名命名（META-INF/WALLDAV.SF/.RSA），不能只删 META-INF/CERT.*
    return upper.startswith('META-INF/') and upper.count('/') == 1 and upper.endswith(('.SF', '.RSA', '.DSA', '.EC'))
with zipfile.ZipFile(base) as zin, zipfile.ZipFile(out, 'w') as zout:
    for it in zin.infolist():
        if is_signature(it.filename):
            continue
        body = data if it.filename == 'classes.dex' else zin.read(it.filename)
        zi = zipfile.ZipInfo(it.filename, date_time=it.date_time)
        zi.compress_type = it.compress_type
        zi.external_attr = it.external_attr
        zi.create_system = it.create_system
        zout.writestr(zi, body)
print('packed:', out)
PYEOF

echo "== 6. 对齐 + 签名（与发布包同一证书，可直接覆盖安装）"
"$BT/zipalign" -f 4 "$W/patched.apk" "$W/aligned.apk"
"$BT/apksigner" sign --ks "$KS" --ks-key-alias "$KS_ALIAS" \
    --ks-pass env:KS_PASS --key-pass env:KS_PASS \
    --min-sdk-version 19 --v1-signing-enabled true --v2-signing-enabled true \
    --v3-signing-enabled false \
    --out "$OUT" "$W/aligned.apk"
"$BT/apksigner" verify --print-certs "$OUT" | head -2
ls -l "$OUT"
echo
echo "注意：这是试验包（方案 $VARIANT），不是发布版本。装回发布版用：adb install -r $BASE"
