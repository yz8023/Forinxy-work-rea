# 04 动态调试（x64dbg / WinDbg / gdb / Frida）

用途：静态只能看到「可能发生什么」，动态看到「实际发生了什么」。当断点要落在运行时地址上、要在解压后抓内存、要绕反调试，或要在 Android 上快速验证一个函数入参时读本文件。

分工先定：x86/x64 PE 在 Windows 分析机（x64dbg 主力，WinDbg 兜底）；ELF 在 proot 内（gdb + pwndbg）；Android 进程在本机（frida、r2 原生调试）；只有「必须改指令/单步」才用真调试器，其余用 frida 插桩更快。

## 1. 调试器如何工作（先懂机制，才懂为什么断不下来）

| 事件 | 触发源 | 调试器看到的东西 |
|---|---|---|
| 断点命中 | `int3`(0xCC) 被 CPU 执行或硬件地址断言 | `EXCEPTION_BREAKPOINT`，EIP 回退 1 字节（软断点） |
| 单步 | `EFLAGS.TF=1` | `EXCEPTION_SINGLE_STEP` |
| 内存访问违例 | 页保护/`PAGE_GUARD` | `EXCEPTION_ACCESS_VIOLATION`（读/写/执行三态） |
| 硬件断点 | DR0-DR3 + DR7 | `EXCEPTION_SINGLE_STEP`（不修改代码字节） |
| 模块加载 | Loader | `LOAD_DLL_DEBUG_EVENT` |
| 进程/线程创建 | kernel32 | `CREATE_PROCESS_DEBUG_EVENT` / `CREATE_THREAD_DEBUG_EVENT` |
| 调试字符串 | `OutputDebugString` | `OUTPUT_DEBUG_STRING_EVENT` |

三个直接推论：

1. 软断点写 `0xCC` 会改字节 → 校验和/CRC 自检会死；此时用硬件断点或内存断点。
2. 软断点触发时实际停在 `地址+1` → 需要 `把 EIP/PC 减 1` 才能看到原指令（x64dbg 已自动处理）。
3. 反调试的核心就是「检测这些机制」→ 见第 6 节。

## 2. x64dbg

### 2.1 断点类型对照（选错就白等）

| 类型 | 触发条件 | 适用 | 代价 |
|---|---|---|---|
| 软件断点 `F2` | 执行到该地址 | 已知函数入口 | 改 1 字节，可能被校验 |
| 硬件执行断点 | 执行该地址 | 代码段只读/自校验 | 仅 4 个（DR0-3），跨线程共享 |
| 硬件访问断点 | 读/写该地址 | 找「谁改了这段内存」 | 仅 4 个，粒度 1/2/4/8 字节 |
| 内存断点 `Alt+M`→右键 | 该页被读/写/执行 | **抓 OEP 的利器**（对整页设） | 页级，误命中多，速度慢 |
| 条件断点 | 表达式为真才停 | 只关心特定参数/返回值 | 每次命中都求值，慢 |
| DLL 断点 | 模块加载/卸载 | 断在 `LoadLibrary` 之后 | 需先设 `bp` 再跑 |
| 消息断点 | 窗口消息 | GUI 程序找按钮处理 | 需窗口句柄 |
| 异常断点 | 特定异常码 | 反调试/崩溃分析 | 默认全部忽略，需手动加 |

设内存断点抓 OEP 的经典操作：

1. 入口停下后 `Alt+M` 打开内存映射，找 `.text` 段（或最后一个节的解压目标）。
2. 右键 → `Set Memory Breakpoint` → `Access`（或 `Write`）。
3. `F9` 运行；壳解压完成并跳回原代码时会命中。
4. 命中后看 `EIP` 是否落在 `.text` 且上方有 `push ebp; mov ebp, esp`（32 位）或 `sub rsp, 0x??`（64 位）→ 这就是 OEP。

判据：命中的地址在 `.text` 段内、该处指令是标准函数前言、且此后 `call` 的目标是已解析的 API（导入表已恢复），三条齐 = OEP 正确。

### 2.2 条件断点语法（x64dbg 用类 C 表达式）

```text
; 只在第一个参数是 "cmd.exe" 时停
bp CreateProcessW, 0, ".if (utf16(rcx+8) == \"cmd.exe\") { log \"hit\"; pause }"

; 只在返回值为 0 时停
bp CreateFileW
SetBreakpointCondition CreateFileW, "qword(rcx+8) == 0"   ; 视调用约定调整

; 记录每次调用参数但不停（日志断点）
bp VirtualAlloc, 0, ".log \"VA: {rcx} {rdx} {r8} {r9}\""
```

常用命令（x64dbg 命令行）：

