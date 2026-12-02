# 13 游戏内存修改与反作弊对抗

用途：在**本地单机游戏与自有靶场**上把「改一个数值」升级为「一套稳定的读写/注入/调函数能力」，并理解反作弊在检测什么、为什么检测得到。

## 0. 前置与工具分工

| 项 | 说明 |
|---|---|
| 目标 | 本地单机、离线模式、自建私服、自己写的靶场程序 |
| 主平台 | x86/x64 目标用远端 Windows（Cheat Engine + x64dbg）；Android 目标用本机 Frida + `/proc/<pid>/mem` |
| 静态前置 | 先按 02/04 号文件确认目标架构、是否 Unity、是否带壳，再决定走内存还是走 IL 层 |
| 记录纪律 | 每次扫描的「初始值 / 变化量 / 结果数量 / 最终地址 / 模块偏移」都写进 `notes/scan.md`，否则重启后无法复现 |

判据：所有工作以「重启进程后仍可复现」为验收标准。只能靠一次性的绝对地址改数值，等于没做成。

## 1. 内存扫描

### 1.1 三种扫描类型的选择

| 类型 | 适用数据 | 操作 | 结果量级 |
|---|---|---|---|
| 精确值（Exact Value） | 已知数值：金币 1000、血量 200 | 输入当前值，类型选对（4 Bytes / Float / Double） | 万级 → 千级 |
| 未知初值（Unknown Initial Value） | 不知道具体值但能看到变化：进度条、隐藏属性 | 先 `Unknown initial value` 全量快照，再按变化筛选 | 百万级 → 百级 |
| 变动扫描（Changed / Unchanged / Increased） | 数值在动但不知道确切值 | 反复「数值变了」→ 再「数值没变」交替 | 每次约降一个数量级 |

三种类型的目标都一样：把候选地址压到个位数。压缩速度取决于**筛选节奏**，不是取决于扫描次数。

### 1.2 数据类型踩坑速查

| 现象 | 真实原因 |
|---|---|
| 精确值搜 1000 搜不到 | 数值是 Float（1000.0 的字节是 `00 00 7A 44`），或显示值是「实际值 × 系数」 |
| 搜到了但改了没用 | 命中的是 UI 缓存副本，真值在另一个结构体里 |
| 改了立刻被改回 | 有服务端/本地 tick 校正，需要改写入源而不是结果 |
| 64 位游戏搜 4 Bytes 命中一堆 | 数值是 8 字节，或指针宽度不同导致误命中 |
| 数值每次重启都变 | 堆分配地址随机化，必须走指针链或模块偏移 |

### 1.3 Cheat Engine 实战五步

**第 1 步：定值**——找「当前值」的地址集合。

```
1. 打开 CE → 选择目标进程（Open Process）
2. Value Type 选 4 Bytes（金币/血量多为 int32）
3. 输入当前值 → First Scan
4. 让数值变化（花掉/受伤）→ 输入新值 → Next Scan
5. 重复到结果 ≤ 10 条
```
判据：剩余结果 ≤ 10 且「改其中一个值后，游戏内显示同步变化」，第 1 步才算完成。

**第 2 步：区分真假地址**——排除 UI 副本。

```
1. 双击候选地址加入下方列表
2. 逐个改成明显不同的值（如 999999）
3. 观察游戏内显示与行为
4. 保留「改了会真的影响逻辑」的那一个，其余删除
```
判据：存在唯一一个地址，改动后既影响显示又影响逻辑（能买东西、能抗伤害）。只能影响显示的是副本，标记 `ui_only` 丢弃。

**第 3 步：找写入指令（Access Breakpoint）**——从「地址」升级到「代码」。

```
1. 右键目标地址 → Find out what writes to this address
2. 触发一次数值变化（受伤/拾取）
3. 看弹出的指令列表，通常是 `mov [rax+0x18], ecx` 这类
4. 记录：指令地址、所在模块、模块内偏移（地址 − 模块基址）
5. Show disassembler → 看上下文，确认这条指令是不是唯一的写点
```
判据：能给出「模块名 + 模块内偏移」而不是绝对地址，且触发一次只出现 1~3 条写指令。写指令多于 5 条说明这个地址被多处复用，换一个目标值重来。

**第 4 步：指针扫描生成指针链**——让地址在重启后仍有效。

