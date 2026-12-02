# 02-二进制逆向 — 原生二进制、字节码、虚拟机保护、游戏客户端的分析、反混淆与漏洞利用

> 共 **27** 个技能

| 技能 | 说明 | 文件 |
|------|------|:----:|
| [`binary-diff`](./binary-diff/) | 跨版本符号迁移与二进制差分。当你有旧版本的符号/逆向结果，需要快速迁移到新版本时使用。 适用场景：内核缺 PDB 用旧版符号推导、程序更新后批量迁移函数名、应用更新后快速定位新偏移。 核心方法：用 LLM 做结构化差异比对，程序化输入输出，成本极低（200 函数 ~1 元）。 触发关键词：符号迁移、… | 7K |
| [`dotnet-reverse`](./dotnet-reverse/) | .NET / C# 二进制逆向。当目标是 .NET assembly（PE 头含 CLR、.exe/.dll 托管程序）、C# 编译产物（含 NativeAOT）、红队 Sharp* 工具（Rubeus / SharpHound / SharpHound 等）、.NET 混淆程序（ConfuserE… | 5K |
| [`dsl-vm-reverse`](./dsl-vm-reverse/) | 自定义虚拟机 / DSL VM 逆向（IIFE + switch-case opcode 解释器）。当面对自研字节码虚拟机保护、前端风控 JS VM（如 fireye 类）、自定义 opcode 分发器，需要还原 handler 语义、字节码到源码映射、寄存器机或栈机模型、以及验证执行轨迹时使用。 | 8K |
| [`edr-bypass-re`](./edr-bypass-re/) | 逆向防御方实现 → 红队针对性绕过。把 EDR / Defender / AV 的 hook 表、ETW provider、AMSI 实现先逆向出来， 再写针对性的 unhook / 间接 syscall / ETW patch / call stack spoof。对照 MITRE ATT&CK … | 6K |
| [`game-hacking`](./game-hacking/) | 游戏辅助开发全链路助手——覆盖内存读写、协议分析、反编译、Hook 技术、驱动级隐藏、自动化脚本。 支持 C/C++、Python、x86/x64 汇编、DirectX/OpenGL。适用于 PC 端游、Android/iOS 手游、主机游戏。 当用户提到以下任何关键词时必须触发：游戏外挂、游戏辅助… | 8K |
| [`ghidra-reverse`](./ghidra-reverse/) | Use for free/open reverse engineering with Ghidra (headless or GUI), including decompile, cross-refs, and optional Ghidra MCP workflows when IDA is un… | 1K |
| [`go-rust-reverse`](./go-rust-reverse/) | Use for reverse engineering stripped Go and Rust binaries including runtime recognition, pclntab/moduel data recovery, panic strings, and idiomatic de… | 1K |
| [`ida-decompile`](./ida-decompile/) | 使用 IDA Pro MCP 工具逆向工程 libkrkr2.so（Android kirikiroid2）。 当用户要求检查 libkrkr2.so 如何实现某功能、将 Web 移植版的 C++ 代码与原始二进制对比、 查找函数地址、追踪调用链，或理解 NCB 类注册时使用此 skill。 在修复… | 9K |
| [`ida-pro`](./ida-pro/) | IDA Pro 逆向分析。通过 IDAPython 脚本获取反汇编、反编译、字符串、导入表、交叉引用等信息。 | 7K |
| [`ida-reverse-cli`](./ida-reverse-cli/) | IDA Pro 逆向分析辅助技能。当用户提到逆向、反编译、分析二进制/PE/ELF/APK/DLL/SO、破解、找密码、漏洞分析、病毒分析、firmware 固件分析，或需要分析 exe/dll/so/elf/macho/sys 等文件时，务必使用此技能。  Ensure to use this s… | 9K |
| [`ida-smart-patch`](./ida-smart-patch/) | Patch binary code in IDA Pro using natural language — read, assemble, write, verify | 8K |
| [`idapython`](./idapython/) | IDAPython and IDALib script reference for reverse engineering. Activate when the user needs to write IDAPython scripts in IDA, use IDALib for headless… | 37K |
| [`macos-reverse`](./macos-reverse/) | Use for authorized macOS and Mach-O reverse engineering including codesign, Objective-C/Swift recovery, endpoint security surfaces, and Apple platform… | 1K |
| [`malware-analysis`](./malware-analysis/) | Use when analyzing suspected malware through static, dynamic, and behavioral techniques, including IOC extraction, YARA or Sigma rules, sandboxing, an… | 5K |
| [`ollvm-deobfuscation`](./ollvm-deobfuscation/) | 反混淆/控制流平坦化还原（De-OLLVM）方法论（供安全研究/自有应用）。当 native 函数被 OLLVM 混淆（控制流平坦化 Flattening、虚假控制流 BCF、指令替换 SUB）导致 IDA 反编译一团乱、看不懂逻辑时，用于识别分发器、还原真实控制流、恢复可读逻辑。涵盖 OLLVM … | 1K |
| [`patch-diff-exploit`](./patch-diff-exploit/) | N-day 补丁差分到利用。从厂商发布的补丁里反推漏洞点、写 PoC、做成可用的攻击模块。 适用场景：已知 CVE 编号但只有补丁没有 PoC、SRC/红队需要打击未及时更新的资产、N-day 武器化、Patch Tuesday 跟进。 核心方法：拿 before/after 二进制 → 对齐符号 … | 8K |
| [`pwn-chain`](./pwn-chain/) | 从逆向走到可用利用 (Working Exploit) 的全链路工程化方法。 适用场景：拿到了二进制 + 漏洞点 + 目标环境，需要写出一个能稳定打通的 exploit（不是只能本地复现一下、远程一打就崩的脚本）。 覆盖三大方向：栈溢出 / 堆利用 / 内核 pwn。强调"CTF 本地通 → 真实远… | 6K |
| [`radare2`](./radare2/) | Use this skill whenever the user wants to analyze binaries with radare2/r2 from the command line, including reverse engineering, disassembly, function… | 6K |
| [`rev-struct`](./rev-struct/) | Reconstruct data structures by analyzing memory access patterns across functions | 11K |
| [`rev-symbol`](./rev-symbol/) | Restore function symbols by analyzing code patterns, strings, constants, and cross-references | 13K |
| [`reverse-cracking-kb`](./reverse-cracking-kb/) | 全量软件破解与恶意软件逆向工程知识库。当任务涉及 PE/ELF/APK 样本分诊、IDA/Ghidra 静态分析、x64dbg/WinDbg/gdb/Frida 动态调试、脱壳与 IAT 重建、反调试反虚拟机对抗、授权校验定位与补丁/keygen 推导、.NET/Java/Android(il2cp… | 3K |
| [`reverse-engineering`](./reverse-engineering/) | Provides reverse engineering techniques. Use when the main job is to understand how a compiled, obfuscated, packed, or virtualized target works before… | 12K |
| [`reverse-engineering-playbook`](./reverse-engineering-playbook/) | Use when performing reverse engineering on any target: websites, desktop binaries (PE/ELF), mobile apps (APK/IPA), or network protocols. Covers web sc… | 26K |
| [`svc-syscall-trace`](./svc-syscall-trace/) | SVC 系统调用指令追踪与分析（供安全研究/自有应用）。当 App 用内联汇编直接发 svc 指令绕过 libc 标准库函数（导致 Frida hook libc 失效）时，用于识别 svc 指令、解析 syscall 编号、还原它在做什么系统调用。涵盖 arm64 svc 机制、syscall 号… | 1K |
| [`symbolic-execution`](./symbolic-execution/) | 静态符号执行方法论（供安全研究/自有应用）。当需要求解混淆过的指令序列、自动推导某输入约束、还原被 OLLVM/VMP 打乱的逻辑时，用 Angr / Miasm / Triton 做符号执行。涵盖三种引擎选型、符号执行基本流程、约束求解、处理路径爆炸。 | 1K |
| [`unicorn-emulation`](./unicorn-emulation/) | Debug and emulate specific code fragments or functions using the Unicorn engine. Activate when the user wants to emulate a function with Unicorn, trac… | 8K |
| [`vmp-devirtualize`](./vmp-devirtualize/) | 去虚化 / VMP 虚拟化加固分析方法论（供安全研究/自有应用）。当 native 代码被 VMP 类虚拟机保护（真实指令被转成自定义字节码 + 解释器执行）导致完全看不到原始逻辑时，用于识别 VM 结构、分析 handler、还原字节码到 ARM/x86 汇编。涵盖 VM dispatcher/h… | 1K |
