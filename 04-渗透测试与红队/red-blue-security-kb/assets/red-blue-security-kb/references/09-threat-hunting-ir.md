# 09 威胁狩猎与应急响应（Threat Hunting & IR）

用途：把「怀疑有鬼」变成「有证据的结论」——狩猎循环、主机/内存/Linux 容器取证、时间线、勒索与 BEC 分阶段响应、证据链与报告骨架。

## 0. 输入与前置

开工前必须落下三件事，否则后面全是猜：

| 项 | 要拿到什么 | 拿不到时的替代 |
|---|---|---|
| 时间窗 | 最早可疑活动时间（UTC） | 用首条告警时间前推 72h |
| 资产清单 | hostname / IP / 负责人 / 业务等级 | 从 DHCP、EDR、CMDB 导出 |
| 数据源可用性 | EDR 遥测、DNS、代理、VPN、邮件网关、云审计 | 逐项标注「缺失」，写进报告局限 |

时间统一用 UTC 记录，报告里再换算本地时区；混用是时间线错乱的第一个来源。

## 1. 狩猎循环（五步闭环）

1. **假设（Hypothesis）**：写成一句可证伪的话，例如「有主机在 09:00-12:00 通过 PowerShell 下载并执行了远程载荷」。
2. **数据源（Data Source）**：只选能证伪该假设的源，一次不超过 3 个，避免全量拉数据。
3. **查询（Query）**：先窄后宽，先单主机再扩面；每次查询记录语句与命中数。
4. **结论（Verdict）**：真阳性 / 假阳性 / 数据不足，三选一，不接受「疑似」结案。
5. **检测转化（Detect）**：真阳性→写 Sigma 规则并回归测试；假阳性→加白名单条件；数据不足→补遥测。

狩猎假设来源优先级：新披露 CVE 的 TTP → 行业 ISAC 通报 → 自家近 30 天告警 TOP → ATT&CK 覆盖率缺口（见 13 号文件）。

判据：一个狩猎假设必须在 4 小时内产出「有/没有」的结论；超时说明数据源选错，换源重开而不是硬撑。

### 1.1 可直接复用的假设库

| 假设 | 主数据源 | 关键字段 | 命中后下一步 |
|---|---|---|---|
| 有主机用 PowerShell 下载并执行远程载荷 | EDR 4688 / ScriptBlock 4104 | CommandLine 含 `DownloadString`、`IEX`、`-enc` | dump 进程内存，取落地文件哈希 |
| 有账号在非工作时段从异常 ASN 登录成功 | 身份日志（Entra/AD） | LogonType、IP、UA、MFA 结果 | 查收信规则与 OAuth 授权 |
| 有主机与已知 C2 域名做 DNS 解析 | DNS/代理 | qname、answer、客户端 IP | 取 PCAP 或 netscan 交叉 |
| 有计划任务在登录时执行脚本 | 4698 / 任务文件 | TaskContent 中的 `powershell`、`mshta` | 检查脚本内容与来源 |
| 有服务被创建指向临时目录二进制 | 7045 | ImagePath 含 `\Temp\`、`\ProgramData\` | 取该二进制做静态分析 |
| 有 LSASS 被非系统进程打开 | EDR 句柄/内存 | 目标进程 lsass.exe、调用方未知 | 判定凭据窃取，强制轮换 |
| 有内网 SMB 横向（管理共享写入） | 5140/5145 + EDR | ShareName 为 `ADMIN$`、`C$` | 定位源主机与投放文件 |
| 有云 API 在异常地域创建访问密钥 | 云审计（CloudTrail 等） | eventName、sourceIPAddress、userAgent | 吊销密钥并查资源变更 |

假设写法要求：包含主体、动作、时间窗、可观测字段四要素，缺一项即失去证伪能力。

### 1.2 检测转化：一条 Sigma 规则的最小骨架

```yaml
title: Suspicious PowerShell Encoded Command
logsource: { product: windows, service: powershell }
detection:
  sel:
    ScriptBlockText|contains:
      - 'FromBase64String'
      - 'IEX (New-Object'
  filter:
    User|contains: 'svc_backup'
  condition: sel and not filter
