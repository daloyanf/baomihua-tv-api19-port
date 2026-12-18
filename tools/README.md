# 工具

| 脚本 | 用途 | 用法 |
| --- | --- | --- |
| `check-elf-symbols.py` | 算出一个 ELF 共享库的未定义符号里，哪些在给定的一组系统库里找不到——决定垫片要补什么（早期垫片源码在 legacy 分支的 `shim/libcompat.c`） | `./check-elf-symbols.py libvlc.so devlib/ libc++_shared.so`（`devlib/` 是设备 `/system/lib/*.so` 的快照；APK 自带的 `libc++_shared.so` 也要作为 provider 传入，否则 C++ 符号会误报） |
| `audit-vector-drawables.py` | 扫 APK：哪些布局在 API 19 上会因 `<vector>` 崩（`android:background` / `android:src` / `android:foreground` 直接引用只有 XML 的 vector） | `python3 audit-vector-drawables.py <apk> [--all]`（`--all` 连 `res/layout-v22` 等 4.4 用不到的限定符目录一起列；依赖 `androguard`） |
| `audit-style-parents.py` | 扫 APK：哪些 style 的 parent 是框架私有样式的裸 ID、在 4.4 上会撞成别的样式（TextView 默认样式就是这一类） | `python3 audit-style-parents.py <apk> [--cache <文件>]`（依赖 `aapt2`；用 SDK 的 `platforms/android-19` + `aapt` 重新编出 4.4 的完整样式 ID 表来显示私有样式的名字，`--cache` 存下来复用；有冲突时退出码为 1） |
| `shot.sh` | 给 `screencap` 坏掉的机器截图：`screenrecord` 录 2 秒再用 ffmpeg 取一帧 | `./shot.sh <输出.png> <盒子IP>:5555`（需要 `adb`、`ffmpeg`） |
| `scan-api19-missing.py` | 扫 apktool 解码树：哪些 `android.*` 成员在 API19（`android-19/android.jar`）上解析不到（按类聚合，含继承/接口） | `python3 tools/scan-api19-missing.py [--tree work/27/dec] [--jar <android-19.jar>]`（在仓库根目录跑；SDK 路径可用 `ANDROID_SDK_ROOT`/`ANDROID_HOME` 覆盖） |
| `scan-api19-detail.py` | 同上，但按 smali 文件/方法列出具体使用点，并列出 API19 jar 里根本不存在的类 | `python3 tools/scan-api19-detail.py [--tree ...] [--jar ...]` |
| `scan-api21-usage.py` | 只看 API21 引入、API19 上不存在的成员/类（用 `platforms/android-34/data/api-versions.xml` 判 since，带行号；查不到 since 的单列「未知 since」） | `python3 tools/scan-api21-usage.py [--tree ...] [--jar ...] [--api-versions <api-versions.xml>]` |

> `shot.sh` 抓的是 SurfaceFlinger 虚拟显示的 GPU 合成，**不能用来证明电视上显示正常**
> （真机 HWC/OSD 是另一条路，见 [docs/troubleshooting.md](../docs/troubleshooting.md)）。

> 三个 `scan-*.py` 会把**已经加了 SDK guard 的调用**也报出来，判定是否真会崩必须人工看
> 调用路径；`scan-api19-detail.py` / `scan-api21-usage.py` 通过 `importlib` 复用
> `scan-api19-missing.py` 的 jar 解析，三个脚本要放在同一目录。
