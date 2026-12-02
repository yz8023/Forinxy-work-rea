# 13 ATT&CK 映射手册（Mapping Playbook）

用途：把「一条告警/一次发现」稳定映射成 ATT&CK technique，并产出可直接导入 Navigator 的 layer JSON 与报告段落。

## 1. 十四个战术总表

| # | 战术 ID | 战术名 | 攻击者在这一步要达成什么 | 本手册条目数 |
|---|---|---|---|---|
| 1 | TA0043 | Reconnaissance | 摸清目标暴露面与人员 | 5 |
| 2 | TA0042 | Resource Development | 准备基础设施与工具 | 4 |
| 3 | TA0001 | Initial Access | 拿到第一个立足点 | 7 |
| 4 | TA0002 | Execution | 让代码跑起来 | 7 |
| 5 | TA0003 | Persistence | 重启后仍在 | 6 |
| 6 | TA0004 | Privilege Escalation | 拿到更高权限 | 5 |
| 7 | TA0005 | Defense Evasion | 不被看见 / 不被拦 | 7 |
| 8 | TA0006 | Credential Access | 拿凭据 | 7 |
| 9 | TA0007 | Discovery | 摸清内网 | 5 |
| 10 | TA0008 | Lateral Movement | 换一台机器 | 7 |
| 11 | TA0009 | Collection | 把目标数据集中 | 5 |
| 12 | TA0011 | Command and Control | 建通道 | 6 |
| 13 | TA0010 | Exfiltration | 把数据带出去 | 5 |
| 14 | TA0040 | Impact | 造成业务影响 | 6 |

总计 82 条常用 technique，覆盖红队实操与蓝队告警的绝大部分场景。

## 2. 按战术的 technique 与判据

判据写法约定：「看到什么」＋「在哪看」＋「阈值/组合条件」，三者齐全才算可判定。

### 2.1 TA0043 Reconnaissance（侦察）

| Technique | 名称 | 一句话判据 |
|---|---|---|
| T1595 | Active Scanning | 短时间内单源对多端口/多路径高频请求，WAF 或边界日志出现扫描指纹 |
| T1592 | Gather Victim Host Information | 探测指纹的请求（版本号、中间件报错、`/.git/config`）来自同一 ASN |
| T1589 | Gather Victim Identity Information | 邮箱/工号被批量枚举（HR 页面、GitHub 提交者、泄露库查询） |
| T1598 | Phishing for Information | 冒充 IT/HR 索要凭据或 MFA 码的邮件/电话，收件人跨部门 |
| T1596 | Search Open Technical Databases | 通过 Shodan/FOFA 类平台检索目标资产，表现为平台侧 API 调用而非目标日志 |

### 2.2 TA0042 Resource Development（资源开发）

| Technique | 名称 | 一句话判据 |
|---|---|---|
| T1583 | Acquire Infrastructure | 新注册域名（<30 天）解析到云主机，证书为短期免费证书 |
| T1587 | Develop Capabilities | 出现自研 loader/加密器（无公开家族特征、字符串极简） |
| T1585 | Establish Accounts | 新建的邮箱/云账号仅用于投递，注册信息与目标行业相关 |
| T1608 | Stage Capabilities | 载荷托管在对象存储/CDN，URL 路径随机且上线时间极短 |

### 2.3 TA0001 Initial Access（初始访问）

| Technique | 名称 | 一句话判据 |
|---|---|---|
| T1566.001 | Phishing: Spearphishing Attachment | 邮件带附件（zip/iso/lnk/doc），收件人打开后产生子进程 |
| T1566.002 | Phishing: Spearphishing Link | 邮件带链接，点击后浏览器下载可执行文件或跳转到仿冒登录页 |
| T1190 | Exploit Public-Facing Application | 对外 Web 出现异常请求体（OGNL/模板/上传），随后产生 `cmd`/`sh` 子进程 |
| T1133 | External Remote Services | VPN/RDP/Citrix 出现异地成功登录，且非常用设备 |
| T1078 | Valid Accounts | 使用合法凭据但行为异常（新 UA、新时段、一次性大量访问） |
| T1195.002 | Compromise Software Supply Chain | 依赖包/构建产物被替换，哈希与官方不一致 |
| T1091 | Replication Through Removable Media | U 盘接入后自动执行，`USBSTOR` 与进程创建时间吻合 |

