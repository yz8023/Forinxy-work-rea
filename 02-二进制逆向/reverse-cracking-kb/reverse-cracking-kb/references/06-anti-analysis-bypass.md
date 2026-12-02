# 06 反分析对抗（Anti-Analysis Bypass）

用途：带反调试、反虚拟机、反沙箱、混淆的样本，按「检测点 → 观测命令 → 绕过动作 → 判据」把执行流推到真实逻辑，覆盖远端 x86 分析机与本地 Android ARM64 两条作业线。

## 0. 两条作业线与工具落点

| 线 | 平台 | 样本形态 | 动态工具 | 调用方式 |
|---|---|---|---|---|
| A 线 | 远端 x86_64 分析机（Windows 10/11 快照，可回滚） | PE32 / PE32+ | x64dbg + ScyllaHide / TitanHide、WinDbg、Procmon、Frida for Windows | 本机只做静态与调度，动态一律 `ssh analyst@<远端IP>` 执行 |
| B 线 | 本地 Android ARM64 + Termux + proot | ELF / APK / so | frida-server、gdbserver、`strace`、Unicorn（`pip install unicorn`） | 本机直跑，Ghidra headless 在 proot 内跑 |

工作目录两端同名，换机不重拼路径：

```bash
# B 线（Termux，本机）
S=$(sha256sum ~/samples/sample.bin | cut -c1-8); mkdir -p workspace/re/samples/$S && cd workspace/re/samples/$S
file ~/samples/sample.bin; readelf -h ~/samples/sample.bin | head -25
termux-wake-lock   # 防调试中途被系统挂起

# A 线（远端，本机通过 ssh 下命令）
ssh analyst@10.0.0.21 'S=$(sha256sum /samples/s.bin | cut -c1-8); mkdir -p /work/$S && echo /work/$S'
```

判据：两条线都要先把「样本是否跑得起来」钉死——A 线能弹出样本首窗或产生首条子进程，B 线 `run-as` 或 `app_process` 后 PID 存活 30s 以上。跑不起来先解决装载问题，别急着找反调试。

## 1. 反调试：检测点与绕过

### 1.1 检测点清单（x86/Windows）

| 编号 | 检测点 | 实现位置 | 观测信号 |
|---|---|---|---|
| D1 | `IsDebuggerPresent` | `kernel32` → `PEB.BeingDebugged`（x86 `fs:[0x30]+2`，x64 `gs:[0x60]+2`） | 返回 1 即中断 |
| D2 | 直接读 PEB | 内联汇编 / `NtCurrentTeb()` | 无 API 调用，只有 `mov rax, gs:[0x60]` |
| D3 | `NtQueryInformationProcess(ProcessDebugPort=7)` | `ntdll` | 回填非 0 |
| D4 | `NtQueryInformationProcess(ProcessDebugFlags=0x1F)` | `ntdll` | 回填 0 表示被调试（语义反的） |
| D5 | `NtQueryInformationProcess(ProcessDebugObjectHandle=0x1E)` | `ntdll` | `STATUS_PORT_NOT_SET` 之外即被调试 |
| D6 | `CheckRemoteDebuggerPresent` | `kernel32` | 回填 TRUE |
| D7 | 硬件断点 Dr0-Dr3 / Dr7 | `GetThreadContext` / `NtGetContextThread` | Dr0-Dr3 ≠ 0 或 Dr7 低 8 位 ≠ 0 |
| D8 | 时间差 `rdtsc` / `QueryPerformanceCounter` / `GetTickCount` | 裸指令或 API | 两次取样差 > 阈值（常见 0x1000-0x100000 周期） |
| D9 | SEH + Trap Flag 单步异常 | `push handler; popfd` 置 TF | 无异常发生即判定被调试 |
| D10 | `NtSetInformationThread(ThreadHideFromDebugger=0x11)` | `ntdll` | 调试器收不到该线程事件 |
| D11 | 调试对象探测 | `NtQueryObject(ObjectTypesInformation)` 找 `DebugObject` 类型计数 | 计数 > 0 |
| D12 | 父进程 / 启动器判断 | 读 PEB `ProcessParameters` 的父 PID，比对 `explorer.exe`/`services.exe` | 父进程是 `x64dbg.exe` 直接退出 |
| D13 | 窗口/类名枚举 | `EnumWindows` + `FindWindowA("OLLYDBG")`、`"ID"` 类、`"x64dbg"` | 命中即走垃圾分支 |
| D14 | 异常端口 | `NtQueryInformationProcess(ProcessDebugObjectHandle)` + `DebugActiveProcess` 失败判断 | 见 D5 |
| D15 | `CloseHandle(0xFFFFFFFF)` / `INVALID_HANDLE_VALUE` | 未调试时抛 `EXCEPTION_INVALID_HANDLE` | 异常未发生即被调试 |
| D16 | `INT 2D` / `INT 3` 字节扫描 | 自身代码段 `0xCC` 计数 | 扫描到自身被下断即判定 |

