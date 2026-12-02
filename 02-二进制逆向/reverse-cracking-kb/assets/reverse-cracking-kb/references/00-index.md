# 00 · 逆向与破解知识库总索引

本文件解决：**拿到一个未知文件后，30 秒内决定「读哪个文件、先做什么」。**

## 一、地图

```
references/
├── 00-index.md                     本文件
├── 01-lab-and-platform-eta.md      环境、隔离、工具安装、远端分析机
├── 02-pe-elf-internals.md          PE/ELF/Mach-O 结构、RVA、导入导出
├── 03-static-ida-ghidra.md         IDA/Ghidra 工作流与反编译质量
├── 04-dynamic-debugging.md         x64dbg/WinDbg/gdb/lldb 与调试事件
├── 05-unpacking-and-iat.md         壳识别、OEP、dump、IAT 重建
├── 06-anti-analysis-bypass.md      反调试/反VM/反沙箱/混淆与绕过
├── 07-cracking-licensing-keygen.md 授权模型、校验点定位、补丁、keygen
├── 08-dotnet-java-android.md       .NET/Java/APK/il2cpp
├── 09-malware-triage-config.md     三分钟分诊、家族判定、配置提取、IOC
├── 10-frida-instrumentation.md     Frida 部署与脚本
├── 11-yara-and-triage-pipeline.md  YARA 工程与自动化流水线
├── 12-firmware-embedded-iot.md     固件解包、UART/JTAG、签名绕过
├── 13-game-hacking-memory.md       内存扫描、指针链、注入、反作弊面
├── 14-source-digest-reversing.md   四频道 + 四专著纪要、12 周路线
└── 15-reference-implementations.md 工具链、样本来源、Android 能力矩阵（URL 已核验）
```

```
scripts/
├── bin_triage.py                 PE/ELF 结构 + 熵 + 可疑导入 + 壳特征
├── patch_bytes.py                带校验/备份的二进制补丁
├── yara_from_iocs.py             IOC → YARA 骨架
└── keygen_branch_analyzer.py     反汇编文本 → 候选校验分支
assets/
├── templates/analysis-report.md  样本分析报告
├── templates/crackme-worksheet.md crackme 攻关表
├── yara/malware_family_template.yar
└── ghidra/deobf_script_template.py
```

## 二、决策树

```
未知文件进来
├── file/哈希先定性
│   ├── PE (.exe/.dll)  → 02 → 03（静态） → 09（若恶意）
│   ├── ELF (.so/无后缀) → 02 → 03；ARM64 可直接本机动态
│   ├── APK/DEX          → 08（apktool/jadx） → 10（Frida）
│   ├── .NET (CLR 头)    → 08（dnSpy/de4dot）
│   ├── 固件/镜像        → 12（binwalk）
│   └── 文档/脚本        → 09（宏、VBS、JS 解码）
├── 节区熵 > 7.2 或 IAT 只有 LoadLibrary/GetProcAddress → 05（脱壳）
├── 一跑就退出、检测调试器 → 06（反分析对抗）
├── 有注册/试用界面      → 07（校验点定位）
└── 要批量识别家族        → 11（YARA + 流水线）
```

## 三、三种任务的终点定义

| 任务类型 | 完成判据 | 交付物 |
|---|---|---|
| 恶意样本分析 | 家族判定 + 行为链 + 配置字段 + IOC | 分析报告 + YARA + IOC 清单 |
| 授权与破解研究 | 定位全部校验点，补丁或 keygen 可复现 | 补丁记录（偏移/原字节/新字节/SHA256）+ 推导过程 |
| 客户端/固件漏洞 | 弱点可复现且有影响说明 | 复现步骤 + 影响面 + 修复建议 |

## 四、知识来源

**频道（方法层）**

| 频道 | 强项 | 落地文件 |
|---|---|---|
| OALabs | IDA Free 逐步分析、x64dbg 脱壳（Gootkit/Emotet/REvil/TrickBot）、YARA 四讲、Unicorn 模拟、PEB 遍历、Themida 不脱壳 | 03、05、06、09、11 |
| hasherezade | PE-sieve/HollowsHunter、libPeConv、tiny_tracer、进程镂空与 doppelganging 检测、Petya 密钥恢复 | 05、09 |
| stacksmashing | Ghidra 固件逆向、WannaCry 三段、Game Boy/Game & Watch、BitLocker、Curveball、IoT 后门 | 12、03 |
| Guided Hacking | Cheat Engine 体系、指针扫描、代码注入、DLL 注入、反作弊对抗、il2cpp、内核驱动入门 | 13、02、04 |

**专著（结构层，z-lib.tv 可检索）**

| 书 | 版本信息 | 用于 |
|---|---|---|
| Practical Malware Analysis | No Starch, 2012（Sikorski & Honig） | 09 的分诊与实验方法论、02 的 PE 基础 |
| Practical Reverse Engineering | Wiley, 2014（Dang/Gazet/Bachaalany/Josse） | 02 的内核与 x64 细节、06 的混淆 |
| The IDA Pro Book, 2e | No Starch, 2011（Chris Eagle） | 03 的 IDA 深度用法 |
| Practical Binary Analysis | No Starch, 2018（Dennis Andriesse） | 02 的 ELF/插桩、11 的流水线 |

## 五、Eta 运行时约定

- 样本区：`workspace/re/samples/<sha8>/`（`<sha8>` = SHA256 前 8 位），原始样本只读，产物放 `work/`。
- 每次分析先跑 `python3 scripts/bin_triage.py <sample> --json > triage.json`，把结论写进样本卡。
- x86 动态必须走远端：`ssh analyst@lab 'x64dbg ...'` 或通过 MCP 暴露的远端工具；本机只做静态与 ARM 动态。
- Frida 端口转发示例：`adb forward tcp:27042 tcp:27042`（USB）或 `terminal_daemon` 起 `frida-server -l 0.0.0.0:27042`。
- 任何补丁操作前先 `cp sample sample.bak`，`patch_bytes.py` 默认也会备份。
