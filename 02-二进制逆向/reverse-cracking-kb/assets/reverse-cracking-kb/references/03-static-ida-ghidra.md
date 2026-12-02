# 03 静态分析：IDA / Ghidra 工作流

用途：在不运行样本的前提下，把「入口之后的每一条路径」变成可读的伪代码，并恢复被抹掉的语义（导入、字符串、结构体、switch、虚表）。当你要判断「校验点在哪、配置怎么解、字符串怎么还原」时读本文件。

本文件默认两台机器：Android/Termux 侧用 **Ghidra headless**（proot Ubuntu + JDK17）跑批量与自动化；Windows 分析机侧用 **IDA Free/Pro** 做交互式深挖。两者脚本可以互相翻译，第 8 节给对照表。

## 1. 加载与初始化策略

### 1.1 加载选项决定后面一半的成败

| 选项 | 什么时候必须改 | 后果 |
|---|---|---|
| Processor type | ARM64 样本被识别成 ARM、或 `.so` 入口异常 | 反汇编全错 |
| Base address | 非标准 PE（基址 0x400000 之外）、固件、raw dump | 交叉引用全偏 |
| Manual load / 不自动分析 | 壳样本、超大样本 | 自动分析把数据当代码，浪费时间 |
| Load resources / debug info | 需要 PDB 或资源里的载荷 | 漏掉内嵌 PE |
| Entry point 覆盖 | 入口被改，需要从 TLS 回调或已知函数起手 | 分析起点错 |
| "Rename exported/imported" | 导入被抹，需要手工重建 | 全是 `sub_xxx` |

Ghidra 的对应项在 Import 对话框：`Language`（手动指定）、`Base Address`、`Options → Loader`（PE 可关 "Parse PE Header" 的部分项）、`Analysis → 关掉 "Aggressive Instruction Finder"`（大样本提速）。

判据：打开后 `Functions` 窗口里 `_start/main/WinMain` 至少有一个被正确识别；若全是 `FUN_`，说明语言或基址选错，重开而不是硬啃。

### 1.2 项目与版本管理

```bash
# Ghidra：一个样本一个项目目录，产物留在项目里，便于复现
/opt/ghidra/support/analyzeHeadless /home/re/ghidra_proj sample01 \
  -import /home/re/samples/6f1a2b3c4d5e6f70_unknown.exe \
  -overwrite -analysisTimeoutPerFile 1800 \
  -scriptPath /home/re/tools/ghidra_scripts \
  -postScript DumpStrings.py -postScript ExportXrefs.py \
  -log /home/re/out/sample01/headless.log -deleteProject
```

参数含义：`-import` 导入；`-overwrite` 覆盖同名程序；`-analysisTimeoutPerFile` 单文件分析上限（秒，防挂死）；`-scriptPath` 脚本目录；`-postScript` 分析后脚本；`-deleteProject` 用完删项目（批量场景）。

预期输出：`REPORT: Analysis succeeded for file: ...`。若出现 `Timeout`，先关掉 "Decompiler Parameter ID" 再跑。

```bash
# 已有项目里对单个程序重跑脚本（不重新导入）
/opt/ghidra/support/analyzeHeadless /home/re/ghidra_proj sample01 \
  -process '6f1a2b3c4d5e6f70_unknown.exe' -noanalysis \
  -postScript DecryptStubEmu.py 0x401000 0x401120
```

## 2. IDA 工作流（Free 版够用，Pro 版多一些反编译器特性）

### 2.1 首轮 15 分钟固定动作

1. `File → Load file`，勾掉 "Create segments" 的自动修正，确认基址。
2. `Shift+F12`（Strings）→ 按长度过滤，看有没有 URL/路径/错误信息残留。
3. `Ctrl+E`（Exports）→ `Ctrl+I`（Imports）→ 判断是否被抹。
4. `View → Open subviews → Segments`（`Shift+F7`）→ 核对节权限与熵。
5. `Ctrl+S`（Segments 列表）→ 找可写+可执行段。
6. `Options → General → Number of opcode bytes = 6`，方便看指令字节。
7. `Alt+B`（Search → Sequence of bytes）搜特征常量（AES S-box、CRC 表）。
8. 给关键函数建 `struct`，之后 `T` 应用类型，伪代码质量立刻提升。

### 2.2 类型库与结构体重建

```c
// 目的：让 IDA 认识 Windows 结构体。Local types（Shift+F1）里插入后按 F5 刷新
typedef struct _MY_CFG {
    DWORD magic;        // 0x00 "CFG1"
    DWORD version;      // 0x04
    DWORD size;         // 0x08
    BYTE  key[16];      // 0x0C
    char  c2[128];      // 0x1C
} MY_CFG;
```

