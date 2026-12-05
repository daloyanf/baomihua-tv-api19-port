# 阶段八：API19 上 `app:tint` 不生效（主界面右上角按钮聚焦时图标消失）

输入 v1.5.0（或 07 补丁的输出），输出只改 `classes.dex` 里 `o/n.smali` 一个方法。
真机复现与证据见 [docs/troubleshooting.md](../../docs/troubleshooting.md) 的
「主界面右上角按钮图标被白色色块盖住」一节。

## 现象

主界面右上角 5 个按钮（放大镜 / 漏斗 / 刷新 / 铅笔 / 人像），遥控器焦点落到
哪个按钮上，那个按钮的图标就“消失”在一块白色圆形色块里（图标被盖住，显示效果不对）。
未聚焦的按钮正常（白图标 + 18% 白的圆底）。

## 根因

`item_homepage_toolbar` 里 5 个 `ImageButton` 的写法：

```xml
<ImageButton android:id="@+id/search"
    android:background="@drawable/bg_mainpage_corner_btn"   <!-- focused -> 白色 -->
    app:srcCompat="@drawable/ic_mainpage_search"            <!-- 图标本身是白色 -->
    app:tint="@color/tint_mainpage_corner_btn"/>            <!-- focused -> 深色 -->
```

设计上聚焦时是「白底 + 深色图标」。但上游把 AppCompat 的
`AppCompatImageHelper.loadFromAttributes()`（混淆名 `o/n.b()`）里的
`ImageViewCompat.setImageTintList()` 换成了自己的
`com.netease.filmlytv.compat.TintCompat.a()`，而 `TintCompat` 在 SDK < 21 时是
空实现：

```java
public static void a(ImageView view, ColorStateList tint) {
    if (Build.VERSION.SDK_INT >= 21) { view.setImageTintList(tint); }   // 4.4 上什么都不做
}
```

于是 4.4 上 `app:tint` 完全不生效：`AppCompatImageHelper` 的内部 `TintInfo`
（字段 `b`）一直是 null，`applySupportImageTint()`（`o/n.a()`，每次
`drawableStateChanged()` 都会调）什么都不做。图标保持自身颜色（白色），
聚焦时背景变白 → 白底白图标 → 图标“消失”在白色圆块里。

这不是本移植引入的：上游 minSdk 21，`TintCompat` 只是为了不崩才留的空壳，
4.4 上从没走过着色逻辑。

## 修法

`patch_tint.py` 在 `o/n.b()` 的 `app:tint` 分支里加一段（SDK < 21 时）：

```smali
if-ge v1, v2, :tint_api21          # v1 = SDK_INT, v2 = 21
iget-object v4, p0, Lo/n;->b:Lo/t0;
if-nez v4, :tint_have
new-instance v4, Lo/t0
invoke-direct {v4}, Lo/t0;-><init>()V
iput-object v4, p0, Lo/n;->b:Lo/t0;
:tint_have
iput-object p1, v4, Lo/t0;->a:Landroid/content/res/ColorStateList;   # p1 = tint
const/4 v5, 0x1
iput-boolean v5, v4, Lo/t0;->d:Z                                   # hasTintList
:tint_api21
```

> 寄存器只能用 `v4`（对象）/ `v5`（int）。第一版用了 `v3`，而 `v3` 在这个方法前面是
> `AttributeSet`（`move-object v3, p1`），补丁里又当 int 用，Dalvik 校验器在
> `:tint_api21` 汇合点看到「引用 vs int」直接抛 `VerifyError: o/n`，
> 表现为 App 一进 `LoginActivity` 就崩（真机踩过）。`v4`/`v5` 在
> `invoke-static/range {v0 .. v5}` 之后不再被使用，且两条路径上类型一致。

之后 `applySupportImageTint()` 走 AppCompat 原生路径
（`o/i.e(drawable, tintInfo, viewState)`）：按当前 drawable state 取色、
`setColorFilter`，与 API 21+ 的 `ImageView.setImageTintList()` 行为一致。

影响面：全包 `app:tint` 只有 9 处（5 个工具栏 `ImageButton`、3 个「查看全部」
箭头 `ShapeableImageView`、1 个 doopoo 圆点 `ImageView`），都是原本就该着色、
聚焦态变深色的用法。`android:backgroundTint` / `app:drawableTint` 走的是别的
helper，不受影响。

## 构建

```bash
BASE=release/baomihua-tv-2.6.22-api19-1.5.0.apk \
OUT=release/baomihua-tv-2.6.22-api19-<新版本>.apk \
KS_PASS=$(cat ~/.android-keys/walldav.pass) \
./patches/08-toolbar-tint/build.sh
```

需要 baksmali / smali（PATH 里，或 `BAKSMALI=` / `SMALI=` 指定）。
脚本自带落地校验（回读 dex，确认三行补丁都在）。

和 07（选季弹窗）串起来打一个包：

```bash
BASE=release/baomihua-tv-2.6.22-api19-1.5.0.apk OUT=/tmp/step1.apk KS_PASS=... \
  ./patches/07-season-popup/build.sh
BASE=/tmp/step1.apk OUT=release/baomihua-tv-2.6.22-api19-<新版本>.apk KS_PASS=... \
  ./patches/08-toolbar-tint/build.sh
```

## 验证（H1 真机）

1. 主界面按「上」把焦点移到工具栏（默认落在最右的人像按钮）：
   聚焦的按钮应是**白底 + 深色图标**，图标清晰可见，不再是一整块白；
2. 左右键在 5 个按钮间移动：每换一个按钮，图标都在（深色压白底），
   离开焦点的按钮回到「18% 白圆底 + 白图标」；
3. 列表里的「查看全部」箭头聚焦时同样变深色。
