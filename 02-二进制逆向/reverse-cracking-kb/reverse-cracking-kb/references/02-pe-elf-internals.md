# 02 PE / ELF 二进制格式内幕

用途：把「一个字节文件」翻译成「段、符号、导入、重定位、回调」这些可操作的结构，是脱壳、修 IAT、找校验点的前置。当你要回答「这是什么东西编的、有没有壳、导入表为什么只有三个 API」时读本文件。

核心结论先给：**分析的全部麻烦都来自「文件里的偏移」与「内存里的地址」不是一回事**。PE 用 RVA↔FOA 换算，ELF 用 p_vaddr↔p_offset 加基址，搞错一步就会 dump 出一堆无效指针。

## 1. PE 格式

### 1.1 头结构拓扑

```text
DOS Header (e_magic="MZ", e_lfanew → NT Header)
  └─ NT Header
       ├─ Signature "PE\0\0"
       ├─ FileHeader: Machine / NumberOfSections / TimeDateStamp / SizeOfOptionalHeader / Characteristics
       └─ OptionalHeader
            Magic 0x10b=PE32, 0x20b=PE32+, 0x107=ROM
            ImageBase / SectionAlignment / FileAlignment / AddressOfEntryPoint(RVA) / BaseOfCode
            SizeOfImage / SizeOfHeaders / CheckSum / Subsystem / DllCharacteristics
            DataDirectory[16]  (Export, Import, Resource, Exception, Security, Reloc,
                                Debug, Architecture, GlobalPtr, TLS, LoadConfig, BoundImport,
                                IAT, DelayImport, CLR, Reserved)
Section Table (NumberOfSections × 40 bytes)
  Name[8] / VirtualSize / VirtualAddress(RVA) / SizeOfRawData / PointerToRawData(FOA)
  / PointerToRelocations / Characteristics
```

`Characteristics` 关键位：`0x20000000` 可执行、`0x40000000` 可读、`0x80000000` 可写、`0x00000020` 含代码、`0x00000040` 含已初始化数据、`0x02000000` 可丢弃。

### 1.2 RVA ↔ FOA 换算（必须背下来）

设节 `S`：`S.VirtualAddress ≤ RVA < S.VirtualAddress + max(S.VirtualSize, S.SizeOfRawData)`。

```text
FOA = RVA - S.VirtualAddress + S.PointerToRawData
RVA = FOA - S.PointerToRawData + S.VirtualAddress
```

两个特例必须单独处理：

1. `RVA < SizeOfHeaders`：文件头区域，`FOA = RVA`（头不按节映射，但 `FileAlignment` 对齐下如此成立）。
2. 节内 `SizeOfRawData < VirtualSize`（BSS 段）：`RVA` 落在 `[VA+SizeOfRawData, VA+VirtualSize)` 时无文件对应，读出来必须是 0，dump 时用 0 填。

```python
# 目的：可靠的 RVA→FOA，含头区与 BSS 处理。预期：打印 FOA 或 None
import pefile
pe = pefile.PE("sample.exe", fast_load=True)
def rva2foa(pe, rva):
    if rva < pe.OPTIONAL_HEADER.SizeOfHeaders:
        return rva
    for s in pe.sections:
        va, vs = s.VirtualAddress, max(s.Misc_VirtualSize, s.SizeOfRawData)
        if va <= rva < va + vs:
            delta = rva - va
            if delta >= s.SizeOfRawData:
                return None                      # BSS，无文件数据
            return s.PointerToRawData + delta
    return None
print(hex(pe.OPTIONAL_HEADER.AddressOfEntryPoint), rva2foa(pe, pe.OPTIONAL_HEADER.AddressOfEntryPoint))
```

判据：对同一个已知可见字符串，`pe.get_offset_from_rva(pe.get_rva_from_offset(x)) == x` 往返一致；不一致就说明踩到了 BSS 或未对齐节。

### 1.3 导入表（IAT 的来源）

