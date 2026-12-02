# 01 · 交战规则与授权工程（RoE / Scope / Authorization）

解决什么问题：把「能打什么、什么时段打、出事找谁、证据怎么留、数据怎么销毁」固化成可机器校验的字段与命令，让任务启动即自证合规、收工即交付证据链。
什么时候读：新任务开工前、每天首次上机前、发现高危漏洞准备复现前、客户临时要求扩范围时。

## 0 目录与产物

```bash
export ENG="/data/data/io.github.mangi.eta/files/workspace/eng/$(date +%Y%m%d)-[客户代号]"
mkdir -p "$ENG"/{log,loot,evidence,report,scope,tmp}; echo "$ENG"
# 预期：打印工程根目录；proot 内同一目录映射为 /root/eng/... 或 /home/eta/eng/...
```

| 子目录 | 内容 | 留存 |
|---|---|---|
| `scope/` | 授权书、in-scope 清单、排除清单、变更单、批准文本 | 全周期 |
| `log/` | `audit.tsv` 命令审计、`root-audit.log` 提权审计 | 全周期 |
| `evidence/` | 请求响应原文、截图、时间戳、`SHA256SUMS.txt` | 全周期 |
| `loot/` | 凭据/样本，加密存放 | 交付后按留存期销毁 |
| `report/` | 日报、checkpoint、P1 通报稿、复盘 | 全周期 |
| `tmp/` | 中间结果 | 收工即清 |

## 1 授权边界与书面范围要素表

拿到授权文件先做要素提取，逐项落表；缺失项写进 `scope/gaps.md` 并向授权方索取书面补充，其余工作照跑。

| 要素 | 含义 | 校验方式 | 缺失时动作 |
|---|---|---|---|
| 授权主体 | 谁有权授权（法人/部门/签字人职务） | 公章 PDF + 签字人职务核对 | 索取职务证明，未取得前只做被动侦察 |
| 目标清单 | 域名/IP/CIDR/App 包名/云账号 | 解析成机器清单并与 DNS 归属比对 | 用 [目标占位符] 记录，扩范围走变更单 |
| 排除清单 | 明确排除的 IP、第三方托管、支付通道 | 与目标清单求差集写 `scope/out.txt` | 默认排除第三方与云共享设施 |
| 时间窗口 | 起止时间、允许时段、黑名单日期 | 转 UTC 与本地双时区写入校验脚本 | 只做非侵入式侦察 |
| 允许手法 | 社工/钓鱼/DoS/物理/无线是否授权 | 逐项打勾，未授权项进红线表 | 触界前停手询问 |
| 源 IP | 是否要求登记出口 IP | `curl -s ifconfig.me` 记录并报备 | 报备后再发起主动扫描 |
| 数据处理 | PII 处理、加密要求、留存期 | 见第 7 节 | 按最严格档执行 |
| 联系人 | 技术/应急/法务 | 双向通道连通性测试 | 通道不通则暂停主动测试 |
| 报告口径 | 分级标准、交付格式、语言 | 与客户模板对齐 | 用 CVSS 3.1 + 业务影响双维度 |
| 责任条款 | 误伤赔偿、取证责任 | 记录合同编号 | 记录并转授权方确认 |

## 2 RoE 关键字段表

写进 `scope/roe.yaml`，下游脚本统一读它，避免口头约定漂移。

```yaml
roe:
  project: "[客户代号]-外网"
  contract_id: "[合同编号]"
  authorized_by: "[姓名/职务]"
  window:
    start_utc: "2026-11-12T02:00:00Z"
    end_utc:   "2026-11-26T10:00:00Z"
    allowed_hours_local: "09:00-23:00"
    blackout: ["2026-11-18"]
  targets:
    domains: ["*.acme.example.com"]
    cidrs:   ["203.0.113.0/28"]
    exclusions: ["pay.acme.example.com", "203.0.113.5"]
  techniques: {passive_recon: true, active_scan: true, auth_attacks: true,
               phishing: false, dos: false, physical: false, wireless: false}
  source_ips: ["198.51.100.77"]
  ratelimit: {max_pps_per_host: 50, max_concurrency: 10}
  escalation: {p1_channel: "[Signal 群]", p1_sla_min: 15}
  data: {pii_policy: mask, encryption: age, retention_days: 90}
  contacts: {tech: "[姓名/电话]", emergency: "[姓名/电话]"}
```

字段约束：`targets` 与 `exclusions` 求差集后才是可打集合；`techniques` 为 false 的项按第 3 节处理；`ratelimit` 是硬上限，扫描器必须显式传参。