| 命令 | 作用 |
|---|---|
| `bp <addr|api>` | 设软断点 |
| `bp <addr>, <name>` | 断点命名 |
| `bd/bp/be` | 禁用/启用 |
| `bc` | 清除 |
| `SetHardwareBreakpoint addr, rw, size, type` | 硬件断点（`type`: `x`/`r`/`w`） |
| `bpx <api>` | 断在 API 入口（自动解析导入） |
| `r <reg>=<val>` | 改寄存器 |
| `dump <addr>` | 看内存 |
| `s` / `sn` | 单步进入/跳过 |
| `run` / `pause` / `StepInto` | 流程控制 |
| `memmapdump` | 导出内存映射 |
| `scriptload` / `scriptcmd` | 执行脚本 |
| `savedata <file>, <addr>, <size>` | **把内存 dump 到文件（脱壳必备）** |

### 2.3 x64dbg 脚本（`.xdr`/`.txt` 都能跑）

```text
// 目的：自动跑到 OEP 后 dump 并记日志
SetMemoryBreakpoint 0x401000, 0x1000, "x"
run
log "OEP hit at {eip}"
savedata "C:\Users\analyst\out\dump_401000.bin", 0x400000, 0x50000
log "dump done"
```

批量自动化（命令行启动 + 脚本）：

```powershell
# 目的：无界面跑一遍并留日志。预期：x64dbg 退出，out\run.log 有内容
& "C:\Tools\x64dbg\x64dbg.exe" -a "C:\Users\analyst\samples\a.exe" -c "scriptload C:\Users\analyst\tools\run.txt"
```

Trace 记录（`Trace` 菜单 / `TraceRecord`）：

- `Trace into`：记录每条指令的寄存器与内存快照，文件按 GB 涨，先用 `SetTraceCondition` 限范围。
- 用途：花指令/自修改代码回放、找「哪条指令把寄存器改坏」。
- 注意：trace 会严重拖慢，且遇到 `int3` 异常处理逻辑时行为会变，非必要不开。

判据：trace 文件里能看到从入口到目标函数的完整指令流，且指令数与预期量级一致；出现大量重复同一地址 = 卡在循环或异常循环里，先处理反调试再 trace。

## 3. WinDbg（内核/崩溃/无 x64dbg 时的兜底）

| 命令 | 作用 |
|---|---|
| `!analyze -v` | 崩溃根因、异常码、调用栈、模块版本 |
| `!peb` | PEB：命令行、环境变量、已加载模块、ImageBase |
| `!teb` | TEB：栈边界、SEH 链 |
| `lm` / `lmf` | 模块列表 / 带路径 |
| `bp` / `bm` | 断点 / 按符号批量断点（`bm kernel32!CreateFile*`） |
| `ba r1 <addr>` | 硬件读断点（`ba e1` 执行、`ba w1` 写） |
| `.writemem <file> <start> <end>` | **dump 内存到文件** |
| `!address` | 地址空间布局（找可执行私有内存＝注入代码） |
| `!vprot` | 单页保护属性 |
| `.reload /f` | 强制重载符号 |
| `s -a <start> <end> "MZ"` | 内存搜索 |
| `~*k` | 所有线程栈 |

```text
0:000> .sympath srv*C:\symbols*https://msdl.microsoft.com/download/symbols
0:000> .reload /f
0:000> bp kernel32!VirtualAllocEx
0:000> g
0:000> !address            // 找 MEM_PRIVATE + PAGE_EXECUTE_READWRITE 区域
0:000> s -a 0x00000000 L?0x7fffffff "MZ"
0:000> .writemem C:\out\hollow.bin 0x400000 L?0x80000
0:000> !analyze -v
```

判据：`!address` 里出现 `MEM_PRIVATE` + `PAGE_EXECUTE_READWRITE` 且不属于任何模块 → 高度可疑（shellcode/反射加载）；对该区域 `u` 反汇编能出有意义指令即确认。

## 4. gdb / pwndbg / gef（ELF，proot 内）

```bash
# 目的：装 pwndbg（选一个，别混装 gef）
proot-distro login ubuntu -- bash -lc '
apt install -y gdb python3-pip git
git clone https://github.com/pwndbg/pwndbg /opt/pwndbg && cd /opt/pwndbg && ./setup.sh
echo "source /opt/pwndbg/gdbinit.py" >> ~/.gdbinit
'
gdb -q ./sample.elf -ex 'start' -ex 'vmmap' -ex quit
```

核心命令（pwndbg 增强）：

