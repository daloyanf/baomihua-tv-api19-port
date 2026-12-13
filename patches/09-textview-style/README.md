# 阶段九：API19 上所有 TextView 都可聚焦/可点击（焦点落到标题上）

输入 v1.5.1，输出只改 `resources.arsc` 里两个 4 字节的字段，dex 不动。
真机证据见 [docs/troubleshooting.md](../../docs/troubleshooting.md) 的
「焦点落到标题上」一节。

> **状态：v1.5.2 已于 2026-12-13 在 H1 真机验证通过**（清单见文末）。
> 验证时另发现一个问题：主页上向下快按时终点可能不准（v1.5.1 上没有）。
> **本补丁没有处理**，数据和两个实测过的缓解方案见文末「验证中新发现」。

## 现象

用户反馈（v1.5.1，H1）：

1. 播放键、设置页的条目选中时是方块，选择过程有问题；
2. 播放时下拉选清晰度/字幕/音轨，焦点会落到这三个标题上；
3. 主界面可以把焦点移到「最近观看 / 电影 / 电视剧 / 动漫 / 综艺」这些行标题上；
4. 电视剧列表里移动时有时像丢了焦点，封面和剧名能被分开选中。

## 根因

主题里的 `android:textViewStyle` 指向 `Widget.AppCompat.TextView`，它的 parent 是
`Base.Widget.AppCompat.TextView`。官方包 minSdk 21，构建时这个样式只留下了
`-v21` 变体，parent 存的是**裸 ID** `0x01030287`：

```text
Base.Widget.AppCompat.TextView  parent = 0x01030287
```

公开（public）框架资源的 ID 各版本一致，私有样式的 ID 不保证。`0x01030287` 在
API 21+ 是 `android:Widget.Material.TextView`，在 4.4 上是另一个东西：

```text
0x01030287  Widget.Holo.Light.Button.Borderless     ← 4.4
              └ parent Widget.Holo.Light.Button
                  └ parent Widget.Button
```

于是 4.4 上每个 `TextView`（经 `MaterialComponentsViewInflater` 都是
`AppCompatTextView`，默认样式都走这条链）都继承了 Holo 按钮：

| 继承到的属性 | 值 | 后果 |
| --- | --- | --- |
| `focusable` / `clickable` | `true` | 标签成了焦点目标，会抢遥控器焦点和确定键 |
| `minWidth` / `minHeight` | 64dp / 48dp | 每个 TextView 至少 96×72 px |
| `paddingStart` / `paddingEnd` | 4dp | 文字左右各多 6px |
| `gravity` | center | 没写 gravity 的文字居中（官方是左对齐） |
| `textColor` / `textAppearance` | Holo 按钮的 | 只影响没写颜色/字号的 TextView |

上游代码没有对这些视图调 `setFocusable`，布局里也没有 `focusable` 属性。
这不是 v1.1~v1.5 各阶段补丁引入的：2026-10-26 的 v1.4.0 真机 dump 里就已经是这样，
它从 v1.0.0 回编资源起就存在。

## 证据（H1 真机 dump，`work/06-tracks/*.xml`）

- 主界面 20 个 `TextView` 全部是 `clickable="true" focusable="true"`，
  同一屏的 LinearLayout / ImageView 都是 `false`；
- 所有 dump 里拿到过焦点的视图，非交互标签占了大头：`options_title` 32 次
  （清晰度/字幕/音轨）、`album_name` 10 次（`home8.xml` 里「最近观看」是
  `focused="true"`），还有详情页的时长「1 小时 28 分钟」、简介、「相关演员」；
- 尺寸对得上 Holo 按钮样式：「最近观看」实测 132×72 px
  （20sp×4 字 = 120 + 左右 padding 6×2；48dp×1.5 = 72），「电影」被 `minWidth`
  撑到 96px（64dp×1.5）；
- 用 `aapt2 dump resources` 读出 `Base.Widget.AppCompat.TextView` 的 parent 是裸 ID
  `0x01030287`；用 SDK 的 android-19 框架资源重新编译得到 4.4 的完整样式 ID 表，
  `0x01030287` = `Widget_Holo_Light_Button_Borderless`。

## 修法

`patch_textview_style.py` 把 `resources.arsc` 里 `Base.Widget.AppCompat.TextView`
所有配置变体（默认 + v23）的 parent 字段从 `0x01030287` 改成 `0x01030022`
（`android:Widget.TextView`，API 1 起公开、各版本同 ID）：

```text
+695096  (default)  0x01030287 -> 0x01030022
+764500  (v23)      0x01030287 -> 0x01030022
```

