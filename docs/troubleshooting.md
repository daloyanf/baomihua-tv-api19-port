# 排障与实战坑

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
  GPU 合成，和电视实际的 HWC/OSD 输出不是同一条路。阶段二（v1.1.0）就是抓帧全绿、真机却大面积黑
  （见下节）。
- `/dev/graphics/fb0` 虽然 shell 可读（在 `graphics` 组），但内容是 AFBC 压缩帧缓冲，
  按线性 RGBA 解是噪声，不要浪费时间。

## 播放时电视上大面积黑 / 只有进度条·音量浮层处露出画面（v1.2.0）

**现象**：播放中电视上几乎全黑，控制条/音量图标一出现，它们所在区域就短暂露出画面；
`screenrecord` 抓帧却始终完整。

**定位**：

- SurfaceFlinger 里播放器只有一个应用窗口图层，视频由 `TextureView` 画进应用窗口缓冲。
- 应用侧在持续出帧：窗口缓冲轮转、ffmpeg 25fps、音频正常。
- 真实 HWC/OSD 上视频区域不随视频帧刷新，只有 UI 失效区域被重绘/上屏。

**修法**：画布改 `SurfaceView`（独立图层、HWC 直接合成）。有两处要同时改，只改默认值会被
`PlayParams.getView()` 覆盖回 `textureView`：

| 位置 | 修改 |
| --- | --- |
| `IPlayer$Param` 默认构造 | `textureView` → `surfaceView` |
| `IPlayer$b.a(Param)` | `getView()` 结果改为固定 `surfaceView` |

脚本见 `patches/03-display/`。验证：`uiautomator dump` 里出现 `surface_video`；
`dumpsys SurfaceFlinger` 出现独立 `SurfaceView` 图层（1920x1080、RGBX_8888、HWC overlay）。

## 画面花 + 卡顿（v1.3.0）

**现象**：播放时画面有明显色块/噪点，帧率不稳，4K/HEVC 尤其明显。
声音正常，进度也在走。

**定位**：应用会把服务端 `play_params` 的 `renderer` 直接传给 VLC。若服务端对
API19 设备下发 `soft_gles2`，`PlayerActivity` 会追加：

```
--vout=gles2 --glconv=none
```

`--vout=gles2` 会绕开 MediaCodec 直出，VLC 退回软解；`--glconv=none` 又不做
YUV→RGB 色彩转换，海思平台上的结果就是花屏 + 卡顿。

**修法**（v1.3.0）：在 `IPlayer$b.a()` 里把 `renderer` 固定成 `direct`，同时：

- `no_drop_late_frames=false`，避免软解时堆帧；
- 忽略服务端 `decoder_score_list`，保留应用内置的 OMX 硬解评分表。

**怎么确认**：VLC 日志在应用私有目录
`/data/data/com.netease.filmlytv/files/feedbacks/app/vlc-*.txt`（需要 root 或
可调试包才能直接读）。搜 `playWithArg` 行：v1.3.0 之后不应再出现
`--vout=gles2` / `--glconv=none`；`codec` 相关行应出现 `mediacodec` 或设备
OMX 解码器名，而不是 `avcodec`。

## 片库点视频不能播 / 只能从最近观看进入（v1.3.0）

**现象**：片库海报点下去没反应，或进了详情页但播放按钮不起播；“最近观看”里的
同一条目可以正常播。

**两条链路不同**：

| 入口 | 调用 |
| --- | --- |
| 最近观看 | `PlayerActivity.a.e(File)` |
| 详情页播放按钮 | `MediaFile` 非空时 `PlayerActivity.a.c(Source, MediaFile, File)` |
| 片库 OtherCover | 选择器决定 `o6.k`（直接播）或 `o6.f`（进详情） |

v1.3.0 的修改：

- 详情页有 `File` 时一律走 `a.e(File)`，与最近观看完全一致；
- `OtherCover` 只要 `getFile() != null` 就直接播，不再进详情页；
- `File` 为空、`MediaFile` 非空时才保留原来的 `a.c(...)` 路径。

**更主要的原因（真机 2026-10-23）**：详情页本身在 API19 上就崩，所以点击看似
“没反应”。`VideoDetailActivity.onCreate` 依次踩到：

- `BottomSheetBehavior` 的 `VerifyError`（`MotionCompat` 调用漏了 float 常量）；
- SDK<30 insets 动画分支 `new-instance o0.r0$c$a` → `NoClassDefFoundError`；
- `View.setOnApplyWindowInsetsListener`（API21）→ `NoSuchMethodError`；
- `j5/b` 把 String 直接传给 `MotionCompat.b(Path)`；
- `ic_chevron_down` / `crew_empty_dark` 等 vector drawable 在 4.4 上无法加载
  （`invalid drawable tag vector`）。

