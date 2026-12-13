# 阶段记录

## 版本时间线

| 版本 | 日期 | 阶段 | 内容 |
| --- | --- | --- | --- |
| v1.0.0 | 2026-10-21 | 阶段一：API19 引导 | 能安装、启动、扫码登录、加载片库/海报墙 |
| v1.1.0 | 2026-10-21 | 阶段二：播放链路 | libvlc 加载、H.264 解码、音频、暂停/续播/选集 |
| v1.2.0 | 2026-10-22 | 阶段三：画面显示 | 画布改 SurfaceView，修复电视端黑屏/只在 UI 处露画面 |
| v1.3.0 | 2026-10-23 | 阶段四：播放修复 | 固定 renderer=direct（修花屏/卡顿）、详情页优先 File 直连、OtherCover 直接播 |
| v1.4.0 | 2026-10-26 | 阶段五：硬件解码 | 换官方 VLC 3.6.2 引擎接海思硬解（OMX.hisi），1080 级内容 CPU≈10%；修触摸崩溃；4K 显示受限 |
| v1.5.0 | 2026-10-27 | 阶段六：轨道菜单 | 轨道名回退、选项面板常展开/可导航、选中即切换（音轨实测） |
| v1.5.1 | 2026-12-05 | 阶段七、八：选季弹窗 / 图标着色 | 选季弹窗（vector 崩溃 + 弹窗被放到屏幕外）；`app:tint` 在 4.4 上生效 |
| v1.5.2 | 2026-12-13 | 阶段九：TextView 默认样式 | 4.4 上所有 TextView 被套成 Holo 按钮（可聚焦/可点击）；当天在 H1 真机验证通过 |

> 早期内部称呼里的 v1/v2/v4 已废弃：v1 → v1.0.0，v2 → v1.1.0，v4 → v1.2.0。
> 当时的 v3 是一次未生效的中间构建（只改默认画布值、被配置覆盖），没有单独发布。

## 详细过程

- **2026-10-20 晚 → 10-21 凌晨（阶段一，v1.0.0）**：解包官方包，处理 Dalvik 校验器/
  API 缺失/服务端签名，做到能启动、过鉴权、登录、片库与海报墙正常。会话因宿主 shell
  故障中断。
- **2026-10-21 白天（阶段一收尾）**：继续修补，装机后确认 `libmmkv` 等原生库的缺符号
  问题用 `libcompatshim.so` 解决；应用启动到媒体库。
- **2026-10-21 晚（阶段二，v1.1.0）**：点播放崩溃 → 定位到 `libvlc.so` 缺 28 个 libc
  符号 → 自编 `libcompat.so` + NEEDED 原位替换 → 播放打通；补 `SurfaceControl`/
  `AudioDeviceCallback`/`getVideoCapabilities`/`A11yCompat`；真机验证解码、出声、暂停、
  续播、选集。
- **2026-10-22（阶段三，v1.2.0）**：真机反馈播放时电视上大面积黑、只有进度条/音量浮层处
  露出画面，而 `screenrecord` 抓帧完整 → 确认 `screenrecord` 走虚拟显示 GPU 合成，
  不代表电视 HWC/OSD 输出；播放器用 `TextureView` 把视频画进应用窗口，视频区域不随帧
  上屏。画布改 `SurfaceView`（独立 HWC 图层）后恢复；补丁见 `patches/03-display/`。