level: high
```

规则上线前必须做三件事：用历史 30 天数据回放统计命中量、抽样 20 条人工判定、记录误报来源并写进 filter。

## 2. Windows 主机取证

### 2.1 工件与工具映射

| 工件 | 路径 | 能回答什么 | 工具（命令见下） |
|---|---|---|---|
| Prefetch | `C:\Windows\Prefetch\*.pf` | 某程序是否被执行、执行次数、加载的 DLL | PECmd |
| AmCache | `C:\Windows\AppCompat\Programs\Amcache.hve` | 首次出现时间、文件 SHA1、安装来源 | AmcacheParser |
| ShimCache | `SYSTEM` hive `...\AppCompatCache` | 文件存在/曾被执行（弱证据） | AppCompatCacheParser |
| Registry | `NTUSER.DAT`、`SOFTWARE`、`SYSTEM` | Run 键、服务、USB、RDP、UserAssist | RegRipper / regipy |
| USN Journal | `C:\$Extend\$UsnJrnl:$J` | 文件创建/改名/删除的时间序 | MFTECmd |
| MFT | `C:\$MFT` | 全盘文件元数据、SI/FN 时间戳 | MFTECmd |
| EVTX | `C:\Windows\System32\winevt\Logs` | 登录、进程创建、服务安装、PowerShell | EvtxECmd / Chainsaw |
| LNK | 用户 Recent、桌面、Startup | 用户打开过什么、U 盘路径、卷序列号 | LECmd |
| JumpList | `Recent\AutomaticDestinations\*.automaticDestinations-ms` | 应用内打开的文件序列 | JLECmd |

### 2.2 采集与解析命令

```powershell
# 只读拷贝，先哈希再分析
robocopy C:\Windows\Prefetch D:\ir\prefetch /MIR /R:1 /W:1
Get-FileHash D:\ir\prefetch\*.pf -Algorithm SHA256 | Export-Csv D:\ir\prefetch-hash.csv -NoTypeInformation

# Prefetch / AmCache / ShimCache
PECmd.exe -d D:\ir\prefetch --csv D:\ir\out --csvf prefetch.csv -q
AmcacheParser.exe -f D:\ir\Amcache.hve -i --csv D:\ir\out --csvf amcache.csv
AppCompatCacheParser.exe -f D:\ir\SYSTEM --csv D:\ir\out --csvf shimcache.csv

# USN Journal 与 MFT
MFTECmd.exe -f "D:\ir\$J" --csv D:\ir\out --csvf usn.csv
MFTECmd.exe -f "D:\ir\$MFT" --csv D:\ir\out --csvf mft.csv --csvf mft.csv

# 事件日志批量解析 + Sigma 狩猎
EvtxECmd.exe -d D:\ir\evtx --csv D:\ir\out --csvf evtx.csv
chainsaw hunt D:\ir\evtx -s sigma/ --mapping mappings/sigma-event-logs-all.yml -r D:\ir\chainsaw.json

# LNK / JumpList
LECmd.exe -d "D:\ir\Recent" --csv D:\ir\out --csvf lnk.csv
JLECmd.exe -d "D:\ir\AutomaticDestinations" --csv D:\ir\out --csvf jumplist.csv
```

### 2.3 关键判据（Windows）

- **执行证据分级**：Prefetch + AmCache 同时命中＝强；仅 ShimCache＝中（可能只是被扫描）；仅 MFT 存在＝弱。
- **LNK 的价值**：`LocalPath` 指向 `D:\` 或 UNC 路径说明横向/钓鱼载荷曾从该处打开；`VolumeSerialNumber` 可关联具体 U 盘。
- **JumpList 的价值**：能还原「用 Office 打开过哪个 .doc」，是 BEC 与宏投递的直接证据。
- **EVTX 三个必查 ID**：4624（登录，注意 LogonType 3/10）、4688（进程创建，需开启命令行审计）、7045（服务安装）。

### 2.4 注册表关键键位与提取

| 键位 | 价值 | 提取命令 |
|---|---|---|
| `NTUSER\...\Run`、`RunOnce` | 用户级自启 | `regipy-dump -f NTUSER.DAT -o out` |
| `SOFTWARE\...\Run`、`RunServices` | 机器级自启 | `rip -r SOFTWARE -f run` |
| `SYSTEM\...\Services` | 服务型持久化 | `rip -r SYSTEM -f services` |
| `NTUSER\...\UserAssist` | 用户执行过的程序（ROT13 编码） | `rip -r NTUSER.DAT -f userassist` |
| `SYSTEM\...\USBSTOR` | U 盘接入记录（含序列号） | `rip -r SYSTEM -f usb` |
| `NTUSER\...\TypedURLs` / `WordWheelQuery` | 用户访问与搜索痕迹 | `rip -r NTUSER.DAT -f typedurls` |
| `SECURITY`（需 SYSTEM 权限） | 审计策略、LSA 保护状态 | `reg save HKLM\SECURITY sec.hiv` |

```powershell
# 在线快速核对（只读，不改配置）
reg query "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run" /s
reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /s
Get-Service | Where-Object {$_.BinaryPathName -match 'Temp|ProgramData|Public'} |
  Select Name,BinaryPathName,StartType