### 2.4 TA0002 Execution（执行）

| Technique | 名称 | 一句话判据 |
|---|---|---|
| T1059.001 | PowerShell | 4688/4104 出现 `-enc`、`IEX`、`DownloadString`、`FromBase64String` |
| T1059.003 | Windows Command Shell | `cmd.exe /c` 后接 `certutil`、`bitsadmin`、`curl` 下载 |
| T1059.004 | Unix Shell | Web 进程派生 `sh -c`，且父进程为 www-data/nginx |
| T1059.005 | Visual Basic | `wscript`/`cscript` 执行 `.vbs`，脚本内含 `Chr()` 拼接与 `Execute` |
| T1204.002 | User Execution: Malicious File | Office/PDF 打开后派生 `mshta`/`rundll32`/`powershell` |
| T1047 | WMI | 出现 `wmic process call create` 或 WMI 事件订阅被创建 |
| T1053.005 | Scheduled Task | 4698/任务文件新增，触发器为登录或每分钟，动作指向临时目录 |

### 2.5 TA0003 Persistence（持久化）

| Technique | 名称 | 一句话判据 |
|---|---|---|
| T1547.001 | Registry Run Keys / Startup Folder | `Run`/`RunOnce` 出现指向 `%AppData%`、`%Temp%` 的项 |
| T1543.003 | Windows Service | 7045 新增服务，`ImagePath` 在用户可写目录且未签名 |
| T1136.001 | Create Local Account | 4720 新增本地账号，随后加入 Administrators |
| T1505.003 | Web Shell | Web 目录出现小体积 `.php/.jsp/.aspx`，内容含 `eval`/`Runtime.exec` |
| T1546.003 | WMI Event Subscription | `__EventFilter`/`CommandLineEventConsumer` 被新建（永久订阅） |
| T1098 | Account Manipulation | 账号被加入高权组、添加 SSP、或新增证书凭据 |

### 2.6 TA0004 Privilege Escalation（提权）

| Technique | 名称 | 一句话判据 |
|---|---|---|
| T1068 | Exploitation for Privilege Escalation | 本地漏洞利用（内核/驱动）后同一会话出现 SYSTEM/root |
| T1548.002 | Bypass User Account Control | `fodhelper`/`eventvwr`/`computerdefaults` 被异常调用后起高权进程 |
| T1134.001 | Access Token Manipulation | 进程令牌被复制/窃取（`SeDebugPrivilege` 启用，跨会话句柄） |
| T1574.002 | DLL Side-Loading | 合法签名程序从同目录加载同名恶意 DLL |
| T1055 | Process Injection | 目标进程内存出现 RWX 段且含 MZ 头，磁盘无对应文件 |

### 2.7 TA0005 Defense Evasion（防御规避）

| Technique | 名称 | 一句话判据 |
|---|---|---|
| T1562.001 | Disable or Modify Tools | AV/EDR 服务被 `sc stop`、驱动被卸载、排除项被添加 |
| T1070.001 | Clear Windows Event Logs | 1102 出现，或 Security 日志出现空档 |
| T1070.004 | File Deletion | 落地文件在 60 秒内被删（USN 中 Create→Delete 间隔极短） |
| T1027 | Obfuscated Files or Information | 载荷 base64/压缩/加壳，字符串熵高且无可读 API 名 |
| T1218.011 | Rundll32 | `rundll32` 加载非系统目录 DLL 或执行 `javascript:` |
| T1218.005 | Mshta | `mshta` 打开远程 `.hta`/`http://` 地址 |
| T1112 | Modify Registry | 关键键值被改（Defender 策略、`LSA` 配置、文件关联） |

