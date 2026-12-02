# 01 实验环境与平台适配（Eta / Android + Termux 版）

用途：在任何样本落地之前，把「在哪儿跑、拿什么跑、跑完怎么回滚」定死，避免样本污染真实主机。当你要开始分析一个新样本、或要决定这段工作交给本机还是远端 x86 分析机时读本文件。

本文件针对 Eta（github.com/Mangi-11/Eta）运行时：Android ARM64 + Termux + proot-distro。工具名固定为 read_file / write_file / edit_file / stat_file / list_directory / glob_files / grep_files / terminal / terminal_job / terminal_daemon / web_search / fetch_url / browser_use / MCP。

## 0. 平台能力边界（先认清，再排流程）

| 样本类型 | 本机能做什么 | 本机做不了什么 | 结论 |
|---|---|---|---|
| APK / DEX / Android .so（ARM64、ARM32） | 全流程：apktool 反编译、jadx 反编译、frida-server 动态插桩、radare2 原生调试、gdb 附加、内存 dump | 无 | 本机最强项，优先在本机闭环 |
| ELF x86 / x86_64 | 静态：readelf / objdump / rabin2 / capstone / lief / Ghidra(headless) | 动态运行（无 x86 虚拟化，qemu-user 能跑但 frida/gdb 生态残缺） | 静态为主，动态转远端 |
| PE x86 / x64 | 静态：pefile / lief / rabin2 / objdump -M intel / Ghidra headless | 运行、调试、脱壳、内存 dump | 交给远端 Windows/Linux 分析机 |
| .NET 程序集 | 静态：dnlib/pythonnet 解析、ilspycmd 在 proot 内可跑（.NET 8 运行时） | 真机调试需 dnSpy（Windows） | 静态本机，动态远端 |
| 宏 / 脚本（VBA、JS、PS1、VBS） | 全流程：oletools、python 解析、去混淆 | 无 | 本机闭环 |

判据：如果一条分析链需要「执行 x86 指令并观察寄存器」，它就必须离开本机；如果只需要「读字节 + 建结构」，本机做得更快。这条判据决定后面所有步骤的归属。

## 1. 三段隔离拓扑

```text
[宿主 H]  Android 手机 / 平板（Eta 本体，日常数据）
   │  仅经 adb 或 Termux 内部通道
   ▼
[分析机 A]  Termux + proot-distro(Ubuntu/Kali)  ← 样本、工具、产物都在这层
   │  仅经 SSH（密钥）或 MCP，禁共享剪贴板、禁共享目录
   ▼
[网络 N]  INetSim/fakedns 假网段，可断网快照
```

### 1.1 三段各自的职责与不可越界的动作

| 层 | 允许 | 明确不做 |
|---|---|---|
| H 宿主 | 拍快照、装 Eta、转发 SSH 端口 | 直接解压样本、直接点开 APK 安装恶意包 |
| A 分析机 | 解包、反编译、调试、跑样本（仅 Android 样本） | 挂载宿主 /sdcard 为可写、把样本丢进 workspace 之外的路径 |
| N 网络 | 伪造 DNS/HTTP/SMTP，抓全量 pcap | 让分析机默认路由指回真实内网 |

### 1.2 快照与回滚（每个样本一次，不允许复用）

```bash
# 目的：记录回滚点。预期输出：一行 snapshot 名称 + 时间戳
ts=$(date -u +%Y%m%dT%H%M%SZ); echo "snap=$ts" | tee -a ~/re/snapshots.log

# Android 侧：用 Termux 备份脚本对分析根目录做只读 tar 快照（不压缩样本本体）
mkdir -p ~/re/snap && tar -czf ~/re/snap/$ts.tgz -C ~/re --exclude=re/samples --exclude=re/snap . 
ls -lh ~/re/snap/$ts.tgz
```

回滚：

```bash
# 目的：丢弃本次所有产物，只保留 samples 与哈希清单
mv ~/re ~/re.bak.$ts && mkdir -p ~/re/samples ~/re/out && cp ~/re.bak.$ts/hashes.sha256 ~/re/ 2>/dev/null; ls ~/re
```

判据：`ls ~/re/out` 为空、`sha256sum -c ~/re/hashes.sha256` 全 OK，才算干净回到起点。