- **2026-10-23（阶段四，v1.3.0）**：真机反馈「画面花 + 卡顿」「片库点视频无法观看，
  只能从最近观看进入」。代码定位到三处：
  ① 服务端 `play_params` 的 `renderer` 可能为 `soft_gles2`，客户端据此加
  `--vout=gles2 --glconv=none`，强制软解 + 无色彩转换；改为固定 `direct`，
  并忽略服务端 `decoder_score_list`，保留内置 OMX 硬解优先级。
  ② 详情页播放按钮在 `MediaFile` 非空时走 `PlayerActivity.a.c(...)`，与最近观看的
  `a.e(File)` 不同；改为有 `File` 一律走 `a.e(File)`。
  ③ 片库 `OtherCover` 选择器原本按行类型决定「直接播/进详情」，改为只要
  `getFile() != null` 就直接播。
  真机进一步确认「点视频没反应」其实是**详情页在 API19 上直接崩**：
  `BottomSheetBehavior` 的 `MotionCompat` 调用漏了 float 常量（`VerifyError`）、
  SDK<30 的 insets 动画回调 `new-instance o0.r0$c$a`（`NoClassDefFoundError`）、
  `j5/b` 把 String 当 Path、以及 `ic_chevron_down` / `crew_empty_dark` 等
  vector drawable 在 4.4 上无法加载。v1.3.0 补回常量、跳过 API21 分支、
  把 chevron 换成 PNG、给 `ResCompat` 加 `VectorDrawableCompat` 回退。
  补丁见 `patches/04-fixes/`；API19 模拟器上关键类已通过 Dalvik 校验。
  **H1 真机复验（2026-10-24）**：片库点海报 → 详情页正常打开；4K H.264
  可播放，`screenrecord` 抓帧画面正常、无花屏；但 VLC 仍走 FFmpeg 软解
  3840×2160（CPU 约 78%），4K 卡顿。H1 有 `OMX.hisi.video.decoder.avc`
  硬解，但 VLC 3.0.21 在 API19 上未接管 MediaCodec（强制
  `--mediacodec` / `--codec=mediacodec,avcodec` 均无效）。音频解码开销小，
  所以“声音流畅、视频卡”。4K 建议切 1080p 版本；要 4K 硬解需换播放器或盒子。
- **2026-10-24 → 10-26（阶段五，v1.4.0）**：用户反馈“解码还是有问题、播放特别卡”，
  并提示“我在当贝装过高版本 VLC，可以把包里的 VLC 换成支持 4.4 的高版本”——这条线索
  推翻了一个关键误判：此前看 `media_codecs.xml` 只有 OMX.google 就认为本机 MediaCodec
  摸不到硬解，实测官方 VLC 3.6.2 在同机直接拉起 `OMX.hisi.video.decoder.avc`
  （4K 解码 CPU 约 2%）。4.4 的 MediaCodec 会动态枚举 OMX IL 组件，配置文件不是全量清单。
  方案定稿：把 APK 内的 `libvlc.so`/`libvlcjni.so`/`libc++_shared.so` 换成官方 3.6.2
  的构建，并在 Java 层补齐 9 处接口差异（4 个 Java→native 改桩、3 个日志 native 改桩、
  `Media.createStatsFromNative` 加官方签名桥接、`AWindow.setBuffersGeometry` 补真实
  实现；AWindow 的两个 native 回调必须保持 native——官方用 RegisterNatives 动态绑定）。
  另修 `getDecoderFromDevice`/`getMediaCodecModule` 的 API19 判级 bug、强制
  `--vout=android-opaque`（官方自动选 gles2 在本机 HWC 黑屏）、补 `o0.o` 的
  `NoSuchMethodError` catch（Dalvik 触摸崩溃）。真机实测 1080 级内容硬解接管、
  CPU 约 10%，画面正常；**4K 能硬解但显示黑屏**（海思 avc 组件自报上限
  1920×1088 + 4K RGBX 显示池超内存），临时办法是清晰度切非“原画”。
  完整证据链见 [troubleshooting.md](troubleshooting.md) 的 v1.4.0 一节，
  补丁见 `patches/05-engine-swap/`。

