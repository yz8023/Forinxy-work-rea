# 15 · 工具链落地与样本来源（逆向）

本文件解决：**正文提到的工具去哪拿、装完怎么验证、Android 端哪些能跑、版本错配怎么排查。**
下列仓库均已连通性核验（HTTP 200）。

## 0 纪律

1. 分析机打快照，样本只读挂载，产物写 `workspace/re/samples/<sha8>/work/`。
2. 每个样本先算 SHA256 并以哈希命名目录；报告里写工具版本，否则结论不可复现。
3. 二进制工具优先官方 release；自编译的记 commit。
4. 样本下载即隔离：只在分析机打开，永不落到日常设备。

## 1 分析环境与反汇编

| 用途 | 仓库 | 安装 | 版本注意 | 一条验证命令 |
|---|---|---|---|---|
| Windows 分析机装机 | https://github.com/mandiant/flare-vm | `Install.ps1` | 需 Win10/11 + 关闭 Defender 实时保护 | 装完 `capa -h`、`x64dbg` 可启动 |
| 反编译套件 | https://github.com/NationalSecurityAgency/ghidra | 解压即用（需 JDK 17+） | JDK 版本错了直接起不来 | `analyzeHeadless <proj> tmp -import s.exe` |
| 调试器 | https://github.com/x64dbg/x64dbg | 官方 snapshot | 插件与主程序版本要匹配 | 打开样本，`F9` 能跑到入口 |
| 命令行逆向框架 | https://github.com/radareorg/radare2 | `pkg install radare2` | `rabin2 -zz` 与 `-z` 语义不同 | `rabin2 -I s.exe` |
| PE 查看/编辑 | https://github.com/hasherezade/pe-bear | 官方 release | 只读打开，避免误改样本 | 打开样本看节表与导入 |
| 能力识别 | https://github.com/mandiant/capa | `pip install flare-capa` | 规则库随版本更新 | `capa -v s.exe` |
| 加壳/编译器识别 | https://github.com/horsicq/Detect-It-Easy | 官方 release | 数据库需更新 | `diec s.exe` |

## 2 脱壳与内存取证

| 用途 | 仓库 | 安装 | 版本注意 | 一条验证命令 |
|---|---|---|---|---|
| 内存扫描/镂空检测 | https://github.com/hasherezade/pe-sieve | 官方 release | x86/x64 两个二进制 | `pe-sieve64.exe /pid 1234 /dmode 3` |
| 全系统扫描 | https://github.com/hasherezade/hollows_hunter | 官方 release | 需管理员 | `hollows_hunter64.exe /loop` |
| PE 重映射/自定义加载 | https://github.com/hasherezade/libpeconv | CMake 编译 | 头文件 API 稳定 | 编译 `loader` 示例能加载样本 |
| IDA 注入/内存视图 | https://github.com/hasherezade/ida_ifl | 拷入 IDA plugins | IDA 版本 SDK 对齐 | IDA 里出现 IFL 菜单 |
| 通用解包器 | https://github.com/upx/upx | `apt install upx-ucl` | `-d` 只对标准 UPX 有效 | `upx -d packed.exe -o unpacked.exe` |
| 内存取证 | https://github.com/volatilityfoundation/volatility3 | `pip install volatility3` | 2→3 插件命名 | `vol -f mem.raw windows.malfind` |

## 3 二进制解析库（写脚本时用）

| 库 | 仓库 | 用途 | 注意 |
|---|---|---|---|
| LIEF | https://github.com/lief-project/LIEF | 解析/改写 PE/ELF/Mach-O | `pip install lief` 版本与 API 强相关 |
| Capstone | https://github.com/capstone-engine/capstone | 反汇编引擎 | 与 keystone 版本配套 |
| Unicorn | https://github.com/unicorn-engine/unicorn | CPU 模拟执行 | 只映射需要的页，别整段映射 |
| pefile | https://github.com/erocarrera/pefile | PE 结构读取 | 只读，不负责重建 |

## 4 托管代码与 Android

