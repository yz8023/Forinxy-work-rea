# 02 · 侦察与攻击面测绘（Recon & Attack Surface Mapping）

解决什么问题：从「一个域名」扩到「可打资产清单 + 每台的服务/版本/技术栈/归属/优先级」，产出能直接喂给漏洞匹配阶段的 CSV/JSON。
什么时候读：进入 recon 阶段、拿到新根域、需要重新测绘、报告里要写资产面统计时。

## 0 目录与产物

```bash
export ENG="/data/data/io.github.mangi.eta/files/workspace/eng/$(date +%Y%m%d)-[客户代号]"
export R="$ENG/recon"; mkdir -p "$R"/{subs,ports,http,tech,cloud,osint,raw}
export ROOT="[根域名]"; echo "$R $ROOT"        # 预期：两个路径回显，后续全部用 $R 前缀
```

| 阶段 | 产物 | 关键字段 |
|---|---|---|
| 子域 | `subs/all.txt` | fqdn, source, first_seen |
| 存活 | `http/alive.json` | url, status, title, tech, cdn |
| 端口 | `ports/ports.csv` | host, ip, port, service, version |
| 技术栈 | `tech/tech.jsonl` | url, server, framework, cms, lang |
| 云 | `cloud/buckets.txt` | provider, bucket, permission |
| 人员 | `osint/people.csv` | name, email, source, confidence |

## 1 ASN / WHOIS / 反查

```bash
# 1.1 注册信息与 NS（NS 常暴露云厂商）
whois "$ROOT" | grep -iE 'registrar:|creation date|name server|registrant organization' | head -12
# 预期：注册商、创建日期、2-4 条 NS，如 ns1.cloudflare.com

# 1.2 IP 归属与 ASN
whois -h whois.cymru.com " -v 203.0.113.10" | tail -3
# 预期：64500 | 203.0.113.10 | 203.0.113.0/24 | CN | apnic | 2020-01-01 | ACME-AS

# 1.3 同 ASN 网段（只查 BGP，不当可打范围）
curl -s "https://api.bgpview.io/asn/64500/prefixes" | jq -r '.data.ipv4_prefixes[].prefix' | head -20

# 1.4 同 IP 上的其他站点（共享托管线索）
curl -s "https://api.hackertarget.com/reverseiplookup/?q=203.0.113.10"
# 预期：一行一个域名；返回 API count exceeded 即被限速，换时段
```

判据：证书 CN/SAN 与 whois 组织指向同一主体才算归属确认；指向 CDN/第三方 SaaS 的资产标 `third-party`，移出主动测试集。

## 2 子域枚举

```bash
# 2.1 被动源全集
subfinder -d "$ROOT" -all -recursive -silent -o "$R/subs/subfinder.txt"; wc -l "$R/subs/subfinder.txt"

# 2.2 证书透明（能挖到已下线子域，常比 subfinder 多 20-60%）
curl -s "https://crt.sh/?q=%25.$ROOT&output=json" \
  | jq -r '.[].name_value' | tr ',' '\n' | sed 's/\*\.//' | sort -u > "$R/subs/crtsh.txt"

# 2.3 amass 被动（慢，后台跑）
amass enum -passive -d "$ROOT" -o "$R/subs/amass.txt" &

# 2.4 主动爆破（注意速率）
dnsx -d "$ROOT" -w /root/wordlists/subdomains-top1m.txt -r 1.1.1.1,8.8.8.8 \
  -t 100 -silent -resp -o "$R/subs/brute.txt"
# 预期：www.$ROOT [A] [1.2.3.4] 形式，行数即命中数

# 2.5 合并去重 + 解析
cat "$R/subs/"{subfinder,crtsh,amass,brute}.txt 2>/dev/null | sed 's/^\*\.//' \
  | tr 'A-Z' 'a-z' | grep -E "^[a-z0-9._-]+\.$ROOT$" | sort -u > "$R/subs/all.txt"
dnsx -l "$R/subs/all.txt" -a -resp -silent -o "$R/subs/resolved.txt"
# 预期：resolved 为 all 的 30%-70%，未解析的多为历史子域，留档不扫
```

判据：`all.txt` ≥ 客户自报资产数 ×1.5，且覆盖 www/api/mail/vpn/admin。达不到就补 `chaos`、`github-subdomains`、Shodan `hostname:` 查询。

## 3 被动 DNS 与泛解析