操作路径：`Shift+F1` 粘贴 → `Ctrl+F9`（Local types 编译）→ 在反编译窗口把变量 `Y` 改成 `MY_CFG *`。Ghidra 等价：`Data Type Manager → 右键 → New → Structure`，然后 `Ctrl+L` 重新反编译。

### 2.3 交叉引用与调用图

| 目的 | IDA | Ghidra |
|---|---|---|
| 谁调用了这个函数 | `X`（xrefs to） | 右键 → References → Show References to |
| 这个函数调用了谁 | 反编译窗口内点函数名 | 双击 / Decompiler 内联 |
| 全部引用列表 | `Ctrl+X` | `Search → For Address References` |
| 调用图 | `View → Graphs → Function calls` | `Window → Function Call Graph` |
| 字符串引用 | 双击字符串 → 引用列表 | 同上 |
| 立即数搜索 | `Alt+B` / `Alt+I` | `Search → For Scalars` |

判据：找到「读取用户输入 → 与常量比较 → 决定分支」的三段结构，才算找到校验点；只看字符串交叉引用容易误判（同一字符串可能只用于报错）。

### 2.4 FLIRT 签名与库函数识别

IDA：`File → Load file → FLIRT signature`，或 `Options → Compiler` 指定编译器版本；库签名目录 `IDA/sig/pc/`（`vc6rt`, `mssdk`, `libcmt`）。识别后 `printf`、`memcpy` 这类函数会直接命名，反编译规模骤降。

Ghidra：`Analysis → FID → Configure` 指向 `.fidbf` 库，或用 `Function ID` 插件。

判据：识别后 `Functions` 数量明显下降、反编译里出现 `memcpy/malloc` 等标准名；若签名后仍大量 `sub_` 且体量小，可能是被内联/改写过（`-O2` 常见），不要继续硬套签名。

### 2.5 IDAPython 脚本（常用四段）

```python
# 目的：列出所有导入 + 调用次数，用于判断"导入表被抹"
import ida_nalt, idaapi, idautils, idc
for i in range(ida_nalt.get_import_module_qty()):
    name = ida_nalt.get_import_module_name(i)
    def cb(ea, nm, ord_, ctx):
        print(f"{name}!{nm or ord_} @ {ea:#x}")
        return True
    ida_nalt.enum_import_names(i, cb)
```

```python
# 目的：把某函数内所有字符串引用打印出来（配置提取常用）
import idautils, idc, ida_bytes
target = 0x401000
for insn in idautils.Heads(target, idc.get_func_attr(target, idc.FUNCATTR_END)):
    for x in idautils.XrefsFrom(insn, 0):
        if x.type in (idc.dr_O, idc.dr_R):
            s = idc.get_strlit_contents(x.to, -1, 0)
            if s: print(hex(insn), x.to, s)
```

```python
# 目的：全库扫描并命名 32 字符 hex 常量（常见 C2 域名/密钥）
import idautils, idc, re
pat = re.compile(rb'^[0-9a-f]{32,64}$')
for s in idautils.Strings():
    if pat.match(s.str.encode(errors='ignore')):
        print(hex(s.ea), s.str)
```

```python
# 目的：批量给"取地址再调用"的间接调用建 xref（还原 C2 分发表）
import idautils
for ea in idautils.Heads():
    if idc.print_insn_mnem(ea) == "call" and idc.get_operand_type(ea, 0) == idc.o_reg:
        print("indirect call @", hex(ea), idc.generate_disasm_line(ea, 0))
```

Ghidra 对应脚本（Python 2 语义的 Jython，注意用 `#@category`）：

```python
#@category RE
# 目的：遍历函数，打印其中所有字符串引用
from ghidra.program.model.symbol import RefType
fm = currentProgram.getFunctionManager()
for f in fm.getFunctions(True):
    it = f.getBody().getAddresses(True)
    for a in it:
        for r in getReferencesFrom(a):
            if r.getReferenceType().isData():
                d = getDataAt(r.getToAddress())
                if d is not None and d.hasStringValue():
                    print(f"{f.getName()} @{a}: {d.getValue()}")
```

## 3. 反编译质量提升（IDA 与 Ghidra 通用套路）

