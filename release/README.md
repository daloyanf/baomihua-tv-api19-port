# 发布说明

当前最新：**v1.5.2**（2026-12-13）

| 版本 | 日期 | 阶段 | 状态 |
| --- | --- | --- | --- |
| [v1.5.2](#v152--textview-默认样式焦点落到标题上2026-12-13) | 2026-12-13 | TextView 默认样式 | 最新 |
| [v1.5.1](#v151--换季弹窗与右上角图标2026-12-05) | 2026-12-05 | 换季 / 图标 | 历史 |
| [v1.5.0](#v150--清晰度字幕音轨菜单2026-10-27) | 2026-10-27 | 轨道菜单 | 历史 |
| [v1.4.0](#v140--换官方-vlc-引擎接海思硬解2026-10-26) | 2026-10-26 | 硬件解码 | 历史 |
| [v1.3.0](#v130--播放渲染--点击播放修复2026-10-23) | 2026-10-23 | 播放修复 | 历史 |
| [v1.2.0](#v120--画面显示修复2026-10-22) | 2026-10-22 | 画面显示 | 历史 |
| [v1.1.0](#v110--播放链路打通2026-10-21) | 2026-10-21 | 播放链路 | 历史 |
| [v1.0.0](#v100--api19-引导2026-10-21) | 2026-10-21 | API19 引导 | 历史（不可正常播放） |

---

## v1.5.2 — TextView 默认样式（焦点落到标题上）（2026-12-13）

> **状态：2026-12-13 已在 H1 真机验证**，用户反馈的四个焦点问题全部修复。
> 验证时另发现一项限制（主页向下快按的终点不稳），本版没有处理，
> 详见下面的「已知限制」。用户试用本版后反馈正常。完整对照数据见
> [`patches/09-textview-style/README.md`](../patches/09-textview-style/README.md)。

| 项目 | 内容 |
| --- | --- |
| 文件 | `baomihua-tv-2.6.22-api19-1.5.2.apk` |
| 大小 | 33,691,999 字节 |
| sha256 | `afbd75f0be2cfb152d27449cff7df6123294b9f041f117d785eca959f788e9bd` |
| 基于 | v1.5.1（只补丁 `resources.arsc`：两个 4 字节的 parent 字段，dex 不动） |
| 签名 | 与 v1.5.1 相同（证书 SHA-256 `ca411cf8…`），可直接覆盖安装，登录态和缓存保留 |

### 这个版本做了什么

- **遥控器焦点不再落到标题上**。4.4 上每一个 TextView 都被套成了 Holo 按钮样式
  （可聚焦、可点击）：官方包把 TextView 默认样式
  （`Base.Widget.AppCompat.TextView`）的 parent 存成裸 ID `0x01030287`，
  在 API 21+ 是 `Widget.Material.TextView`，在 4.4 上却是
  `Widget.Holo.Light.Button.Borderless`。表现为焦点能移到主界面的行标题
  （最近观看 / 电影 / 电视剧…）、播放面板的清晰度/字幕/音轨标题、封面下的剧名上，
  详情页的时长等标签也能抢焦点，落到屏幕边缘被裁切的标签上时看起来像丢了焦点。
  本版把这个 parent 改回公开的 `Widget.TextView`。
- **文字尺寸和位置回到官方布局**：TextView 不再被撑到最小 64×48dp、不再多 4dp
  左右内边距，没写 gravity 的文字从居中变回左对齐（行标题矮一截，封面剧名靠左）。
- **播放器控制条上的标签**（选集 / 清晰度 / 字幕 / 音轨…）不再能单独聚焦：它们在布局和
  代码里都没设过可聚焦，之前能用遥控器选中是同一个 bug 的副作用。按「下」打开面板的
  用法不变。
- 新增 `tools/audit-style-parents.py`：列出 APK 里每个 style 的框架 parent 在 4.4 上
  是什么，用来排查同一类 ID 冲突。

### 已知限制

- **聚焦时的白色实心块是官方样式**（播放键、设置条目的 `state_focused` 填充色就是
  白），不是 bug。官方版另有 1.05 倍放大，挂在 `android:stateListAnimator` 上，
  是 API 21 属性，4.4 忽略。
- **同类 ID 冲突还有 77 处**，本版没动。其中影响面最大的是主题根：应用主题在 4.4 上
  没有继承到框架基础主题，应用自己没覆盖的 `?android:attr/…` 都解析不到
  （见 [docs/api19.md](../docs/api19.md) 的「资源层」一节）。
- **主页上快速连按「下」，终点可能不准**。相邻两次按键间隔约 120ms 以内时，有时多走
  （3 下走到第 6 行）、有时少走，偶尔焦点会落到屏幕上没有任何高亮的地方。
  间隔 150ms 以上的单次按键、向上连按、行内左右、其他页面都不受影响。
  按住不放的 6 次测试里焦点都留在条目上，但主页只有 6 行、一按就到底，
  这不能说明按住时步数是准的。v1.5.1 没有这个现象。
  两个缓解办法都已在真机上试过，但各有代价，本版没有采用：
  关闭主页行间的滑动动画（连按全部正确），或者滚动中忽略新按键（不多走，但快按
  只前进 2 行）。数据和取舍见
  [`patches/09-textview-style/README.md`](../patches/09-textview-style/README.md)；
  想自己试的话，构建脚本在 [`experimental/`](../experimental/README.md)，
  那里的内容不是发布版本。
- 4K 显示黑屏、设置→缓存大小 / 外置存储选择的 vector 隐患与 v1.5.1 相同。

### 真机验证（H1，2026-12-13）

先在 v1.5.1 上用同一组按键留对照，再同签名覆盖安装成 v1.5.2，逐项抓 `uiautomator dump`：

| 项 | v1.5.1 | v1.5.2 |
| --- | --- | --- |
| 主界面可聚焦的 TextView | 25 / 25 | 0 / 32 |
| 「最近观看」标题 | 132×72 px | 120×41 px |
| 第一行海报按「上」 | 焦点落到行标题 | 直接到工具栏 |
| 电视剧列表进页面时的焦点 | 页面标题 | 第一张封面 |
| 播放面板的清晰度 / 字幕 / 音轨标题 | 可聚焦 | 不可聚焦 |
| 详情页播放键 | — | 一次确定即起播，旁边的标签不可聚焦 |
| 设置页可聚焦的 TextView | — | 0 / 14 |

播放面板里倍速（1.0 → 1.25 → 1.0）和音轨（第 1 ↔ 第 2 条）实际切换成功并还原；
设置页「启用播放缓存」「音频直通模式」开关即时生效；`logcat` 的 `AndroidRuntime:E` 0 条。
主页向下快按的问题见上面的「已知限制」。

最快的判据：

```bash
adb install -r baomihua-tv-2.6.22-api19-1.5.2.apk
timeout 10 adb shell uiautomator dump /sdcard/ui.xml && adb pull /sdcard/ui.xml
grep -o '<node[^>]*class="android.widget.TextView"[^>]*>' ui.xml | grep -c 'focusable="true"'
# 主界面应为 0（v1.5.1 是全部 TextView 都为 true）
```

---

## v1.5.1 — 换季弹窗与右上角图标（2026-12-05）

| 项目 | 内容 |
| --- | --- |
| 文件 | `baomihua-tv-2.6.22-api19-1.5.1.apk` |
| 大小 | 33,691,999 字节 |
| sha256 | `fab099e5390b714dfbe9c33b0094be1bc2b39e09dacb8137141fbc72feb34fff` |
| 基于 | v1.5.0（补丁 `resources.arsc` + 2 个 drawable、`classes.dex` 的 `c8/d` 与 `o/n`） |
| 签名 | **新证书**（`CN=walldav, OU=yan, O=yanfist, L=CN`，SHA-256 `ca411cf8…`）——与 v1.0.0~v1.5.0 的证书**不是同一把**，必须先卸载旧包再装 |

> ⚠️ 旧签名密钥 `walldav.jks` 在系统重装时丢失（`~/.android-keys/` 整个没了），
> 新包用重新生成的密钥库签名。Android 不允许不同签名覆盖安装，所以升级 v1.5.1
> 需要**先卸载** v1.5.0（登录态和本地缓存会丢，需重新扫码登录）；之后 v1.5.1 及
> 以后用新证书的包可以互相覆盖安装。v1.0.0~v1.5.0 那些旧包不能再覆盖新包。

### 这个版本做了什么

- **换季不再退回主界面**（两个叠加问题）：
  - 选季弹窗条目布局用 `android:background` / `android:src` 直接引用 `<vector>`
    （`ic_right_arrow`、`ic_checked_default`），API 19 框架 `Resources` 不认识
    `<vector>`，RecyclerView 一 inflate 条目就抛 `Resources$NotFoundException`，
    进程崩 → 回到主界面。改为同尺寸 PNG（资源 ID 不变）。
  - 弹窗用 `showAsDropDown(anchor.getRootView())` 显示，API 19 上不看
    `mOverlapAnchor`、也不做屏幕内钳制，MATCH_PARENT 的窗口被放到 `y=1080`，
    整块在屏幕外（弹窗「没出来」）。改为 `showAtLocation(rootView, 0, 0, 0)`。
- **主界面右上角按钮聚焦时图标不再消失**：上游的 `TintCompat` 在 SDK < 21 是空实现，
  4.4 上 `app:tint` 完全不生效，图标保持白色，聚焦时背景变白 → 白底白图标。
  改为在 4.4 上把 tint 交给 `AppCompatImageHelper`，按焦点状态重算颜色
  （聚焦 = 白底 + 深色图标）。

### 真机验证（H1，2026-12-05）

- 《西游记》详情页点「第X季 ▴」：弹出两季列表（第 1 季带蓝色对勾），下键选
  「第 2 季」确定 → 弹窗关闭，标题变「西游记 第 2 季 天地争霸美猴王」，
  选集列表换成该季 42 集；单季的《仙剑奇侠传》也能弹出并正常关闭；
  `AndroidRuntime:E` 无输出。
- 主界面工具栏：焦点落在人像 / 铅笔按钮上时是「白底 + 深色图标」，图标清晰可见；
  离开焦点回到「灰圆底 + 白图标」。

### 已知限制

- 4K 显示黑屏与 v1.4.0 相同。
- 设置→缓存大小、外置存储选择两页仍有同类 vector 隐患（未处理，见
  `patches/07-season-popup/README.md`）。

---

## v1.5.0 — 清晰度/字幕/音轨菜单（2026-10-27）

| 项目 | 内容 |
| --- | --- |
| 文件 | `baomihua-tv-2.6.22-api19-1.5.0.apk` |
| 大小 | 33,820,535 字节 |
| sha256 | `2bec195604ea9597d138e4f7f704e08df310ec2238c12837276d2b12c5c20511` |
| 基于 | v1.4.0（补丁 `classes.dex` / `classes3.dex`） |
| 签名 | 与 v1.4.0 相同（`CN=walldav`），可直接覆盖安装，登录态和缓存保留 |

### 这个版本做了什么

- **轨道名恢复**：官方 JNI 传的是纯文本（`Chinese - [Chinese]`），v1.4.0 按 JSON 解析
  后名称全空。本版在解析失败时回退用纯文本填 name/desc。
- **选项面板可导航**：所有类别行改为常展开（清晰度→字幕→音轨→倍速…），
  按「下键」可逐行走完；选项网格与标题不再互相压住、不再被推出屏幕。
- **字幕/音轨可切换**：焦点可落到轨道按钮，左右键选、确定键切换；选中后面板自动关闭。
  占位按钮（「暂无」）不可聚焦，避免焦点被抢。

### 真机验证（H1，2026-10-27）

- 《逃学威龙》MKV：音轨两项显示 `Chinese - [Chinese]`，选中第二项出现蓝色勾选并关闭面板；
- 该片无字幕轨，字幕行显示「暂无」；字幕枚举/切换与音轨同一条链路，
  但手头没有带字幕轨的测试片源，未做实际切换验证；
- 清晰度只有「原画」——WebDAV/夸克直挂没有转码档，不是菜单故障。

### 已知限制

- 清晰度选项由片源决定：WebDAV/夸克直挂只有原画；115/123/Emby 转码才有非原画档。
- 4K 显示黑屏与 v1.4.0 相同。

---

## v1.4.0 — 换官方 VLC 引擎接海思硬解（2026-10-26）

| 项目 | 内容 |
| --- | --- |
| 文件 | `baomihua-tv-2.6.22-api19-1.4.0.apk` |
| 大小 | 33,820,535 字节 |
| sha256 | `5d06094db36a55e971600b8c84db2724bff8367fae38c1c680a2967dfa867bcc` |
| 基于 | v1.3.0（换 `libvlc.so`/`libvlcjni.so`/`libc++_shared.so`，补丁 `classes.dex`/`classes3.dex`） |
| 签名 | 与 v1.3.0 相同（`CN=walldav`），可直接覆盖安装，登录态和缓存保留 |

### 这个版本做了什么

- **换播放引擎接硬解**：爆米花自带的 libvlc 是网易自编译版，其 mediacodec 在 API19 上
  初始化失败（ndk/jni 变体都挂），播放恒走 libavcodec 软解（1440 级内容 CPU 57~76%）。
  本版换成官方 VLC 3.6.2 的同版本内核，实测能拉起 `OMX.hisi.video.decoder.avc`，
  播放中 CPU 约 10%。
- **修触摸崩溃**：Dalvik 对缺失接口方法抛 `NoSuchMethodError`，androidx 只 catch 了
  `AbstractMethodError`，任何触摸/飞鼠点击都会闪退（v1.3.0 起潜伏）。
- **显示路径固定** `--vout=android-opaque`：官方引擎自动选 `gles2`，其 GL 层在本机
  HWC 上合成不了（黑屏）。

### 已知限制

- **4K（3840×2160）显示黑屏**：解码能硬解，但海思 H.264 硬解组件自报上限
  `1920×1088`，且 4.4 的旧 vout 分配 4K 缓冲池超出内存。临时办法：
  播放器「清晰度」切非「原画」档。
- **音轨/字幕菜单**：官方与 fork 的轨道描述协议不同（JSON vs 裸字符串），
  菜单枚举抛 `JSONException`（非致命，不影响播放）。**v1.5.0 已修**。

### 验证要点（H1 真机）

- `logcat | grep HIOMX_CORE` 应见 `OMX.hisi.video.decoder.avc` + `Init OMX component`
- 播放中 `top` 里 `com.netease.filmlytv` CPU 约 10%，画面以电视实际输出为准

---

## v1.3.0 — 播放渲染 / 点击播放修复（2026-10-23）

| 项目 | 内容 |
| --- | --- |
| 文件 | `baomihua-tv-2.6.22-api19-1.3.0.apk` |
| 大小 | 33,774,309 字节 |
| sha256 | `c0023b71a19167875b824044598cf215b847137d810559fe17bb934a8de3c886` |
| 基于 | v1.2.0（替换 `classes.dex` / `classes3.dex`，另换一个 drawable） |
| 签名 | 与 v1.2.0 相同（`CN=walldav`），可直接覆盖安装 |

### 这个版本做了什么

- **花屏 + 卡顿**：服务端 `play_params.renderer` 可能是 `soft_gles2`，客户端据此
  加 `--vout=gles2 --glconv=none`，强制软解且不做色彩转换。v1.3.0 固定
  `renderer=direct`，忽略服务端 `decoder_score_list`，并过滤服务端
  `extra_options` 里的 `--vout=` / `--glconv=` / `--no-mediacodec` / `--codec=`。
- **详情页播放没反应**：有 `File` 时优先走 `PlayerActivity.a.e(File)`，与
  “最近观看”同一条路径；`MediaFile` 分支仅在没有 `File` 时使用。
- **片库点视频没反应**：`OtherCover` 带 `File` 时直接起播，不再绕详情页。
- **详情页在 API19 上直接崩**：修掉 `BottomSheetBehavior` 的 `VerifyError`
  （`MotionCompat` 漏 float 常量）、`o0.r0$c$a` 的 `NoClassDefFoundError`、
  `j5/b` 的 Path/String 类型错误；并把 `ic_chevron_down` 改成 PNG、
  给 `ResCompat` 加 vector 回退（`crew_empty_dark` 等 Glide 占位图）。

### 验证（H1 真机，2026-10-24）

- 片库点海报 → 详情页正常打开（不再 VerifyError/闪退）；
- 4K H.264 片源可播放；`screenrecord` 抓帧画面正常，**无花屏**；
- 该 4K 片源 VLC 仍走 **FFmpeg 软解 3840×2160**（CPU 约 78%），所以 4K 会卡顿。
  H1 的 `OMX.hisi.video.decoder.avc` 存在，但 VLC 3.0.21 在 API19 上没接管
  MediaCodec（强制 `--mediacodec` / `--codec=mediacodec,avcodec` 均无效）。
- 声音流畅、视频卡是预期的：音频解码开销小，4K 软解是瓶颈。4K 建议切 1080p
  版本；要 4K 硬解需要换播放器（ExoPlayer）或新盒子。
- 部分“最近观看”报“网络异常…WebDAV 地址正确”，是片源不可达，与补丁无关。

> API19 x86 模拟器另外验证了 `BottomSheetBehavior` / `SideSheetBehavior` /
> `j5.b` / `o0.r0$c` / `ResCompat` / `h7.e0` / `adapter.cover.a$a` /
> `PlayerActivity` / `h`（VlcPlayerImpl）的 Dalvik 类校验全部通过。

## v1.2.0 — 画面显示修复（2026-10-22）

| 项目 | 内容 |
| --- | --- |
| 文件 | `baomihua-tv-2.6.22-api19-1.2.0.apk` |
| 大小 | 33,774,309 字节 |
| sha256 | `20eba1436c5c71dc7a8d76a1f56431004a1067fa82a779e1ce139ee82bb57d51` |
| 基于 | v1.1.0（只替换 `classes.dex`） |
| 适用 | Android 4.4+ / armeabi-v7a（真机验证：当贝 H1，Android 4.4.2） |
| 签名 | 自签名（与官方不同，安装前需卸载官方版） |

### 这个版本做了什么

- 修复真机「播放时电视大面积黑、只有进度条/音量浮层处露出画面」：
  播放画布从 `TextureView` 改成 `SurfaceView`，视频走独立 HWC 图层。
- 两处画布类型同时改：`IPlayer$Param` 默认值 + `IPlayer$b.a()`
  里 `PlayParams.getView()` 的覆盖点（只改前者会被覆盖回 `textureView`）。
- 其余与 v1.1.0 完全一致（解码、音频、续播、选集都不变）。

### 验证

- `uiautomator dump` 出现 `surface_video`；
- `dumpsys SurfaceFlinger` 出现独立 `SurfaceView` 图层（1920x1080、RGBX_8888、
  HWC overlay），缓冲队列随播放轮转；
- 控制条弹出时 UI 与视频叠层正常。

---

## v1.1.0 — 播放链路打通（2026-10-21）

| 项目 | 内容 |
| --- | --- |
| 文件 | `baomihua-tv-2.6.22-api19-1.1.0.apk` |
| 大小 | 33,774,309 字节 |
| sha256 | `3a1f4973bbc3f2e8e74e35a5e36b36b35870b55fc4a014851f9dbdeb6bd6a662` |
| 基于 | v1.0.0 |
| 适用 | Android 4.4+ / armeabi-v7a（真机验证：当贝 H1，Android 4.4.2） |
| 签名 | 自签名（与官方不同，安装前需卸载官方版） |

### 这个版本做了什么

- 原生库：`libcompat.so` 补齐设备 libc 缺失的 28 个符号；`libvlc.so` 的 NEEDED
  `libstdc++.so` 原位替换为 `libcompat.so`。
- 播放链路 API 兜底：`AudioDeviceCallback`、`getVideoCapabilities`、
  `SurfaceControl.reparent`、无障碍 `A11yCompat`。
- 播放打通：`libvlc`/`libvlcjni` 加载、H.264 解码、44.1kHz 音频、进度推进、
  暂停/继续、续播、选集。

### 已知问题

- 电视端画面可能大面积黑（v1.2.0 修复）。
- 字幕、音轨菜单未逐项验收（VLC 轨道枚举本身已跑通）。**v1.5.0 已修**。

---

## v1.0.0 — API19 引导（2026-10-21）

| 项目 | 内容 |
| --- | --- |
| 文件 | `baomihua-tv-2.6.22-api19-1.0.0.apk` |
| 大小 | 33,778,331 字节 |
| sha256 | `5fd017ec98acdba33ba98f44779c43adce68411f61297c61a755f9ce66e28ee2` |
| 基于 | 网易爆米花 TV 2.6.22（versionCode 1390） |
| 适用 | Android 4.4+ / armeabi-v7a（真机验证：当贝 H1，Android 4.4.2） |
| 签名 | 自签名（与官方不同，安装前需卸载官方版） |

### 这个版本做了什么

- API 19 引导：minSdk、MultiDex、R8 构造器修复、`BaseBundle`、Sentry 移除、GCM 参数等。
- 服务端鉴权改为 Java 实现，密钥固定为官方证书派生值（重签后仍能过鉴权）。
- 原生库缺符号用 `libcompatshim.so` 兜底。

### 状态

- 可安装、启动、扫码登录、加载片库/海报墙。
- **不能正常播放**（点击播放崩溃），仅作为阶段二的基础包与历史存档。

---

## 安装

```bash
# 装过官方版，或 v1.5.0 及更早的适配包：必须先卸载（签名不同，直接 -r 会失败）
adb uninstall com.netease.filmlytv
adb install baomihua-tv-2.6.22-api19-1.5.1.apk

# 已经是 v1.5.1 或更新的适配包：同签名，直接覆盖升级，登录态和缓存保留
adb install -r baomihua-tv-2.6.22-api19-1.5.2.apk
```

首次启动需要手机扫码登录；登录态、片库缓存在重装同签名包时会保留。

## 声明

仅供学习与研究使用，请支持正版。网易爆米花及其资源的版权归原权利人所有；
本包由使用者自行构建与分发，作者不对使用后果负责。