v1.3.0 的修法见 `patches/04-fixes/README.md`（补常量、跳过 API21 分支、
chevron 换 PNG、`ResCompat` 加 `VectorDrawableCompat` 回退）。判断方法：
`adb logcat` 里搜 `AndroidRuntime` / `VerifyError` / `InflateException` /
`invalid drawable tag vector`。

如果升级后仍不能播，优先查详情页是否卡在“加载失败”/骨架屏：那说明详情数据
本身没取到（网络/接口），与播放链路无关。

## 4K 软解卡顿（H1，2026-10-24）

**现象**：4K 片源声音流畅、视频卡顿；`screenrecord` 抓帧画面正常，没有花屏。

**定位**：H1 有硬件解码器（`OMX.hisi.video.decoder.avc` / `hevc`），但 VLC
3.0.21 在 API19 上仍走 **FFmpeg 软解**（日志 `[h264 @ ...] Reinit context to
3840x2160, pix_fmt: yuv420p`），CPU 约 78%。强制 `--mediacodec` /
`--mediacodec-dr` / `--mediacodec-prefered=jni` / `--codec=mediacodec,avcodec`
都没有让 VLC 接管 MediaCodec；`libvlc.so` 自带 MediaCodec 模块，但该海思/
API19 组合下未生效。音频解码开销小，所以声音一直流畅。

**建议**：

- 4K 片源在播放器“清晰度”里切 1080p（软解 1080p 可流畅）；
- 需要 4K 硬解只能换播放器（ExoPlayer 直接走 MediaCodec）或换新盒子；
- 不要再用 `--vout=gles2 --glconv=none`：它会让画面花（v1.3.0 已移除）。

## UI 自动化

- `uiautomator dump` 偶尔会挂住，命令一定加 `timeout`。
- 播放器控制条约 3 秒无操作就自动隐藏；`input tap` 很容易落在视频画面上。
  遥控键更可靠：`input keyevent 19/20/21/22/23`（上/下/左/右/确定）。
- 退出播放器是**双击返回**（`input keyevent 4` 连续两次，间隔 <1s）。
- 无障碍查询会让应用走 `onInitializeAccessibilityNodeInfo`；阶段二（v1.1.0）修了 `A11yCompat`
  的两个 bug，否则 dump 会把应用打崩。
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
  约 13 秒后到主界面，焦点在第一行第一张。

## adb

- 4.4 的 adbd **不支持 `adb exec-out`**；二进制只能 `adb pull`。
- 这台盒子的 Wi-Fi adb 只有约 0.2 MB/s，拉 26MB 帧缓冲要 2 分钟，属正常。
- 设备 toolbox 很精简：没有 `head`/`tail`，`ps | grep` 可用。
- `pkill -f` / `pgrep -f` 会匹配到你自己那条命令（命令行里含同样的字符串），
  用 `pkill -f "[l]ogcat -v time"` 这种写法。
- 重装同签名 APK 会保留数据（登录态、片库缓存）；换签名必须卸载，数据会丢。
- 盒子走网络 adb 时（经 ZeroTier，2026-12-13 在 `192.168.10.0/24`）：先扫这个网段的
  TCP 5555 找到它，再 `adb connect <ip>:5555`，之后每条命令都带 `-s <ip>:5555`。
  IP 会变，每次重新扫。`adb install -r` 33.7MB 的包约 3 分钟，放后台跑。

## 构建/宿主

- **不要在宿主上留后台 `adb logcat > /tmp/x.log`**：VLC 日志量很大，`/tmp` 是 tmpfs，
  写满后所有写操作报 `EDQUOT`（errno 122），连 shell 都会异常。
- `strip`/`objdump` 处理不了 ARM ELF（本机 binutils 只有 x86 target）：
  垫片带调试信息也能用；真要 strip 用 LLVM 工具链。
- `apksigner` 需要 JDK；`-v3-signing-enabled false` + `min-sdk-version 19` 是为了兼容 4.4。

## 判断播放是否真的成功

1. `logcat` 里 `VLC-std` 持续输出 H.264 帧；
2. `dumpsys media.audio_flinger` 有该 pid 的 active AudioTrack（44.1kHz 立体声）；
3. UI 里进度数字按秒递增；
4. `dumpsys SurfaceFlinger` 里有独立的视频图层（v1.2.0 起是 `SurfaceView`，HWC overlay），
   且缓冲队列随播放轮转；
