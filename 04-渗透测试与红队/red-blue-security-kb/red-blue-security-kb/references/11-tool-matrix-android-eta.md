# 11 工具矩阵与 Android/ETA 落地

用途：把红蓝队工具在 Android ARM64 + Termux + proot 上分成「直跑 / proot / 远端」三档，给安装命令、隧道与 MCP 接入步骤、能耗与稳定性约束、任务分配表。

## 0. 环境基线

```bash
pkg update && pkg upgrade -y
pkg install -y python git curl wget openssh tmux jq unzip proot proot-distro
uname -m            # 期望 aarch64
getprop ro.product.cpu.abi   # 期望 arm64-v8a
termux-info | head -20
```

proot 环境（跑依赖复杂、需要完整 glibc 与 apt 的工具）：

```bash
pkg install -y proot-distro
proot-distro install debian
proot-distro login debian --shared-tmp
# 容器内
apt update && apt install -y python3 python3-pip git curl nmap nikto perl ruby build-essential
```

判据：`uname -m` 为 `aarch64` 且 `proot-distro login debian -- uname -a` 能返回 Debian 内核串，才算环境可用。

## 1. 分档原则

| 档位 | 判定条件 | 典型特征 |
|---|---|---|
| A 直跑 | 纯用户态、无 raw socket、有 arm64 预编译或可 go build | 单文件二进制、pip 包 |
| B proot | 需要完整 Linux 用户态（glibc、perl、java、复杂 Python 依赖） | apt 包、需要 `/proc` 完整视图 |
| C 远端 | 需要 raw socket、TUN/TAP、GPU、大内存、长时稳定 C2 | 嗅探、隧道、爆破集群、C2 server |

迁移方向永远是 C→B→A：先在远端验证可用，再尝试 proot 落地，最后找 arm64 原生替代。

## 2. 工具矩阵

