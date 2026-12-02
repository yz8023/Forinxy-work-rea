# Crackme 攻关工作表：<题目名>

| 字段 | 值 |
|---|---|
| 题目/样本 | `crackme.exe` |
| SHA256 | |
| 平台 | Windows x86 / x64 / Linux ELF / Android |
| 难度 | 1-5 |
| 目标 | 找到正确序列号 / 通过注册校验 / 写出 keygen |
| 时间盒 | 90 分钟（超时先记录卡点，换思路） |
| 状态 | 进行中 / 已通关 / 已放弃（写原因） |

> 纪律：每改一次字节都要走 `patch_bytes.py --backup`；每拿到一个"正确"提示都要截图并记
> 下注册表/文件残留，避免"假成功"。

---

## 1. 目标与判定

- 成功判据：（例：程序弹出 `Registration successful!` 且重启后仍为已注册）
- 失败判据：（例：`Invalid serial`，或程序静默退出）
- 是否允许打补丁：是 / 否（只写 keygen）
- 交付物：可用序列号 / keygen 源码 / 补丁说明 / 分析笔记

## 2. 初始观察

| 项 | 结果 | 命令/工具 |
|---|---|---|
| 文件类型 | PE32 GUI x86 | `bin_triage.py` |
| 加壳 | 无 / UPX（脱壳方式） | `bin_triage.py`，`upx -d` |
| 编译语言 | MSVC / Delphi / .NET / Go | 节名、导入、字符串 |
| 导入线索 | GetDlgItemTextA、lstrcmpA、MessageBoxA | `bin_triage.py --json` |
| 字符串线索 | "Invalid serial"、"Correct"、"请输入" | `strings -n 5` |
| 反调试 | IsDebuggerPresent / NtQueryInformationProcess | 静态导入 |
| 是否有网络 | 无（纯本地校验） | 导入表 |

**关键字符串地址**

| 字符串 | 地址/引用 | 用途 |
|---|---|---|
| `Invalid serial` | 0x402030 | 失败分支 |
| `Correct!` | 0x402044 | 成功分支 |

## 3. 定位校验逻辑

| 步骤 | 动作 | 结果 |
|---|---|---|
| 1 | 在失败字符串上下断（`bp 0x401500`） | 断在 MessageBox 前 |
| 2 | 回溯调用栈找到判定跳转（`jne 0x4014E0`） | 位于 0x4014C2 |
| 3 | 向上找比较源（`call strlen` + `cmp eax, 0x10`） | 要求长度 16 |
| 4 | 找逐字符比较循环（`xor`/`cmp` + `jnz`） | 0x401450 起 |
| 5 | 追算法：每字符与索引异或后加 0x13 | 可逆 |

**静态辅助**

```bash
objdump -d -M intel crackme.exe > dis.txt
python3 scripts/keygen_branch_analyzer.py --in dis.txt
```

## 4. 断点记录

| # | 地址 | 类型 | 命中时寄存器/内存 | 结论 |
|---|---|---|---|---|
| 1 | 0x4014C2 | 硬件执行 | ZF=1（相等） | 相等才走成功分支 |
| 2 | 0x401450 | 内存读 | AL=输入[i]，DL=期望[i] | 逐字符比较 |
| 3 | 0x4014A0 | API | EAX=strcmp 返回值 | 返回值判定点 |

## 5. 关键分支

```asm
0x4014B0  call strlen
0x4014B5  cmp  eax, 0x10          ; 长度必须 16
0x4014B8  jne  0x4014E0           ; 不等 -> 失败
0x4014BA  xor  ecx, ecx
0x4014BC  loop:
0x4014BC  mov  al, [esi+ecx]      ; 输入
0x4014BF  xor  al, cl
0x4014C1  add  al, 0x13
0x4014C3  cmp  al, [edi+ecx]      ; 与内置表比较
0x4014C6  jne  0x4014E0           ; 不等 -> 失败
0x4014C8  inc  ecx
0x4014CA  cmp  ecx, 0x10
0x4014CD  jl   loop
0x4014CF  ; 成功路径
```

## 6. 方案

### 方案 A：补丁（跳过校验）

| 偏移 | 原字节 | 新字节 | 说明 |
|---|---|---|---|
| 0x4C6 | `75 18`（jne） | `90 90`（nop） | 让比较失败也继续 |

```bash
python3 scripts/patch_bytes.py --file crackme.exe --offset 0x4C6 --orig "75 18" --new "90 90" --backup --dry-run
python3 scripts/patch_bytes.py --file crackme.exe --offset 0x4C6 --orig "75 18" --new "90 90" --backup
```

### 方案 B：keygen（还原算法）

```
对 i in 0..15:
    expected[i] = ((input[i] XOR i) + 0x13) & 0xFF
内置表 table[16] 已知 -> 反解 input[i] = ((table[i] - 0x13) & 0xFF) XOR i
```

| 内置表偏移 | 值 |
|---|---|
| 0x4030 | `.. .. ..` |

**keygen 骨架（Python）**

```python
table = bytes.fromhex("...")  # 从 .rdata 抄出
serial = "".join(chr(((b - 0x13) & 0xFF) ^ i) for i, b in enumerate(table))
print(serial)
```

## 7. 验证记录

| # | 验证内容 | 输入 | 结果 | 证据 |
|---|---|---|---|---|
| 1 | 补丁后启动 | 随意输入 | 弹出 Correct! | 截图 `evidence/01.png` |
| 2 | 重启后仍注册 | 重启 | 仍为已注册 | 截图 `evidence/02.png` |
| 3 | keygen 输出 | 生成序列号 | 通过 | 截图 `evidence/03.png` |
| 4 | 边界：长度 15/17 | 错误长度 | 仍失败（符合预期） | 日志 |

## 8. 卡点与复盘

| 卡点 | 现象 | 尝试过的手段 | 最终解法 |
|---|---|---|---|
| 反调试导致断不下 | 一附加就退出 | 改 PEB.BeingDebugged / ScyllaHide | |
| 算法看不清 | 大量 xor/rol | 动态单步 + 记录每轮 AL | |

**复盘**：这类题最快的路径是「先找字符串 → 交叉引用 → 断在失败分支 → 回溯判定跳转」，
不要一上来就通读 main。

## 9. 附件

- 补丁文件与 `.bak`
- `report.patch.json`（patch_bytes.py 生成，含前后 SHA256）
- keygen 源码
- 断点脚本（x64dbg `.dd64` / gdb `commands`）