### 2.8 TA0006 Credential Access（凭据访问）

| Technique | 名称 | 一句话判据 |
|---|---|---|
| T1003.001 | LSASS Memory | 非系统进程打开 `lsass.exe`（`PROCESS_VM_READ`），或出现 `procdump -ma lsass` |
| T1003.002 | Security Account Manager | `reg save HKLM\SAM` 或卷影复制被用于取 SAM |
| T1003.003 | NTDS | `ntdsutil`/`vssadmin` 取 `ntds.dit`，DC 上出现大文件外带 |
| T1558.003 | Kerberoasting | 4769 大量请求 RC4 加密的 SPN 票据（`0x17`） |
| T1558.004 | AS-REP Roasting | 4768 对未开启预认证账号请求，返回可离线破解的 AS-REP |
| T1110.003 | Password Spraying | 同一密码对多账号低频尝试（避开锁定阈值） |
| T1552.001 | Credentials In Files | 脚本/配置文件/`.git` 中出现明文口令或连接串 |

### 2.9 TA0007 Discovery（发现）

| Technique | 名称 | 一句话判据 |
|---|---|---|
| T1087.002 | Domain Account | `net user /domain`、`Get-ADUser` 批量查询，短时高频 |
| T1018 | Remote System Discovery | `net view`、`ping` 扫段、ARP 表批量读取 |
| T1046 | Network Service Scanning | 单主机对内网多目标多端口发起连接（nmap/masscan 特征） |
| T1083 | File and Directory Discovery | 大量 `dir`/`find` 遍历，命中敏感目录名（`backup`、`财务`） |
| T1069.002 | Domain Groups | 查询域组与成员（`net group "Domain Admins" /domain`） |

### 2.10 TA0008 Lateral Movement（横向移动）

| Technique | 名称 | 一句话判据 |
|---|---|---|
| T1021.001 | Remote Desktop Protocol | 4624 LogonType 10，来源为内网工作站而非跳板 |
| T1021.002 | SMB/Windows Admin Shares | 5140/5145 访问 `ADMIN$`/`C$`，随后 7045 或 4697 出现 |
| T1021.003 | Distributed Component Object Model | `MMC20.Application`/`ShellBrowserWindow` 被远程实例化 |
| T1021.006 | Windows Remote Management | WinRM 登录（5985/5986）后出现 `wsmprovhost` 子进程 |
| T1550.002 | Pass the Hash | 4624 LogonType 3 + `NTLM` 认证 + 无 4648，来源为内网主机 |
| T1550.003 | Pass the Ticket | 4768/4769 异常票据使用，`krbtgt` 票据被注入到非本人会话 |
| T1080 | Taint Shared Content | 共享目录文件被批量替换为带宏/带链接版本 |

### 2.11 TA0009 Collection（收集）

| Technique | 名称 | 一句话判据 |
|---|---|---|
| T1005 | Data from Local System | 进程批量读取文档目录，或 `rar/7z` 打包用户资料 |
| T1039 | Data from Network Shared Drive | 对文件服务器共享做递归列举与复制 |
| T1114.002 | Remote Email Collection | 邮箱被批量导出（`New-MailboxExportRequest`）或 IMAP 同步异常 |
| T1074.001 | Local Data Staging | 临时目录出现集中归档（`%Temp%\*.zip`、`/tmp/*.tar.gz`） |
| T1560.001 | Archive via Utility | `rar a -hp`、`7z a -p` 带密码打包，通常紧接外传 |

### 2.12 TA0011 Command and Control（命令与控制）