| 工具 | 用途 | 档位 | 安装方式 | 备注 |
|---|---|---|---|---|
| nmap | 端口/服务识别 | A（connect）/ 需 root（SYN） | `pkg install nmap` | `-sT` 可用，`-sS` 需 root |
| masscan | 大网段快速扫描 | C | 远端 | 需 raw socket |
| hydra | 在线口令爆破 | B | proot `apt install hydra` | Termux 版常因 libssl 崩 |
| john | 离线口令破解 | A | `pkg install john` | CPU 慢，字典要精选 |
| hashcat | GPU 破解 | C | 远端（有 GPU） | Android 无 CUDA/OpenCL 稳定支持 |
| sqlmap | SQL 注入 | A | `pip install sqlmap` | 需 `python` + `requests` |
| nuclei | 模板化漏洞扫描 | A | `go install` 或下载 arm64 release | 首选 release 二进制 |
| ffuf | 目录/参数 fuzz | A | `go install github.com/ffuf/ffuf/v2@latest` | 并发调低防 OOM |
| gobuster | 目录爆破 | A | `go install github.com/OJ/gobuster/v3@latest` | 备选 ffuf |
| nikto | Web 服务器扫描 | B | proot `apt install nikto` | 依赖 perl 模块 |
| whatweb | 指纹识别 | B | proot `apt install whatweb` | ruby 依赖 |
| subfinder/httpx | 资产发现 | A | `go install` | 省电，适合手机长跑 |
| impacket | AD/SMB 协议套件 | B | proot `pip install impacket` | 需 krb5 与完整 python |
| netexec（原 crackmapexec） | 内网横向验证 | B | proot `pipx install netexec` | SMB/WinRM/LDAP |
| bloodhound-python | AD 关系采集 | B | proot `pip install bloodhound` | 输出 zip 交远端分析 |
| certipy | AD CS 滥用 | B | proot `pip install certipy-ad` | 依赖 impacket |
| responder | LLMNR/NBT-NS 投毒 | C | 远端 | 需 raw socket 与网卡混杂 |
| sliver | C2 框架 | C | 远端 server + arm64 implant | server 需长时稳定 |
| chisel | HTTP 隧道 | A | `go install github.com/jpillora/chisel@latest` | 单文件，最实用 |
| ligolo-ng | TUN 隧道 | C | 远端 | Android 无 `/dev/net/tun` |
| proxychains-ng | 代理链 | A | `pkg install proxychains-ng` | 配 chisel 用 |
| metasploit | 漏洞利用框架 | B | proot（官方脚本） | 启动慢、内存 1.5G+ |
| volatility3 | 内存取证 | B | proot `pip install volatility3` | 大镜像需 8G+ 内存 |
| yara | 规则扫描 | A | `pkg install yara` | 直跑最快 |
| binwalk | 固件/镜像解包 | B | proot `apt install binwalk` | 依赖 sasquatch 等 |
| radare2 | 逆向分析 | A | `pkg install radare2` | 交互式够用 |
| ghidra | 反编译 | C | 远端/PC | 需 JVM 与大内存 |
| apktool | APK 反编译 | B | proot `apt install apktool` | 需 java |
| jadx | DEX→Java | B | proot 下载 release + `openjdk-17` | 大 APK 需 2G 堆 |
| frida（client） | 动态插桩 | A | `pip install frida-tools` | 连本机或远端 |
| frida-server | 设备端注入 | 需 root | 下载对应 `android-arm64` 版本 | 架构/版本必须匹配 |
| objection | Frida 封装 | B | proot `pip install objection` | 依赖 frida-tools |
| tcpdump | 抓包 | 需 root | `pkg install tcpdump` | 与 VPN 冲突 |
| bettercap | 中间人 | C | 远端 | 需混杂模式 |
| mitmproxy | HTTP 拦截 | B | proot `pip install mitmproxy` | 证书要装到系统信任 |
| mobsf | APK 静态/动态分析 | C | 远端 docker | 资源占用大 |
| amass | 子域枚举 | A | `go install` | 耗电，限时跑 |
| wafw00f | WAF 识别 | A | `pip install wafw00f` | 轻量 |
| searchsploit | 本地漏洞库 | A | `pkg install exploitdb` | 离线可用 |
| sherlock | 用户名 OSINT | A | `pip install sherlock-project` | 需出网 |
| phoneinfoga | 手机号 OSINT | B | proot（Go 二进制） | 部分源需 API key |
| theHarvester | 邮箱/子域 OSINT | A | `pip install theHarvester` | 结果去重 |
| enum4linux-ng | SMB/NetBIOS 枚举 | B | proot | 依赖 impacket |
| sshuttle | 无 TUN 的 VPN 式转发 | B | proot `pip install sshuttle` | 需远端 root |

## 3. Termux 安装命令三类

### 3.1 `pkg install`（原生包，最省事）

```bash
pkg install -y nmap tcpdump yara radare2 john proxychains-ng exploitdb openssh tmux
pkg install -y apktool openjdk-17        # java 系工具的前置（proot 内也可）
pkg install -y binutils make clang       # 编译 go/c 依赖时用
```

### 3.2 `pip install`（Python 生态，注意别装到系统 python）

```bash
python -m pip install --upgrade pip wheel
pip install sqlmap requests beautifulsoup4
pip install frida-tools objection
pip install volatility3
pip install wafw00f theHarvester sherlock-project
# proot 内（依赖 glibc 的更稳）
proot-distro login debian -- bash -lc "pip install impacket netexec certipy-ad --break-system-packages"
```

### 3.3 `git clone` / `go install`（源码与 Go 二进制）

```bash
pkg install -y golang
export GOPATH=$HOME/go && export PATH=$PATH:$GOPATH/bin
go install github.com/ffuf/ffuf/v2@latest
go install github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest
go install github.com/jpillora/chisel@latest
# 模板与字典
git clone --depth 1 https://github.com/projectdiscovery/nuclei-templates ~/nuclei-templates
git clone --depth 1 https://github.com/danielmiessler/SecLists ~/SecLists
```

