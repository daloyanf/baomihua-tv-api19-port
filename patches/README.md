# 补丁阶段索引

每个阶段一个目录，按版本顺序叠加：**上一阶段的输出 APK 就是下一阶段的 `BASE`**。

## 目录约定

| 文件 | 作用 |
| --- | --- |
| `README.md` | 这个阶段改了什么、为什么、怎么验证 |
| `build.sh` | 一键构建：`BASE=<上一版 apk> OUT=<输出 apk> KS_PASS=<口令> ./build.sh` |
| `patch_*.py` / `gen_*.py` | 幂等补丁脚本，`build.sh` 里用 `python3` 调用；都带 shebang，可直接执行 |
| `res/` | 补丁用到的二进制资源（PNG 等），随仓库提交 |

`build.sh` 共用环境变量（各阶段默认值见脚本头部注释）：

| 变量 | 含义 | 缺省 |
| --- | --- | --- |
| `BASE` | 输入 APK | `release/` 里的上一版 |
| `OUT` | 输出 APK | 多数阶段必填 |
| `KS` / `KS_ALIAS` / `KS_PASS` | 签名密钥库、别名、口令 | `~/.android-keys/walldav.jks`、`walldav`、必填 |
| `BUILD_TOOLS` | `zipalign` / `apksigner` 所在目录 | `$HOME/android-sdk/build-tools/33.0.1` |
| `BAKSMALI` / `SMALI` | 不在 `PATH` 时指定命令 | `baksmali` / `smali` |

阶段一（01-bootstrap）是例外：它面向 apktool 解出来的目录，变量是
`TV_MOD` / `KEYSTORE` / `KEYSTORE_PASS_FILE`。

## 阶段一览

| 阶段 | 版本 | 改什么 | 备注 |
| --- | --- | --- | --- |
| [01-bootstrap](01-bootstrap/) | v1.0.0 | API 19 引导：R8 构造器、GCM/TLS 兜底、鉴权密钥改 Java | 自动化不完整，见目录 README |
| [02-playback](02-playback/) | v1.1.0 | libvlc 链路、`libcompat` 垫片、播放 API 兜底 | 需要设备 libc 快照 |
| [03-display](03-display/) | v1.2.0 | 播放画布 `TextureView` → `SurfaceView` | 只换 `classes.dex` |
| [04-fixes](04-fixes/) | v1.3.0 | 渲染参数、详情页/片库起播、详情页 API19 崩溃、chevron 换 PNG | 换两个 dex + 资源 |
| [05-engine-swap](05-engine-swap/) | v1.4.0 | 换官方 VLC 3.6.2 引擎接海思硬解 | 需要 `SWAPLIB` |
| [06-tracks](06-tracks/) | v1.5.0 | 清晰度/字幕/音轨菜单 | 换两个 dex |
| [07-season-popup](07-season-popup/) | v1.5.1 | 选季弹窗：vector 崩溃 + 弹窗被放到屏幕外 | 改资源 + `classes.dex` |
| [08-toolbar-tint](08-toolbar-tint/) | v1.5.1 | API19 上让 `app:tint` 生效（主界面右上角按钮图标） | 只改 `classes.dex` |
| [09-textview-style](09-textview-style/) | v1.5.2 | 4.4 上所有 TextView 被套成 Holo 按钮样式（可聚焦/可点击，焦点落到标题上） | 只改 `resources.arsc` |

## 串起来打一个 v1.5.2

```bash
export KS_PASS=$(cat ~/.android-keys/walldav.pass)
BASE=release/baomihua-tv-2.6.22-api19-1.5.0.apk OUT=/tmp/step1.apk \
  ./patches/07-season-popup/build.sh
BASE=/tmp/step1.apk OUT=/tmp/step2.apk \
  ./patches/08-toolbar-tint/build.sh
BASE=/tmp/step2.apk OUT=release/baomihua-tv-2.6.22-api19-1.5.2.apk \
  ./patches/09-textview-style/build.sh
```

完整分阶段流程见 [docs/build.md](../docs/build.md)，真机排障与原因链见
[docs/troubleshooting.md](../docs/troubleshooting.md)。

## 不属于阶段流程的内容

`experimental/` 放的是试验方案（目前有针对主页向下快按的方案 A、B），**不是发布版本**：
不参与上面的阶段串联，`release/` 的版本说明也不包含它们。说明见
[experimental/README.md](../experimental/README.md)。

## 本地中间产物

`work/` 放各阶段的中间产物（反编译 smali、dex、打包中间件、UI dump、截图），
已在 `.gitignore` 里；`release/*.apk` 同样不入库，只有发布说明和 `SHA256SUMS` 入库。