### 1.2 观测命令（定位检测点，不做判断）

```bash
# 静态先看导入了什么（B 线同样适用）
python - <<'PY'
import pefile,sys
pe=pefile.PE("/work/ab12cd34/s.bin")
for e in pe.DIRECTORY_ENTRY_IMPORT:
    print(e.dll.decode(), [i.name.decode() for i in e.imports if i.name][:20])
PY

# 远端动态：x64dbg 命令行先布"探针断点"，只观测不改
# （x64dbg 底部命令框逐条输入）
bpx IsDebuggerPresent
bpx CheckRemoteDebuggerPresent
bpx NtQueryInformationProcess
bpx NtSetInformationThread
bpx GetThreadContext
bpx QueryPerformanceCounter
bpx GetTickCount
run
```

```js
// 观测脚本：只统计调用，不改返回值（Frida attach 模式）
const names = ['IsDebuggerPresent','CheckRemoteDebuggerPresent',
               'NtQueryInformationProcess','NtSetInformationThread',
               'GetThreadContext','QueryPerformanceCounter','GetTickCount'];
for (const n of names) {
  const p = Module.findExportByName(null, n);
  if (!p) continue;
  Interceptor.attach(p, {
    onEnter(args) { console.log(`[call] ${n} from ${this.returnAddress}`); },
    onLeave(r) { console.log(`[ret ] ${n} -> ${r}`); }
  });
}
```

判据（观测阶段）：日志里出现「一次 `NtQueryInformationProcess` 紧接着条件跳转后进程退出/进入死循环」，即锁定了 D3-D5 家族。`GetTickCount` 在启动 2 秒内被调用两次以上且间隔被比较，锁定 D8。

### 1.3 绕过动作

**① 通用隐藏（优先，成本最低）**。远端装 ScyllaHide，profile 直接覆盖 D1-D14：

```ini
; x64dbg\plugins\scylla_hide.ini 关键项（值 1 = 启用该 hook）
[Profile0]
DefaultProfile=1
HookNtQueryInformationProcess=1
HookNtSetInformationThread=1
HookNtQuerySystemInformation=1
HookNtQueryObject=1
HookNtClose=1
HookNtCreateThreadEx=1
HookOutputDebugStringA=1
HookGetTickCount=1
HookGetTickCount64=1
HookNtQueryPerformanceCounter=1
HookNtQuerySystemTime=1
HookNtYieldExecution=1
HookKiUserExceptionDispatcher=1
HookNtSetContextThread=1
HookNtContinue=1
HookNtProtectVirtualMemory=0
HookNtCreateSection=0
```

加载后在 x64dbg 菜单 `Plugins → ScyllaHide → Options` 勾 `Autostart`，再 `File → Restart` 让隐藏先于样本第一条指令生效（顺序错则首检必触发）。

**② 定点 patch（样本反调试内联、ScyllaHide 够不着时）**：