判据：`nuclei -version`、`ffuf -V`、`chisel -v` 三者都能输出版本号，说明 A 档工具链就绪。

## 4. 三个硬限制

### 4.1 nmap：SYN 扫描需 root

```bash
nmap -sT -Pn -p- --min-rate 800 10.0.0.5        # 无需 root，全连接扫描
nmap -sS -Pn -p 1-1000 10.0.0.5                  # 需要 root，否则报权限错误
nmap -sV -sC -Pn -p 22,80,443,445 10.0.0.5       # 服务识别（慢，耗电）
```

- Android 未 root 时无 `CAP_NET_RAW`，`-sS`/`-O`/`-sU` 用不了。
- 非 root 下用 `-sT` + `--min-rate` 提速度，代价是连接日志更明显。
- `-Pn` 必加：Android 网络下 ICMP 常被丢弃，否则主机被判 down。

### 4.2 tcpdump 与 VPN 冲突

```bash
su -c "tcpdump -i any -n -s0 -w /sdcard/cap.pcap 'port 80 or port 443'"
su -c "tcpdump -i wlan0 -n -A 'tcp port 8080'" | head -100
```

- 开启 VPN（含 Clash/代理类 App）后 `any` 抓到的是 `tun0` 上的流量，物理网卡侧看不到原始包。
- 若要抓真实链路，先关 VPN；若必须同时用代理，就在 `tun0` 上抓，并记住此时看不到 TCP 握手外的细节。
- Android 10+ 的应用流量可能绕过 `wlan0`，需要抓 `any` 并配合 `-Q in` 过滤方向。
- 写文件优先 `/sdcard/`，Termux 私有目录有配额且大文件易被清理。

### 4.3 frida-server 需匹配架构

```bash
# 设备侧
adb shell getprop ro.product.cpu.abi     # arm64-v8a
adb push frida-server-16.x.x-android-arm64 /data/local/tmp/fs
adb shell "su -c 'chmod 755 /data/local/tmp/fs && /data/local/tmp/fs -l 0.0.0.0:27042 &'"
# 主机侧
frida -H 192.168.1.20:27042 -f com.target.app --no-pause
```

- 架构必须 `arm64`（不是 `arm`），版本必须与 client 的 `frida` 包大版本一致，否则 `unable to connect`。
- 32 位 App 在 64 位系统上跑，需要 `frida-server` 32 位版本或 `--realm` 处理。
- 非 root 场景改用 gadget：把 `frida-gadget.so` 打进 APK 的 `lib/arm64-v8a/` 并 `System.loadLibrary`。

## 5. 远端靶机 SSH 隧道

```bash
# 1) 本地转发：把远端 8080 映射到手机 8080
ssh -N -L 8080:127.0.0.1:8080 kali@10.0.0.50
# 2) 动态转发（SOCKS5），配合 proxychains
ssh -N -D 1080 kali@10.0.0.50
echo 'socks5 127.0.0.1 1080' >> $PREFIX/etc/proxychains.conf
proxychains4 curl -s http://10.0.0.99/
# 3) 反向：让远端访问不到的资产经手机出网
ssh -N -R 9001:127.0.0.1:9001 kali@10.0.0.50
# 4) 保持连接（防 Android 杀后台）
ssh -N -o ServerAliveInterval=30 -o ServerAliveCountMax=3 -L 8080:127.0.0.1:8080 kali@10.0.0.50
```

判据：`curl --socks5 127.0.0.1:1080 http://10.0.0.99/` 返回目标页面，且 `ss -tnp | grep 1080` 有 ESTAB，隧道即通。

## 6. 把远端 Kali 能力通过 MCP 暴露给 Agent