| 目的 | 命令 |
|---|---|
| 内存布局/权限 | `vmmap` |
| 堆块 | `heap` / `vis_heap_chunks` |
| 栈 | `stack 40` / `telescope $sp 30` |
| 寄存器 | `regs` / `info registers` |
| 反汇编上下文 | `context` / `ctx` |
| 任意地址解析 | `xinfo <addr>`（属于哪个映射/符号） |
| 搜索 | `search -t string "/bin/sh"` / `search -p <pattern>` |
| 断点（符号缺失时） | `b *0x1140` / `hbreak *0x1140` |
| 观察点 | `watch *(int*)0x...` |
| 调用函数 | `call ((int(*)(char*))strlen)("abc")` |
| 跳过校验 | `set $pc = $pc + <offset>` / `jump *0x...` |
| 内存 dump | `dump memory out.bin 0x400000 0x500000` |

```gdb
# 目的：在 Android ARM64 上附加到进程并看 JNI 调用（gdb 需 root + ptrace 允许）
gdb -q -p $(pidof com.target.app)
(gdb) set pagination off
(gdb) info sharedlibrary
(gdb) b *0x7a1b2c3d4e
(gdb) c
```

判据：`vmmap` 里目标地址有 `r-xp` 映射且 `info symbol <addr>` 给出所属模块（或明确 "no symbol matches" 但在模块区间内），否则说明基址/进程错了。

lldb 等价：`image list`、`b <addr>`、`register read`、`memory read`、`process launch --stop-at-entry`、`script lldb.frame`。Android 上 `lldb-server` 可用但配置成本高，优先 frida。

## 5. Frida 快速插桩（Android 首选，Windows 也能用）

```javascript
// 目的：Hook JNI 层字符串比较，打印比较双方（找校验/找密码最常用）
Java.perform(function () {
  var S = Java.use("java.lang.String");
  S.equals.implementation = function (o) {
    var r = this.equals(o);
    console.log("[equals] " + this + " == " + o + " -> " + r);
    return r;
  };
});
```

```javascript
// 目的：Hook native 导出函数，打印参数与返回值（ARM64 前 8 个参数在 x0-x7）
var m = Process.getModuleByName("libnative.so");
var f = m.getExportByName("check_license");
Interceptor.attach(f, {
  onEnter: function (args) {
    console.log("arg0=" + args[0] + " arg1=" + args[1].readUtf8String());
    this.buf = args[0];
  },
  onLeave: function (ret) {
    console.log("ret=" + ret);
    console.log(hexdump(this.buf, { length: 64 }));
  }
});
```

```javascript
// 目的：枚举所有模块与导出，快速定位"哪个 so 在做校验"
Process.enumerateModules().forEach(function (m) {
  console.log(m.name + " " + m.base + " size=" + m.size);
});
```

```bash
# 目的：spawn 模式启动并注入（绕过启动期反调试的第一选择）
frida -U -f com.target.app -l hook.js --no-pause
# 已运行进程附加
frida -U -n com.target.app -l hook.js
# 只列导出
frida -U -f com.target.app -q -e "console.log(JSON.stringify(Module.enumerateExports('libnative.so').slice(0,20)))"
```

Frida 反检测对抗（自家靶场/授权测试）：改 `frida-server` 名字与端口、`-l` 加载前先 `Interceptor` 掉 `strstr`/`fopen` 对 `frida`、`gum-js-loop`、`linjector` 的检查；`frida-gadget` 注入到重打包 APK 更隐蔽。

判据：hook 打印出的参数与你静态看到的调用点一致（如静态里 `strcmp(input, "ABCD-1234")`，hook 后确实收到该常量）→ 校验点确认。

Windows 侧 frida 用法相同（`frida -f sample.exe -l hook.js`），但壳样本常检测 `frida` 模块名，优先 x64dbg。

## 6. 反调试手段与替代方案

| 手段 | 检测原理 | 绕过 |
|---|---|---|
| `IsDebuggerPresent` | PEB.BeingDebugged | patch 返回值 / hook / 清 PEB 标志 |
| `CheckRemoteDebuggerPresent` | `NtQueryInformationProcess` | hook 该 API 返回 0 |
| `NtQueryInformationProcess(ProcessDebugPort=7)` | 调试端口 | hook 或改返回 |
| `NtSetInformationThread(HideFromDebugger=0x11)` | 线程对调试器隐身 | 在调用处下断，跳过或改参数 |
| `NtQueryObject` 检测调试对象句柄 | 句柄类型名 | TitanHide 或 hook |
| 时序检测（`rdtsc`/`GetTickCount`） | 单步让时间暴涨 | 硬件断点代替单步；hook 时间函数 |
| 异常自检（`int3`/`int 2d`/SEH） | 异常没被自己捕获=有调试器 | 配置异常传递给程序；`Shift+F7` 忽略 |
| 父进程检测 | 父进程不是 explorer | 用 `CreateProcess` 伪造父进程或从 explorer 起 |
| 窗口/类名枚举 | `FindWindow("OLLYDBG")` | 改调试器窗口类名 / TitanHide |
| 硬件断点检测（DR 清零） | `GetThreadContext` 看 DR | 用内存断点替代 |
| 代码校验（CRC/哈希） | 软断点改了字节 | 硬件断点 + 内存断点 |
| `ptrace(PTRACE_TRACEME)` 自我附加（Android/Linux） | 二次附加失败 | patch `ptrace` 返回 0（`frida` 或 `LD_PRELOAD`） |
| `TracerPid` 读 `/proc/self/status` | 非 0 即有调试器 | hook `open/read` 或改文件内容 |