| Technique | 名称 | 一句话判据 |
|---|---|---|
| T1071.001 | Web Protocols | HTTP/S 心跳固定间隔、固定 UA、URI 随机但长度恒定 |
| T1071.004 | DNS | 高频 TXT/NULL 查询、超长子域、随机标签的 DNS 隧道 |
| T1105 | Ingress Tool Transfer | 从外部拉取工具（`certutil -urlcache`、`wget`、`curl -o`） |
| T1572 | Protocol Tunneling | SSH/DNS/ICMP 隧道，表现为长连接 + 大流量非对应端口 |
| T1573.002 | Encrypted Channel: Asymmetric | 自签证书/固定 JA3 的 TLS 回连，SNI 与业务不符 |
| T1090.003 | Multi-hop Proxy | 流量经多层代理/Tor 出口，源 IP 与地理分布矛盾 |

### 2.13 TA0010 Exfiltration（外传）

| Technique | 名称 | 一句话判据 |
|---|---|---|
| T1041 | Exfiltration Over C2 Channel | C2 会话内出现大出向流量（出/入比 > 10:1） |
| T1048.003 | Exfiltration Over Alternative Protocol | 用 FTP/DNS/ICMP 等非业务协议外传 |
| T1567.002 | Exfiltration to Cloud Storage | 上传到个人网盘/对象存储（MEGA、rclone 特征 UA） |
| T1029 | Scheduled Transfer | 固定时段（凌晨）规律外传，周期性明显 |
| T1052.001 | Exfiltration over USB | 大容量 USB 接入后出现批量复制（配合 T1091） |

### 2.14 TA0040 Impact（影响）

| Technique | 名称 | 一句话判据 |
|---|---|---|
| T1486 | Data Encrypted for Impact | 文件扩展名批量变更 + 勒索信落地 |
| T1490 | Inhibit System Recovery | `vssadmin delete shadows`、`wbadmin delete catalog` |
| T1489 | Service Stop | 数据库/备份/杀软服务被批量停止（与加密前后脚） |
| T1485 | Data Destruction | 文件被覆写或分区表被破坏，无恢复意图 |
| T1491.002 | External Defacement | 对外站点首页被替换，时间集中在数分钟内 |
| T1657 | Financial Theft | 业务系统资金/订单被篡改，伴随审批流被绕过 |

## 3. 四步映射法

### 第一步：抽事实（Fact）

只写可观测事实，不写推断。模板：

```
时间 2026-11-03T02:11:00Z | 主机 WKS-0231 | 用户 CORP\zhang
事件：winword.exe(PID 4412) 派生 powershell.exe，命令行含 -enc 与 FromBase64String
证据：4688 事件 + EDR 进程树 + 4104 脚本块
```

### 第二步：定目标（Objective）

问一句「攻击者做这件事想得到什么」，答案决定战术：想执行代码→Execution；想消失→Defense Evasion；想换机器→Lateral Movement。战术错了，technique 一定错。

### 第三步：选 technique（Sub-technique 优先）

- 有子技术就用子技术（`T1059.001` 而不是 `T1059`），子技术表达能力更强。
- 一条事实通常对应 1 个主 technique + 0-2 个辅助（如「PowerShell 下载执行」= T1059.001 + T1105）。
- 只写能落到证据上的，不要为了「覆盖好看」多加。

### 第四步：写判据并回填（Verify）

每条映射必须回答：判据是什么、日志在哪、谁验证过。填表：

| 字段 | 示例 |
|---|---|
| technique | T1059.001 |
| tactic | TA0002 |
| 事实 | winword 派生 powershell -enc |
| 判据 | 4104 含 `FromBase64String` 且父进程为 Office |
| 数据源 | 4688/4104 + EDR |
| 置信度 | 高 / 中 / 低 |
| 验证人 | 分析师 + 日期 |

判据：映射完成后能用「如果日志里出现 X，就应告警」这句话反推规则，否则该映射不成立。

### 3.1 映射速查（从告警到 technique）