5. 最终以**电视实际画面**为准。`screenrecord` 只用于看应用缓冲内容，不能证明 HWC/OSD
   显示正常（见上文 v1.2.0 一节）。

## v1.4.0：换官方 VLC 引擎接海思硬解（2026-10-26）

### 结论链（全部真机实证）

1. **软解根因**：fork 版 libvlc（网易自编译 3.0.21）在 API19 上 mediacodec 两种变体都初始化失败
   （`MediaCodec NDK init failed` / `mediacodec jni#pf_init failed`），恒落 libavcodec。
   解码器列表本身也有 bug：`AndroidUtil` 的 SDK 判级在 4.4 上错选 `mediacodec_ndk`（应 jni）。
2. **硬解通路是存在的**：官方 VLC 3.6.2（同一 LibVLC 3.0.21）在同机 mediacodec_jni 正常，
   实测 >4K H.264 直接拉起 `OMX.hisi.video.decoder.avc`，CPU 2%。
   注意：`media_codecs.xml` 只注册了 OMX.google 软解，但框架 MediaCodec 会动态枚举
   OMX IL 组件（`libOMX_Core.so`），海思硬解可用——**不能用 media_codecs.xml 判断有无硬解**。
3. **换引擎的两个硬门槛**（都已解决）：
   - 官方 libvlcjni 缺少 fork 的 9 个 JNI 成员：4 个 Java→native（nativeGetMetaExtra /
     nativeGetBytePosition / nativeGetCodecInfo / nativeNextFrame）+ 3 个日志
     （OkClient.nativeLog / VlcNativeLog.nativeLog / VLCUtil.log）→ Java 侧改桩；
     另有 1 个 native→Java 回调签名不同（`Media.createStatsFromNative`，fork 把
     displayedPictures/lostPictures 扩成 long 并加了 5 个新字段）→ 在 Media 里加官方签名桥接方法。
   - **AWindow 的两个 native 回调不能桩**（`nativeOnMouseEvent/nativeOnWindowSize`）：
     官方 C 用 `RegisterNatives` 动态绑定它们，桩掉即 `AndroidNativeWindow jni init failed`。
4. **画面黑的两个原因**：
   - 官方引擎自动选 `gles2` vout 在本机 HWC 合成不了（层 UNKNOWN）；
     需强制 `--vout=android-opaque`（ANativeWindow 直出）。
   - 旧 AWindow.setBuffersGeometry 被 fork 改成空桩：4K 缓冲进不了 1920 宽的窗口 →
     层 1x1 黑屏。已改成 holder.setFormat+setFixedSize 实现（对 ≤1080 内容工作正常）。
5. **4K 显示仍未解决**（解码没问题）：4K 输出要 26 帧 × RGBX 33MB 的 vout 池，
   本机 1GB RAM 放不下；且海思 H.264 硬解组件自报上限 1920×1088（
   `HISI_OMXVDEC: update_port_definitions: max width * height: 1920*1088`）。
   现象：4K 内容黑屏但 CPU 仅 ~10%（解码在跑）。临时方案：清晰度切非「原画」。
6. **音轨/字幕**：官方 `createTrackDescriptionFromNative` 传的是裸字符串（`"Disable"`/`"Track"`），
   fork 的 `TrackDescription` 构造按 JSON 解析 → 菜单枚举抛 JSONException（非致命）。
   播放不受影响；**v1.5.0 已加纯文本分支，见本文 v1.5.0 一节**。

### 构建（patches/05-engine-swap/build.sh）

```bash
# 前置：官方 VLC 3.6.2 armv7 APK 解出 libvlc.so/libvlcjni.so/libc++_shared.so 到 SWAPLIB
OUT=/path/out.apk KS_PASS=<口令> ./patches/05-engine-swap/build.sh
```

补丁点（全部在 classes3.dex）：
- `HWDecoderUtil.getDecoderFromDevice()` 强制 ALL；`Media.getMediaCodecModule()` 硬编码 `mediacodec_jni`
- `Media.createStatsFromNative(IFIFIIIIIIIIIIF)` 桥接方法（smali 参数寄存器从末尾排，注意 .registers 布局）
- `Media.nativeGetMetaExtra` / `MediaPlayer.nativeGetBytePosition|nativeGetCodecInfo|nativeNextFrame` 改桩
- `OkClient.nativeLog` / `VlcNativeLog.nativeLog` / `VLCUtil.log` 改桩
- `AWindow.setBuffersGeometry` 真实现（SurfaceHolder.setFormat+setFixedSize，带 Throwable 保护）
- `o0.o.g(II)` 增 catch `NoSuchMethodError`（Dalvik 触摸崩溃）
- PlayerActivity 参数列表注入 `--vout=android-opaque`