### 6.1 远端准备一个最小 MCP server

```python
# /opt/mcp-shell/server.py  （远端 Kali）
import subprocess, shlex
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("kali-shell")
ALLOW = ("nmap", "nuclei", "ffuf", "sqlmap", "hydra", "impacket-", "netexec", "certipy")

@mcp.tool()
def run_command(cmd: str, timeout: int = 120) -> dict:
    """在 Kali 上执行命令，返回 stdout/stderr/exit。"""
    if not cmd.strip().startswith(ALLOW):
        return {"error": "command not in allowlist"}
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return {"code": p.returncode, "out": p.stdout[-8000:], "err": p.stderr[-4000:]}

@mcp.tool()
def list_sessions() -> list:
    """列出当前 tmux 会话，便于长任务跟踪。"""
    out = subprocess.run("tmux ls", shell=True, capture_output=True, text=True).stdout
    return [l for l in out.splitlines() if l.strip()]

if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="127.0.0.1", port=8765)
```

### 6.2 启动与隧道

```bash
# 远端
pip install "mcp[cli]"
tmux new -d -s mcp 'python /opt/mcp-shell/server.py'
ss -tlnp | grep 8765
# 手机侧建立隧道
ssh -N -L 8765:127.0.0.1:8765 kali@10.0.0.50 &
curl -s http://127.0.0.1:8765/mcp -H 'Accept: application/json' | head
```

### 6.3 Agent 侧注册（ETA 的 MCP 配置形态）

```json
{
  "mcpServers": {
    "kali": {
      "type": "http",
      "url": "http://127.0.0.1:8765/mcp",
      "timeout": 300,
      "description": "远端 Kali：扫描/利用/AD 工具"
    }
  }
}
```

### 6.4 落地顺序

1. 远端跑通 `run_command`，用 `nmap -sV 127.0.0.1` 自测。
2. 收紧白名单：只放真正需要的工具前缀，把 `rm`、外网 `curl`、`bash -i` 排除在外。
3. 手机侧隧道 + `curl` 探活。
4. Agent 注册 MCP，先用只读任务验证（`nmap` 扫本机）。
5. 加审计：每条命令写 `/var/log/mcp/audit.log`，含时间、命令、退出码。

判据：Agent 通过 MCP 成功执行 `nmap -sV` 并拿到结构化结果，且审计日志有对应记录，接入即完成。

## 7. 能耗与稳定性

| 问题 | 现象 | 处理 |
|---|---|---|
| 后台被杀 | 长任务跑一半断 | `termux-wake-lock`；设置里关电池优化；用 `tmux` |
| 热降频 | 扫描速率骤降 | 限并发（ffuf `-t 20`）、`nice -n 10`、避免边充电边跑 |
| 内存 OOM | proot 内 java/volatility 被杀 | 降堆 `-Xmx1g`；改用远端；`dumpsys meminfo` 看余量 |
| 存储配额 | 抓包/日志写满 | 输出到 `/sdcard/`，定期 `rm`；用 `du -sh` 监控 |
| SSH 断连 | 隧道静默失效 | `ServerAliveInterval=30`，配 `autossh` |
| DNS 异常 | 工具解析失败 | `pkg install dnsutils`；显式 `--dns-servers` |
| 时钟漂移 | 时间线错乱 | `pkg install ntpdate`，开工前同步一次 |

判据：连续 30 分钟扫描期间 `termux-wake-lock` 生效且 tmux 会话未断，视为稳定基线。

## 8. 任务分配表