```text
// x64dbg 命令行：把条件跳转反转，让"被调试"分支永远不走
// 1) 断在判定后
bpx 0x004018A2
run
// 2) 看清寄存器后原地反转（示例：jne -> je 或直接 jmp）
asm 0x004018A2, "jmp 0x004018C0"
// 3) 让改写生效并记录
patchesave "C:\work\ab12cd34\patched.exe"
// 4) 硬件断点清零（D7 类需要）
SetHardwareBPX 0, 0
```

**③ 时间类（D8）**：单步 patch `rdtsc` 结果不现实，改为 hook：

```js
// 让 rdtsc / QPC 差值恒定，同时保持"时间在流动"的假象
['QueryPerformanceCounter','GetTickCount','GetTickCount64'].forEach(n => {
  const p = Module.findExportByName(null, n); if (!p) return;
  let acc = 0;
  Interceptor.attach(p, {
    onEnter(args) {
      if (n === 'QueryPerformanceCounter') this.counter = args[0];   // LARGE_INTEGER*
    },
    onLeave(r) {
      acc += 16;                                   // 每次固定推进，避免被"完全静止"识别
      if (this.counter) Memory.writeU64(this.counter, acc);
      else r.replace(ptr(acc & 0xffffffff));       // GetTickCount 走返回值
    }
  });
});
```

**④ SEH+Trap Flag（D9）**：这类检测靠「异常是否被投递」判断，绕过方向是让它真的收到单步异常。x64dbg 里 `Options → Preferences → Exceptions` 勾选 `Ignore single-step exceptions in system code` 关闭，并确保 `Pass exceptions to debuggee` 打开；脚本侧用 Frida 在 `KiUserExceptionDispatcher` 上 `replace` 成透明转发。

**⑤ 硬件断点（D7）**：调试器自身下 `bph` 会写 Dr 寄存器。规矩：只在 `GetThreadContext` 前一刻清 Dr，断点全改用软件断点 + 内存断点；或用 TitanHide（驱动级，客户机需 `bcdedit /set testsigning on` 并装测试签名驱动）。

**⑥ Android/ARM64 侧（B 线）**：常见检测是 `ptrace(PTRACE_TRACEME)` 自占用、`/proc/self/status` 读 `TracerPid`、`/proc/self/maps` 找 `frida`/`gum`、`/proc/self/task/*/comm` 找 `gmain`/`gdbus`。绕过用本地 Frida 伪造文件读取：

```js
// 伪造关键文件内容，样本读到"干净"结果
const fake = {
  '/proc/self/status': 'Name:\tsample\nTracerPid:\t0\nState:\tS (sleeping)\n',
  '/proc/self/maps': null   // null 表示走真实读取后再过滤
};
const openat = Module.getExportByName(null, 'openat');
Interceptor.attach(openat, {
  onEnter(args) {
    this.path = args[1].readCString();
  },
  onLeave(ret) {
    if (this.path && fake[this.path] && ret.toInt32() >= 0) {
      // 简单法：记下 fd，read 时替换内容
      console.log('[openat]', this.path, '-> fd', ret.toInt32());
    }
  }
});
```

同页更省事的做法是用 `frida -U -f <pkg> -l bypass.js` 配合 `--no-pause`，让注入早于 `JNI_OnLoad`；`TracerPid` 这类纯字符串比较，可以在 `strstr`/`strcmp` 上返回 0。

## 2. 反虚拟机（Anti-VM）