原位改 4 字节 ×2，不重编资源，资源 ID、布局、代码都不动（和 07 换 drawable
路径是同一类补丁）。`build.sh` 用 aapt2 回读成品做落地校验。

`Widget.TextView` 在 4.4 上只有 `textAppearance=?attr/textAppearanceSmall` 和几个
文本选择手柄属性，没有 focusable / clickable / 尺寸 / 内边距。

## 装上后会跟着变的地方

这些都是回到官方布局，不是副作用：

- **行标题、面板标题、封面下的剧名/评分、详情页的标签**不再能聚焦，遥控器只在
  海报、按钮、选项之间移动；
- **文字尺寸和位置**：TextView 不再被撑到 48dp 高、不再多 4dp 左右内边距，
  没写 gravity 的文字从居中变回左对齐。主界面行标题会矮一截（72px → 41px，实测），
  行与行之间更紧凑；封面剧名靠左。
- **飞鼠/触摸**：标签不再吞点击事件，点击会落到它所在的整行/整个卡片上。
- **播放器控制条上的标签**（选集 / 清晰度 / 字幕 / 音轨 / 倍速 / 画面比例 / 设置）
  不再能单独聚焦。它们在布局和代码里都没设过可聚焦，之前能用遥控器选中是同一个
  bug 的副作用（dump 里也被撑到 96×72 px）。官方行为是按「下」打开面板来选。
  如果你依赖先选中标签再跳到对应类别，需要另外给这 7 个 TextView 显式加
  `focusable`，本补丁没有做。

## 这个补丁不解决的

- **聚焦时的白色实心块是官方样式**，不是 bug：播放键（`bg_filled_button`）和
  设置条目（`bg_list_setting_item`）的 `state_focused` 填充色就是 `primary` = 纯白，
  配深色文字。官方版另有 1.05 倍放大，挂在 `android:stateListAnimator` 上，
  是 API 21 属性，4.4 忽略，所以 4.4 上是「直接变白」而不是「放大着变白」。
  这个补丁改掉的是播放键、设置条目**里面的文字**也能抢焦点和确定键的问题。
- **同类 ID 冲突还有 77 处**。`tools/audit-style-parents.py` 扫 v1.5.2：APK 引用的
  87 个框架样式 parent 里，10 个是公开样式（稳定），77 个是私有样式、在 4.4 上
  指向别的样式。其中影响面最大的是**主题根**：

  ```text
  Platform.V21.AppCompat        parent = 0x0103022e   4.4 上是 Preference.RingtonePreference
  Platform.V21.AppCompat.Light  parent = 0x01030241   4.4 上是 Widget.TextSelectHandle
  ```

  4.4 上应用主题没有继承到框架基础主题（`Theme.Holo` / `Theme.Holo.Light`），
  应用主题没显式覆盖的 `?android:attr/…`（`textColorPrimary`、`textAppearance*`、
  `selectableItemBackground`、`windowAnimationStyle` 等）都解析不到。
  这一处牵涉的属性很多（约 150 个框架主题属性会一起生效），需要真机逐页验证，
  v1.5.2 已验收，这一项仍待单独处理。
  其余多是 `Base.TextAppearance.AppCompat.*` / `Base.Widget.AppCompat.*` 指到了
  无关样式（如 `Base.TextAppearance.AppCompat` → `Animation.TypingFilter`），
  应用自己的样式基本都覆盖了字号和颜色，暂未发现可见影响。
- **v1.5.0 的面板补丁**（06）当时把「焦点经过标题」当成正常路径，给标题打了
  类别 tag。根因修掉后标题不可聚焦，那段逻辑不再会被触发，留着无害。

## 构建

```bash
BASE=release/baomihua-tv-2.6.22-api19-1.5.1.apk \
OUT=release/baomihua-tv-2.6.22-api19-1.5.2.apk \
BUILD_TOOLS=$HOME/.local/share/android-sdk/build-tools/36.0.0 \
KS_PASS=$(cat ~/.android-keys/walldav.pass) \
./patches/09-textview-style/build.sh
```

只需要 python3 和 build-tools（zipalign / apksigner / aapt2），不需要 baksmali / smali。
脚本自带落地校验：aapt2 回读两个变体的 parent 都是 `0x01030022`，并确认签名
没有改动 `resources.arsc`。

与 v1.5.1 相比成品只有 `resources.arsc` 里 4 个字节不同（外加重新生成的签名文件），
证书与 v1.5.1 相同，可直接覆盖安装。

## 验证（H1 真机，2026-12-13，已通过）

