# 08 检测工程（Detection Engineering）

用途：把「知道攻击怎么做」变成「上线一条能报警的规则」——数据源清单、Sigma/SPL/KQL 写法、ATT&CK 测绘、基线化、紫队验证、网络侧特征、成本控制与 9 步 SOP。

## 0. 数据源清单

| 源 | 关键内容 | 采集方式 | 缺口 |
|---|---|---|---|
| Sysmon | 进程/网络/映像/线程/内存/文件/注册表/DNS | 驱动 + 配置 XML | 需自己维护配置与排噪 |
| Windows Security | 登录、特权、目录服务、对象访问 | 审核策略 + WEF | 默认策略下 4662/5145 不全 |
| PowerShell | 4103 模块日志、4104 脚本块 | 组策略「脚本块日志」 | 只为 4104 开，4103 常缺 |
| Linux auditd | execve、connect、open、setuid | `auditctl` 规则 | 高吞吐下丢事件 |
| eBPF | 进程/网络/文件（Tetragon、Falco） | 内核探针 | 内核版本与 BTF 依赖 |
| Zeek | conn/dns/http/ssl/files | 镜像或 AF_PACKET | 加密流量只看元数据 |
| Suricata | 签名告警 + EVE JSON | IDS 模式 | 签名滞后于新 C2 |
| CloudTrail | 全量 API 调用 | 组织级 trail + S3 | 数据事件默认不开 |
| GuardDuty | 托管威胁发现 | 一键开启 | 判定逻辑不透明 |
| Entra ID | 登录、审计、风险 | 诊断设置导出 | 需 P1/P2 才有风险事件 |

Sysmon 关键 EventID 与用法：

| ID | 内容 | 典型检测 |
|---|---|---|
| 1 | 进程创建（含命令行、父进程、哈希） | 全链路起点，优先保留 |
| 3 | 网络连接 | 首次外联、非常规端口 |
| 7 | 映像加载 | 未签名 DLL、`spoolsv` 加载外部 DLL |
| 8 | CreateRemoteThread | 注入 |
| 10 | 进程访问 | LSASS 读取 |
| 11 | 文件创建 | 落地物、`Temp` 可执行 |
| 12/13/14 | 注册表创建/设置/改名 | Run key、COM 劫持、服务 |
| 22 | DNS 查询 | C2 域名、DGA、隧道 |

Sysmon 配置要点：`HashAlgorithms: SHA256`；`ProcessCreate` 开 `IntegrityLevel`、`User`；`NetworkConnect` 排除浏览器与更新服务的噪声域；`ProcessAccess` 只留 `lsass.exe`、`winlogon.exe`、`csrss.exe` 作 TargetImage（全量会淹掉）；`DnsQuery` 开 `QueryResults`；`RegistryEvent` 只盯 `CurrentVersion\Run`、`Services`、`Classes\CLSID`。规则顺序是「先 include 后 exclude」，exclude 写在最后且越窄越好。

判据：`sysmon -c` 输出里目标事件类型为 `enabled` 且 `sysmon64 -c` 无 XML 报错；上线 24h 后单机 EPS 应低于 50，超过说明排噪没做。

常见坑：`ProcessAccess` 不配 `include` 会让每台机器每天多出几十万条；`DnsQuery` 与 `NetworkConnect` 同时开会双记同一连接；`EventID 3` 的 `SourcePort` 是客户端端口，做关联时别当服务端端口用。

## 1. 检测即代码

Sigma 结构固定五段：`logsource`（去哪找）、`detection`（怎么找）、`condition`（布尔与聚合）、`falsepositives`、`level/tags`。`logsource` 写错等于规则不存在，`product`/`service`/`category` 三选一组合必须与后端字段映射一致。

### 1.1 规则一：LSASS 内存访问

```yaml
title: 非白名单进程读取 LSASS 内存
id: 8f1c2d40-77aa-4b1e-9f3c-5d2e6a1b0c34
status: stable
description: 检测 mimikatz / procdump / PPLdump 等对 lsass.exe 的读取句柄
references:
  - https://attack.mitre.org/techniques/T1003/001/
author: eta-kb
date: 2025/06/02
logsource:
  category: process_access
  product: windows
detection:
  target:
    TargetImage|endswith: '\lsass.exe'
  access:
    GrantedAccess:
      - '0x1010'
      - '0x1038'
      - '0x1410'
      - '0x1418'
      - '0x1fffff'
  filter_system:
    SourceImage|startswith:
      - 'C:\Windows\System32\'
      - 'C:\Windows\SysWOW64\'
      - 'C:\Program Files\Windows Defender\'
      - 'C:\ProgramData\Microsoft\Windows Defender\'
  condition: target and access and not filter_system
falsepositives:
  - 备份与监控代理（按签名/路径加白）
level: high
tags:
  - attack.credential_access
  - attack.t1003.001
```