Get-ScheduledTask | Where-Object {$_.Actions.Execute -match 'powershell|mshta|wscript'} |
  Select TaskName,TaskPath,@{n='Exec';e={$_.Actions.Execute}}
```

判据：`Run`/服务/计划任务三条链中任一出现「指向用户可写目录 + 无签名 + 近期创建」，即可上升为持久化确认，进入清除阶段。

## 3. 内存取证（Volatility3）

### 3.1 常用插件表

| 插件 | 用途 | 何时用 |
|---|---|---|
| `windows.info` | 版本/内核/时区 | 每次第一枪 |
| `windows.pslist` | 活动进程 | 基线对照 |
| `windows.pstree` | 进程树 | 找异常父子（winword→cmd） |
| `windows.cmdline` | 命令行 | 找 `-enc`、下载器 |
| `windows.netscan` | 连接与监听 | 找外联 C2 |
| `windows.malfind` | 可执行私有内存 | 找注入/无文件 |
| `windows.dlllist` | 模块 | 找侧加载 |
| `windows.handles` | 句柄 | 找被占用文件 |
| `windows.dumpfiles` | 转储文件对象 | 取落地二进制 |
| `windows.hashdump` | 取 SAM 哈希 | 评估凭据暴露面 |
| `windows.registry.hivelist` | 注册表 hive 定位 | 配合 printkey |
| `windows.vadinfo` | VAD 树 | malfind 交叉验证 |

### 3.2 执行顺序

```bash
vol -f /evidence/mem.raw windows.info
vol -f /evidence/mem.raw windows.pstree > pstree.txt
vol -f /evidence/mem.raw windows.cmdline > cmdline.txt
vol -f /evidence/mem.raw windows.netscan > netscan.txt
vol -f /evidence/mem.raw windows.malfind > malfind.txt
# 对 malfind 命中的 PID 逐个 dump，再用 PE 工具验证
vol -f /evidence/mem.raw -o /evidence/dump windows.dumpfiles --pid 4412
vol -f /evidence/mem.raw windows.dumpfiles --virtaddr 0x7ff6a0000000
sha256sum /evidence/dump/*
```

判据：malfind 输出里出现 `PAGE_EXECUTE_READWRITE` 且起始字节是 `4d5a`（MZ）即可判定内存中存在 PE 映像，属于注入或反射加载；仅 RWX 无 MZ 只能算可疑。

常见坑：`dumpfiles` 需要先知道物理地址或 virtaddr，直接给 PID 时要确认插件版本支持；Vista 以前镜像要用 Volatility2 而非 3。

### 3.3 内存结论的三级判定

| 级别 | 观测 | 结论表述 |
|---|---|---|
| 强 | 私有可执行内存 + MZ/PE 头 + 无对应磁盘文件 | 确认反射加载或进程注入 |
| 中 | 私有可执行内存但无 PE 头，或签名异常模块被加载 | 高度可疑，需磁盘侧交叉验证 |
| 弱 | 仅有隐藏进程（pslist 缺失但 psscan 存在） | 可能已退出，记录不作定性 |

补充命令（用于交叉验证）：

```bash
vol -f mem.raw windows.psscan      > psscan.txt      # 与 pslist 差集即隐藏进程
vol -f mem.raw windows.dlllist --pid 4412 > dll.txt  # 找未签名/临时目录模块
vol -f mem.raw windows.vadinfo --pid 4412 > vad.txt  # malfind 的内存区间来源
vol -f mem.raw windows.handles --pid 4412 | grep -i lsass
```

## 4. Linux 与容器取证

### 4.1 主机侧

```bash
# 进程树与父子关系（含启动时间，比 ps aux 更有用）
ps -eo pid,ppid,user,lstart,etimes,cmd --forest
# /proc 证据：命令行、环境变量、内存映射、可执行文件、工作目录、打开的 fd
for p in $(ps -eo pid --no-headers); do
  echo "== $p"; tr '\0' ' ' < /proc/$p/cmdline; echo
  tr '\0' '\n' < /proc/$p/environ | grep -Ei 'proxy|token|pass|key'
  ls -l /proc/$p/exe /proc/$p/cwd 2>/dev/null
done
# 持久化面
crontab -l; ls -l /etc/cron.*; systemctl list-unit-files --state=enabled
cat /etc/ld.so.preload; ls -l /etc/systemd/system/*.service
# 日志
journalctl --since "2026-11-01 00:00" --until "2026-11-02 00:00" -o short-iso
journalctl _COMM=sshd --since today | grep -E "Accepted|Failed"
last -Fai | head -50; lastb | head -20
```

### 4.2 容器侧

```bash
docker ps -a --no-trunc
docker inspect <cid> | jq '{Image,Config:.Config.Cmd,Env:.Config.Env,Mounts,Privileged:.HostConfig.Privileged,Pid:.State.Pid}'
docker history --no-trunc <image>
docker diff <cid>            # 容器层被改了哪些文件
docker save <image> -o img.tar && mkdir img && tar -xf img.tar -C img && cat img/manifest.json
# 用宿主机命名空间看容器内进程（更真实）
nsenter -t $(docker inspect -f '{{.State.Pid}}' <cid>) -p -m -n ps -ef
```

判据：`Privileged=true` 或挂载 `/var/run/docker.sock`、`/`、`/proc` 视为容器逃逸前置条件已具备；`docker diff` 中出现 `/tmp/*.sh`、`/root/.ssh` 变更视为落地证据。

## 5. 时间线构建

```bash
# 一次性把镜像/目录做成 super timeline
log2timeline.py --storage-file /cases/c1/case.plaso /evidence/disk.E01
# 过滤导出可读 CSV（先窄时间窗，避免几十 G）
psort.py -o /cases/c1/timeline.csv /cases/c1/case.plaso \
  "date > '2026-11-01 00:00:00' and date < '2026-11-03 00:00:00'"
# 导入 Timesketch 做多人协作标注
timesketch_importer -s http://127.0.0.1:5000 -u analyst -p '***' \
  --timeline_name "c1-disk" /cases/c1/case.plaso
```

时间线字段最少要保留：`datetime / timestamp_desc / source / hostname / user / message`。分析时按「首个恶意落地 → 执行 → 外联 → 横向 → 影响」五段切分，而不是按时间平铺。

判据：首份时间线必须在 4 小时内成型，允许只有 3 个数据源（EVTX + MFT + 代理日志）；完整度靠后续迭代补，不靠一次做完。

### 5.1 时间线字段归一化映射

| plaso 输出字段 | 归一化目标 | 说明 |
|---|---|---|
| `datetime` | `ts_utc` | 一律转 UTC，保留原始值在 `ts_raw` |
| `timestamp_desc` | `ts_kind` | Created/Modified/Accessed/Executed/Logged |
| `source_short` | `artifact` | 统一成 EVTX/MFT/USN/Prefetch/Proxy |
| `hostname` | `asset` | 与资产清单对齐，避免大小写不一致 |
| `message` | `raw` | 原样保留，供 grep 与复核 |
| `parser` | `tool` | 记录解析器名，便于复现 |

归一化后才有资格做「同一秒多源交叉」：同一文件在 MFT 的 Created、在 USN 的 Create、在 EVTX 的 4688 影像路径，三者时间一致即为高置信落地。

## 6. 勒索事件响应（分阶段）

| 阶段 | 目标 | 关键动作 | 判据（可进入下一阶段） |
|---|---|---|---|
| 隔离 | 止血 | 断网/关共享/禁用账号/封 C2 域名与 IP；保留 1 台不关机样本 | 加密速率归零，样本机内存已dump |
| 取证 | 定性 | 内存镜像、$MFT/$J、EVTX、勒索信、加密扩展名清单、样本哈希 | 拿到初始入口证据（钓鱼/漏洞/弱口令/RDP） |
| 清除 | 除根 | 删持久化（服务/Run/计划任务/GPO）、重置全部凭据（含 krbtgt 两次） | 全量凭据轮换完成，持久化清单归零 |
| 恢复 | 复活 | 从离线备份按依赖顺序恢复，先核心后外围；恢复后逐台扫描 | 备份未被加密污染，抽检无残留 |
| 复盘 | 闭环 | 时间线、根因、检测缺口、改进项与责任人 | 每项改进有 owner 与截止日 |

关键判据：**先确认备份是否也被加密**。备份可用性未验证就开恢复，等于二次事故。

### 6.1 勒索家族快速识别

| 特征 | 可能家族方向 | 处置要点 |
|---|---|---|
| 扩展名 `.lockbit` + 勒索信 `Restore-My-Files.txt` | LockBit 系 | 查 4688 中的 `vssadmin delete shadows` |
| 扩展名随机 + 桌面壁纸被替换为勒索图 | 常见商业化 RaaS | 保留壁纸文件做哈希关联 |
| 只加密数据库文件与备份卷 | 定向勒索 | 优先查备份服务器与域管账号 |
| 伴随 ESXi 主机停机（`.vmx` 被加密） | 虚拟化面攻击 | 查 vCenter 登录与 ESXi Shell 是否开启 |
| 有 `README.txt` 含 Tox/Onion 联系地址 | 谈判型 | 保留通信样本，交法务与公关 |

识别只用于决定处置优先级与是否联系执法，不作为解密依据；解密器必须从官方渠道核验后再用。

## 7. BEC（商务邮件诈骗）事件响应

1. 取邮箱审计日志：登录 IP/UA、新收信规则、转发地址、OAuth 授权应用。
2. 查规则：`Get-InboxRule -Mailbox victim@corp.com | fl Name,RedirectTo,ForwardTo,DeleteMessage`。
3. 查会话：搜索同主题邮件线程，确认攻击者是否插入回复链（`In-Reply-To` 伪造）。
4. 查资金面：找出被伪造的付款指令，联系银行做 recall，记录 SWIFT/流水号。
5. 处置：撤销会话令牌、重置密码 + MFA 重注册、删除恶意规则与授权、封发件域。
6. 扩散面：同租户内是否存在相同规则/相同登录 IP 的其他邮箱。

判据：出现「新收信规则 + 异地登录 + 转发到外部地址」三件套即可定性为账号接管；只有可疑登录无规则变更时为「尝试未遂」。

### 7.1 BEC 核心查询（Exchange Online）

```powershell
Connect-ExchangeOnline -UserPrincipalName soc@corp.com
# 1) 全租户新规则扫描
Get-Mailbox -ResultSize Unlimited | ForEach-Object {
  Get-InboxRule -Mailbox $_.Identity |
    Where-Object { $_.RedirectTo -or $_.ForwardTo -or $_.DeleteMessage }
} | Select MailboxOwnerId,Name,RedirectTo,ForwardTo,Enabled
# 2) 登录审计
Search-UnifiedAuditLog -StartDate (Get-Date).AddDays(-14) -EndDate (Get-Date) `
  -Operations UserLoggedIn,New-InboxRule,Set-Mailbox,Add-MailboxPermission `
  -ResultSize 5000 | Export-Csv bec-audit.csv -NoTypeInformation
# 3) OAuth 授权排查
Get-MgOauth2PermissionGrant -All | Where-Object {$_.Scope -match 'Mail.Read|Mail.Send|offline_access'}
```

判据：`New-InboxRule` 与 `UserLoggedIn` 在同一 SessionId 或同一 IP 前后 5 分钟内出现，即确认攻击者已获得交互式会话。

## 8. 证据链与哈希

```bash
# 采集即哈希，双人复核
sha256sum /evidence/*.E01 /evidence/mem.raw > /cases/c1/hashes.txt
# 写保护：块设备只读挂载
mount -o ro,noexec,nodev,noatime /dev/sdb1 /mnt/evid
# 校验（分析前后各一次，必须一致）
sha256sum -c /cases/c1/hashes.txt
```

证据登记表字段：编号 / 来源主机 / 采集人 / 采集时间(UTC) / 工具与版本 / 原始哈希 / 存放路径 / 移交记录。缺任一列，证据在复盘时难被采信。

### 8.1 IOC 清单模板

| 类型 | 值 | 置信度 | 来源 | 有效期 | 已封禁 |
|---|---|---|---|---|---|
| domain | `cdn-update[.]example[.]com` | 高 | DNS 日志 | 90 天 | 是 |
| ip | 45.xx.xx.xx:443 | 高 | netscan | 90 天 | 是 |
| sha256 | `9f2c...`（落地 loader） | 高 | dumpfiles | 长期 | 已入库 |
| mutex | `Global\MsUpdate_9f2c` | 中 | 内存字符串 | 长期 | — |
| useragent | `Mozilla/5.0 (compatible; MSIE 9.0)` | 低 | 代理日志 | 30 天 | — |

IOC 必须带有效期：域名与 IP 会快速轮换，无限期封禁会误伤 CDN。

## 9. 报告骨架

1. 摘要（3 句：发生了什么、影响范围、当前状态）
2. 影响与业务损失（资产数、停机时长、数据类别）
3. 时间线（五段式，附 CSV 路径）
4. 根因（初始入口 + 提权路径 + 横向路径）
5. 检测与响应评估（MTTD/MTTR、哪条告警漏了、为什么）
6. 已采取措施（含未完成的）
7. 改进项表（项 / owner / 截止 / 验证方式）
8. 附录（IOC 清单、证据哈希、查询语句）

## 10. 4 小时出首份时间线的操作顺序

| 时间 | 动作 | 产出 |
|---|---|---|
| T+0-15m | 建案件目录、拉资产清单、确定时间窗、开证据登记表 | `cases/c1/` 骨架 |
| T+15-45m | 隔离 + 内存 dump + 关键目录只读拷贝 + 哈希 | `mem.raw`、`hashes.txt` |
| T+45-75m | EVTX 全量解析 + Chainsaw Sigma 快扫 | `evtx.csv`、`chainsaw.json` |
| T+75-105m | MFT + USN 解析，锁定落地文件与时间 | `mft.csv`、`usn.csv` |
| T+105-135m | 代理/DNS/EDR 外联日志按 IOC 过滤 | `net.csv` |
| T+135-180m | 合并成统一 CSV（五段切分），标出置信度 | `timeline-v1.csv` |
| T+180-240m | 写摘要 + 影响面 + 首批 IOC，发给指挥口 | 首份简报 |

判据：T+240 时若仍无「初始入口」证据，转为「范围评估优先」——先量化影响面，入口问题交后续迭代。

## 常见坑

- 直接在生产机跑解析工具，改了访问时间（atime），破坏时间线；必须只读挂载或先镜像。
- 用本地时区记录时间，跨时区数据源一合并就错位；统一 UTC。
- 只看 Prefetch 就断言「执行过」；Prefetch 会被清理，且 AmCache 的首次出现时间才更接近「落地」。
- malfind 命中就报「被植入后门」；RWX 段在 JIT/浏览器里是正常的，必须看 MZ 头与父子进程。
- 容器取证只看 `docker logs`，不看 `docker diff` 与镜像层，漏掉镜像内预置后门。
- 勒索恢复前不验证备份完整性，恢复出被加密的文件。
- BEC 只重置密码不撤销令牌，攻击者用旧 refresh token 直接回来。
- 时间线只做「磁盘」，不做「网络」与「身份」，证明不了外联与横向。
- 报告只写结论不写查询语句，复盘时复现不出来。