| 编号 | 检测点 | 观测命令 | 绕过动作 |
|---|---|---|---|
| V1 | CPUID leaf `0x1` ECX bit31 hypervisor present | `cpuid` 在调试器里单步看 ECX | ScyllaHide 有 `HookCpuid`；或 patch 判定分支 |
| V2 | CPUID leaf `0x40000000` 厂商串（`VMwareVMware`/`KVMKVMKVM`/`VBoxVBoxVBox`/`Microsoft Hv`） | 同上，`eax=0x40000000` 后看 EBX/ECX/EDX | 换真机快照；或在 Frida 里 hook 不了裸 `cpuid`，改用 Unicorn 跳过整段 |
| V3 | 注册表键 `HKLM\SOFTWARE\VMware, Inc.\VMware Tools`、`HKLM\SYSTEM\CurrentControlSet\Services\VBoxGuest`、`\\.\VBoxMiniRdrDN` | `reg query "HKLM\SOFTWARE\VMware, Inc." /s` | 快照里删键、改服务名、卸载 Tools |
| V4 | 驱动与设备名 `vmhgfs`、`vmci`、`vmx_svga`、`vboxguest`、`VBoxMouse`、`vmmouse` | `driverquery /v \| findstr /i "vm vbox"`；`wmic sysdriver list brief` | 同上，或 hook `EnumDeviceDrivers`/`CreateFileA("\\\\.\\VBoxMiniRdrDN")` 返回失败 |
| V5 | MAC 前缀 `00:0C:29`、`00:50:56`、`08:00:27`、`00:1C:14`、`00:05:69` | `getmac /v`；`ipconfig /all` | 改虚拟网卡 MAC（VMware `ethernet0.address`，VBox `VBoxManage modifyvm --macaddress1`） |
| V6 | 磁盘型号/序列 `VMware Virtual disk`、`VBOX HARDDISK` | `wmic diskdrive get model,serialnumber` | 注册表伪造 `HKLM\HARDWARE\DEVICEMAP\Scsi`；或 hook `DeviceIoControl` |
| V7 | 时序差：`rdtsc` 在 VM 中偏移/抖动特征 | 与 D8 同一套观测 | 硬件侧靠改 `vmx` 的 `monitor_control` 降低抖动；软件侧喂固定时间（见 1.3 ③） |
| V8 | 指令计数：`cpuid` 前后 `rdtsc` 差 > 阈值 | 单步统计 | patch 比较处，或 Unicorn 内以计数模型跑 |
| V9 | 固件/BIOS 串 `VMware`、`VirtualBox`、`innotek` | `wmic bios get serialnumber,manufacturer` | 快照改 SMBIOS（VMware `.vmx` 加 `smbios.reflectHost = "TRUE"`） |
| V10 | 进程/服务名 `vmtoolsd.exe`、`VBoxService.exe`、`VGAuthService.exe` | `tasklist \| findstr /i "vm vbox"` | 停服务 + 改名；或 hook `CreateToolhelp32Snapshot` 过滤 |

判据：`cpuid` 四条路径（V1/V2/V8）与注册表/驱动/MAC 三类至少覆盖两条即算环境伪装到位；样本仍走 VM 分支时，回到 1.2 的观测脚本，用「首次 `cpuid` 的返回地址」定位判定函数，直接 patch 其返回值。

## 3. 反沙箱（Anti-Sandbox）

