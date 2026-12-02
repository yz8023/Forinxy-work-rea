# 05 脱壳、dump 与 IAT 重建

用途：把「加壳后无法静态分析」变成「一份可在 IDA 里正常识别导入与字符串的可执行文件」。当 `rabin2 -i` 只有三个 API、入口点在最后一个节、`.text` 熵 > 7.2 时读本文件。

前置：先读 02（格式与判据）和 04（断点类型）。脱壳的本质是**在正确的时刻、用正确的基址，把内存镜像按文件布局写回磁盘，并重建导入表**。三步任何一步错，产物都打不开。

## 1. 壳识别（决定用哪条流水线）

```bash
# 目的：一条命令拿壳指纹。预期：节名/熵/入口节/导入数量
rabin2 -I -S -i sample.exe | head -60
python - <<'PY'
import math, pefile
from collections import Counter
pe = pefile.PE("sample.exe")
eps = [s.VirtualAddress for s in pe.sections] + [s.VirtualAddress + s.Misc_VirtualSize for s in pe.sections]
ep = pe.OPTIONAL_HEADER.AddressOfEntryPoint
print("EP:", hex(ep), "last section starts:", hex(pe.sections[-1].VirtualAddress),
      "-> EP in last section:", ep >= pe.sections[-1].VirtualAddress)
for s in pe.sections:
    d = s.get_data(); n = len(d)
    ent = 0.0
    if n:
        c = Counter(d); ent = -sum((v/n)*math.log2(v/n) for v in c.values())
    print(f"{s.Name.decode(errors='replace').rstrip(chr(0)):9s} va={s.VirtualAddress:#x} raw={s.SizeOfRawData:#x} "
          f"vsz={s.Misc_VirtualSize:#x} ent={ent:.2f} exec={bool(s.Characteristics&0x20000000)} "
          f"wr={bool(s.Characteristics&0x80000000)}")
PY
```

### 1.1 壳特征对照表

| 壳 | 静态特征 | 识别要点 |
|---|---|---|
| UPX | 节名 `UPX0/UPX1/UPX2`，`UPX0` 的 `SizeOfRawData=0` 但 `VirtualSize` 巨大 | 首选 `upx -d`，一条命令解决；改过节的 UPX 需手工修 |
| ASPack / ASProtect | `.aspack` `.adata`，入口跳转密集 `pushad` | 老壳，ESP 定律极稳 |
| Themida / WinLicense | 节名 `.themida` `.winlice`，多节随机名，OEP 前大量 VM 指令 | 有反调试+代码虚拟化；优先内存断点 + pe-sieve，别硬单步 |
| VMProtect | `.vmp0` `.vmp1`，`.vmp0` 熵接近 8 | 虚拟化保护，还原成本极高；只做到 dump+行为分析 |
| Enigma / Obsidium | 随机节名、TLS 回调、IAT 全 0 | TLS 回调是入口前真正的第一段代码 |
| .NET Reactor / ConfuserEx | CLR 头存在但 `#~` 流被加密、方法体是 `jmp` 到 native | 用 de4dot/dnSpy，不走 x64dbg |
| MPRESS / Petite | 节数极少（2）、`.text` 巨大、`SizeOfImage` 远大于文件 | dump 后需要修 section 对齐 |
| 自定义壳（恶意样本主流） | 节名正常但熵高、导入极少、入口在最后一节、`.rsrc` 有加密块 | 无现成工具，按第 3 节四法定位 OEP |
| 无壳但混淆 | 导入正常、熵正常、字符串被逐字符解密 | 不需要脱壳，做字符串还原（03 号文件第 4 节） |

判据（三选一即定流水线）：

1. `upx -d` 能出正常文件 → UPX/改版 UPX 流水线；
2. CLR 头非零但 `dnSpy` 打不开类型 → .NET 混淆流水线；
3. 其余 → 通用内存 dump + IAT 重建流水线（第 2-5 节）。

## 2. UPX 与简单壳（先试工具，别急着人工）

```bash
# 目的：直接脱 UPX。预期：Unpacked 1 file，产物能 rabin2 -I
upx -d sample.exe -o out/unpacked.exe
rabin2 -I out/unpacked.exe
rabin2 -i out/unpacked.exe | wc -l
```