1. **重命名先于一切**：`sub_401000 → decrypt_cfg`，之后所有 xref 立刻可读。批量命名靠脚本，不靠手。
2. **寄存器变量收敛**：IDA `Ctrl+K` 把 `v1` 映射到 `eax`；Ghidra 在 Decompiler 里右键 "Register Variable" 或改 `HighVariable`。
3. **结构体传播**：一旦把指针设成 `MY_CFG *`，字段偏移自动展开；Ghidra 用 "Auto Create Structure" 从 `malloc(0x1C)` 推。
4. **switch 还原**：本质是跳转表。IDA 里 `Edit → Other → Specify switch idiom`；Ghidra 通常自动识别，失败时手工把 `jmp [eax*4+0x402000]` 标成 `Switch`。
5. **虚表识别**：`.rdata` 里连续函数指针数组 = vtable；IDA 里在该处 `E`（Define as array）+ 每项 `O`（offset）；Ghidra 用 "Create Pointer" 后 "Create Array"。
6. **thunk / 跳板**：`jmp sub_xxx` 全删（`N` 改名 + `Alt+F9` 折叠），否则调用图全是噪声。
7. **栈帧修正**：`__usercall`/`__fastcall` 手改（IDA `Y`），否则参数全错位；Ghidra 用 "Edit Function Signature"。
8. **合并 split 函数**：热补丁样本常把函数拆两段，`Alt+F9`/`F9` 调整函数边界。

判据：一段伪代码里「局部变量名全部有意义、无 `sub_`、无 `unk_`、无 `field_XX`」即达标；仍出现 `v1/v2` 的地方应该只剩纯算术。

## 4. 字符串与常量恢复

### 4.1 栈字符串（最常见）

```asm
mov dword ptr [ebp-10h], 74786574h   ; "txet" 小端
mov dword ptr [ebp-0Ch], 2E6C6D78h
```

IDA 里在栈变量上按 `A`（Convert to string），或写脚本按 4 字节扫描：

```python
# 目的：扫描所有函数里的"立即数拼字符串"。预期：打印疑似 ASCII 片段
import idautils, idc, struct
for ea in idautils.Heads():
    if idc.print_insn_mnem(ea) in ("mov", "movabs"):
        v = idc.get_operand_value(ea, 1)
        raw = struct.pack("<I", v & 0xFFFFFFFF)
        if all(32 <= b < 127 for b in raw):
            print(hex(ea), raw.decode(errors="replace"))
```

### 4.2 加密常量与算法指纹

| 常量 | 算法 |
|---|---|
| `0x9E3779B9` / `0x61C88647` | TEA / XXTEA（delta） |
| `0x67452301 0xEFCDAB89 0x98BADCFE 0x10325476` | MD5 |
| `0x6A09E667 0xBB67AE85 ...` | SHA-256 |
| 256 字节 S-box 以 `63 7C 77 7B` 开头 | AES |
| `0xEDB88320` | CRC32 |
| `0x5A827999 0x6ED9EBA1` | SHA-1 |
| `0x85EBCA6B` / `0xC2B2AE35` | MurmurHash3 finalizer |

```bash
# 目的：在文件里直接搜算法特征字节，快于开 IDA
python - <<'PY'
sig = {
 "AES_SBOX": bytes.fromhex("637c777bf26b6fc5"),
 "MD5_IV":  (0x67452301).to_bytes(4,"little"),
 "SHA256_K":(0x428a2f98).to_bytes(4,"little"),
}
d = open("sample.exe","rb").read()
for k, v in sig.items():
    i = d.find(v)
    print(k, "offset", hex(i) if i >= 0 else "not found")
PY
```

### 4.3 宏加密字符串（逐个字符解密）

典型形态：一串字节数组 + 循环 xor/add，或 `for` 里 `buf[i] = enc[i] ^ key`。定位方法：

1. 找「循环上界是常量、循环体内有字节读写、结果传给 API」的函数——IDA 里按 `Alt+T` 搜 `xor` 太散，改用反编译视图找 `for ( i = 0; i < 0x20; ++i )`。
2. 在调用 `printf`/`CreateFileW`/`InternetOpenUrlA` 前一步的实参回溯，往往正好是解密缓冲区。
3. 确认密钥来自哪里：立即数（静态可解）、栈上构造（静态可解）、`GetTickCount`/CPUID（动态才可解）。

```python
# 目的：静态解出 xor 单字节加密的字符串表。预期：打印明文
enc = bytes.fromhex("1a0b1c0d0e")
for k in range(256):
    p = bytes(b ^ k for b in enc)
    if all(32 <= c < 127 for c in p):
        print(hex(k), p)
```

```c
// 目的：把它写成 IDA 里能直接跑的 C 片段（File → IDC / 反编译窗口 patch）
char enc[] = { 0x1a, 0x0b, 0x1c, 0x0d, 0x0e, 0 };
for (int i = 0; enc[i]; ++i) enc[i] ^= 0x6b;
printf("%s\n", enc);
```

