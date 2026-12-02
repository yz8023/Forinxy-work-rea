# 01-移动端逆向 — Android / iOS 应用的静态与动态逆向、脱壳、Hook、重打包、运行环境操控

> 共 **37** 个技能

| 技能 | 说明 | 文件 |
|------|------|:----:|
| [`ad-removal`](./ad-removal/) | 安卓 App 去广告 / 去开屏弹窗净化专项（供自有设备净化使用）。当需要去除应用内的开屏广告、插屏广告、Banner、信息流广告、更新弹窗、强制弹窗时使用。配合 jadx 定位、MT 管理器/apktool 改 smali、frida 动态验证。 | 1K |
| [`ai-reverse-workflow`](./ai-reverse-workflow/) | AI 辅助安卓逆向的标准工作流（供安全研究/自有应用分析，尤其适合零基础）。当用户丢来一个 APK 说"帮我分析/看看/改一下"但没说清怎么做时，用这套流程系统地推进：先侦察→再定位→后动手→最后验证，并说明每步该调哪个 MCP 工具/技能。 | 2K |
| [`android-dynamic-analysis`](./android-dynamic-analysis/) | Performs runtime dynamic analysis of Android applications using Frida, Objection, and Android Debug Bridge to observe application behavior during exec… | 15K |
| [`android-emulator-control`](./android-emulator-control/) | Production-ready scripts for Android app testing, building, and automation. Provides semantic UI navigation, build automation, log monitoring, and emu… | 7K |
| [`android-gradle-logic`](./android-gradle-logic/) | Expert guidance on setting up scalable Gradle build logic using Convention Plugins and Version Catalogs. | 6K |
| [`android-pentest`](./android-pentest/) | 安卓应用渗透测试 — APK分析、Hook、自动化测试、运行态驱动、签名恢复、抓包分析 | 2K |
| [`android-release-signing`](./android-release-signing/) | Build, sign, and prepare Android APK and AAB for release. Handles version bumping, building, zipalign (APK), and signing with JKS keystore. Outputs De… | 3K |
| [`android-reverse-engineering`](./android-reverse-engineering/) | Decompile Android APK, XAPK, JAR, and AAR files using jadx or Fernflower/Vineflower. Reverse engineer Android apps, extract HTTP API endpoints, trace … | 33K |
| [`android-studio`](./android-studio/) | Master Android Studio IDE with debugging, profiling, refactoring, and productivity shortcuts. | 10K |
| [`android-unpack-frida`](./android-unpack-frida/) | Android APK脱壳工具（android脱壳）与加固破解工具 - Frida-based dynamic unpacker for commercial protections (360, Baidu, Tencent, IJIAMI, Bangcle, AliProtect). Extrac… | 19K |
| [`android-unpacking-methods`](./android-unpacking-methods/) | 安卓加固(壳)识别与脱壳手法速查（供安全研究/自有应用分析）。当遇到 APK 被加固(360加固/爱加密/梆梆/腾讯乐固/娜迦/顶像/几维等)、jadx 打开看不到真实代码、dex 是壳的 stub、需要脱壳(dump 真实 dex)时使用。 | 1K |
| [`apk-clues-extract`](./apk-clues-extract/) | Extract vendor-specific GATT Service and Characteristic UUIDs from Android APK / XAPK files and emit a CLUES-formatted JSON (`CLUES_data_LLM_Android.j… | 145K |
| [`apk-reverse-cli`](./apk-reverse-cli/) | 在 CLI 环境下做 Android APK 逆向时使用。适用于 APK 解包、Java 反编译、smali 修改、重打包、Frida 动态 Hook，以及按需切换到 so/native 分析。优先使用本机已安装的 jadx、apktool、frida、adb、ida-reverse、radare2… | 7K |
| [`apktool-decode`](./apktool-decode/) | Android APK unpacking and resource extraction tool for reverse engineering. Use when you need to decode APK files, extract resources, examine AndroidM… | 25K |
| [`app-teardown-analysis`](./app-teardown-analysis/) | APP（Android APK / iOS IPA）一站式拆包与全链路分析。当用户需要对一个 APP 进行逆向拆包、SDK 与第三方依赖识别（含厂商与功能映射）、域名与 IP 归属（云厂商）梳理、安全风险评估、沙箱动态运行与流量抓包、产出架构图、行业调研报告以及优化整改建议时使用本 skill。触发… | 5K |
| [`dex-dump`](./dex-dump/) | Dump DEX files from a running Android app for unpacking/deobfuscation. Activate when the user wants to unpack an Android APK, dump DEX from memory, ex… | 7K |
| [`flutter-reverse`](./flutter-reverse/) | Flutter 应用逆向专项。当分析 Flutter 引擎打包的安卓 App（识别标志：libflutter.so、libapp.so、assets/flutter_assets/、kernel_blob.bin）需要分析 Dart 逻辑、抓包（Flutter 不走系统代理）时使用。 | 1K |
| [`frida-hook`](./frida-hook/) | Generate Frida hook scripts using modern Frida API. Activate when the user wants to write Frida scripts, hook functions at runtime, trace calls or arg… | 20K |
| [`frida-scripts`](./frida-scripts/) | Frida 动态插桩常用脚本速查（供安全研究/自有应用分析）。当需要用 frida hook 安卓应用、绕过 SSL Pinning（证书校验）、绕过 root/模拟器/调试检测、hook Java/native 函数改返回值、dump 内存/参数、跟踪加密函数调用时使用。 | 3K |
| [`hybrid-h5-reverse`](./hybrid-h5-reverse/) | 混合应用(H5/WebView/Cordova/uni-app/React Native)逆向专项（供安全研究/自有应用分析）。当 App 主要逻辑是网页(WebView 加载 H5)、需要分析 JS 代码、调试 WebView、hook JSBridge、还原 uni-app/RN 的 JS bu… | 1K |
| [`ios-decrypt`](./ios-decrypt/) | Dump decrypted iOS app binaries (砸壳) from jailbroken devices using frida-ios-dump. Activate when the user wants to decrypt an iOS app, dump an IPA fro… | 5K |
| [`jadx-decompile`](./jadx-decompile/) | Android APK decompiler that converts DEX bytecode to readable Java source code. Use when you need to decompile APK files, analyze app logic, search fo… | 35K |
| [`kernel-syscall-hook`](./kernel-syscall-hook/) | 内核级 / 系统服务级 Hook 方法论（供安全研究/自有设备）。当标准 Java/Native Hook 被 App 检测或绕不过时，需要在更底层（system_server 系统服务、syscall/内核）拦截环境探测（root 检测、调试检测、frida 检测）。涵盖 KernelSU/APa… | 1K |
| [`memory-integrity-bypass`](./memory-integrity-bypass/) | 内存完整性校验（.text 校验/CRC 自校验）对抗方法论（供安全研究/自有应用）。当加固会扫描代码段检测你是否 patch 过 SO/dex（inline hook 或字节修改被发现导致闪退）时，用于分析校验点、维持内存视图一致性、绕过完整性检测。涵盖 .text CRC 校验、mprotect… | 1K |
| [`mobile-reverse`](./mobile-reverse/) | Use for authorized Android or iOS application reverse engineering and security testing, including APK or IPA analysis, runtime instrumentation, SSL pi… | 4K |
| [`mt-mcp-analyzer`](./mt-mcp-analyzer/) | MT管理器MCP服务专用APK分析技能。基于MT管理器的mt_mcp服务对APK文件进行深度分析（支付功能、敏感字符串、类结构、资源等），生成结构化分析报告。当用户需要分析APK时触发此技能。 | 49K |
| [`noroot-hook`](./noroot-hook/) | 免 Root Hook 注入专项（供安全研究/自有应用分析）。当设备没 Root 又想动态 hook、修改应用行为时使用——LSPatch 把 Xposed 模块寄生进目标 APK、SimpleHook/太极免root、Frida Gadget 内嵌。适合无 root 环境的动态分析。 | 1K |
| [`packer-identify`](./packer-identify/) | 安卓加固壳精准识别特征库（基于 APKiD 规则整理，供安全研究/自有应用分析）。当需要判断一个 APK 用了哪家加固/壳/保护/混淆（看 lib 里的 so 名、assets 特征、类名特征）时使用，识别后再配合 android-unpacking 技能选对应脱壳方法。 | 2K |
| [`reverse-patch-techniques`](./reverse-patch-techniques/) | 安卓逆向常见 patch 与绕过手法速查（供安全研究/自有应用分析使用）。当需要去除校验、修改函数返回值、nop 跳转、frida hook、脱壳、绕过抓包证书校验（SSL Pinning）、绕过 root/模拟器检测时使用。配合 SOMCP（改 so 汇编）、MT 管理器（改 smali/APK）… | 2K |
| [`root-hiding-kb`](./root-hiding-kb/) | Android Root 全生态深度知识库（63 篇 / 9 章 / 43000+ 行）。当任务涉及 Magisk、KernelSU、APatch、Kitsune Mask 框架原理与源码、Zygisk/Shamiko/SUSFS/TrickyStore 隐藏机制、Momo/Ruru/Hunter/… | 1K |
| [`signature-bypass`](./signature-bypass/) | 绕过 APK 签名校验 / 防二次打包检测专项（供安全研究/自有应用分析）。当重打包后 App 闪退、提示"签名不一致/请到官方渠道下载/校验失败"，需要过签名校验（getPackageInfo/signatures 比对）、过完整性校验时使用。 | 1K |
| [`simplehook-config`](./simplehook-config/) | 根据 Android 应用逆向分析结果（Smali、Java、方法签名、字段签名等） 自动生成或修复符合 SimpleHook 标准格式的 Hook 配置 JSON。 支持配置生成、配置修复、Smali 解析、类型识别、Mode 自动匹配等功能。 | 9K |
| [`smali-repack`](./smali-repack/) | Smali 精修与重打包实战（供安全研究/自有应用分析）。当需要看懂/修改 smali 代码、改方法返回值、改常量、注入代码、然后用 apktool/MT 回编译并重签名安装时使用。配合 MT 管理器（直接改 smali）或 apktool（命令行回编）。 | 1K |
| [`solab-lorebook`](./solab-lorebook/) | APK 修改助手的内置知识书（Lorebook / JSON 格式，可直接导入角色卡或知识库系统）。包含内置工具链闭环流程（分析→定位→patch→签名→验签）、广告 SDK 特征、修改风险评估、APK 精简与脱壳判断依据，以及 MT MCP 作为可选外部工具的接入条件。当需要为 APK 分析与修改… | 13K |
| [`unity-il2cpp-dump`](./unity-il2cpp-dump/) | Dump Unity IL2CPP symbols from iOS/Android builds. Extract method names, addresses, and type info from IL2CPP binaries and global-metadata.dat, then g… | 10K |
| [`unity-il2cpp-reverse`](./unity-il2cpp-reverse/) | Unity 游戏逆向专项（IL2CPP / Mono）。当分析 Unity 引擎打包的安卓游戏 App（识别标志：assets/bin/Data/、libil2cpp.so、libunity.so、global-metadata.dat）需要还原 C# 逻辑、导出符号、改数值时使用。 | 1K |
| [`xposed-module`](./xposed-module/) | 指挥 AI 生成完整的 Xposed/LSPosed 模块工程（供安全研究/自有应用的 hook 与定制）。当用户想"写一个模块 hook 某 App 的某方法""改返回值/参数""做个 LSPosed 插件"时使用。AI 按标准结构逐个创建文件（Manifest、xposed_init、hook … | 3K |