被改过节的 UPX（节名改成 `.text` 之类）恢复办法：
```bash
# 目的：把节的 raw 大小按 UPX 结构修好后重试
python - <<'PY'
import pefile
pe = pefile.PE("sample.exe")
for s in pe.sections:
    if s.Misc_VirtualSize > s.SizeOfRawData:
        s.SizeOfRawData = s.Misc_VirtualSize      # UPX0 常态
pe.write("out/patched_for_upx.exe")
PY
upx -d out/patched_for_upx.exe -o out/unpacked.exe
```

判据：`upx -d` 后文件比原文件大 2-4 倍（解压回来了）、`rabin2 -i` 导入数量从个位数涨到几十、`rabin2 -zz | wc -l` 字符串数量明显增加 → 成功。若 `upx -d` 报 `CantUnpackException`，说明壳被改，转第 3 节。

## 3. OEP 定位四法

### 3.1 ESP 定律（32 位专用，最稳）

原理：壳入口通常 `pushad` 保存全部寄存器，解压完 `popad` 后跳到 OEP；此时 `ESP` 指向 `pushad` 之前的栈顶。对 `ESP` 所在地址下**硬件写断点**（或 `[esp]` 内存断点），`popad` 会写它，命中点就在 OEP 附近。
```text
; x64dbg 32 位操作序列
1) 入口停下，F8 步过前几条，直到看到 pushad
2) 记录 ESP，Alt+M 到栈地址，对 [ESP] 设硬件写断点：SetHardwareBreakpoint <esp>, 4, "w"
3) F9 运行，命中后 F8 几步，通常落在 popad 之后
4) 再看下一条 jmp/call 的目标 → 就是 OEP
```

注意：64 位没有 `pushad`，ESP 定律变形为「对 `rsp` 附近 0x100 字节设内存写断点」，命中后回溯跳到 `.text` 的那条 `jmp`。

### 3.2 内存断点（通用，覆盖面最大）

1. 运行时 `Alt+M`，找解压目标段（典型：`UPX0` 那种 raw=0、vsz 巨大的段；或 `.text`）。
2. 对该段设 **Access** 内存断点。
3. 运行，第一次「执行到该段」即命中 → 检查是否 OEP（函数前言 + 后续 call 已解析）。

### 3.3 尾部跳转（静态预判，最快）

壳的最后一条控制流转移就是「跳出壳段」。静态找法：壳段末尾的 `jmp reg` / `jmp [mem]` / `push addr; ret`。
```bash
# 目的：静态找壳段末尾的大跳转候选。预期：列出 jmp reg / call reg 指令
r2 -q -c 'aaa; s section.<shellsec>; /R jmp; q' sample.exe
# 或直接看最后 0x200 字节的指令
objdump -D -M intel --start-address=0x40f000 --stop-address=0x410000 sample.exe | grep -E 'jmp|call' | tail -20
```

### 3.4 硬件执行断点（对付自校验壳）

猜 OEP 后对候选地址设 `SetHardwareBreakpoint <addr>, 1, "x"`。硬件断点不改字节，能绕过 CRC 自检。

```text
; x64dbg：对 4 个候选 OEP 全部设硬件执行断点
SetHardwareBreakpoint 0x401000, 1, "x"
SetHardwareBreakpoint 0x401200, 1, "x"
SetHardwareBreakpoint 0x402000, 1, "x"
run
```

### 3.5 四法选择判据

| 场景 | 选哪法 | 理由 |
|---|---|---|
| 32 位老壳（ASPack/UPX 改版） | ESP 定律 | 一次命中，几乎不误报 |
| 64 位壳 | 内存断点 + 尾部跳转 | 无 pushad |
| 有 CRC 自校验 | 硬件执行断点 | 不改字节 |
| 壳内大量 VM/反调试 | pe-sieve 直接扫（第 4.2 节） | 不跟壳的逻辑纠缠 |
| 只有静态样本、不能运行 | 尾部跳转 + 结构推断 | 只能猜，需要 dump 后验证 |

判据：命中地址满足「在原始代码段 → 指令是标准函数前言 → 该处调用的 API 落在已解析的 IAT 里 → 后续有 `__security_init_cookie`/`GetCommandLineA` 之类 CRT 初始化特征」，四条齐 = OEP。只满足前两条，可能是壳的中转代码。

## 4. dump

### 4.1 Scylla（x64dbg 插件，Windows 侧主力）

流程：OEP 处停下 → `Plugins → Scylla` → `IAT Autosearch` → `Get Imports` → `Dump` → `Fix Dump`。

