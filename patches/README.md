# 补丁

`upstream-2.6.27/` 是 v1.6.1 的全部补丁与一键构建脚本：把官方 BaoMiHua-TV 2.6.27 包适配成 Android 4.4（API19）可用的 `baomihua-tv-2.6.27-api19-1.6.1.apk`。

```bash
BASE=work/upstream/BaoMiHua-TV-2.6.27.apk \
OUT=release/baomihua-tv-2.6.27-api19-1.6.1.apk \
KS_PASS=$(cat ~/.android-keys/walldav.pass) \
./patches/upstream-2.6.27/build.sh
```

- [upstream-2.6.27/README.md](upstream-2.6.27/README.md)：脚本清单、新旧类名/资源映射、重放的适配内容、验证结果
- [docs/build.md](../docs/build.md)：依赖、一键构建步骤、签名与安装
- [docs/native.md](../docs/native.md)：libvlc.so 原地补丁与伴生库 librootca.so
- [docs/troubleshooting.md](../docs/troubleshooting.md)：H1 排障记录

`work/` 放本地中间产物（反编译 smali、dex、打包中间件、UI dump、截图），已在 `.gitignore` 里；`release/*.apk` 同样不入库，只有发布说明和 `SHA256SUMS` 入库。