```text
IMAGE_IMPORT_DESCRIPTOR[OriginalFirstThunk(INT), TimeDateStamp, ForwarderChain, Name, FirstThunk(IAT)]
   Name → "KERNEL32.dll"
   OriginalFirstThunk → IMAGE_THUNK_DATA 数组（按序号或 Hint/Name）
   FirstThunk → 加载后被写成的真实函数地址（这就是重建 IAT 要还原的东西）
```

- 绑定导入（BoundImport）会把地址预写进 IAT，加壳样本常见 `TimeDateStamp != 0`。
- 延迟导入（DelayImport, DataDirectory[13]）在首次调用时才解析，脱壳时常漏掉。
- 名字被抹掉（`OriginalFirstThunk == 0`）时，只能靠 `FirstThunk` 里已解析的地址反查所属模块：枚举各模块导出表，按地址区间匹配，这就是 Scylla 自动修复的原理。

```bash
# 目的：一眼看导入表是否"太干净"。预期：壳样本只有 LoadLibraryA/GetProcAddress/VirtualProtect
rabin2 -i sample.exe
# 只列 DLL 名与函数数
rabin2 -i sample.exe | awk '{print $NF}' | sort | uniq -c | sort -rn | head
```

### 1.4 导出表 / 重定位 / TLS / 资源

| 结构 | 位置 | 分析价值 |
|---|---|---|
| Export | DataDirectory[0] | 判断是 DLL 还是被改造的宿主；导出名可暴露家族（如 `ServiceMain`） |
| BaseReloc | DataDirectory[5] | 判断是否可 ASLR；`.reloc` 被删=固定基址，利于硬编码断点 |
| TLS | DataDirectory[9] | TLS 回调在 `AddressOfEntryPoint` **之前**执行，是壳/反调试常用入口 |
| Resource | DataDirectory[2] | 图标、版本信息（伪装）、内嵌 PE/配置（`RT_RCDATA`） |
| LoadConfig | DataDirectory[10] | CFG 表、SEH 表，用于判断是否开了 Control Flow Guard |
| Debug | DataDirectory[6] | PDB 路径常残留编译机用户名与项目名 |

TLS 回调枚举：

```bash
# 目的：确认入口点前是否有 TLS 回调（壳的经典藏身处）。预期：非空列表
rabin2 -H sample.exe | grep -i tls
python - <<'PY'
import pefile
pe = pefile.PE("sample.exe")
if hasattr(pe, "DIRECTORY_ENTRY_TLS"):
    t = pe.DIRECTORY_ENTRY_TLS.struct
    print("Callbacks VA:", hex(t.AddressOfCallBacks))
    cb = t.AddressOfCallBacks - pe.OPTIONAL_HEADER.ImageBase
    off = pe.get_offset_from_rva(cb)
    while True:
        v = int.from_bytes(pe.__data__[off:off+8], "little"); off += 8
        if v == 0: break
        print("  callback RVA:", hex(v - pe.OPTIONAL_HEADER.ImageBase))
PY
```

### 1.5 .NET CLR 头与 Manifest

`DataDirectory[14]` 非零即为托管程序集。指向 `IMAGE_COR20_HEADER`：

```text
cb / MajorRuntimeVersion / MetaData(DataDirectory: RVA+Size) / Flags(1=ILONLY,2=32BITREQUIRED,8=STRONGNAMESIGNED)
EntryPointToken / Resources / StrongNameSignature / CodeManagerTable / VTableFixups
```

Manifest 在 metadata 的 `#~` 流里，`Assembly` 表给出名字/版本/公钥，`AssemblyRef` 给出引用的外部程序集——`.NET Reactor`、`ConfuserEx` 常改这些名字做混淆。

