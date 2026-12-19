# upstream-2.6.27：官方 2.6.27 的 Android 4.4（API19）适配（v1.6.1）

## 背景

2026-12-18 官方 TV 版最新为 **2.6.27**（versionCode `1400`，minSdk 21）。
它重新做了 R8 混淆/压缩，和 2.6.22（v1.0.0–v1.5.2，`legacy/2.6.22-api19` 分支）
不再是同一套类名、资源 ID 和 native 接口；旧的阶段补丁锚点不能直接复用。
本目录是 v1.6.1 的全部改动（2.6.27 的 API19 适配 + v1.6.1 标题栏修复）：精确的 smali/资源/manifest diff（`tree.patch`）、
native 库处理、修复脚本和一键构建脚本。

## 复现构建

```bash
BASE=work/upstream/BaoMiHua-TV-2.6.27.apk \
OUT=release/baomihua-tv-2.6.27-api19-1.6.1.apk \
KS_PASS=$(cat ~/.android-keys/walldav.pass) \
./patches/upstream-2.6.27/build.sh
# H1 用的 slim 包（去掉 lib/arm64-v8a/*）：加 SLIM=1
# 需要 NDK（编 librootca.so）：默认 ~/.local/share/android-sdk/ndk/28.2.13676358，可用 NDK= 指定
# NOFIX=1 仅调试：跳过修复脚本，只校验重放基线
```

| 文件 | 作用 |
| --- | --- |
| `build.sh` | 一键构建：解码官方 2.6.27 → 打补丁 → 校验 → 修复 → 回编 → TextView 样式 → 对齐签名；`SLIM=1` 出 slim，`NOFIX=1` 只重放基线 |
| `tree.patch` | 官方 2.6.27 解码树 → 已验证参考树的精确 diff（3611 个 smali + 资源/manifest/新类；R8 重混淆后类名不可读，故固化精确改动） |
| `apply_tree.py` | 先做结构重命名（model 包移到 `smali_classes3`、res `$` 资源改 `x`），再 `patch -p1` 应用 `tree.patch`、拷入 3 个 PNG |
| `patch_libs.py` | 从 v1.5.2 包取官方 VLC 3.6.2 三库与 `libcompat.so`/`libcompatshim.so`，对 8 个库注入 `libcompatshim.so` NEEDED，并校验每库 sha256 |
| `verify_tree.py` | 忽略 `build/` 和 smali 注释（不同 JDK 对浮点注释末位显示可能不同），校验整树与已验证参考树逐字节一致（`--baseline` 19,283 个文件；`--fixed` 19,284 个文件） |
| `res/` | `ic_chevron_down.png`、`ic_right_arrow.png`、`ic_checked_default.png`（`apply_tree.py` 拷入）；`ic_radio_checked/unchecked.png`、`ic_storage_checked/unchecked.png`、`ic_hard_drive.png`、`sentry_logo_dark.png`（`fix_settings_vectors.py` 用） |
| `fix_ripples.py` | 去掉剩余 6 个类里的 `RippleDrawable`（API21+）引用（`m5/a$a`、`r5/x$a`、`chip/a`、`Chip`、`TextInputLayout`、`datepicker/a`） |
| `fix_popup.py` | 修 2.6.27 选季弹窗在 API19 上落到屏幕外：本地详情路径 `androidx/lifecycle/e0`（`c8/k` 弹窗）改 `showAtLocation(root,0,0,0)`；Emby 路径 `p6/t`、`p6/u` 改 `showAtLocation` 并手工计算锚点坐标 |
| `fix_settings_vectors.py` | 设置页「缓存总大小 / 外置存储」里的 6 个 vector 换成 `res/` 下的 PNG |
| `fix_libvlc.py` | 对官方 `libvlc.so` 做四处等长原地补丁（`gnutls_bye` 不再读空旧连接、GnuTLS 信任目录指向应用私有目录、该目录按 PEM 而不是 DER 读、`NEEDED libstdc++.so → librootca.so`），并用 NDK clang 现编伴生库 `librootca.so`；校验 sha256（见 [docs/native.md](../../docs/native.md)） |
| `fix_window_title.py` | 给 `Theme.Filmly` 补上 `android:windowNoTitle=true`（4.4 上父样式链解析不到这条，`windowActionBar=false` 只关 ActionBar，旧式 38px 标题栏仍会出现，导致主界面重复「网易爆米花」、播放画面被压成 1852x1042 留下左右黑边） |
| `patch_textview_style.py` | 只改 `resources.arsc`：`Base.Widget.AppCompat.TextView` 的 parent `0x01030287 → 0x01030022` |
| `rootca/` | `librootca.c`（把缺的根证书写到应用数据目录）、`ca-certificates.crt`（Mozilla 根证书包）、`android-4.4-system-ca.sha256`（4.4 系统库 156 个根的摘要，用来求差集） |