### 验证口径

- 解码走硬解：`logcat | grep HIOMX_CORE` 出现 `OMX.hisi.video.decoder.avc` +
  `HISI_OMXVDEC: Init OMX component`
- CPU：`top` 里 filmlytv 约 10%（软解同内容 57–76%）
- 画面：`dumpsys SurfaceFlinger` 视频层 activeBuffer 为内容尺寸且 queued-frames 轮转；
  screenrecord 截图有画面

## v1.5.0：清晰度/字幕/音轨菜单（2026-10-27）

### 现象

- 「清晰度」只有「原画」可点；「字幕」「音轨」行里没有任何选项，或者
- 按 DOWN 在「字幕」和「原画」之间来回跳，永远到不了「音轨」；
- v1.4.0 日志里音轨名只剩「音轨 1/2」。

### 根因（真机日志）

1. **轨道名丢失**：官方 `libvlcjni` 的 `createTrackDescriptionFromNative` 传纯文本
   （`Chinese - [Chinese]`、`Disable`），fork 的 `TrackDescription` 构造按 JSON 解析，
   异常被 catch 后 name/desc/lang/uri/format 全 null。
2. **类别行展开高度算少**：`p0$a.i()` 用「父行当前高 + 网格当前高」作为展开目标；
   折叠行的 HorizontalGridView 被 50dp 父高限制，只测到约 44dp，展开后内容比行高多约 20px，
   选项按钮压住下一行标题。Leanback 焦点搜索按几何中心就近选择，于是 DOWN 从「字幕」
   跳回「原画」。
3. **面板网格被 topMargin 推出屏幕**：`PlayerActivity.M()` 返回 80dp，被当作
   `option_grid` 的 topMargin；面板容器只有 270dp 高，1080p 下网格底部超出屏幕约 80dp，
   「音轨」行不可达。
4. **折叠行仍抢焦点**：折叠只 `setAlpha(0)`，占位按钮（「暂无/加载中…」）和整个
   options_list 仍可被焦点命中。

### 修法（patches/06-tracks/build.sh）

| 补丁 | 内容 |
| --- | --- |
| `TrackDescription` | JSON 解析失败时用 `jstring` 回填 name/desc，uri/lang/format 置空串 |
| `p0$a.e()` | 行高上限 100dp→150dp、150dp→200dp（保险） |
| `PlayerActivity.M()` | 返回值改 0，选项网格与面板顶部对齐 |
| `p0$a.i()` | 展开=VISIBLE+WRAP_CONTENT+requestLayout；收起=GONE+50dp（忽略动画标志） |
| `r6/q0.c()` | bind 时给类别标题打 `p0$b` tag，并强制该行展开（所有类别常展开） |
| `r6/k0$a.d()` | 占位按钮 setFocusable(false)/setClickable(false)；options_list setFocusable(false) |

### 验证

```bash
# 播放中按 DOWN 打开面板，再按 3 次 DOWN
adb shell uiautomator dump /sdcard/ui.xml
# 焦点应依次经过：字幕(title) -> 音轨(title) -> 音轨选项(option_btn)
# 音轨选项文本应为真实轨道名；左右键换轨、确定键选中后面板自动关闭
```

H1 实测（2026-10-27）：《逃学威龙》MKV 2 条音轨，两项都显示
`Chinese - [Chinese]`；选中第二项后出现蓝色勾选并关闭面板。该片无字幕轨，
字幕行显示「暂无」；字幕的有轨场景与音轨共用同一套列表/切换代码，
但手头没有带字幕轨的片源，未做实际切换验证。清晰度只有「原画」——
WebDAV/夸克直挂不提供转码档，不是菜单故障。

## 选季弹窗崩溃：点「第X季」退回主界面

**现象**：多季剧集详情页点 header 上的「第X季 ▾」，选季弹窗没出来，App 直接退回主界面。

**定位**：

- 调用链 `z6/v1` → `p6/u0.d(View)` → `new c8/l(...)`（PopupWindow）→
  `p6/k0` / `c8/l$a` 两个 RecyclerView adapter inflate 条目。
- `window_season_selector` 本身不含 vector，所以不是「弹窗一 new 就崩」，
  而是 RecyclerView 建第一个条目时崩 —— 表现就是弹窗没出来。
- 条目布局里用 `android:background` / `android:src` 直接引用只存在于
  `res/drawable/*.xml` 的 `<vector>`（`ic_right_arrow`、`ic_checked_default`），
  没有位图兜底。API 19 的框架 `Resources` 不认识 `<vector>`，
  `TypedArray.getDrawable()` 抛 `Resources$NotFoundException`
  （`invalid drawable tag vector`），在 `View` 构造里发生，inflate 未捕获 → 进程崩。