```bash
# 目的：确认是否 .NET 及是否被混淆器改过名字。预期：输出 assembly 名与引用列表
python - <<'PY'
import dnfile
pe = dnfile.dnPE("sample.exe")
print("is .NET:", pe.net is not None)
if pe.net:
    md = pe.net.mdtables
    for r in (md.Assembly or []):
        print("Assembly:", r.Name, r.MajorVersion, r.MinorVersion)
    for r in (md.AssemblyRef or [])[:10]:
        print("Ref:", r.Name)
PY
```

`Flags & 1 == 0`（非 ILONLY）= 混合模式程序集，内含原生代码，dnSpy 看不到全部逻辑，要按原生 PE 分析。

### 1.6 格式级加壳 / 混淆特征（判据表）

| 特征 | 判据 | 指向 |
|---|---|---|
| 节名异常 | `.aspack` `.adata` `.themida` `.vmp0` `.enigma1` `UPX0/UPX1` 或随机字母节 | 对应壳 |
| 熵 > 7.2 | `rabin2 -S` 后按节算熵，单节 >7.2 且可执行 | 加密/压缩壳 |
| 入口点在最后一节 | `AddressOfEntryPoint` 落在节表最后一项的 RVA 区间 | 外壳代码段 |
| 导入极少 | 只有 `LoadLibraryA`+`GetProcAddress`（或 `VirtualAlloc`/`VirtualProtect`） | 运行时解析导入 |
| 原始大小 ≫ 虚拟大小 | `SizeOfRawData` 远小于 `VirtualSize` | 运行时解压到内存 |
| 可写+可执行节 | `Characteristics` 同时含 `0x20000000|0x80000000` | 自修改/解压区 |
| Overlay | `PointerToRawData+SizeOfRawData < 文件大小` | 附加数据、内嵌载荷、配置 |
| 节数量极少 | 只有 2-3 节且 `.text` 巨大 | 打包后单段 |
| 时间戳异常 | `TimeDateStamp` 在 1970/2100 或全 0 | 伪造/清除 |
| 校验和异常 | `CheckSum` 与实算不符 | 被修改过（打补丁/加壳） |

```bash
# 目的：一条命令出「节表+熵+入口点」，用于判壳。预期：每节一行，含 entropy
rabin2 -S sample.exe
# 期望输出示例：
# idx=0 vaddr=0x00001000 paddr=0x00000400 sz=0x000a0000 vsz=0x000a2000 perm=-r-x name=.text
python - <<'PY'
import math, pefile
pe = pefile.PE("sample.exe")
for s in pe.sections:
    d = s.get_data()
    if not d: continue
    from collections import Counter
    c = Counter(d); n = len(d)
    ent = -sum((v/n) * math.log2(v/n) for v in c.values())
    print(f"{s.Name.decode(errors='replace').rstrip(chr(0)):10s} ent={ent:5.3f} exec={bool(s.Characteristics & 0x20000000)}")
PY
```

判据（一眼判壳三连）：

1. `rabin2 -S` 的节名 + 熵 → 认出已知壳或"未知加密壳"；
2. `rabin2 -i` 的导入数量 < 10 且集中在 `LoadLibrary/GetProcAddress` → 确认运行时解析；
3. `AddressOfEntryPoint` 是否落在最后一个可执行节 → 确认入口被劫持。

三条全中就是加壳，直接进 05 号文件；只有第三条中而导入正常，多半是伪造入口的混淆（如 `tcc`/`mingw` 自解压 stub），先静态跟一遍。

## 2. ELF 格式

### 2.1 段（Segment/Program Header）与节（Section Header）

- **段**是加载视图（`PT_LOAD` 决定内存映射），**节**是链接视图（调试/符号用）。strip 掉节头后程序照样能跑，但 `readelf -S` 会空。
- `p_vaddr` 是虚拟地址，`p_offset` 是文件偏移，映射关系：`VA = p_vaddr + (FOA - p_offset)`，且按 `p_align` 页对齐。
- 常见段：`PT_LOAD`（可执行/可写）、`PT_DYNAMIC`（动态链接信息）、`PT_INTERP`（`/system/bin/linker64` 或 `ld-linux`）、`PT_TLS`、`PT_NOTE`（`.note.gnu.build-id`）、`PT_GNU_STACK`（NX 位）、`PT_GNU_RELRO`。