| 编号 | 检测点 | 观测命令 | 绕过动作 |
|---|---|---|---|
| S1 | 用户名/计算机名黑名单（`sandbox`、`malware`、`test`、`WDAGUtilityAccount`、`MALTEST`、`CUCKOO`） | `whoami`；`hostname`；`echo %USERNAME%` | 快照改名；或 hook `GetUserNameW`/`GetComputerNameA` 返回白名 |
| S2 | 进程/模块枚举找分析工具（`wireshark`、`procmon`、`x64dbg`、`ida`、`frida`、`python`） | `tasklist`；`tasklist /m \| findstr /i "frida"` | 分析工具改名 + 驱动级隐藏；hook `Process32NextW` 过滤 |
| S3 | 鼠标移动/点击计数（`GetCursorPos` 采样、`GetLastInputInfo`） | 在沙箱里静置 60s 看分支 | hook `GetCursorPos` 返回渐变坐标；`GetLastInputInfo` 返回递增 tick |
| S4 | 桌面分辨率与显示器数（< 1024x768、单屏、`GetSystemMetrics(SM_REMOTESESSION)`） | `wmic desktopmonitor get screenheight,screenwidth` | 改分辨率到 1920x1080；hook `GetSystemMetrics` 返回 1920/1080/0 |
| S5 | `Sleep` 加速检测（实际睡眠远小于请求值） | 用 Frida 记 `Sleep(60000)` 的实际耗时 | hook `Sleep`/`NtDelayExecution` 真睡（放慢总时长，接受）或谎报耗时 |
| S6 | 近期文件数 / 桌面文件数（`%USERPROFILE%\Recent` 计数 < 10） | `ls "%USERPROFILE%\Recent" \| wc -l` | 快照里预置 200 个近期文件与浏览器历史 |
| S7 | 磁盘容量与内存（< 60GB / < 2GB） | `wmic logicaldisk get size`；`systeminfo` | 扩盘到 120GB，内存 8GB |
| S8 | 网络环境（无 Internet、DNS 解析失败、只连内网） | 样本内 `InternetGetConnectedState` | 快照内放一台假 DNS + 可控 HTTP 回连（`inetsim`） |
| S9 | 语言/时区/键盘布局异常 | `wmic os get locale`；`GetKeyboardLayout` | 改成目标地区（如 `zh-CN`、UTC+8） |
| S10 | 域环境判断（`NetGetJoinInformation` 非域） | `wmic computersystem get domain` | 加入假域 `corp.local` |
| S11 | 文件系统路径特征（`C:\cuckoo`、`C:\agent`、含 `sample`/`malware` 的路径） | `where /r C:\ *sample*` | 换路径命名，样本目录用业务名如 `C:\ProgramData\WinUpdate` |
| S12 | 运行时长/重启次数（注册表 `InstallTime` 很新、`SystemBootTime` 刚起） | `reg query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v InstallDate` | 快照养 7 天再取，或 patch 注册表值 |

判据：S1-S6 是低成本高频项，逐项过一遍即可放倒 80% 的沙箱检测；S7-S12 属于「组合评分型」，逐项改完仍不进真实分支时，用 1.2 的观测法找「评分聚合函数」，在聚合结果上直接置为「非沙箱」。

## 4. 代码混淆与对抗

| 混淆类型 | 识别特征 | 观测手段 | 处理策略 |
|---|---|---|---|
| 控制流平坦化（CFF） | 单个大 `switch` 分派器 + 状态变量在循环里自增 | Ghidra 反编译出现 `while(true){ switch(state) }` | `D810`（IDA）、`deflat`（Ghidra 脚本）符号执行还原；或动态 trace + Stalker 记录真实基本块序列 |
| MBA（混合布尔算术） | `x + y` 写成 `(x ^ y) + 2*(x & y)` 等 | 反编译表达式异常冗长 | `SiMBA`/`gooMBA` 化简；或直接跑，不还原 |
| 字符串加密 | 只看到 `call decrypt_xxx` 后 `push` 密文指针 | 断在 `decrypt` 看入参与出参 | 在 decrypt 返回处 `frida-trace -i "decrypt_*"`，批量 dump 明文 |
| API hashing | 无导入表、循环算 `ror13`/`crc32` 后 `call rax` | 搜索常量 `0xEDB88320`、`ror eax, 0xD` | 哈希表反查（`hashdb`）；或 hook `GetProcAddress`/`LdrGetProcedureAddress` 记录解析结果 |
| 花指令（junk code） | `jz +1 / jmp +2`、`push/pop` 对、`call $+5` | 反汇编错位、函数尾部垃圾 | 用 `-O2` 视角的线性扫描（Ghidra 强制 disassemble），或只跟动态执行路径 |
| 虚拟机保护（VMProtect/Themida/VMProtect-like） | 巨型 `.vmp0`/`.themida` 段、`pushad` 后进入解释器 | 节区熵 ≈ 7.9，入口跳到非标准段 | 优先「抓明文」：断在 API 参数上（`CreateFileW`/`send`/`CryptDecrypt`），不碰 VM 内部 |
| 反汇编混淆（`call` 与数据混排） | `E8` 后紧跟加密数据，执行流靠 `ret` 跳 | 单步走 10 条即偏离线性 | 动态优先；静态只读「被调函数」 |
| 打包器（UPX/ASPack/自定义壳） | 节区名 `UPX0/UPX1`、入口在最后节、`pushad` | `upx -d` 试解；`diec` 看壳名 | 先脱壳再谈混淆；自定义壳用「OEP 定位 + Scylla dump + IAT 修复」 |

