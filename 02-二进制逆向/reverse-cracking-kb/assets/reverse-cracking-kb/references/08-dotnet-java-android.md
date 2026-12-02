# 08 托管代码与 Android（.NET / Java / APK）

用途：把 .NET、Java、Android 三类「有元数据可依」的目标快速落到真实业务方法，覆盖从反编译、去混淆到 so 层与 il2cpp 的下钻路径。

## 0. 作业线与工具

| 目标 | 平台落点 | 主工具 | 备用 |
|---|---|---|---|
| .NET PE（含单文件/ReadyToRun） | A 线远端 Windows 快照（dnSpy 依赖 WinForms，放远端） | dnSpy、ILSpy、de4dot、`dnfile`（Termux 内静态） | `monodis`、`ikdasm` |
| Java jar/war | 本地 Termux（proot 内 OpenJDK 17） | jadx、CFR、Procyon、`unzip` | `javap -c -p` |
| APK / so | 本地 Android ARM64 | apktool、jadx、Ghidra、Frida、`gdb-multiarch` | `baksmali`、`objdump`（aarch64） |

```bash
# Termux 一次性装齐（proot 内也可）；jadx 走官方 zip，用 java -jar 起
pkg install -y openjdk-17 apktool unzip zip aapt aarch64-linux-gnu-binutils
pip install dnfile androguard
mkdir -p ~/tools && cd ~/tools && curl -LO https://github.com/skylot/jadx/releases/download/v1.4.7/jadx-1.4.7.zip && unzip -oq jadx-1.4.7.zip
```

工作目录：`workspace/re/samples/<sha8>/`，A 线同名目录经 `ssh analyst@10.0.0.21` 访问。

## 1. .NET

### 1.1 读法：IL 与 C# 对照

| IL 指令 | C# 语义 | 分析含义 |
|---|---|---|
| `ldarg.0` / `ldarg.1` | `this` / 第一个参数 | 方法入口处即知参数个数 |
| `ldstr "..."` | 字符串常量 | 直接给出提示串、URL、注册表路径 |
| `newobj instance void [mscorlib]System.Version::.ctor(string)` | `new Version(s)` | 版本解析，常与授权校验相邻 |
| `call` vs `callvirt` | 静态调用 / 虚调用 | `callvirt` 指向接口，需跟到实现 |
| `stfld` / `ldfld` | 字段赋值 / 读取 | 静态字段是配置缓存常驻地 |
| `brtrue` / `brfalse` | `if (x)` / `if (!x)` | 校验结果分支，改这里最省 |
| `switch` | `switch` 跳转表 | 状态机/序列号分段常见 |
| `box` / `unbox.any` | 装箱/拆箱 | 加密前把 `int` 装箱，说明走通用接口 |
| `ldtoken` + `GetTypeFromHandle` | `typeof(X)` | 反射入口的强信号 |

阅读顺序：先在 dnSpy 里 `Ctrl+Shift+K`（搜索）找 `MessageBox`、`Registry`、`License`、`Trial`，再右键 `Analyze` 看调用者，最后在反编译窗口与 IL 窗口之间对齐看分支。

```text
// dnSpy 常用操作（远端）
// F9 断点；F10 步过；F11 步入；Ctrl+G 跳地址
// 右键方法 -> Edit Method (C#) 可直接改 IL 并保存回 exe
// Debug -> Start 后，模块窗口可看动态加载的程序集
```

### 1.2 去混淆

```powershell
# de4dot：先探测再清
de4dot.exe -d C:\work\ab12cd34\app.exe                 # 只检测保护类型
de4dot.exe C:\work\ab12cd34\app.exe -o C:\work\ab12cd34\app_clean.exe
# 保留原名的清法（便于对照）
de4dot.exe --dont-rename C:\work\ab12cd34\app.exe -o C:\work\ab12cd34\app_keep.exe
# 强制指定（ConfuserEx 常见）
de4dot.exe -f C:\work\ab12cd34\app.exe -o C:\work\ab12cd34\app_f.exe
```

ConfuserEx 的六类保护与破法：