```bash
# 3.1 历史解析（找迁走但仍留 DNS 的旧 IP）
curl -s "https://api.hackertarget.com/hostsearch/?q=$ROOT"
# 预期：sub.$ROOT,1.2.3.4 形式 CSV

# 3.2 泛解析检测（爆破前必做）
dig +short "random-$RANDOM.$ROOT" A
# 预期：空=无泛解析，爆破可信；有值=泛解析，爆破结果须与该 IP 对比剔除
```

判据：泛解析存在时，`brute.txt` 中解析到泛解析 IP 的行全部丢弃，否则资产表被污染。

## 4 端口与服务发现

root 差异：`-sS`/`-O`/`-sU` 需 root；无 root 只能 `-sT`，`-O` 失效。proot 内 raw socket 受限，真 root 扫描须退出 proot 用宿主 `su`。

```bash
# 4.1 root 判定
id -u; su -c 'id -u' 2>/dev/null      # 预期：0 或非 0；非 0 全部改用 -sT

# 4.2 全端口发现（root）
su -c "nmap -sS -Pn -p- --min-rate 2000 --max-retries 2 -T4 -oG '$R/ports/all.gnmap' 203.0.113.10"

# 4.3 全端口发现（无 root，耗时约 2-3 倍）
nmap -sT -Pn -p- --min-rate 800 --max-retries 2 -T4 -oG "$R/ports/all.gnmap" 203.0.113.10

# 4.4 naabu 快速端口（可与 nmap 交叉验证，支持 CDN 剔除）
naabu -host 203.0.113.10 -p - -top-ports 1000 -rate 1000 -cdn -silent -o "$R/ports/naabu.txt"
# 预期：主机:端口，如 203.0.113.10:8443

# 4.5 服务与版本精扫
nmap -sV -Pn --version-all -p 22,80,443,8080,8443,3389 \
  --script=banner,http-title,http-headers,ssl-cert -oN "$R/ports/svc-$ROOT.txt" 203.0.113.10
# 预期：8080/tcp open http Apache Tomcat 9.0.31

# 4.6 系统识别（仅 root）
su -c "nmap -O --osscan-guess -Pn -p 22,445,3389 203.0.113.10" | grep -A2 'OS details'

# 4.7 批量：按 100 个 IP 分批扫常用端口，产出资产面主表
awk '{print $2}' "$R/subs/resolved.txt" | tr -d '[]' | sort -u > "$R/subs/ips.txt"
split -l 100 "$R/subs/ips.txt" "$R/tmp/ipchunk-"
for f in "$R"/tmp/ipchunk-*; do nmap -sT -Pn --open -T4 -iL "$f" -oG "$f.gnmap" \
  -p 21,22,80,443,445,1433,3306,3389,6379,7001,8080,8443,9200; done
```

判据：核心资产端口覆盖完整；出现 6379/9200/2375/6443/2379 等数据面端口即标红进优先级表。

## 5 技术栈指纹

```bash
# 5.1 httpx 批量存活 + 技术栈 + CDN
httpx -l "$R/subs/all.txt" -ports 80,443,8080,8443,3000,9000 -status-code -title \
  -tech-detect -cdn -web-server -json -silent -threads 50 -o "$R/http/alive.json"
jq -r '[.url,.status_code,(.tech//[]|join("|")),(.cdn_name//"-")]|@tsv' "$R/http/alive.json" | head -20

# 5.2 whatweb 深度指纹
whatweb -a 3 --color=never "https://www.$ROOT" | head -5
# 预期：HTTPServer[nginx/1.18.0], PHP[7.4.3], WordPress[6.2]

# 5.3 nuclei 技术识别模板
nuclei -l "$R/subs/all.txt" -jsonl -silent -rl 50 -t http/technologies/ -o "$R/tech/tech.jsonl"
jq -r '[.host,.info.name]|@tsv' "$R/tech/tech.jsonl" | sort -u | head -20

# 5.4 响应头判读（最快确认中间件）+ WAF 探测
curl -sI -m 10 "https://www.$ROOT" | grep -iE 'server|x-powered-by|via|x-aspnet|x-generator|set-cookie'
curl -s -m 10 -o /dev/null -w '%{http_code} %{time_total}\n' "https://www.$ROOT/?id=1%27%20or%201=1--"
# 预期：403 或耗时 >2s 说明 WAF 在拦
```

