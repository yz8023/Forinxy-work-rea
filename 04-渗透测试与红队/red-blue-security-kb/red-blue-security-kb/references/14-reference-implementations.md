# 14 · 参考实现与工具落地（红蓝队）

本文件解决：**正文提到的工具/规则/靶场，去哪个仓库拿、怎么装、装完怎么验证、版本错配怎么排查。**
下表所有仓库 URL 均已连通性核验（HTTP 200）。

## 0 使用纪律

1. 先读仓库 README 的版本要求再 clone；「跑不通」的第一原因永远是把旧版工具配了新版模板。
2. 任何 Exploit 先在本地靶场复现，再对授权目标执行；靶场里也要留命令与输出。
3. 仓库地址只作参考，**证据只能是你在目标上抓到的请求/响应**。
4. 工具放在 `workspace/tools/`，版本写进报告；同一项目不同版本用目录区分（`nuclei-v3.1.10/`）。

## 1 攻击面与扫描

| 用途 | 仓库 | 安装 | 版本注意 | 一条验证命令 |
|---|---|---|---|---|
| 指纹/漏洞模板引擎 | https://github.com/projectdiscovery/nuclei | `go install github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest` | v3 起模板签名校验，旧模板需 `-duc` | `nuclei -version` 与 `nuclei -tl \| head` |
| 模板库 | https://github.com/projectdiscovery/nuclei-templates | `nuclei -update-templates` | 模板与引擎大版本对齐 | `nuclei -t http/cves/ -l targets.txt -severity critical` |
| 目录/参数/ID 枚举 | https://github.com/ffuf/ffuf | `go install github.com/ffuf/ffuf/v2@latest` | v2 参数名与 v1 有差异（`-fc` 语义） | `ffuf -w wl.txt -u https://t/FUZZ -mc all -fs 0` |
| 字典 | https://github.com/danielmiessler/SecLists | `git clone --depth 1` | 体积大，按需取子目录 | `ls SecLists/Discovery/Web-Content \| head` |
| 载荷速查 | https://github.com/swisskyrepo/PayloadsAllTheThings | `git clone --depth 1` | 区分「可执行」与「待验证」段落 | 打开 `SQL Injection/README.md` 对目标结构 |
| SQLi | https://github.com/sqlmapproject/sqlmap | `git clone --depth 1` | 1.7+ 需 Python3；`--tamper` 名字大小写敏感 | `sqlmap -u "https://t/?id=1" --batch --level=2` |
| 云原生逃逸面 | https://github.com/cdk-team/CDK | 容器内 `./cdk` | 需匹配 musl/glibc | `./cdk eva --help` |
| 云配置审计 | https://github.com/nccgroup/ScoutSuite | `pip install scoutsuite` | 各云 SDK 版本要新 | `scout aws --profile x --report-dir out` |

Android/ETA 差异：`nuclei`/`ffuf` 可用 Go 交叉编译出 arm64 二进制直接跑；`sqlmap` 在 proot 内 pip 安装；`SecLists` 只取用到的子目录，避免几十万小文件拖慢 `grep_files`。

## 2 口令与凭据

| 用途 | 仓库 | 安装 | 版本注意 | 一条验证命令 |
|---|---|---|---|---|
| GPU/CPU 破解 | https://github.com/hashcat/hashcat | `apt install hashcat` | 模式号随版本变化，`-m 13100` 为 Kerberoast TGS | `hashcat -I` 看设备 |
| 在线喷洒 | https://github.com/ropnop/kerbrute | `go install` | 需先确认锁定阈值 | `kerbrute userenum -d corp.local users.txt` |
| Windows 凭据提取 | https://github.com/gentilkiwi/mimikatz | 远端 Windows 执行 | 需匹配 x86/x64 与 AV | `privilege::debug` + `sekurlsa::logonpasswords` |
| 票据操作 | https://github.com/GhostPack/Rubeus | 远端编译/现成二进制 | .NET 版本对齐 | `Rubeus.exe kerberoast /outfile:tgs.txt` |
| 多协议利用 | https://github.com/fortra/impacket | `pip install impacket` | 0.11+ 改了部分脚本名与参数 | `python -m impacket.examples.secretsdump -h` |

