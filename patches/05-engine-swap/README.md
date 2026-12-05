# 阶段五：换官方 VLC 3.6.2 引擎接海思硬解（v1.4.0）

输入 v1.3.0，输出 v1.4.0。逐条补丁理由写在 `build.sh` 头部注释里，
证据链见 [docs/troubleshooting.md](../../docs/troubleshooting.md) 的「v1.4.0」一节。

## 为什么要换引擎

- 爆米花自带的 `libvlc.so` 是网易自编译的 3.0.21，在 API19 上 `mediacodec` 的两种变体
  （ndk / jni）初始化都失败，播放恒落 `libavcodec` 软解，1440 级内容 CPU 就有 57~76%。
- 官方 VLC 3.6.2（同为 LibVLC 3.0.21）在同机 `mediacodec_jni` 正常，实测能拉起
  `OMX.hisi.video.decoder.avc`，播放中 CPU 约 10%。
- 注意：`media_codecs.xml` 只注册了 OMX.google 软解，但框架 `MediaCodec` 会动态枚举
  OMX IL 组件（`libOMX_Core.so`），**不能用 media_codecs.xml 判断有没有硬解**。

## 补丁清单

| 位置 | 修改 | 目的 |
| --- | --- | --- |
| `lib/armeabi-v7a/{libvlc,libvlcjni,libc++_shared}.so` | 换成官方 3.6.2 构建 | 硬解能力来源 |
| `HWDecoderUtil.getDecoderFromDevice()`（classes3） | 强制 `ALL` | fork 的 SOC 黑名单在 H1 上命中，返回 MEDIACODEC |
| `Media.getMediaCodecModule()`（classes3） | 固定 `mediacodec_jni` | fork 的 SDK 判级在 4.4 上错选 ndk 变体 |
| `Media.createStatsFromNative`（classes3） | 加官方签名桥接（15 参 → fork 的 20 参） | 官方 JNI 回调签名不同，缺了 `NoSuchMethodError` |
| `Media.nativeGetMetaExtra` / `MediaPlayer.nativeGetBytePosition` / `nativeGetCodecInfo` / `nativeNextFrame`（classes3） | 改桩 | 官方 libvlcjni 不导出这些 fork 私有方法 |
| `OkClient.nativeLog` / `VlcNativeLog.nativeLog` / `VLCUtil.log`（classes3） | 改桩 | 同上，fork 私有日志接口 |
| `AWindow.setBuffersGeometry`（classes3） | 补 `holder.setFormat` + `setFixedSize` 真实现 | fork 是空桩，官方 C 端在 4.4 上靠它设置缓冲几何 |
| `PlayerActivity`（classes） | 注入 `--vout=android-opaque` | 官方引擎自动选 `gles2`，本机 HWC 合成不了（黑屏） |
| `o0.o.g(II)`（classes） | 同一 try 区段补 `catch NoSuchMethodError` | Dalvik 对缺失接口方法抛 `NoSuchMethodError`，androidx 只 catch 了 `AbstractMethodError`，任何触摸都崩 |

> `AWindow` 的 `nativeOnMouseEvent` / `nativeOnWindowSize` 两个回调**不能桩**：
> 官方 C 用 `RegisterNatives` 动态绑定它们，桩掉会报 `AndroidNativeWindow jni init failed`。

## 构建

前置：官方 VLC 3.6.2 armv7 APK 解出的三个库放在 `SWAPLIB`
（`unzip -o VLC-Android-3.6.2-armeabi-v7a.apk 'lib/armeabi-v7a/*'`）。

```bash
OUT=release/baomihua-tv-2.6.22-api19-1.4.0.apk \
KS_PASS=$(cat ~/.android-keys/walldav.pass) \
SWAPLIB=vlc362/lib/armeabi-v7a \
./patches/05-engine-swap/build.sh
```

脚本自带落地校验（回读 dex 确认补丁存在；smali 失败不报错会静默留旧 dex）。

## 验证（H1 真机）

- `adb logcat | grep HIOMX_CORE` 应出现 `OMX.hisi.video.decoder.avc` +
  `HISI_OMXVDEC: Init OMX component`；
- 播放中 `top` 里 `com.netease.filmlytv` CPU 约 10%（软解同内容 57~76%）；
- 画面以电视实际输出为准（本机 `gles2` 不可用，只能走 `android-opaque`）。

## 已知限制

4K（3840×2160）解码能走硬解但显示全黑：海思硬解组件自报上限 1920×1088，且 4.4 的旧
vout 分配不了 4K 缓冲池。临时办法：播放器「清晰度」切非「原画」档。

## 目录里的其他文件

`libiomx-experiment.c`：换引擎期间做过的 OMX 直连实验（未进包），留作参考。