| 指纹 | 判定 | 后续动作 |
|---|---|---|
| `Apache-Coyote/1.1` | Tomcat | AJP 8009、PUT 8080、manager 弱口令 |
| `X-Powered-By: PHP/x` | PHP | phpinfo、LFI、上传 |
| `X-AspNet-Version` | IIS/.NET | ViewState、`/trace.axd`、`elmah.axd` |
| `X-Application-Context` | Spring Boot | `/actuator/env`、`/actuator/heapdump` |
| `grafana_session` | Grafana | `/api/login/ping`、CVE-2021-43798 |
| `_gitlab_session` | GitLab | `/users/sign_up`、版本页 |
| `JSESSIONID` | Java 容器 | Shiro、Session 反序列化 |

判据：每个存活站点至少拿到 `server` 或一个 `tech` 标签；全空说明被 CDN 挡，手工 `curl -I` 复核。

## 6 云资产

桶命名规律：`公司`、`公司-备份`、`公司-prod`、`公司-assets`、`项目-env`、`公司-日志`、`公司-www`。

```bash
# 6.1 S3 桶权限判定
for b in acme acme-backup acme-prod acme-assets acme-logs acme-www acme-dev; do
  printf '%-16s ' "$b"; curl -s -o /dev/null -w '%{http_code}\n' "https://$b.s3.amazonaws.com/"; done
# 预期：200=公开可列；403=存在需鉴权；404=不存在

# 6.2 确认真的可列（只看首页 200 不算泄露）
curl -s "https://acme-assets.s3.amazonaws.com/?list-type=2&max-keys=5" | grep -oE '<Key>[^<]+</Key>' | head -5

# 6.3 其他云
curl -s -o /dev/null -w 'oss:%{http_code}\n' "https://acme.oss-cn-hangzhou.aliyuncs.com/?max-keys=5"
curl -s -o /dev/null -w 'cos:%{http_code}\n' "https://acme-1250000000.cos.ap-guangzhou.myqcloud.com/"
curl -s -o /dev/null -w 'blob:%{http_code}\n' "https://acme.blob.core.windows.net/?comp=list"

# 6.4 元数据接口（拿到 SSRF/shell 后第一件事）
curl -s -m 3 http://169.254.169.254/latest/meta-data/iam/security-credentials/            # AWS
curl -s -m 3 -H 'Metadata-Flavor: Google' http://169.254.169.254/computeMetadata/v1/      # GCP
curl -s -m 3 -H 'Metadata:true' 'http://169.254.169.254/metadata/instance?api-version=2021-02-01'
# 预期：AWS 返回角色名；GCP 返回 project/instance；Azure 返回 JSON；全超时=不在云上或被禁
```

判据：`200` + `<ListBucketResult>`/`EnumerationResults` = 云存储泄露（P1）；元数据接口可达 = SSRF 可提权到云凭据（P1）。

## 7 搜索引擎 dork

```text
# Google
site:example.com
site:*.example.com -www
site:example.com intitle:index of
site:example.com inurl:admin | inurl:login | inurl:signin
site:example.com filetype:pdf
site:example.com ext:sql | ext:bak | ext:zip | ext:tar.gz
site:example.com "index of /" "backup"
site:example.com inurl:api/v1 -inurl:docs
site:github.com "example.com" password
site:pastebin.com "example.com"
"example.com" ext:env
"example.com" "AKIA"

# Bing（对中文站点与 inurl 更友好）
site:example.com intitle:"后台管理"
site:example.com inurl:upload
ip:203.0.113.10

# Yandex（目录索引命中率高）
site:example.com intitle:"index of"
host:example.com
```

```text
# 可粘贴 URL 模板
https://www.google.com/search?q=site%3Aexample.com+intitle%3A%22index+of%22&num=100
https://www.google.com/search?q=site%3Aexample.com+ext%3Asql+OR+ext%3Abak&num=100
https://www.bing.com/search?q=site%3Aexample.com+inurl%3Alogin&count=50
https://yandex.com/search/?text=site%3Aexample.com+intitle%3A%22index+of%22
```

执行方式：每条 dork 用 `fetch_url` 或 `browser_use` 发，间隔 30-90s。判据：命中「目录索引 / 备份文件 / `.env` / `.git`」→ 高危候选；仅登录页 → 记资产。

## 8 GitHub dork 与密钥扫描

```text
org:acme "password"
org:acme filename:.env
org:acme filename:config.json "secret"
"example.com" "BEGIN RSA PRIVATE KEY"
"example.com" "AKIA"
"example.com" path:.github/workflows "secrets."
```

