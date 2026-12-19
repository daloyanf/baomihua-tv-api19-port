# 排障与实战坑（当贝 H1 / Android 4.4.2）

v1.6.0/v1.6.1（官方 2.6.27 适配）的排障记录与 H1 平台经验。早期 2.6.22 版本（v1.0.0–v1.5.2）的
记录见 `legacy/2.6.22-api19` 分支配套的 `docs/troubleshooting.md`。

## 日志

- **buffer 很小且回滚极快**：VLC 解码时按 25fps 刷 `E/VLC-std`，几分钟就能把缓冲冲掉。
  查历史用 `adb logcat -d -t 300`（只取尾部），不要 `logcat -d` 全量。
  4.4 的 logcat 不支持 `-G` 调大缓冲。
- `E/VLC-std` 的 `E` 不是错误：那是 `JNI_OnLoad` 里 `std_logger_Open("VLC-std")` 的默认级别。
  判断播放是否在跑，数 `VLC-std` 行数或看 `nal_unit_type` 即可。
- 应用自己的日志（`g7/l`）在 release 包里不进 logcat，排障只能靠系统日志和 VLC。
- 海思的 `HIOMX_CORE`、`HiPlayer [PADPT_SendVidFrame]` 报错是平台噪声，不影响判断。

## 截图

- 该机 `screencap` 不可用：`HI_MPI_DISP_Init[86]:open DISP err`，属于 ROM 抓屏路径损坏。
- 用 `tools/shot.sh`：`screenrecord` 走 MediaCodec 虚拟屏，**能抓到视频层**；
  `adb pull` 后用 `ffmpeg -frames:v 1` 取帧。
- ⚠️ **`screenrecord` 不能用来证明电视上显示正常**：它抓的是 SurfaceFlinger 虚拟显示的
  GPU 合成，和电视实际的 HWC/OSD 输出不是同一条路（曾经出现抓帧全绿、电视上大面积黑——
  当时视频画布是 `TextureView`，现在已改为 `SurfaceView` 独立图层）。
- `/dev/graphics/fb0` 虽然 shell 可读（在 `graphics` 组），但内容是 AFBC 压缩帧缓冲，
  按线性 RGBA 解是噪声，不要浪费时间。

## 判断播放是否真的成功

1. `logcat` 里 `VLC-std` 持续输出视频帧；
2. `dumpsys media.audio_flinger` 有该 pid 的 active AudioTrack（44.1kHz 立体声）；
3. UI 里进度数字按秒递增；
4. `dumpsys SurfaceFlinger` 里有独立的视频图层（`SurfaceView`，HWC overlay），
   且缓冲队列随播放轮转；
5. 最终以**电视实际画面**为准。`screenrecord` 只用于看应用缓冲内容，不能证明 HWC/OSD
   显示正常（见上文「截图」）。

## 播放引擎与 4K 限制（H1）

- 应用用官方 VLC 3.6.2（LibVLC 3.0.21）的 `libvlc.so`/`libvlcjni.so`/`libc++_shared.so`，
  硬解走 `mediacodec_jni` → 海思 `OMX.hisi.video.decoder.avc` / `.hevc`，
  1080 级内容 CPU 约 10%（软解同内容 57~76%）。
  验证：`logcat | grep HIOMX_CORE` 出现 `OMX.hisi.video.decoder.avc` +
  `HISI_OMXVDEC: Init OMX component`。
- `media_codecs.xml` 只注册了 OMX.google 软解，但框架 MediaCodec 会动态枚举 OMX IL
  组件（`libOMX_Core.so`），**不能用 media_codecs.xml 判断有无硬解**。
- **4K 限制**：4K 输出要 26 帧 × RGBX 33MB 的 vout 池，本机 1GB RAM 放不下；且海思
  H.264 硬解组件自报上限 1920×1088
  （`HISI_OMXVDEC: update_port_definitions: max width * height: 1920*1088`）。
  现象：4K 内容黑屏但 CPU 仅 ~10%（解码在跑）。临时方案：清晰度切非「原画」档
  （片源支持转码时）。HEVC 4K 片源（翼网盘测到的都是 2880×2160 / 3840×2144）日志里可见
  解码器 `4k bypass` 与 stride 报错、仍会出 `Received first picture`——有解码不等于电视上
  画面正常，受同一限制。