判据：`hashcat` 显示 `Status...Cracked` 才算拿到明文；喷洒只看「有效账号」列表，不做进一步尝试即为越界。

## 3 AD 与横向

| 用途 | 仓库 | 安装 | 版本注意 | 一条验证命令 |
|---|---|---|---|---|
| 攻击图 | https://github.com/BloodHoundAD/BloodHound | 客户端 + SharpHound 采集器 | CE 版与 legacy 数据格式不通用 | `bloodhound-python -c All -d corp.local -u u -p p --zip` |
| 投毒/中继 | https://github.com/lgandx/Responder | `git clone` | 与 `ntlmrelayx` 抢端口，先 `-d` | `responder -I eth0 -A -v`（先分析模式） |
| 用户名枚举 | https://github.com/ropnop/kerbrute | Go 编译 | 见上 | `kerbrute userenum` |
| ADCS 滥用 | https://github.com/ly4k/Certipy | `pip install certipy-ad` | 4.x 改名 certipy-ad | `certipy find -u u@corp -p p -dc-ip 10.0.0.5 -vulnerable` |
| 隧道 | https://github.com/nicocha30/ligolo-ng | 双端二进制 | 内核要求 tun，Android 侧需 root | `ligolo-ng -selfcert` + `ifconfig ligolo` |
| 常用 .NET 工具集 | https://github.com/Flangvik/SharpCollection | `git clone` | 按 .NET Framework 版本选目录 | `ls NetFramework_4.7.2_Any \| head` |

## 4 C2 与后渗透

| 用途 | 仓库 | 安装 | 版本注意 | 一条验证命令 |
|---|---|---|---|---|
| 现代 C2 | https://github.com/BishopFox/sliver | 官方 release | 服务端/客户端版本必须一致 | `sliver-server` → `mtls` → `sessions` |
| 隧道 | https://github.com/nicocha30/ligolo-ng | 同上 | 同上 | `ligolo-ng proxy -selfcert` |
| 免杀检测研究 | https://github.com/gtworek/PSBits | `git clone` | 仅本地检测研究用 | 逐条对照自家 EDR 规则命中 |

## 5 检测与响应

| 用途 | 仓库 | 安装 | 版本注意 | 一条验证命令 |
|---|---|---|---|---|
| 通用检测规则 | https://github.com/SigmaHQ/sigma | `git clone` + `sigma-cli` | 规则 schema 随版本升级 | `sigma check rules/` |
| 原子测试 | https://github.com/redcanaryco/atomic-red-team | `pip install atomic-operator` | atomics 与平台版本对齐 | `atomic-operator run -a T1003.001` |
| 对抗模拟 | https://github.com/mitre/caldera | `pip install -r requirements` | 4.x 插件目录结构变化 | `python server.py --insecure` |
| EVTX 狩猎 | https://github.com/WithSecureLabs/chainsaw | 官方 release | 需 .NET 运行时 | `chainsaw hunt evtx/ -s sigma/ --mapping mappings/sigma-event-logs-all.yml` |
| 流量分析栈 | https://github.com/cisagov/Malcolm | docker compose | 需大量内存 | `docker compose up` 后看 OpenSearch |
| 内存取证 | https://github.com/volatilityfoundation/volatility3 | `pip install volatility3` | 2→3 插件名变化（`windows.malfind`） | `vol -f mem.raw windows.info` |
| 战术知识库 | https://attack.mitre.org/ | — | 版本号写进报告（v14/v15） | 按 technique ID 核对战术归属 |

## 6 ATT&CK Navigator layer 最小可用示例

