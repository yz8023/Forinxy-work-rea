---
name: red-blue-security-kb
description: 全量网络安全红蓝队知识库。当任务涉及授权渗透测试、外部攻击面测绘、Web/中间件/边界设备利用、Active Directory 攻击链、云与容器/K8s 逃逸、C2 与后渗透、检测工程（Sigma/KQL/SPL）、威胁狩猎、主机与内存取证、应急响应、紫队演练与
  ATT&CK 映射、漏洞报告与 CVSS 定级时使用。也用于把红队动作翻译成蓝队检测点。适配 Eta 的 Android/root 终端与远端分析机双环境。
metadata:
  category: 04-渗透测试与红队
  sources:
  - Caudi-eta-skill知识库/red-blue-security-kb/red-blue-security-kb
  merged: false
  assets: 24
---

# red-blue-security-kb


<!-- 主来源 | 源: Caudi-eta-skill知识库/red-blue-security-kb/red-blue-security-kb -->

## 红蓝队全量知识库

本技能是一套可执行的红蓝对抗知识库：不是科普，是「拿到目标后按什么顺序、用什么命令、看什么判据」。
每个主题都在 `references/` 有独立正文；本文件只负责路由、执行顺序与质量门。

### 何时进入哪个文件（路由表）

| 任务信号 | 读这个 |
|---|---|
| 刚接单、要定边界/授权/时间盒 | `references/01-scope-rules-of-engagement.md` |
| 只有域名/公司名，要摸清攻击面 | `references/02-recon-attack-surface.md` |
| 有 Web 站点/API，要打进去 | `references/03-webapp-exploitation.md` |
| 有中间件、VPN、防火墙、邮件网关、CI 暴露 | `references/04-infra-edge-ad.md` |
| 进了域内或拿到一个域账号 | `references/05-ad-attack-paths.md` |
| 有云凭证、K8s、容器、CI/CD | `references/06-cloud-k8s-container.md` |
| 需要稳定回连、横向、持久化 | `references/07-c2-postex-tradecraft.md` |
| 要把攻击行为变成检测规则 | `references/08-detection-engineering.md` |
| 出了事件，要狩猎/取证/时间线 | `references/09-threat-hunting-ir.md` |
| 组织演练、要度量与汇报 | `references/10-purple-team-metrics.md` |
| 工具装不上、Android 端能力受限 | `references/11-tool-matrix-android-eta.md` |
| 要方法论出处、学习路线、书单 | `references/12-source-digest-security.md` |
| 报告要 ATT&CK 映射 | `references/13-mitre-mapping-playbook.md` |
| 要工具仓库/规则库/Navigator layer 样例 | `references/14-reference-implementations.md` |

不确定时读 `references/00-index.md`，那里是决策树与阅读顺序。

### 执行主链（默认顺序，可跳级但不可跳判据）

1. **定界**：确认授权范围、禁止动作、测试窗口、应急联系人。未完成就不产生任何主动流量。
2. **侦察**：被动优先（证书透明、被动 DNS、代码托管泄露），再主动（端口、指纹）。产出 `assets/templates/` 之外的攻击面 CSV。
3. **匹配**：每个指纹回到本库对应条目取 PoC 与判据；没有条目就走通用验证（版本差异、默认配置、错误回显）。
4. **验证**：只做「可回滚、可举证」的最小验证；每条验证必须留下请求与响应原文。
5. **利用**：仅在授权允许的深度内推进；每拿到一个立足点先记录凭据、时间、来源。
6. **横向/后渗透**：按 `07` 的信道与持久化约束执行，禁止在生产核心系统做破坏性动作。
7. **检测转化**：把每个成功动作写成检测点（`08`），这是红队交付的一半价值。
8. **报告**：`scripts/report_scaffold.py` 起骨架，`assets/templates/finding-record.md` 逐条落。

### 硬性工作规则

- **判据优先**：任何「疑似漏洞」必须给出可复制请求 + 期望响应 + 判定阈值；只有推断没有证据的一律标 `unverified`。
- **一次一变更**：并发扫描会污染日志与结论；扫描器速率默认压到 5 rps，遇 WAF 降到 1 rps。
- **样本化留存**：命令、时间戳、响应体哈希、截图四件套齐全才写进报告。
- **不碰生产数据**：读取即止；需要证明影响时用只读查询或副本。
- **Android 现实**：本地能做的（DNS/HTTP 侦察、nuclei、sqlmap、ffuf、curl、python 脚本、APK 侧分析）优先本地；需要 raw socket、SYN 扫描、x86 工具链、图形化调试器的，走 `11` 的远端通道（SSH/MCP）。

### 与 Agent 工具的配合

- `terminal`：侦察、扫描、脚本执行。长任务用 `terminal_job`，常驻服务（如回连监听、日志服务）用 `terminal_daemon`。
- `web_search` / `fetch_url`：查 CVE 细节、厂商公告、指纹特征；`browser_use` 用于需要登录态或 JS 渲染的目标（后台、控制台）。
- `scripts/recon_normalize.py`：把 nmap/httpx/nuclei 结果统一成 CSV，后续所有统计都基于它。
- `scripts/ioc_extract.py`：从响应、日志、样本里抽 IOC。
- `scripts/mitre_coverage.py`：出 ATT&CK 覆盖率与 Navigator layer。
- `scripts/report_scaffold.py`：生成报告目录与骨架。

配套模板（用时直接复制改）：

- `assets/templates/engagement-report.md`：全量报告骨架（执行摘要/范围/发现表/附录）。
- `assets/templates/finding-record.md`：单条发现（CVSS 向量、复现、证据、修复）。
- `assets/templates/purple-exercise-plan.md`：紫队演练计划。
- `assets/rules/sigma-template.yml`：Sigma 规则模板 + 一条可用的 LSASS 访问检测规则。
- `assets/checklists/engagement-checklist.md`：授前 20 项检查清单。

### 质量门（交付前逐条自检）

1. 每条发现都有：受影响资产、复现步骤、原始请求/响应、影响说明、修复建议、严重度与 CVSS 向量。
2. 严重度按可利用性与影响面定，不按「听起来吓人」定；同一根因合并成一条。
3. 攻击链图画到「初始访问 → 立足 → 提权 → 横向 → 目标达成」，每一跳标注 technique ID。
4. 蓝队侧至少给出一半动作的检测规则或日志查询。
5. 清理：测试账号、上传文件、隧道、计划任务全部登记并移除。

### 常见失败模式

- 只跑扫描器不验证 → 报告充满误报；解法：`02` 的判据表逐条过。
- 打进后台就停 → 没有影响证明；解法：`03` 的「升级到 RCE 路径」小节。
- 检测规则写完不测 → 上线即噪音；解法：`08` 的 Atomic Red Team 验证步骤。
- 报告只写「存在漏洞」 → 客户无法排期；解法：修复建议给到配置项/代码行级别。