- **花屏 + 卡顿的坑**：应用会把服务端 `play_params` 的 `renderer` 传给 VLC，若服务端下发
  `soft_gles2`，客户端会追加 `--vout=gles2 --glconv=none`（绕开 MediaCodec 直出、VLC 退回
  软解、不做色彩转换 → 花屏 + 卡顿）。v1.6.0 的补丁在 `IPlayer$c` 固定 `renderer=direct`、
  `no_drop_late_frames=false`、忽略服务端 `decoder_score_list`，并过滤服务端 `Param.v` 里的
  `--vout=` / `--glconv=` / `--no-mediacodec` / `--codec=`。

## UI 自动化

- `uiautomator dump` 偶尔会挂住，命令一定加 `timeout`。
- 播放器控制条约 3 秒无操作就自动隐藏；`input tap` 很容易落在视频画面上。
  遥控键更可靠：`input keyevent 19/20/21/22/23`（上/下/左/右/确定）。
- 播放页按「返回」是开/关控制面板；要退出播放器用 `am force-stop`（或连按两次返回）。
- 无障碍查询会让应用走 `onInitializeAccessibilityNodeInfo`；`A11yCompat` 的两个调用
  bug 已修，否则 dump 会把应用打崩。
- 4.4.2 的 `input keyevent A B C` 是「依次发键 A、B、C」，**不是**「键 A 重复 B 次」：
  `input keyevent 19 3` 发的是「上」和 **HOME**，直接把应用切到后台。一次调用里写多个键码，
  各键相隔几毫秒，可以模拟连发；分开调用每次约 1 秒（app_process 启动慢）。
- 要控制按键间隔或模拟「按住」，用 `sendevent` 往遥控器的键盘设备写事件
  （`/dev/input/event1`「Hi keyboard」，节点是 `crw-rw-rw-`，shell 可写，每次约 13ms）：

  ```sh
  D=/dev/input/event1; K=108   # 上103 下108 左105 右106 确定28 返回158
  sendevent $D 1 $K 1; sendevent $D 0 0 0   # 按下
  sendevent $D 1 $K 0; sendevent $D 0 0 0   # 抬起
  ```

  中间不 `sleep` 时相邻两次按键约 52ms，正好接近系统按键自动重复的间隔；
  按下后 `sleep` 再抬起就是按住，系统会照常产生自动重复。
- 每份 dump 都配上 `dumpsys window windows | grep mCurrentFocus` 里的 Activity 名，
  光看节点数分不清是哪一页（主页和列表页都是六七个 `View` 一行）。
- 可复现的起测状态：`am force-stop` + `am start -n com.netease.filmlytv/.activity.LaunchActivity`，
  约 13 秒后到主界面。

## adb

- 4.4 的 adbd **不支持 `adb exec-out`**；二进制只能 `adb pull`。
- 设备 toolbox 很精简：没有 `head`/`tail`/`wc`/`printf`/`basename`/`pidof`，
  `grep -c`、`sed -n`、`ps | grep` 可用。shell 是 uid 2000，没有 root。
- `pkill -f` / `pgrep -f` 会匹配到你自己那条命令（命令行里含同样的字符串），
  用 `pkill -f "[l]ogcat -v time"` 这种写法。
- 重装同签名 APK 会保留数据（登录态、片库缓存）；换签名必须卸载，数据会丢。
- 盒子走网络 adb 时（经 ZeroTier，2026-12-19 在 `192.168.10.0/24`，实测
  `192.168.10.24:5555`）：先扫这个网段的 TCP 5555 找到它，再 `adb connect <ip>:5555`，
  之后每条命令都带 `-s <ip>:5555`。IP 会变，每次重新扫。`adb install -r` 56.9MB 的包
  约 3 分钟，放后台跑；大文件 `adb push` 可能不完整，校验一下 sha256。

## 构建/宿主

- **不要在宿主上留后台 `adb logcat > /tmp/x.log`**：VLC 日志量很大，`/tmp` 是 tmpfs，
  写满后所有写操作报 `EDQUOT`（errno 122），连 shell 都会异常。
