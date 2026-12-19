# 原生库：VLC 3.6.2 与 libvlc.so 的原地补丁

v1.6.0/1.6.1 的 native 部分只有一处定制：官方 VLC 3.6.2 的 `libvlc.so` 在 4.4 上的四处
等长原地补丁，加一个伴生库 `librootca.so`（都在
`patches/upstream-2.6.27/fix_libvlc.py`）。下面先记 Android 4.4 链接器的几条约束
（决定为什么只能改字节、为什么用 NEEDED 顶替），再列补丁点与核对方法。

## Android 4.4 链接器的约束（踩过的坑）

- **只在 NEEDED 链里找符号**：`System.loadLibrary` 预加载别的库没用；`libvlc.so`
  重定位时只查它自己的 NEEDED 链，不查全局作用域。原生库缺符号要么给它加 NEEDED
  依赖，要么加载失败（`dlopen failed: cannot locate symbol "…" referenced by "libvlc.so"`）。
- **NEEDED 可以原地换名**：`.dynstr` 里等长替换（`libstdc++.so` → `librootca.so`，
  都是 12 字节 + NUL）就改了依赖，不用重排动态段。`libvlc.so` 引用的 13 个
  libstdc++ 符号（`operator new/delete`、`__cxa_guard_*`、`__cxa_pure_virtual`、
  `_ZSt7nothrow`）`libc++_shared.so` 都导出，所以顶替不会缺符号。
- **不能拦截库自己导出的函数**：另一个同目录的 `.so` 即使先加载，库内部调用自己的
  导出函数仍解析到它自己的定义。要改行为只能改字节。
- 背景：2.6.22 时期（v1.0.0~v1.5.2，`legacy/2.6.22-api19` 分支）设备裁剪版 libc
  缺 28 个符号，用自编的 `libcompat.so`/`libcompatshim.so` 兜底（源码在该分支的
  `shim/`）。v1.6.0/1.6.1 沿用 v1.5.2 包里的垫片文件、给 8 个库保留 `libcompatshim.so` 的
  NEEDED 注入，但 `libvlc.so` 是官方 VLC 3.6.2 构建，已不依赖它们。

## libvlc.so 的原地补丁与伴生库 librootca.so

现象：天翼网盘（189）的视频点播一直提示「获取播放地址失败」，夸克正常。
排查结论是**取播放地址本身成功**，失败发生在 VLC 打开那个地址的时候，分两类：

1. **证书不可信**（如《仙剑奇侠传》）：地址落在 `cloudcube.telecomjs.com`，证书链的根是
   DigiCert Global Root G2。官方 VLC 3.6.2 的 `libvlc.so` 里静态链接着 GnuTLS 3.6.16，
   它的系统信任库只读两个目录（`/system/etc/security/cacerts/` 和
   `/data/misc/keychain/cacerts-added/`），前者是 Android 4.4 自带的 2013 年那 156 个根，
   没有 G2、ISRG Root X1 这些后来才加入的根；后者在 4.4 上根本不存在。
2. **每次 seek 卡几分钟**（如《人民的名义》）：地址落在天翼对象存储
   `media-gdgz-corp.gdoss.xstore.ctyun.cn`，只支持 HTTP/1.1。VLC 的 HTTP/1.1 实现每 seek
   一次就新开一条连接，再关旧连接；关的时候调 `gnutls_bye(GNUTLS_SHUT_RDWR)`，而
   GnuTLS 3.6.16 的这个分支会一直读到对端关闭为止：

   ```c
   if (how == GNUTLS_SHUT_RDWR) {
       do { ret = _gnutls_recv_int(session, GNUTLS_ALERT, NULL, 0, NULL, ...); }
       while (ret == GNUTLS_E_GOT_APPLICATION_DATA);
   ```

   旧连接还有大半个文件没传完，服务器不会主动关，于是把剩下的 ~2.5GB 读完才返回
   （盒子对该主机实测 10MB/s，正好约 3 分钟）。moov 在文件尾的片子和断点续播都会触发。
   夸克的 CDN 走 HTTP/2，不走这条路径，所以夸克正常。手机正常，应是因为手机端用的
   不是「官方 VLC 3.6.2 + Android 4.4 的证书库」这个组合。

修法都在 `patches/upstream-2.6.27/fix_libvlc.py` 里，对官方 `libvlc.so` 做四处
**等长原地替换**（每处先核对原始字节，最后核对 sha256）：

| 位置 | 原值 | 改成 | 作用 |
| --- | --- | --- | --- |
| `gnutls_bye`+0x6c | `bne`（`how == RDWR` 时进入读循环） | `b` | RDWR 与 WR 走同一路径：发完 close_notify 就返回 |
| `.rodata` 里的 `/data/misc/keychain/cacerts-added/` | 34 字节 | `/data/data/com.netease.filmlytv/ca/`（等长） | GnuTLS 多读应用私有目录里的根证书 |
| `gnutls_x509_trust_list_add_system_trust`+0x104 | `mov r3, #0`（DER） | `mov r3, #1`（PEM） | 读这个目录时的格式参数。GnuTLS 源码里对 `cacerts-added` 写的是 `GNUTLS_X509_FMT_DER`（系统目录是 PEM），不改的话目录里的 PEM 一个也读不进来（真机实测仍是 156） |
| `DT_NEEDED` 的 `libstdc++.so` | 12 字节 | `librootca.so`（等长） | 顶替已不需要的依赖（做法同上文的 NEEDED 换名） |