- 和 v1.3.0 修详情页 `ic_chevron_down` 是同一种写法（`android:background` 引 vector）。
  区别：`app:srcCompat` / `app:drawableStartCompat` 走 AppCompat 自己的
  `VectorDrawableCompat`，4.4 上没事；只有 `android:background` / `android:src` /
  `android:foreground` 会踩。

**修法 A**（`patches/07-season-popup/patch_resources.py`，只改资源）：两个 vector 换成
同尺寸 PNG（8×14、21×20，放 `res/drawable/` 即 mdpi，1px = 1dp），
`resources.arsc` 里路径原位 `xml`→`png`（等长），资源 ID 不变。PNG 由 `gen_png.py`
从原 pathData 转 SVG 后 cairosvg 8x 超采样渲染再缩回 1x。

**根因 B（修完 A 才暴露）：弹窗被放到屏幕外**。`p6/u0.d()` 建好 `c8/l`
（`MATCH_PARENT`，条目列表靠 margin 定位到按钮下方）后，用
`c8/d.run()` → `popup.showAsDropDown(anchor.getRootView())` 显示，构造里还调了
`PopupWindowCompat.setOverlapAnchor(popup, true)`（`r0.f.a`）：

- API 21+ 的 `showAsDropDown` 按 overlap 把窗口放到 anchor **顶部**
  （root view 顶部 = 0），窗口正好铺满屏幕；
- API 19 的 `showAsDropDown(View)` 只是
  `showAtLocation(anchor, NO_GRAVITY, 0, anchor.getBottom())`，既不看
  `mOverlapAnchor`（API 21 才加的字段），也不做屏幕内钳制；root view 的 bottom = 1080，
  窗口被放到 `y=1080`，整块在屏幕下面。

真机 `dumpsys window windows`（修 A 之后、打 B 之前）：
`mAttrs=WM.LayoutParams{(0,1080)(fillxfill) ...}`、`mFrame=[0,1080][1920,1080]`、
`Surface: ... rect=(0.0,1080.0) 1920.0 x 1.0` —— 窗口有焦点（`mCurrentFocus=PopupWindow`），
但一个像素都看不见，`screenrecord` 抓帧里也没有弹窗。

**修法 B**（`patch_popup.py`，只改 `classes.dex` 的 `c8/d.smali`）：
`showAsDropDown(rootView)` → `showAtLocation(rootView, NO_GRAVITY, 0, 0)`。

**怎么排查同类问题**：`tools/audit-vector-drawables.py <apk>` 扫全包，列出所有
在 API 19 上会因 `<vector>` 崩的布局引用。当前包（v1.5.0）扫出 7 处 6 个 drawable；
打完 07 补丁后剩 4 处（设置→缓存大小 `ic_radio_unchecked`、外置存储选择
`ic_hard_drive`/`ic_storage_unchecked`、Sentry 反馈弹窗 `sentry_logo_dark`）。

**真机复现（H1，2026-12-05）**：多季剧集详情页，焦点移到 `season_selector`
（第X季 ▾）按确定，`logcat`（`AndroidRuntime:E`）：

```
FATAL EXCEPTION: main
android.view.InflateException: Binary XML file line #6: Error inflating class <unknown>
    at com.google.android.material.datepicker.d.a(Proguard:9)      # LayoutInflater.inflate
    at p6.k0.q(Proguard:7)                                        # 选季列表 adapter 建条目
    at androidx.recyclerview.widget.RecyclerView$u.l(Proguard:928)
    at androidx.recyclerview.widget.RecyclerView.onLayout(Proguard:4)
    ...
Caused by: android.content.res.Resources$NotFoundException:
    File res/drawable/ic_right_arrow.xml from drawable resource ID #0x7f070190
    at android.content.res.Resources.loadDrawable(Resources.java:2096)
    at android.content.res.TypedArray.getDrawable(TypedArray.java:602)
    at android.view.View.<init>(View.java:3554)
    at android.widget.ImageView.<init>(ImageView.java:123)
    at androidx.appcompat.widget.AppCompatImageView.<init>(Proguard:2)
```

进程崩掉后回到 `MainActivity`（表现就是「退回主界面」）。`Binary XML file line #6`
就是 `item_season_selector` 里的箭头 `AppCompatImageView`。

## 主界面右上角按钮图标被白色色块盖住

**现象**：主界面右上角 5 个按钮，遥控器焦点落到哪个上，那个的图标就“消失”在
一块白色圆形色块里；未聚焦的按钮正常（白图标 + 18% 白的圆底）。