流程：先在 v1.5.1 上用同一组按键留修复前的对照，再同签名 `adb install -r` 覆盖成 v1.5.2
（登录态保留），按清单走，每一步抓 `uiautomator dump`。v1.5.1 一栏里标「旧版 dump」的
来自 2026-10-26/27 的 v1.4.0 / v1.5.0 真机记录（同一个 bug，当时未修）。

```bash
adb install -r release/baomihua-tv-2.6.22-api19-1.5.2.apk
timeout 10 adb shell uiautomator dump /sdcard/ui.xml && adb pull /sdcard/ui.xml
# TextView 不应再可聚焦（详情页简介 desc 是布局里显式写了 focusable，属例外）
grep -o '<node[^>]*class="android.widget.TextView"[^>]*>' ui.xml | grep -c 'focusable="true"'
```

| 清单项 | v1.5.1（同一天同一台机器的对照） | v1.5.2 |
| --- | --- | --- |
| 主界面 TextView 可聚焦 | 25 / 25 | 0 / 32 |
| 「最近观看」「电影」标题 | 132×72、96×72 px | 120×41、60×41 px，左边缘 87px（= 58dp） |
| 第一行海报按「上」 | 焦点落到行标题「最近观看」 | 直接到工具栏按钮 |
| 连按两次「下」 | 先停在行标题「电影」上 | 直接到电影行海报 |
| 电视剧列表进页面的焦点 | 页面标题「电视剧」（102×72 px） | 第一张封面 |
| 列表页右 ×12 后的焦点 | 末列封面里的**评分文字**（`vote`） | 末列封面 |
| 列表页逐行下到底（5 行） | — | 焦点一直在封面，最后一项白框高亮 |
| 播放面板的清晰度 / 字幕 / 音轨标题 | 可聚焦（10 月的旧版 dump 里被聚焦过 32 次） | 42 px 高、不可聚焦 |
| 面板自上而下的焦点 | 经过标题 | 只有选项按钮：原画 → 音轨 → 倍速 → 画面模式 → 播放设置 |
| 详情页年份 / 时长标签 | 150×72、177×72 px，可聚焦（旧版 dump） | 29 px 高、不可聚焦 |
| 设置页 TextView | 没有在 v1.5.1 上抓取 | 14 个，0 个可聚焦 |

实际操作：

- 详情页一次确定即起播，退出后焦点回到播放键；
- 面板里倍速 1.0 → 1.25 → 1.0、《逃学威龙 3》音轨第 1 ↔ 第 2 条都切换成功（重开面板确认）；
- 设置页「启用播放缓存」同一行连按两次确定：开 → 关 → 开；「音频直通模式」打开后
  「兼容模式」条目随之可聚焦，关闭后恢复灰显；
- 连发按键（一次 `input keyevent` 里带多个键码）走主界面行内、列表页右 ×12 都准确；
- `logcat` 的 `AndroidRuntime:E` 0 条，应用进程没有 E 级日志。

## 验证中新发现：主页向下快按时步数不稳（v1.5.2 起才有）

主界面的纵向列表是 `DpadRecyclerView`（dpadrecyclerview 1.3.0），行内是 leanback 的
`HorizontalGridView`，列表页是 leanback 的 `VerticalGridView`。只有主页这个纵向列表
有下面的问题，而且只在**向下**、且相邻两次按键间隔约 120ms 以内时出现。

从冷启动（焦点在最近观看第一张）向下连按。主页共 6 行，依次是
最近观看、电影、电视剧、动漫、综艺、类型；精确的结果应该是「按下数 + 1」的那一行。
每例都重新冷启动，按键从内核输入层注入（`sendevent`），间隔可控。

| 用例 | v1.5.1 | v1.5.2 |
| --- | --- | --- |
| 2 连按，52ms | 停在「电影」标题 | 正确（电视剧） |
| 3 连按，间隔 0ms | 停在电影行海报 | 走到类型（多 2 行） |
| 3 连按，间隔 52ms | 同上，3 次都一样 | 3 次：2 次走到类型（多 2 行），1 次正确 |
| 3 连按，间隔 100ms | 同上 | 走到类型（多 2 行） |
| 3 连按，间隔 120ms | — | 3 次：2 次正确，1 次走到类型 |
| 3 连按，间隔 150 / 300 / 600ms | 同上 | 4 次全部正确 |
| 4 连按，52ms | — | 2 次都停在动漫（少 1 行） |
| 5 连按，52ms | — | 3 次：2 次**焦点掉到整屏的列表容器上（没有任何高亮）**，1 次停在动漫（少 2 行） |
| 到底后向上 3 连按，间隔 0 / 52 / 100 / 200ms | — | 4 次全部正确 |
| 按住 0.6s / 0.8s / 1s | 1s 到底部 | 6 次都到了综艺或类型，焦点在条目上 |