- **2026-10-26 → 10-27（阶段六，v1.5.0）**：用户反馈清晰度/字幕/音轨都用不了。真机取证：
  ① 官方引擎下 `getAudioTracks` 正常返回 2 条（`Chinese - [Chinese]` ×2），但
  `TrackDescription` 构造把官方传入的裸名称当 JSON 解析，异常被 catch 后
  name/desc/lang 全空，UI 只剩「音轨 N」；② 选项面板的类别行展开高度用「父行当前高 +
  网格当前高」计算，少算约 20px，展开的「清晰度」压住「字幕/音轨」标题，焦点搜索在
  「字幕 ↔ 原画」之间死循环；③ 面板网格还被 80dp topMargin 推到底部屏幕外，
  「音轨」行不可达；④ 折叠行只设 alpha=0，占位按钮仍可抢焦点。
  修法：TrackDescription 纯文本回退（name/desc 用裸名称）；选项网格 topMargin→0；
  类别行展开改为 WRAP_CONTENT + VISIBLE、bind 时强制展开、标题打 `p0$b` tag；
  占位按钮与选项网格不可聚焦。H1 实测：面板里「清晰度→字幕→音轨」可依次下移，
  音轨两项可聚焦，选中第二轨出现勾选并关闭面板。补丁见 `patches/06-tracks/`。

- **2026-12-05（阶段七、八，v1.5.1）**：用户反馈多季剧集点「第X季」退回主界面、
  主界面右上角按钮聚焦时图标消失。前者是选季弹窗条目用 `android:background` 引
  `<vector>`（4.4 不认识，inflate 即崩）加上 `showAsDropDown(rootView)` 在 4.4 上把
  弹窗放到屏幕外；后者是上游 `TintCompat` 在 SDK < 21 是空实现，`app:tint` 不生效，
  白底白图标。两个 vector 换 PNG、弹窗改 `showAtLocation(0,0)`、`app:tint` 交给
  `AppCompatImageHelper`。v1.5.1 起换了签名证书。详见 troubleshooting.md。
- **2026-12-13（阶段九，v1.5.2）**：用户反馈焦点能落到行标题、播放面板
  标题、封面下的剧名上，播放键/设置条目选中时是方块。当时盒子不在线，靠复用
  10-26 的真机 dump 定位：主界面 20 个 TextView 全是 `clickable=true focusable=true`，
  「最近观看」的实测尺寸 132×72 px 正好是 Holo 按钮样式算出来的值。根因是
  `Base.Widget.AppCompat.TextView` 的 parent 存成裸 ID `0x01030287`（API 21+ 的
  `Widget.Material.TextView`；官方包 minSdk 21，低版本变体在构建时被裁掉），4.4 上
  这个 ID 是 `Widget.Holo.Light.Button.Borderless`。从 v1.0.0 回编资源起就在，
  不是哪个阶段的补丁引入的。修法是 `resources.arsc` 里改两个 4 字节的 parent 字段，
  指向公开的 `Widget.TextView`。同类冲突还剩 77 处（含主题根没继承到框架基础主题），
  留待单独处理。补丁见 `patches/09-textview-style/`。
- **2026-12-13（v1.5.2 真机验证）**：盒子经网络 adb 接入（192.168.10.0/24，扫 5555 端口）。
  先在 v1.5.1 上用同一组按键留对照，再同签名覆盖成 v1.5.2 走完清单：主界面
  TextView 可聚焦 25/25 → 0/32，「最近观看」132×72 → 120×41 px；按「上」直接到工具栏，
  列表页进页面焦点在第一张封面（v1.5.1 是页面标题），面板的清晰度/字幕/音轨标题
  42 px 不可聚焦；倍速、音轨实际切换并还原，设置页开关逐个确认，`AndroidRuntime:E` 0 条。
  **四个反馈全部通过。**