脱壳与还原的最短路径（A 线）：

```text
// x64dbg：ESP 定律找 OEP（32 位壳常用），64 位看"段权限变化 + 大跳转"
// 1) 入口处下硬件访问断点于栈顶
bph 0x0019FF70, r, 4
run
// 2) 命中后用 Scylla 插件 dump + 修复 IAT
//    Plugins -> Scylla -> IAT Autosearch -> Get Imports -> Dump
// 3) 校验 dump：区段对齐、OEP 落在 .text、IAT 无 red mark
```

判据：`upx -d` 后 `diec` 显示壳名消失、OEP 落在 `.text`、`strings` 能出业务明文，算脱壳成功；脱壳后 `capa` 能识别出网络/加密/持久化能力，算还原到可分析层。

## 5. 检测点 → 观测命令 → 绕过动作 汇总表

| 检测点 | 观测命令 | 绕过动作 |
|---|---|---|
| `IsDebuggerPresent` / PEB.BeingDebugged | `bpx IsDebuggerPresent`；观察 `gs:[0x60]+2` | ScyllaHide `HookNtQueryInformationProcess=1`；或写 0 到 PEB+2 |
| `NtQueryInformationProcess` 三类 | `bpx NtQueryInformationProcess`，看 `rdx`（class） | Frida onLeave 按 class 回填 0 / 1 / `STATUS_PORT_NOT_SET` |
| `CheckRemoteDebuggerPresent` | `bpx CheckRemoteDebuggerPresent` | 回填 `*pbDebuggerPresent = 0` 并 `eax=1` |
| Dr0-Dr7 硬件断点 | `bpx GetThreadContext`，看 CONTEXT 的 Dr 区 | 只用软件断点；`SetHardwareBPX 0,0`；TitanHide |
| `rdtsc` 时间差 | 单步两次 `rdtsc` 记差值 | 固定推进时间的 hook；或 patch 比较常量 |
| SEH + Trap Flag | 单步看 `popfd` 后是否进 handler | 调试器放行单步异常；`KiUserExceptionDispatcher` 透明转发 |
| `NtSetInformationThread(0x11)` | `bpx NtSetInformationThread`，看 `rdx` | ScyllaHide 已覆盖；否则 patch 调用点 |
| 父进程判断 | `PEB->ProcessParameters->InheritedFromUniqueProcessId` | 用 `explorer.exe` 拉起（`CreateProcess` 从 explorer 调） |
| 窗口名枚举 | `bpx FindWindowA` / `EnumWindows` | 调试器改标题；hook `FindWindowA` 返回 0 |
| CPUID hypervisor | 单步 `cpuid`，看 ECX bit31 / 0x40000000 串 | `HookCpuid`（ScyllaHide）；或 patch 判定分支 |
| 注册表/驱动 VM 键 | `reg query "HKLM\SOFTWARE\VMware, Inc." /s`；`driverquery /v` | 快照清键、停服务、改驱动名 |
| MAC 前缀 | `getmac /v` | 改虚拟网卡 MAC |
| 用户名/计算机名黑名单 | `whoami`；`hostname` | 改快照名；hook `GetUserNameW` |
| 进程/模块枚举 | `tasklist /m` | 工具改名；hook `Process32NextW` 过滤 |
| 鼠标/输入 | 静置观察分支 | hook `GetCursorPos`、`GetLastInputInfo` |
| Sleep 加速 | Frida 记 `Sleep` 实耗 | hook `Sleep` 真等待或谎报 |
| `TracerPid`（ARM64） | `cat /proc/self/status`；`frida -U -f` 后看样本行为 | hook `openat`/`read` 伪造内容；`strcmp` 短路 |
| `/proc/self/maps` 找 frida（ARM64） | `grep -i frida /proc/<pid>/maps` | gadget 注入改名；`frida-server` 改二进制名与端口 |
| 代码段 `0xCC` 扫描 | 静态统计 `.text` 里 `CC` 数量 | 用硬件断点或内存断点，避免写 `CC` |
| 控制流平坦化 | Ghidra 反编译见 dispatcher 循环 | `deflat` 脚本；动态 Stalker 记录块序列 |
| API hashing | 无导入 + `ror 13` 常量 | `hashdb` 反查；hook `GetProcAddress` |
| 虚拟化保护 | `.vmp0`/`.themida` 段、熵 7.9 | 抓 API 参数层明文，绕开 VM |

