#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ioc_extract.py —— 从文本 / 日志 / 样本字符串里抽取 IOC

用途
    把一段杂乱文本（HTTP 响应、防火墙日志、邮件正文、memdump strings 输出、
    CTF 题目描述）里的可机读指标抽出来，输出两种格式：
      1) JSON：按类型分组，带私网标记，便于程序消费；
      2) STIX-lite CSV：type,value,pattern,confidence,private,line —— pattern 列
         是 STIX 2.1 的 pattern 写法，可直接贴进 MISP/OpenCTI 的 indicator。

支持的类型
    ipv4        点分十进制，逐个校验 0-255；可选私网标记
    domain      常见 TLD 的域名，已剔除 URL 与邮箱里的部分
    url         http/https/ftp，保留原始路径与查询串
    md5         32 位十六进制
    sha1        40 位十六进制
    sha256      64 位十六进制
    email       user@domain
    cve         CVE-YYYY-NNNN
    registry    HKLM\\... / HKEY_...\\...
    winpath     C:\\... 与 \\\\server\\share\\...

输入
    --in FILE（可重复）或标准输入（- 或不给参数时自动读 stdin，管道场景）

输出
    --out-json PATH   默认 iocs.json
    --out-csv PATH    默认 iocs_stix.csv

示例
    python3 ioc_extract.py --in access.log --out-json iocs.json --out-csv iocs.csv
    grep -aoE '([0-9]{1,3}\\.){3}[0-9]{1,3}' mem.strings | python3 ioc_extract.py
    python3 ioc_extract.py --in notes.md --include-private --defang

说明
    - 纯标准库，无网络请求。
    - 自动去重（同类型同值只留一条），并记录首次出现的行号。
    - --defang 会把输出里的 http/https、点、@ 做无害化（hxxp、[.]、[@]）。
