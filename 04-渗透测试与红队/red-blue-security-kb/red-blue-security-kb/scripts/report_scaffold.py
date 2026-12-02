#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""report_scaffold.py —— 按项目元数据生成报告目录与 Markdown 骨架

用途
    接单后第一件事：把交付物的目录结构、报告骨架、每条发现的独立记录一次生成，
    避免"最后一天才开始拼报告"。所有文案都是可编辑的 Markdown，模板来自
    assets/templates/（缺失时用内置兜底模板，保证离线可用）。

输入
    --client      客户名（必填）
    --scope       范围，一句话；多个网段用 ; 分隔（必填）
    --dates       测试窗口，例如 "2025-02-01 ~ 2025-02-07"
    --tester      测试人 / 团队
    --findings    findings CSV（可选）。列名大小写不敏感，支持：
                    id,title,severity,cvss,vector,asset,status,technique,
                    evidence,impact,remediation,references
                  缺失的列按空值处理。
    --out         输出根目录（默认 ./<client-slug>-<日期>）
    --template    自定义报告模板路径（默认 assets/templates/engagement-report.md）

输出目录
    <out>/
      README.md                     项目导航
      00-admin/                     授权书、检查清单、沟通记录
      01-recon/                     侦察原始数据（recon_normalize.py 的产出放这里）
      02-findings/                  每条发现一个 md + index.md 汇总表
      03-evidence/                  截图、请求响应原文、PCAP
      04-report/report.md           主报告（由模板渲染）

示例
    python3 report_scaffold.py --client "示例银行" --scope "10.0.0.0/24;app.example.com" \\
        --dates "2025-02-01 ~ 2025-02-07" --tester "红队 A 组" \\
        --findings findings.csv --out ./deliverables/example-bank

说明
    - 纯标准库，不联网。
    - 生成的占位符统一用 {{NAME}} 形式，方便二次批量替换。
    - 文件名取发现 ID + 标题 slug；同 ID 重复会覆盖（先修 CSV 再重跑）。
"""

import argparse
import csv
import os
import re
import sys
from datetime import datetime

FIELDS = [
    "id", "title", "severity", "cvss", "vector", "asset",
    "status", "technique", "evidence", "impact", "remediation", "references",
]

SEVERITY_ORDER = {
    "critical": 0, "严重": 0, "high": 1, "高": 1, "medium": 2, "中": 2,
    "low": 3, "低": 3, "info": 4, "信息": 4,
}

SEVERITY_LABEL = {
    "critical": "严重 (Critical)", "严重": "严重 (Critical)",
    "high": "高危 (High)", "高": "高危 (High)",
    "medium": "中危 (Medium)", "中": "中危 (Medium)",
    "low": "低危 (Low)", "低": "低危 (Low)",
    "info": "信息 (Info)", "信息": "信息 (Info)",
}

FALLBACK_TEMPLATE = """# {{PROJECT}} 安全测试报告

- 客户：{{CLIENT}}
- 范围：{{SCOPE}}
- 测试窗口：{{DATES}}
- 测试人：{{TESTER}}
- 生成时间：{{GENERATED_AT}}

## 1. 执行摘要

（待填：总体风险、最关键的 3 条发现、是否达成测试目标）

## 2. 范围与方法

（待填：资产清单、测试类型、工具链、限制与假设）

## 3. 发现列表

{{FINDINGS_TABLE}}

## 4. 附录

（待填：工具输出、时间线、清理记录）
"""

README_TEMPLATE = """# {{PROJECT}} 交付目录

| 目录 | 用途 |
|---|---|
| `00-admin/` | 授权书、范围确认、检查清单、沟通与变更记录 |
| `01-recon/` | 侦察与扫描原始数据（nmap/httpx/nuclei，建议用 recon_normalize.py 归一） |
| `02-findings/` | 每条发现一个 Markdown（index.md 为汇总表） |
| `03-evidence/` | 截图、请求/响应原文、哈希、PCAP、日志片段 |
| `04-report/` | 主报告 `report.md` 与导出 PDF |

## 元数据

- 客户：{{CLIENT}}
- 范围：{{SCOPE}}
- 窗口：{{DATES}}
- 测试人：{{TESTER}}
- 生成时间：{{GENERATED_AT}}
- 发现数：{{FINDINGS_COUNT}}

## 交付前自检