```
1. 拿到目标地址后，Ctrl+P 打开 Pointer Scan
2. 参数：Max Level = 5~7，Max Offset = 0x1000~0x2000
3. 勾选「Addresses must be static / 只保留指向模块的基址」
4. 扫描 → 得到成千上万条链
5. 重启游戏，用同一路径重跑到相同场景，把新地址填进 Rescan
6. 反复 2~3 轮，链数会掉到个位数
```
判据：重启进程、重新进同一场景，用 `[[base+off1]+off2]+off3` 逐级读取，读出的值与游戏内显示一致。三条不同链都能读到同一个值，取最短的那条。

**第 5 步：代码注入 / 调函数**——从「改数据」升级到「改行为」。

```
1. 对第 3 步的写指令 → 右键 → Replace with code that does nothing（NOP 掉，验证可行性）
2. 或用 CE 的 Auto Assemble → 模板 → AOB Injection（自动生成 code cave + 跳回）
3. 生成脚本后先只加一行 `nop`，测试游戏不崩
4. 再逐步加逻辑（改写入值、条件跳过、调用游戏函数）
```
判据：注入后游戏连续运行 5 分钟无崩溃、无异常退出，且目标行为按预期改变。崩溃先回退到「只 NOP」版本确认是不是 cave 位置问题。

### 1.4 CE 五步判据汇总表

| 步骤 | 产物 | 通过判据 | 失败信号 |
|---|---|---|---|
| 1 定值 | 候选地址 ≤ 10 | 改值后显示与逻辑同步变化 | 结果仍上千，类型选错或值被加密 |
| 2 辨真伪 | 唯一有效地址 | 只有 1 个地址同时影响显示与逻辑 | 改了没用 / 立刻回弹 |
| 3 定写入点 | 模块 + 偏移 | 触发一次只出 1~3 条写指令 | 写指令很多，地址被复用 |
| 4 定链 | 多级指针链 | 重启后读值一致 | 链在重扫后全部失效 |
| 5 定代码 | 可用注入脚本 | 连跑 5 分钟不崩且行为改变 | 崩在 cave 跳回处 |

## 2. 指针与多级偏移结构

内存里的对象关系几乎总是「静态基址 → 全局管理器 → 实体列表 → 实体 → 属性」。这就是多级指针的来源：

```
[模块基址 + 0x01A2B3C0]          ← 静态：全局 GameManager 指针
        └─ +0x28  →  World
              └─ +0x18  →  LocalPlayer
                    └─ +0x2C  →  HealthComponent
                          └─ +0x10  →  int32 health
```

写进代码时固定成一个读取函数，别在每个地方硬编码偏移：

```cpp
// 通用多级指针读取：offsets 从外到内
template <typename T>
T ReadChain(HANDLE h, uintptr_t base, std::initializer_list<uintptr_t> offsets) {
    uintptr_t addr = base;
    size_t i = 0, n = offsets.size();
    for (uintptr_t off : offsets) {
        if (++i == n) break;                 // 最后一级是数据，不再解引用
        if (!ReadProcessMemory(h, (LPCVOID)(addr + off), &addr, sizeof(addr), nullptr))
            return T{};
    }
    T val{};
    ReadProcessMemory(h, (LPCVOID)(addr + *(offsets.end() - 1)), &val, sizeof(T), nullptr);
    return val;
}
```

偏移不稳的三种情形：游戏小版本更新改了结构体、对象被重分配（指针指向旧对象）、对象池复用了同一块内存。对策分别是：重新扫偏移、改成「每次从全局管理器现取」而不是缓存、加有效性校验（读到的指针必须落在已提交的可读页内）。

## 3. 代码注入

### 3.1 三种落点

| 落点 | 做法 | 优点 | 缺点 |
|---|---|---|---|
| Code Cave | 在 `.text` 段尾或节区间的 `00` 填充区写 payload，入口处 `jmp` 过去再 `jmp` 回来 | 不需要新内存，隐蔽性好 | 空间小（几十到几百字节），且要找够大的空洞 |
| Allocate Memory | `VirtualAllocEx` 在目标进程申请 RWX 页 | 空间任意大 | 新内存区容易被模块枚举/内存扫描发现 |
| 新 Section / DLL | 给 PE 加节或直接注入 DLL | 可放大段 C++ 逻辑 | 改动文件或新增模块，完整性校验必查 |

### 3.2 detour 的最小实现（x64）