## 6. 验证与判据

绕过成功的硬判据（三者同时成立，缺一按未成功处理）：

1. **执行到真实逻辑**：样本出现只有真实分支才有的行为——真实 C2 域名解析、真实文件加密/落地路径、真实业务 GUI 窗口标题。
2. **无提前退出**：`WaitForSingleObject` 返回后进程仍存活，或退出码为样本自定义的「正常退出」值而非 `0xC0000005`/`0x40010006`。
3. **可复现**：从干净快照按同一顺序（隐藏 → 启动 → patch）重放三次，行为一致；只在第一次成功说明时序依赖没锁住。

观测辅助（判断是否真的走到底）：

```bash
# A 线：进程存活 + 网络外联 + 落地文件三件套
ssh analyst@10.0.0.21 'tasklist | findstr /i s.exe; netstat -ano | findstr ESTABLISHED'
ssh analyst@10.0.0.21 'dir /s /b C:\Users\Public\*.dat C:\ProgramData\*.* 2>nul | findstr /v /i "log"'

# B 线：ARM64 样本行为面
adb shell 'ps -A -o PID,NAME | grep -i com.target'
adb shell 'cat /proc/<pid>/maps | grep -Ei "frida|gum|linjector"'
adb logcat -d -s DEBUG:* | tail -50
```

## 7. 常见坑

- 先启动样本再开隐藏，首条 `IsDebuggerPresent` 已经执行完，后面所有操作都是白工；顺序必须是「设隐藏 → 重启进程」。
- 只 hook `IsDebuggerPresent` 不看 PEB 直读，D2 类样本照样退出；PEB 写入要用 `VirtualProtect` 改只读页，写完恢复。
- ScyllaHide 全开导致 `NtProtectVirtualMemory` 也被 hook，脱壳/自解压样本崩在壳里；脱壳阶段把这个 hook 关掉。
- 把 `Sleep` 真睡当绕过，样本实际跑 40 分钟才到真实逻辑，误判为「卡死」；先记总时长再决定。
- 反 VM 只改注册表不改 SMBIOS/MAC，组合评分仍判 VM；这类样本要按「评分函数」整体 patch 而不是逐项对抗。
- 硬件断点清 Dr7 后 `bph` 静默失效，以为断点还在；每次 `GetThreadContext` 后重新确认断点表。
- Unicorn 模拟只映射了 `.text`，一碰 `fs:`/`gs:` 就崩；至少映射 PEB、TEB、栈与 `KUSER_SHARED_DATA`（`0x7FFE0000`）。
- 在 `ptrace` 已被样本自占用（ARM64 `PTRACE_TRACEME`）时强行 attach，`gdbserver` 报 `Operation not permitted`；先 hook `ptrace` 返回 0，再注入调试器。
- 反调试 patch 写进原文件却忘了 `patchesave`，重启调试器后回到起点，浪费一轮；每次改二进制立刻落盘并记哈希。
- 把「样本没弹窗」当成绕过成功，实际是样本解压失败；必须用 Procmon/`strace` 证明执行已走到真实逻辑。