```bash
# 8.1 克隆组织全部仓库（含历史）
gh repo list acme --limit 200 --json nameWithOwner -q '.[].nameWithOwner' > "$R/osint/repos.txt"
while read r; do git clone --mirror "https://github.com/$r" "$R/osint/$(basename $r).git" 2>/dev/null; done < "$R/osint/repos.txt"

# 8.2 gitleaks 扫历史（能命中已删除提交）
gitleaks detect --source "$R/osint/acme-api.git" --report-format json \
  --report-path "$R/osint/gitleaks.json" --no-banner
jq -r '.[]|[.RuleID,.File,.Commit]|@tsv' "$R/osint/gitleaks.json" | head -10

# 8.3 trufflehog 验证型（会实际校验密钥有效性）
trufflehog git "file://$R/osint/acme-api.git" --only-verified --json 2>/dev/null \
  | jq -r '[.DetectorName,.Verified]|@tsv' | head -10
# 预期：AWS	true —— 密钥有效，按 P1 通报
```

判据：`--only-verified` 出现 `true` 立即通报；未验证命中记 P2 人工复核。

## 9 人员 OSINT

```bash
# 9.1 邮箱/主机/员工名
theHarvester -d "$ROOT" -b bing,duckduckgo,crtsh -l 300 -f "$R/osint/harvester"
jq -r '.emails[]?' "$R/osint/harvester.json" 2>/dev/null | sort -u | head -20

# 9.2 邮箱格式推断（拿一个推全体）
printf '%s\n' "zhang.san" "zhangsan" "z.san" "zhang_san" | sed 's/$/@acme.example.com/'

# 9.3 用户名跨平台存在性
sherlock zhangsan --timeout 10 --print-found -o "$R/osint/sherlock.txt" 2>/dev/null

# 9.4 手机号归属（仅授权号码）
phoneinfoga scan -n "+8613800001111" 2>/dev/null | head -20

# 9.5 员工 SaaS 注册面（推断 SSO 与内部系统）
holehe zhangsan@acme.example.com --only-used 2>/dev/null | head -20
# 预期：[+] github.com 等已注册站点
```

判据：≥3 个有效企业邮箱 + 至少 1 个可登录入口（VPN/邮箱/OA）→ 可作口令喷洒候选面（需 RoE 批准）；社工类只留档不执行。

## 10 结果归一化

