#!/bin/bash
# =============================================================================
# 09-textview-style: API19 上所有 TextView 都可聚焦/可点击（修焦点落到标题上）
# =============================================================================
#
# 根因（真机证据见 docs/troubleshooting.md「焦点落到标题上」一节）：
#   主题里的 android:textViewStyle -> Widget.AppCompat.TextView ->
#   Base.Widget.AppCompat.TextView。官方包 minSdk 21，构建时只留下了这个样式的
#   -v21 变体，parent 存的是裸 ID 0x01030287（API 21+ 的
#   android:Widget.Material.TextView）。框架样式的数字 ID 跨版本不稳定，
#   在 4.4 上 0x01030287 是 Widget.Holo.Light.Button.Borderless，
#   往上继承到 Widget.Button：focusable/clickable=true、minWidth 64dp、
#   minHeight 48dp、paddingStart/End 4dp、gravity=center。
#
#   结果 4.4 上每个 TextView 都能抢到遥控器焦点和确定键：主界面行标题、
#   播放面板的清晰度/字幕/音轨标题、封面下的剧名/评分、详情页的时长等标签
#   都成了焦点目标；每个 TextView 还被撑高、加了内边距、文字居中。
#   上游代码没有对这些视图调 setFocusable，布局里也没有 focusable 属性。
#
# 修法：只改 resources.arsc 里 Base.Widget.AppCompat.TextView 各配置变体的
#   parent 字段，0x01030287 -> 0x01030022（android:Widget.TextView，API 1 起
#   公开、各版本同 ID）。不重编资源，资源 ID、布局、代码都不动。
#
# 用法:
#   BASE=release/baomihua-tv-2.6.22-api19-1.5.1.apk \
#   OUT=release/baomihua-tv-2.6.22-api19-<新版本>.apk \
#   KS_PASS=$(cat ~/.android-keys/walldav.pass) ./patches/09-textview-style/build.sh
#
# 前置：Android build-tools（zipalign/apksigner/aapt2）在 $BT；
#       密钥库 $KS（与 v1.5.1 同一把，可直接覆盖安装）。只需要 python3，
#       不需要 baksmali/smali（本阶段不改 dex）。
# =============================================================================
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
BASE=${BASE:-$ROOT/release/baomihua-tv-2.6.22-api19-1.5.1.apk}
KS=${KEYSTORE:-$HOME/.android-keys/walldav.jks}
KS_ALIAS=${KS_ALIAS:-walldav}
BT=${BUILD_TOOLS:-$HOME/android-sdk/build-tools/33.0.1}
if [ -z "${AAPT2:-}" ]; then
    if [ -x "$BT/aapt2" ]; then AAPT2="$BT/aapt2"; else AAPT2=aapt2; fi
fi
OUT=${OUT:?OUT=输出apk}
: "${KS_PASS:?KS_PASS=签名口令}"

[ -f "$BASE" ] || { echo "FATAL: BASE 不存在: $BASE"; exit 1; }
mkdir -p "$(dirname "$OUT")"

W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT

echo "== 1. 资源补丁（Base.Widget.AppCompat.TextView 的 parent -> android:Widget.TextView）"
python3 "$HERE/patch_textview_style.py" "$BASE" "$W/patched.apk"

echo "== 2. 落地校验（用 aapt2 这个独立解析器回读，不再信补丁脚本自己的输出）"
"$AAPT2" dump resources "$W/patched.apk" > "$W/resources.txt"
python3 - "$W/resources.txt" <<'PYEOF'
import re, sys
lines = open(sys.argv[1], errors='replace').read().split('\n')
blocks, cur = {}, None
for line in lines:
    m = re.match(r'\s*resource 0x[0-9a-f]+ style/(\S+) PUBLIC', line)
    if m:
        cur = m.group(1); blocks[cur] = []; continue
    if cur is None:
        continue
    m = re.match(r'\s*(\([^)]*\) )?\(style\) size=\d+ parent=(\S+)', line)
    if m:
        blocks[cur].append(((m.group(1) or '()').strip(), m.group(2)))
name = 'Base.Widget.AppCompat.TextView'
assert name in blocks, '找不到 style/' + name
variants = blocks[name]
assert len(variants) >= 1, name + ' 没有任何配置变体'
for cfg, parent in variants:
    assert parent == '0x01030022', '%s %s 的 parent 仍是 %s' % (name, cfg, parent)
    print('   %-14s parent=%s (android:Widget.TextView)' % (cfg, parent))
assert any(c == '()' for c, _ in variants), name + ' 缺少默认配置变体'
print('verified: TextView 默认样式不再指向 Holo 按钮样式')
PYEOF

echo "== 3. 对齐 + 签名（与 v1.5.1 同证书，可直接覆盖安装）"
"$BT/zipalign" -f 4 "$W/patched.apk" "$W/aligned.apk"
"$BT/apksigner" sign --ks "$KS" --ks-key-alias "$KS_ALIAS" \
    --ks-pass env:KS_PASS --key-pass env:KS_PASS \
    --min-sdk-version 19 --v1-signing-enabled true --v2-signing-enabled true \
    --v3-signing-enabled false \
    --out "$OUT" "$W/aligned.apk"
"$BT/apksigner" verify --print-certs "$OUT" | head -2
echo "== 4. 签名不改动资源：成品里的 resources.arsc 应与补丁后的逐字节一致"
python3 - "$W/patched.apk" "$OUT" <<'PYEOF'
import sys, zipfile
a = zipfile.ZipFile(sys.argv[1]).read('resources.arsc')
b = zipfile.ZipFile(sys.argv[2]).read('resources.arsc')
assert a == b, '签名后 resources.arsc 发生了变化'
print('verified: 成品 resources.arsc 与补丁输出一致')
PYEOF
ls -l "$OUT"