替代路线（按成本从低到高）：

1. **不用调试器**：frida 插桩 / API monitor / ETW / Procmon 先拿行为。
2. **硬件断点**：不改字节，4 个够用于关键校验点。
3. **TitanHide**（内核驱动，Win7-10 可用）：对目标进程隐藏调试器；需关签名强制、开测试模式。
4. **模拟执行**：Unicorn/qiling 跑关键函数，完全无调试器痕迹（见 03 号文件第 4.4 节）。
5. **改样本**：patch 掉反调试调用（记录偏移，用于报告）；注意会改变哈希，产物另存。

```text
; x64dbg 里跳过 IsDebuggerPresent 的典型操作
; 1) 在反汇编窗口 Ctrl+G 到 IsDebuggerPresent，F2 下断
; 2) 命中后 F8 步过，看 eax/rax
; 3) rax=1 时在下一行右键 → "Set EIP here" 或直接把 rax 改 0
```

判据：反调试绕过成功的标志是「原本在 N 秒内退出的样本现在能继续跑并到达我们关心的函数」；仅断点命中不算绕过。

## 7. Trace 与复现记录

一份能复现的动态记录必须包含：

```markdown
## 动态记录 <sha16>
- 环境：Win10 22H2 x64 / x64dbg 2024.x / 无网络（INetSim 10.0.0.1）
- 断点：<类型> <地址/API> <条件> <命中次数>
- 关键栈：<地址>: <调用链，含参数>
- 内存变化：<地址区间> <改前/改后摘要>
- 绕过动作：<偏移> <原指令> <改后>（仅记录，产物另存）
- 网络：<方法> <URL> <请求体摘要>
- 结论：<校验点/密钥/配置地址>
```

判据：把这份记录交给另一个人，他按记录能在同一镜像上重现同样的命中 → 记录合格。缺环境版本或缺断点条件 = 不可复现。

## 8. 常见坑

| 坑 | 现象 | 处理 |
|---|---|---|
| 软断点被自校验发现 | 程序立刻退出/跑飞 | 换硬件断点或内存断点 |
| 硬件断点跨线程失效 | 只在主线程命中 | 对每个线程设，或用内存断点 |
| 内存断点设在未映射页 | 设置成功但永不命中 | 先 `Alt+M` 确认页已映射且权限匹配 |
| 异常全部"传递给程序" | 程序崩溃在第一次 `int3` | 只把特定异常码交回，其余拦下 |
| 在 64 位下用 32 位寄存器名 | 表达式全错 | x64dbg 用 `rcx/rdx/r8/r9`，`ecx` 只取低 32 位 |
| frida spawn 后进程秒退 | 反调试在 `JNI_OnLoad` 前 | 先 hook `fork`/`exec`，或用 gadget |
| gdb 附加 `ptrace: Operation not permitted` | Android Yama/权限 | root 后 `echo 0 > /proc/sys/kernel/yama/ptrace_scope` |
| 用 `pause` 后忘记恢复 | 后续所有调用都卡住 | 记日志的断点用 `.log` 而不是 `pause` |
| trace 文件撑爆磁盘 | 分析机卡死 | 先 `SetTraceCondition` + 限条数 |
| 改了样本不记偏移 | 报告无法复现 | 每条 patch 记录 `<文件偏移> <原字节> <新字节>` |

## 9. 三条判据汇总（回答"我到底断对没有"）

1. **断点是否命中**：命中地址 = 你算的运行时地址（`模块基址 + RVA`）；若用的是 API 名断点，看 `Alt+M` 里该模块是否已加载（延迟加载会导致 `bpx` 无效）。
2. **调用栈是否可信**：栈回溯出现 `???` 或明显不可能的返回地址 → 栈被改过（壳/恶意代码常见），改用「EBP 链手工回溯」或硬件断点在返回地址上。
3. **停在正确的执行上下文**：寄存器里的参数与你静态推导的一致（例如静态见 `push 0x20; push 0x3000; call VirtualAlloc`，运行时 `rdx=0x3000, r8=0x20`）→ 上下文正确。