```text
Scylla 关键设置：
- OEP：填当前 EIP（Scylla 会自动读）
- IAT Autosearch：先自动，失败则手工填 IAT 起始 RVA 与大小
- Get Imports：显示 "Found: N, Invalid: M"，M 越小越好
- Dump：输出 raw 内存镜像
- Fix Dump：对 dump 出来的文件重建导入表（生成 *_dump_SCY.exe）
```

判据：Scylla 里 `Invalid` 数为 0 或个位数、每个 thunk 都能解析出 `模块!函数` → 直接 `Fix Dump`；`Invalid` 很多说明 OEP 早了或 IAT 区被壳搬走，先别修，回第 3 节。

### 4.2 pe-sieve / HollowsHunter（扫描式 dump，反调试壳最优解）

```powershell
# 目的：对运行中的进程直接把"私有可执行内存"和"被修改的模块"dump 出来
# 预期：生成 <pid> 目录，内含 dumped modules 与 reports
& "C:\Tools\pe-sieve\pe-sieve64.exe" /pid 1234 /out "C:\out\pid1234" /dmode 3 /shellc /data 3 /minidump 0

# 递归扫所有进程（含子进程）
& "C:\Tools\HollowsHunter\HollowsHunter.exe" --mode 1 --obfusc 3 --shellc --dmode 3 --out "C:\out\hh"
```

参数要点：`/dmode 3` 用「模块自身镜像」的方式重建（对被替换的模块有效）；`/shellc` 抓 shellcode 区域；`/data 3` dump 数据段。

```bash
# Linux/proot 侧：pe-sieve 有 linux 版本可扫 ELF 私有可执行段
pe-sieve /pid $(pgrep -f sample) /out /home/re/out/elfdump
```

判据：`out` 目录里出现 `module.*.dll` 或 `region.*.exe` 文件，且其中某个能被 `rabin2 -I` 正常解析（有 `MZ`、有节表）→ 拿到了候选 dump；用 `pe-sieve /imp 3` 让它顺带重建导入。

### 4.3 PE_unmapper（处理 section 对齐，修 dump 的必备）

内存 dump 是「按 VirtualAddress 连续排列」，文件要求「按 FileAlignment 排列」。不修就会出现「IDA 能打开但所有地址错位」。

```powershell
# 目的：把内存镜像按 PE 文件布局重排（修正 section raw 对齐）
& "C:\Tools\PE_unmapper\PE_unmapper.exe" C:\out\pid1234\region.0000.400000.bin C:\out\realigned.exe 0x400000
& "C:\Tools\PE_unmapper\PE_unmapper.exe" /log C:\out\realigned.log
```

```python
# 目的：无 Windows 时用 Python 自己做对齐（sections 的 FOA 重算）
import pefile
src = open("dump.bin","rb").read()
pe = pefile.PE(data=src, fast_load=True)
pe.OPTIONAL_HEADER.FileAlignment = 0x200
pe.OPTIONAL_HEADER.SectionAlignment = 0x1000
pe.OPTIONAL_HEADER.SizeOfHeaders = 0x400
for s in pe.sections:
    s.PointerToRawData = 0
pe.write("out/realigned_raw.exe")     # 之后用 pefile 的 align 逻辑或 PE_unmapper 再修一次
```

### 4.4 直接命令行 dump（无 GUI）

```text
; x64dbg 脚本：OEP 命中后按 SizeOfImage 整段保存
savedata "C:\out\mem_400000.bin", 0x400000, 0x5B000
```

```gdb
; gdb：dump ELF 进程映射（Android/Linux）
dump memory /home/re/out/mem_0.bin 0x7a00000000 0x7a00100000
info proc mappings
```

判据：dump 文件前两字节是 `4D 5A`（PE）或 `7F 45 4C 46`（ELF）；`rabin2 -I` 能读出头且 `SizeOfImage` 与 dump 大小量级一致。

## 5. IAT 重建

### 5.1 自动（Scylla / pe-sieve）

- Scylla 的 `IAT Autosearch` 原理：在内存里找「连续指向各模块导出函数的指针数组」，用模块导出表反向匹配。
- `Fix Dump` 会写一个新的节（通常叫 `.scy`）存放新的导入表，并修正 `DataDirectory[1]` 与 `DataDirectory[12]`。
- pe-sieve `/imp 3` 更激进：按「调用点前一条 `call [mem]`」反推 IAT 槽，适合 IAT 被壳搬散的情况。

判据：修复后 `rabin2 -i` 列出的 DLL 数量 ≥ 3 且函数名可读；`rabin2 -zz | grep -i http` 能搜到 URL → 导入与字符串都活了。