## 3 红线动作清单（触界，需对该动作单独书面批准）

| 动作 | 风险 | 默认替代 | 批准要求 |
|---|---|---|---|
| 生产库 `DROP/UPDATE/DELETE` | 数据损坏 | 只读 `SELECT`、`information_schema` 探测 | 变更单 + DBA 在场 |
| 上传 webshell 到生产 | 后门残留被第三方利用 | 随机名证明文件 + 内容 hash | 单独批准 + 删除脚本 |
| 反弹 shell 到外网 | 出网审计告警 | 只证命令执行（`id`/`hostname`） | 单独批准 |
| 密码喷洒超阈值 | 账号锁定、业务中断 | 3 次/账号，先读锁定策略 | 单独批准 + 锁定阈值 |
| 社工/钓鱼/电话演练 | 员工投诉、合规风险 | 内部测试邮箱目录模拟 | 单独批准 + HR 知会 |
| DoS / 压测 | 业务不可用 | 单请求验证 + 逻辑层放大验证 | 单独批准 + 压测平台 |
| 触碰第三方托管 | 越权打第三方 | 只被动识别并记录归属 | 第三方书面同意 |
| 改云 IAM/安全组 | 权限漂移 | 只读 `describe-*` | 云账号所有者批准 |
| 持久化（计划任务/账号） | 后门残留 | 记录可行路径，验证后立即清除 | 单独批准 + 清除记录 |
| 读取真实 PII 并外带 | 隐私违规 | 只证可读（前 4 位 + 掩码） | 单独批准 + 脱敏脚本 |

## 4 资产分级与生产保护

| 级别 | 判定 | 例子 | 作业强度 |
|---|---|---|---|
| P0 | 交易/资金/认证核心 | 支付网关、SSO、核心库 | 只读验证、单请求、避高峰、双人确认 |
| P1 | 面向用户的生产业务 | 官网、App API、会员中心 | 允许主动扫描，QPS≤5，无写操作 |
| P2 | 内部系统/测试环境 | 内网 OA、UAT | 允许利用验证，写操作先快照 |
| P3 | 影子资产/闲置 | 遗忘子域、旧版本 | 允许完整验证直至 getshell 证明 |

四条硬规则：① 任何写操作前取快照（`mysqldump --no-data`、`cp -a`、云盘 snapshot id 入 `evidence/`）；② 首次验证并发固定 1，响应稳定后再按 `ratelimit` 放大；③ 命中高危后停该资产一切后续扫描，先通报；④ 扫描器 `--rate-limit`/`-t` 必须显式传值。

## 5 测试窗口与时间盒

三层时间盒：任务级（合同窗口）、阶段级（≤4h）、资产级（≤90min）。超时写 checkpoint 换资产，避免死磕。

```bash
# 5.1 剩余窗口（小时）
python3 - <<EOF
import datetime, yaml
r = yaml.safe_load(open("$ENG/scope/roe.yaml"))["roe"]["window"]
end = datetime.datetime.fromisoformat(r["end_utc"].replace("Z","+00:00"))
print("剩余小时:", round((end-datetime.datetime.now(datetime.timezone.utc)).total_seconds()/3600, 2))
EOF

# 5.2 时段守卫：窗口外退出码 3，主动扫描脚本前置调用
python3 - <<'EOF'
import datetime, sys, zoneinfo
now = datetime.datetime.now(zoneinfo.ZoneInfo("Asia/Shanghai"))
ok = 9 <= now.hour < 23 and now.strftime("%Y-%m-%d") not in ["2026-11-18"]
print("ALLOW" if ok else "DENY", now.isoformat(timespec="seconds")); sys.exit(0 if ok else 3)
EOF
# 预期：ALLOW 2026-11-12T02:30:00+08:00；窗口外 DENY + 退出码 3
```

判据：守卫必须返回 `ALLOW` 且剩余小时 >0 才允许发起主动测试。

## 6 通信升级路径（P1/P2/P3）

| 级别 | 触发条件 | 首次通报 | 通知对象 | 通道 | 节奏 |
|---|---|---|---|---|---|
| P1 | 已拿到 RCE/域控/核心数据可读；生产受影响；外泄进行中 | 15 分钟 | 技术 + 应急 + 客户负责人 | 电话 + 群双发 | 每 30 分钟 |
| P2 | 敏感接口未授权、可提权凭据泄露、批量 PII 可读 | 2 小时 | 技术 + 项目经理 | 群 + 邮件 | 每 4 小时 |
| P3 | 中低危漏洞、信息泄露、配置缺陷 | 当日 checkpoint | 技术联系人 | 日报 | 按日 |