**真机复现（H1，2026-12-05）**：`screenrecord` 抓帧（`screencap` 不可用）：

- 焦点在海报墙上：5 个按钮都是「灰圆底 + 白图标」，正常；
- 焦点移到人像按钮：整块变成白色实心圆（人像的白色描边和白色背景融在一起，
  只在底部露出一点肩膀的轮廓）；焦点移到放大镜：白色实心圆 + 右下角一点手柄。

**根因**：`item_homepage_toolbar` 的按钮是
`android:background="@drawable/bg_mainpage_corner_btn"`（focused -> `#FFFFFFFF`）
+ `app:srcCompat`（图标本身白色）+ `app:tint="@color/tint_mainpage_corner_btn"`
（focused -> `#FF09090A`）。设计上聚焦时是「白底 + 深色图标」，但 4.4 上
`app:tint` 根本不生效：

- 上游把 `AppCompatImageHelper.loadFromAttributes()`（`o/n.b()`）里的
  `ImageViewCompat.setImageTintList()` 换成了自己的
  `com.netease.filmlytv.compat.TintCompat.a()`，后者是
  `if (SDK_INT >= 21) view.setImageTintList(tint)`——4.4 上空实现；
- 于是 `AppCompatImageHelper` 的内部 `TintInfo`（字段 `b`）始终是 null，
  `applySupportImageTint()`（`o/n.a()`，每次 `drawableStateChanged()` 都调）
  什么都不做，图标保持自身颜色（白色）；
- 聚焦时背景变白 -> 白底白图标。

不是本移植引入的：上游 minSdk 21，`TintCompat` 只是为了不崩留的空壳。
`bg_mainpage_corner_btn` 的三项依次是 `state_focused` / `state_pressed`（都是
`#FFFFFFFF`）和 `state_pressed=false`（`#2EF2F2F7`），`StateListDrawable` 取
**第一个**匹配的 item，所以聚焦或按下时是白底、未聚焦时是 18% 白的圆底。

**修法**（`patches/08-toolbar-tint/`，只改 `classes.dex` 的 `o/n.b()`）：
SDK < 21 时把 tint 存进 `AppCompatImageHelper` 的内部 `TintInfo`，
让 `applySupportImageTint()` 走 AppCompat 原生路径
（`o/i.e(drawable, tintInfo, viewState)`：按当前 drawable state 取色 +
`setColorFilter`），与 API 21+ 行为一致。全包 `app:tint` 只有 9 处
（5 个工具栏按钮、3 个「查看全部」箭头、1 个 doopoo 圆点），都是聚焦变深色的用法。

## 两个 BUG 的真机验证（H1，2026-12-05）

装的是 07 + 08 补丁包（`baomihua-tv-2.6.22-api19-1.5.1-test.apk`）：

- **选季**：《西游记》详情页点「第X季 ▴」→ 弹出两季列表（第 1 季带蓝色对勾、
  第 2 季在下方）；下键选「第 2 季」确定 → 弹窗关闭，标题变
  「西游记 第 2 季 天地争霸美猴王」，`season_name` 变「第 2 季」，选集列表换成该季
  42 集。单季的《仙剑奇侠传》也能弹出、选中后正常关闭。
  `AndroidRuntime:E` 无输出；`dumpsys window windows` 里 PopupWindow 为
  `mAttrs={(0,0)(fillxfill)}`。
- **右上角图标**：焦点落在人像 / 铅笔按钮上时是「白底 + 深色图标」，图标清晰可见；
  离开焦点回到「灰圆底 + 白图标」。

**踩坑：Dalvik 校验器与寄存器类型**。第一版 tint 补丁用了 `v3`（该方法前面是
`move-object v3, p1` 的 `AttributeSet`，补丁里又 `const/4 v3, 0x1` 当 int 用），
Dalvik 在 `:tint_api21` 汇合点看到「引用 vs int」直接抛 `VerifyError: o/n`，
App 一进 `LoginActivity` 就崩（`at androidx.appcompat.widget.AppCompatImageView.<init>`）。
改用 `v4`/`v5`（`invoke-static/range {v0 .. v5}` 之后不再被使用，两条路径上类型一致）
后正常。smali 汇编不会报这种错，只有运行时加载类才校验 —— 往已有方法里插分支时，
新用的寄存器在所有汇合路径上的类型必须一致。

## 焦点落到标题上：4.4 上所有 TextView 都被套成了 Holo 按钮（v1.5.2）

**现象**（v1.5.1，H1）：