```json
{
  "name": "engagement-2026-11",
  "versions": { "attack": "15", "navigator": "5.1.0", "layer": "4.5" },
  "domain": "enterprise-attack",
  "description": "本次演练覆盖与命中的技术",
  "techniques": [
    { "techniqueID": "T1595", "score": 100, "color": "#ff6666", "comment": "主动扫描，已命中" },
    { "techniqueID": "T1078", "score": 60, "color": "#ffd966", "comment": "有效账号，部分命中" },
    { "techniqueID": "T1003.001", "score": 0, "color": "#8ecae6", "comment": "已部署检测，未触发" }
  ],
  "gradient": { "colors": ["#8ecae6", "#ffd966", "#ff6666"], "minValue": 0, "maxValue": 100 }
}
```

生成方式：`scripts/mitre_coverage.py --findings findings.csv --navigator layer.json`，产物可直接拖进 Navigator。

## 7 外部数据源与查询入口

| 数据 | 入口 | 备注 |
|---|---|---|
| 证书透明 | `https://crt.sh/?q=%25.<domain>&output=json` | 子域最快来源，注意泛解析噪声 |
| 资产测绘 | Shodan / Censys / FOFA / Hunter / Quake | 语法不同，正文给的是通用字段名 |
| 漏洞情报 | NVD、厂商公告、GitHub Advisory | CVE 以 NVD 的 CVSS 向量为准 |
| 代码泄露 | GitHub 搜索 `org:<org> (password OR secret OR token)` | 命中后本地 `gitleaks`/`trufflehog` 复核 |

## 8 Android / ETA 侧落地清单

```bash
pkg install -y python git golang nmap openssl-tool jq
pip install requests dnspython
go install github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest
go install github.com/projectdiscovery/httpx/cmd/httpx@latest
go install github.com/ffuf/ffuf/v2@latest
```

| 能力 | 本机直跑 | 需 proot | 需远端 |
|---|---|---|---|
| 子域/证书透明/DNS | ✅ | — | — |
| HTTP 指纹、nuclei、ffuf | ✅ | — | — |
| nmap SYN 扫描 | 需 root | ✅ `-sT` | — |
| sqlmap/hydra/impacket | — | ✅ | — |
| BloodHound 采集、C2 服务端 | — | — | ✅ |

## 9 常见故障排查

| 现象 | 根因 | 处理 |
|---|---|---|
| `nuclei` 报模板签名错误 | 模板版本旧于引擎 | `nuclei -update-templates`，或临时 `-duc` 并记录 |
| `responder` 与 relay 互相抢 445 | 两者都在应答 SMB | `Responder.conf` 关 `SMB/HTTP`，或加 `-d` |
| `certipy find` 报 RPC 超时 | 走不到 DC 的 135/445 | 换 `-ns`/`-dc-ip`，或经隧道 |
| `chainsaw` 无命中但证据在 | Sigma 映射文件不匹配字段 | 换 `mappings/` 下对应产品映射 |
| `vol3` 插件不存在 | 2.x 插件名 | 用 `windows.malfind` 这类新命名 |

## 10 版本锁定建议

把下列内容写进报告附录，后续复盘才能复现：`nuclei -version`、`sqlmap --version`、`impacket` 的 git commit、`certipy` 版本、`Sysmon` 配置版本、`Sigma` 规则库 commit、`ATT&CK` 版本号。
## 11 首次上手流水线（照抄可跑）

### 11.1 一次外部侦察从 0 到攻击面 CSV

```bash
# 1) 子域（被动）
subfinder -d example.com -silent > subs.txt
# 2) 存活与指纹
httpx -l subs.txt -silent -tech-detect -title -status-code -json -o httpx.jsonl
# 3) 端口（有 root 才用 -sS）
nmap -iL subs.txt -Pn -sS -p- --min-rate 1000 -oX scan.xml
# 4) 归一化
python3 scripts/recon_normalize.py -i scan.xml -i httpx.jsonl -o surface.csv
# 5) 模板快筛
nuclei -l subs.txt -severity critical,high -jsonl -o nuclei.jsonl
python3 scripts/recon_normalize.py -i nuclei.jsonl -o surface2.csv
```

### 11.2 AD 三件套（有普通域账号）