- `strip`/`objdump` 处理不了 ARM ELF（本机 binutils 只有 x86 target）：
  要 strip 或反汇编用 NDK 的 LLVM 工具链。
- `apksigner` 需要 JDK；`--v3-signing-enabled false --min-sdk-version 19` 是为了兼容 4.4。

## 焦点落到标题上：4.4 上所有 TextView 都被套成了 Holo 按钮（资源层 style parent 冲突）

**成因**：官方包 minSdk 21，AAPT 构建时把 `values-v21` 变体提升成默认值。style 的 parent
在 `resources.arsc` 里存的是数字 ID 而不是名字；公开（public）框架资源的 ID 各版本一致，
**私有样式的 ID 不保证**。`Base.Widget.AppCompat.TextView` 的 parent 存的是裸 ID
`0x01030287`：在 API 21+ 是 `Widget.Material.TextView`，在 4.4 上是
`Widget.Holo.Light.Button.Borderless`（往上继承到 `Widget.Button`：
`focusable/clickable=true`、`minWidth 64dp`、`minHeight 48dp`、`padding 4dp`、`gravity=center`）。

后果：主题的 `android:textViewStyle` → `Widget.AppCompat.TextView` →
`Base.Widget.AppCompat.TextView`，布局里的 TextView 都由 `AppCompatTextView` 承担，所以
**每一个** TextView 都可聚焦、可点击——焦点会落到主界面行标题、播放面板的清晰度/字幕/
音轨标题、封面下的剧名上；尺寸也被撑高、多出内边距、居中。

**修法**（`patches/upstream-2.6.27/patch_textview_style.py`，只改 `resources.arsc` 4 字节×2）：
`Base.Widget.AppCompat.TextView` 两个变体（默认与 v23）的 parent `0x01030287` →
`0x01030022`（`android:Widget.TextView`，API 1 起公开、各版本同 ID）。

**排查同类问题**：

```bash
python3 tools/audit-style-parents.py <apk> --cache /tmp/api19-style-ids.txt
```

脚本列出 APK 里每个 style 的框架 parent 在 4.4 上是什么：公开样式的 ID 各版本一致，
没问题；私有样式会撞成别的样式。私有样式的 ID 表靠重新编译 SDK 的 android-19 框架资源
得到（`aapt package -f -m -x -J out -M AndroidManifest.xml -S res`，先删掉
`values/symbols.xml`，manifest 用 `package="android"` 的空壳），读 `out/android/R.java`
的 `class style` 即可。

**遗留**：

- 同类冲突还有 77 处。最要紧的是主题根：`Platform.V21.AppCompat` / `.Light` 的 parent 是
  `0x0103022e` / `0x01030241`（API 21+ 的 `Theme.Material` / `Theme.Material.Light`），
  4.4 上分别是 `Preference.RingtonePreference` / `Widget.TextSelectHandle`。所以 4.4 上
  应用主题没继承到 `Theme.Holo(.Light)`，应用自己没覆盖的 `?android:attr/…` 都解析不到
  （`textColorPrimary`、`textAppearance*`、`selectableItemBackground`、`windowAnimationStyle`…）。
  影响面大（约 150 个框架主题属性一起生效），需要真机逐页验证，未改。
- 其余多是 `Base.TextAppearance.AppCompat.*` / `Base.Widget.AppCompat.*` 指到无关样式，
  应用自己的样式基本都覆盖了字号和颜色，暂未发现可见影响。
- **主页快速连按「下」，终点可能不准**：相邻两次按键间隔约 120ms 以内时，终点不稳
  （dpadrecyclerview 的待处理滚动步数会多算/少算）；≥150ms 的单发、向上、行内左右、
  列表页都准确。根因未完全查清，暂未处理，正常速度按键不受影响。

## 2.6.27 在 4.4 上新增的兼容点（v1.6.0）

- **选季弹窗在 4.4 上不显示**：2.6.27 的本地片库详情用 `p6/s0 -> c8/k` 弹窗（全屏
  `window_season_selector.xml`，列表靠 margin 定位），由 R8 合并进
  `androidx/lifecycle/e0.smali` 的 lambda 调 `showAsDropDown(anchor.getRootView())`；
  4.4 上 rootView bottom=1080，窗口被放到 y=1080（`dumpsys` 可见 `mAttrs=(0,1080)`、
  Surface 高 1px），整块在屏幕外。改为 `showAtLocation(rootView,0,0,0)` 后正常
  （`fix_popup.py`）。Emby 详情走的 `p6/t`/`p6/u` 也改为 `showAtLocation` 并按 anchor
  屏幕坐标/弹窗高度计算。