## 2. 样本处理规范

### 2.1 目录与命名

```text
/data/data/io.github.mangi.eta/files/workspace/re/
├── samples/        # 只读样本，命名 <sha256前16位>_<家族或unknown>.<ext>
├── infected/       # 分发用加密压缩包，密码统一 infected
├── out/            # 反编译、dump、日志、pcap
├── tools/          # 本地脚本（frida js、idapython、ghidra 脚本）
└── hashes.sha256   # 全量校验清单
```

命名规则写死：`<sha256[:16]>_<family>.<ext>`，family 用 VT/上报方给的家族名，未知写 `unknown`。文件名里不出现原始文件名——原始名本身常是 IOC（伪装成发票、简历）。

```bash
# 目的：落地即改名并生成清单。预期：输出 64 位哈希与两种命名
cd ~/re/samples
for f in *.bin *.exe *.apk *.elf *.dll; do
  [ -e "$f" ] || continue
  h=$(sha256sum "$f" | cut -d' ' -f1)
  ext="${f##*.}"
  mv -n "$f" "${h:0:16}_unknown.$ext"
  echo "$h  ${h:0:16}_unknown.$ext" >> ~/re/hashes.sha256
done
sort -u ~/re/hashes.sha256 -o ~/re/hashes.sha256; wc -l ~/re/hashes.sha256
```

### 2.2 加密压缩与只读

```bash
# 目的：把样本装进 password=infected 的 7z，方便跨机传输且防误触
7z a -pinfected -mhe=on ~/re/infected/sample_$(sha256sum ~/re/samples/* | head -1 | cut -c1-16).7z ~/re/samples/*

# 目的：样本目录降权为只读（Termux 下无 chattr，用挂载/权限两种办法）
chmod -R a-w ~/re/samples && find ~/re/samples -type d -exec chmod a+rx {} \;
stat -c '%A %n' ~/re/samples/* | head
```

需要硬只读时用 bind mount（proot 内 root）：

```bash
# 目的：把 samples 以 ro 方式重新挂到 /mnt/ro，任何写入立即 EROFS
sudo mkdir -p /mnt/ro && sudo mount --bind -o ro ~/re/samples /mnt/ro
mount | grep /mnt/ro   # 预期：... ro,relatime
```

### 2.3 权限收敛与凭据隔离

- 分析账号不与宿主同 UID；proot 内单独建 `re` 用户，只对 `~/re` 有写权限。
- frida-server 只在需要时启动，用完 `pkill -f frida-server`。
- 禁止把 API key（VT、Malshare）写进脚本；用环境变量并在结束后 `unset`。
- `terminal` 里每条危险命令前置 `set -o noclobber`，避免 `>` 覆盖已有产物。

判据：`ls -l ~/re/samples` 全部 `-r--r--r--`；`find ~/re -newer ~/re/hashes.sha256 -type f | wc -l` 在分析中只增不减（说明没有产物写回样本目录）。

## 3. 本地能力清单与安装

### 3.1 Termux 基础包

```bash
pkg update -y && pkg upgrade -y
pkg install -y radare2 binutils file binwalk python clang git openssh jq p7zip unzip curl wget tcpdump strace ltrace
```

| 包 | 提供 | 用来干什么 |
|---|---|---|
| radare2 | `r2 / rabin2 / rax2 / rasm2` | 全格式静态分析、原生 ARM64 调试、脚本化 |
| binutils | `readelf objdump nm strings objcopy` | ELF 头/节/符号/反汇编兜底 |
| binwalk | `binwalk` | 固件/嵌套容器、提取 Overlay 与内嵌 PE |
| clang | `clang` | 编译测试桩、capstone 绑定、Unicorn 脚本 |
| tcpdump | `tcpdump` | 样本网络行为抓包（需 root） |
| strace/ltrace | 同名 | 动态行为最小观测（Android 上对目标进程受限，主要看自写程序） |

### 3.2 Python 分析栈

```bash
pip install --upgrade pip
pip install pefile capstone lief yara-python frida-tools python-magic oletools dnfile pyelftools
python -c "import pefile,capstone,lief,yara,frida;print('ok',pefile.__version__,capstone.__version__,lief.__version__)"
```