x64 的 `jmp` 只能相对跳转 ±2GB，跨模块要用 14 字节的绝对间接跳：

```
FF 25 00 00 00 00        jmp qword ptr [rip+0]
<8 字节绝对地址>          目标地址
```

分配 trampoline 的完整流程：

1. 保存入口处被覆盖的原始字节（至少 14 字节，且必须按指令边界切分）。
2. 把原始指令复制到 trampoline，修正其中的相对跳转/相对寻址（`call rel32`、`jmp rel8`、`lea rax,[rip+x]`）——这一步是手工 detour 最容易出错的地方。
3. trampoline 末尾加「跳回原入口 + 覆盖长度」的 `jmp`。
4. 入口写入 14 字节绝对跳，`VirtualProtect` 改 `PAGE_EXECUTE_READWRITE` 后写，写完改回。
5. `FlushInstructionCache`。

### 3.3 共享指令处理

一个函数的多条逻辑可能共享同一段指令（编译器优化后的 tail merge）。直接 detour 函数开头会影响所有调用方。判定与处理：

| 情形 | 判定方法 | 处理 |
|---|---|---|
| 只有一处调用 | 交叉引用计数 = 1 | 直接 detour 函数入口 |
| 多处共享 | 反汇编看跳转目标，多个 `jmp` 指向同一地址 | 改 detour 到「调用点」或加调用者判断（读返回地址比对） |
| 指令被多个分支复用 | 单条指令有多个前驱 | 用硬件断点确认触发来源，再决定 patch 哪条分支的判断指令 |

判断调用者身份的标准写法：在 detour 里读栈上的返回地址，减去模块基址，比对白名单偏移；不在白名单就跳回 trampoline 走原逻辑。

## 4. 调用游戏函数

### 4.1 外部 cheat 骨架（C++）

```cpp
// 外部：跨进程读写 + 远线程调用，稳定、易调试，但每次操作都有 syscall 开销
#include <windows.h>
#include <tlhelp32.h>

DWORD PidByName(const wchar_t* name) {
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    PROCESSENTRY32W pe{ sizeof(pe) };
    for (BOOL ok = Process32FirstW(snap, &pe); ok; ok = Process32NextW(snap, &pe))
        if (!_wcsicmp(pe.szExeFile, name)) { CloseHandle(snap); return pe.th32ProcessID; }
    CloseHandle(snap);
    return 0;
}

uintptr_t ModuleBase(DWORD pid, const wchar_t* mod) {
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid);
    MODULEENTRY32W me{ sizeof(me) };
    uintptr_t base = 0;
    for (BOOL ok = Module32FirstW(snap, &me); ok; ok = Module32NextW(snap, &me))
        if (!_wcsicmp(me.szModule, mod)) { base = (uintptr_t)me.modBaseAddr; break; }
    CloseHandle(snap);
    return base;
}

// 远线程调用目标函数（x64 单参数示例，调用约定必须与目标一致）
bool CallRemote(HANDLE h, uintptr_t fn, uintptr_t arg, DWORD waitMs = 3000) {
    void* mem = VirtualAllocEx(h, nullptr, 0x1000, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
    if (!mem) return false;
    WriteProcessMemory(h, mem, &arg, sizeof(arg), nullptr);
    HANDLE t = CreateRemoteThread(h, nullptr, 0, (LPTHREAD_START_ROUTINE)fn, mem, 0, nullptr);
    if (!t) { VirtualFreeEx(h, mem, 0, MEM_RELEASE); return false; }
    WaitForSingleObject(t, waitMs);
    CloseHandle(t);
    VirtualFreeEx(h, mem, 0, MEM_RELEASE);
    return true;
}
```

### 4.2 内部 cheat 骨架（注入 DLL）

内部 cheat 直接在目标地址空间里跑，可以直接调用游戏函数、直接解引用对象指针，代码量和延迟都远低于外部。最小导出：

```cpp
// dllmain.cpp —— 内部 cheat 的入口与主循环
BOOL APIENTRY DllMain(HMODULE hMod, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(hMod);
        CreateThread(nullptr, 0, [](LPVOID) -> DWORD {
            // 1) 等游戏主模块完全加载
            while (!GetModuleHandleW(L"GameAssembly.dll")) Sleep(200);
            // 2) 初始化：解析偏移、装 hook
            // 3) 主循环：读状态、写数值
            while (!GetAsyncKeyState(VK_END)) { /* tick */ Sleep(16); }
            return 0;
        }, nullptr, 0, nullptr);
    }
    return TRUE;
}
```

