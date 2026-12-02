# 10 Frida 插桩（Instrumentation）

用途：在 Android ARM64 本机与远端 x86 目标上做无源码插桩——部署、脚本骨架、常用 hook 清单、反 Frida 对抗，以及三个可直接落地的完整脚本。

## 0. 架构与部署

| 组件 | 作用 | 本机位置 |
|---|---|---|
| `frida` / `frida-tools`（驱动端） | 列进程、注入、加载脚本 | Termux：`pip install frida-tools` |
| `frida-server` | 目标机守护进程（root 常驻） | `/data/local/tmp/frida-server` |
| `frida-gadget` | 免 root 的嵌入式 agent | `lib<name>.so` + `lib<name>.config.so` |
| `frida-trace` | 按符号批量 trace，免写脚本 | Termux 自带 |

### 0.1 frida-server（有 root）

```bash
# 三处版本必须一致：CLI == server == 脚本用到的 API
frida --version; adb shell getprop ro.product.cpu.abi     # arm64-v8a -> android-arm64
VER=$(frida --version)
curl -LO https://github.com/frida/frida/releases/download/$VER/frida-server-$VER-android-arm64.xz
xz -d frida-server-$VER-android-arm64.xz
adb push frida-server-$VER-android-arm64 /data/local/tmp/frida-server
adb shell "su -c 'chmod 755 /data/local/tmp/frida-server'"
adb shell "su -c '/data/local/tmp/frida-server -l 0.0.0.0:27042 &'"
frida-ps -Uai | grep -i target
```

判据：`frida-ps -U` 能列进程且 CLI 与 server 版本串一致；报 `Failed to connect to remote frida-server` 时查端口（`adb shell netstat -tlnp | grep 27042`）、SELinux（`getenforce`）、以及 server 是否以 root 起。

### 0.2 frida-gadget（免 root，重打包）

```bash
# 1) gadget 改成"像系统库"的名字，降低 maps 扫描命中
VER=$(frida --version)
curl -LO https://github.com/frida/frida/releases/download/$VER/frida-gadget-$VER-android-arm64.so.xz
xz -d frida-gadget-$VER-android-arm64.so.xz && mv frida-gadget-$VER-android-arm64.so libetasvc.so
# 2) 注入加载点：Application.attachBaseContext 或首个 Activity 的 static{} 里
#    System.loadLibrary("etasvc");    // 去 lib 前缀、去 .so 后缀
apktool d -f -o out app.apk
# 3) gadget 配置：换端口，避免默认 27042 被扫
cat > out/lib/arm64-v8a/libetasvc.config.so <<'JSON'
{ "interaction": { "type": "listen", "address": "127.0.0.1", "port": 27043 } }
JSON
apktool b out -o patched.apk
apksigner sign --ks ~/.eta.jks --ks-pass pass:eta123 --out signed.apk patched.apk
adb install -r signed.apk
frida -H 127.0.0.1:27043 -n Gadget -l hook.js
```

判据：`frida -H 127.0.0.1:27043 -n Gadget` 能 attach 并执行 `console.log(Process.arch)`；连不上先确认 `loadLibrary` 名字与文件名对应（`libetasvc.so` → `"etasvc"`），再确认配置 JSON 与 so 同名同目录。

### 0.3 spawn vs attach

| 模式 | 命令 | 适用 | 注意 |
|---|---|---|---|
| spawn | `frida -U -f <pkg> -l s.js --no-pause` | 要在 `Application`/`JNI_OnLoad` 之前插桩 | 缺 `--no-pause` 会停在提示符 |
| attach | `frida -U -n <name> -l s.js` | 已运行、观测稳态行为 | 错过早期初始化 |
| trace | `frida-trace -U -f <pkg> -i "open*" -i "strcmp"` | 先摸 API 面 | 生成 `__handlers__/`，可改 JS |
| 脚本化 | `frida -U -f <pkg> -l s.js -o log.txt -q` | 无人值守批跑 | `-q` 静默，日志走 `-o` |

## 1. 脚本骨架

### 1.1 Interceptor.attach / replace

```js
// attach：观测 + 改参数/返回值
var p = Module.findExportByName("libnative.so", "native_check");
Interceptor.attach(p, {
  onEnter(args) { console.log("[enter] a0=" + args[0] + " a1=" + args[1].toInt32()); },
  onLeave(ret) { console.log("[leave] ret=" + ret.toInt32()); ret.replace(ptr(1)); }
});

// replace：整段接管，需要自建 NativeCallback
Interceptor.replace(p, new NativeCallback(function (a, b) { return 1; },
                                         "int", ["pointer", "int"]));
```