预期：打印 `ok 2024.x 5.x 0.15.x` 之类版本号；任一 ImportError 就单独重装该包（lief 在 ARM64 需较新 wheel，失败时退到 `pip install lief==0.14.1` 或改用 pyelftools）。

### 3.3 Android 样本工具链（本机强项）

```bash
pkg install -y openjdk-17 apktool   # apktool 依赖 java
pip install jadx? || true           # jadx 无 pip 包，改用发布包
# jadx：下载 zip 解压到 ~/tools/jadx，用 shell 包装
mkdir -p ~/tools && cd ~/tools
curl -L -o jadx.zip https://github.com/skylot/jadx/releases/latest/download/jadx-1.5.1.zip
unzip -oq jadx.zip -d jadx && chmod +x jadx/bin/jadx
echo 'export PATH=$HOME/tools/jadx/bin:$PATH' >> ~/.bashrc
jadx --version
```

```bash
# frida-server（ARM64），版本必须与 frida-tools 一致
FV=$(python -c "import frida;print(frida.__version__)")
curl -L -o /tmp/fs.xz "https://github.com/frida/frida/releases/download/$FV/frida-server-$FV-android-arm64.xz"
unxz -f /tmp/fs.xz && mv /tmp/fs ~/tools/frida-server && chmod 755 ~/tools/frida-server
su -c "~/tools/frida-server -D &" ; sleep 2; frida-ps -U | head
```

预期：`frida-ps -U` 列出设备进程；若报 `unable to connect`，说明 frida-server 未起或版本不匹配，先对齐 `$FV` 再试。

### 3.4 proot 内的重工具

```bash
pkg install -y proot-distro
proot-distro install ubuntu    # 或 kali
proot-distro login ubuntu -- bash -lc '
apt update && apt install -y openjdk-17-jdk-headless unzip curl python3-pip gdb \
  && pip3 install --break-system-packages capstone pefile pyelftools
'
```

Ghidra headless 必须 JDK 17+：

```bash
proot-distro login ubuntu -- bash -lc '
cd /opt && curl -L -o ghidra.zip https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_11.1.2_build/ghidra_11.1.2_PUBLIC_20240709.zip
unzip -oq ghidra.zip -d /opt && ln -sfn /opt/ghidra_11.1.2_PUBLIC /opt/ghidra
/opt/ghidra/support/analyzeHeadless 2>&1 | head -5
'
```

预期：打印 analyzeHeadless 用法（含 `-import`、`-postScript`、`-process`），说明 JDK 与内存都正常。ARM64 上 Ghidra 反编译大样本很慢，超过 50MB 的 PE 直接转远端。

判据：`rabin2 -I file`、`readelf -h`、`jadx --version`、`frida-ps -U`、`analyzeHeadless` 五条命令全部有正常输出，本机静态链路才算可用。

## 4. 远端 x86 分析机（Windows / FLARE-VM）

### 4.1 安装要点（只列决定成败的）

1. 用 Windows 10/11 虚拟机 + 快照，**不要**在真机装 FLARE-VM。
2. 安装前：关闭 Defender 实时防护与篡改防护、关闭 UAC 提示、关闭 Windows Update 自动重启、设静态 IP。
3. 用官方 `install.ps1`（管理员 PowerShell，`-noPause -noWait` 便于无人值守），装在 `C:\Tools`。
4. 装完立刻做「干净快照」，之后每分析一个样本前都回滚到这个快照。
5. 关闭共享文件夹/剪贴板共享/拖放，样本只走 scp 或内部 httpx。

```powershell
# 目的：无交互安装 FLARE-VM。预期：日志末尾出现 Installation complete
Set-ExecutionPolicy Bypass -Scope Process -Force
cd C:\Users\analyst\Desktop
Invoke-WebRequest https://raw.githubusercontent.com/mandiant/flare-vm/main/install.ps1 -OutFile install.ps1
Unblock-File .\install.ps1
.\install.ps1 -noPause -noWait -noReboot -customConfig config.xml
Get-Content "$env:USERPROFILE\Desktop\install.log" -Tail 20
```

### 4.2 SSH 暴露（把 Windows 分析机变成可编排节点）

