#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""recon_normalize.py —— 侦察结果归一化

用途
    把 nmap (-oX 的 XML)、httpx (-json 的 JSONL)、nuclei (-jsonl) 三类最常见
    的侦察输出，合并成一张统一字段的 CSV，方便后续统计、去重、喂给报告脚本。

输入
    nmap XML        : nmap -sV -oX scan.xml ...
    httpx JSONL     : httpx -l hosts.txt -json -o httpx.jsonl
    nuclei JSONL    : nuclei -l urls.txt -jsonl -o nuclei.jsonl
    格式自动识别：文件头含 <nmaprun 视为 nmap，否则按 JSONL 逐行解析。

输出
    CSV 列（固定顺序）：
        host,port,service,product,version,url,tech,severity,source,timestamp
    - host      : IP 或域名（nmap 取 <address>，http 类取输入主机名）
    - port      : 整数端口；未知留空
    - url       : 完整 URL（nuclei 取 matched-at/url；nmap 只有端口时按 scheme 猜）
    - tech      : 技术栈/模板名，多项用 ; 连接
    - severity  : 仅 nuclei 有值，其余为空
    - source    : nmap / httpx / nuclei
    - timestamp : 源里自带的时间，缺失则填采集时刻（UTC，ISO8601）

示例
    # 单文件
    python3 recon_normalize.py -i scan.xml -o recon.csv

    # 多文件 + 通配批量
    python3 recon_normalize.py --glob "out/*.xml" --glob "out/*.jsonl" --out recon.csv

    # 从标准输入读
    cat nuclei.jsonl | python3 recon_normalize.py -i - -o recon.csv

说明
    - 纯标准库，无网络请求。
    - 同一行（十个字段完全相同）只保留一次；输出按 host、port 排序。
    - 没有任何输入文件时打印用法并以退出码 1 结束。