### 1.2 Java.perform 与类/方法

```js
Java.perform(function () {
  var Cls = Java.use("com.target.LicenseManager");
  Cls.check.overloads.forEach(function (o) { console.log(o); });   // 先枚举签名，避免 no such method
  Cls.check.overload("java.lang.String").implementation = function (s) {
    console.log("[check] " + s);
    return true;
  };
  Cls.$new().flag.value = true;                                   // 字段读写
});
// ObjC 侧同构写法（跨平台脚本复用时先判可用）
if (ObjC.available) console.log(ObjC.classes.NSString["- length"]);
```

### 1.3 Memory.scan / read / write

```js
var base = Module.findBaseAddress("libnative.so");
Memory.scan(base, 0x40000, "20 00 80 52 C0 03 5F D6", {         // mov w0,#1 ; ret
  onMatch(addr) { console.log("[pattern] " + addr); },           // ?? 为通配字节
  onComplete() { console.log("[scan done]"); }
});
Memory.protect(base, 0x1000, "rwx");                             // 只读页先改权限
Memory.writeU32(base.add(0x1234), 1);
console.log(Memory.readU32(base.add(0x1234)));
```

### 1.4 Stalker 与 NativeFunction

```js
// Stalker：聚合调用摘要，比逐条 JS 回调快一个量级
Stalker.follow(Process.getCurrentThreadId(), {
  events: { call: true },
  onCallSummary(s) { for (var t in s) console.log(t + " x" + s[t]); }
});
Stalker.exclude(Module.findBaseAddress("libc.so"));              // 排除热库，防卡顿
// NativeFunction：直接调内部函数（试算法最省事）
var fn = new NativeFunction(Module.findBaseAddress("libnative.so").add(0x2A10), "int", ["pointer", "int"]);
var buf = Memory.alloc(64); buf.writeUtf8String("ETA-2026");
console.log("result=" + fn(buf, 8));
```

## 2. 常用 hook 清单

| 目标 | hook 点 | 要点 |
|---|---|---|
| OpenSSL 加解密 | `EVP_EncryptUpdate`/`EVP_DecryptUpdate`/`EVP_DecryptFinal_ex` | `onEnter` 存 `out` 与 `outl`，`onLeave` 读 `*outl` 后 dump |
| 自写对称加密 | `AES_set_encrypt_key`、`AES_cbc_encrypt`、`mbedtls_aes_crypt_cbc` | 先 dump key schedule，再 dump 明文 |
| 哈希/校验 | `SHA256_Update`、`EVP_DigestUpdate`、`CC_MD5` | 确认校验输入是否被归一化 |
| 授权校验 | `Java_*_check`、`RegisterNatives` 表 | 直接 `ret.replace(1)` |
| OkHttp | `okhttp3.Request$Builder.build`、`RealCall.execute` | 读 `Request.url()` 与 body |
| 原生网络 | `SSL_write`/`SSL_read`、`send`/`recv` | 明文在 TLS 之上，最稳 |
| SSL pinning | `SSL_CTX_set_verify`、`CertificatePinner.check` | 见 5.2 |
| root 检测 | `java.io.File.exists`、`Runtime.exec`、`RootBeer.isRooted` | 返回 false 或抛异常 |
| 签名校验 | `PackageManager.getPackageInfo`、`MessageDigest.digest` | 替换签名数组或比较结果 |
| 动态加载 | `DexClassLoader.$init`、`InMemoryDexClassLoader.$init` | 记录 dex 路径/大小 |
| 字符串解密 | `StringFactory.newStringFromBytes`、`strstr` | 见 5.3 |
| 反调试（ARM64） | `ptrace`、`openat("/proc/self/status")` | 返回 0 或伪造内容 |

## 3. 反 Frida 检测与对抗