```powershell
Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
Set-Service sshd -StartupType Automatic; Start-Service sshd
New-NetFirewallRule -Name sshd -DisplayName "OpenSSH" -Enabled True -Direction Inbound -Protocol TCP -LocalPort 22 -Action Allow
# 只允许密钥：写 administrators_authorized_keys 并把 PasswordAuthentication 设 no
notepad C:\ProgramData\ssh\sshd_config
Restart-Service sshd
```

在 Android 侧：

```bash
ssh-keygen -t ed25519 -N '' -f ~/.ssh/win_re
ssh-copy-id -i ~/.ssh/win_re.pub analyst@192.168.56.20   # 或手工追加公钥
ssh -i ~/.ssh/win_re analyst@192.168.56.20 'cmd /c ver'
```

预期：返回 Windows 版本字符串，说明非交互命令通道可用，后续 x64dbg/WinDbg 批处理都能远程拉起来。

MCP 暴露：把分析机能力包成 MCP server（如 `mcp-server-shell` 或自写 stdio server 包一层 `ssh`），在 Eta 里注册后即可用 MCP 工具直接执行 x64dbg 脚本；MCP 与 SSH 二选一，不要两条链路同时开写权限。

### 4.3 样本传输

```bash
# scp：单向推样本
scp -i ~/.ssh/win_re ~/re/infected/*.7z analyst@192.168.56.20:C:/Users/analyst/samples/

# httpx 服务：分析机侧起 HTTP，Android 侧 pull 产物（避免 Windows 上跑 ssh 服务端写权限）
cd ~/re/out && python -m http.server 8000 --bind 0.0.0.0 &
ssh -i ~/.ssh/win_re analyst@192.168.56.20 'curl.exe -O http://192.168.56.10:8000/dump_0x401000.bin'
```

判据：两端 `sha256sum` / `certutil -hashfile ... SHA256` 结果一致；不一致说明传输被截断或杀软改写了文件，换通道重传并记录。

## 5. 网络模拟与抓包

```bash
# 目的：把样本的 C2 解析到假服务，观察完整请求而不出网
sudo apt install -y inetsim   # proot 内
sudo sed -i 's/^dns_default_ip.*/dns_default_ip 10.0.0.1/' /etc/inetsim/inetsim.conf
sudo inetsim --data /var/lib/inetsim --conf /etc/inetsim/inetsim.conf --log /var/log/inetsim
```

```bash
# fakedns：极简 DNS，把所有 A 记录指到分析机
pip install fakedns
fakedns -i 0.0.0.0 -p 53 -r 10.0.0.1
```

```bash
# tcpdump 抓包脚本：按样本哈希命名，限 200MB 防爆盘
cat > ~/tools/cap.sh <<'EOF'
#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
H=${1:?usage: cap.sh <sha16>}; OUT=~/re/out/pcap; mkdir -p "$OUT"
sudo tcpdump -i any -s0 -w "$OUT/$H.pcap" -C 200 -W 1 -Z root
EOF
chmod +x ~/tools/cap.sh && ~/tools/cap.sh deadbeefdeadbeef &
```

分析 pcap：

```bash
tshark -r ~/re/out/pcap/deadbeefdeadbeef.pcap -q -z conv,tcp | head -20
tshark -r ~/re/out/pcap/deadbeefdeadbeef.pcap -Y 'http.request' -T fields -e http.host -e http.request.uri | sort -u
```

判据：`tshark -z conv,tcp` 里出现的对端地址全部落在 `10.0.0.0/8` 或 `192.168.56.0/24`，说明样本没出真网；有任何公网 IP 就立刻断开并检查是否漏配 DNS。

## 6. 样本卡模板（每个样本一张，写到 `out/<sha16>/card.md`）

```markdown
# 样本卡 <sha256[:16]>
- 原始名 / 来源 / 获取时间(UTC)
- 文件类型(magic) / 大小 / 编译器或打包器 / 架构
- SHA256 / SHA1 / MD5 / imphash / ssdeep
- 家族与判定依据(字符串/配置/证书/代码特征)
- 静态：节区异常、导入表特征、可疑字符串、加密常量
- 动态：进程树、文件落地、注册表、网络(C2/URI/UA)、互斥体
- IOC：域名 / IP / URL / 路径 / 互斥体 / 证书序列号 / MMDoc
- 结论：是否加壳 / 是否需二次脱壳 / 下一步动作
```

