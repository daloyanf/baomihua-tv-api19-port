# 构建步骤

v1.6.1 一条命令：官方 2.6.27 包 → `release/baomihua-tv-2.6.27-api19-1.6.1.apk`。全部补丁和脚本都在 `patches/upstream-2.6.27/`。

## 依赖

| 工具 | 版本/说明 |
| --- | --- |
| apktool | 2.7.0（解码 / 回编） |
| Android build-tools | 36.0.0（`zipalign`、`apksigner`；`BUILD_TOOLS=` 可改） |
| JDK | 21（apksigner 需要） |
| Android NDK | r28c（28.2.13676358）；只用其中的 clang 编伴生库 `librootca.so`，默认 `~/.local/share/android-sdk/ndk/28.2.13676358`，`NDK=` 可改 |
| Python | 3.8+ |
| 其它 | GNU patch、zip；官方 VLC 3.6.2 三库与历史垫片从 v1.5.2 包取 |

## 输入包

**官方 2.6.27 包**。官方版本接口是 `https://api.filmly.netease.com/w/v1/version`。
直接拼下载 URL 会 403，需要在 ADL 页面拿到带 `key1/key2` 的签名 URL 再下载
（TV 版在 2026-12-18 查询为 `2.6.27`，versionCode 1400，minSdk 21）。
默认放在 `work/upstream/BaoMiHua-TV-2.6.27.apk`（或用 `BASE=` 指定）。

**v1.5.2 发布包** `release/baomihua-tv-2.6.22-api19-1.5.2.apk`（不在仓库里，属于
`legacy/2.6.22-api19` 分支的版本）：构建时从中取官方 VLC 3.6.2 三库
（`libvlc.so`/`libvlcjni.so`/`libc++_shared.so`）和历史垫片
（`libcompat.so`/`libcompatshim.so`）。用 `PREV152=` 可指到别的位置，
`SWAPLIB=` 可另指官方 VLC 3.6.2 的解包目录。

## 一键构建

```bash
BASE=work/upstream/BaoMiHua-TV-2.6.27.apk \
OUT=release/baomihua-tv-2.6.27-api19-1.6.1.apk \
KS_PASS=$(cat ~/.android-keys/walldav.pass) \
./patches/upstream-2.6.27/build.sh

# H1 用的 slim 包（去掉 lib/arm64-v8a/*）：加 SLIM=1
# 其它变量：NDK=<NDK 目录>  BUILD_TOOLS=<build-tools 目录>  WORK=<中间目录，默认 work/27-rebuild>
#           KEYSTORE / KS_ALIAS / KS_PASS 签名密钥库、别名、口令
# NOFIX=1 仅调试用：跳过第 5 步的修复脚本，只校验重放基线
```

主机上全流程约 1 分钟。脚本依次做（文件说明见
[patches/upstream-2.6.27/README.md](../patches/upstream-2.6.27/README.md)）：

1. `apktool d` 解码官方 2.6.27；
2. `apply_tree.py`：结构重命名（model 包移到 `smali_classes3`、res `$` 资源改名）
   → `patch -p1` 应用 `tree.patch`（语义重放的 smali/资源/manifest 改动）→
   拷入 3 个 PNG；
3. `patch_libs.py`：换官方 VLC 3.6.2 三库与垫片，对 8 个库注入 `libcompatshim.so`
   NEEDED，并校验每库 sha256；
4. `verify_tree.py --baseline`：校验重放树与已验证参考树逐字节一致（19,283 个文件）；
5. 应用修复并 `verify_tree.py --fixed` 校验（19,284 个文件）：
   `fix_ripples.py`（6 个类去 `RippleDrawable`）、`fix_popup.py`（选季弹窗定位）、
   `fix_settings_vectors.py`（设置页 6 个 vector → PNG）、`fix_libvlc.py`
   （`libvlc.so` 四处等长补丁 + NDK 现编伴生库 `librootca.so`，见
   [native.md](native.md)）、`fix_window_title.py`（`Theme.Filmly` 补
   `android:windowNoTitle=true`，去掉 4.4 旧式标题栏）；
6. `apktool b --use-aapt2` 回编；
7. `patch_textview_style.py`：`resources.arsc` 里 TextView 默认样式的 parent
   `0x01030287 → 0x01030022`；
8. `zipalign` + `apksigner`（minSdk 19，v1+v2 签名，v3 关闭）。

说明：

- `libvlc.so` 的补丁只打在 `lib/armeabi-v7a/` 上；`lib/arm64-v8a/` 仍是官方原样
  （API19 设备都是 32 位，用不到）。
- `librootca.so` 的字节取决于 NDK 版本：脚本里固定的是 r28c。换 NDK 版本后要同步
  `fix_libvlc.py` 的 `LIBROOTCA_SHA256` 与 `verify_tree.py` 的 `FIXED_DIGEST`。
- 重建结果可复现：同一套脚本从官方包重新构建出的 APK，各条目内容与发布包一致
  （ZIP 时间戳和 smali 重编字节可能不同）。

## 签名

```bash
keytool -genkey -v -keystore my.jks -alias app -keyalg RSA -keysize 2048 \
  -validity 10000 -storepass '你的口令'
echo -n '你的口令' > my.pass
```

注意：

- **签名证书与 AES 密钥无关**。应用内的密钥是硬编码的官方证书派生值（见
  [protocol.md](protocol.md)），你自己的证书只影响安装/校验，不影响服务端鉴权。
- 与官方签名不同，**首次安装必须先卸载官方版**（同包名不同签名，`-r` 会失败）。
  卸载会清数据，登录态需要重新扫码。
- **v1.5.1 起换了证书**：旧 `walldav.jks` 在系统重装时丢失，新包用重新生成的
  `~/.android-keys/walldav.jks`（口令在 `walldav.pass`）签名。证书的 DN、有效期、
  算法与旧证书一致，但公钥不同，所以 v1.0.0~v1.5.0 的包**不能**覆盖安装到 v1.5.1+
  上，反之亦然——升级需要先卸载。v1.5.1 及之后用新证书的包可以互相覆盖安装。

## 安装与自检

```bash
adb install -r release/baomihua-tv-2.6.27-api19-1.6.1.apk
adb shell am start -n com.netease.filmlytv/.activity.LaunchActivity
adb logcat -c; adb logcat -v time | grep -E "Trying to load lib|dlopen|cannot locate|FATAL"
```

期望：`libvlc.so` → `libvlcjni.so` 依次加载，没有 `cannot locate symbol`；进播放器后
`E/VLC-std` 开始按帧刷日志（那是 VLC 的标准日志级别，不是错误）；`D/VLC` 里可见
`libvlc tls client: loaded 250 trusted CAs from system`。

截图（`screencap` 坏掉的机器）：

```bash
./tools/shot.sh /tmp/shot.png <盒子IP>:5555
```
