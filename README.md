# Filmly TV · 当贝 H1 适配版

**[English](README.en.md)**

让当贝 H1（Android 4.4.2）用上网易爆米花 TV（Filmly TV）。官方版最低要求 Android 5.0，本项目提供可在 Android 4.4 上使用的适配包，以及全部补丁和构建脚本。

## 界面截图

以下为 v1.5.2 在当贝 H1 真机上的画面。

| | |
| :---: | :---: |
| ![主页](docs/screenshots/home.jpg)<br>主页 | ![电视剧列表](docs/screenshots/tv-list.jpg)<br>电视剧列表 |
| ![详情页](docs/screenshots/detail.jpg)<br>详情页 | ![播放面板](docs/screenshots/player-panel.jpg)<br>播放面板 |
| ![音轨切换](docs/screenshots/audio-track.jpg)<br>音轨切换 | |

## 基本信息

| 项目 | 内容 |
| :--- | :--- |
| 最新版本 | v1.5.2（2026-12-13）· [Releases](https://github.com/daloyanf/filmly-tv-dangbei-h1/releases/latest) |
| 目标设备 | 当贝 H1（海思 Hi3798MV310 / 1GB 内存 / Android 4.4.2） |
| 上游版本 | 网易爆米花 TV 官方版 v2.6.22（包名 `com.netease.filmlytv`） |
| 适用范围 | 仅在当贝 H1 上适配和验证；其他 Android 4.4 设备未测试 |

## 功能状态

以下为当贝 H1 真机验证结果。

| 功能 | 状态 | 说明 |
| :--- | :---: | :--- |
| 扫码登录 | ✅ | 手机端扫码登录 |
| 片库、海报墙、选集 | ✅ | 含断点续播 |
| 详情页、选季 | ✅ | |
| H.264 1080p 播放 | ✅ | 硬件解码，CPU 占用约 10% |
| 音频输出、音量 | ✅ | |
| 音轨切换、倍速 | ✅ | |
| 清晰度 / 字幕 / 音轨菜单 | ✅ | 面板可用遥控器操作 |
| 设置 | ✅ | 已验证部分开关 |
| 遥控器操作 | ✅ | |

未验证：HEVC / H.265 播放、字幕切换、非「原画」清晰度切换、设置中的其余选项。

## 已知限制

- **4K 片源黑屏**：芯片硬解上限为 1080p。片源支持转码时，可在播放中把清晰度切到 1080p。
- **清晰度只有「原画」**：WebDAV、夸克直挂的片源没有转码档。
- **主页快速连按「下」**：终点可能不准，正常速度按键不受影响。
- **部分设置页**：「缓存大小」「外置存储」两页未修复，可能崩溃。

## 安装

1. 从 [Releases](https://github.com/daloyanf/filmly-tv-dangbei-h1/releases/latest) 下载 `baomihua-tv-2.6.22-api19-1.5.2.apk`，校验值见 [`release/SHA256SUMS`](release/SHA256SUMS)。
2. 用 U 盘拷贝安装，或执行：

   ```bash
   adb install -r baomihua-tv-2.6.22-api19-1.5.2.apk
   ```

**以下情况必须先卸载，否则安装失败：**

- 已安装官方版（签名不同）。
- 已安装 v1.5.0 或更早的适配包（v1.5.1 更换了签名证书）。

```bash
adb uninstall com.netease.filmlytv
adb install baomihua-tv-2.6.22-api19-1.5.2.apk
```

卸载会清除登录状态和缓存，需要重新扫码登录。v1.5.1 及之后的版本可以直接覆盖升级。

## 使用

1. 打开应用，用手机端网易爆米花 App 扫码登录。
2. 播放时按遥控器「下」键打开清晰度 / 字幕 / 音轨面板，方向键选择，「确定」键切换。

## 版本记录

| 版本 | 日期 | 主要改动 |
| :--- | :--- | :--- |
| v1.5.2 | 2026-12-13 | 修正文字控件样式，焦点不再落到标题上 |
| v1.5.1 | 2026-12-05 | 修复选季弹窗崩溃、右上角图标消失；更换签名证书 |
| v1.5.0 | 2026-10-27 | 修复清晰度 / 字幕 / 音轨菜单 |
| v1.4.0 | 2026-10-26 | 更换为官方 VLC 3.6.2 引擎，启用硬件解码 |
| v1.3.0 | 2026-10-23 | 修复花屏、卡顿和详情页崩溃 |
| v1.2.0 | 2026-10-22 | 修复播放黑屏 |
| v1.1.0 | 2026-10-21 | 打通播放链路 |
| v1.0.0 | 2026-10-21 | 应用可在 Android 4.4 上安装、启动 |

详见 [`release/README.md`](release/README.md)。

## 仓库结构

```
patches/        各阶段的补丁与构建脚本
shim/           libcompat.so 源码
docs/           构建步骤、兼容问题、协议、排障记录
tools/          检查与调试工具
experimental/   未采用的试验方案
release/        发布说明与校验值
```

本仓库不包含官方安装包和成品 APK。构建方法见 [`docs/build.md`](docs/build.md)。

## 项目性质

本项目为非官方的爱好者项目，与网易、当贝无关联。全部工作由 AI 完成，人负责真机操作、反馈和验收。

## 权责声明

1. 本项目仅供学习、研究和技术交流，请支持官方软件与正版内容。
2. 网易爆米花 TV 及相关商标、软件著作权归网易所有；当贝及 H1 相关商标归当贝所有。
3. 本仓库不分发官方安装包。使用本项目需要自行获取官方安装包。
4. 本项目按「现状」提供，不作任何明示或暗示的保证，包括适销性、适用于特定用途和不侵权。
5. 使用、修改或构建本项目所产生的任何风险和损失（包括设备损坏、数据丢失、账号问题），由使用者自行承担，作者不承担责任。
6. 如本项目侵犯了相关方的权益，请联系作者，将会及时处理。

## 许可证

[MIT](LICENSE)

## Star History

<a href="https://www.star-history.com/?repos=daloyanf%2Ffilmly-tv-dangbei-h1&type=date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=daloyanf/filmly-tv-dangbei-h1&type=date&theme=dark&legend=top-left" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=daloyanf/filmly-tv-dangbei-h1&type=date&legend=top-left" />
    <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=daloyanf/filmly-tv-dangbei-h1&type=date" />
  </picture>
</a>