伴生库 `librootca.so`（源码 `patches/upstream-2.6.27/rootca/librootca.c`，构建时用
NDK 的 clang 现编）只有一个构造函数：加载 `libvlc.so` 之前把缺的根证书写到
`/data/data/com.netease.filmlytv/ca/roots.pem`，并留一个摘要标记 `ca.ver`，下次加载
时标记一致就不再写。GnuTLS 的目录加载器对单个文件里的多张 PEM 证书是整包导入的，
所以只需一个文件。它只引用 `mkdir/open/read/write/close/access/rename/memcmp` 这 8 个
API 1 就有的 bionic 函数，不带 crt、C++、栈保护；任何一步失败都直接返回，最坏结果
是证书没写上（即修复前的状态），不会影响 `libvlc.so` 加载。

补哪些根：`rootca/ca-certificates.crt`（Mozilla 根证书包，Ubuntu ca-certificates
20261130 的 112 个）减去 `rootca/android-4.4-system-ca.sha256`（H1 上
`/system/etc/security/cacerts/` 156 个根的 DER sha256），得到 **94 个**系统库里没有的根。
系统自带的那 156 个仍然保留（4.4 的集合与 Mozilla 现行包只重叠 18 个，两边各有对方
没有的根，合在一起最稳）。要更新根证书包就换掉 `ca-certificates.crt`，再同步
`fix_libvlc.py` 里的 `LIBROOTCA_SHA256` 与 `verify_tree.py` 的 `FIXED_DIGEST`。

怎么核对补丁点（`$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/`）：

```bash
llvm-readelf --dyn-syms -W libvlc.so | grep -E 'gnutls_bye|system_trust'
llvm-objdump -d --start-address=0x9a7434 --stop-address=0x9a76c4 libvlc.so   # gnutls_bye
llvm-objdump -d --start-address=0xa97be8 --stop-address=0xa97d40 libvlc.so   # gnutls_x509_trust_list_add_system_trust
```

后者先 `add_trust_dir("/system/etc/security/cacerts/")`，再遍历 `cacerts-removed/` 逐个
移除，最后 `add_trust_dir("cacerts-added/")`——三个路径都是编译进 `.rodata` 的字面量，
改字符串即可；格式是那条 `mov r3, #0` 的立即数，所以目录改指哪里都要同时把它改成 PEM
（Android 的 `cacerts-added/` 实际也是 PEM，这处是上游写错了）。目录加载器对单个文件里的
多张 PEM 整包导入，所以只放一个 `roots.pem`。

注意点：

- `gnutls_bye` 补丁后 `GNUTLS_SHUT_RDWR` 的行为等同 `GNUTLS_SHUT_WR`：本端 close_notify
  照发，但不等对端的。随后关 socket 时接收缓冲里若还有未读数据（这里通常如此），
  TCP 发的是 RST 而不是 FIN，服务器据此中止发送——正是想要的效果。
- `librootca.so` 产物字节取决于 NDK 版本，`fix_libvlc.py` 记录的是 r28c
  （28.2.13676358）；换版本会在校验处报错，需要同步更新常量。`build.sh` 用 `NDK=` 指定。
- 这些补丁只打在 `lib/armeabi-v7a/libvlc.so` 上；`lib/arm64-v8a/` 仍是官方原样
  （API19 设备都是 32 位，用不到）。
- 验证时看 logcat 的 `D/VLC` 行：`libvlc tls client: loaded 250 trusted CAs from system`
  （156 + 94）。如果仍是 156，先看 `/data/data/com.netease.filmlytv/ca/roots.pem` 在不在。

排查 native 问题的一个省时办法：不必整包安装（推送 + 安装约 3 分钟），写一个几行的
可执行程序在盒子上直接 `dlopen` 待测的 `libvlc.so`，`dlsym` 出要验的函数调用：

```c
/* gt.c：打印系统信任库实际加载了多少个根 */
#include <dlfcn.h>
#include <stdio.h>
int main(int argc, char **argv) {
    void *h = dlopen(argv[1], RTLD_NOW);
    if (!h) { fprintf(stderr, "dlopen failed: %s\n", dlerror()); return 1; }
    int (*alloc)(void **) = dlsym(h, "gnutls_certificate_allocate_credentials");
    int (*sys)(void *) = dlsym(h, "gnutls_certificate_set_x509_system_trust");
    void *cred = NULL;
    alloc(&cred);
    fprintf(stderr, "system_trust=%d\n", sys(cred));
    return 0;
}
```

```bash
armv7a-linux-androideabi21-clang -pie gt.c -ldl -o gt      # 推到 /data/local/tmp
# 被测的 libvlc.so 和它的非系统依赖（libc++_shared.so、librootca.so）放同一目录
LD_LIBRARY_PATH=/data/local/tmp/tt /data/local/tmp/tt/gt /data/local/tmp/tt/libvlc_tt.so
```

想在 shell 下测应用私有目录里的逻辑，可以在主机上再打一个测试用的 `libvlc.so`：把信任
目录字符串改成 `/data/local/tmp/…`（补斜杠凑满 34 字节），其余字节不动。