### 4.4 Unicorn 模拟解密 stub（静态解不开就模拟）

适用：解密逻辑依赖运行时寄存器/内存布局但**不依赖系统调用**。

```python
# 目的：把一段 x86 解密函数放进 Unicorn 跑，拿到解密后的缓冲区
# 需要：pip install unicorn capstone
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
from unicorn.x86_const import *
CODE = 0x400000; STACK = 0x700000; BUF = 0x800000
code = open("stub.bin", "rb").read()          # 从 IDA 里 dump 出的函数字节
mu = Uc(UC_ARCH_X86, UC_MODE_32)
mu.mem_map(CODE, 0x10000); mu.mem_map(STACK, 0x10000); mu.mem_map(BUF, 0x10000)
mu.mem_write(CODE, code)
mu.mem_write(BUF, open("enc.bin","rb").read())
mu.reg_write(UC_X86_REG_ESP, STACK + 0x8000)
mu.reg_write(UC_X86_REG_ECX, 0x20)            # 长度参数，按实际调用约定给
mu.reg_write(UC_X86_REG_EDX, BUF)
def hook(mu, addr, size, _):
    pass
mu.hook_add(UC_HOOK_CODE, hook, begin=CODE, end=CODE + len(code))
try:
    mu.emu_start(CODE, CODE + len(code))
except Exception as e:
    print("stop:", e)
print(mu.mem_read(BUF, 0x40))
```

判据：模拟结束后缓冲区里出现可读 ASCII 或合法 PE 头（`4D 5A`），说明 stub 选对、参数给对；全是原样字节说明参数（长度/密钥指针）没设对，回到调用点核对 `ecx/edx`。

Ghidra 侧等价：`Debugger → Emulator`（Ghidra 11 需要 `-Dghidra.debugger`）或直接上 `pcodeEmulator` 脚本；Android 样本更简单——直接 `frida` 调函数，见 04 号文件。

## 5. PEB 遍历与 API 哈希（无导入样本的核心）

壳/恶意代码常用「`fs:[0x30]` 拿 PEB → `Ldr->InLoadOrderModuleList` 遍历 → 取模块基址 → 解析导出表 → 按哈希匹配函数名」。识别标志：

- x86：`mov eax, fs:[0x30]`；x64：`mov rax, gs:[0x60]`。
- 出现 `0x3C`（e_lfanew）、`0x78/0x88`（导出表目录偏移）等魔法偏移。
- 一段循环对字符串做 `rol 13` / `imul 常量` 再比较。

```asm
; 典型 x86 片段（IDA 反汇编形态）
mov  eax, fs:[30h]        ; PEB
mov  eax, [eax+0Ch]       ; PEB_LDR_DATA
mov  esi, [eax+1Ch]       ; InLoadOrderModuleList.Flink
lodsd                     ; 下一个模块
mov  ebx, [eax+08h]       ; DllBase
```

```python
# 目的：暴力识别 API 哈希算法。已知 (函数名, 哈希值) 就能反推
def rol(x, n, bits=32): return ((x << n) | (x >> (bits - n))) & 0xFFFFFFFF
def h_ror13(s):
    v = 0
    for c in s.encode(): v = (rol(v, 13) ^ c) & 0xFFFFFFFF
    return v
def h_djb2(s):
    v = 5381
    for c in s.encode(): v = ((v * 33) + c) & 0xFFFFFFFF
    return v
for name in ("LoadLibraryA", "GetProcAddress", "VirtualAlloc"):
    print(name, hex(h_ror13(name)), hex(h_djb2(name)))
# 在样本里搜这些值（小端），命中就知道用了哪种哈希
```

```bash
# 目的：在二进制里定位已知哈希。预期：打印命中偏移
python - <<'PY'
import struct
d = open("sample.exe","rb").read()
for name, val in {"ror13_GetProcAddress":0x1c9a1b3c, "djb2_LoadLibraryA":0x1c9a1b3c}.items():
    pat = struct.pack("<I", val)
    offs = [i for i in range(len(d)) if d.startswith(pat, i)]
    print(name, [hex(i) for i in offs[:5]])
PY
```

判据：在 IDA 里定位到比较指令，其右操作数等于你算出的哈希，且该值来自 `rol 13` 循环——三点一致才算确认算法；只凭一个魔数相等容易误判为普通常量。

## 6. 固件与裸二进制（SVD-Loader / 基址猜测）