| 字段 | 类型 | 来源 | 说明 |
|---|---|---|---|
| `fqdn` | string | subs/* | 完整域名 |
| `ip` | string | dnsx -a | 解析 IP |
| `port` | int | nmap/naabu | 端口 |
| `proto` | string | nmap | tcp/udp |
| `service` | string | nmap -sV | 服务名 |
| `product`/`version` | string | nmap -sV | 产品与版本 |
| `url` | string | httpx | 访问 URL |
| `status` | int | httpx | HTTP 状态 |
| `title` | string | httpx | 页面标题 |
| `tech` | string | httpx/nuclei | `\|` 分隔 |
| `cdn` | string | httpx -cdn | 厂商或 `-` |
| `source` | string | 自填 | 发现来源 |
| `first_seen` | date | 自填 | 首次发现 |
| `risk_tag` | string | 规则打标 | `data-plane`/`admin`/`vpn`/`normal` |

```bash
# 10.1 nmap 文本 → CSV（端口/服务/版本）
python3 - <<EOF
import re,csv
rows=[m.groups() for m in (re.match(r"(\d+)/tcp\s+open\s+(\S+)\s*(.*)",l) for l in open("$R/ports/svc-$ROOT.txt")) if m]
csv.writer(open("$R/ports/ports.csv","w",newline="")).writerows([("port","service","version"),*rows])
print(len(rows),"ports")
EOF

# 10.2 httpx JSON → CSV + risk_tag 打标
jq -r '[.url,.status_code,.title,(.tech//[]|join("|")),(.cdn_name//"-"),
  (if (.url|test("vpn|global-protect")) then "vpn"
   elif (.url|test("admin|manage|console|8080|8443")) then "admin"
   elif (.url|test(":6379|:9200|:2375|:6443|:2379")) then "data-plane"
   else "normal" end)]|@csv' "$R/http/alive.json" > "$R/http/alive.csv"
cut -d, -f7 "$R/http/alive.csv" | tr -d '"' | sort | uniq -c | sort -rn
# 预期：120 normal / 8 admin / 3 vpn / 1 data-plane
```

判据：`alive.csv` 无空 `risk_tag`；`ports.csv` 的 `version` 非空率 >70%（低了说明 `-sV` 被 WAF 干扰，重扫）。

## 11 速率限制与掩蔽

```bash
# 11.1 全局限速 + 随机 UA
httpx -l "$R/subs/all.txt" -rl 30 -random-agent -timeout 8 -retries 1 -silent -o /dev/null

# 11.2 代理轮换（每请求换出口）
export HTTP_PROXY="http://127.0.0.1:8080"; export HTTPS_PROXY="$HTTP_PROXY"
curl -s -m 10 -x "$HTTP_PROXY" https://ifconfig.me; echo      # 预期：代理出口 IP，与直连不同

# 11.3 随机延迟 + 封禁自检
for i in 1 2 3; do curl -s -o /dev/null -w '%{http_code} ' -m 6 "https://www.$ROOT/"; sleep 2; done; echo
for u in $(head -20 "$R/subs/all.txt"); do curl -s -o /dev/null -m 8 "https://$u/"; sleep 0.$((RANDOM%9+1)); done
# 预期：200 200 200 正常；403 429 403 即被封，换出口并降速 50%
```

判据：目标侧无 IP 封禁告警、无账号锁定、`nuclei` 无大量 `connection reset`。

## 12 判据汇总

| 阶段 | 成功判据 | 失败信号 | 处置 |
|---|---|---|---|
| 归属 | 证书主体与 whois 一致 | 指向 CDN/SaaS | 标 `third-party`，移出主动集 |
| 子域 | 去重后 ≥ 自报 ×1.5 | 0 行或全泛解析 | 换 chaos/Shodan/certspotter |
| 存活 | `alive.csv` ≥ 子域 20% | 全 000/超时 | 换出口、`-timeout 15` |
| 端口 | 核心资产覆盖完整 | 全 filtered | 确认云 WAF，改被动源查端口 |
| 指纹 | 每站点有 server 或 tech | 全空 | 手工 `curl -I` 复核 |
| 云 | 桶权限明确 | 全 403 无区分 | 换命名规律与 region |

## 13 从域名到攻击面清单：15 步

1. 建目录变量（第 0 节），确认 `$R` 可写。
2. `whois` + `openssl s_client` 取证书，判断自建/云/CDN。
3. 泛解析检测（3.2），记录泛解析 IP。
4. `subfinder -all -recursive` 拉被动子域。
5. `crt.sh` 拉全量 SAN，去 `*.` 前缀。
6. `amass enum -passive` 后台补。
7. `dnsx -w` 主动爆破，剔除泛解析命中。
8. 合并去重成 `all.txt`，`dnsx -a` 出 `resolved.txt`。
9. `httpx -tech-detect -cdn -json` 出 `alive.json`。
10. `whatweb -a 3` 对 `admin/vpn` 标签的 URL 逐个深指纹。
11. 端口：root `-sS`、无 root `-sT`，先全端口后 `-sV` 精扫。
12. 云面：桶枚举 + 元数据探测（有 SSRF/shell 时）。
13. 外部情报：三引擎 dork + GitHub 组织扫描 + gitleaks/trufflehog。
14. 人员面：theHarvester + holehe + 邮箱格式推断。
15. 归一化排序：`ports.csv`/`alive.csv` 按 `risk_tag` 排序，出「暴露面优先级表」。

## 14 常见坑

1. 泛解析没检测就爆破：字典每个词都「命中」，清单全是假资产。
2. `crt.sh` 返回 HTML 挑战页：`jq` 报 parse error，先 `curl -s ... | head -c 200` 确认，再换 certspotter。
3. 用 `-sS` 但没 root：nmap 报 `requires root privileges`，整个批量脚本全空。
4. proot 里跑 nmap：raw socket 受限，`-sS` 静默失败，改 `-sT` 或退出 proot 执行。
5. `-T4` 全端口扫边界设备：SSL-VPN 管理面直接打死。边界设备固定 `-T2` + `--max-rate 200`。
6. httpx 不跟 302：只看到 301，后台在 `Location` 里。加 `-follow-redirects` 或 `curl -IL`。
7. 扫 CDN 回源 IP：等于打第三方。先用 `-cdn` 与 whois 判归属。
8. GitHub 只搜代码不搜历史：密钥常在已删除提交，必须 `--mirror` + gitleaks。
9. dork 用 curl 直连：Google 返 429/验证码，改 `browser_use`。
10. 桶枚举只试 `company`：至少试 20 个 `company-env-purpose` 组合。
11. 归一化字段类型不一致：`tech` 有时数组有时字符串，统一 `//[]|join("|")`。
12. 没打 `risk_tag`：利用阶段靠人肉翻数百行 CSV，优先级全乱。