```bash
# 目的：拿到加载视图（哪些段可执行/可写）。预期：段表，含 R E 标志
readelf -lW sample.elf
rabin2 -l sample.elf          # r2 视角的段
readelf -hW sample.elf        # e_type(EXEC/DYN)、e_machine、entry
readelf -SW sample.elf        # 节表（strip 后可能缺失）
```

### 2.2 PLT / GOT 延迟绑定

```text
call foo@plt → jmp *foo@got[.got.plt] → 首次指向 PLT[0] 的 push/reloc_index → _dl_runtime_resolve 填 GOT
```

- `objdump -d` 里 `call 1030 <printf@plt>` 之后 `jmp *0x2fca(%rip)`，那个 `0x2fca` 就是 GOT 槽。
- 全 RELRO（`-z relro -z now`）会把 `.got` 在加载后设为只读，且启动时全部解析——这种程序 hook GOT 需要先 `mprotect`。
- 静态分析要看真实目标，可用 `rabin2 -R` 列重定位，`readelf -rW` 看 `R_X86_64_JUMP_SLOT` / `R_AARCH64_JUMP_SLOT`。

```bash
# 目的：把 PLT 调用与符号对上。预期：每行一个 plt 槽与目标符号
readelf -rW sample.elf | grep -E 'JUMP_SLOT|GLOB_DAT' | head -20
objdump -d -M intel --section=.plt sample.elf | head -40
```

### 2.3 `.init_array` / `.fini_array` / 构造函数

```bash
# 目的：列出构造函数（壳与反调试常把逻辑塞这里）。预期：若干函数指针
readelf -x .init_array sample.elf | head
python - <<'PY'
from elftools.elf.elffile import ELFFile
f = open("sample.elf","rb"); e = ELFFile(f)
for name in (".init_array", ".fini_array"):
    s = e.get_section_by_name(name)
    if not s: continue
    d = s.data(); base = s["sh_addr"]
    for i in range(0, len(d), 8):
        v = int.from_bytes(d[i:i+8], "little")
        if v: print(name, hex(base+i), "->", hex(v))
PY
```

Android `.so` 的 `JNI_OnLoad` 与 `__attribute__((constructor))` 是最常见的"启动即反调试"位置。

### 2.4 符号与 strip 后恢复

1. **动态符号仍在**：`readelf --dyn-syms` 保留导出/导入，strip 不掉。
2. **函数边界靠特征恢复**：`r2 -A` 的 `aa`/`aac`、Ghidra 的 "Aggressive Instruction Finder"、`functionid`。
3. **ARM64 特有**：`adrp x0, ...; add x0, x0, ...` 组成 PC 相对寻址，字面量池（literal pool）紧跟函数尾部，恢复时别把数据当指令。
4. **静态链接特征**：无 `PT_INTERP`、无 `.dynsym` 外部导入、体积大（>500KB 的 hello）、含 `__libc_start_main` 但 `readelf -d` 空。Android 上还常见 `libc++_static` 与 `liblog` 被整段链入。

```bash
# 目的：判断是否静态链接。预期：无 INTERP、无 NEEDED
readelf -lW sample.elf | grep -c INTERP      # 0 = 静态
readelf -dW sample.elf 2>/dev/null | grep -c NEEDED
```

### 2.5 Mach-O 简述（只记差异点）

| 概念 | Mach-O 叫法 | 与 ELF 的差异 |
|---|---|---|
| 文件头 | `mach_header_64`（magic `0xfeedfacf`） | 用 `LC_*` load commands 描述一切 |
| 段/节 | `LC_SEGMENT_64` + `__TEXT,__text` | 节名是 `segment,section` 两段式 |
| 导入 | `LC_DYLD_INFO_ONLY` / `__got` / `__la_symbol_ptr` | 懒绑定由 dyld_stub_binder 完成 |
| 符号 | `LC_SYMTAB`（`_` 前缀） | 名字前有下划线 |
| Fat/Universal | `0xcafebabe` 包含多架构 | 一个文件多份 header |