- **残留 `RippleDrawable`（API21+）**：`m5/a$a`、`r5/x$a`、`chip/a`、`chip/Chip`、
  `TextInputLayout`、`datepicker/a` 去掉 `RippleDrawable` 引用，改回它包裹的普通
  Drawable（datepicker 同时去掉 API23 的 `ColorStateList.withAlpha`）；其余 4 处引用
  都在 SDK≥21 guard 内（`fix_ripples.py`）。
- **真机回归中补掉的 API21+ 崩溃点**（都在 `tree.patch` 里）：`Resources$Theme.getResources()`
  （`z3/b`、`u3/e` 加 SDK 判断回退 `Context.getResources()`）、`q1/e.O()` 的
  `PRAGMA query_only` 0 列游标、`x4/b` 的 `RippleDrawable VerifyError`，以及
  `Paint`/`Canvas`/`View`/`CompoundButton`/`BatteryManager`/`PowerManager`/
  `Notification$Builder` 等 API21 调用 → `PaintCompat`、`CanvasCompat`、`ViewCompat3`、
  `BatteryCompat`、`CompoundButtonCompat`、`NotifyCompat`，`DrawableTintCompat` 补
  `setTint/setHotspot/setHotspotBounds`；`MaterialRadioButton.onAttachedToWindow` 加 guard、
  `BlurTarget` 去 `RenderNode`、`OfflineCacheService` 去 `AUDIO_ATTRIBUTES_DEFAULT`。
- 2.6.27 的 R8 重混淆使得旧类名锚点全部变化，精确改动和一键重放见
  `patches/upstream-2.6.27/` 与 `release/README.md`。

## 4.4 上多出旧式标题栏：重复「网易爆米花」/ 播放左右黑边 / 暂停顶部白条（v1.6.1 修复）

**现象**（v1.6.0 真机反馈）：
- 主界面左上角多出一行纯白的「网易爆米花」（下方另有应用自己的 Logo + 标题，共两个）；
- 播放 16:9 画面左右各有一条黑边，画面没有铺满 1920x1080；
- 暂停时顶部多一条白色/透明的东西。

**原因**：`Theme.Filmly` 的父样式链在 4.4 上解析不到 framework 的
`android:windowNoTitle`。`tree.patch` 只补了 `android:windowActionBar=false`：它关掉了
ActionBar，但 PhoneWindow 仍会加载 `screen_title.xml` 的旧式 25dp 标题栏
（`TextView @android:id/title`，文字是应用名）。`uiautomator dump` 可直接看到：
- 主界面 decor 顶部 `FrameLayout [0,0][1920,38]` 里有
  `TextView android:id/title text='网易爆米花' [0,0][1920,38]`；
- 所有 Activity 的内容区变成 `[0,38][1920,1080]`（1920x1042）。
播放器按 16:9 适配 `video_layout`：1042 高只能容纳 1852 宽
（`SurfaceFlinger` 里 `SurfaceView pos=(34,38) size=(1852,1042)`），所以左右各 34px 黑边；
暂停显示控制条时，顶部同时出现这条 38px 标题栏和播放器自己的标题条，看起来就是多出的顶部条。

**修法**：`fix_window_title.py` 在解码后的 `res/values/styles.xml` 里给 `Theme.Filmly`
补 `<item name="android:windowNoTitle">true</item>`（与 v1.5.2 的 2.6.22 版一致），
已并入 `build.sh` 的修复步骤，`verify_tree.py` 的 `--fixed` 摘要相应更新。

**验证**（2026-12-19，H1 真机；先装 slim 测试包，后换装全量 v1.6.1 包）：
- 主界面 `uiautomator dump`：decor 里不再有 `android:id/title` 节点，`homepage_fragment_container`
  从 `[0,0][1920,1080]` 开始；截图确认左上角只剩一个 Logo + 标题；
