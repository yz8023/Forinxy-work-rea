#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mitre_coverage.py —— ATT&CK 覆盖率统计 + Navigator layer 生成

用途
    读一份 findings CSV（漏洞/告警清单），把里面的 technique 列（形如
    T1059.001，多条用 ; 或 , 分隔）映射到 ATT&CK 14 个战术，输出：
      1) 终端可读的覆盖率表（每战术命中数、技巧数、覆盖率）；
      2) ATT&CK Navigator 4.5 layer JSON（--navigator），可直接拖进
         https://mitre-attack.github.io/attack-navigator/ 查看热力分布。

输入
    --findings findings.csv   CSV 列名不区分大小写，接受：
        technique / techniques / attack / 技术 / 技巧编号
        title / name / 名称         （用于 comment）
        severity / 严重度           （用于加权）
        host / asset / 资产
    --technique T1059.001     直接命令行给技巧（可重复，测试用）

输出
    stdout           覆盖率表
    --navigator      写出 layer JSON
    --json           额外输出结构化统计（stdout 是 JSON 时不再打表）

示例
    python3 mitre_coverage.py --findings findings.csv
    python3 mitre_coverage.py --findings findings.csv --navigator layer.json
    python3 mitre_coverage.py --technique T1003.001 --technique T1059 --json

说明
    - 纯标准库。内置 14 战术顺序与 100+ 常用技巧映射（见 TECHNIQUES）。
    - 未收录的子技巧按父技巧（T1059.001 -> T1059）的战术归属；
      连父技巧也没有的，进"未知"分组并单独列出，避免静默丢数据。
    - 覆盖率 = 已覆盖技巧数 / 内置映射技巧数（分子分母都会打印）。