手工映射（manual mapping）与 `LoadLibrary` 注入的区别：前者不调用 `LdrLoadDll`，模块不出现在 PEB 的 `InLoadOrderModuleList` 里，能绕过「模块枚举」类检测；代价是要自己实现重定位、导入解析、TLS 回调、异常目录注册。以「先做 `LoadLibrary` 版跑通，再换 manual map」为顺序，别一上来就手写映射。

### 4.3 三种调用方式的取舍

| 方式 | 适用 | 注意 |
|---|---|---|
| `CreateRemoteThread` | 一次性调用、参数简单 | 会创建新线程，线程枚举类检测可见 |
| 线程劫持（`SuspendThread` + 改 `Rip`） | 不想新增线程 | 必须精确保存/恢复上下文，失败会导致目标崩 |
| 内部直接 `call` | 已在目标进程内 | 需保证调用时目标对象处于有效状态（主线程 tick 中） |

## 5. Unity / il2cpp 与 Mono 的差异

| 维度 | Mono | il2cpp |
|---|---|---|
| 代码位置 | `mono-2.0-bdwgc.dll` / `libmono.so`，JIT 生成的代码在匿名可执行内存 | `GameAssembly.dll` / `libil2cpp.so`，AOT 编译成原生代码 |
| 元数据 | 托管 DLL（`Assembly-CSharp.dll`）可用 dnSpy/ILSpy 直接读 | 元数据在 `global-metadata.dat`，需 `Il2CppDumper` 还原 |
| 找方法 | 反射/`mono_class_get_method_from_name` 直接拿函数指针 | 从 dump 出的 `dump.cs` 拿 `RVA`，加模块基址 |
| 找字段偏移 | 反射拿 `FieldInfo`，或按对象布局 | 必须用 dump 出的字段偏移，硬编码会随版本失效 |
| Hook 点 | 托管方法入口（JIT 后地址稳定） | 原生函数入口，AOB 或 RVA + base |
| 加固后 | 托管 DLL 被加密，需先 dump 内存中的 Assembly | `global-metadata.dat` 被加密，metadata 版本号被改 |

Android 侧 il2cpp 的最小定位流程：

```bash
# 1) 找 so 与元数据
adb shell "ls /data/app/*/lib/arm64/"   # libil2cpp.so
adb pull /data/app/<pkg>/lib/arm64/libil2cpp.so .
adb pull /data/app/<pkg>/files/il2cpp/global-metadata.dat .

# 2) dump 出结构（RVA 表）
Il2CppDumper.exe libil2cpp.so global-metadata.dat out/
# 产物：dump.cs（类/方法/字段 + RVA/Offset）、script.json

# 3) Frida 里按 RVA 定位并 hook（示例：改 GetHealth 返回值）
frida -U -f <pkg> -l hook.js --no-pause
```

```javascript
// hook.js —— il2cpp：RVA + 模块基址，读结构体字段用 dump 出的 offset
const base = Module.findBaseAddress('libil2cpp.so');
const rvaGetHealth = 0x1A2B3C4;                  // 来自 dump.cs
Interceptor.attach(base.add(rvaGetHealth), {
  onLeave(retval) {
    console.log('[health]', retval.toInt32());
    retval.replace(ptr(9999));                    // 仅本地靶场验证
  }
});

// 字段读取：Player + 0x2C → HealthComponent，再 +0x10 → int32
function readHealth(playerPtr) {
  const comp = playerPtr.add(0x2C).readPointer();
  return comp.add(0x10).readInt();
}
```

判据：`Il2CppDumper` 能正常解析且 `dump.cs` 里方法 RVA 与 IDA/Ghidra 中该函数地址一致（`RVA + base == 静态分析地址`）。不一致说明 metadata 版本被改过或 so 被整体加密，先解决脱壳。

## 6. Android 本地内存操作（本机能力）

```bash
# 1) 定位进程与内存映射
pid=$(pidof <pkg>); echo $pid
cat /proc/$pid/maps | grep -E 'rw-p' | head -20      # 找匿名可读写段（堆）
# 2) 直接读写（需 root）
#    /proc/$pid/mem 用 pread/pwrite，按 maps 里的 [start,end) 计算偏移
```

