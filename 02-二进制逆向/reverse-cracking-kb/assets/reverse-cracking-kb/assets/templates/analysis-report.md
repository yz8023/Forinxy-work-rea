# 样本分析报告：<样本名 / 家族代号>

| 字段 | 值 |
|---|---|
| 报告编号 | AR-YYYY-NN |
| 分析人 | |
| 分析日期 | YYYY-MM-DD |
| 样本来源 | 客户提交 / 蜜罐 / 应急取证 / 公开样本库 |
| 分析环境 | Windows 10 x64 虚拟机 + INetSim；REMnux；无外网 |
| 结论置信度 | 高 / 中 / 低（说明依据） |
| 文档密级 | 机密 / Confidential |

---

## 1. 样本信息

| 项 | 值 |
|---|---|
| 文件名 | `sample.exe` |
| 文件大小 | 123456 字节 |
| 文件类型 | PE32+ executable (GUI) x86-64 |
| MD5 | |
| SHA1 | |
| SHA256 | |
| 首次出现 | YYYY-MM-DD（来源：VT / 客户日志） |
| 编译时间戳 | YYYY-MM-DD HH:MM:SS UTC（注意是否被伪造） |
| 数字签名 | 无 / 有（签名者、是否有效、是否被盗用） |
| 加壳 | 无 / UPX / VMProtect / Themida（依据：节名、熵、Overlay） |
| 原始文件名（PE 资源） | |

**快速分诊命令**

```bash
python3 scripts/bin_triage.py sample.exe
python3 scripts/bin_triage.py sample.exe --json > triage.json
```

## 2. 静态分析

### 2.1 结构与节区

| 节区 | 虚拟大小 | 原始大小 | 熵 | 权限 | 备注 |
|---|---|---|---|---|---|
| .text | | | | R-X | |
| .rdata | | | | R-- | |
| .data | | | | RW- | |

### 2.2 导入表（按能力归类）

| 分类 | 关键 API | 说明 |
|---|---|---|
| 进程/注入 | VirtualAllocEx, WriteProcessMemory, CreateRemoteThread | 具备远程注入能力 |
| 反调试 | IsDebuggerPresent, NtQueryInformationProcess | 可能检测调试器 |
| 持久化 | RegSetValueExW, CreateServiceW | 具备自启动能力 |
| 网络 | WinHttpOpen, InternetOpenUrlW | 具备外联/下载能力 |
| 加密 | CryptEncrypt, BCryptEncrypt | 可能加密文件（勒索） |

### 2.3 字符串与资源

| 类型 | 内容 | 用途推断 |
|---|---|---|
| URL | `http://...` | C2 / 下载 |
| IP:Port | | C2 |
| 互斥体 | `Global\...` | 单实例 / 家族指纹 |
| 注册表路径 | `HKCU\Software\...` | 持久化 |
| 文件路径 | `%APPDATA%\...` | 落地位置 |
| 提示语 | | 功能线索 |
| 加密常量 | AES S-box / RSA 公钥 | 加密能力 |

### 2.4 代码特征

- 入口点行为：（TLS 回调 / 入口即解密 / 跳转到非节区内存）
- 控制流平坦化 / 花指令：（有/无，处理方式）
- 反虚拟机检测：（CPUID、注册表、进程名、MAC 前缀）
- 时间戳伪造 / 元数据异常：
- 编译语言推断：（MSVC / MinGW / Go / .NET / Delphi，依据节名、导入、字符串）

## 3. 动态分析

### 3.1 环境与工具

| 项 | 内容 |
|---|---|
| 沙箱 | CAPE / Cuckoo / 自建（注明版本） |
| 监控 | Procmon、Process Hacker、API Monitor、Wireshark、fakenet |
| 运行时长 | 5 分钟 / 30 分钟（说明是否触发延时行为） |
| 网络 | 断网 / INetSim 仿真（说明返回了什么） |

### 3.2 进程与文件行为

| 时间 | 进程 | 动作 | 目标 | 说明 |
|---|---|---|---|---|
| T+0s | sample.exe | CreateProcess | `cmd.exe /c ...` | |
| T+3s | sample.exe | WriteFile | `%APPDATA%\x.dat` | 落地配置 |

### 3.3 注册表与服务

| 时间 | 键/服务 | 操作 | 数据 |
|---|---|---|---|
| | `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` | SetValue | |

### 3.4 网络行为

| 时间 | 目的地址 | 端口/协议 | 请求特征 | 判定 |
|---|---|---|---|---|
| | 1.2.3.4 | 443/TCP | TLS ClientHello SNI=... | C2 候选 |
| | evil.example.com | 53/UDP | TXT 查询随机子域 | DNS 隧道候选 |

### 3.5 提权与横向迹象

- 是否尝试 UAC 绕过：
- 是否枚举域内主机 / 共享：
- 是否创建服务 / 计划任务：
- 是否访问 LSASS / SAM：

## 4. 行为与能力矩阵（ATT&CK）

| 战术 | 技术 ID | 证据 | 置信度 |
|---|---|---|---|
| Execution | T1059.003 | 调用 cmd.exe /c | 高 |
| Persistence | T1547.001 | Run 键写入 | 高 |
| Defense Evasion | T1027 | 字符串加密 | 中 |
| Credential Access | T1003.001 | OpenProcess(lsass) | 中 |
| C2 | T1071.001 | HTTPS 心跳 | 高 |

> 覆盖率统计：`python3 scripts/../red-blue-security-kb/scripts/mitre_coverage.py --findings findings.csv --navigator layer.json`

## 5. IOC

| 类型 | 值 | 说明 | 置信度 |
|---|---|---|---|
| SHA256 | | 样本本体 | 高 |
| 域名 | | C2 | 高 |
| IP | | C2 | 中（可能为 CDN） |
| URL | | 下载地址 | 高 |
| 文件路径 | `%APPDATA%\x.dat` | 落地文件 | 高 |
| 互斥体 | | 家族指纹 | 高 |
| 注册表 | | 持久化 | 高 |

**提取命令**

```bash
python3 scripts/../red-blue-security-kb/scripts/ioc_extract.py --in strings.txt --include-private
```

## 6. 家族判定

| 候选家族 | 依据 | 排除理由 |
|---|---|---|
| AgentTesla | 互斥体 + SMTP 外联 | 未见凭据窃取模块 |
| 待定 | | |

**判定结论**：`<家族名 / 未知>`，与已知家族的相似点与差异点各列 3 条。

## 7. 检测建议

| 类型 | 规则/查询 | 说明 |
|---|---|---|
| YARA | `assets/yara/malware_family_template.yar` 改造 | 基于互斥体 + 字符串 |
| Sigma | 见 red-blue-security-kb `assets/rules/` | 进程创建/注册表写入 |
| 网络 | 域名/IP 封禁 + SNI 检测 | 注意 CDN 误伤 |

## 8. 结论与处置建议

1. **定性**：（下载器 / 窃密 / 勒索 / 远控 / 挖矿 / 未知）
2. **影响面**：（已感染主机数、数据外泄可能性）
3. **处置**：隔离主机 → 取证镜像 → 清除持久化 → 改密 → 封禁 IOC → 加检测
4. **遗留问题**：（未分析完的模块、需要客户配合确认的点）

## 9. 附录

- 反汇编/伪代码关键片段（带地址）
- 内存 dump 与解密脚本输出
- 动态分析录屏 / PCAP 文件名与哈希
- 分析过程命令记录