> 解码树校验一致后，`apktool b` 产物与发布包逻辑内容一致（同一套输入下各条目内容相同；
> ZIP 时间戳与 smali 重编的 dex 字节可能不同，校验以解码树为准）。

## 新旧类名/资源映射（2.6.22 → 2.6.27）

| 旧（2.6.22） | 新（2.6.27） | 用途 |
| --- | --- | --- |
| `com/filmlytv/libplayer/IPlayer$b` | `com/filmlytv/libplayer/IPlayer$c`（`IPlayer$b` 变成 enum） | `Param` 解析/默认值 |
| `h7/e0` | `l6/j` | 详情页播放回调 |
| `com/netease/filmlytv/adapter/cover/a$a` | `o6/b` | 片库/OtherCover presenter 选择 |
| `o0/o` | `o0/p` | indexPath/touch 的 NoSuchMethodError catch |
| `r6/p0` | `r6/o0` | 播放选项面板 presenter |
| `r6/p0$a` | `r6/o0$a` | 选项面板 ViewHolder/展开逻辑；`f→W`、`i→Z`、`j→a0`、`e→V` |
| `r6/p0$b` | `r6/o0$b` | 选项类别 enum |
| `r6/q0` | `r6/p0` | 类别行 ViewHolder |
| `r6/k0$a` | `r6/i0$a` | 占位按钮 ViewHolder |
| `c8/d`（`showAsDropDown`） | `p6/t`（另有 `p6/u` 走带偏移版本） | 选季弹窗显示 |
| `c8/l` | `c8/c` + `p6/y` | 选季 PopupWindow |
| `o/n`（AppCompatImageHelper） | `o/k` | `app:tint` |
| `ResCompat` | 内联进 `z3/b` | vector `getDrawable` 回退 |
| `resources.arsc` options_title/option_grid | `0x7f0902b0`（options_title）/`0x7f0902ac`（option_grid） | 选项面板资源 ID 变化 |

## 重放的适配内容

- **API19 引导**：`minSdkVersion 19`、legacy MultiDex；R8 构造器修复
  （type1 2352 处、type3 216 处）；资源名 `$` 前缀改名；model 包挪到
  `classes3`；移除 Sentry Provider；`BaseBundle → Bundle`；GCM/TLS 兜底；
  NativeUtils 改 Java 实现（固定密钥见 [docs/protocol.md](../../docs/protocol.md)）；
  native 库注入 `libcompatshim.so` NEEDED。
- **兼容层恢复与播放链路**：恢复 2.6.27 中已不存在的 API19 兼容层类
  `MotionCompat`、`TintCompat`、`ViewCompat2`、`InsetsCompat`、`A11yCompat`、
  `MediaCodecCompat`，并把全包对应 API21+ 调用改回复合方法/回退；
  AudioDeviceCallback/getVideoCapabilities/SurfaceControl.reparent 兜底；
  `IPlayer$c` 强制 `surfaceView`、`renderer=direct`、清 `t`、
  忽略 `decoder_score_list`；`l6/j` 优先 `File` 直连；`o6/b` 对带 `File`
  的 OtherCover 直接选 `o6/p`；过滤 `Param.v` 中 `--vout=/--glconv=/
  --no-mediacodec/--codec=`；BottomSheet `H()`/insets/cond_4 跳过；
  `z3/b` 的 vector drawable 回退到 `d2/j`。
- **官方 VLC 3.6.2 引擎**：把三库换成官方 VLC 3.6.2（来自 v1.5.2 包）；
  `HWDecoderUtil` 强制 `ALL`；`getMediaCodecModule` 固定 `mediacodec_jni`；
  2.6.27 fork 的 `IMedia$Stats` 构造器增加一个 long 参数，补官方 15 参
  `createStatsFromNative` 桥接；新增 fork 私有 native 做转发/桩（`*Try` 系列、
  `nativeSetDecodeBenchmark`、`nativeGetBytePosition*`、`nativeGetCodecInfo*`、
  `nativeNextFrame`、`Media/OkClient/VlcNativeLog/VLCUtil` 日志/元数据），
  保留官方 RegisterNatives 绑定的 `AWindow.nativeOnMouseEvent/nativeOnWindowSize`；
  `AWindow.setBuffersGeometry` 补真实现；`o0/p` 所有 AbstractMethodError catch
  旁边补 NoSuchMethodError；PlayerActivity 注入 `--vout=android-opaque`。
