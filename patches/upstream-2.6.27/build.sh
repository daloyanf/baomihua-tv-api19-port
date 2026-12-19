#!/bin/bash
# =============================================================================
# upstream-2.6.27: 官方 2.6.27 -> Android 4.4（API19）适配（一键可复现构建，v1.6.1）
# =============================================================================
#
# 用法：
#   BASE=work/upstream/BaoMiHua-TV-2.6.27.apk \
#   OUT=release/baomihua-tv-2.6.27-api19-1.6.1.apk \
#   KS_PASS=$(cat ~/.android-keys/walldav.pass) \
#   ./patches/upstream-2.6.27/build.sh
#
# 环境变量：
#   BASE      官方 BaoMiHua-TV-2.6.27.apk（默认 work/upstream/BaoMiHua-TV-2.6.27.apk）
#   OUT       输出 APK（必填）
#   PREV152   v1.5.2 发布包，提供官方 VLC 3.6.2 三库与历史垫片
#             （默认 release/baomihua-tv-2.6.22-api19-1.5.2.apk）
#   WORK      中间目录（默认 work/27-rebuild；每次重建会删掉其中的 dec/）
#   NDK       Android NDK 目录，只用其中的 clang 编伴生库 librootca.so
#             （默认 ~/.local/share/android-sdk/ndk/28.2.13676358，产物 sha256 已固定）
#   SLIM=1    去掉 lib/arm64-v8a/*（给 H1 安装的 slim 包，约 34.7MB）
#   NOFIX=1   调试用：跳过 4b 的修复脚本，只校验重放基线
#   BUILD_TOOLS / KEYSTORE / KS_ALIAS / KS_PASS  签名与 build-tools 位置
#
# 步骤：
#   1. apktool 解码官方 2.6.27
#   2. apply_tree.py：结构重命名 + tree.patch（精确 smali/资源/manifest 改动）+ 3 个 PNG
#   3. patch_libs.py：换官方 VLC 3.6.2 三库 + 垫片 + 8 个库注入 libcompatshim NEEDED
#   4. verify_tree.py --baseline：校验重放树与已验证的参考树逐字节一致
#   5. 应用修复（NOFIX=1 可跳过）并 verify_tree.py --fixed 校验：
#      fix_ripples.py（6 个类去 RippleDrawable）
#      fix_popup.py（选季弹窗 showAtLocation 定位）
#      fix_settings_vectors.py（设置页 6 个 vector → PNG）
#      fix_libvlc.py（libvlc.so 的 gnutls_bye/信任目录补丁 + 伴生库 librootca.so）
#      fix_window_title.py（Theme.Filmly 补 android:windowNoTitle=true，去掉 4.4 旧式标题栏）
#   6. apktool b --use-aapt2 回编
#   7. patch_textview_style.py（resources.arsc 的 TextView 样式 parent）
#   8. zipalign + apksigner（minSdk 19，v1+v2，v3 off；与 v1.5.2 同证书）
# =============================================================================
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
BASE=${BASE:-$ROOT/work/upstream/BaoMiHua-TV-2.6.27.apk}
OUT=${OUT:?请设置 OUT=输出 apk 路径}
PREV152=${PREV152:-$ROOT/release/baomihua-tv-2.6.22-api19-1.5.2.apk}
WORK=${WORK:-$ROOT/work/27-rebuild}
KS=${KEYSTORE:-$HOME/.android-keys/walldav.jks}
KS_ALIAS=${KS_ALIAS:-walldav}
export NDK=${NDK:-$HOME/.local/share/android-sdk/ndk/28.2.13676358}
BT=${BUILD_TOOLS:-$HOME/.local/share/android-sdk/build-tools/36.0.0}
SLIM=${SLIM:-0}
: "${KS_PASS:?请设置 KS_PASS=签名口令（例如 KS_PASS=$(cat ~/.android-keys/walldav.pass)）}"