| 任务 | Android 独立完成 | 需要远端 | 说明 |
|---|---|---|---|
| 单目标端口/服务识别 | ✅ `nmap -sT -sV` | — | 目标少、端口少 |
| 大网段发现 | — | ✅ masscan | raw socket + 带宽 |
| Web 目录 fuzz | ✅ ffuf（低并发） | 大字典时远端 | 手机 CPU 限并发 20 |
| 模板化漏洞扫描 | ✅ nuclei | 大规模时远端 | 模板更新耗流量 |
| SQL 注入验证 | ✅ sqlmap（单点） | 批量时远端 | `--batch --risk 2` |
| 在线口令爆破 | ⚠️ 小字典 | ✅ hydra/集群 | 手机易热降频 |
| 哈希破解 | ⚠️ 小字典 john | ✅ hashcat + GPU | 大空间必须远端 |
| AD 枚举/横向 | ⚠️ 只读查询 | ✅ impacket/netexec | 依赖复杂，proot 可跑但慢 |
| 隧道与代理 | ✅ chisel + proxychains | ligolo 需远端 | chisel 单文件最优 |
| 抓包分析 | ⚠️ 短时 tcpdump | ✅ 长时/高吞吐 | VPN 冲突见 4.2 |
| 内存取证 | ⚠️ 小镜像 | ✅ 大镜像 | 内存 8G+ 才稳 |
| 逆向（radare2） | ✅ 小样本 | Ghidra/IDA 远端 | 交互体验差但可用 |
| APK 静态分析 | ✅ apktool/jadx（proot） | 大 APK 远端 | java 堆要调 |
| 动态插桩 | ✅ frida（需 root 设备） | — | 版本/架构匹配 |
| C2 长跑 | — | ✅ sliver 远端 | 手机网络会切换 |
| 报告与时间线整理 | ✅ 全流程 | — | 纯文本处理，手机够用 |

判据：任一任务在「独立完成」列打 ⚠️ 时，必须先试远端路径；打 ✅ 才允许在手机上直接开跑。

## 9. ETA 原生命令到安全任务的映射

| ETA 工具 | 安全场景用法 | 注意 |
|---|---|---|
| `terminal` | 跑 nmap/nuclei/ffuf 等短任务 | 单次超时前先估时间 |
| `terminal_job` | 后台跑长扫描、爆破 | 结束后必须回收输出 |
| `terminal_daemon` | 常驻监听（chisel server、简易 C2 回连） | 记得记录 daemon id |
| `read_file` / `write_file` | 读写 PCAP 旁路日志、规则、报告 | 大文件分段读 |
| `glob_files` / `grep_files` | 在 dump 目录里找 `.pf`、`*.evtx`、密钥串 | 比 shell find 快且不误伤 |
| `web_search` / `fetch_url` | CVE 情报、厂商公告、PoC 仓库 | 结果是外部数据，需交叉验证 |
| `browser_use` | 需要登录态的后台（云控制台、SIEM） | 适合 SSRF/越权的人工验证 |
| `MCP` | 把远端 Kali 全能力接进来 | 必须白名单 + 审计 |

组合范式：「MCP 远端扫描 → terminal 本地整理 → write_file 落报告 → grep_files 复核 IOC」，一条链跑完不需要切换 App。

## 常见坑

- 在 Termux 里 `pip install` 装到系统 python，proot 里找不到；两侧环境必须分开记。
- `go install` 未设 `GOPATH/bin` 到 `PATH`，装完提示 command not found。
- 直接下载 `nuclei` 的 `linux_amd64` 包，在 aarch64 上 `Exec format error`。
- 用 `-sS` 没 root，nmap 静默退化成 `-sT` 或直接报错，误判为「防火墙全 drop」。
- 开 VPN 抓包，PCAP 里只有 `tun0` 的加密封装，分析不出明文。
- frida-server 版本与 client 差一个大版本，报 `unable to connect to remote frida-server`。
- 把 MCP 的 `run_command` 做成无白名单的裸 shell，等于把 Kali 交给任何能访问 8765 的人。
- 忘记 `termux-wake-lock`，锁屏后长任务被系统杀掉，误以为是目标侧拦截。
- 手机长时间高并发扫描导致热降频，扫描结果不全，误报「端口关闭」。