- **界面与体验**：`MediaPlayer$TrackDescription` JSON 失败回退裸字符串；
  `r6/o0$a` 高度钳制 100→150 / 150→200、`Z` 展开/收起改为
  WRAP_CONTENT/VISIBLE；`r6/p0` 绑定标题 tag 与 options_list 聚焦处理；
  `r6/i0$a` 占位按钮不可聚焦/点击；`r6/o0.i/j` 先折叠其他类别；
  `PlayerActivity.Q(List)` 返回 0；`p6/t` 的 `showAsDropDown` 改
  `showAtLocation(0,0,0)`；`ic_right_arrow`/`ic_checked_default`/
  `ic_chevron_down` vector→PNG；`o/k` 在 API19 保存 `TintInfo`。
- **真机回归中补的 API21+ 崩溃点**（`tree.patch` 内）：`Resources$Theme.getResources()`
  （`z3/b`/`u3/e`）、`PRAGMA query_only` 0 列游标（`q1/e.O()`）、`RippleDrawable`
  引起的 `VerifyError: x4/b`，以及 `Paint`/`Canvas`/`View`/`CompoundButton`/
  `BatteryManager`/`PowerManager`/`Notification$Builder` 等 API21 调用 →
  `PaintCompat`、`CanvasCompat`、`ViewCompat3`、`BatteryCompat`、
  `CompoundButtonCompat`、`NotifyCompat`，`DrawableTintCompat` 补
  `setTint/setHotspot/setHotspotBounds`；`MaterialRadioButton.onAttachedToWindow`
  加 guard、`BlurTarget` 去 `RenderNode`、`OfflineCacheService` 去
  `AUDIO_ATTRIBUTES_DEFAULT`。
- **选季弹窗与 RippleDrawable**（`fix_popup.py` / `fix_ripples.py`）：本地片库详情选季
  弹窗实际路径是 `p6/s0 -> c8/k` PopupWindow + `androidx/lifecycle/e0` lambda，
  `e0` 的 `:pswitch_2` 改为 `showAtLocation(rootView, 0, 0, 0)`；`p6/t`/`p6/u` 都改
  `showAtLocation` 并计算 anchor 屏幕坐标/弹窗高度。6 个类（`m5/a$a`、`r5/x$a`、
  `chip/a`、`Chip`、`TextInputLayout`、`datepicker/a`）去掉 `RippleDrawable`，改回
  普通 Drawable，并去掉 datepicker 中 API23 的 `ColorStateList.withAlpha`；另外 4 处
  引用仍在 SDK≥21 guard 内。
- **设置页 vector 与翼网盘播放**（`fix_settings_vectors.py` / `fix_libvlc.py`：
  设置页 6 个 vector 换成 PNG；`libvlc.so` 四处原地补丁 + 伴生库 `librootca.so`
  补 94 个根证书，并改掉 `gnutls_bye` 的 RDWR 读循环）。原理见
  [docs/native.md](../../docs/native.md)、[docs/troubleshooting.md](../../docs/troubleshooting.md)。

## 静态验证

- 产物：`release/baomihua-tv-2.6.27-api19-1.6.1.apk`（56,942,730 字节，sha256
  `856860f7fb578cf6cfce96b58ac5a76a8b5ce181dd16accf32464c8ad3978fdf`；v1.6.0 时为
  `2f2be4fb…`）。
- `apksigner verify --print-certs` 通过，证书与 v1.5.2 相同
  （`CN=walldav, OU=yan, O=yanfist, L=CN`，SHA-256 `ca411cf8…`）。
- `zipalign -c -p 4` 通过；manifest：sdkVersion 19、versionName 2.6.27、
  versionCode 1400、targetSdk 29。
- `verify_tree.py` 基线（19,283 个文件，`4ac57c30…`）与修复后（19,284 个文件，多
  一个 `librootca.so`，`56a7326d…`）均通过。