"""

import argparse
import csv
import glob as globlib
import json
import os
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

FIELDS = [
    "host",
    "port",
    "service",
    "product",
    "version",
    "url",
    "tech",
    "severity",
    "source",
    "timestamp",
]

# 常见端口 -> 服务名，nmap 没给 service 名时用于填充与猜 scheme
PORT_SERVICE = {
    21: "ftp", 22: "ssh", 23: "telnet", 25: "smtp", 53: "dns", 67: "dhcp",
    80: "http", 110: "pop3", 111: "rpcbind", 135: "msrpc", 139: "netbios-ssn",
    143: "imap", 389: "ldap", 443: "https", 445: "microsoft-ds", 465: "smtps",
    512: "exec", 513: "login", 514: "shell", 587: "submission", 636: "ldaps",
    873: "rsync", 993: "imaps", 995: "pop3s", 1080: "socks", 1433: "mssql",
    1521: "oracle", 2049: "nfs", 2181: "zookeeper", 2375: "docker", 2376: "docker-tls",
    3000: "http", 3306: "mysql", 3389: "rdp", 4444: "http", 5000: "http",
    5432: "postgresql", 5601: "kibana", 5672: "amqp", 5900: "vnc", 5985: "winrm",
    5986: "winrm-tls", 6379: "redis", 6443: "kube-apiserver", 7001: "weblogic",
    8000: "http", 8009: "ajp13", 8080: "http-proxy", 8081: "http", 8443: "https-alt",
    8888: "http", 9000: "http", 9090: "http", 9200: "elasticsearch", 9300: "elasticsearch",
    11211: "memcached", 15672: "rabbitmq-mgmt", 27017: "mongodb",
}

TLS_PORTS = {443, 465, 636, 993, 995, 2376, 5986, 6443, 8443}

NMAP_NS = "{http://nmap.org/book/output-formatter-dtd}"


def utc_now():
    """当前 UTC 时间，形如 2025-01-31T08:00:00Z。"""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean(value):
    """把任意值压成单行字符串，避免 CSV 里出现换行破坏表格。"""
    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        value = ";".join(str(v) for v in value if v not in (None, ""))
    text = str(value).strip()
    return " ".join(text.split())


def guess_url(host, port, service):
    """只有 host:port 时，按端口/服务名猜一个可点击的 URL。"""
    if not host:
        return ""
    svc = (service or "").lower()
    if port:
        if port in TLS_PORTS or svc in ("https", "https-alt", "ssl/http"):
            return "https://%s:%d/" % (host, port)
        if svc.startswith("http") or PORT_SERVICE.get(port) == "http":
            plain = "%s:%d" % (host, port)
            return "http://%s/" % plain if port not in (80, 8080) else "http://%s/" % plain
        return "%s:%d" % (host, port)
    return host


def read_text(path):
    """读入整份文本；'-' 表示标准输入。返回 (text, label)。"""
    if path == "-":
        return sys.stdin.read(), "stdin"
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(), path
    except OSError as exc:
        raise SystemExit("[错误] 读取失败：%s（%s）" % (path, exc))


def sniff_text(text):
    """按内容判断格式：nmap / jsonl / None。"""
    stripped = text.lstrip("\ufeff \t\r\n")
    if stripped.startswith("<") and "nmaprun" in text[:4096]:
        return "nmap"
    for line in stripped.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("{"):
            return "jsonl"
        break
    return None


# --------------------------------------------------------------------------
# nmap XML
# --------------------------------------------------------------------------
def parse_nmap_text(text, label):
    rows = []
    try:
        root = ET.fromstring(text.lstrip("\ufeff"))
    except ET.ParseError as exc:
        raise SystemExit("[错误] nmap XML 解析失败：%s（%s）" % (label, exc))
    started = root.get("startstr") or ""
    timestamp = ""
    if root.get("start"):
        try:
            timestamp = datetime.fromtimestamp(
                int(root.get("start")), tz=timezone.utc
            ).strftime("%Y-%m-%dT%H:%M:%SZ")
        except (ValueError, OSError, OverflowError):
            timestamp = started

    for host_node in root.iter("host"):
        status = host_node.find("status")
        if status is not None and status.get("state") not in (None, "up"):
            continue
        host = ""
        for addr in host_node.findall("address"):
            if addr.get("addrtype") in ("ipv4", "ipv6"):
                host = addr.get("addr") or ""
                break
        if not host:
            host = clean(host_node.findtext("hostnames/hostname"))
        for port_node in host_node.findall("ports/port"):
            state_node = port_node.find("state")
            state = state_node.get("state") if state_node is not None else "open"
            if state not in ("open", "open|filtered"):
                continue
            try:
                port = int(port_node.get("portid", "0"))
            except ValueError:
                port = 0
            svc = port_node.find("service")
            if svc is None:
                svc = ET.Element("service")
            service = clean(svc.get("name")) or PORT_SERVICE.get(port, "")
            rows.append(
                {
                    "host": host,
                    "port": port,
                    "service": clean(service),
                    "product": clean(svc.get("product")),
                    "version": clean(
                        " ".join(
                            x for x in (svc.get("version"), svc.get("extrainfo")) if x
                        )
                    ),
                    "url": guess_url(host, port, service),
                    "tech": clean(
                        ";".join(
                            x.get("id", "") for x in port_node.findall("script")
                        )
                    ),
                    "severity": "",
                    "source": "nmap",
                    "timestamp": timestamp or utc_now(),
                }
            )
    return rows


# --------------------------------------------------------------------------
# httpx / nuclei JSONL
# --------------------------------------------------------------------------
def iter_json_lines(lines, label):
    """逐行产出 (行号, dict)，坏行跳过并计数。"""
    bad = 0
    for idx, line in enumerate(lines, 1):
        line = line.strip().lstrip("\ufeff")
        if not line:
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            bad += 1
            continue
        if isinstance(obj, dict):
            yield idx, obj
    if bad:
        sys.stderr.write("[提示] %s 有 %d 行不是合法 JSON，已跳过\n" % (label, bad))


def kind_of_jsonl(lines, label):
    """采样前若干行，判断是 nuclei 还是 httpx。"""
    for idx, obj in iter_json_lines(lines, label):
        if "template-id" in obj or "template" in obj or "info" in obj and "matched-at" in obj:
            return "nuclei"
        if any(k in obj for k in ("tech", "webserver", "status_code", "title", "scheme")):
            return "httpx"
        if idx > 20:
            break
    return "httpx"


def parse_httpx(lines, label):
    rows = []
    for _, obj in iter_json_lines(lines, label):
        host = clean(obj.get("host") or obj.get("input") or "")
        if host and "://" in host:
            host = host.split("://", 1)[1]
        host = host.split("/", 1)[0].split("?", 1)[0]
        port = obj.get("port")
        if not port:
            port = 443 if clean(obj.get("scheme")).lower() == "https" else 80
        try:
            port = int(port)
        except (TypeError, ValueError):
            port = 0
        tech = obj.get("tech") or []
        if isinstance(tech, str):
            tech = [tech]
        url = clean(obj.get("url")) or clean(obj.get("input"))
        rows.append(
            {
                "host": host,
                "port": port,
                "service": clean(obj.get("scheme")) or PORT_SERVICE.get(port, ""),
                "product": clean(obj.get("webserver")),
                "version": "",
                "url": url,
                "tech": clean(tech),
                "severity": "",
                "source": "httpx",
                "timestamp": clean(obj.get("timestamp")) or utc_now(),
            }
        )
    return rows


def parse_nuclei(lines, label):
    rows = []
    for _, obj in iter_json_lines(lines, label):
        info = obj.get("info") or {}
        if not isinstance(info, dict):
            info = {}
        host = clean(obj.get("host") or obj.get("matched-at") or obj.get("url"))
        url = clean(obj.get("matched-at")) or clean(obj.get("url")) or host
        port = 0
        if ":" in host and "://" in host:
            try:
                port = int(host.split("://", 1)[1].split("/", 1)[0].split(":")[1])
            except (IndexError, ValueError):
                port = 0
        if not port:
            scheme = host.split("://", 1)[0] if "://" in host else "http"
            port = 443 if scheme == "https" else 80
        tags = info.get("tags") or []
        if isinstance(tags, str):
            tags = [tags]
        tech = [clean(obj.get("template-id") or obj.get("template") or "")]
        tech.extend(clean(t) for t in tags if t)
        rows.append(
            {
                "host": host.split("://", 1)[-1].split("/", 1)[0],
                "port": port,
                "service": host.split("://", 1)[0] if "://" in host else "http",
                "product": clean(obj.get("template-id") or obj.get("template")),
                "version": "",
                "url": url,
                "tech": clean([t for t in tech if t]),
                "severity": clean(info.get("severity")),
                "source": "nuclei",
                "timestamp": clean(obj.get("timestamp")) or utc_now(),
            }
        )
    return rows


def load_file(path):
    """识别格式并解析，返回 (行列表, 格式名)；未知格式抛 SystemExit。"""
    text, label = read_text(path)
    kind = sniff_text(text)
    if kind == "nmap":
        return parse_nmap_text(text, label), "nmap"
    if kind == "jsonl":
        lines = text.splitlines()
        sub = kind_of_jsonl(lines, label)
        if sub == "nuclei":
            return parse_nuclei(lines, label), "nuclei"
        return parse_httpx(lines, label), "httpx"
    raise SystemExit(
        "[错误] 无法识别输入格式：%s\n"
        "  支持：nmap -oX 的 XML；httpx -json 的 JSONL；nuclei -jsonl 的 JSONL。" % label
    )


def sort_key(row):
    """host 能当 IP 解析时按数值排序，否则按字符串；再按端口。"""
    host = row.get("host") or ""
    parts = host.split(".")
    if len(parts) == 4 and all(p.isdigit() and 0 <= int(p) <= 255 for p in parts):
        host_key = (0, tuple(int(p) for p in parts))
    else:
        host_key = (1, host)
    return (host_key, int(row.get("port") or 0), row.get("url") or "")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="recon_normalize.py",
        description="把 nmap XML / httpx JSONL / nuclei JSONL 归一化成统一 CSV。",
        epilog=(
            "示例：\n"
            "  python3 recon_normalize.py -i scan.xml -o recon.csv\n"
            "  python3 recon_normalize.py --glob 'out/*.xml' --glob 'out/*.jsonl' --out all.csv\n"
            "  cat nuclei.jsonl | python3 recon_normalize.py -i - -o nuclei.csv"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-i", "--in", dest="inputs", action="append", default=[],
        metavar="FILE", help="输入文件，可重复；'-' 表示标准输入",
    )
    parser.add_argument(
        "--glob", dest="globs", action="append", default=[], metavar="PATTERN",
        help="通配符批量输入，可重复，例如 'out/*.xml'",
    )
    parser.add_argument(
        "-o", "--out", default="-", metavar="CSV",
        help="输出的 CSV 路径，默认 '-'（标准输出）",
    )
    parser.add_argument(
        "--quiet", action="store_true", help="不打印统计信息到 stderr",
    )
    args = parser.parse_args(argv)

    # 展开通配
    files = list(args.inputs)
    for pattern in args.globs:
        matched = sorted(globlib.glob(pattern))
        if not matched:
            sys.stderr.write("[提示] 通配符没有匹配到文件：%s\n" % pattern)
        files.extend(matched)

    # 去重保持顺序
    unique_files = []
    for item in files:
        if item not in unique_files:
            unique_files.append(item)
    files = unique_files

    if not files:
        sys.stderr.write("[错误] 没有输入文件。\n\n")
        parser.print_help(sys.stderr)
        return 1

    rows = []
    stats = {}
    for path in files:
        if path != "-" and not os.path.isfile(path):
            sys.stderr.write("[错误] 文件不存在：%s\n" % path)
            return 1
        try:
            parsed, kind = load_file(path)
        except OSError as exc:
            sys.stderr.write("[错误] 读取失败：%s（%s）\n" % (path, exc))
            return 1
        stats[kind] = stats.get(kind, 0) + len(parsed)
        rows.extend(parsed)

    # 全字段去重
    uniq = {}
    for row in rows:
        key = tuple(clean(row.get(f, "")) for f in FIELDS)
        if key not in uniq:
            uniq[key] = row
    merged = sorted(uniq.values(), key=sort_key)

    out_fh = sys.stdout if args.out == "-" else open(args.out, "w", encoding="utf-8", newline="")
    try:
        writer = csv.DictWriter(out_fh, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in merged:
            writer.writerow({k: clean(row.get(k, "")) for k in FIELDS})
    finally:
        if out_fh is not sys.stdout:
            out_fh.close()

    if not args.quiet:
        detail = ", ".join("%s=%d" % (k, v) for k, v in sorted(stats.items())) or "无"
        sys.stderr.write(
            "[完成] 输入 %d 个文件（%s）；合并 %d 行，去重后 %d 行 -> %s\n"
            % (len(files), detail, len(rows), len(merged), args.out)
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