| 检测 | 实现 | 对抗 |
|---|---|---|
| 端口扫描 27042/27043 | `connect()` 127.0.0.1 对应端口成功即判定 | server 用 `-l 0.0.0.0:47000`；gadget 配置改 `port` |
| `/proc/self/maps` 找 `frida`/`gum`/`linjector` | 读 maps 子串匹配 | gadget 改名（`libetasvc.so`）；`frida-server` 改名后仍需 patch 内部串 |
| 线程名 `gmain`/`gdbus`/`gum-js-loop` | 遍历 `/proc/self/task/*/comm` | hook `read` 过滤；或 `pthread_setname_np` 改名 |
| 进程名 `frida-server` | `readdir("/proc")` 或 `ps` | 二进制改名 + 启动脚本改名 |
| inline hook 检测 | 读函数头看 `0xE9`/`14000000` 跳板 | 用 `Interceptor.replace` 少留跳板，或在检测前恢复原字节 |
| `ptrace(PTRACE_TRACEME)` 自检 | 返回 -1 即被跟踪 | 检测前 hook `ptrace` 返回 0 |
| 关键库哈希 | 比对 `libc.so` 摘要 | hook 哈希函数；换 ABI 版本 |
| 时序检测 | 关键函数耗时突增 | 减少 hook 数，批量点位改用 Stalker 摘要 |

```js
// 反检测两件套：拦端口扫描 + 标记被读的敏感 /proc 文件
var connect = Module.findExportByName(null, "connect");
Interceptor.attach(connect, {
  onEnter(args) {
    var sa = args[1], port = (sa.add(2).readU8() << 8) | sa.add(3).readU8();
    if (port === 27042 || port === 27043) this.block = true;
  },
  onLeave(ret) { if (this.block) ret.replace(ptr(-1)); }
});
var openat = Module.findExportByName(null, "openat");
Interceptor.attach(openat, {
  onEnter(args) { this.path = args[1].readCString(); },
  onLeave(ret) {
    if (this.path && /\/proc\/self\/(maps|status|task)/.test(this.path))
      console.log("[open] " + this.path + " fd=" + ret.toInt32());   // 换成伪造 read 内容
  }
});
```

判据：注入后样本不主动退出、hook 日志持续输出；只做到「不崩」而日志全无，说明脚本注入晚于检测，改 `spawn` + `--no-pause`。

## 4. 性能与稳定性

| 症状 | 原因 | 处置 |
|---|---|---|
| ANR/卡死 | Stalker 里跑重 JS | 用 `onCallSummary` 聚合 + `Stalker.exclude` 排除 `libc`/`libart` |
| 大函数 hook 后极慢 | 每次调用都进 JS | 只 hook 关键路径；单点改值改用 `Memory.scan` + patch |
| 批量 hook 漏点 | 类加载晚于脚本 | `Java.enumerateLoadedClasses` 轮询；动态类用 `setTimeout` 等加载 |
| `overload` 报 no such method | 参数类型写错（`int` vs `java.lang.Integer`） | 先 `overloads.forEach(console.log)` |
| hook 后崩在 ART | `onLeave` 里调 Java（线程未 attach） | `Java.performNow` 包裹，或把逻辑挪到 `onEnter` |
| 检测后自杀 | 反调试先于业务 hook | 注入顺序固定：反检测 → Java → native |

批量 hook 的顺序与等待模板：

```js
function waitFor(name, cb, tries) {                     // so 未加载时轮询，别一次性写死
  var p = Module.findExportByName(null, name);
  if (p) return cb(p);
  if ((tries || 0) > 200) return console.log("timeout " + name);
  setTimeout(function () { waitFor(name, cb, (tries || 0) + 1); }, 50);
}
```

## 5. 三个可直接跑的完整脚本

### 5.1 脚本一：Hook native 校验函数

```js
// native_check_hook.js
// frida -U -f com.target.app -l native_check_hook.js --no-pause
Java.perform(function () {
  var sigs = [];
  Java.enumerateLoadedClassesSync().forEach(function (n) {          // 1) 找 native 方法声明
    if (!/target|license|verify/i.test(n)) return;
    try {
      Java.use(n).class.getDeclaredMethods().forEach(function (m) {
        if ((m.getModifiers() & 0x0100) !== 0) sigs.push(n + "#" + m.getName());   // ACC_NATIVE
      });
    } catch (e) {}
  });
  console.log("[native methods] " + JSON.stringify(sigs));

  sigs.forEach(function (sig) {                                     // 2) 按名接管返回值
    var name = sig.split("#")[1];
    ["libnative.so", "libtarget.so", null].forEach(function (lib) {
      var p = lib ? Module.findExportByName(lib, name) : Module.findExportByName(null, "Java_" + name);
      if (!p) return;
      console.log("[hook] " + name + " @ " + p);
      Interceptor.attach(p, {
        onEnter(args) { try { this.arg = args[2].readCString(); } catch (e) { this.arg = "(non-string)"; }
                        console.log("[enter] " + name + " arg=" + this.arg); },
        onLeave(ret) { console.log("[leave] " + name + " ret=" + ret.toInt32() + " -> force 1"); ret.replace(ptr(1)); }
      });
    });
  });
});
```