### 5.2 手工修复（自动失败时）

失败原因通常是：IAT 被分片/加密/在堆上重建。做法：

1. 在 OEP 附近找所有 `call qword ptr [rip+xxx]` / `call dword ptr [0x40xxxx]`，收集目标槽地址。
2. 运行到 OEP 后读这些槽的值（`dump` 命令），得到真实函数地址。
3. 用「模块基址 + 导出表」反查函数名：

```python
# 目的：地址 → 模块!函数名。预期：打印 KERNEL32.dll!CreateFileW 之类
import pefile, glob
mods = {}
for p in glob.glob("/home/re/mods/*.dll"):     # 分析机上导出的系统 DLL 副本
    pe = pefile.PE(p, fast_load=True)
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXPORT']])
    funcs = {}
    if hasattr(pe, "DIRECTORY_ENTRY_EXPORT"):
        for e in pe.DIRECTORY_ENTRY_EXPORT.symbols:
            if e.name: funcs[pe.OPTIONAL_HEADER.ImageBase + e.address] = e.name.decode()
    mods[p.split("/")[-1].lower()] = funcs
def resolve(addr, base_map):
    for m, base in base_map.items():                # base_map: 模块名 → 运行时基址
        if base <= addr < base + 0x2000000:
            off = addr - base + 0x10000000            # 用磁盘副本的 ImageBase 换算
            for a, n in mods.get(m, {}).items():
                if a == off: return f"{m}!{n}"
    return None
```

4. 按 thunk 结构写回：`IMAGE_IMPORT_DESCRIPTOR` → `INT`（Hint/Name 表）→ `IAT`。没有 `INT` 时，手工在文件末尾新建一个 `.idata` 节，把名字字符串与 thunk 数组都放进去，再改 `DataDirectory[1]`。

### 5.3 调用约定与 thunk 判断

| 现象 | 判断 |
|---|---|
| `call [addr]` 前有 `push` 参数、后有 `add esp, n` | `__cdecl` |
| `call [addr]` 前 `mov ecx, this` | `__thiscall`/`__fastcall`（看是否再 `mov edx`） |
| 64 位 `mov rcx,rdx,r8,r9` 四个参数 | `__fastcall`（Win64 唯一约定） |
| IAT 槽值是 `0x0000xxxx` 小整数 | 序号导入（Ordinal），需按序号查导出表 |
| IAT 槽值指向模块内的 `jmp [另一槽]` | 转发导出（Forwarder），需展开 |
| 槽值不在任何模块范围 | 未解析/壳的假 thunk，要剔除 |

按序号导入的处理：`GetProcAddress(hMod, (LPCSTR)ordinal)`，Scylla 里显示为 `#123`，修复时写 `IMAGE_ORDINAL_FLAG | 123`（32 位 `0x80000000`，64 位 `0x8000000000000000`）。

判据：修复后的文件在 IDA 里 `Imports` 窗口没有被标红的项（IDA 会把无效导入显示为 `BAD`），且 `Ctrl+X` 某个导入能看到合理调用点。

## 6. 修复损坏的 PE 头（dump 后打不开的四大原因）

| 症状 | 原因 | 修法 |
|---|---|---|
| IDA 报 "not a valid PE" | `e_lfanew` 或 `SizeOfHeaders` 被壳改 | 用 pefile 重写 `OPTIONAL_HEADER.SizeOfHeaders=0x400`、校验 `e_lfanew` |
| 能打开但地址全偏移 | 节 `PointerToRawData` 未按 FileAlignment 重排 | PE_unmapper / 手工重算 |
| 导入全是无效 | `DataDirectory[1]`/`[12]` 还是壳的旧值 | 指向新建 `.idata` 节，`Size` 按实际 thunk 数组 |
| 运行即崩 | `SizeOfImage`/`SectionAlignment` 与内存布局不符 | 按 dump 范围重设 `SizeOfImage`，对齐改 0x1000 |
| 节被合并/抹名 | 壳把多节合并 | 重建节表：按 dump 里的实际权限切 4 段（`.text/.rdata/.data/.reloc`） |