判据：Atomic 用例 `T1003.001` 跑完 60 秒内必须出告警，且 `SourceImage` 为测试进程路径。

### 1.2 规则二：Kerberoasting

```yaml
title: 疑似 Kerberoasting（RC4 TGS 批量请求）
id: 2b7e5a91-0c4d-4f88-a1b2-6e9d3c5f7a10
status: test
description: 同一源在短窗口内对多个 SPN 请求 RC4(etype 23) 服务票据
references:
  - https://attack.mitre.org/techniques/T1558/003/
author: eta-kb
date: 2025/06/02
logsource:
  product: windows
  service: security
  definition: 需启用「审核 Kerberos 服务票证操作」
detection:
  selection:
    EventID: 4769
    TicketEncryptionType: '0x17'
    Status: '0x0'
  filter_machine:
    ServiceName|endswith: '$'
  filter_krbtgt:
    ServiceName: 'krbtgt'
  condition: selection and not filter_machine and not filter_krbtgt | count(ServiceName) by IpAddress > 8
  timeframe: 10m
falsepositives:
  - 老应用强制 RC4 且批量取票
level: medium
tags:
  - attack.credential_access
  - attack.t1558.003
```

判据：`count` 阈值 8 在 10 分钟内被触发；单账号单 SPN 的孤立请求不应命中（那是正常业务）。

### 1.3 规则三：可疑计划任务

```yaml
title: 计划任务指向用户可写目录或脚本宿主
id: 5c3d9e12-4a6b-47f0-8b21-9d0e2f4a6c88
status: test
description: 新建/修改计划任务，任务体落在 Temp/AppData/ProgramData 或调用 powershell/mshta
references:
  - https://attack.mitre.org/techniques/T1053/005/
author: eta-kb
date: 2025/06/02
logsource:
  product: windows
  service: security
  definition: 需启用「审核其他对象访问」中的任务计划
detection:
  event:
    EventID: 4698
  susp_path:
    TaskContent|contains:
      - '\AppData\'
      - '\Temp\'
      - '\ProgramData\'
      - '\Users\Public\'
  susp_binary:
    TaskContent|contains:
      - 'powershell'
      - 'pwsh'
      - 'mshta'
      - 'rundll32'
      - 'regsvr32'
      - 'wscript'
  condition: event and (susp_path or susp_binary)
falsepositives:
  - 软件更新器使用 ProgramData 目录
level: high
tags:
  - attack.persistence
  - attack.t1053.005
```

判据：`schtasks /create /tr C:\Users\Public\x.exe /sc onlogon` 触发即命中；微软自带更新任务不落在 `Users\Public`。

### 1.4 等价写法

Kerberoasting → Splunk SPL：

```spl
index=wineventlog sourcetype=WinEventLog:Security EventCode=4769 Ticket_Encryption_Type=0x17 Status=0x0
| where NOT match(Service_Name, "\$$") AND Service_Name!="krbtgt"
| bin _time span=10m
| stats dc(Service_Name) as spn_count values(Service_Name) as spns by _time, IpAddress, Target_UserName
| where spn_count > 8
| table _time, IpAddress, Target_UserName, spn_count, spns
```

LSASS 访问 → Defender KQL：

```kql
DeviceEvents
| where ActionType == "OpenProcessApiCall"
| where FileName =~ "lsass.exe"
| extend GrantedAccess = tostring(parse_json(AdditionalFields)["GrantedAccess"])
| where GrantedAccess in ("0x1010","0x1038","0x1410","0x1418","0x1fffff")
| where InitiatingProcessFolderPath !startswith "C:\\Windows\\System32\\"
| project Timestamp, DeviceName, InitiatingProcessFileName, InitiatingProcessCommandLine, GrantedAccess
```

判据：同一用例在三个平台（Sigma 后端、Splunk、MDE）触发时间差 < 2 分钟，命中对象一致。

常见坑：Sigma 的 `| count() by X > 8` 只有部分后端支持，转换到 SPL 时会被丢；`TicketEncryptionType` 在 Splunk 里是字符串 `0x17`，在 KQL 里常是整数 `23`，直接照抄会 0 命中。

## 2. ATT&CK 覆盖测绘

