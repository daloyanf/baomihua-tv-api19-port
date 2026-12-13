# 工具

| 脚本 | 用途 | 用法 |
| --- | --- | --- |
| `check-elf-symbols.py` | 算出一个 ELF 共享库的未定义符号里，哪些在给定的一组系统库里找不到——决定 `shim/libcompat.c` 要补什么 | `./check-elf-symbols.py libvlc.so devlib/ libc++_shared.so`（`devlib/` 是设备 `/system/lib/*.so` 的快照；APK 自带的 `libc++_shared.so` 也要作为 provider 传入，否则 C++ 符号会误报） |
| `audit-vector-drawables.py` | 扫 APK：哪些布局在 API 19 上会因 `<vector>` 崩（`android:background` / `android:src` / `android:foreground` 直接引用只有 XML 的 vector） | `python3 audit-vector-drawables.py <apk> [--all]`（`--all` 连 `res/layout-v22` 等 4.4 用不到的限定符目录一起列；依赖 `androguard`） |
| `audit-style-parents.py` | 扫 APK：哪些 style 的 parent 是框架私有样式的裸 ID、在 4.4 上会撞成别的样式（v1.5.2 修的 TextView 默认样式就是这一类） | `python3 audit-style-parents.py <apk> [--cache <文件>]`（依赖 `aapt2`；用 SDK 的 `platforms/android-19` + `aapt` 重新编出 4.4 的完整样式 ID 表来显示私有样式的名字，`--cache` 存下来复用；有冲突时退出码为 1） |
| `shot.sh` | 给 `screencap` 坏掉的机器截图：`screenrecord` 录 2 秒再用 ffmpeg 取一帧 | `./shot.sh <输出.png> <盒子IP>:5555`（需要 `adb`、`ffmpeg`） |

> `shot.sh` 抓的是 SurfaceFlinger 虚拟显示的 GPU 合成，**不能用来证明电视上显示正常**
> （真机 HWC/OSD 是另一条路，见 [docs/troubleshooting.md](../docs/troubleshooting.md)）。