| 保护 | 特征 | 破法 |
|---|---|---|
| Anti-Debug（`Debugger.IsAttached`、`DebuggerHidden`） | 每个方法头部 `if (Debugger.IsAttached) Environment.FailFast` | de4dot `-f` 清；或 dnSpy 里 patch 该分支 |
| Anti-Tamper | 方法体被加密，运行时解密到动态方法 | 用 `ConfuserEx-Unpacker` 或运行时 dump（`Module.ResolveMethod` 处 dump IL） |
| Constants（字符串/数值加密） | `ldstr` 全变成 `Class::Method(int)` | de4dot 可还原大部分；残留用运行时 hook `AppDomain.AssemblyResolve` |
| Control Flow | 方法里出现 `switch` + 大数组 | de4dot `-f`；残留改看行为 |
| Reference Proxy | 简单方法被转发到代理类 | de4dot 清代理 |
| Resources 加密 | `.resources` 里是密文，运行时 `Assembly.GetManifestResourceStream` | 断在 `GetManifestResourceStream` 返回处 dump 明文 |

### 1.3 静态配置提取

```python
# dnfile：不执行样本，读 #US 堆原始字符串 + 类型/字段名（Termux 本地可跑）
import dnfile, re
pe = dnfile.dnPE("/work/ab12cd34/app.exe")
data = open("/work/ab12cd34/app.exe", "rb").read()
for m in re.finditer(rb"[\x20-\x7e]{6,}", data):
    s = m.group().decode("ascii", "ignore")
    if any(k in s.lower() for k in ("http", "software\\", "mutex", "licen", "trial", "api")):
        print(hex(m.start()), s)
for t in pe.net.mdtables.TypeDef.rows:                 # 找 License/Trial/Config 类
    name = str(t.TypeName)
    if any(k in name.lower() for k in ("licen", "trial", "config", "crypt", "valid")):
        print("TYPE", t.TypeNamespace, name)
```

```csharp
// 运行时提取（dnSpy 断点处执行）：把静态字段全打出来
foreach (var t in AppDomain.CurrentDomain.GetAssemblies()
         .SelectMany(a => { try { return a.GetTypes(); } catch { return new Type[0]; } }))
    foreach (var f in t.GetFields(BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic))
        try { Console.WriteLine(t.FullName + "." + f.Name + " = " + f.GetValue(null)); } catch { }
```

判据：静态字段里出现 `https://`、`\Software\`、GUID 形态互斥体、Base64 长串，即配置已拿到；只拿到类名说明字段是懒加载，转运行时断点。

### 1.4 单文件发布与 ReadyToRun

```powershell
# 单文件：运行时把内嵌程序集解到临时目录，先让它解一次再抓
$env:DOTNET_BUNDLE_EXTRACT_BASE_DIR = "C:\work\ab12cd34\bundle"
C:\work\ab12cd34\app.exe
dir /s /b C:\work\ab12cd34\bundle\*.dll

