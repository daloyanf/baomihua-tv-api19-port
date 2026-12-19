# 发布说明

当前最新：**v1.6.1**（2026-12-19）

v1.6.1 是 `main` 分支基于官方 2.6.27 的最新修复版；v1.6.0 是 2.6.27 重新适配 Android 4.4 的首个版本，更早的 2.6.22 版本（v1.0.0–v1.5.2）在 `legacy/2.6.22-api19` 分支。

---

## v1.6.1 — 修复 4.4 上残留的旧式标题栏（2026-12-19）

> **状态：已安装到当贝 H1 真机验证（首页、详情页、播放窗口几何）。**

| 项目 | 内容 |
| --- | --- |
| 文件 | `baomihua-tv-2.6.27-api19-1.6.1.apk` |
| 大小 | 56,942,730 字节 |
| sha256 | `856860f7fb578cf6cfce96b58ac5a76a8b5ce181dd16accf32464c8ad3978fdf` |
| 基于 | 官方 2.6.27（同 v1.6.0） |
| 签名 | 同 v1.6.0 / v1.5.2（证书 SHA-256 `ca411cf8…`），可直接覆盖安装 |

### 修复内容

用户反馈 v1.6.0 上三个新现象，根因相同：`Theme.Filmly` 在 4.4 上漏了
`android:windowNoTitle=true`（v1.6.0 只补了 `android:windowActionBar=false`；v1.5.2 的
2.6.22 版里有这条）。`windowActionBar=false` 只关 ActionBar，4.4 的 PhoneWindow 仍会
加载旧式 25dp（实际 38px）标题栏 `TextView @android:id/title`，文字是应用名：

1. 主界面左上角多出的纯白「网易爆米花」（下面另有应用自己的 Logo + 标题）；
2. 16:9 播放画面左右各 34px 黑边：标题栏把内容区压成 1920×1042，播放器按 16:9 只能
   适配到 1852×1042（`SurfaceView pos=(34,38) size=(1852,1042)`）；
3. 暂停时顶部多出的一条：就是这条 38px 标题栏，和播放器自己的标题条叠在一起。

修法：新增 `patches/upstream-2.6.27/fix_window_title.py`，在解码后的
`res/values/styles.xml` 给 `Theme.Filmly` 补上
`<item name="android:windowNoTitle">true</item>`；已接入 `build.sh`，`verify_tree.py --fixed`
摘要更新为 `56a7326d…`（19,284 个文件）。

### 真机验证（2026-12-19，H1）

- 主界面 `uiautomator dump`：decor 里不再有 `android:id/title` 节点，
  `homepage_fragment_container` 从 `[0,0][1920,1080]` 开始；抓帧确认左上角只剩一处
  Logo + 标题。
- 详情页内容区 `[0,0][1920,1080]`。
- 播放/暂停：`video_layout` 为 `[0,0][1920,1080]`；`dumpsys window windows` 里三个
  `SurfaceView` 均为 `WM.LayoutParams{(0,0)(1920x1080) …}`（修复前是
  `(34,38)(1852x1042)` / `(34,38)(1920x1042)`）；播放器标题条从 `y=0` 开始，不再有
  38px 偏移。
- 全量包 `release/baomihua-tv-2.6.27-api19-1.6.1.apk` 已 `adb install -r` 到 H1。

静态验证：`verify_tree.py` 基线（19,283 文件，`4ac57c30…`）与修复（19,284 文件，
`56a7326d…`）通过；`apksigner verify --print-certs` 证书同前；`zipalign -c -p 4` 通过；
manifest 同 v1.6.0（sdkVersion 19、versionName 2.6.27、versionCode 1400、targetSdk 29）；
产物 56,942,730 字节，sha256 `856860f7…`。

---

## v1.6.0 — 基于官方 2.6.27 的 Android 4.4 适配（2026-12-19）

> **状态：2026-12-18~19 已在当贝 H1（Hi3798MV310 / Android 4.4.2 / API19）真机验证。**
> 官方最新 TV 版为 2.6.27（versionCode `1400`，minSdk 21）。本版以官方 2.6.27 为基础，
> 重新完成 v1.0.0~v1.5.2 的全部 API19 适配，并修复 2.6.27 上的选季弹窗、残留
> `RippleDrawable`、设置页崩溃与翼网盘（天翼）播放问题。