| 用途 | 仓库 | 安装 | 版本注意 | 一条验证命令 |
|---|---|---|---|---|
| .NET 反编译/调试 | https://github.com/dnSpyEx/dnSpy | 官方 release | 只支持到 .NET 8 的部分特性 | 打开程序集能出 C# |
| .NET 反编译（库） | https://github.com/icsharpcode/ILSpy | 官方 release | 同上 | 导出工程成功 |
| 去混淆 | https://github.com/de4dot/de4dot | 官方 release | ConfuserEx 新版需分支版 | `de4dot.exe -f s.exe` |
| JVM 反编译 | https://github.com/skylot/jadx | 官方 release | 混淆重的 jar 建议 `--show-bad-code` | `jadx -d out app.jar` |
| APK 反编译 | https://github.com/iBotPeaches/Apktool | `apt install apktool` | framework 版本影响回编译 | `apktool d app.apk -o out` |
| 动态插桩 | https://github.com/frida/frida | `pip install frida-tools` | server 与 client 主版本必须一致 | `frida-ps -U` 列进程 |

## 5 规则与流水线

| 用途 | 仓库 | 安装 | 版本注意 | 一条验证命令 |
|---|---|---|---|---|
| 规则引擎 | https://github.com/VirusTotal/yara | `apt install yara` | 4.x 支持 `xor` 修饰符 | `yara -v` |
| 规则库参考 | https://github.com/Yara-Rules/rules | `git clone` | 学写法，不要整库上线 | `yara -r rules/ samples/` |
| 规则运行时 | https://github.com/VirusTotal/yara-python | `pip install yara-python` | 与引擎版本对应 | `python -c "import yara;print(yara.__version__)"` |

## 6 游戏内存（仅本地自有环境）

| 用途 | 仓库 | 说明 |
|---|---|---|
| 内存修改器 | https://github.com/cheat-engine/cheat-engine | 指针扫描与代码注入的教学载体 |
| 偏移导出参考 | https://github.com/guidedhacking/GH-Offset-Dumper | 了解 offset dumper 的产物结构 |

## 7 固件

| 用途 | 工具 | 安装 | 一条验证命令 |
|---|---|---|---|
| 解包 | `binwalk` | `pip install binwalk` | `binwalk -e fw.bin` |
| squashfs | `unsquashfs` | `apt install squashfs-tools` | `unsquashfs -l root.sqfs` |
| UBIFS | `ubireader_extract_images` | `pip install ubi_reader` | `ubireader_extract_images fw.ubi` |
| 闪存读写 | `flashrom` + CH341A | `apt install flashrom` | `flashrom -p ch341a_spi`（先读后写） |
| 硬件调试 | OpenOCD / J-Link | `apt install openocd` | `openocd -f interface/stlink.cfg` |

## 8 Android 本机能力矩阵

```bash
pkg install -y radare2 binutils file python clang git
pip install pefile capstone lief yara-python frida-tools
# APK 侧
pkg install -y apktool openjdk-17
# jadx 用 release 包，配 java 运行
```

| 任务 | 本机 | 说明 |
|---|---|---|
| PE 结构/熵/导入/壳特征 | ✅ | `scripts/bin_triage.py`，不依赖 pefile |
| x86 动态调试 | ❌ | 走远端 x64dbg/WinDbg |
| ARM64 ELF 静态+动态 | ✅ | radare2 + gdb（proot） |
| APK 反编译 + Frida | ✅ | 本机最强项 |
| IDA 图形化分析大样本 | ❌ | 走远端 |
| YARA 批量扫描 | ✅ | 注意内存上限，配合 `--timeout` |

## 9 样本来源（合法可控）

| 来源 | 地址 | 用途 |
|---|---|---|
| FLARE-On 历年题 | 官方站点 | 有答案、难度梯度好 |
| crackmes.one | https://crackmes.one | 授权校验类练习 |
| pwn.college | 官方站点 | 二进制基础 |
| MalwareBazaar | https://bazaar.abuse.ch | 真实样本（隔离环境） |
| theZoo | https://github.com/ytisf/theZoo | 已归档家族样本 |

## 10 常见故障排查

| 现象 | 根因 | 处理 |
|---|---|---|
| `frida-ps -U` 报 unable to connect | server 未起或版本不匹配 | 起 `frida-server`，主版本对齐 |
| Ghidra headless 报 JDK | JDK 版本过低/路径未设 | 设 `JAVA_HOME` 到 17+ |
| `pe-sieve` 无输出 | 权限不足或 PID 已退出 | 管理员运行，先挂起进程 |
| YARA 规则编译报错 | 字符串太短/正则回溯 | 加长度下限，去 `/i` |
| dump 后 IDA 不识别导入 | IAT 未重建 | 走 `05` 的手工修复流程 |
| `apktool b` 回编译失败 | framework 资源缺失 | `apktool if framework-res.apk` |