1. 定范围：先锁 3–5 个最可能被用的战术（初始访问、执行、持久化、凭据访问、横向），不要一上来铺满 14 个战术。
2. 出清单：从实战 TTP 反推技术 ID（如 `T1059.001`、`T1003.001`），一条技术对应一条规则或一组规则。
3. 打分：每技术三档——`none`（无数据源）、`partial`（有日志无规则）、`full`（规则 + 验证过）。
4. 出图：用 ATT&CK Navigator 的 layer JSON 上色，颜色对应三档。

```json
{
  "name": "eta-coverage-2025Q3",
  "versions": { "attack": "15", "navigator": "4.9", "layer": "4.5" },
  "domain": "enterprise-attack",
  "techniques": [
    { "techniqueID": "T1003.001", "score": 100, "color": "#2e7d32", "comment": "Sigma 8f1c2d40，已用 Atomic 验证" },
    { "techniqueID": "T1558.003", "score": 60, "color": "#f9a825", "comment": "有规则未回归" },
    { "techniqueID": "T1053.005", "score": 30, "color": "#c62828", "comment": "仅 4698，缺 106" }
  ]
}
```

判据：`full` 占比 ≥ 40% 且凭据访问/横向两战术全为 `full`，才算「能打」；覆盖率按「技术数」算而不是按规则数算。

常见坑：把「有 Sysmon」当成「覆盖了」——有数据源但没规则是 `partial` 以下；一条规则常覆盖多技术（如 4688 覆盖 T1059 全家），统计时按技术去重。

## 3. 误报调优与基线化

基线化的核心不是「画个正态分布」，而是给每台主机/每个账号留一份「正常长什么样」，事件来了做差集。TCM 在应急响应里反复强调的做法就是这么朴素：先建基线，异常才有参照系，否则只能靠猜。

1. 进程基线：30 天 Sysmon 1 的唯一 `(host, Image, parent)` 三元组，导出成白名单草稿。

```spl
index=sysmon EventCode=1 earliest=-30d
| stats dc(_time) as seen_days values(ParentImage) as parents by host, Image
| where seen_days >= 20
| outputlookup process_baseline.csv
```

2. 登录基线：按账号统计 `LogonType + 时段 + 源网段` 的正常组合，偏离（新网段、凌晨、类型 10 但历史只有 3）即候选。

```spl
index=wineventlog EventCode=4624 earliest=-60d
| stats count by Account_Name, Logon_Type, src, date_hour
| eventstats avg(count) as avg_c stdev(count) as sd_c by Account_Name
| where count > avg_c + 3*sd_c
```

3. 网络基线：每主机 top 域名与端口，用 `dc(qname)` 与首次出现时间抓「新域名」。

判据：新规则上线后 7 天，日均告警 ≤ 5 条/千端点，且 top1 误报原因能写成一条排除条件（写不出说明规则逻辑有问题，不是数据问题）。

常见坑：白名单按文件名加（`chrome.exe` 谁都能改名）；排除条件写在 `selection` 前导致整条规则被短路；只做全局白名单不做「主机级」白名单，结果一台开发机把全网规则都压死。

## 4. 检测验证

```powershell
# Atomic Red Team：单用例触发
Invoke-AtomicTest T1003.001 -TestNumbers 1 -TimeoutSeconds 120
Invoke-AtomicTest T1003.001 -Cleanup
```

```bash
# atomic-operator：批量跑并出 JSON 结果，便于回归
atomic-operator run -a T1053.005 -t 1 --output-format json
```

```bash
# CALDERA：起 adversary 跑完整链路
curl -s -X POST http://caldera:8888/api/v2/operations -H "KEY: $KEY" -H 'Content-Type: application/json' \
  -d '{"name":"purple-01","adversary":{"adversary_id":"<id>"},"group":"red","planner":{"id":"atomic"}}'
```

紫队回路五步：选 TTP → 红队执行（记录时间戳/主机/命令行）→ 蓝队只准用现有规则判定 → 未命中就补规则 → 下一轮同 TTP 换变体。每轮产出「命中/未命中 + 原因 + 修复动作」，不产出报告不算完成。

判据：同一原子测试连续 3 轮命中率 100%，且清理后无残留（`Invoke-AtomicTest -Cleanup` 后 `Get-ScheduledTask` 无测试任务）。

常见坑：Atomic 默认会改系统状态（建账号、改注册表），必须在快照机上跑；测试机时钟与 SIEM 差 5 分钟以上，关联查询会漏。

## 5. 网络侧检测