# 或直接从包里抽（静态拆包，进程零运行）
dotnet tool install -g single-file-bundler
single-file-bundler extract C:\work\ab12cd34\app.exe -o C:\work\ab12cd34\ext
```

ReadyToRun（R2R）说明：`PEReader` 里可见 `ManagedNativeHeader` 目录，方法体带预编译 ARM64/x64 代码，但 IL 通常仍在，dnSpy 仍能反编译；遇到「IL 为空但方法可执行」即 R2R 被裁剪，改从 native 侧跟（A 线用 x64dbg 跟 `coreclr` 的 `PreStub`）。

判据：`ext/` 下出现 `*.dll` 且能用 dnSpy 打开并看到业务类型，即单文件已拆开；拆开后第一件事是找 `*.runtimeconfig.json` 与 `appsettings.json`，配置常在那里。

## 2. Java

### 2.1 反编译器对比

| 工具 | 强项 | 弱项 | 命令 |
|---|---|---|---|
| jadx | 一站式 APK/jar，反编译 + 资源 + 搜索 | 极端混淆下表达式可读性差 | `jadx -d out app.jar` |
| CFR | 新语法（switch 表达式、record）支持好 | 大 jar 慢 | `java -jar cfr.jar app.jar --outputdir out` |
| Procyon | 泛型与 lambda 还原好 | 更新慢 | `java -jar procyon.jar -o out app.jar` |
| `javap -c -p` | 字节码真相，判断混淆后真实指令 | 无结构 | `javap -c -p -classpath app.jar com.x.Main` |

```bash
# jar 解包与类清单
mkdir -p workspace/re/samples/$S/jar && cd workspace/re/samples/$S/jar && unzip -oq ~/samples/app.jar
find . -name "*.class" | wc -l; ls META-INF/
# 反编译（三个都跑，交叉验证）
~/tools/jadx/bin/jadx -d workspace/re/samples/$S/src ~/samples/app.jar
java -jar ~/tools/cfr.jar ~/samples/app.jar --outputdir workspace/re/samples/$S/cfr
```

### 2.2 war 与 Spring Boot fat jar

```bash
# war：WEB-INF/classes 是业务类，WEB-INF/lib 是依赖
unzip -oq app.war -d workspace/re/samples/$S/war && ls workspace/re/samples/$S/war/WEB-INF/classes | head
# Spring Boot fat jar：BOOT-INF/classes + BOOT-INF/lib，入口看 MANIFEST 的 Start-Class
unzip -p app.jar META-INF/MANIFEST.MF
unzip -oq app.jar -d workspace/re/samples/$S/boot && ls workspace/re/samples/$S/boot/BOOT-INF/classes
# 嵌套 jar 逐个展开，再统一反编译
cd workspace/re/samples/$S/boot/BOOT-INF/lib && for j in *.jar; do mkdir -p ../x/${j%.jar} && unzip -oq $j -d ../x/${j%.jar}; done
```

判据：`Start-Class` 指向的类就是业务入口；在 `BOOT-INF/classes` 里搜 `@RestController`、`@RequestMapping`、`jdbc:`、`redis`，能列出全部业务面。

### 2.3 混淆与反射入口

| 现象 | 含义 | 处理 |
|---|---|---|
| 类名 `a.a.a`、方法 `a()` | ProGuard/R8 混淆 | 看调用链与字符串常量，别追名字 |
| `mapping.txt` 存在 | 有官方混淆映射，可反查原名 | `retrace` 还原堆栈与类名 |
| `Class.forName("...")` + `getMethod` + `invoke` | 反射调用，静态看不到直接引用 | 在 `invoke` 处下断，打印 `Method` 与参数 |
| `MethodHandle` / `LambdaMetafactory` | 动态调用 | 断 `LambdaMetafactory.metafactory` 看实现方法 |
| `String` 由 `char[]` 拼接 | 字符串被拆散防搜索 | 搜 `ldc` 常量片段，或运行时 dump |

```bash
# R8/ProGuard 映射反查
java -jar ~/tools/retrace.jar -verbose mapping.txt stacktrace.txt
```

JVM 字节码速查（判断真实逻辑时按这张表读 `javap`）：

| 指令 | 含义 |
|---|---|
| `aload_0` / `astore_1` | 载入 `this` / 存入局部变量 1 |
| `invokestatic` / `invokevirtual` / `invokeinterface` | 静态 / 实例 / 接口调用 |
| `invokedynamic` | lambda 或字符串拼接 |
| `ldc` / `ldc_w` | 常量池（串、类、方法句柄） |
| `ifeq` / `ifne` / `if_icmpne` | 条件分支（改授权判断就看这里） |
| `goto` / `tableswitch` / `lookupswitch` | 无条件跳转 / 状态机 |
| `new` / `dup` / `invokespecial <init>` | 对象创建 |
| `checkcast` | 强制类型转换，常见于反射后 |
| `monitorenter` / `monitorexit` | 同步块（`synchronized`） |

## 3. Android

### 3.1 APK 组成

| 路径 | 内容 | 分析价值 |
|---|---|---|
| `AndroidManifest.xml` | 组件、权限、`android:debuggable`、`usesCleartextTraffic` | 先看导出组件与入口 Activity |
| `classes.dex` / `classes2.dex`... | DEX 字节码 | 主逻辑 |
| `resources.arsc` | 资源索引 | 字符串/布局定位 |
| `lib/arm64-v8a/*.so` | 原生库 | 核心算法、加固壳 |
| `assets/` | 配置、模型、加密载荷、il2cpp 元数据 | 配置与二次载荷常驻 |
| `META-INF/` | 签名（v1/v2/v3） | 签名校验绕过入口 |
| `res/` | 布局与值 | UI 上的提示串 |

```bash
# 三条命令先摸清底细
aapt dump badging app.apk | head -20          # 包名/版本/权限
unzip -l app.apk | grep -E "\.so$|\.dex$|assets/" | head -30
~/tools/jadx/bin/jadx -d workspace/re/samples/$S/apk_src app.apk
```

### 3.2 apktool 反编译与回编译

```bash
apktool d -f -o workspace/re/samples/$S/apktool app.apk
# 改 smali 后回编译（保持原始签名需另签）
apktool b workspace/re/samples/$S/apktool -o workspace/re/samples/$S/patched.apk
# 生成密钥并签名（Termux 内可跑 keytool/apksigner）
keytool -genkeypair -keystore ~/.eta.jks -alias eta -keyalg RSA -keysize 2048 \
        -validity 3650 -storepass eta123 -keypass eta123 -dname "CN=eta"
apksigner sign --ks ~/.eta.jks --ks-pass pass:eta123 --out workspace/re/samples/$S/signed.apk workspace/re/samples/$S/patched.apk
apksigner verify --verbose workspace/re/samples/$S/signed.apk | head -5
```

判据：`apktool b` 无 `Exception in thread "main" brut.androlib.AndrolibException`，且 `apksigner verify` 输出 `Verifies` + `v1/v2/v3 scheme (true)`，即回编译链路打通；回编译失败九成是 `res` 里有非法文件名或 `framework-res` 版本不匹配（`apktool if` 装框架）。

### 3.3 ARM64 so 分析

```bash
# 结构、依赖、导出函数（JNI 入口是 Java_<包名>_<类>_<方法>）
readelf -h lib/arm64-v8a/libnative.so | head -12; readelf -d libnative.so | grep NEEDED
nm -D --defined-only libnative.so | head -40
strings -a libnative.so | grep -Ei "licen|serial|http|/data/|frida" | head -30
# Ghidra headless（proot 内）
analyzeHeadless ~/gh proj -import libnative.so -processor AARCH64:LE:64:v8A -postScript DumpFunctions.java
```

判据：`nm -D` 出现 `Java_com_x_App_check` 形态导出，或 `JNI_OnLoad` 里 `RegisterNatives` 注册的方法表（Ghidra 里看 `JNIEnv->RegisterNatives` 的第二个参数数组），即找到 Java↔native 边界；`RegisterNatives` 混淆过的样本，导出表只有 `JNI_OnLoad`，必须进 `JNI_OnLoad` 读注册表。

ARM64 关键指令速查：

| 指令 | 含义 | 破解含义 |
|---|---|---|
| `cbz/cbnz w0, loc` | 结果为零/非零跳 | 授权判断最常见的形态 |
| `tbz/tbnz` | 测试位跳 | feature flag 判断 |
| `mov w0, #1` / `ret` | 返回 1 | 函数头 patch 的标准写法 |
| `adrp` + `add` | 取地址 | 定位字符串/表 |
| `ldr w8, [x0, #0x10]` | 结构体字段 | 找 `JNIEnv` 函数表偏移 |
| `bl` / `blr` | 调用 / 间接调用（虚函数） | `blr` 后面常是接口分发 |

### 3.4 动态加载 DEX 的落地位置

| 加载方式 | 落地位置 | 抓法 |
|---|---|---|
| `DexClassLoader` 从 assets 解出 | `/data/data/<pkg>/app_dex/`、`getDir("dex",0)`、`getCacheDir()` | `adb shell ls -l /data/data/<pkg>/` 找新增 `.dex`/`.jar`/`.zip` |
| 内存加载（`InMemoryDexClassLoader`） | 无落地文件，只在 `/proc/<pid>/maps` 出现匿名可执行段 | hook `InMemoryDexClassLoader.$init` 或 `DexFile.openInMemoryDexFile` |
| 加固壳（梆梆/爱加密/360） | `libjiagu*.so`、`libDexHelper.so`，真实 dex 在壳内存 | 壳脱壳点：`DexFile.loadDex`、`defineClass`、`OpenMemory` |
| 插件化（RePlugin/VirtualApp） | `/data/data/<pkg>/app_plugin/`、`/data/user/0/<pkg>/files/` | 监控 `open`/`openat` 含 `.apk`/`.dex` 的路径 |

```bash
# 动态观察：等应用跑起来后看它打开了哪些 dex
adb shell "run-as <pkg> ls -lR /data/data/<pkg>/ 2>/dev/null | grep -E '\.dex|\.jar|\.apk'"
adb shell "cat /proc/$(adb shell pidof <pkg>)/maps | grep -Ei 'dex|jar' | head"
# Frida 侧记录加载
frida -U -f <pkg> -l dex_watch.js --no-pause
```

```js
// dex_watch.js：DexClassLoader 与内存加载双覆盖
Java.perform(function () {
  var DCL = Java.use('dalvik.system.DexClassLoader');
  DCL.$init.overload('java.lang.String', 'java.lang.String', 'java.lang.String',
                      'java.lang.ClassLoader').implementation = function (a, b, c, d) {
    console.log('[DexClassLoader] dex=' + a + ' odex=' + b + ' lib=' + c);
    return this.$init(a, b, c, d);
  };
  try {
    var IMDL = Java.use('dalvik.system.InMemoryDexClassLoader');
    IMDL.$init.overload('java.nio.ByteBuffer', 'java.lang.ClassLoader').implementation = function (buf, cl) {
      console.log('[InMemoryDex] size=' + buf.remaining());
      return this.$init(buf, cl);
    };
  } catch (e) { console.log('InMemoryDexClassLoader absent'); }
});
```

判据：日志里出现 `.dex` 路径或内存大小，且该路径下文件能用 `jadx` 打开看到业务类，即完成落地；只有壳日志没有 dex 路径，说明是内存加载，转 `defineClass` 断点。

### 3.5 Unity il2cpp

| 文件 | 位置 | 作用 |
|---|---|---|
| `global-metadata.dat` | `assets/bin/Data/Managed/Metadata/`（或在 `assets/` 下改名） | 全部类/方法/字符串元数据 |
| `libil2cpp.so` | `lib/arm64-v8a/` | 编译后的 C++ 代码，元数据偏移表 |
| `Il2CppDumper` | 本地/远端 .NET 环境 | 联合二者产出 `dump.cs` 与 `script.json` |

```bash
# Il2CppDumper（proot 内用 mono，或远端 Windows 直接跑 exe；版本过新时加 --metadata-version 31）
mono ~/tools/Il2CppDumper/Il2CppDumper.exe libil2cpp.so global-metadata.dat workspace/re/samples/$S/il2cpp_out
head -60 workspace/re/samples/$S/il2cpp_out/dump.cs
```

判据：`dump.cs` 里出现 `// RVA: 0x... Offset: 0x... VA: 0x...` 与真实类名，即元数据未加密；`global-metadata.dat` 头部不是 `AF 1B B1 FA` 说明被加密，需在 `il2cpp_init` 之后 dump 内存里的还原版本。

### 3.6 签名校验、root、模拟器检测绕过

```js
// 签名校验：假造 PackageManager 返回原签名（先拿到原签名哈希）
Java.perform(function () {
  var PM = Java.use('android.app.ApplicationPackageManager');
  var Sig = Java.use('android.content.pm.Signature');
  var orig = null;   // 填原版签名的 hex 字节数组，例如 Java.array('byte', [...])
  PM.getPackageInfo.overload('java.lang.String', 'int').implementation = function (pkg, flags) {
    var info = this.getPackageInfo(pkg, flags);
    if (orig) info.signatures.value = [Sig.$new(orig)];
    return info;
  };
});
```

```js
// root / 模拟器检测：覆盖常见判定点
Java.perform(function () {
  var Build = Java.use('android.os.Build');
  Build.TAGS.value = 'release-keys';
  var File = Java.use('java.io.File');
  File.exists.implementation = function () {
    var p = this.getAbsolutePath();
    if (/\/su$|\/system\/xbin\/su|magisk|supersu|test-keys/.test(p)) return false;
    return this.exists();
  };
  try { Java.use('com.scottyab.rootbeer.RootBeer').isRooted.implementation = function () { return false; }; } catch (e) {}
  var Runtime = Java.use('java.lang.Runtime');
  Runtime.exec.overload('java.lang.String').implementation = function (cmd) {
    if (/su|which/.test(cmd)) throw Java.use('java.io.IOException').$new('denied');
    return this.exec(cmd);
  };
});
```

判据：`adb shell` 里 `am start` 后应用进入主界面且不再弹「设备异常」，且 `logcat` 里检测类日志显示通过；只改 `Build.TAGS` 仍退出，说明还有 `su` 路径与包名扫描，逐个覆盖。

### 3.7 SSL pinning 三种绕过

```js
// ① 信任所有证书（TrustManager + HostnameVerifier）
Java.perform(function () {
  var X509TM = Java.use('javax.net.ssl.X509TrustManager');
  var TM = Java.registerClass({
    name: 'eta.TrustAllTM', implements: [X509TM],
    methods: {
      checkClientTrusted: function () {},
      checkServerTrusted: function () {},
      getAcceptedIssuers: function () { return []; }
    }
  });
  var SSLContext = Java.use('javax.net.ssl.SSLContext');
  SSLContext.init.overload('[Ljavax.net.ssl.KeyManager;', '[Ljavax.net.ssl.TrustManager;', 'java.security.SecureRandom')
    .implementation = function (km, tm, sr) { this.init(km, [TM.$new()], sr); };
  var HNV = Java.use('javax.net.ssl.HttpsURLConnection');
  HNV.setDefaultHostnameVerifier.implementation = function (v) {
    return this.setDefaultHostnameVerifier(Java.use('javax.net.ssl.HostnameVerifier').$new({
      verify: function () { return true; } }));
  };
});
```

```js
// ② OkHttp CertificatePinner / 新版 pinner
Java.perform(function () {
  try {
    var P = Java.use('okhttp3.CertificatePinner');
    P.check.overload('java.lang.String', 'java.util.List').implementation = function () { return; };
    P.check$okhttp.overload('java.lang.String', 'kotlin.jvm.functions.Function0').implementation = function () { return; };
    Java.use('okhttp3.internal.tls.OkHostnameVerifier').verify
      .overload('java.lang.String', 'javax.net.ssl.SSLSession').implementation = function () { return true; };
  } catch (e) { console.log('okhttp3 pinner absent: ' + e); }
});
```

```js
// ③ 原生层：OpenSSL/BoringSSL 校验回调
var fns = ['SSL_CTX_set_verify', 'SSL_set_verify'];
fns.forEach(function (n) {
  var p = Module.findExportByName(null, n);
  if (p) Interceptor.attach(p, { onEnter(args) { args[1] = ptr(0); } });   // SSL_VERIFY_NONE
});
var gvr = Module.findExportByName(null, 'SSL_get_verify_result');
if (gvr) Interceptor.attach(gvr, { onLeave(r) { r.replace(ptr(0)); } });     // X509_V_OK
```

判据：三种脚本至少一种生效后，`tcpdump -i any -A port 443` 能看到明文 HTTP/2 头或 JSON，且应用请求成功返回业务数据；只有抓包成功但应用报错，说明 pinning 在校验回调之外（如自研 `checkServerTrusted` 内联），继续在 `MessageDigest.digest` 上打点对比。

## 4. 判据与常见坑

**判据（能否定位到真实业务逻辑方法）**

- .NET：在 dnSpy 里能打开到「改哪个字段/分支就改变授权或功能」的方法，并给出行号；反编译结果里业务命名（`LicenseManager.Validate`）或至少语义等价结构清晰。
- Java：能给出 `类#方法(签名)` 到具体字节码分支（`javap` 行号），并能说明该分支由哪个输入决定。
- Android：能定位到 `smali` 方法或 so 内函数地址，并在 Frida/调试器里下断命中一次真实调用。
- il2cpp：`dump.cs` 中有该方法且 RVA 能在 `libil2cpp.so` 里对上（`readelf`/Ghidra 地址一致）。

**常见坑**

- dnSpy 打开就崩：样本带反调试或 CLR 版本不匹配；先 `de4dot -f` 清，再用 `ILSpy` 命令行 `ilspycmd` 反编译，绕开 GUI。
- 单文件发布直接跑在分析机上落地到 `%TEMP%`，被 AV 拦；改用 `single-file-bundler extract` 静态拆。
- jadx 反编译出 `/* compiled code */`（方法体为空），说明命中 native 或壳；直接看 `smali` 或转 so。
- APK 回编译后闪退：`AndroidManifest.xml` 的 `android:debuggable` 被改、或 `v2` 签名缺失；用 `apksigner` 重签并确认 `v2=true`。
- 只替换 `classes.dex` 不改 `META-INF`，v1 签名校验失败；要么重签，要么同时绕过校验。
- so 里 `JNI_OnLoad` 只做 `RegisterNatives`，直接找 `Java_` 导出必然找不到；必须读注册表拿函数指针。
- il2cpp 元数据被加密时，`Il2CppDumper` 报 `metadata magic error`；在 `il2cpp_init` 返回后从内存 dump，而不是用磁盘文件。
- 动态加载的 dex 落地在 `/data/data/<pkg>/` 下，`run-as` 受 `debuggable` 限制；用 `su` 或 Frida 的 `open` hook 记录 fd 后从 `/proc/<pid>/fd` 复制。
- 绕过签名校验只改 `getPackageInfo`，应用改用自研 `MessageDigest` 比对；两处都覆盖。
- 在 Android 14+ 上 `InMemoryDexClassLoader` 的构造签名有变化，hook 时按版本分别 `overload`，一次性写死会抛 `no such method`。