| 告警原文特征 | 首选 technique | 辅助 |
|---|---|---|
| `powershell -nop -w hidden -enc` | T1059.001 | T1027、T1105 |
| `rundll32` 加载 `%AppData%` 下 DLL | T1218.011 | T1574.002 |
| `lsass.exe` 被非系统进程读取 | T1003.001 | T1055 |
| 4769 RC4 票据批量请求 | T1558.003 | T1087.002 |
| 5140 访问 `ADMIN$` 后 7045 | T1021.002 | T1543.003 |
| 域名超长随机子域高频查询 | T1071.004 | T1048.003 |
| `vssadmin delete shadows /all` | T1490 | T1486 |
| 新增收信规则 + 异地登录 | T1114.002 | T1078 |

## 4. ATT&CK Navigator layer JSON

### 4.1 结构说明

| 字段 | 必填 | 作用 |
|---|---|---|
| `name` | 是 | layer 名称，建议 `PT-2026Q4-覆盖` |
| `versions.attack` | 是 | ATT&CK 版本，如 `15` |
| `domain` | 是 | `enterprise-attack` |
| `description` | 否 | 数据来源与统计口径 |
| `techniques[].techniqueID` | 是 | `T1059.001` |
| `techniques[].tactic` | 否 | 跨战术技术需显式指定 |
| `techniques[].score` | 否 | 0-100，用于热力 |
| `techniques[].color` | 否 | 十六进制色，覆盖 score 的默认配色 |
| `techniques[].comment` | 否 | 判据与证据摘要 |
| `techniques[].enabled` | 否 | false 表示该格置灰 |
| `gradient` / `legendItems` | 否 | 自定义渐变与图例 |

### 4.2 可直接导入的示例

```json
{
  "name": "PT-2026Q4-检测覆盖",
  "versions": { "attack": "15", "navigator": "4.9.1", "layer": "4.5" },
  "domain": "enterprise-attack",
  "description": "2026Q4 紫队演练覆盖：绿=已验证检测，黄=有日志无规则，红=无遥测",
  "techniques": [
    { "techniqueID": "T1059.001", "score": 90, "color": "#2e7d32",
      "comment": "4104 规则命中率 95%，误报 3 条/周", "enabled": true },
    { "techniqueID": "T1003.001", "score": 40, "color": "#f9a825",
      "comment": "有 Sysmon 10 事件但无规则", "enabled": true },
    { "techniqueID": "T1071.004", "score": 0, "color": "#c62828",
      "comment": "DNS 日志未采集，遥测缺口", "enabled": true },
    { "techniqueID": "T1550.002", "score": 70, "color": "#2e7d32",
      "comment": "4624 Type3 + NTLM 组合规则已上线", "enabled": true }
  ],
  "gradient": { "colors": ["#c62828", "#f9a825", "#2e7d32"], "minValue": 0, "maxValue": 100 },
  "legendItems": [
    { "label": "无遥测", "color": "#c62828" },
    { "label": "有日志无规则", "color": "#f9a825" },
    { "label": "已验证检测", "color": "#2e7d32" }
  ],
  "sorting": 3,
  "hideDisabled": false
}
```

### 4.3 生成与校验

```bash
# 用 python 从度量表生成 layer（字段与 10 号文件的 purple_exercise 表对齐）
python3 - <<'PY'
import json, csv
rows = list(csv.DictReader(open("purple.csv")))
color = {"A": "#2e7d32", "B": "#f9a825", "C": "#c62828"}
techs = [{"techniqueID": r["technique_id"], "score": {"A":90,"B":50,"C":0}[r["gap_class"]],
          "color": color[r["gap_class"]], "comment": f'{r["gap_class"]} / {r["asset"]}',
          "enabled": True} for r in rows]
layer = {"name":"PT-2026Q4-检测覆盖","versions":{"attack":"15","navigator":"4.9.1","layer":"4.5"},
         "domain":"enterprise-attack","techniques":techs}
json.dump(layer, open("layer.json","w"), ensure_ascii=False, indent=2)
PY
python3 -c "import json;d=json.load(open('layer.json'));print(len(d['techniques']),'techniques ok')"
```