| 项目 | 内容 |
| --- | --- |
| 文件 | `baomihua-tv-2.6.27-api19-1.6.0.apk` |
| 大小 | 56,942,730 字节（H1 上安装的是去掉 `lib/arm64-v8a/*` 的 slim 包，34,765,796 字节） |
| sha256 | `2f2be4fbc6a434d5d0b2d06e246042853c920af9d85a3d4d3aa2e72d6f59ab9a` |
| 基于 | 官方 2.6.27（versionCode 1400，minSdk 21，arm64-v8a/armeabi-v7a 原包） |
| 签名 | 与 v1.5.1/v1.5.2 相同（证书 SHA-256 `ca411cf8…`）；v1.5.1+ 可直接覆盖安装 |

### 一、2.6.27 的 API19 重新适配

2.6.27 重新做了 R8 混淆和压缩，类名、资源 ID、native 接口与 2.6.22 大面积变化，
原有锚点全部失效。本版按语义重新定位并落实了同样的修复：

- **API19 引导**：`minSdk 19`、legacy MultiDex、R8 构造器修复（类型 1：2352 处；
  类型 3：216 处）、资源名去 `$`、model 包 dex 均衡、Sentry Provider 移除、
  `BaseBundle → Bundle`、GCM/TLS 兜底、`NativeUtils` 改 Java 实现（密钥见
  [docs/protocol.md](../docs/protocol.md)）、native 库 `libcompatshim.so` NEEDED 注入。
- **补回被 2.6.27 R8 内联/删掉的 API19 兼容层**：`MotionCompat`、`TintCompat`、
  `ViewCompat2`、`InsetsCompat`、`A11yCompat`、`MediaCodecCompat`，并把全包对应
  API21+ 调用改回复合方法/回退。
- **播放链路**：`AudioDeviceCallback` 桩化、`getVideoCapabilities` 失败回退、
  `SurfaceControl` reparent 桩化；`IPlayer$c` 强制 `surfaceView`、`renderer=direct`、
  清 `t`、忽略服务端 `decoder_score_list`；详情页优先 `File` 直连；`OtherCover`
  有 `File` 直接播；过滤服务端 `--vout=/--glconv=/--no-mediacodec/--codec=`。
- **官方 VLC 3.6.2 引擎**：替换 `libvlc.so`/`libvlcjni.so`/`libc++_shared.so`；
  `HWDecoderUtil.getDecoderFromDevice → ALL`、`getMediaCodecModule →
  mediacodec_jni`；按 2.6.27 fork 的 `IMedia$Stats` 新构造签名补官方 15 参
  `createStatsFromNative` 桥接；新增 fork 私有 native（`*Try` 系列、
  `nativeSetDecodeBenchmark`、`nativeGetBytePosition*`、`nativeGetCodecInfo*`、
  `nativeNextFrame`、日志/元数据）补转发/桩，保留官方 `RegisterNatives` 动态绑定的
  `AWindow.nativeOnMouseEvent/nativeOnWindowSize`；`AWindow.setBuffersGeometry`
  补真实现；`o0/p` 触摸路径补 `NoSuchMethodError` catch；注入 `--vout=android-opaque`。
- **界面与体验**：轨道名纯文本回退；选项面板（`r6/o0`、`r6/o0$a`、`r6/p0`、
  `r6/i0$a`）行高上限 100→150dp / 150→200dp、常展开、类别标题打 tag、占位按钮
  不可聚焦；选季弹窗 `p6/t` 改 `showAtLocation`；`ic_right_arrow`、
  `ic_checked_default`、`ic_chevron_down` 换 PNG；`o/k` 在 API19 保存 `TintInfo`
  让 `app:tint` 生效；`Base.Widget.AppCompat.TextView` 的 parent 从 `0x01030287`
  改回 `0x01030022`（`resources.arsc` 默认与 v23 两个变体）。
- **真机回归中补的 API21+ 崩溃点**：`Resources$Theme.getResources()`（`z3/b`、
  `u3/e`）、`PRAGMA query_only` 0 列游标（`q1/e.O()`）、`RippleDrawable` 引起的
  `VerifyError: x4/b`（4 处），以及一批 API21 方法调用 → 新增 `PaintCompat`、
  `CanvasCompat`、`ViewCompat3`、`BatteryCompat`、`CompoundButtonCompat`、
  `NotifyCompat`，`DrawableTintCompat` 补 `setTint/setHotspot/setHotspotBounds`；
  `MaterialRadioButton.onAttachedToWindow` 加 guard、`BlurTarget` 去 `RenderNode`、
  `OfflineCacheService` 去 `AUDIO_ATTRIBUTES_DEFAULT`。

### 二、选季弹窗与剩余 RippleDrawable

