# 阶段七：选季弹窗在 API19 上崩溃 / 不显示（点「第X季」退回主界面）

输入 v1.5.0，输出改资源 + `classes.dex` 里一个方法。原因链见
[docs/troubleshooting.md](../../docs/troubleshooting.md) 的「选季弹窗崩溃」一节。

## 现象

详情页（多季剧集）点「第X季 ▾」按钮，**选季弹窗没出来，App 直接退回主界面**。

## 根因 A：vector 崩进程

调用链：`z6/v1`（详情页 header）→ `p6/u0.d(View)` → `new c8/l(...)`（PopupWindow）
→ `p6/k0` / `c8/l$a` 两个 RecyclerView adapter inflate 条目：

| 布局 | 引用 | 属性 |
| --- | --- | --- |
| `item_season_selector` | `@drawable/ic_right_arrow`（vector） | `android:background` + `android:backgroundTint` |
| `item_season_selector` | `@drawable/ic_checked_default`（vector） | `android:background` |
| `item_season_version` | `@drawable/ic_checked_default`（vector） | `android:src` |

两个 drawable 只有 `res/drawable/*.xml` 这一份 `<vector>`，没有 PNG 兜底。
API 19 的框架 `Resources` 不认识 `<vector>`，`TypedArray.getDrawable()` 直接抛
`Resources$NotFoundException: invalid drawable tag vector`；这是在 `View` 构造
里发生的，RecyclerView 建条目时未捕获 → 进程崩 → 回到主界面。

和 v1.3.0 修详情页 `ic_chevron_down` 是同一种写法（`android:background` 引
vector），只是这次在弹窗条目上，所以之前没被发现。弹窗容器
`window_season_selector` 本身不含 vector，因此表现是「弹窗还没出来就退回」。

`app:srcCompat` / `app:drawableStartCompat` 不受影响（AppCompat 自己用
`VectorDrawableCompat` 加载），只有 `android:background` / `android:src` /
`android:foreground` 会踩。

## 根因 B：弹窗被放到屏幕外（修完 A 才暴露出来）

`p6/u0.d()` 建好 `c8/l`（`setWidth/Height(MATCH_PARENT)`，条目列表靠 margin
定位到按钮下方）后，用 `c8/d.run()` → `popup.showAsDropDown(anchor.getRootView())`
显示；构造里还调了 `PopupWindowCompat.setOverlapAnchor(popup, true)`（`r0.f.a`）。

- API 21+ 的 `showAsDropDown` 会按 overlap 把窗口放到 anchor **顶部**，
  root view 的顶部 = 0，窗口正好铺满屏幕；
- API 19 的 `showAsDropDown(View)` 只是
  `showAtLocation(anchor, NO_GRAVITY, 0, anchor.getBottom())`，既不看
  `mOverlapAnchor`（那个字段是 API 21 才加的），也不做屏幕内钳制。
  root view 的 bottom = 1080 → 窗口被放到 `y=1080`，整块在屏幕下面。

真机 `dumpsys window windows`（修 A 之后、打 B 之前）：
`mAttrs=WM.LayoutParams{(0,1080)(fillxfill) ...}`、`mFrame=[0,1080][1920,1080]`、
`Surface: ... rect=(0.0,1080.0) 1920.0 x 1.0` —— 窗口有焦点、但一个像素都看不见。

## 修法

A（`patch_resources.py`，只改资源）：两个 vector 换成同尺寸 PNG
（`res/ic_right_arrow.png` 8×14、`res/ic_checked_default.png` 21×20，放
`res/drawable/` 即 mdpi：1px = 1dp，与原 vector 的 `android:width/height` 一致）：

- `resources.arsc`：只把 `res/drawable/<name>.xml` 原位改成 `.png`（等长），
  资源 ID 不变，布局/代码都不用动；
- ZIP：`res/drawable/<name>.xml` 条目换成 PNG。

PNG 由 `gen_png.py` 从原 vector 的 pathData 转 SVG、cairosvg 8x 超采样渲染、
再 LANCZOS 缩回 1x 得到（与 v1.3.0 生成 chevron PNG 的做法一致）。
`ic_right_arrow` 保持纯白（布局里有 `backgroundTint`，会被重新着色）；
`ic_checked_default` 保留蓝色圆 + 白色对勾。

B（`patch_popup.py`，只改 `classes.dex` 的 `c8/d.smali`）：
`showAsDropDown(rootView)` → `showAtLocation(rootView, NO_GRAVITY, 0, 0)`，
等价于 API 21+ 的 overlap 行为；窗口铺满屏幕，列表仍按 margin 落在按钮下方。

## 构建

```bash
BASE=release/baomihua-tv-2.6.22-api19-1.5.0.apk \
OUT=release/baomihua-tv-2.6.22-api19-<新版本>.apk \
KS_PASS=$(cat ~/.android-keys/walldav.pass) \
./patches/07-season-popup/build.sh
```

需要 baksmali / smali（PATH 里，或 `BAKSMALI=` / `SMALI=` 指定）。
脚本自带落地校验（回读 dex 确认 `showAtLocation`、确认 arsc 指向 PNG、
ZIP 里是 PNG、vector XML 已移除）。重新生成 PNG 才需要 `cairosvg` + `Pillow`：

```bash
python3 patches/07-season-popup/gen_png.py
```

## 验证（H1 真机，2026-12-05 已通过）

1. 多季剧集详情页，焦点移到「第X季 ▴」按确定：弹出选季列表（《西游记》两季：
   第 1 季带蓝色对勾、第 2 季在下方），不再退回主界面；
2. 下键选「第 2 季」按确定：弹窗关闭，标题变「西游记 第 2 季 天地争霸美猴王」，
   `season_name` 变「第 2 季」，选集列表换成该季集数（共 42 集）；
3. 单季剧集（《仙剑奇侠传》）同样能弹出、选中后正常关闭；
4. `adb logcat`（`AndroidRuntime:E`）无 `invalid drawable tag vector` / `FATAL`；
5. `dumpsys window windows` 里 PopupWindow 为 `mAttrs={(0,0)(fillxfill)}`。

## 同类隐患（未在本补丁里处理）

`tools/audit-vector-drawables.py` 扫全包后，API 19 上还会因同样原因崩的布局：

| 布局 | drawable | 属性 | 触发页面 |
| --- | --- | --- | --- |
| `item_cache_size` | `ic_radio_unchecked` | `android:src` | 设置 → 缓存大小 |
| `item_external_storage_card` | `ic_hard_drive`、`ic_storage_unchecked` | `android:src` | 外置存储选择 |
| `sentry_dialog_user_feedback` | `sentry_logo_dark` | `android:src` | Sentry 反馈弹窗（本包已停用 Sentry） |

要一起修就把名字加进 `patch_resources.py` 的 `DRAWABLES`，并在 `gen_png.py`
里补上对应的 pathData。