```python
# 目的：一键修常见头部问题。预期：out/fixed.exe 能被 rabin2/IDA 打开
import pefile, math
pe = pefile.PE("dump.bin", fast_load=True)
oh = pe.OPTIONAL_HEADER
oh.SectionAlignment = 0x1000
oh.FileAlignment = 0x200
oh.SizeOfHeaders = 0x400
# 让每节的 raw 指针连续、大小按 vsz 对齐
cur = 0x400
for s in pe.sections:
    s.SizeOfRawData = int(math.ceil(s.Misc_VirtualSize / 0x200.0)) * 0x200
    s.PointerToRawData = cur
    cur += s.SizeOfRawData
oh.SizeOfImage = max(s.VirtualAddress + s.Misc_VirtualSize for s in pe.sections)
oh.SizeOfImage = int(math.ceil(oh.SizeOfImage / 0x1000.0)) * 0x1000
pe.write("out/fixed.exe")
```

判据：`rabin2 -I out/fixed.exe` 打印出 `arch/bits/subsys` 且 `rabin2 -S` 每节 raw 大小非零、`rabin2 -i` 至少能解析出 `kernel32.dll` → 头部修好。

## 7. 进程镂空（hollowing）与 doppelganging 的 dump 差异

| 技术 | 磁盘文件 | 内存 | dump 差异 |
|---|---|---|---|
| 普通加壳 | 有壳 | 解压后代码在私有内存或改写的节 | dump 主模块即可 |
| Process Hollowing | 宿主是合法 exe（如 `svchost.exe`） | 主模块被 `NtUnmapViewOfSection` 卸掉后写入恶意 PE | **磁盘宿主无害**；必须从内存 dump，且 dump 出来的 PE 与被替换的 PE 是两份不同文件 |
| Process Doppelganging | 用 `TxF` 事务把恶意文件映射为「合法文件路径」 | 内存节来自事务文件，磁盘上看不到恶意内容 | dump 得到的是「内存里的 PE」，头部常残留 `IMAGE_SECTION_HEADER` 但 `PointerToRawData` 与文件不符 |
| Reflective Loading | 无文件落地 | 完全私有内存里的 PE | 需 `pe-sieve /shellc` 或 WinDbg 手工定位 `MZ` 后 dump |

```text
; WinDbg 找 hollowing 的替换镜像
0:000> !address
; 找 MEM_PRIVATE + PAGE_EXECUTE_READWRITE 的基址，如 0x400000
0:000> s -a 0x400000 L?0x100000 "MZ"
0:000> .writemem C:\out\hollow_400000.bin 0x400000 L?0x80000
```

判据：如果 dump 出来的 PE 头里的 `AddressOfEntryPoint` 指到一段未被节覆盖的区域，或者节表 `PointerToRawData` 全为 0，这就是「只存在于内存的镜像」，需要用第 6 节重建节表，而不是当成损坏丢弃。

## 8. .NET 脱壳（dnSpy + de4dot）

```powershell
# 目的：去混淆 + 反编译。预期：dnSpy 能展开所有命名空间与方法体
& "C:\Tools\de4dot\de4dot.exe" -f sample.exe -o out\cleaned.exe
& "C:\Tools\dnSpy\dnSpy.exe" out\cleaned.exe
```

| 混淆器 | 特征 | 处理 |
|---|---|---|
| ConfuserEx | `<Module>.cctor` 里 `Assembly.Load` 解密、方法体是 `jmp` | `de4dot -p cr` + 手工 hook `Module.cctor` |
| .NET Reactor | 方法体被替换成 native 调用、`NE` 节 | `de4dot --dr` / 找 `NecroBit` 段 |
| SmartAssembly | 字符串资源在 `#US` 流、`GetString` 解密 | `de4dot -p sa` |
| Eazfuscator | 常量被拆分成 `int` 运算 | `de4dot -p ea` |
| 加密方法体（native 化） | `MethodDef.RVA` 指向 native 代码 | IDA 按原生分析那段，或 dump 时抓 `JIT` 后的代码 |

```bash
# 目的：静态看是否 .NET 及混淆痕迹。预期：列出 type 数与可疑字符串
python - <<'PY'
import dnfile
pe = dnfile.dnPE("sample.exe")
print("net:", pe.net is not None)
if pe.net:
    md = pe.net.mdtables
    print("TypeDef:", len(md.TypeDef.rows), "MethodDef:", len(md.MethodDef.rows))
    for s in (pe.net.user_strings or [])[:10]:
        print(repr(s.value)[:80])
PY
```