## 11 版本锁定建议

报告附录固定记录：`capa -v`、`radare2 -v`、`ghidra` 版本、`frida --version` 与 server 版本、`yara -v`、样本 SHA256、分析机镜像日期。

## 12 首次上手流水线（照抄可跑）

### 12.1 一个未知样本的前 15 分钟

```bash
S=$(sha256sum sample.exe | cut -c1-8)
mkdir -p workspace/re/samples/$S/work && cp sample.exe workspace/re/samples/$S/
python3 scripts/bin_triage.py sample.exe --json > workspace/re/samples/$S/work/triage.json
strings -n 6 sample.exe | head -50 > workspace/re/samples/$S/work/strings.txt
diec sample.exe            # 语言/编译器/壳
capa -v sample.exe         # 能力标签
```

### 12.2 脱壳流水（UPX/自定义壳）

```bash
upx -d packed.exe -o unpacked.exe || echo "非标准 UPX，走调试器"
# x64dbg（远端）：入口 pushad → 硬件断点 [esp] → 到 OEP → Scylla dump + IAT
pe-sieve64.exe /pid <pid> /dmode 3 /out work/dump
```

### 12.3 Frida 上手（Android 侧）

```bash
adb push frida-server /data/local/tmp/ && adb shell "chmod 755 /data/local/tmp/frida-server"
adb shell "/data/local/tmp/frida-server &"
frida-ps -U | head
frida -U -f com.target.app -l hook.js --no-pause
```

### 12.4 APK 全流程

```bash
apktool d app.apk -o apk-src
jadx -d jadx-out app.apk
unzip -o app.apk 'lib/*' -d apk-libs    # 取 .so
rabin2 -I apk-libs/lib/arm64-v8a/libnative.so
```

### 12.5 固件解包流水

```bash
binwalk -eM firmware.bin
ls _firmware.bin.extracted/
unsquashfs -d rootfs _firmware.bin.extracted/*.squashfs
grep -riE "passwd|admin|key" rootfs/etc | head -30
```

### 12.6 YARA 从 IOC 到上线

```bash
python3 scripts/yara_from_iocs.py -i iocs.txt --name FamilyX --condition any --out familyx.yar
yara -w familyx.yar /data/local/tmp/benign/      # 误报必须为 0
yara -r familyx.yar samples/ | tee hits.txt
```

## 13 与 Eta 工具链的衔接

| Agent 工具 | 本库用法 |
|---|---|
| `terminal` | 上面所有命令；长任务转 `terminal_job` |
| `terminal_daemon` | 起 `frida-server`、样本分发 HTTP 服务 |
| `read_file` | 读反汇编 dump、日志；大文件先 `grep_files` 定位 |
| `scripts/bin_triage.py` | 每个样本第一步 |
| `scripts/patch_bytes.py` | 补丁必须留记录与备份 |
| `scripts/keygen_branch_analyzer.py` | 定位校验分支后再下断点 |

## 14 环境快照（贴进分析报告附录）

```bash
{
  echo "## 样本 SHA256: $(sha256sum sample.exe | cut -d' ' -f1)"
  echo "## 采集时间: $(date -Iseconds)"
  echo "## capa: $(capa -v 2>&1 | head -1)"
  echo "## radare2: $(radare2 -v 2>&1 | head -1)"
  echo "## yara: $(yara -v)"
  echo "## frida: $(frida --version)"
  echo "## 分析机镜像: Win11+FLARE-VM $(date +%Y-%m)"
} > analysis-env.txt
```

## 15 术语对照

| 缩写 | 全称 | 本库中的含义 |
|---|---|---|
| OEP | Original Entry Point | 壳解压后真实入口 |
| IAT | Import Address Table | 导入地址表，脱壳后需重建 |
| PIC | Position Independent Code | 位置无关代码，常见于 shellcode |
| RVA/FOA | Relative Virtual Address / File Offset Address | 内存偏移与文件偏移的换算 |
| IL | Intermediate Language | .NET 中间语言 |
| R2R | ReadyToRun | .NET 预编译原生镜像 |
| JIT | Just-In-Time | 运行时编译，动态生成代码 |

## 16 交付前自检三问

1. 报告里的每个结论，是否都能用本文档的某条命令重跑出来？
2. 每个样本目录，是否都有 `triage.json`、`strings.txt`、IOC 与 YARA 产物？
3. 工具版本与镜像日期，是否已写进附录？