| 特征 | 提取方式 | 判据 |
|---|---|---|
| JA3 | 客户端 ClientHello 字段哈希 | 同 JA3 出现在多台非同类主机 → 可疑 |
| JA3S | 服务端 ServerHello 哈希 | 与目标站点技术栈不符（如 nginx 站点回 IIS 指纹） |
| 证书异常 | Zeek `ssl.log` | 自签、有效期 < 7 天、CN≠SNI、SAN 为空 |
| DNS 隧道 | qname 长度/熵/TXT 比例 | 单标签 > 30 字符、熵 > 3.5、TXT 占比高 |
| 信标节律 | conn.log 时间间隔 | 间隔标准差/均值 < 0.2（过于规律） |

```bash
# Zeek 侧直接查（conn/dns/ssl 日志已落地）
zeek-cut id.orig_h id.resp_h qtype query < dns.log | awk 'length($4)>40' | head
cat ssl.log | zeek-cut server_name issuer subject validation_status | sort | uniq -c | sort -rn | head
```

判据：`validation_status` 为 `self signed certificate` 且 `server_name` 是新注册域名（<30 天），叠加同一 JA3 出现 ≥3 台主机 → 高危。

常见坑：JA3 随 TLS 库版本变化（同一浏览器升级就变），不能当稳定指纹；QUIC/HTTP3 不走 TCP，镜像抓不到 ClientHello，需在代理侧解密或看 UDP 443 元数据。

## 6. 日志成本与保留

```text
日增量(GB) ≈ EPS × 平均事件字节 × 86400 / 1e9
例：2000 EPS × 600 B = 103 GB/日；压缩比 8:1 → 落盘 13 GB/日
```

| 层 | 保留 | 内容 | 手段 |
|---|---|---|---|
| 热 | 7–30 天 | 全字段可查 | SIEM 索引 |
| 温 | 90 天 | 关键字段 + 摘要 | 对象存储 + 查询引擎 |
| 冷 | 1–3 年 | 原始压缩包 | 归档桶，按需恢复 |

判据：单条规则的历史回溯需求 ≤ 热层保留期；超过就说明规则需要预聚合（summary index），而不是加磁盘。

常见坑：`raw` 全量入库最烧钱，先做字段裁剪（Sysmon 1 去掉 `Hashes` 里的 MD5）；保留策略要跟合规对齐（等保三级 6 个月、PCI 1 年），别拍脑袋。

## 7. 从一条 TTP 到一条上线规则：9 步 SOP

1. **定 TTP**：写清 ATT&CK ID + 具体变体 + 触发前提（例如「T1003.001，通过 procdump 读 lsass」）。
2. **验数据源**：确认该行为在现有遥测里可见（跑一次手工测试，看日志有没有落地），不可见就先补采集，规则先别写。
3. **定主客体**：谁对谁做了什么（`SourceImage` 对 `TargetImage`），把「主体/动作/客体/结果」四要素写进一句话。
4. **写伪代码**：`if 客体=lsass and 动作=读取 and 主体∉系统目录 then alert`，先不碰语法。
5. **落 Sigma**：按上面三段式写 `logsource/detection/condition`，`falsepositives` 必须写满三条，写不出说明场景没想清。
6. **编译到平台**：Sigma → SPL/KQL/EQL，逐一核对字段名与类型（字符串 `0x17` vs 整数 23）。
7. **正向验证**：Atomic/手工触发，60 秒内必须命中；未命中先查字段映射，不要先改阈值。
8. **反向验证**：在真实业务机上跑 7 天，统计误报，按「路径/签名/父进程」加窄白名单，禁止按文件名加白。
9. **上线与回归**：规则入 Git（`id` 固定、`date` 更新），每月用 Atomic 回归一次；回归失败即下线，不带病运行。

判据：9 步全部有记录（触发时间、命令、命中截图、误报数、回归日期），缺任一项视为未上线。

## 8. 常见坑合集

1. Sigma 的 `condition` 里 `1 of selection*` 与 `all of` 语义不同，混用会漏掉 `filter`。
2. 时间字段时区不统一（UTC 落地、本地展示）是「查不到」的第一原因。
3. 4662 需要开「目录服务访问」审核，默认不开，规则写了也是 0 命中。
4. 4104 只记录脚本块，不含参数；要命令行必须叠加 4688 或 Sysmon 1。
5. 用 `EventID` 单字段做关联而不带 `LogonId`/`ProcessGuid`，跨主机必错。
6. 规则里写死主机名或 IP，环境一变全废；用资产标签或正则。
7. 阈值型规则必须有「冷却时间」，否则一次攻击刷出几百条告警直接压垮值班。