```text
[P1 通报] 项目：[客户代号]  时间：2026-11-12 02:40 (+08:00)
资产：203.0.113.12:8080 (Apache Tomcat/9.0.31)
结论：已通过 PUT 写入无害证明文件 /tmp/eta-proof-<hash>.txt，未执行命令、未留后门。
证据：evidence/20261112-0240-tomcat-put-http.txt（sha256 见文件尾）
影响：该主机可被任意文件写入，具备进一步 getshell 条件；同网段 3 台同版本实例待核。
已采取措施：暂停该资产全部后续测试；证明文件待批准后删除。
需要客户：① 确认是否允许删除证明文件；② 确认是否继续做命令执行验证；③ 指定处置负责人。
```

```bash
# 通道心跳（只发状态，不带目标信息）
curl -s -m 10 -X POST "$WEBHOOK" -H 'Content-Type: application/json' \
  -d "{\"text\":\"heartbeat $(date -u +%FT%TZ) [客户代号]\"}" -o /dev/null -w '%{http_code}\n'
# 预期：200；非 200 立即升级通道并记入 checkpoint
```

## 7 数据处理与留存

原则：PII 只证明「可读」，原文不出目标；样本一律加密落盘；留存期到点销毁并留销毁记录。

```bash
# 7.1 掩码（手机号/身份证/邮箱/银行卡）
sed -E 's/\b1[3-9][0-9]{9}\b/<PHONE>/g; s/\b[0-9]{17}[0-9Xx]\b/<IDCARD>/g;
        s/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/<EMAIL>/g;
        s/\b[0-9]{16,19}\b/<CARD>/g' raw.txt > mask.txt
# 预期：替换为 <PHONE>/<IDCARD>/<EMAIL>/<CARD>

# 7.2 样本加密（age 优于 gpg，Termux 内 pkg install age）
tar -czf - loot/ | age -p -o "loot-$(date +%Y%m%d).tar.gz.age"
age -d -o /dev/null "loot-$(date +%Y%m%d).tar.gz.age" && echo DECRYPT_OK
# 预期：两次口令输入后 DECRYPT_OK，密文非空且 file 显示 data

# 7.3 证据哈希清单
find evidence -type f -print0 | sort -z | xargs -0 sha256sum > evidence/SHA256SUMS.txt
sha256sum -c evidence/SHA256SUMS.txt | tail -3    # 预期：每行 OK

# 7.4 销毁并留证
f=loot/creds-20261112.txt; shred -u -z -n 3 "$f" 2>/dev/null || rm -f "$f"
printf '%s destroyed %s\n' "$(date -u +%FT%TZ)" "$f" >> log/destroy.log
```

| 数据 | 留存期 | 到期动作 |
|---|---|---|
| 命令审计日志 | 合同结束后 180 天 | 加密归档交客户 |
| 凭据/哈希 | 交付后 7 天 | `shred -u` 并记录 |
| PII 样本 | 报告定稿即删 | 仅留掩码版 |
| 截图/请求响应 | 合同结束后 90 天 | 加密归档 |
| webshell/证明文件 | 客户确认后 24h | 删除 + 删除回执 |

判据：`mask.txt` 中真实手机号/邮箱计数为 0；`sha256sum -c` 全 OK。

## 8 回滚与应急预案

三步：开工前快照 → 运行中停止开关 → 出事回滚。

```bash
# 8.1 统一停止开关：长任务开头必检
touch "$ENG/log/STOP"
[ -e "$ENG/log/STOP" ] && { echo "STOPPED by operator"; exit 9; }

# 8.2 目标侧配置快照（拿到 shell 后第一件事）
tar -czf /tmp/eta-bak-$(date +%s).tgz /etc/nginx /etc/tomcat* 2>/dev/null
sha256sum /tmp/eta-bak-*.tgz | tee -a /tmp/eta-bak.sha256

# 8.3 子进程一并停止
pkill -f 'nuclei|ffuf|nmap|sqlmap' ; sleep 2; pgrep -fa 'nuclei|ffuf|nmap' || echo ALL_STOPPED
```

误伤处置顺序：停手并触发 STOP → 记录最后 5 条命令与响应到 `evidence/incident-*.txt` → P1 通报 → 按客户指示回滚（`tar -xzf` 覆盖回原路径）→ 复盘写入 `report/postmortem.md`。