1. 每条发现都有资产、复现步骤、原始证据、影响、修复建议、CVSS 向量。
2. 03-evidence 里每个文件都能对应到报告里的具体章节。
3. 测试账号、上传文件、隧道、计划任务已登记并清理。
4. 报告已由第二人复核。
"""


def slugify(text, limit=48):
    """生成安全的文件名片段：保留中英文数字，其余压成连字符。"""
    text = (text or "").strip()
    text = re.sub(r"[\\/:*?\"<>|\r\n\t]+", "-", text)
    text = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff._-]+", "-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-._")
    if not text:
        text = "finding"
    return text[:limit]


def pick_column(fieldnames, candidates):
    lower = {str(f).strip().lower(): f for f in (fieldnames or [])}
    for cand in candidates:
        if cand.lower() in lower:
            return lower[cand.lower()]
    return None


def read_findings(path):
    rows = []
    if not path:
        return rows
    if not os.path.isfile(path):
        raise SystemExit("[错误] findings CSV 不存在：%s" % path)
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                raise SystemExit("[错误] findings CSV 没有表头：%s" % path)
            cols = {}
            aliases = {
                "id": ["id", "编号", "no"],
                "title": ["title", "name", "标题", "名称"],
                "severity": ["severity", "严重度", "等级"],
                "cvss": ["cvss", "cvss_score", "评分"],
                "vector": ["vector", "cvss_vector", "向量"],
                "asset": ["asset", "host", "target", "资产", "目标"],
                "status": ["status", "状态"],
                "technique": ["technique", "attack", "技术", "技巧编号"],
                "evidence": ["evidence", "证据"],
                "impact": ["impact", "影响"],
                "remediation": ["remediation", "fix", "修复", "修复建议"],
                "references": ["references", "ref", "参考"],
            }
            for field, names in aliases.items():
                cols[field] = pick_column(reader.fieldnames, names)
            for idx, row in enumerate(reader, 1):
                item = {}
                for field in FIELDS:
                    col = cols.get(field)
                    item[field] = (row.get(col) or "").strip() if col else ""
                item["id"] = item["id"] or "F-%02d" % idx
                item["title"] = item["title"] or "未命名发现 %d" % idx
                item["severity"] = (item["severity"] or "info").lower()
                rows.append(item)
    except OSError as exc:
        raise SystemExit("[错误] 读取 findings 失败：%s（%s）" % (path, exc))
    rows.sort(key=lambda r: (SEVERITY_ORDER.get(r["severity"], 9), r["id"]))
    return rows


def md_cell(text, limit=160):
    """表格单元格转义：竖线换行全部压平。"""
    text = " ".join((text or "").split())
    text = text.replace("|", "\\|")
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    return text or "-"


def render_findings_table(findings):
    if not findings:
        return "_（本次未录入发现；把 findings CSV 补好后重跑 report_scaffold.py）_"
    lines = [
        "| ID | 标题 | 严重度 | CVSS | 受影响资产 | ATT&CK | 状态 |",
        "|---|---|---|---|---|---|---|",
    ]
    for f in findings:
        lines.append("| [%s](02-findings/%s-%s.md) | %s | %s | %s | %s | %s | %s |" % (
            f["id"], f["id"], slugify(f["title"]),
            md_cell(f["title"], 60),
            SEVERITY_LABEL.get(f["severity"], f["severity"]),
            md_cell(f["cvss"], 12),
            md_cell(f["asset"], 40),
            md_cell(f["technique"], 24),
            md_cell(f["status"], 16) if f["status"] else "待确认",
        ))
    return "\n".join(lines)


def fill(template, mapping):
    out = template
    for key, value in mapping.items():
        out = out.replace("{{%s}}" % key, value if value is not None else "")
    return out


def read_template(path):
    if path and os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                return fh.read()
        except OSError as exc:
            sys.stderr.write("[提示] 模板读取失败，改用内置模板：%s（%s）\n" % (path, exc))
    return ""


def write_file(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)
        if not content.endswith("\n"):
            fh.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="report_scaffold.py",
        description="按 engagement 元数据生成报告目录、主报告骨架与每条发现的 Markdown。",
        epilog=(
            "示例：\n"
            "  python3 report_scaffold.py --client \"示例银行\" --scope \"10.0.0.0/24\" \\\n"
            "      --dates \"2025-02-01 ~ 2025-02-07\" --tester \"红队 A 组\" \\\n"
            "      --findings findings.csv --out ./deliverables/example-bank"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--client", required=True, help="客户名")
    parser.add_argument("--scope", required=True, help="测试范围，多个用 ; 分隔")
    parser.add_argument("--dates", default="待定", help="测试窗口，例如 '2025-02-01 ~ 2025-02-07'")
    parser.add_argument("--tester", default="Eta 红队", help="测试人/团队")
    parser.add_argument("--findings", metavar="CSV", help="findings CSV 路径")
    parser.add_argument("--out", metavar="DIR", help="输出根目录（默认 ./<client>-<YYYYmmdd>）")
    parser.add_argument("--template", metavar="MD",
                        help="主报告模板路径（默认 assets/templates/engagement-report.md）")
    parser.add_argument("--classification", default="机密 / Confidential",
                        help="文档密级（默认：机密 / Confidential）")
    parser.add_argument("--force", action="store_true", help="允许覆盖已存在的目录内容")
    args = parser.parse_args(argv)

    today = datetime.now()
    project = "%s 安全测试" % args.client
    out_dir = args.out or os.path.join(".", "%s-%s" % (slugify(args.client, 32), today.strftime("%Y%m%d")))

    ok = True
    for flag, value in (("--client", args.client), ("--scope", args.scope)):
        if not value.strip():
            sys.stderr.write("[错误] %s 不能为空\n" % flag)
            ok = False
    if not ok:
        return 1

    if os.path.isdir(out_dir) and os.listdir(out_dir) and not args.force:
        sys.stderr.write("[错误] 目录已存在且非空：%s\n  加 --force 覆盖，或换 --out。\n" % out_dir)
        return 1

    findings = read_findings(args.findings)

    here = os.path.dirname(os.path.abspath(__file__))
    default_tpl = os.path.join(here, "..", "assets", "templates", "engagement-report.md")
    template = read_template(args.template or default_tpl) or FALLBACK_TEMPLATE
    record_tpl = read_template(os.path.join(here, "..", "assets", "templates", "finding-record.md"))

    mapping = {
        "CLIENT": args.client,
        "PROJECT": project,
        "SCOPE": args.scope,
        "DATES": args.dates,
        "TESTER": args.tester,
        "CLASSIFICATION": args.classification,
        "GENERATED_AT": today.strftime("%Y-%m-%d %H:%M"),
        "FINDINGS_TABLE": render_findings_table(findings),
        "FINDINGS_COUNT": str(len(findings)),
    }

    for sub in ("00-admin", "01-recon", "02-findings", "03-evidence", "04-report"):
        os.makedirs(os.path.join(out_dir, sub), exist_ok=True)

    write_file(os.path.join(out_dir, "README.md"), fill(README_TEMPLATE, mapping))
    write_file(os.path.join(out_dir, "04-report", "report.md"), fill(template, mapping))

    for sub, note in (
        ("00-admin", "# 管理与授权\n\n- [ ] 授权书 / SOW 归档\n- [ ] 范围与禁测项确认邮件\n- [ ] 应急联系人卡片\n- [ ] 变更记录\n"),
        ("01-recon", "# 侦察原始数据\n\n建议把 nmap/httpx/nuclei 输出统一成 CSV：\n\n```bash\npython3 ../../red-blue-security-kb/scripts/recon_normalize.py --glob 'raw/*' --out recon.csv\n```\n"),
        ("03-evidence", "# 证据\n\n每个文件命名规则：`<发现ID>-<序号>-<内容>.png|txt|pcap`，与报告章节一一对应。\n"),
    ):
        write_file(os.path.join(out_dir, sub, "README.md"), note)

    index_lines = ["# 发现索引", "", render_findings_table(findings), ""]
    write_file(os.path.join(out_dir, "02-findings", "index.md"), "\n".join(index_lines))

    for f in findings:
        record = fill(record_tpl, {
            "ID": f["id"], "TITLE": f["title"],
            "SEVERITY": SEVERITY_LABEL.get(f["severity"], f["severity"]),
            "CVSS": f["cvss"] or "待评分",
            "VECTOR": f["vector"] or "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H（示例，需按实际改）",
            "ASSET": f["asset"] or "待填",
            "STATUS": f["status"] or "待确认",
            "TECHNIQUE": f["technique"] or "待映射",
            "DATE": today.strftime("%Y-%m-%d"),
            "TESTER": args.tester,
            "EVIDENCE": f["evidence"] or "（待补：请求/响应原文、截图、哈希）",
            "IMPACT": f["impact"] or "（待补：业务影响、数据影响、可利用条件）",
            "REMEDIATION": f["remediation"] or "（待补：配置项/代码行级别的修复方案）",
            "REFERENCES": f["references"] or "（待补：CVE、厂商公告、ATT&CK 链接）",
        }) if record_tpl else (
            "# %s %s\n\n- 严重度：%s\n- CVSS：%s\n- 资产：%s\n\n## 复现步骤\n\n（待补）\n\n## 修复\n\n%s\n"
            % (f["id"], f["title"], f["severity"], f["cvss"], f["asset"], f["remediation"])
        )
        write_file(os.path.join(out_dir, "02-findings", "%s-%s.md" % (f["id"], slugify(f["title"]))), record)

    print("[完成] 报告骨架已生成：%s" % os.path.abspath(out_dir))
    print("  主报告      : 04-report/report.md")
    print("  发现条数    : %d" % len(findings))
    print("  单条发现    : 02-findings/（index.md 为汇总）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