[ -f "$BASE" ] || { echo "FATAL: 找不到官方包 BASE=$BASE"; exit 1; }
[ -f "$PREV152" ] || { echo "FATAL: 找不到 v1.5.2 包 PREV152=$PREV152"; exit 1; }
[ -x "$BT/zipalign" ] && [ -x "$BT/apksigner" ] || { echo "FATAL: 找不到 BUILD_TOOLS 下的 zipalign/apksigner: $BT"; exit 1; }
command -v apktool >/dev/null || { echo "FATAL: 需要 apktool"; exit 1; }
command -v patch >/dev/null || { echo "FATAL: 需要 GNU patch"; exit 1; }

# 后面有 (cd "$WORK" && zip -d "$WORK/…")，WORK 必须是绝对路径
mkdir -p "$WORK"
WORK=$(cd "$WORK" && pwd)

rm -rf "$WORK/dec"
mkdir -p "$WORK" "$(dirname "$OUT")"

echo "== 1. 解码官方 2.6.27"
apktool d -f "$BASE" -o "$WORK/dec" > "$WORK/apktool_decode.log" 2>&1 || {
    tail -20 "$WORK/apktool_decode.log"; echo "FATAL: apktool d 失败"; exit 1; }

echo "== 2. 应用 smali/资源/manifest 补丁"
python3 "$HERE/apply_tree.py" "$WORK/dec"

echo "== 3. 处理 native 库（VLC 3.6.2 + 垫片 + NEEDED）"
python3 "$HERE/patch_libs.py" "$WORK/dec" --prev152 "$PREV152"

echo "== 4. 校验重放树（基线）"
python3 "$HERE/verify_tree.py" "$WORK/dec" --baseline

if [ "${NOFIX:-0}" != "1" ]; then
    echo "== 4b. 应用修复（RippleDrawable + 选季弹窗 + 设置页 vector→PNG + libvlc + 标题栏）"
    python3 "$HERE/fix_ripples.py" "$WORK/dec"
    python3 "$HERE/fix_popup.py" "$WORK/dec"
    python3 "$HERE/fix_settings_vectors.py" "$WORK/dec"
    python3 "$HERE/fix_libvlc.py" "$WORK/dec"
    python3 "$HERE/fix_window_title.py" "$WORK/dec"
    python3 "$HERE/verify_tree.py" "$WORK/dec" --fixed
fi

echo "== 5. 回编"
apktool b --use-aapt2 "$WORK/dec" -o "$WORK/final-unsigned.apk" > "$WORK/apktool_build.log" 2>&1 || {
    tail -30 "$WORK/apktool_build.log"; echo "FATAL: apktool b 失败"; exit 1; }
grep -q "I: Built apk" "$WORK/apktool_build.log" || {
    tail -30 "$WORK/apktool_build.log"; echo "FATAL: apktool b 输出未见 Built apk"; exit 1; }

echo "== 6. TextView 默认样式（resources.arsc 的 parent 补丁）"
python3 "$HERE/patch_textview_style.py" \
    "$WORK/final-unsigned.apk" "$WORK/final-style.apk"

if [ "$SLIM" = "1" ]; then
    echo "== 7. 生成 slim 包（去掉 lib/arm64-v8a/*）+ 对齐 + 签名"
    cp "$WORK/final-style.apk" "$WORK/final-slim.apk"
    ( cd "$WORK" && zip -q -d "$WORK/final-slim.apk" 'lib/arm64-v8a/*' )
    SRC="$WORK/final-slim.apk"
else
    echo "== 7. 对齐 + 签名"
    SRC="$WORK/final-style.apk"
fi
"$BT/zipalign" -f -p 4 "$SRC" "$WORK/final-aligned.apk"
"$BT/apksigner" sign --ks "$KS" --ks-key-alias "$KS_ALIAS" \
    --ks-pass env:KS_PASS --key-pass env:KS_PASS \
    --min-sdk-version 19 --v1-signing-enabled true --v2-signing-enabled true \
    --v3-signing-enabled false --out "$OUT" "$WORK/final-aligned.apk"

echo "== 8. 校验产物"
"$BT/apksigner" verify --print-certs "$OUT" | head -3
sha256sum "$OUT"
ls -l "$OUT"