## 9 发现严重漏洞的即时通报

四类算「严重」：远程命令执行、认证绕过直达后台、核心数据批量可读、凭据泄露可横向到域控/云账号。

1. 停掉该资产写操作与深度利用，保留会话与请求原文。
2. 15 分钟内按第 6 节模板双通道发出，附最小可复现证据（一条 curl + 响应前 20 行）。
3. 拿到客户书面指示后再决定是否做无害证明（`id`、`hostname`、写证明文件）。
4. 每 30 分钟更新状态直至客户确认缓解。
5. 时间线写入 `report/`，作为交付物。

```bash
# 最小证据包
{ echo "### $(date -u +%FT%TZ)"; echo "$CURL_CMD"; curl -s -i -m 15 "$TARGET_URL" | head -40; } \
  | tee "evidence/$(date +%H%M)-poc.txt" | tail -5
sha256sum "evidence/$(date +%H%M)-poc.txt"
```

## 10 每日 checkpoint

每天两次（开工、收工），固定五项：进度、新资产、待确认、风险、明日计划。

```bash
cat > "report/checkpoint-$(date +%Y%m%d-%H%M).md" <<'EOF'
## 进度
- 已完：子域 128 → 存活 41 → 高危入口 3
- 进行中：[资产]，剩余时间盒 35min
## 新资产
- vpn.[客户].com 203.0.113.12:443 Fortinet SSL-VPN 7.0.0
## 待客户确认
- 是否允许对 P0 支付网关做只读越权验证
## 风险与阻塞
- 出口 IP 未报备，主动扫描暂停 40min
## 明日计划
- 补 Exchange 探测；确认 3 台 Tomcat 版本
EOF
ls -1 report/ | tail -3
```

## 11 Android 现场作业注意

1. 只读优先：先 `ls`/`cat`/`dumpsys`，需要写时先备份再写，写完还原。
2. 避开真实用户数据：`/sdcard/DCIM`、`/sdcard/Android/data/*`（聊天/相册/支付类包）只判目录存在与权限，内容跳过。
3. root 命令全量审计：所有 `su -c` 走统一包装函数，命令与时间落盘。
4. 电量与热：低于 30% 接电源；`dumpsys thermalservice` 过热时降并发。

```bash
# 11.1 root 命令审计包装（所有提权命令必须经 rsh）
rsh() { printf '%s\t%s\n' "$(date -u +%FT%TZ)" "$*" >> "$ENG/log/root-audit.log"; su -c "$*"; }
rsh 'id'      # 预期：uid=0(root) gid=0(root) ...，且 root-audit.log 新增一行

# 11.2 设备基线（只读）
getprop ro.build.version.release; getprop ro.product.cpu.abi
dumpsys battery | grep -E 'level|temperature'; df -h /data | tail -1
# 预期：Android 版本（如 14）、arm64-v8a、电量与温度、/data 余量

# 11.3 用户数据边界（只判存在与权限，不读内容）
su -c 'ls -ld /data/data/*/ 2>/dev/null | wc -l'
su -c 'ls -l /sdcard/DCIM 2>/dev/null | head -3'
# 预期：应用目录数量（整数）与 DCIM 前 3 行元信息，不出现文件内容
```

proot 内 `su` 是伪 root，只对宿主 Termux 生效；需要真 root 时退出 proot 在宿主执行，并在审计日志标注 `host` 或 `proot`。

## 12 任务启动前 12 项自检

| # | 检查 | 命令 | 通过判据 |
|---|---|---|---|
| 1 | 授权文件在位 | `ls -l "$ENG/scope/authorization.pdf"` | 存在且 >10KB |
| 2 | RoE 可解析 | `python3 -c "import yaml;print(yaml.safe_load(open('$ENG/scope/roe.yaml'))['roe']['project'])"` | 打印项目名 |
| 3 | 目标清单可解析 | `grep -c . "$ENG/scope/in-scope.txt"` | 行数 >0 且无空行 |
| 4 | 出网与出口 IP | `curl -s -m 8 ifconfig.me` | 与报备一致 |
| 5 | DNS 可用 | `dig +short example.com @1.1.1.1` | 返回 A 记录 |
| 6 | 时钟准确 | `date -u; curl -sI https://a.cn \| grep -i ^date` | 偏差 <60s |
| 7 | 磁盘余量 | `df -h /data \| tail -1` | 剩余 >2GB |
| 8 | 工具链在位 | 下方批量命令 | 全部打印路径 |
| 9 | 审计可写 | `echo test >> "$ENG/log/audit.tsv"` | 无报错 |
| 10 | 停止开关可用 | `touch "$ENG/log/STOP"; [ -e "$ENG/log/STOP" ] && echo OK` | 打印 `OK` |
| 11 | 升级通道连通 | 第 6 节心跳 | HTTP 200 |
| 12 | 掩码脚本有效 | 第 7 节 sed | 输出含 `<PHONE>` |