判据：出现 `[leave] ... -> force 1`，且界面进入已授权状态、受限功能真的可用；只有 `[native methods]` 没有 `[hook]`，说明符号被混淆，改走 5.3 或在 `JNI_OnLoad` 的 `RegisterNatives` 处取函数指针。

### 5.2 脚本二：绕过 SSL pinning

```js
// ssl_bypass.js
// frida -U -f com.target.app -l ssl_bypass.js --no-pause
Java.perform(function () {
  try {                                                             // ① 全信任 TrustManager
    var X509TM = Java.use("javax.net.ssl.X509TrustManager");
    var TrustAll = Java.registerClass({
      name: "eta.TrustAll", implements: [X509TM],
      methods: { checkClientTrusted: function () {}, checkServerTrusted: function () {},
                 getAcceptedIssuers: function () { return []; } }
    });
    Java.use("javax.net.ssl.SSLContext").init
      .overload("[Ljavax.net.ssl.KeyManager;", "[Ljavax.net.ssl.TrustManager;", "java.security.SecureRandom")
      .implementation = function (km, tm, sr) { this.init(km, [TrustAll.$new()], sr); };
    console.log("[ok] TrustManager");
  } catch (e) { console.log("[skip] TrustManager: " + e); }

  try {                                                             // ② HostnameVerifier
    var HNV = Java.use("javax.net.ssl.HostnameVerifier");
    var AllowAll = Java.registerClass({ name: "eta.AllowAll", implements: [HNV],
      methods: { verify: function () { return true; } } });
    var HUC = Java.use("javax.net.ssl.HttpsURLConnection");
    HUC.setDefaultHostnameVerifier(AllowAll.$new());
    HUC.setHostnameVerifier.implementation = function (v) { return this.setHostnameVerifier(AllowAll.$new()); };
    console.log("[ok] HostnameVerifier");
  } catch (e) { console.log("[skip] HNV: " + e); }

  try {                                                             // ③ OkHttp pinner（新旧签名）
    var P = Java.use("okhttp3.CertificatePinner");
    P.check.overload("java.lang.String", "java.util.List").implementation = function () {};
    try { P.check$okhttp.overload("java.lang.String", "kotlin.jvm.functions.Function0").implementation = function () {}; } catch (e) {}
    console.log("[ok] okhttp3 pinner");
  } catch (e) {}

  try {                                                             // ④ 直接读请求，验证明文可达
    var RealCall = Java.use("okhttp3.internal.connection.RealCall");
    RealCall.execute.implementation = function () {
      var r = this.request();
      console.log("[req] " + r.method() + " " + r.url().toString());
      return this.execute();
    };
  } catch (e) {}
});

["SSL_CTX_set_verify", "SSL_set_verify"].forEach(function (n) {     // ⑤ 原生层关校验
  var p = Module.findExportByName(null, n);
  if (p) Interceptor.attach(p, { onEnter(args) { args[1] = ptr(0); } });   // SSL_VERIFY_NONE
});
var gvr = Module.findExportByName(null, "SSL_get_verify_result");
if (gvr) Interceptor.attach(gvr, { onLeave(ret) { ret.replace(ptr(0)); } });
```

判据：`tcpdump -i any -A port 443` 能看到 HTTP/2 头或 JSON，且应用请求返回业务数据；只有抓包成功而应用报网络错误，说明 pinning 在自研 `checkServerTrusted` 内联，补 `MessageDigest.digest` 断点。

### 5.3 脚本三：Dump 解密后字符串