- 从入库脚本从零重建，APK 的 1628 个条目与发布包 CRC 全等（dex、`resources.arsc`、
  `libvlc.so`、`librootca.so` 逐字节相同；只有 ZIP 时间戳不同）。
- dex method_ids：classes.dex 60,105；classes2.dex 5,611；classes3.dex 35,527。
- `resources.arsc` 三个 drawable 路径为 `.png`、ZIP 内为 PNG；TextView style
  parent 默认与 v23 都是 `0x01030022`；签名前后 `resources.arsc` 一致。
- `librootca.so` 的产物随 NDK 版本变化，脚本里固定的是 r28c（28.2.13676358）；
  换版本要同步 `fix_libvlc.py` 的 `LIBROOTCA_SHA256` 与 `verify_tree.py` 的 `FIXED_DIGEST`。

## 真机验证（2026-12-18~19，当贝 H1）

- 设备：当贝 H1（Hi3798MV310，Android 4.4.2 KOT49H，API19），安装去掉
  `lib/arm64-v8a/*` 的 slim 包（同一修复后解码树，34,765,796 字节）。
- **2026-12-18**：
  - 启动 → `MainActivity` 首页 → `VideoDetailActivity` 详情 → `PlayerActivity` 播放
    （进度 00:26:05 → 00:30:27，持有 `STREAM_MUSIC` `GAIN_TRANSIENT` 焦点）→
    播放选项面板（清晰度/字幕/音轨/倍速/画面模式）。
  - 选季弹窗：修复前 `dumpsys` 窗口 `(0,1080)` 不可见，修复后 `mAttrs=(0,0)` 显示在
    按钮下方，确定选择后关闭；`SearchRecActivity`、`TypedSearchActivity` 无崩溃。
  - 修复后 `dumpsys dropbox --print data_app_crash` 无新条目。
- **2026-12-19**：
  - `libvlc tls client: loaded 250 trusted CAs from system`（修复前 156）。
  - 《仙剑奇侠传》第 1 集（`cloudcube.telecomjs.com`，HTTP/2）：修复前
    `Certificate verification failure … NOT trusted` → `HTTP connection failure`；
    修复后 `TLS handshake: Success`，约 3 秒出首帧。
  - 《人民的名义》第 1、2 集（天翼对象存储，HTTP/1.1）：修复前每次 seek 的
    `connection failed` 到下一个请求间隔约 189 秒；修复后 1~2 秒——续播约 3 秒出画面，
    第 1 集播完自动进入第 2 集，快进约 1.4 秒缓冲完成。
  - 夸克回归：《逃学威龙 3》《我的丑娘》第 16 集《瑞奇宝宝》正常起播。
  - 「缓存总大小」单选列表与「管理外置存储资源」页面正常；`dropbox` 只有当天修复前
    （05:45）的一条旧记录，无新增崩溃。
  - v1.6.1 标题栏修复：主界面 decor 不再有 `TextView android:id/title`（「网易爆米花」），
    首页/详情内容区为 `[0,0][1920,1080]`，抓帧只剩一处 Logo + 标题；播放/暂停时
    `video_layout` 为 `[0,0][1920,1080]`，三个 `SurfaceView` 窗口都是
    `(0,0)(1920x1080)`（修复前 `(34,38)(1852x1042)` / `(34,38)(1920x1042)`）；
    全量 `release/baomihua-tv-2.6.27-api19-1.6.1.apk` 已 `adb install -r` 到 H1。
- 未直接覆盖：4K 片源的实际画面（`SurfaceView` 抓不到帧，且测到的翼网盘片子都是 4K，
  受下方已知限制影响）；外置存储设备列表（要插 U 盘才进得去）；Sentry 反馈对话框；
  Emby 数据源的选季弹窗分支；`TextInputLayout`/`Chip`/`datepicker` 在应用 UI 没有直接
  入口；`SearchActivity` 未导出，无法用 adb 直接启动。

## 待做 / 已知限制

- 4K 片源显示异常（芯片硬解上限 1080p，4K 的 vout 池 1GB 内存放不下）、清晰度只有
  「原画」（WebDAV/夸克直挂）、主页快速连按「下」终点不稳、主题根等 77 处 style
  parent ID 冲突未处理。
- 外置存储设备列表要插 U 盘后才能进入，尚未实测；Sentry 反馈对话框未实测。
- Emby 数据源的选季弹窗分支与 `SearchActivity` 仍需在对应入口下实测。