```bash
bloodhound-python -d corp.local -u user -p 'Passw0rd' -ns 10.0.0.5 -c All --zip
certipy find -u user@corp.local -p 'Passw0rd' -dc-ip 10.0.0.5 -vulnerable
GetUserSPNs.py corp.local/user:'Passw0rd' -dc-ip 10.0.0.5 -request -outputfile tgs.txt
```

### 11.3 云凭证到手后的第一小时

```bash
aws sts get-caller-identity
aws iam list-attached-user-policies --user-name "$(aws sts get-caller-identity --query Arn --output text | cut -d/ -f2)"
scout aws --report-dir scout-out
trivy aws --region ap-northeast-1 --severity HIGH,CRITICAL
```

### 11.4 事件响应首个时间线

```bash
log2timeline.py --storage-file case.plaso evidence/
psort.py -o timeline.csv -w case.plaso "date > '2026-11-01'"
# 快速看可疑进程
vol -f mem.raw windows.malfind
vol -f mem.raw windows.netscan | head -50
```

### 11.5 一条检测规则的上线流程

```bash
# 1) 写规则（Sigma）
vim rules/susp_lsass_access.yml
# 2) 语法检查
sigma check rules/susp_lsass_access.yml
# 3) 转换到目标平台
sigma convert -t splunk rules/susp_lsass_access.yml
# 4) 原子测试触发
atomic-operator run -a T1003.001
# 5) 观察命中，核对误报，再上线
```

## 12 与 Eta 工具链的衔接

| Agent 工具 | 本库用法 |
|---|---|
| `terminal` | 跑上面所有命令；长任务转 `terminal_job` |
| `terminal_daemon` | 起 `sliver-server`、`nginx` 重定向器、MCP 桥 |
| `web_search` / `fetch_url` | 查 CVE 细节、厂商公告、指纹特征 |
| `browser_use` | 需要登录态的后台（Jenkins/Confluence 管理面） |
| `scripts/recon_normalize.py` | 所有扫描结果的统一入口 |
| `scripts/mitre_coverage.py` | 报告出稿前统一打映射 |

结论：工具版本、安装命令、验证命令、故障排查、上手流水线都在本文件；正文里出现的每个工具都能在这里找到落地方式。

## 13 报告附录：环境快照脚本

复现结论的前提是环境可还原。交付前把这个脚本的输出贴进报告附录：

```bash
{
  echo "## 采集时间: $(date -Iseconds)"
  echo "## 主机: $(uname -a)"
  echo "## nuclei: $(nuclei -version 2>&1 | head -1)"
  echo "## httpx: $(httpx -version 2>&1 | head -1)"
  echo "## ffuf: $(ffuf -V 2>&1 | head -1)"
  echo "## sqlmap: $(sqlmap --version 2>&1 | head -1)"
  echo "## impacket: $(python3 -c 'import impacket;print(impacket.__version__)' 2>&1)"
  echo "## certipy: $(certipy --version 2>&1 | head -1)"
  echo "## ATT&CK: v15 (enterprise)"
} > env-snapshot.txt
sha256sum env-snapshot.txt
```

字段要求：工具名 + 版本 + 采集时间 + 主机信息 + ATT&CK 版本。缺任何一项，报告就不能作为复盘依据。

## 14 术语对照（避免报告里中英混用产生歧义）

| 缩写 | 全称 | 本库中的含义 |
|---|---|---|
| RoE | Rules of Engagement | 交战规则，授权与禁止动作的书面约定 |
| BOLA | Broken Object Level Authorization | 对象级越权，IDOR 的 API 版本说法 |
| SSRF | Server-Side Request Forgery | 服务端请求伪造，常打云元数据 |
| ADCS | Active Directory Certificate Services | AD 证书服务，ESC1-ESC8 的宿主 |
| RBCD | Resource-Based Constrained Delegation | 基于资源的约束委派，常作提权跳板 |
| DCSync | — | 借目录复制权限拉取哈希 |
| OPSEC | Operational Security | 行动安全，控制留痕与暴露面 |
| MTTD/MTTR | Mean Time To Detect/Respond | 平均发现/响应时间 |
