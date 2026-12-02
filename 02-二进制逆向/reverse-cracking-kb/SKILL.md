---
name: reverse-cracking-kb
description: 全量软件破解与恶意软件逆向工程知识库。当任务涉及 PE/ELF/APK 样本分诊、IDA/Ghidra 静态分析、x64dbg/WinDbg/gdb/Frida 动态调试、脱壳与 IAT 重建、反调试反虚拟机对抗、授权校验定位与补丁/keygen
  推导、.NET/Java/Android(il2cpp) 逆向、恶意软件家族识别与配置提取、YARA 规则编写、固件与嵌入式逆向、游戏内存修改与反作弊分析时使用。适配 Eta 的 Android 本机静态分析与远端 x86 分析机双模式。
metadata:
  category: 02-二进制逆向
  sources:
  - Caudi-eta-skill知识库/reverse-cracking-kb/reverse-cracking-kb
  merged: false
  assets: 24
---

# reverse-cracking-kb


<!-- 主来源 | 源: Caudi-eta-skill知识库/reverse-cracking-kb/reverse-cracking-kb -->

## 逆向与破解全量知识库

目标：把「一个未知二进制」在最短时间内变成「可解释的行为 + 可复现的结论 + 可交付的 IOC 或补丁」。
每个主题在 `references/` 有独立正文；本文件负责路由、分析主链与判据门。

### 路由表

| 任务信号 | 读这个 |
|---|---|
| 第一次搭环境、样本怎么放、要不要远端机 | `references/01-lab-and-platform-eta.md` |
| 看不懂文件结构、判断语言/加壳 | `references/02-pe-elf-internals.md` |
| 要静态读懂逻辑 | `references/03-static-ida-ghidra.md` |
| 要动态跟、下断点、看调用栈 | `references/04-dynamic-debugging.md` |
| 壳、OEP、dump、IAT 修复 | `references/05-unpacking-and-iat.md` |
| 样本反调试/反 VM/混淆 | `references/06-anti-analysis-bypass.md` |
| 注册码、试用、激活、keygen | `references/07-cracking-licensing-keygen.md` |
| .NET / Java / APK / il2cpp | `references/08-dotnet-java-android.md` |
| 恶意样本快速定性、提配置 | `references/09-malware-triage-config.md` |
| 要 hook、要 dump 运行时数据 | `references/10-frida-instrumentation.md` |
| 写 YARA、搭自动化流水线 | `references/11-yara-and-triage-pipeline.md` |
| 固件、路由器、IoT、硬件口 | `references/12-firmware-embedded-iot.md` |
| 游戏内存、指针链、反作弊 | `references/13-game-hacking-memory.md` |
| 方法论出处、书单、训练路线 | `references/14-source-digest-reversing.md` |
| 工具链版本、样本来源、Android 能力对照 | `references/15-reference-implementations.md` |

不确定时读 `references/00-index.md`。

### 分析主链

1. **固定证据**：算 SHA256、只读归档、写样本卡（来源、时间、密码压缩）。
2. **分诊**：文件类型、节区与熵、导入表、字符串、签名、是否 .NET/Go/Rust/Delphi。产出「是否加壳 / 什么语言 / 下一步走静态还是动态」三结论。
3. **静态**：IDA 或 Ghidra 建立函数地图，标记入口、导出、TLS 回调、字符串引用、可疑 API 簇。
4. **动态**：与静态互相印证。断点优先下在「字符串引用点」和「网络/文件 API」上，而不是入口。
5. **脱壳/解混淆**（若有）：定位 OEP → dump → 修 IAT → 回 IDA 复检导入与字符串完整性。
6. **目标达成**：三种终点之一——行为与配置说明（恶意样本）、补丁或 keygen（授权校验）、漏洞与影响（固件/客户端）。
7. **产出**：`assets/templates/analysis-report.md`，IOC 用 `scripts/yara_from_iocs.py` 转成检测规则，行为链写进报告。

### 硬性判据（没有判据就不算完成）

- **脱壳成功**：dump 后 IDA 能自动识别导入表且字符串可读；OEP 处代码与入口前后逻辑连贯。
- **找对校验点**：改该点后行为按预期反转（失败→成功），且不影响其它功能路径。
- **家族判定**：至少两个独立证据（配置结构 + 网络特征 / 编译器指纹 + 加密常量）。
- **补丁生效**：补丁文件 SHA256 变化可追溯，原字节与新字节记录在案，回滚可用 .bak。
- **配置提取**：字段可解释（C2、密钥、上线间隔），并能用第二样本复现同结构。

### 平台现实（Eta/Android）

- 本机强项：ARM64 ELF、APK/DEX/so、Frida 动态、radare2、binwalk、python 分析脚本。
- 本机弱项：x86 样本的动态调试。走 `01` 的远端分析机（FLARE-VM + SSH/MCP），或用 Unicorn 做局部模拟执行代替。
- 大文件（>200MB）先 `binwalk`/`rabin2 -zz` 抽特征，不要整文件读进上下文。
- 所有产物写 `workspace/re/`，路径与哈希一一对应，避免同名覆盖。

### 与 Agent 工具的配合

- `terminal`：radare2/binwalk/apktool/jadx/python 脚本；长任务 `terminal_job`。
- `terminal_daemon`：frida-server 端口转发、HTTP 样本分发服务。
- `read_file`：只读文本产物（反汇编 dump、日志），大文件用 `grep_files` 定位关键行。
- `scripts/bin_triage.py`：十秒出 PE/ELF 结构摘要。
- `scripts/patch_bytes.py`：带校验与备份的二进制补丁。
- `scripts/yara_from_iocs.py`：IOC → YARA 骨架（配置提取出的 C2/字符串直接转规则）。
- `scripts/keygen_branch_analyzer.py`：从反汇编文本里挑出候选校验分支。

配套模板（用时直接复制改）：

- `assets/templates/analysis-report.md`：样本分析报告（样本信息/静态/动态/行为/IOC/家族判定）。
- `assets/templates/crackme-worksheet.md`：破解攻关表（观察→断点→关键分支→补丁或 keygen→验证）。
- `assets/yara/malware_family_template.yar`：家族规则模板，接 `scripts/yara_from_iocs.py` 的产物。
- `assets/ghidra/deobf_script_template.py`：Ghidra/Jython 批处理骨架，遍历函数、重命名、导出解密字符串。

### 常见失败模式

- 一上来就动态跑陌生样本 → 环境被检测或污染；解法：先静态定性，再决定是否动态。
- 在入口断点单步到崩溃 → 浪费时间；解法：字符串/API 交叉引用定点断。
- dump 下来不修 IAT 就说「脱壳失败」→ 其实是修复没做；解法：`05` 的手工修复流程。
- YARA 规则写得过宽 → 全网误报；解法：`11` 的短字符串与正则陷阱清单。
- 破解只改一个跳转就交付 → 隐藏校验点未过；解法：`07` 的「多点校验排查表」。