判据：一张样本卡里若「家族判定依据」为空，就不允许进入报告阶段——没有依据的家族名等于猜测。

## 7. 最小可用方案：一台 Android + 一台 Windows 分析机

目标：今天就能开工，链路闭环、可回滚、可复现。

1. **Android 侧建骨架**（5 分钟）
   ```bash
   mkdir -p ~/re/{samples,infected,out,tools,snap}
   cd ~/re && git init -q 2>/dev/null; echo 'samples/' > .gitignore
   ```
2. **装静态栈**：`pkg install -y radare2 binutils file binwalk python clang` + `pip install pefile capstone lief pyelftools yara-python`。
3. **Windows 侧装 FLARE-VM 并做干净快照**，确认 `x64dbg`、`IDA Free`、`Scylla`、`PE-bear`、`CFF Explorer`、`Detect It Easy` 都在 `C:\Tools` 下。
4. **打通 SSH**：Android 用密钥 ssh 到 Windows，跑 `cmd /c ver` 验证。
5. **打通文件通道**：`scp` 推一个 7z（密码 infected），Windows 侧 `7z x -pinfected` 解开，比对 SHA256。
6. **跑一遍空转验证**：拿一个无害的 `hello.exe`（自己 `clang --target=x86_64-pc-windows-msvc` 编不出来就用任意系统 exe）在 Windows 侧 `x64dbg` 加载、下 `bp GetProcAddress`、跑起来、`dump` 一次，确认工具链无缺件。
7. **回归本机强项**：拿一个自己写的 APK（或开源 demo），`apktool d` + `jadx` + `frida -U -f <pkg> -l hook.js --no-pause` 跑通，确认 Android 链路可用。

判据（全部满足才算"最小可用"）：

- Android 能 `rabin2 -I` 读 PE 与 ELF 头；
- Android 能 `jadx` 出 Java 源码；
- `frida-ps -U` 出进程列表且能 attach 自己的 demo APK；
- Windows 侧 `x64dbg` 能加载样本、命中 `GetProcAddress` 断点、`Scylla dump` 出文件；
- Windows 侧产物能回到 Android `~/re/out` 且哈希一致。

## 8. 常见坑

| 坑 | 现象 | 处理 |
|---|---|---|
| Termux 里 `apt` 与 `pkg` 混用 | 装包冲突、`libc` 版本错乱 | proot 内才用 apt，Termux 本体只用 pkg |
| frida 版本不匹配 | `Failed to spawn: unable to connect` | frida-tools 与 frida-server 严格同版本 |
| proot 内 Ghidra OOM | `java.lang.OutOfMemoryError` | 改 `support/analyzeHeadless` 的 `MAXMEM`，或大样本转远端 |
| 只读挂载后忘记卸载 | 后续 `cp` 报 EROFS，误以为磁盘满 | `sudo umount /mnt/ro` |
| 7z 用 `-mhe=on` 但没记密码 | Windows 侧打不开 | 密码固定 `infected`，写进样本卡 |
| 快照复用 | 第二个样本行为被第一个污染 | 一样本一快照，回滚后再解压 |
| 抓包未限大小 | `/data` 被 pcap 写满导致 Termux 崩溃 | `-C 200 -W 1` 限制文件大小 |
| 在宿主直接解压 | 手机相册/文件被写成恶意文件 | 只在 `workspace/re` 内解压，样本目录只读 |
| 时间戳不统一 | 时间线与 VT 首次提交对不上 | 全部记 UTC，报告再换算 |

## 9. 开工自检清单

- [ ] `~/re` 五个子目录齐、`.gitignore` 排除 samples
- [ ] 样本已改名 `<sha16>_<family>.<ext>` 且进 `hashes.sha256`
- [ ] samples 目录只读（`stat -c %A` 全 `r--`）
- [ ] 本机五条命令（rabin2/readelf/jadx/frida-ps/analyzeHeadless）全通
- [ ] Windows 分析机 SSH + scp + 7z 全通，哈希一致
- [ ] 假网段生效（conv,tcp 对端全在私网）
- [ ] 回滚脚本可用（`mv ~/re ~/re.bak.$ts`）
- [ ] 样本卡已建，家族判定依据一栏有内容