- 裸 `.bin`：先 `binwalk` 找内嵌文件系统/压缩块，再按 CPU 手册选 base（Cortex-M 常见 `0x08000000`）。
- Ghidra 里有 SVD-Loader 插件时，导入 `.svd` 可自动命名外设寄存器（`USART1->DR`），否则手工建结构体。
- `-processor` 手动指定：`ARM:LE:32:Cortex`、`MIPS:BE:32:default`。

```bash
binwalk -e firmware.bin                    # 提取内嵌段
rabin2 -a arm -b 32 -m 0x08000000 -I fw.bin
```

## 7. 大样本与批量策略

| 场景 | 做法 |
|---|---|
| > 50MB 的 PE | 关 "Decompiler Parameter ID" 与 "Aggressive Instruction Finder"，只分析 `.text` 与入口附近 |
| 上百个同族样本 | headless 批量 + 脚本只导「导入表/字符串/函数数/熵」到 CSV，先聚类再挑代表样本精分析 |
| 加密字符串表很规整 | 写脚本一次性 dump 全部，别手工逐个解 |
| 有 PDB 路径残留 | 去公开符号服务器查，能直接拿到函数名 |
| 样本带反编译对抗（花指令） | 先 `Edit → Patch program → Undefine` 清花指令，再用 Ghidra 的 "Disassemble" 重解 |

## 8. IDA ↔ Ghidra 等价操作对照表

| 操作 | IDA | Ghidra |
|---|---|---|
| 反编译当前函数 | `F5` | Decompiler 窗口（默认开） |
| 重命名 | `N` | `L` |
| 改类型 | `Y` | `Ctrl+L` 后编辑 / 右键 Retype |
| 交叉引用 | `X` | 右键 References |
| 字符串窗口 | `Shift+F12` | `Search → For Strings` |
| 立即数搜索 | `Alt+I` / `Alt+B` | `Search → For Scalars` / Memory |
| 函数列表 | `Ctrl+P`（函数窗口） | `Window → Functions` |
| 结构体定义 | `Shift+F1` Local types | Data Type Manager |
| 脚本 | IDAPython (File → Script file) | `Window → Script Manager` |
| 批量/无头 | `idat64 -A -Sscript.py` | `analyzeHeadless` |
| 调用图 | `View → Graphs → Function calls` | `Window → Function Call Graph` |
| 打补丁 | `Edit → Patch program → Assemble` | `Patch Instruction` |
| 相似函数搜索 | BinDiff（Pro） | BSim（`bsim` 命令行 + H2 数据库） |

```bash
# BSim：在大样本集里找相似函数（Ghidra 自带）
support/bsim createdatabase /home/re/bsim_db medium_normidf /home/re/proj
support/analyzeHeadless /home/re/proj p1 -import sample.exe -postScript BSimCreateHashes.java
support/bsim query /home/re/bsim_db medium_normidf "some_function_name" 10
```

判据：BSim 返回的相似度 > 0.7 且函数体指令序列高度重合，才能当作「同源」证据；只看名字相似不算。

## 9. 常见坑

| 坑 | 现象 | 处理 |
|---|---|---|
| 自动分析把数据当代码 | 反编译里出现大量 `db 0x??` 或超长函数 | Undefine 后手工 `C` 重解 |
| 基址猜错 | 所有字符串地址对不上 | 用 `ImageBase` 或 dump 时的实际基址重导入 |
| 忘记关 "Parameter ID" | headless 跑几小时不结束 | 分析选项里禁用 |
| 反编译依赖类型缺失 | 全是 `*(_DWORD *)(a1 + 4)` | 建结构体 + 传播 |
| 混淆器塞了假 switch | 反编译出现 200 个 case 全是同一目标 | 标记为 `jumptable` 后手工改，或直接看汇编 |
| 用字符串交叉引用当唯一线索 | 找错函数 | 必须配合行为（写文件/发网络）确认 |
| Ghidra 版本与脚本 API 不匹配 | `AttributeError: getReferencesFrom` | 记住 Ghidra 11 用 `getReferencesFrom`（Python 版为 `getReferencesFrom` 或 `ReferenceManager`） |
| 手抄伪代码不回写 | 下次重开全丢 | 所有发现立刻 `N`/`L` 命名并存脚本 |

## 10. 结论模板

```markdown
## 静态结论 <sha16>
- 架构/语言/编译器：
- 是否加壳（依据：节名/熵/入口/导入）：
- 关键函数：<地址> <命名> <作用>
- 字符串/配置解密方式：<xor key / AES key 来源 / 需动态>
- 校验点/关键分支：<地址> <条件> <如何绕过（静态结论，不做修改）>
- 未解部分与原因：
```