- 详情页内容区 `[0,0][1920,1080]`；
- 播放/暂停时 `dumpsys window windows` 的三个 `SurfaceView` 都是
  `WM.LayoutParams{(0,0)(1920x1080) …}`（修复前是 `(34,38)(1852x1042)` / `(34,38)(1920x1042)`），
  `video_layout` 为 `[0,0][1920,1080]`，播放器自己的标题条从 `y=0` 开始、不再有 38px 偏移。

## 翼网盘（天翼）视频提示「获取播放地址失败」/ 一直加载 0%（v1.6.0）

**现象**：翼网盘里的视频都播不了——有的立刻提示「获取播放地址失败，请返回后重试」
（如《仙剑奇侠传》），有的卡在加载 0% 约三分钟才动（如《人民的名义》，每次拖动都
这样）；夸克的片子正常，手机上同一部片子正常。

**先排除的方向**：不是网盘接口（`M189DiskSource.r0` 的回调里 `fileDownloadUrl` 有值，
logcat 里以 `libvlc input:` 开头的那一行就是完整地址），也不是限速或网络（同一地址
盒子裸下载 10MB/s；URL 里的 `x-amz-limitrate=51200` 参数不起作用）。提示「获取播放地址失败」是
`PlayerActivity.r0` 对所有源错误的统一提示，看 `D/VLC` 日志才知道真实原因。

**原因一：证书不可信**（`cloudcube.telecomjs.com` 这类地址）：

```
libvlc tls client: Certificate verification failure: The certificate is NOT trusted.
libvlc http stream: connection failed
```

证书链是 leaf ← DigiCert Global G2 TLS RSA SHA256 2020 CA1 ← DigiCert Global Root G2，
4.4 的系统根证书库（`/system/etc/security/cacerts/`，156 个，2013 年）里没有最后那个根。
官方 VLC 3.6.2 的 `libvlc.so` 静态链接 GnuTLS 3.6.16，系统信任库只读这个目录和
`/data/misc/keychain/cacerts-added/`。

**原因二：每次 seek 读空旧连接**（`media-gdgz-corp.gdoss.xstore.ctyun.cn`，HTTP/1.1）：
日志特征是 `http stream: connection failed` 之后下一条 `outgoing request` 要等约 189 秒：

```
05:55:34.851 http stream: connection failed
05:58:43.736 http stream: outgoing request:      ← 中间这 189 秒在 gnutls_bye 里 recv
```

VLC 的 HTTP/1.1 实现每 seek 一次开一条新连接，再用 `gnutls_bye(GNUTLS_SHUT_RDWR)` 关旧
连接；GnuTLS 3.6.16 的这个分支 `do { recv } while (ret == GNUTLS_E_GOT_APPLICATION_DATA)`，
旧连接还剩 ~2.5GB 没传完、服务器不会主动关，只能等它读完（14MB/s × 189s ≈ 2.5GB）。
夸克的 CDN 走 HTTP/2，不经过这条路径。

**修法**（`patches/upstream-2.6.27/fix_libvlc.py`，原理见
[native.md](native.md)）：`libvlc.so` 四处等长原地补丁 + 伴生库 `librootca.so` 补 94 个根。

**验证口径**：logcat `D/VLC` 出现 `loaded 250 trusted CAs from system`；上述两种地址的
`TLS handshake: Success`；`connection failed` 到下一个请求 1~2 秒。

## 设置 →「缓存总大小」/「管理外置存储资源」崩溃（v1.6.0）

`dropbox data_app_crash` 里的记录是：

```
Caused by: android.content.res.Resources$NotFoundException: File res/drawable/ic_radio_unchecked.xml …
Caused by: org.xmlpull.v1.XmlPullParserException: Binary XML file line #2: invalid drawable tag vector
```

对应布局 `item_cache_size.xml`（`ic_radio_checked/unchecked`）和
`item_external_storage_card.xml`（`ic_storage_checked/unchecked`、`ic_hard_drive`），
另有 `sentry_dialog_user_feedback.xml`（`sentry_logo_dark`）。`fix_settings_vectors.py`
把这 6 个 drawable 换成同名 PNG（`res/`）。验证：缓存总大小的单选列表能打开且图标
正常；外置存储设备列表要插 U 盘才进得去，尚未实测。