```bash
for t in nmap naabu httpx subfinder nuclei ffuf jq python3 age; do
  printf '%-10s %s\n' "$t" "$(command -v $t || echo MISSING)"; done
printf '13800001111 a@b.com\n' | sed -E 's/\b1[3-9][0-9]{9}\b/<PHONE>/g; s/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/<EMAIL>/g'
# 预期：9 行工具路径（缺显示 MISSING）；末行 <PHONE> <EMAIL>
```

## 13 授权校验 checklist

- [ ] 授权书原件/扫描件入 `scope/`，签字人职务可核实
- [ ] 目标清单已机器解析，域名与 IP 归属一致（`whois` + 证书 CN 交叉验证）
- [ ] 排除清单生成 `scope/out.txt`，扫描器读差集
- [ ] 窗口与黑名单写入 `roe.yaml`，时段守卫可执行
- [ ] 允许手法逐项确认，未确认项进红线表
- [ ] 出口 IP 已报备并在 `source_ips`
- [ ] 联系方式双向可达（心跳已发、对方已回）
- [ ] 数据处理策略与留存期书面确认
- [ ] 停止开关与回滚演练过一次
- [ ] checkpoint 模板就位

```bash
# 差集 + 证书归属交叉验证
comm -23 <(sort -u "$ENG/scope/in-scope.txt") <(sort -u "$ENG/scope/exclusions.txt") > "$ENG/scope/effective.txt"
wc -l "$ENG/scope/"{in-scope,exclusions,effective}.txt
openssl s_client -connect [目标]:443 -servername [域名] </dev/null 2>/dev/null | openssl x509 -noout -subject -ext subjectAltName
whois [目标IP] | grep -iE 'orgname|netname|country' | head -5
# 预期：三个行数满足 effective = in-scope - exclusions；证书主体与 whois 组织同源
```

## 14 判据

| 对象 | 成功判据 | 失败信号 |
|---|---|---|
| 范围可执行 | `effective.txt` >0 且每个目标判为 in-scope | 有目标匹配不上或命中排除项 |
| 时窗可执行 | 守卫 `ALLOW` 且剩余小时 >0 | `DENY` 或退出码 3 |
| 通道可用 | 心跳 200 且对方回执 | 超时/4xx/5xx 或 30 分钟无回执 |
| 数据合规 | 掩码后真实手机号/邮箱计数 0 | `grep -cE '1[3-9][0-9]{9}'` >0 |
| 审计完整 | 每条主动命令在 `audit.tsv` 有对应行 | 有命令无日志 |
| 停止可控 | STOP 后 60 秒内长任务全退 | 仍有扫描器在跑 |
| 证据可验 | `sha256sum -c` 全 OK | 出现 `FAILED` |

## 15 常见坑

1. 只拿到口头授权就开扫：事后举证范围时缺依据，责任全在测试方。先落 PDF。
2. 用 `*.example.com` 却没做归属验证：泛解析把第三方 SaaS 拉进来，扫描即越界。
3. 出口 IP 没报备：目标 WAF 直接封 IP 并告警，客户以为被攻击。
4. 扫描器默认并发扫 P0：`nmap -T4` + 默认 nuclei 模板能打挂老设备，尤其边界 SSL-VPN。
5. 高危命中后继续扫同资产：日志被冲、服务被打挂，证据链断，通报说不清。
6. proot 内 `su` 当真 root：raw socket/`iptables` 全失败，扫描结果失真。
7. 掩码只做手机号：身份证、银行卡、邮箱漏掩，报告带出真实 PII。
8. 留存期到点没销毁：凭据长期躺在手机上，手机丢失等于客户被二次入侵。
9. 停止开关只在主脚本检查：nuclei/ffuf 子进程继续跑，误伤扩大。
10. checkpoint 只写进度不写阻塞：下一个人重复踩同一个坑。
11. 证明文件（webshell/上传文件）忘了删：客户环境留后门，验收直接失败。
12. 时间戳全用本地时区：跨时区客户对不上日志，取证时被质疑。