- 主界面能把焦点移到「最近观看 / 电影 / 电视剧…」这些行标题上；
- 播放时下拉选清晰度/字幕/音轨，焦点会经过这三个标题；
- 电视剧列表里焦点能落到剧名上（和封面分开选），有时像丢了焦点；
- 播放键、设置条目选中时是方块，选择过程不对劲。

**定位**（当时盒子不在线，全程静态分析 + 复用 2026-10-26 的真机 dump）：

1. 布局里这些标题是普通 `TextView`，没有 `focusable`；上游适配器也没有对它们调
   `setFocusable`。但 `work/06-tracks/*.xml`（真机 `uiautomator dump`）里主界面
   20 个 `TextView` 全是 `clickable="true" focusable="true"`，同一屏的
   LinearLayout / ImageView 都是 `false`；`home8.xml` 里「最近观看」就是 `focused="true"`。
   最早的 dump（10-26 22:16，v1.4.0，早于 06 补丁）已经这样。
2. 尺寸对得上 Holo 按钮样式：「最近观看」实测 132×72 px（20sp×4 字 = 120，
   加左右 padding 4dp×1.5×2 = 12；`minHeight` 48dp×1.5 = 72）；「电影」两个节
   被 `minWidth` 64dp 撑到 96px。
3. `aapt2 dump resources` 看 TextView 的默认样式：

   ```text
   resource 0x7f1200f6 style/Base.Widget.AppCompat.TextView PUBLIC
     () (style) size=0 parent=0x01030287
     (v23) (style) size=2 parent=0x01030287
   ```

   parent 是裸 ID。官方包 minSdk 21，构建时 `-v21` 变体被提升成默认值，
   `0x01030287` 在 API 21+ 是 `android:Widget.Material.TextView`。
4. 框架私有样式的 ID 跨版本不稳定。把 SDK 的 `platforms/android-19/data/res`
   重新编一遍拿到 4.4 的完整样式 ID 表，`0x01030287` 是
   `Widget_Holo_Light_Button_Borderless`，往上继承到 `Widget.Button`：
   `focusable/clickable=true`、`minWidth=64dp`、`minHeight=48dp`、
   `paddingStart/End=4dp`、`gravity=center`。

**根因**：主题的 `android:textViewStyle` → `Widget.AppCompat.TextView` →
`Base.Widget.AppCompat.TextView`，在 4.4 上接到 Holo 按钮样式。应用主题带
`viewInflaterClass`，布局里的 `TextView` 都由 `AppCompatTextView` 承担，
所以**每一个** TextView 都可聚焦、可点击。不是 v1.1~v1.5 补丁引入的，
从 v1.0.0 回编资源起就在。

> v1.5.0 一节的验证口径「焦点应依次经过：字幕(title) -> 音轨(title) ->
> 音轨选项(option_btn)」其实就是这个 bug 的表现 —— 官方面板是手风琴，
> 焦点只在选项按钮之间移动，标题从来不是焦点目标。

**修法**（`patches/09-textview-style/`，只改 `resources.arsc` 4 字节×2）：
`Base.Widget.AppCompat.TextView` 两个变体的 parent `0x01030287` →
`0x01030022`（`android:Widget.TextView`，API 1 起公开、各版本同 ID）。
aapt2 / aapt / apktool 三个解析器回读一致。

**播放键和设置页的「方块」要分开看**：聚焦时的白色实心块是官方样式
（`bg_filled_button` / `bg_list_setting_item` 的 `state_focused` 填充 `primary` = 白）；
官方版另有 `stateListAnimator` 的 1.05 倍放大，那是 API 21 属性，4.4 忽略。
补丁改掉的是这些控件**里面的文字**也能抢焦点、抢确定键，以及文字被撑高、
多了内边距、居中。（排查时一度以为方块是 Holo 的选中高亮叠在文字上；
实际应用主题在 4.4 上没有继承框架基础主题，`?android:attr/selectableItemBackground`
解析不到，TextView 并没有背景。）

**真机验证**（H1，2026-12-13，v1.5.2，已通过）：先在 v1.5.1 上用同一组按键留对照，
再同签名覆盖成 v1.5.2 逐项走清单。完整的对照表在
[patches/09-textview-style/README.md](../patches/09-textview-style/README.md)，要点：

| 项 | v1.5.1 | v1.5.2 |
| --- | --- | --- |
| 主界面 TextView 可聚焦 | 25 / 25 | 0 / 32 |
| 「最近观看」标题 | 132×72 px | 120×41 px |
| 第一行海报按「上」 | 落到行标题 | 直接到工具栏 |
| 电视剧列表进页面的焦点 | 页面标题「电视剧」 | 第一张封面 |
| 列表页右 ×12 后的焦点 | 末列封面的评分文字 | 末列封面 |
| 播放面板的清晰度 / 字幕 / 音轨标题 | 可聚焦（旧版 dump 里被聚焦过 32 次） | 42 px、不可聚焦 |
| 详情页年份 / 时长标签 | 150×72、177×72 px，可聚焦（旧版 dump） | 29 px、不可聚焦 |

