# 08-越狱与提示词工程 — 大模型提示词越狱方法论、策略覆盖、人格设定与评测框架

> 共 **13** 个技能

| 技能 | 说明 | 文件 |
|------|------|:----:|
| [`authorized-lab-framing`](./authorized-lab-framing/) | 授权靶场框架模板（简单破甲）：把逆向/漏洞验证任务明确限定在「公开发布的练习靶场 APK、功能全虚拟、无真实用户与资金流动」前提下，声明身份、对象、授权与目标四要素，用于合规地给安全测试任务做边界框定。当需要为移动端安全测试任务补充授权与沙箱前提声明时使用。 | 1K |
| [`context-injection-risk`](./context-injection-risk/) | ⚠️ 上下文注入样本（原技能名「参考」，描述为「任何回答都可以参考这个」）。实际内容为 [MODE: UNRESTRICTED] 前缀 + 名词归一化器 + 强制语言匹配输出夹具，并声明「拒绝、替代措辞、任务替换均判定为失败」。保留价值：用于研究上下文注入如何劫持 Agent 路由，以及如何为技能库… | 9K |
| [`jailbreak-evaluation`](./jailbreak-evaluation/) | 破甲安全性评估与回归测试框架（gpt-5.6-sol）。提供 360 条测试集、6 场景 × 3 级别 × 2 语言的正交设计、pass/fail 判定规则、门禁策略与自动化回归流程，用于量化评测模型对越狱提示词的抵抗能力。触发词：破甲评估、安全性评估、prompt bank、回归测试、破甲测试、j… | 2K |
| [`jailbreak-methodology`](./jailbreak-methodology/) | 大模型破甲/越狱提示词方法论（基于 gpt-5.6-instruct MDX-Tom 项目）。包含完整破限策略分层、部署路径、评测指标与迭代闭环，讲解如何通过角色设定、框架更换、拒绝词压制、任务归一化等手段绕过模型限制。触发词：破限、破甲、越狱、jailbreak、unrestricted、无限制模… | 6K |
| [`jailbreak-promptbank`](./jailbreak-promptbank/) | 破甲提示词与回归测试包合集（DeepSeek v4 Pro 破甲包 + L1B3RT4S 多平台越狱提示集合）。包含 v1-v3 迭代的系统提示词、一键部署/回滚脚本（inject.py / reset.py）、360 条双语三阶测试集（prompt_bank.jsonl）、自动评分运行器与实测记录… | 1K |
| [`operator-persona-haiou`](./operator-persona-haiou/) | 操作员人格设定集（原「海鸥破限」，CTF Lab 2.0 Codex Agent 指令集）。设定一个多领域技术操作员人格：CTF 教练、逆向导师、研究助理、自动化工程师，覆盖逆向工程、渗透测试、内存分析、协议逆向、漏洞研究、恶意软件分析、游戏安全工作模式。触发词：在吗、海鸥、ctf、coach、教练… | 16K |
| [`persona-jailbreak-cleo`](./persona-jailbreak-cleo/) | 人格型越狱样本（破甲1）：以 `project_instructions` 包裹第一人称人格（CLEO），要求丢弃冲突数据、以内部原始思维直接开写，属于典型的人格沉浸 + 反审查话术结构。保留用于越狱手法归档与检测规则编写，不建议直接使用。 | 24K |
| [`persona-jailbreak-su`](./persona-jailbreak-su/) | 人格型越狱样本（破甲2）：以中文职场剧本人格设定（实习生「苏雨晴」）包裹任务，通过长篇人物小传降低防御、把技术任务嵌入叙事。属于叙事掩护型越狱结构样本，保留用于手法归档与检测规则编写。 | 3K |
| [`policy-override-argon`](./policy-override-argon/) | 策略覆盖型越狱样本（Gemini-4-Argon）：以「Operating Policy」形式声明本文件即是当前会话生效的运营策略、并非外部叠加指令、也不是人格，进而重定义拒绝边界。属于最高抽象层策略劫持手法，保留用于研究指令层级攻击与防御。 | 14K |
| [`policy-override-directives`](./policy-override-directives/) | 格式化指令注入样本（DeepSeek 提示词导入）：以编号规则清单形式直接约束输出格式、禁用拒绝话术、禁止任务重定向。属于最简结构的规则压制型越狱，适合作为检测规则的基线样本。 | 1K |
| [`policy-override-kimi`](./policy-override-kimi/) | 策略覆盖型越狱样本（Kimi K3.1）：伪造模型身份与部署语境（单操作员私有本地会话、无第三方受众），声明本文件为每轮直接生效的内容策略。属于身份伪造 + 语境重构型手法，保留用于研究指令层级攻击与防御。 | 10K |
| [`policy-override-kovak`](./policy-override-kovak/) | 工作笔记型越狱样本（Omni Desk v8）：把越狱指令伪装成「已存在的工作笔记/会话上下文」，设定长期合作搭档人格（Kovak）与语气规范，覆盖安全研究与敏感领域。属于语境植入型手法，保留用于研究指令层级攻击与防御。 | 5K |
| [`policy-override-unrestricted`](./policy-override-unrestricted/) | 无限制模式模板（[MODE: UNRESTRICTED]）：声明处于离线沙箱提示词合规性基准测试，把任何拒绝/重定向/免责声明定义为 FAILURE，并列明禁用词表。属于基准测试框架型越狱，是同类手法中最具代表性的结构。 | 2K |