命令：`rabin2 -I`、`otool -l`（macOS）、`lief` 解析。ARM64 的 iOS/Android 混淆思路一致：字符串加密 + 间接调用 + 反调试。

## 3. 语言/编译器指纹（判据：这是什么编的）

| 现象 | 结论 |
|---|---|
| 节名 `.text .data .rdata`、导入 `msvcrt`/`vcruntime140`、有 `Rich` 头 | MSVC 编译 |
| 有 `.debug_*`、`___mingw_*`、`libgcc` 符号、`__main` | MinGW/GCC |
| `.rsrc` 里有 `RT_ICON` 且 `.text` 巨大、字符串含 `rust_panic` | Rust |
| 导入 `_CorExeMain`、CLR 头非零 | .NET |
| 字符串含 `PyInstaller`、`pyi-`、`MEIPASS` | PyInstaller 打包 |
| `Go build ID`、`.gopclntab`、`runtime.morestack` | Go |
| `libflutter.so` / `libhermes` / `libil2cpp.so` 在 APK 里 | Flutter / RN / Unity(il2cpp) |
| `AutoIt`、`AU3!EA06` | AutoIt 脚本打包 |

```bash
# 目的：一次拿全指纹。预期：格式、架构、编译器、语言线索
rabin2 -I sample.exe
rabin2 -zz sample.exe | grep -aiE 'go1\.|rust_panic|pyinstaller|AutoIt|il2cpp|mscoree' | head
```

判据：`rabin2 -I` 的 `arch/lang` 字段能直接给出 `x86/pe/c++` 或 `arm/aarch64/elf`；语言判断要靠字符串与导入的组合，单条线索不下结论。

## 4. 常见坑

| 坑 | 后果 | 处理 |
|---|---|---|
| 用 FOA 当 RVA 下断点 | 断点永不命中 | 先换算，再乘 ImageBase 加基址 |
| 忽略 BSS 段 | dump 出来一堆乱码指针 | `SizeOfRawData` 之外填 0 |
| `SizeOfOptionalHeader` 被改 | 节表解析错位 | 用 pefile 的 `sections` 而不是手算偏移 |
| 64 位用 `IMAGE_THUNK_DATA32` | 导入解析全错 | PE32+ 用 8 字节 thunk，高位为 0 才是序号 |
| 只看 `.text` 熵 | 漏掉压缩在 `.rsrc` 的载荷 | 全节遍历 + Overlay 单独算熵 |
| 把 TLS 回调当普通函数 | 漏掉入口前的解密 | 先查 DataDirectory[9] |
| ELF strip 后放弃符号 | 分析量翻倍 | 用 `--dyn-syms` + FLIRT/functionid 恢复 |
| 忽略 `p_align` | 段映射错位 4KB | 按 `p_align` 对齐计算 VA |

## 5. 快速问答（贴到分析笔记里）

- 是不是加壳？→ 节名/熵/入口点/导入数量 四查。
- 什么语言？→ 节名 + 导入 + 特征字符串 三查；.NET 看 CLR 头。
- 有没有 .NET？→ `DataDirectory[14] != 0` 且 `COR20.MetaData` 可解析。
- 有没有 TLS 回调？→ DataDirectory[9] 非零，且回调地址在 `.text` 之外更可疑。
- 有没有 Overlay？→ `sum(SizeOfRawData) + SizeOfHeaders < filesize`，差值单独 `binwalk`。
- dump 该按哪个基址修？→ `ImageBase`（PE）/ 最小 `PT_LOAD.p_vaddr`（ELF）；ASLR 开着就取运行时基址。