```python
# memrw.py —— 按 maps 分段读，支持 4/8 字节读写（root）
import os, struct, sys
pid = int(sys.argv[1])
def maps():
    for line in open(f"/proc/{pid}/maps"):
        p = line.split()
        lo, hi = (int(x, 16) for x in p[0].split("-"))
        if "rw" in p[1]:
            yield lo, hi
def read(addr, n):
    with open(f"/proc/{pid}/mem", "rb", buffering=0) as f:
        f.seek(addr); return f.read(n)
def write(addr, data):
    with open(f"/proc/{pid}/mem", "r+b", buffering=0) as f:
        f.seek(addr); f.write(data)
# 首次扫描示例：在堆里找 int32 值 1000
target = struct.pack("<i", 1000)
hits = []
for lo, hi in maps():
    try:
        buf = read(lo, hi - lo)
    except OSError:
        continue                      # 段不可读，跳过
    i = buf.find(target)
    while i != -1:
        hits.append(lo + i)
        i = buf.find(target, i + 1)
print(len(hits), [hex(h) for h in hits[:10]])
```

Frida 侧的等价能力：`Process.enumerateRanges('rw-')` + `Memory.scan(base, size, '01 00 00 00', cb)`，比手写 `/proc/pid/mem` 更省事且能跨版本用。

## 7. 反作弊检测面与对抗思路

只在本地靶场上验证对抗是否有效；真实产品上的行为不在本文件范围。

| 检测面 | 原理 | 典型 API | 本地靶场上的对抗思路 |
|---|---|---|---|
| 文件/内存完整性 | 对 `.text` 或关键函数做 CRC/哈希，比对预期值 | 自实现 CRC32、`MapFileAndCheckSum` | 在哈希计算函数处 hook，返回预期值；或改完代码后同步修正校验表 |
| 模块枚举 | 遍历已加载模块，找未知 DLL | `EnumProcessModules`、`LdrEnumerateLoadedModules`、PEB `InLoadOrderModuleList` | manual mapping 不注册模块；或 hook 枚举函数过滤自己的项 |
| 线程枚举 | 找非游戏创建的可疑线程 | `NtQuerySystemInformation`、`Thread32First` | 用线程劫持代替新建线程；或 hook 枚举结果 |
| 句柄检测 | 检测 `OpenProcess` 打开的句柄，降权或拒绝 | 内核 `ObRegisterCallbacks` | 句柄权限最小化（只要 `VM_READ|VM_WRITE`），并在驱动回调里去掉 `PROCESS_VM_WRITE` |
| 调试器检测 | PEB `BeingDebugged`、`ProcessDebugPort`、硬件断点 DR 寄存器 | `IsDebuggerPresent`、`NtQueryInformationProcess`、`GetThreadContext` | 清 PEB 标志、hook 查询函数返回 0、`SetThreadContext` 清 DR0-7 |
| 时序检测 | `rdtsc` 测量关键函数耗时，注入会拉长 | `__rdtsc`、`QueryPerformanceCounter` | 减少 hook 深度、把逻辑放到 tick 尾部、避免每次调用都走 detour |
| 行为统计 | 命中率、输入间隔、视角跳变、资源增长速度 | 服务端或本地统计模型 | 只做「人能做到」的改动幅度；本地靶场上验证阈值触发点 |
| 驱动级保护 | 内核里拦截句柄创建、隐藏进程、监控内存写 | minifilter、`PsSetCreateProcessNotifyRoutine` | 只在本地靶场验证；真实环境涉及签名与 HVCI，超出本文件 |

对抗的通用原则只有一条：**检测与对抗永远在同一个信任边界内**。用户态检测用用户态 hook 就能骗过；一旦检测下沉到内核并对用户态隐藏，用户态手段全部失效——这也是为什么「驱动级保护」是分水岭。

## 8. 内核驱动最小骨架要点

仅在自有环境、开启测试签名或关闭 DSE 的机器上做。