判据：layer 里每个 `techniqueID` 都能在官方 STIX 数据中查到，且 `color` 为 6 位十六进制；导入 Navigator 后无「unknown technique」提示。

## 5. 报告里的映射段落怎么写

模板（三句 + 一张表）：

> 攻击者于 02:11 通过钓鱼附件获得执行（T1566.001、T1204.002），使用编码 PowerShell 下载载荷（T1059.001、T1105），随后读取 LSASS 内存获取凭据（T1003.001），并以 SMB 管理共享横向至文件服务器（T1021.002、T1550.002）。整条链在 41 分钟内完成，检测侧仅在 T1059.001 处产生告警（覆盖率 2/7）。

| technique | 战术 | 证据 | 是否检出 | 缺口类型 |
|---|---|---|---|---|
| T1566.001 | Initial Access | 邮件网关记录 | 否 | C 无遥测 |
| T1204.002 | Execution | 4688 | 否 | B 有日志无规则 |
| T1059.001 | Execution | 4104 | 是（MTTD 3min） | A |
| T1003.001 | Credential Access | Sysmon 10 | 否 | B |
| T1021.002 | Lateral Movement | 5140/5145 | 是（MTTD 35min） | A |

写作要求：
1. 每条给 ID + 名称，不只给 ID（给管理层看时必须有名字）。
2. 「是否检出」列必须与 10 号文件的 `gap_class` 一致，不许两套口径。
3. 段落最后一句给结论：`覆盖率 2/7，关键缺口在凭据访问与外传阶段`。

## 6. 映射常见错误

| 错误 | 表现 | 纠正 |
|---|---|---|
| 战术与技术语义错配 | 把「PowerShell 下载」放在 Persistence | 先问「达成什么目标」，下载属于 Execution + Ingress Tool Transfer |
| 把工具当技术 | 写「T1566 Cobalt Strike」 | 工具不是 technique；CS 只是载体 |
| 只写父技术 | 一律 `T1059` | 有子技术就用子技术，否则度量粒度丢失 |
| 过度映射 | 一条告警挂 6 个 technique | 主 + 辅助 ≤ 3 个，多了说明没想清 |
| 用 technique 描述影响 | 把「数据泄露」写成 T1041 | 泄露是结果，T1041 是「经 C2 通道外传」这一行为 |
| 把漏洞当技术 | 写 `CVE-2021-44228` 作为 technique | 漏洞要用 T1190（或对应技术）+ 漏洞编号两栏并置 |
| 混淆 Collection 与 Exfiltration | 打包与外传写成同一条 | 打包 T1560.001，外传 T1041/T1048.003 |
| 忽略 `tactic` 字段 | 跨战术技术（T1055 在 PrivEsc 与 Evasion）颜色错乱 | 显式写 `tactic` |
| 版本不一致 | layer 用 v14，报告引用 v15 名称 | 全流程锁定同一 ATT&CK 版本并记录 |

## 7. 常见坑

- 拿 technique 当「标签」贴，不去写判据，最后转不成规则，覆盖率为 0。
- 从工具反推 technique（「用了 mimikatz 所以是 T1003」），漏掉票据与 DC 同步等路径。
- 同一条告警在不同分析师手里映射成不同 ID，说明缺少「映射速查表」（3.1）并需要校准会。
- layer 只画好看的绿色，红色格子被删掉，等于自欺。
- 报告里 technique 数量当业绩（「覆盖 200 个技术」），没有一条有验证证据。
- 忘了 ATT&CK 版本升级会重命名/拆分技术，历史 layer 直接叠加会错位。
- 把「检测到」等同于「已阻断」，映射表里不区分，度量全部失真。