"""

import argparse
import csv
import json
import sys
from datetime import datetime, timezone

# ATT&CK Enterprise 14 战术，顺序即官方顺序
TACTICS = [
    ("recon", "Reconnaissance", "侦察"),
    ("resource-development", "Resource Development", "资源开发"),
    ("initial-access", "Initial Access", "初始访问"),
    ("execution", "Execution", "执行"),
    ("persistence", "Persistence", "持久化"),
    ("privilege-escalation", "Privilege Escalation", "权限提升"),
    ("defense-evasion", "Defense Evasion", "防御规避"),
    ("credential-access", "Credential Access", "凭据访问"),
    ("discovery", "Discovery", "发现"),
    ("lateral-movement", "Lateral Movement", "横向移动"),
    ("collection", "Collection", "收集"),
    ("command-and-control", "Command and Control", "命令与控制"),
    ("exfiltration", "Exfiltration", "外传"),
    ("impact", "Impact", "影响"),
]
TACTIC_IDS = [t[0] for t in TACTICS]
TACTIC_ZH = {t[0]: t[2] for t in TACTICS}
TACTIC_EN = {t[0]: t[1] for t in TACTICS}

# 父技巧 -> 战术（用于未收录子技巧的兜底归属）
PARENT_TACTIC = {
    "T1595": "recon", "T1592": "recon", "T1590": "recon", "T1589": "recon",
    "T1598": "recon", "T1597": "recon", "T1596": "recon", "T1591": "recon",
    "T1594": "recon", "T1593": "recon",
    "T1583": "resource-development", "T1584": "resource-development",
    "T1587": "resource-development", "T1588": "resource-development",
    "T1608": "resource-development", "T1585": "resource-development",
    "T1586": "resource-development",
    "T1566": "initial-access", "T1190": "initial-access", "T1133": "initial-access",
    "T1078": "initial-access", "T1195": "initial-access", "T1200": "initial-access",
    "T1091": "initial-access", "T1189": "initial-access", "T1199": "initial-access",
    "T1659": "initial-access",
    "T1059": "execution", "T1047": "execution", "T1053": "execution",
    "T1204": "execution", "T1106": "execution", "T1569": "execution",
    "T1129": "execution", "T1072": "execution", "T1609": "execution",
    "T1610": "execution", "T1648": "execution",
    "T1547": "persistence", "T1543": "persistence", "T1136": "persistence",
    "T1505": "persistence", "T1546": "persistence", "T1574": "persistence",
    "T1037": "persistence", "T1176": "persistence", "T1554": "persistence",
    "T1525": "persistence", "T1653": "persistence",
    "T1068": "privilege-escalation", "T1548": "privilege-escalation",
    "T1055": "privilege-escalation", "T1134": "privilege-escalation",
    "T1611": "privilege-escalation", "T1484": "privilege-escalation",
    "T1484.002": "privilege-escalation",
    "T1548.002": "privilege-escalation", "T1548.001": "privilege-escalation",
    "T1548.003": "privilege-escalation", "T1548.004": "privilege-escalation",
    "T1548.005": "privilege-escalation", "T1548.006": "privilege-escalation",
    "T1027": "defense-evasion", "T1070": "defense-evasion",
    "T1112": "defense-evasion", "T1562": "defense-evasion",
    "T1218": "defense-evasion", "T1140": "defense-evasion",
    "T1497": "defense-evasion", "T1014": "defense-evasion",
    "T1222": "defense-evasion", "T1078": "defense-evasion",
    "T1202": "defense-evasion", "T1216": "defense-evasion",
    "T1553": "defense-evasion", "T1550": "defense-evasion",
    "T1564": "defense-evasion", "T1564.001": "defense-evasion",
    "T1620": "defense-evasion", "T1027.002": "defense-evasion",
    "T1027.010": "defense-evasion", "T1027.013": "defense-evasion",
    "T1003": "credential-access", "T1110": "credential-access",
    "T1552": "credential-access", "T1555": "credential-access",
    "T1056": "credential-access", "T1040": "credential-access",
    "T1558": "credential-access", "T1557": "credential-access",
    "T1621": "credential-access", "T1528": "credential-access",
    "T1046": "discovery", "T1087": "discovery", "T1082": "discovery",
    "T1083": "discovery", "T1018": "discovery", "T1016": "discovery",
    "T1057": "discovery", "T1120": "discovery", "T1069": "discovery",
    "T1049": "discovery", "T1135": "discovery", "T1518": "discovery",
    "T1614": "discovery", "T1012": "discovery", "T1615": "discovery",
    "T1021": "lateral-movement", "T1570": "lateral-movement",
    "T1563": "lateral-movement", "T1550": "lateral-movement",
    "T1210": "lateral-movement", "T1534": "lateral-movement",
    "T1080": "lateral-movement",
    "T1005": "collection", "T1039": "collection", "T1056": "collection",
    "T1115": "collection", "T1113": "collection", "T1560": "collection",
    "T1074": "collection", "T1119": "collection", "T1114": "collection",
    "T1123": "collection", "T1185": "collection", "T1025": "collection",
    "T1071": "command-and-control", "T1105": "command-and-control",
    "T1573": "command-and-control", "T1095": "command-and-control",
    "T1572": "command-and-control", "T1090": "command-and-control",
    "T1132": "command-and-control", "T1008": "command-and-control",
    "T1102": "command-and-control", "T1104": "command-and-control",
    "T1665": "command-and-control", "T1568": "command-and-control",
    "T1041": "exfiltration", "T1048": "exfiltration", "T1567": "exfiltration",
    "T1029": "exfiltration", "T1030": "exfiltration", "T1011": "exfiltration",
    "T1052": "exfiltration",
    "T1486": "impact", "T1489": "impact", "T1490": "impact",
    "T1498": "impact", "T1565": "impact", "T1485": "impact",
    "T1531": "impact", "T1491": "impact", "T1499": "impact",
    "T1529": "impact", "T1657": "impact", "T1484": "impact",
}

# 内置技巧表：编号 -> (名称, 战术)。覆盖 100+ 常用项，子技巧优先登记。
TECHNIQUES = {
    # Reconnaissance
    "T1595": ("Active Scanning", "recon"),
    "T1595.001": ("Scanning IP Blocks", "recon"),
    "T1595.002": ("Vulnerability Scanning", "recon"),
    "T1592": ("Gather Victim Host Information", "recon"),
    "T1590": ("Gather Victim Network Information", "recon"),
    "T1590.002": ("DNS", "recon"),
    "T1589": ("Gather Victim Identity Information", "recon"),
    "T1589.001": ("Credentials", "recon"),
    "T1598": ("Phishing for Information", "recon"),
    "T1593": ("Search Open Websites/Domains", "recon"),
    "T1594": ("Search Victim-Owned Websites", "recon"),
    "T1596": ("Search Open Technical Databases", "recon"),
    # Resource Development
    "T1583": ("Acquire Infrastructure", "resource-development"),
    "T1583.001": ("Domains", "resource-development"),
    "T1584": ("Compromise Infrastructure", "resource-development"),
    "T1587": ("Develop Capabilities", "resource-development"),
    "T1587.001": ("Malware", "resource-development"),
    "T1588": ("Obtain Capabilities", "resource-development"),
    "T1588.001": ("Malware", "resource-development"),
    "T1588.002": ("Tool", "resource-development"),
    "T1608": ("Stage Capabilities", "resource-development"),
    "T1608.001": ("Upload Malware", "resource-development"),
    # Initial Access
    "T1566": ("Phishing", "initial-access"),
    "T1566.001": ("Spearphishing Attachment", "initial-access"),
    "T1566.002": ("Spearphishing Link", "initial-access"),
    "T1190": ("Exploit Public-Facing Application", "initial-access"),
    "T1133": ("External Remote Services", "initial-access"),
    "T1078": ("Valid Accounts", "initial-access"),
    "T1078.002": ("Domain Accounts", "initial-access"),
    "T1195": ("Supply Chain Compromise", "initial-access"),
    "T1200": ("Hardware Additions", "initial-access"),
    "T1189": ("Drive-by Compromise", "initial-access"),
    # Execution
    "T1059": ("Command and Scripting Interpreter", "execution"),
    "T1059.001": ("PowerShell", "execution"),
    "T1059.003": ("Windows Command Shell", "execution"),
    "T1059.004": ("Unix Shell", "execution"),
    "T1059.005": ("Visual Basic", "execution"),
    "T1059.006": ("Python", "execution"),
    "T1059.007": ("JavaScript", "execution"),
    "T1047": ("Windows Management Instrumentation", "execution"),
    "T1053": ("Scheduled Task/Job", "execution"),
    "T1053.005": ("Scheduled Task", "execution"),
    "T1053.003": ("Cron", "execution"),
    "T1204": ("User Execution", "execution"),
    "T1204.002": ("Malicious File", "execution"),
    "T1106": ("Native API", "execution"),
    "T1569": ("System Services", "execution"),
    "T1569.002": ("Service Execution", "execution"),
    "T1129": ("Shared Modules", "execution"),
    "T1609": ("Container Administration Command", "execution"),
    "T1610": ("Deploy Container", "execution"),
    # Persistence
    "T1547": ("Boot or Logon Autostart Execution", "persistence"),
    "T1547.001": ("Registry Run Keys / Startup Folder", "persistence"),
    "T1543": ("Create or Modify System Process", "persistence"),
    "T1543.003": ("Windows Service", "persistence"),
    "T1136": ("Create Account", "persistence"),
    "T1136.001": ("Local Account", "persistence"),
    "T1505": ("Server Software Component", "persistence"),
    "T1505.003": ("Web Shell", "persistence"),
    "T1546": ("Event Triggered Execution", "persistence"),
    "T1546.003": ("WMI Event Subscription", "persistence"),
    "T1574": ("Hijack Execution Flow", "persistence"),
    "T1574.002": ("DLL Side-Loading", "persistence"),
    "T1037": ("Boot or Logon Initialization Scripts", "persistence"),
    "T1554": ("Compromise Host Software Binary", "persistence"),
    # Privilege Escalation
    "T1068": ("Exploitation for Privilege Escalation", "privilege-escalation"),
    "T1548": ("Abuse Elevation Control Mechanism", "privilege-escalation"),
    "T1548.002": ("Bypass User Account Control", "privilege-escalation"),
    "T1055": ("Process Injection", "privilege-escalation"),
    "T1055.001": ("Dynamic-link Library Injection", "privilege-escalation"),
    "T1055.012": ("Process Hollowing", "privilege-escalation"),
    "T1134": ("Access Token Manipulation", "privilege-escalation"),
    "T1611": ("Escape to Host", "privilege-escalation"),
    "T1484": ("Domain or Tenant Policy Modification", "privilege-escalation"),
    "T1484.002": ("Trust Modification", "privilege-escalation"),
    # Defense Evasion
    "T1027": ("Obfuscated Files or Information", "defense-evasion"),
    "T1027.002": ("Software Packing", "defense-evasion"),
    "T1027.010": ("Command Obfuscation", "defense-evasion"),
    "T1027.013": ("Encrypted/Encoded File", "defense-evasion"),
    "T1070": ("Indicator Removal", "defense-evasion"),
    "T1070.001": ("Clear Windows Event Logs", "defense-evasion"),
    "T1070.004": ("File Deletion", "defense-evasion"),
    "T1112": ("Modify Registry", "defense-evasion"),
    "T1562": ("Impair Defenses", "defense-evasion"),
    "T1562.001": ("Disable or Modify Tools", "defense-evasion"),
    "T1218": ("System Binary Proxy Execution", "defense-evasion"),
    "T1218.011": ("Rundll32", "defense-evasion"),
    "T1140": ("Deobfuscate/Decode Files or Information", "defense-evasion"),
    "T1497": ("Virtualization/Sandbox Evasion", "defense-evasion"),
    "T1014": ("Rootkit", "defense-evasion"),
    "T1222": ("File and Directory Permissions Modification", "defense-evasion"),
    "T1202": ("Indirect Command Execution", "defense-evasion"),
    "T1216": ("System Script Proxy Execution", "defense-evasion"),
    "T1553": ("Subvert Trust Controls", "defense-evasion"),
    "T1564": ("Hide Artifacts", "defense-evasion"),
    "T1564.001": ("Hidden Files and Directories", "defense-evasion"),
    "T1550": ("Use Alternate Authentication Material", "defense-evasion"),
    "T1550.002": ("Pass the Hash", "defense-evasion"),
    "T1620": ("Reflective Code Loading", "defense-evasion"),
    # Credential Access
    "T1003": ("OS Credential Dumping", "credential-access"),
    "T1003.001": ("LSASS Memory", "credential-access"),
    "T1003.003": ("NTDS", "credential-access"),
    "T1003.002": ("Security Account Manager", "credential-access"),
    "T1110": ("Brute Force", "credential-access"),
    "T1110.001": ("Password Guessing", "credential-access"),
    "T1110.003": ("Password Spraying", "credential-access"),
    "T1552": ("Unsecured Credentials", "credential-access"),
    "T1552.001": ("Credentials In Files", "credential-access"),
    "T1555": ("Credentials from Password Stores", "credential-access"),
    "T1056": ("Input Capture", "credential-access"),
    "T1056.001": ("Keylogging", "credential-access"),
    "T1040": ("Network Sniffing", "credential-access"),
    "T1558": ("Steal or Forge Kerberos Tickets", "credential-access"),
    "T1558.003": ("Kerberoasting", "credential-access"),
    "T1557": ("Adversary-in-the-Middle", "credential-access"),
    "T1621": ("Multi-Factor Authentication Request Generation", "credential-access"),
    # Discovery
    "T1046": ("Network Service Discovery", "discovery"),
    "T1087": ("Account Discovery", "discovery"),
    "T1087.002": ("Domain Account", "discovery"),
    "T1082": ("System Information Discovery", "discovery"),
    "T1083": ("File and Directory Discovery", "discovery"),
    "T1018": ("Remote System Discovery", "discovery"),
    "T1016": ("System Network Configuration Discovery", "discovery"),
    "T1057": ("Process Discovery", "discovery"),
    "T1120": ("Peripheral Device Discovery", "discovery"),
    "T1069": ("Permission Groups Discovery", "discovery"),
    "T1049": ("System Network Connections Discovery", "discovery"),
    "T1135": ("Network Share Discovery", "discovery"),
    "T1518": ("Software Discovery", "discovery"),
    "T1614": ("System Location Discovery", "discovery"),
    "T1012": ("Query Registry", "discovery"),
    # Lateral Movement
    "T1021": ("Remote Services", "lateral-movement"),
    "T1021.001": ("Remote Desktop Protocol", "lateral-movement"),
    "T1021.002": ("SMB/Windows Admin Shares", "lateral-movement"),
    "T1021.004": ("SSH", "lateral-movement"),
    "T1570": ("Lateral Tool Transfer", "lateral-movement"),
    "T1563": ("Remote Service Session Hijacking", "lateral-movement"),
    "T1210": ("Exploitation of Remote Services", "lateral-movement"),
    "T1534": ("Internal Spearphishing", "lateral-movement"),
    "T1080": ("Taint Shared Content", "lateral-movement"),
    # Collection
    "T1005": ("Data from Local System", "collection"),
    "T1039": ("Data from Network Shared Drive", "collection"),
    "T1115": ("Clipboard Data", "collection"),
    "T1113": ("Screen Capture", "collection"),
    "T1560": ("Archive Collected Data", "collection"),
    "T1560.001": ("Archive via Utility", "collection"),
    "T1074": ("Data Staged", "collection"),
    "T1119": ("Automated Collection", "collection"),
    "T1114": ("Email Collection", "collection"),
    "T1123": ("Audio Capture", "collection"),
    "T1025": ("Data from Removable Media", "collection"),
    # Command and Control
    "T1071": ("Application Layer Protocol", "command-and-control"),
    "T1071.001": ("Web Protocols", "command-and-control"),
    "T1071.004": ("DNS", "command-and-control"),
    "T1105": ("Ingress Tool Transfer", "command-and-control"),
    "T1573": ("Encrypted Channel", "command-and-control"),
    "T1573.002": ("Asymmetric Cryptography", "command-and-control"),
    "T1095": ("Non-Application Layer Protocol", "command-and-control"),
    "T1572": ("Protocol Tunneling", "command-and-control"),
    "T1090": ("Proxy", "command-and-control"),
    "T1090.003": ("Multi-hop Proxy", "command-and-control"),
    "T1132": ("Data Encoding", "command-and-control"),
    "T1008": ("Fallback Channels", "command-and-control"),
    "T1102": ("Web Service", "command-and-control"),
    "T1568": ("Dynamic Resolution", "command-and-control"),
    "T1665": ("Hide Infrastructure", "command-and-control"),
    # Exfiltration
    "T1041": ("Exfiltration Over C2 Channel", "exfiltration"),
    "T1048": ("Exfiltration Over Alternative Protocol", "exfiltration"),
    "T1567": ("Exfiltration Over Web Service", "exfiltration"),
    "T1029": ("Scheduled Transfer", "exfiltration"),
    "T1030": ("Data Transfer Size Limits", "exfiltration"),
    "T1011": ("Exfiltration Over Other Network Medium", "exfiltration"),
    "T1052": ("Exfiltration Over Physical Medium", "exfiltration"),
    # Impact
    "T1486": ("Data Encrypted for Impact", "impact"),
    "T1489": ("Service Stop", "impact"),
    "T1490": ("Inhibit System Recovery", "impact"),
    "T1498": ("Network Denial of Service", "impact"),
    "T1565": ("Data Manipulation", "impact"),
    "T1485": ("Data Destruction", "impact"),
    "T1531": ("Account Access Removal", "impact"),
    "T1491": ("Defacement", "impact"),
    "T1499": ("Endpoint Denial of Service", "impact"),
    "T1529": ("System Shutdown/Reboot", "impact"),
}

SEVERITY_WEIGHT = {
    "critical": 4, "严重": 4, "high": 3, "高": 3,
    "medium": 2, "中": 2, "low": 1, "低": 1, "info": 0, "信息": 0,
}


def tactic_of(tid):
    """技巧 -> 战术；先精确查，再按父技巧查。未知返回 None。"""
    tid = tid.strip().upper()
    if tid in TECHNIQUES:
        return TECHNIQUES[tid][1]
    if "." in tid:
        parent = tid.split(".", 1)[0]
        if parent in TECHNIQUES:
            return TECHNIQUES[parent][1]
        if parent in PARENT_TACTIC:
            return PARENT_TACTIC[parent]
    return PARENT_TACTIC.get(tid)


def name_of(tid):
    tid = tid.strip().upper()
    if tid in TECHNIQUES:
        return TECHNIQUES[tid][0]
    return "(未收录技巧)"


def pick_column(fieldnames, candidates):
    """在 CSV 表头里按候选名（大小写不敏感）找列。"""
    lower = {str(f).strip().lower(): f for f in (fieldnames or [])}
    for cand in candidates:
        if cand.lower() in lower:
            return lower[cand.lower()]
    return None


def read_findings(path):
    """返回 [{technique,title,severity,host}] 列表。"""
    rows = []
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                raise SystemExit("[错误] findings CSV 没有表头：%s" % path)
            tech_col = pick_column(reader.fieldnames, ["technique", "techniques", "attack", "技术", "技巧编号", "technique_id"])
            if not tech_col:
                raise SystemExit(
                    "[错误] findings CSV 缺少 technique 列。当前表头：%s\n"
                    "  请补一列 technique（值如 T1059.001，多条用 ; 分隔）。"
                    % ", ".join(reader.fieldnames)
                )
            title_col = pick_column(reader.fieldnames, ["title", "name", "标题", "名称", "finding"])
            sev_col = pick_column(reader.fieldnames, ["severity", "严重度", "等级"])
            host_col = pick_column(reader.fieldnames, ["host", "asset", "target", "资产", "目标"])
            for row in reader:
                raw = (row.get(tech_col) or "").strip()
                if not raw:
                    continue
                for tid in split_techniques(raw):
                    rows.append({
                        "technique": tid,
                        "title": (row.get(title_col) or "").strip() if title_col else "",
                        "severity": (row.get(sev_col) or "").strip() if sev_col else "",
                        "host": (row.get(host_col) or "").strip() if host_col else "",
                    })
    except OSError as exc:
        raise SystemExit("[错误] 读取 findings 失败：%s（%s）" % (path, exc))
    return rows


def split_techniques(raw):
    """拆分 technique 列：支持 ; , 、 空格 竖线 分隔，统一大写去重。"""
    for sep in ("|", "、", "，", " ", "\t"):
        raw = raw.replace(sep, ",")
    parts = [p.strip().upper() for p in raw.replace(";", ",").split(",")]
    return [p for p in parts if p.startswith("T") and len(p) >= 4]


def build_stats(entries):
    """按战术聚合，返回 (per_tactic, unknown, technique_hits)。"""
    per_tactic = {
        t: {"techniques": set(), "entries": [], "weight": 0}
        for t in TACTIC_IDS
    }
    unknown = {}
    hits = {}
    for entry in entries:
        tid = entry["technique"].upper()
        tactic = tactic_of(tid)
        hits[tid] = hits.get(tid, 0) + 1
        if not tactic:
            unknown.setdefault(tid, []).append(entry)
            continue
        bucket = per_tactic[tactic]
        bucket["techniques"].add(tid)
        bucket["entries"].append(entry)
        bucket["weight"] += SEVERITY_WEIGHT.get(entry.get("severity", "").lower(), 1)
    return per_tactic, unknown, hits


def render_table(per_tactic, unknown, hits, total_entries):
    """覆盖率表（纯文本，等宽）。"""
    mapped_total = len(TECHNIQUES)
    covered = set()
    for tid in hits:
        tactic = tactic_of(tid)
        if tactic:
            covered.add(tid)
    lines = []
    lines.append("=" * 78)
    lines.append("ATT&CK 覆盖率（Enterprise，14 战术）")
    lines.append("=" * 78)
    header = "%-4s %-22s %8s %8s %10s %8s" % ("#", "战术", "技巧数", "发现数", "权重分", "占比")
    lines.append(header)
    lines.append("-" * 78)
    for idx, tactic in enumerate(TACTIC_IDS, 1):
        bucket = per_tactic[tactic]
        share = 100.0 * len(bucket["techniques"]) / max(mapped_total, 1)
        lines.append("%-4d %-22s %8d %8d %10d %7.1f%%" % (
            idx, "%s/%s" % (TACTIC_ZH[tactic], tactic), len(bucket["techniques"]),
            len(bucket["entries"]), bucket["weight"], share,
        ))
    lines.append("-" * 78)
    rate = 100.0 * len(covered) / max(mapped_total, 1)
    lines.append("覆盖技巧：%d / 内置映射 %d（覆盖率 %.1f%%）；发现条目：%d；唯一技巧：%d"
                 % (len(covered), mapped_total, rate, total_entries, len(hits)))
    if unknown:
        lines.append("")
        lines.append("未收录技巧（未计入覆盖率，需人工映射）：")
        for tid in sorted(unknown):
            titles = [e["title"] for e in unknown[tid] if e.get("title")]
            sample = ("  例：" + titles[0]) if titles else ""
            lines.append("  %-12s x%d%s" % (tid, len(unknown[tid]), sample))
    hot = sorted(hits.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    if hot:
        lines.append("")
        lines.append("命中最多：")
        for tid, count in hot:
            lines.append("  %-12s %-40s x%d" % (tid, name_of(tid)[:40], count))
    lines.append("=" * 78)
    return "\n".join(lines), covered, rate, mapped_total


def build_layer(per_tactic, unknown, name="Eta ATT&CK Coverage"):
    """生成 ATT&CK Navigator layer（layer 4.5 / attack 14）。"""
    techniques = []
    for tactic in TACTIC_IDS:
        for tid in sorted(per_tactic[tactic]["techniques"]):
            count = len([e for e in per_tactic[tactic]["entries"] if e["technique"].upper() == tid])
            techniques.append({
                "techniqueID": tid,
                "tactic": tactic,
                "score": min(count * 25, 100),
                "color": "",
                "comment": "命中 %d 次" % count,
                "enabled": True,
            })
    for tid in sorted(unknown):
        techniques.append({
            "techniqueID": tid,
            "tactic": "",
            "score": 25,
            "color": "#ff6666",
            "comment": "未收录/未映射技巧，请人工确认",
            "enabled": True,
        })
    return {
        "name": name,
        "versions": {"attack": "14", "navigator": "4.9.1", "layer": "4.5"},
        "domain": "enterprise-attack",
        "description": "由 mitre_coverage.py 生成：命中技巧按发现次数打分。",
        "filters": {"platforms": ["Windows", "Linux", "macOS", "Network", "Cloud"]},
        "sorting": 0,
        "layout": {"layout": "side", "aggregateFunction": "average", "showID": True,
                    "showName": True, "showAggregateScores": False, "countUnscored": False},
        "hideDisabled": False,
        "techniques": techniques,
        "gradient": {
            "colors": ["#ffffff", "#ff6666"],
            "minValue": 0,
            "maxValue": 100,
        },
        "legendItems": [],
        "metadata": [],
        "links": [],
        "showTacticRowBackground": True,
        "tacticRowBackground": "#dddddd",
        "selectTechniquesAcrossTactics": True,
        "selectSubtechniquesWithParent": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="mitre_coverage.py",
        description="统计 findings 的 ATT&CK 战术覆盖，并生成 Navigator layer JSON。",
        epilog=(
            "示例：\n"
            "  python3 mitre_coverage.py --findings findings.csv\n"
            "  python3 mitre_coverage.py --findings findings.csv --navigator layer.json\n"
            "  python3 mitre_coverage.py --technique T1003.001 --technique T1059 --json"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--findings", metavar="CSV", help="findings CSV 路径（需含 technique 列）")
    parser.add_argument("--technique", action="append", default=[], metavar="TID",
                        help="直接指定技巧编号，可重复（与 --findings 结果合并）")
    parser.add_argument("--navigator", metavar="JSON", help="写出 ATT&CK Navigator layer JSON")
    parser.add_argument("--name", default="Eta ATT&CK Coverage", help="layer 名称")
    parser.add_argument("--json", action="store_true", help="stdout 输出结构化统计 JSON")
    args = parser.parse_args(argv)

    if not args.findings and not args.technique:
        parser.error("至少提供 --findings 或 --technique 之一")

    entries = []
    if args.findings:
        entries.extend(read_findings(args.findings))
    for tid in args.technique:
        for item in split_techniques(tid):
            entries.append({"technique": item, "title": "", "severity": "", "host": ""})

    if not entries:
        sys.stderr.write("[错误] 没有任何有效 technique（值需形如 T1059 或 T1059.001）。\n")
        return 1

    per_tactic, unknown, hits = build_stats(entries)
    table, covered, rate, mapped_total = render_table(per_tactic, unknown, hits, len(entries))

    if args.navigator:
        layer = build_layer(per_tactic, unknown, args.name)
        layer["description"] = (
            "由 mitre_coverage.py 生成；发现条目 %d，覆盖技巧 %d/%d（%.1f%%）。"
            % (len(entries), len(covered), mapped_total, rate)
        )
        try:
            with open(args.navigator, "w", encoding="utf-8") as fh:
                json.dump(layer, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
        except OSError as exc:
            sys.stderr.write("[错误] 写 layer 失败：%s（%s）\n" % (args.navigator, exc))
            return 1

    if args.json:
        payload = {
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "total_entries": len(entries),
            "unique_techniques": len(hits),
            "covered_techniques": len(covered),
            "mapped_total": mapped_total,
            "coverage_rate": round(rate, 2),
            "tactics": {
                t: {
                    "name_en": TACTIC_EN[t],
                    "name_zh": TACTIC_ZH[t],
                    "techniques": sorted(per_tactic[t]["techniques"]),
                    "entries": len(per_tactic[t]["entries"]),
                    "weight": per_tactic[t]["weight"],
                }
                for t in TACTIC_IDS
            },
            "unknown": {k: len(v) for k, v in unknown.items()},
            "navigator": args.navigator or "",
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(table)

    if args.navigator:
        sys.stderr.write("[完成] Navigator layer 已写出：%s\n" % args.navigator)
    return 0


if __name__ == "__main__":
    sys.exit(main())