1. **入口**：`DriverEntry` 里 `IoCreateDevice` + `IoCreateSymbolicLink`，创建 `IRP_MJ_CREATE` / `IRP_MJ_CLOSE` / `IRP_MJ_DEVICE_CONTROL` 三个分发。
2. **通信**：`IRP_MJ_DEVICE_CONTROL` 里用 `METHOD_BUFFERED`，`IoGetCurrentIrpStackLocation` 取 `Parameters.DeviceIoControl.IoControlCode` 与输入输出缓冲区。
3. **拿进程**：`PsLookupProcessByProcessId(pid, &eprocess)`，用完必须 `ObDereferenceObject`。
4. **读写内存**：`MmCopyVirtualMemory(srcProcess, srcAddr, dstProcess, dstAddr, len, KernelMode, &copied)`；不要自己挂 CR3 走 `__readmsr`。
5. **拿模块基址**：`PsGetProcessSectionBaseAddress(eprocess)` 取主模块基址。
6. **句柄回调**：`ObRegisterCallbacks` 注册 `OB_OPERATION_HANDLE_CREATE` 的 pre 回调，在 `PreOperation` 里改 `Operations->Parameters->CreateHandleInformation.DesiredAccess`，实现「降权」而不是「拒绝」（拒绝更易被发现）。
7. **卸载**：`IoDeleteSymbolicLink` + `IoDeleteDevice`，所有回调必须 `ObUnregisterCallbacks`，否则蓝屏。
8. **加载**：`sc create` / `sc start`，驱动必须签名；测试环境用 `bcdedit /set testsigning on` 并重启。

常见蓝屏原因：在 `DriverEntry` 里做过重的初始化、忘记 `ObDereferenceObject`、在 DPC 里调用会阻塞的 API、卸载时仍有 IRP 在飞。

## 9. 验证流程与判据

顺序不能倒：**先定值，后定链，再定函数**。跳过定链直接写注入脚本，会在游戏更新后全部作废。

| 阶段 | 目标 | 验证方法 | 通过判据 |
|---|---|---|---|
| 定值 | 找到影响逻辑的地址 | 改值 → 观察显示与行为 | 显示与逻辑同时变化，且唯一 |
| 定链 | 让地址在重启后仍可达 | 重启进程，重跑同一场景，用链读值 | 读出的值与显示一致，3 条独立链互证 |
| 定函数 | 能主动调用/改写行为 | 调用一次，观察游戏状态变化 | 调用成功、无崩溃、状态变化符合预期 |

验证的辅助手段：

- **双开对拍**：同时开两个进程，一个改一个不改，比对同一操作下的状态差异，排除「本来就该这样」的误判。
- **日志化**：每次写入前后各读一次，把 `before/after` 落文件，避免「以为改了其实没写进去」。
- **回滚开关**：注入脚本一律带一个热键卸载（恢复原始字节 + 释放内存），否则一次失败要重启整个游戏。

## 10. 常见坑

1. **类型选错**。Float 的 1000 是 `00 00 7A 44`，用 4 Bytes 搜整数永远搜不到；先用「Unknown initial value + 变动扫描」反推类型。
2. **只改 UI 副本**。几乎所有游戏都有「显示值」与「逻辑值」两份，前者改了好看但没用；用 Access Breakpoint 看写指令的上下文能区分。
3. **硬编码绝对地址**。重启即失效，而且换机器、换系统版本都不通用；一切对外暴露的地址都应该是「模块 + 偏移」。
4. **detour 覆盖长度不足**。x64 需要 14 字节，若入口处前 14 字节切断了某条指令，跳回后必然崩；必须按指令边界累计长度。
5. **忘了 `FlushInstructionCache`**。写入的跳转在部分环境下不生效，表现为「脚本明明写了却没反应」。
6. **在游戏 tick 之外改结构体**。对象可能正在被释放或重建，读到野指针直接崩；改之前校验指针落在已提交页内。
7. **il2cpp 硬编码字段偏移**。版本一更新字段顺序变化，偏移全错；偏移应从当次 `dump.cs` 生成，而不是复用上次的。
8. **注入用 RWX 页**。`VirtualAllocEx(PAGE_EXECUTE_READWRITE)` 是最显眼的特征；改成先 RW 写入再 `VirtualProtect` 到 RX。
9. **线程枚举检测忽略了自己创建的线程**。用 `CreateRemoteThread` 做一次性调用后忘了退出，线程长期存在，等于自报家门。
10. **验证只做一次**。改完立刻看结果，不看 5 分钟后的稳定性；内存破坏型 bug 往往在几分钟后才崩。
11. **把「能改数值」当终点**。真正的能力是「能定位对象结构 + 能调函数 + 能稳定复现」，只改一个数值是最低层级，随时会被一次更新打掉。