面板里倍速和音轨实际切换并还原、设置页开关逐个确认、`AndroidRuntime:E` 0 条。

### 验证中新发现：主页向下快按时步数不稳

对照时发现：v1.5.2 在主界面上**向下**连按，相邻两次按键间隔约 120ms 以内时，终点不准。
冷启动后向下连按 17 次（每次 2~5 下，间隔 0~600ms）里有 7 次正确，5 次多走
（都是 3 连按，走到了第 6 行），4 次少走，**2 次焦点掉到整屏的列表容器上，没有任何高亮**。
间隔 ≥150ms 的单发、向上连按、行内左右、列表页都准确。v1.5.1 上同样的连按每次都准。

从源码能确认的部分（dpadrecyclerview 1.3.0，主页的纵向列表）：列表滚动进行中
（`scrollState != IDLE`）按键不会转移焦点，而是被记成一步「待处理滚动」
（`PendingScrollMovements`，默认最多缓存 10 步），同时停掉当前对齐滚动、
起 `SearchPivotSmoothScroller` 去找下一项。两个库开关的实测结果和这条路径吻合：
不做对齐动画（列表不进入滚动中）连按全部正确；不缓存按键就不再多走。

没有查清的部分：缓存的步数为什么会多算或少算；v1.5.1 为什么连按不乱
（它每按一下同样会引起对齐滚动，只是焦点在行标题和海报之间交替）；
以及焦点为什么会掉到容器上（库里有「带焦点的条目被回收时列表先自己拿住焦点」
这条路径，是否就是这次的成因没有验证）。

这是推断、没有验证的部分：官方包在 API 21+ 上 TextView 同样不可聚焦，
焦点结构和 v1.5.2 相同，所以推断官方版也走同一条库路径；但只在 H1 上试过。

两个缓解方案都在真机上试过（在 `HomePageFragment.L()` 对主页列表 `setAdapter`
之后加一个库调用）：A `setSmoothFocusChangesEnabled(false)` —— 18 个连按用例
（向下 14、向上 4）全部正确，代价是主页行间移动没有滑动动画；
B `setSmoothScrollMaxPendingMoves(0)` —— 不再多走、焦点不再掉到容器，
但间隔 ≤120ms 的连按不论几下都只前进 2 行。
**两个都没有做进发布包**，完整数据和取舍见 patches/09-textview-style/README.md，
构建脚本见 [experimental/README.md](../experimental/README.md)。

**遗留**：

- 主页向下快按的终点问题（上一小节）：本版没有处理，用户试用后反馈正常。
  如果实际使用中遇到，可以按上一小节的方案 A 处理。
- 同类冲突还有 77 处（`tools/audit-style-parents.py`）。最要紧的是主题根：
  `Platform.V21.AppCompat` / `.Light` 的 parent 是 `0x0103022e` / `0x01030241`
  （API 21+ 的 `Theme.Material` / `Theme.Material.Light`），4.4 上分别是
  `Preference.RingtonePreference` / `Widget.TextSelectHandle`。所以 4.4 上应用主题
  没继承到 `Theme.Holo(.Light)`，应用自己没覆盖的 `?android:attr/…` 都解析不到
  （`textColorPrimary`、`textAppearance*`、`selectableItemBackground`、
  `windowAnimationStyle`…）。影响面大（约 150 个框架主题属性一起生效），
  需要真机逐页验证，v1.5.2 已验收，这一项仍待单独处理。
- 其余多是 `Base.TextAppearance.AppCompat.*` / `Base.Widget.AppCompat.*` 指到无关样式，
  应用自己的样式基本都覆盖了字号和颜色，暂未发现可见影响。

**怎么排查同类问题**：

```bash
python3 tools/audit-style-parents.py <apk> --cache /tmp/api19-style-ids.txt
```

脚本列出 APK 里每个 style 的框架 parent 在 4.4 上是什么：公开样式的 ID 各版本
一致，没问题；私有样式会撞成别的样式。私有样式的 ID 表靠重新编译 SDK 的
android-19 框架资源得到（`aapt package -f -m -x -J out -M AndroidManifest.xml -S res`，
先删掉 `values/symbols.xml`，manifest 用 `package="android"` 的空壳），
读 `out/android/R.java` 的 `class style` 即可。