- **选季弹窗不显示**：本地片库详情走 `p6/s0 → c8/k`（PopupWindow，列表靠 margin
  定位），由 R8 合并进 `androidx/lifecycle/e0` 的 lambda 调
  `showAsDropDown(anchor.getRootView())`；4.4 把窗口放到 root 底部
  （`dumpsys` 实测 `mAttrs=(0,1080)`、Surface 高 1px），整块在屏幕外。改为
  `showAtLocation(rootView, 0, 0, 0)`；Emby 路径 `p6/t`、`p6/u` 也改为
  `showAtLocation` 并按 anchor 屏幕坐标/弹窗高度计算（`fix_popup.py`）。
- **剩余 6 个类的 `RippleDrawable`（API21+）引用**：`m5/a$a`、`r5/x$a`、`chip/a`、
  `chip/Chip`、`TextInputLayout`、`datepicker/a` 按 `x4/b` 的做法去掉
  `RippleDrawable`，改回普通 Drawable；datepicker 同时去掉 API23 的
  `ColorStateList.withAlpha`。其余 4 处引用都在 SDK≥21 guard 内（`fix_ripples.py`）。

### 三、翼网盘（天翼）播放与设置页

用户反馈：翼网盘（天翼 189）的视频都播放不了（一直提示「获取播放地址失败」），
夸克正常，手机上同一部片子正常。排查结论是**取播放地址本身成功**，失败发生在
官方 VLC 3.6.2 的 `libvlc.so` 打开那个地址时，分两类（原理见
[docs/native.md](../docs/native.md)）：

- **CDN 证书被判为不可信**（如《仙剑奇侠传》，地址在 `cloudcube.telecomjs.com`，
  证书链的根是 DigiCert Global Root G2）。`libvlc.so` 里静态链接的 GnuTLS 只认
  Android 自带的根证书目录，而 4.4 的 156 个根是 2013 年的集合。现在：
  - `libvlc.so` 里 GnuTLS 的第二个信任目录从 `/data/misc/keychain/cacerts-added/`
    原地改成应用私有目录 `/data/data/com.netease.filmlytv/ca/`（等长替换），并把该
    目录的导入格式从 DER 改回 PEM（上游对 `cacerts-added` 写的是 DER，实际是 PEM）；
  - 新增伴生库 `librootca.so`（顶替 `libvlc.so` 已不需要的 `libstdc++.so` 依赖），
    加载 `libvlc.so` 时把 **94 个**系统库里没有的根证书（Mozilla 根证书包减去 4.4
    系统库，含 DigiCert Global Root G2、ISRG Root X1、GlobalSign Root CA - R6、
    GTS Root R1~R4、Amazon Root CA 1~4 等）写进上述目录。系统自带的 156 个仍然保留。
- **HTTP/1.1 片源每次 seek 卡几分钟**（如《人民的名义》，地址在天翼对象存储
  `media-gdgz-corp.gdoss.xstore.ctyun.cn`，只支持 HTTP/1.1）。VLC 每 seek 一次就
  新开连接并用 `gnutls_bye(GNUTLS_SHUT_RDWR)` 关旧连接，GnuTLS 3.6.16 在这里会一直
  读到对端关闭，于是把旧连接里剩下的大半个文件（~2.5GB）读完才返回。现在把
  `gnutls_bye` 里这个分支改成与 `GNUTLS_SHUT_WR` 相同的路径：发完 close_notify 就
  返回。夸克的 CDN 走 HTTP/2，不经过这条路径，所以夸克一直是正常的。
- **设置页崩溃**：「缓存总大小」「管理外置存储资源」页面用到的 6 个 vector
  （`ic_radio_checked/unchecked`、`ic_storage_checked/unchecked`、`ic_hard_drive`、
  `sentry_logo_dark`）在 4.4 上无法解析（`invalid drawable tag vector`），
  换成同名 PNG。
- 以上都由 `patches/upstream-2.6.27/` 的 `fix_libvlc.py`、`fix_settings_vectors.py`
  完成，已并入 `build.sh`；`libvlc.so` 的四处改动均为等长原地替换并校验 sha256。
  构建新增依赖：Android NDK（只用其中的 clang 编 `librootca.so`）。

### 静态验证

- `build.sh` 从官方 2.6.27 包完整重放，产物 56,942,730 字节；
  `apksigner verify --print-certs` 通过（证书 `CN=walldav, OU=yan, O=yanfist, L=CN`，
  SHA-256 `ca411cf8…`）；`zipalign -c -p 4` 通过；manifest `minSdkVersion=19`、
  `versionName=2.6.27`、`versionCode=1400`、`targetSdkVersion=29`。
- `verify_tree.py` 基线（19,283 个文件，`4ac57c30…`）与修复后（19,284 个文件，多
  一个 `librootca.so`）均通过，忽略 `build/` 与 smali 注释（v1.6.0 发布时修复树摘要为
  `bb09936f…`；v1.6.1 增加 `fix_window_title.py` 后为 `56a7326d…`）。