```js
// dump_strings.js —— 算法随便变，最终一定落到"字节 -> String"或"解密输出缓冲"
Java.perform(function () {
  var seen = {};
  try {                                                             // 出口 A：String 工厂
    Java.use("java.lang.StringFactory").newStringFromBytes
      .overload("[B", "int", "int").implementation = function (b, o, l) {
        var s = this.newStringFromBytes(b, o, l);
        if (l >= 4 && !seen[s]) { seen[s] = 1; console.log("[str] " + s); }
        return s;
      };
  } catch (e) { console.log("[skip] StringFactory: " + e); }
  try {                                                             // 出口 B：String(byte[])
    Java.use("java.lang.String").$init.overload("[B").implementation = function (b) {
      var s = this.$init(b);
      if (b.length >= 4 && !seen[s]) { seen[s] = 1; console.log("[ctor] " + s); }
      return s;
    };
  } catch (e) {}
  try {                                                             // 出口 C：Base64
    Java.use("android.util.Base64").decode.overload("java.lang.String", "int").implementation = function (s, f) {
      var out = this.decode(s, f);
      console.log("[b64] " + Java.use("java.lang.String").$new(out, "UTF-8"));
      return out;
    };
  } catch (e) {}
});

["EVP_DecryptUpdate", "EVP_DecryptFinal_ex", "AES_cbc_encrypt"].forEach(function (n) {   // 出口 D：原生缓冲
  var p = Module.findExportByName(null, n);
  if (!p) return;
  Interceptor.attach(p, {
    onEnter(args) { this.out = args[1]; this.outl = n.indexOf("EVP_") === 0 ? args[3] : null; },
    onLeave(ret) {
      try {
        var len = this.outl ? this.outl.readInt() : 64;
        if (len > 0 && len < 4096) {
          var s = this.out.readUtf8String(len);
          if (/^[\x20-\x7e\r\n\t]{4,}$/.test(s)) console.log("[" + n + "] " + s);
        }
      } catch (e) {}
    }
  });
});

setInterval(function () {                                           // 出口 E：定向扫模块内明文
  var mod = Module.findBaseAddress("libnative.so");
  if (!mod || Object.keys(seen).length > 5000) return;
  try {
    Memory.scanSync(mod, 0x100000, "68 74 74 70").forEach(function (m) {
      var s = m.address.readUtf8String(120).split("\u0000")[0];
      if (!seen[s]) { seen[s] = 1; console.log("[heap] " + s); }
    });
  } catch (e) {}
}, 3000);
```

判据：日志出现 `https://`、JSON 字段、注册码明文或 `token=`；只有单个 `[heap] http` 碎片时扩大扫描段，或改在 `malloc` 返回处打点。

## 6. 判据与常见坑

**判据（插桩有效）**

- 注入成功：`frida-ps -Uai` 能看到目标，脚本有输出，进程无异常退出。
- hook 生效：入参与返回值符合预期，且改返回值后业务行为随之变化（不是只改日志文字）。
- 副作用可控：连续 5 分钟 CPU/内存不持续爬升（Stalker 全开除外），无 ANR。
- 可复现：重启进程按同一脚本与同一启动方式再跑，命中点与输出一致。

**常见坑**

- CLI 与 server 版本不一致，报 `unable to communicate with remote frida-server`；三处版本对齐。
- `frida-ps -U` 列不出进程：server 非 root 起、SELinux 拦截、端口被占；先 `su -c` 起再查 `netstat`。
- 只 hook `Java_` 导出，样本用 `RegisterNatives` 注册，导出表里根本没有；改断 `JNI_OnLoad` 里 `RegisterNatives` 的第三个参数（方法表）。
- 忘加 `--no-pause`，进程停在 `frida` 提示符，误判「样本不启动」。
- 在 `onLeave` 里调 Java 方法报 `Unable to find thread`；用 `Java.performNow` 或把逻辑挪到 `onEnter`。
- `Memory.writeU32` 写只读页崩溃；先 `Memory.protect(addr, 0x1000, "rwx")`，写完恢复原权限。
- Stalker 全量跟随 10 秒内 ANR；只跟目标线程 + `events.call`，其余 `exclude`。
- 多次 `Java.perform` 嵌套注册同方法，后者覆盖前者；合并到一次 `Java.perform` 并按「反检测 → 业务」排序。
- `apksigner` 只签 v2 时个别 ROM 只认 v1；`--v1-signing-enabled true --v2-signing-enabled true` 都开。
- gadget 用 `libegl.so` 与系统库同名被 linker 抢先解析；换不冲突的名字并同步改 `loadLibrary`。
- `seen` 去重表在长会话里涨内存；设上限或定期清空。