判据：de4dot 处理后 dnSpy 里「每个方法都有可读 IL、字符串是明文、没有 `jmp` 到 native`」→ 成功。若方法体仍是 `jmp`，说明是 native 化混淆，回到原生 PE 流程。

## 9. 配置提取前置（TrickBot / Emotet 这类家族）

这类样本的配置**不在明文**，需要先脱壳再解密。标准顺序：

1. **脱壳到 OEP**（本文件第 3-6 节），拿到可静态分析的镜像；
2. **定位配置解密函数**：静态找「读大块数据 → 循环 xor/AES → 写入结构体」的函数，常见形态是 `memcpy` + `for` + `CryptDecrypt`，或纯 `xor` 循环；
3. **拿密钥**：密钥常是「样本内常量 + 机器 GUID 派生」，纯静态不够时用 frida/x64dbg 在解密函数返回处 dump 缓冲区（04 号文件）；
4. **解析结构**：配置通常是 TLV 或「`<config><srv>...` 明文 XML/JSON」在解密后出现；用 `rabin2 -zz` 在 dump 后的镜像里搜 `srv`、`gtag`、`<mcconf>`；
5. **落库**：把 C2、URI 模板、RSA 公钥、互斥体写进样本卡 IOC。

```bash
# 目的：脱壳后的镜像里直接搜配置标记。预期：命中若干 URL/标记
rabin2 -zz out/dump_SCY.exe | grep -aiE 'srv|gtag|mcconf|<config|botnet|uri' | head -20
strings -el out/dump_SCY.exe | grep -aiE 'https?://' | head
```

判据：搜到的 C2 能用 `tshark` 在动态 pcap 里对上（同一域名/URI 模板出现在真实请求里）→ 配置提取成功；只搜到字符串没验证，只能标「疑似」。

## 10. 端到端流水线（贴进笔记照做）

```text
1. rabin2 -I -S -i + 熵脚本 → 判壳（第 1 节）
2. UPX? → upx -d；.NET? → de4dot + dnSpy；否则继续
3. x64dbg 加载，入口停下
4. ESP 定律 / 内存断点 / 硬件执行断点 → OEP（第 3 节）
5. Scylla: Autosearch → Get Imports → Dump → Fix Dump
   或 pe-sieve /pid → /dmode 3 → /imp 3
6. PE_unmapper 重排对齐（第 4.3 节）
7. 头部修复脚本（第 6 节）
8. 验证：rabin2 -I / -i / -zz / IDA 打开看 Imports 与字符串
9. 记录：OEP 地址、dump 大小、IAT 项数、修复的偏移，写入样本卡
```

判据（最终验收，缺一不可）：

- `rabin2 -I` 头部正常（arch/bits/subsys 合理）；
- `rabin2 -i` 导入 ≥ 3 个 DLL 且函数名可读、无 `BAD`；
- `rabin2 -zz` 能搜到 URL/路径/错误信息；
- IDA 打开后 `Functions` 数量级合理（不是 1 个巨型函数）；
- 能定位到至少一个业务函数（写文件/发网络/解密配置）。

## 11. 常见坑

| 坑 | 现象 | 处理 |
|---|---|---|
| OEP 找早了 | dump 出来还是壳的代码，导入全是壳的 | 看是否有 CRT 初始化特征；用内存断点再往后跑 |
| OEP 找晚了 | 错过了原始代码，dump 里已有运行时数据污染 | 回退到 `popad` 之后第一条 `jmp` |
| 用文件偏移当基址 | dump 大小不对、地址全错 | 用 `ImageBase`（PE）/ 最小 `PT_LOAD.p_vaddr`（ELF） |
| dump 时进程还在跑 | 内存正在被改写，拿到不一致快照 | 先 `SuspendThread`（x64dbg 暂停即暂停），或多次 dump 比对 |
| 忘记重排 section | IDA 里所有字符串偏移错 | PE_unmapper / 第 6 节脚本 |
| IAT 修复后仍有 `BAD` | 序号导入/转发导出没展开 | 按第 5.3 节处理 |
| 直接跑修复后的文件 | 产物崩溃，误以为 dump 失败 | dump 文件只用于静态分析，不必可运行 |
| UPX 改版硬 `upx -d` | `CantUnpackException` | 先修 `SizeOfRawData` 再试；仍失败转通用流程 |
| Themida/VMProtect 硬啃 | 几天没进展 | 用 pe-sieve 抓内存 + 行为分析，放弃完整还原 |
| .NET 用 x64dbg 脱 | 永远找不到 OEP | 走 de4dot/dnSpy 专用流程 |
| 不记 OEP 与偏移 | 报告无法复现 | 样本卡必填 OEP / dump 大小 / IAT 项数 |