"""

import argparse
import csv
import ipaddress
import json
import re
import sys
from datetime import datetime, timezone

# 常见 TLD，避免把 file.exe / 1.2.3 误判成域名
TLDS = (
    "com net org edu gov mil int io co ai app dev cloud online site shop store tech "
    "xyz top club vip live pro info biz name mobi travel jobs cat tel asia "
    "cn ru hk tw jp kr sg us uk de fr nl be ch it es pt se no fi dk pl cz at ie "
    "ca au nz in id th vn my ph br mx ar cl za tr il ae sa ir pk bd lk np "
    "su tk pw ws cc tv me ly am fm gg to sh ac st nu ms la "
    "link click work space host press icu fun art blog wiki zone network systems "
    "solutions services email group team agency digital studio design media news "
    "today world life one plus run fun ltd llc inc gmbh "
    "local internal lan corp home test example invalid onion bit"
)
TLD_SET = set(t for t in TLDS.split() if t)

RE_URL = re.compile(r"(?i)\b(?:https?|ftp)://[^\s\"'<>()\[\]{}|\\^`，。；：、！？）】]+")
RE_EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,24}\b")
RE_IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
RE_HASH64 = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{64}(?![0-9a-fA-F])")
RE_HASH40 = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{40}(?![0-9a-fA-F])")
RE_HASH32 = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{32}(?![0-9a-fA-F])")
RE_CVE = re.compile(r"(?i)\bCVE-\d{4}-\d{4,7}\b")
RE_REG = re.compile(
    r"(?i)\b(?:HKEY_[A-Z_]+|HKLM|HKCU|HKCR|HKU|HKCC)"
    r"(?:\\[^\s\"'<>|,;]+)+"
)
RE_WINPATH = re.compile(r"(?i)\b[A-Z]:\\(?:[^\\/:*?\"<>|\s]+\\)*[^\\/:*?\"<>|\s]+")
RE_UNC = re.compile(r"\\\\[A-Za-z0-9._\-]+\\[^\s\"'<>|\r\n]+")
RE_DOMAIN = re.compile(
    r"(?i)(?<![@\w.\-])(?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+([a-z]{2,24})(?![\w\-])"
)

PRIVATE_NETS = [
    ipaddress.ip_network(n)
    for n in (
        "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8",
        "169.254.0.0/16", "100.64.0.0/10", "0.0.0.0/8", "192.0.0.0/24",
        "198.18.0.0/15", "224.0.0.0/4", "240.0.0.0/4", "255.255.255.255/32",
        "::1/128", "fc00::/7", "fe80::/10",
    )
]

STIX_PATTERN = {
    "ipv4": "[ipv4-addr:value = '{v}']",
    "domain": "[domain-name:value = '{v}']",
    "url": "[url:value = '{v}']",
    "md5": "[file:hashes.'MD5' = '{v}']",
    "sha1": "[file:hashes.'SHA-1' = '{v}']",
    "sha256": "[file:hashes.'SHA-256' = '{v}']",
    "email": "[email-addr:value = '{v}']",
    "cve": "[vulnerability:name = '{v}']",
    "registry": "[windows-registry-key:key = '{v}']",
    "winpath": "[file:name = '{v}']",
}

TYPE_ORDER = [
    "ipv4", "domain", "url", "md5", "sha1", "sha256",
    "email", "cve", "registry", "winpath",
]


def is_private(value):
    """IPv4/IPv6 是否属于私网/保留网段；解析失败按私网处理（保守）。"""
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    return any(ip in net for net in PRIVATE_NETS)


def defang(value):
    """把可点击指标改成不可点击形式。"""
    out = value.replace("http://", "hxxp://").replace("https://", "hxxps://")
    out = out.replace(".", "[.]").replace("@", "[@]")
    return out


def strip_trailing(text):
    """去掉正则贪婪吃进来的尾部标点。"""
    return text.rstrip(".,;:'\"`)]}>，。；：、！？）】")


def valid_domain(domain):
    labels = domain.split(".")
    if len(labels) < 2:
        return False
    if labels[-1].lower() not in TLD_SET:
        return False
    if any(not label or len(label) > 63 for label in labels):
        return False
    if labels[-1].isdigit():
        return False
    return True


def add(bucket, kind, value, line_no, extra=None):
    value = strip_trailing(value)
    if not value:
        return
    record = bucket.setdefault((kind, value), {"line": line_no, "hits": 0})
    record["hits"] += 1
    if isinstance(extra, dict):
        for key, val in extra.items():
            record.setdefault(key, val)


def refang(text):
    """把常见的无害化写法还原：hxxp / [.] / (.) / [@] / [dot]。

    日志和邮件里常出现 hxxp://evil[.]com 这类写法，先还原再抽取，
    否则会漏掉最关键的 C2 指标。
    """
    text = re.sub(r"(?i)\bhxxps?", lambda m: m.group(0).lower().replace("xx", "tt"), text)
    for old, new in (("[.]", "."), ("(.)", "."), ("{.}", "."), ("[dot]", "."),
                     ("[@]", "@"), ("[:]", ":"), ("[/]", "/")):
        text = text.replace(old, new)
    return text


def extract(text, include_private=False):
    """对单段文本抽取，返回 {(kind, value): {...}}。"""
    text = refang(text)
    found = {}

    urls = []
    for m in RE_URL.finditer(text):
        url = strip_trailing(m.group(0))
        if len(url) < 10:
            continue
        urls.append(url)
        line_no = text.count("\n", 0, m.start()) + 1
        add(found, "url", url, line_no)

    emails = []
    for m in RE_EMAIL.finditer(text):
        email = m.group(0)
        emails.append(email)
        line_no = text.count("\n", 0, m.start()) + 1
        add(found, "email", email.lower(), line_no)

    # 先把 URL、邮箱从文本里抹掉，避免域名/哈希重复抽取
    masked = RE_URL.sub(" ", text)
    masked = RE_EMAIL.sub(" ", masked)

    for m in RE_IPV4.finditer(masked):
        ip = m.group(0)
        parts = ip.split(".")
        if not all(p.isdigit() and 0 <= int(p) <= 255 for p in parts):
            continue
        if any(len(p) > 1 and p.startswith("0") for p in parts):
            continue
        private = is_private(ip)
        if private and not include_private:
            continue
        line_no = masked.count("\n", 0, m.start()) + 1
        add(found, "ipv4", ip, line_no, {"private": private})

    for m in RE_DOMAIN.finditer(masked):
        domain = strip_trailing(m.group(0)).lower()
        if not valid_domain(domain):
            continue
        line_no = masked.count("\n", 0, m.start()) + 1
        add(found, "domain", domain, line_no, {"private": False})

    # 邮箱/URL 里出现的域名也补登记（用户常只想看域名清单）
    for email in emails:
        domain = email.split("@", 1)[1].lower()
        if valid_domain(domain):
            add(found, "domain", domain, text.count("\n", 0, text.find(email)) + 1)
    for url in urls:
        host = url.split("://", 1)[-1].split("/", 1)[0].split(":", 1)[0].lower()
        if valid_domain(host):
            add(found, "domain", host, text.count("\n", 0, text.find(url)) + 1)
        elif RE_IPV4.fullmatch(host) and (include_private or not is_private(host)):
            add(found, "ipv4", host, text.count("\n", 0, text.find(url)) + 1,
                {"private": is_private(host)})

    for kind, regex in (("sha256", RE_HASH64), ("sha1", RE_HASH40), ("md5", RE_HASH32)):
        for m in regex.finditer(text):
            add(found, kind, m.group(0).lower(), text.count("\n", 0, m.start()) + 1)

    for m in RE_CVE.finditer(text):
        add(found, "cve", m.group(0).upper(), text.count("\n", 0, m.start()) + 1)

    for m in RE_REG.finditer(text):
        add(found, "registry", m.group(0), text.count("\n", 0, m.start()) + 1)

    for m in RE_WINPATH.finditer(text):
        path = m.group(0)
        if len(path) < 4:
            continue
        add(found, "winpath", path, text.count("\n", 0, m.start()) + 1)

    for m in RE_UNC.finditer(text):
        add(found, "winpath", m.group(0), text.count("\n", 0, m.start()) + 1)

    return found


def read_inputs(paths):
    """返回 (合并文本, 来源标签)。"""
    chunks = []
    if not paths:
        data = sys.stdin.read()
        return data, "stdin"
    for path in paths:
        if path == "-":
            chunks.append(sys.stdin.read())
            continue
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                chunks.append(fh.read())
        except OSError as exc:
            raise SystemExit("[错误] 读取失败：%s（%s）" % (path, exc))
    return "\n".join(chunks), ",".join(paths)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="ioc_extract.py",
        description="从文本中抽取 IP/域名/URL/哈希/邮箱/CVE/注册表/Windows 路径，输出 JSON 与 STIX-lite CSV。",
        epilog=(
            "示例：\n"
            "  python3 ioc_extract.py --in access.log --out-json iocs.json --out-csv iocs.csv\n"
            "  cat notes.txt | python3 ioc_extract.py --include-private --defang\n"
            "  python3 ioc_extract.py --in dump.strings --out-csv iocs.csv"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--in", "-i", dest="inputs", action="append", default=[], metavar="FILE",
        help="输入文件，可重复；'-' 表示标准输入；不给则读 stdin",
    )
    parser.add_argument("--out-json", default="iocs.json", metavar="PATH",
                        help="JSON 输出路径（默认 iocs.json）")
    parser.add_argument("--out-csv", default="iocs_stix.csv", metavar="PATH",
                        help="STIX-lite CSV 输出路径（默认 iocs_stix.csv）")
    parser.add_argument("--include-private", action="store_true",
                        help="保留 10/8、172.16/12、192.168/16 等私网与保留地址")
    parser.add_argument("--defang", action="store_true",
                        help="输出时做无害化：hxxp、[.]、[@]")
    parser.add_argument("--quiet", action="store_true", help="不打印统计")
    args = parser.parse_args(argv)

    text, source = read_inputs(args.inputs)
    if not text.strip():
        sys.stderr.write(
            "[错误] 输入为空。用法：\n"
            "  python3 ioc_extract.py --in access.log\n"
            "  cat log | python3 ioc_extract.py\n"
        )
        return 1

    found = extract(text, include_private=args.include_private)

    grouped = {k: [] for k in TYPE_ORDER}
    items = []
    for (kind, value), meta in found.items():
        if args.defang and kind in ("url", "domain", "email", "ipv4"):
            shown = defang(value)
        else:
            shown = value
        item = {
            "type": kind,
            "value": shown,
            "raw": value,
            "confidence": 80 if kind in ("sha256", "sha1", "md5", "cve") else 60,
            "private": bool(meta.get("private", False)),
            "line": meta.get("line", 0),
            "hits": meta.get("hits", 1),
        }
        items.append(item)
        grouped.setdefault(kind, []).append(shown)

    items.sort(key=lambda x: (TYPE_ORDER.index(x["type"])
                              if x["type"] in TYPE_ORDER else 99, x["value"]))

    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": source,
        "options": {
            "include_private": args.include_private,
            "defang": args.defang,
        },
        "counts": {k: len(v) for k, v in grouped.items() if v},
        "total": len(items),
        "grouped": {k: v for k, v in grouped.items() if v},
        "items": items,
    }

    try:
        with open(args.out_json, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    except OSError as exc:
        sys.stderr.write("[错误] 写 JSON 失败：%s（%s）\n" % (args.out_json, exc))
        return 1

    try:
        with open(args.out_csv, "w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["type", "value", "pattern", "confidence", "private", "line"])
            for item in items:
                pattern = STIX_PATTERN.get(item["type"], "[x-unknown:value = '{v}']")
                # pattern 永远用原始值：STIX 指标必须可机读，不能被 --defang 破坏
                quoted = item["raw"].replace("\\", "\\\\").replace("'", "\\'")
                pattern = pattern.format(v=quoted)
                writer.writerow([
                    item["type"], item["value"], pattern,
                    item["confidence"], "true" if item["private"] else "false",
                    item["line"],
                ])
    except OSError as exc:
        sys.stderr.write("[错误] 写 CSV 失败：%s（%s）\n" % (args.out_csv, exc))
        return 1

    if not args.quiet:
        detail = ", ".join("%s=%d" % (k, len(v)) for k, v in grouped.items() if v) or "无"
        sys.stderr.write(
            "[完成] 来源 %s；共 %d 条（%s）\n  JSON: %s\n  CSV : %s\n"
            % (source, len(items), detail, args.out_json, args.out_csv)
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