- **2026-12-13（验证中新发现，未处理）**：对照时发现 v1.5.2 主页**向下**快按
  （间隔 ≤120ms）终点不稳：冷启动后向下连按 17 次里 7 次正确，5 次多走（都是 3 连按，
  走到了第 6 行），4 次少走，2 次焦点掉到整屏的列表容器上（没有高亮）。
  v1.5.1 上同样的连按每次都准。间隔 ≥150ms、向上连按、行内左右、列表页都准确。
  读 dpadrecyclerview 1.3.0 源码能确认的部分：列表滚动进行中的按键不转移焦点，
  而是被缓存成「待处理滚动」（默认最多 10 步）。两个库开关的实测结果和这条路径吻合。
  缓存的步数为什么会算错、v1.5.1 为什么不乱、焦点为什么掉到容器上，这三点没有查清。
  推断官方版（API 21+ 上 TextView 同样不可聚焦）走的是同一条路径，但没有在其他设备上验证。
  两个缓解方案在真机试过：关闭主页列表的滑动对齐（连按 18/18 正确，代价是行间没有
  滑动动画）、滚动中不缓存按键（不多走，但快按只前进 2 行）。
  用户试用 v1.5.2 后反馈正常，两个方案暂不采用，v1.5.2 作为当前推荐版本。
  两个方案的构建脚本放在 `experimental/`（试验方案，不属于发布版本）。

## 阶段一（v1.0.0）验证数据（供参考）

- 全类校验：16,784 个类中 16,732 通过；剩余 52 个是引用缺失 API 的软失败
  （Sentry/VLC/Conscrypt 内部类，只有相应代码路径执行才会触发）。
- 校验工具：自制的 `AllProbe` 走 `dalvikvm -classpath n1.jar:n2.jar:n3.jar:n4.jar AllProbe`
  （每个 jar 里放一个 dex）。注意大 dex 一次跑会 OOM，需分 dex 跑，且跨 dex 引用会误报。

## 阶段一流水线（已实现过的部分）

1. `minSdk 21→19`；`leanback`/`television` 的 `required=false`。
2. 注入 legacy MultiDex 1.0.3：`attachBaseContext` 里 `super` 之后立即 `install`。
3. Application 崩溃历史方法（API30 `ApplicationExitInfo`）桩化；`onTerminate` 桩化。
4. 密度钩子搬到 `compat/DpiHookCompat.apply()`，主 dex 反射延后调用。
5. BouncyCastle append 小工具内联。
6. R8 超类构造器模式全局修复（三类形态，约 5000+ 处）。
7. `android.os.BaseBundle` → `android.os.Bundle`（144 处）。
8. 移除两个 Sentry Provider。
9. dex 均衡：`com/netease/filmlytv/model` 挪到 classes3（主 dex < 64K）。
10. 资源名 `$` 前缀改名（aapt 限制）。
11. 5 个原生库 `__read_chk` → `read`（dynstr 等长改名）。
12. `libcompatshim.so`（getpagesize/rand/strtof/truncate64/…）并通过动态标签注入 NEEDED。
13. 服务端 `getSecretKey`/`getNativeAPI` 改 Java 实现，密钥硬编码为官方证书派生值。

> 其中 1/3/4/5/6/7/8/9/10/12 的后半段的自动化脚本没有保留下来（见 build.md 的说明），
> 文档里保留了做法与关键参数，足够重写。

## 阶段二（v1.1.0）验证数据

- 设备：当贝 H1（Hi3798MV310 / Android 4.4.2 / armeabi-v7a）。
- `libvlc.so` 37.8MB，`libvlcjni.so` 75KB；两者均加载成功。
- 解码：H.264 1080p，约 25fps，日志按帧输出。
- 音频：`dumpsys media.audio_flinger` 显示 44.1kHz 立体声 active track。
- 交互：暂停/继续、双击返回、续播、选集（1-15/16-30 分页）均验证。
- 画面：当时用 `screenrecord` 截图判断"视频层已上屏"——**这个判断方法是错的**：
  `screenrecord` 走虚拟显示 GPU 合成，和电视 HWC/OSD 输出不是一条路。阶段三就是因此在
  真机上暴露了黑屏问题（见 `docs/troubleshooting.md`）。