- 从入库脚本从零重建，APK 的 1628 个条目与发布包 CRC 全等（dex、`resources.arsc`、
  `libvlc.so`、`librootca.so` 逐字节相同；只有 ZIP 时间戳不同）。
- `librootca.so` 由 NDK r28c 现编，字节可复现；换 NDK 版本要同步
  `fix_libvlc.py` 的 `LIBROOTCA_SHA256` 与 `verify_tree.py` 的 `FIXED_DIGEST`。

### 真机验证（2026-12-18~19，当贝 H1）

设备：当贝 H1（Hi3798MV310，Android 4.4.2 KOT49H，API19），安装的是去掉
`lib/arm64-v8a/*` 的 slim 包（同一修复后解码树，34,765,796 字节）。

- **2026-12-18**：
  - 启动 → `MainActivity` 首页 → `VideoDetailActivity` 详情 → `PlayerActivity`
    播放（进度 00:26:05 → 00:30:27，持有 `STREAM_MUSIC` `GAIN_TRANSIENT` 焦点）→
    选项面板（清晰度/字幕/音轨/倍速/画面模式）。
  - 选季弹窗：修复前 `dumpsys` 窗口 `(0,1080)` 不可见，修复后 `mAttrs=(0,0)`，显示
    在按钮下方，确定选择后关闭、焦点回到选季按钮。
  - 搜索/输入：`SearchRecActivity`、`TypedSearchActivity` 进入/操作无崩溃。
- **2026-12-19**：
  - 日志 `libvlc tls client: loaded 250 trusted CAs from system`（修复前 156）。
  - 《仙剑奇侠传》第 1 集（`cloudcube.telecomjs.com`，HTTP/2）：修复前
    `Certificate verification failure … NOT trusted` → `HTTP connection failure`；
    修复后 `TLS handshake: Success`，约 3 秒出首帧。
  - 《人民的名义》第 1、2 集（天翼对象存储，HTTP/1.1）：修复前每次 seek 的
    `connection failed` 到下一个请求间隔约 189 秒（卡在「加载 0%」）；修复后降到
    1~2 秒——续播约 3 秒出画面，第 1 集播完自动进入第 2 集，快进约 1.4 秒缓冲完成。
  - 夸克回归：《逃学威龙 3》《我的丑娘》第 16 集《瑞奇宝宝》正常起播。
  - 设置页：「缓存总大小」单选列表正常显示（抓帧确认单选图标）；「管理外置存储资源」
    页面正常打开。
  - 测试全程 `dumpsys dropbox --print data_app_crash` 只有当天修复前的一条旧记录
    （05:45，`ic_radio_unchecked` vector），没有新增崩溃。
- **未直接覆盖**：4K 片源的实际画面（`SurfaceView` 抓不到帧，且测到的翼网盘片子都是
  4K，受下方已知限制影响）；外置存储设备列表需要插 U 盘才能进入；Sentry 反馈对话框；
  Emby 数据源的选季弹窗分支；`TextInputLayout`/`Chip`/`datepicker` 组件在应用 UI 没有
  直接入口；`SearchActivity` 未导出，无法用 adb 直接启动。

### 已知限制

- 4K 片源显示黑屏（芯片硬解上限 1080p；4K 的 vout 缓冲池 1GB 内存放不下）、
  清晰度只有「原画」（WebDAV/夸克直挂）、主页快速连按「下」终点不稳、主题根等
  77 处 style parent ID 冲突未处理（`tools/audit-style-parents.py` 可列全）。
- 翼网盘上 4K 的片子现在能打开、能拖动，但画面仍受上一条限制。

---

## 安装

```bash
# 已是 v1.5.1 或更新的适配包：同签名，直接覆盖升级，登录态和缓存保留
adb install -r baomihua-tv-2.6.27-api19-1.6.1.apk

# 装过官方版，或 v1.5.0 及更早的适配包：先卸载（签名不同，直接 -r 会失败）
adb uninstall com.netease.filmlytv
adb install baomihua-tv-2.6.27-api19-1.6.1.apk
```

首次启动需要手机扫码登录。

## 更早版本

v1.0.0–v1.5.2（官方 2.6.22 时期）在 `legacy/2.6.22-api19` 分支，发布说明见该分支的
`release/README.md`，校验值见该分支的 `release/SHA256SUMS`。

## 声明

仅供学习与研究使用，请支持正版。网易爆米花及其资源的版权归原权利人所有；
本包由使用者自行构建与分发，作者不对使用后果负责。