合计：v1.5.2 的 17 个向下连按用例里 7 个正确，5 个多走（全是 3 连按，走到了类型），
4 个少走，2 个焦点掉到整屏容器上。v1.5.1 的 8 个用例落点全都符合「每按一下移动一次焦点」：
2 下到电影标题，3 下到电影行海报，5 下到电视剧行海报（标题和海报交替），
间隔从 0 到 600ms 结果都一样。另有 1 次不在冷启动状态下做的 3 连按（0ms）只走到了电影行。

**关于原因，哪些是确认的、哪些不是**：

- 已确认（读 dpadrecyclerview 1.3.0 源码）：`FocusDispatcher.onInterceptFocusSearch` 在列表
  滚动进行中（`scrollState != IDLE`）不转移焦点，而是把这次按键记成一步「待处理滚动」
  （`PendingScrollMovements`，默认最多缓存 10 步），同时停掉当前的对齐滚动、
  起 `SearchPivotSmoothScroller` 去找下一项。列表空闲时才走正常的焦点搜索，
  焦点移到下一行条目后再 `smoothScrollBy` 做对齐动画。
- 已确认（两个开关的实测结果和上面的代码路径吻合）：关掉对齐动画（方案 A）后
  列表不再进入「滚动中」状态，连按全部正确；不缓存按键（方案 B）后就不再多走。
- **没有查清**：缓存的步数为什么会多算或少算。v1.5.1 为什么连按不乱也没有查清——
  它每按一下同样会引起对齐滚动（实测行标题的位置每按一下都会变），
  区别只在于它的焦点在行标题和海报之间交替，每两下才换一行。
- **没有查清**：焦点为什么会掉到整屏容器上。那两次的 dump 里没有任何行标题在屏幕内，
  焦点在 `list`（`DpadRecyclerView` 自己）上，而屏幕里的封面仍然是可聚焦的。
  库源码里有一条相近的路径：带焦点的条目在滚动中被回收时，列表会先把焦点收到自己身上
  （`preRemoveView` → `requestFocus()`），等布局稳定后再交还给条目；
  这次是不是走的这条路没有验证。
- **推断，未验证**：官方包在 API 21+ 上 TextView 的默认样式不可聚焦，焦点结构和 v1.5.2 相同，
  所以推断官方版用的也是同一条库路径。但我没有在 Android 5+ 的设备上试过，
  不能确定快设备上是否也会出现。

**两个实测过的缓解方案（都没有做进发布包）**：用户试用 v1.5.2 后反馈正常，
两个方案暂不采用。构建脚本和完整说明见
[experimental/README.md](../../experimental/README.md)（不属于发布版本）。做法是在
`HomePageFragment.L()`（onViewCreated）里对主页列表 `setAdapter` 之后加一个库调用，
只影响主页这一个列表：

| 方案 | 调用 | 实测结果 |
| --- | --- | --- |
| A | `setSmoothFocusChangesEnabled(false)`：按键引起的行间滚动不做动画，改用 `scrollBy` 立即对齐 | 14 个向下连按用例全部正确，4 个向上连按用例全部正确，没有出现焦点掉到容器上。按住 0.6s 三次都停在综艺，0.8s 两次都到类型。代价：行间移动没有滑动动画，一帧到位 |
| B | `setSmoothScrollMaxPendingMoves(0)`：滚动进行中到达的按键不缓存 | 14 个向下连按用例里只有间隔 150ms 的 2 个正确；间隔 ≤120ms 时不论 3、4、5 连按都只前进 2 行（按住 0.6s 也只到动漫）。没有多走，也没有出现焦点掉到容器上。保留滑动动画 |

方案 A 是「每按一下走一行，怎么按都不会错」，代价是主页行间没有滑动动画。
方案 B 保留动画，但按得快时会有按键不生效。发布版 v1.5.2 两者都不是：
按得快时可能多走、少走，偶尔焦点会掉到容器上。

复现用的按键注入方法见 [troubleshooting.md](../../docs/troubleshooting.md) 的「UI 自动化」。

## 排查同类问题

```bash
python3 tools/audit-style-parents.py <apk> --cache /tmp/api19-style-ids.txt
```

列出 APK 里每个 style 的框架 parent 在 4.4 上是什么。第一次会用 aapt 把 SDK 的
`platforms/android-19` 框架资源重新编一遍来拿私有样式的 ID 表（约 2 秒），
`--cache` 存下来可以复用；有冲突时退出码为 1。
