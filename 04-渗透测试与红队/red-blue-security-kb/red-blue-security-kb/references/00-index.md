# 00 · 红蓝队知识库总索引与决策树

本文件解决一件事：**在 30 秒内决定读哪个文件、按什么顺序做。**
所有正文文件在同一目录，命名即主题；本文件是目录与决策逻辑。

## 一、知识库地图

```
references/
├── 00-index.md                  本文件：索引、决策树、阅读顺序
├── 01-scope-rules-of-engagement.md   授权、边界、时间盒、数据处置
├── 02-recon-attack-surface.md        侦察与攻击面测绘（含搜索引擎 dork）
├── 03-webapp-exploitation.md         Web/API 利用主线
├── 04-infra-edge-ad.md               中间件、边界设备、数据面未授权
├── 05-ad-attack-paths.md             AD 全链：枚举→提权→横向→域控
├── 06-cloud-k8s-container.md         云 IAM、对象存储、K8s、容器逃逸、CI/CD
├── 07-c2-postex-tradecraft.md        C2 信道、注入、规避、持久化、外带
├── 08-detection-engineering.md       数据源、Sigma/KQL/SPL、验证、调优
├── 09-threat-hunting-ir.md           狩猎循环、主机/内存/容器取证、时间线
├── 10-purple-team-metrics.md         演练设计、度量、三层汇报
├── 11-tool-matrix-android-eta.md     工具三档矩阵、Termux/proot/远端安装
├── 12-source-digest-security.md      四频道 + 四专著方法论纪要、12 周路线
├── 13-mitre-mapping-playbook.md      ATT&CK 战术/技术清单与映射 SOP
└── 14-reference-implementations.md   工具仓库、规则库、Navigator layer 样例（URL 已核验）
```

配套：

```
scripts/
├── recon_normalize.py      nmap/httpx/nuclei → 统一 CSV
├── ioc_extract.py          文本 → IOC（JSON/CSV）
├── mitre_coverage.py       findings → 覆盖率 + Navigator layer
└── report_scaffold.py      生成报告目录与骨架
assets/
├── templates/engagement-report.md     全量报告模板
├── templates/finding-record.md        单条发现模板
├── templates/purple-exercise-plan.md  紫队演练计划
├── rules/sigma-template.yml           Sigma 模板 + LSASS 规则
└── checklists/engagement-checklist.md 授前 20 项检查
```

## 二、决策树（按当前手上有什么）

```
手上有域名/公司名？
├── 只有名字 → 02（被动侦察 + dork + 人员 OSINT）
├── 有域名  → 02（子域/端口/指纹） → 04（暴露的中间件与边界设备）
└── 有 IP 段 → 02（端口扫描与指纹） → 04/03

手上有 Web 应用？
├── 有登录框 → 03（认证与会话） → 03（访问控制/IDOR）
├── 有上传/富文本 → 03（上传、XSS、SSTI）
├── 有 API/JSON → 03（API 专项、mass assignment、GraphQL）
└── 有错误页/版本号 → 04（按产品取 PoC）

手上有域账号或内网立足点？
├── 无凭据 → 05（投毒/强制认证/relay）
├── 有普通账号 → 05（枚举 + Kerberoast/AS-REP + ACL 滥用）
├── 有本地管理员 → 05（横向 + DCSync 前置）
└── 目标是云 → 06（元数据/IAM/存储/K8s）

出了事件 / 要做蓝队？
├── 要狩猎 → 09（假设驱动 + 数据源）
├── 要检测规则 → 08（Sigma → 平台查询）
├── 要演练 → 10（设计 + 度量）
└── 要汇报 → 10（三层叙事）+ 13（ATT&CK 映射）
```

## 三、推荐阅读顺序（新人 5 天成型）

| 天 | 读 | 练 |
|---|---|---|
| D1 | 01 → 02 | 对一个自有域名做完整侦察，产出攻击面 CSV |
| D2 | 03 | 在 DVWA/juice-shop/靶场打 10 个 Web 漏洞，每条写判据 |
| D3 | 04 → 05 | 搭 AD 实验域（1 DC + 1 WS），跑通 BloodHound → Kerberoast → PtH |
| D4 | 06 → 07 | 起一个 K8s（kind/minikube），走一遍 token 枚举与逃逸判定；起 Sliver 做回连 |
| D5 | 08 → 09 → 10 | 把 D2-D4 的动作各写一条检测规则，跑 Atomic Red Team 验证 |

## 四、知识来源与可信度标注

本库正文的**操作步骤**以公开技术文档、工具官方用法、以及下列持续研读的来源为骨架；凡是「厂商行为差异」或「版本相关性」的结论，正文里都标了适用条件。

**频道（方法论层）**

| 频道 | 强项 | 对应本库文件 |
|---|---|---|
| NetworkChuck | 网络与 homelab 基础、Kali 入门、OSINT 工具（Sherlock/PhoneInfoga）、hashcat、WiFi 分层、反向 shell | 02、07、11 |
| John Hammond | 恶意软件分析（Gootloader/Snip3/Remcos/KOVTER/VBScript 解码）、钓鱼与暗网、CTF | 03、09 |
| The Cyber Mentor | 12-15 小时完整渗透课、AD 攻防、缓冲区溢出、OSINT 全课、PowerShell 狩猎、DFIR、基线化 | 03、05、08、09 |
| LiveOverflow | bin 0x00-0x0E 二进制系列、CTF 方法论、真实漏洞研究（webp/Zenbleed/Pwn2Own）、LLM 攻防 | 03、08、13 |

**专著（结构层，均在 z-lib.tv 可检索到）**

| 书 | 版本信息 | 用于本库的章节骨架 |
|---|---|---|
| The Web Application Hacker's Handbook | Wiley, 2nd ed, 2011（Stuttard & Pinto） | 03 的漏洞分类与利用流程 |
| Red Team Development and Operations: A Practical Guide | Joe Vest & James Tubberville, 2020 | 01 的 RoE、10 的演练与汇报 |
| The Hacker Playbook 3 | Peter Kim, 2018 | 02 的实战侦察节奏、07 的 OPSEC |
| Blue Team Handbook: Incident Response Edition | Don Murdoch, CreateSpace, 2014 | 09 的应急流程与速查表 |

> 注：z-lib.tv 上存在同名仿制书（例如 2025 年署名 Tomasz Barrett 的 "PRACTICAL MALWARE ANALYSIS"），采购与引用时以出版社与作者为准，不要以标题匹配。

## 五、与 Eta 运行时的约定

- 产物目录：`workspace/engagements/<client>-<yyyymmdd>/`，内含 `recon/`、`evidence/`、`findings/`、`report/`。
- 证据命名：`<host>_<port>_<action>_<hhmmss>.txt|png`，正文首行写命令行。
- 长任务（nuclei 全量、ffuf 大字典）走 `terminal_job`，日志重定向到 `recon/raw/`。
- 需要图形界面的工具（Burp、IDA、x64dbg）不在本机跑，按 `11` 走远端。
