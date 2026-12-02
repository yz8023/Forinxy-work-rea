#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""yara_from_iocs.py —— 从 IOC 清单生成 YARA 规则骨架

用途
   把 IOC（字符串、十六进制片段、文件路径）快速变成一条能编译、能跑的 YARA
   规则骨架：自动转义、去重、编号、生成 meta 与 condition。适合"先出规则再人工
   收敛"的场景（例如应急时把一批可疑域名/互斥体/路径变成狩猎规则）。

输入
    --in FILE        IOC 清单，一行一条；支持三类写法：
                       string:evil.example.com       显式字符串
                       hex:4D5A9000                  十六进制片段（可含 ?? 通配）
                       file:C:\\Windows\\Temp\\a.exe  文件路径
                     也支持裸写自动识别：含反斜杠/盘符判为路径，偶数位纯 hex 且长度
                     >=8 判为十六进制，其余为字符串。
                     '#' 开头为注释；空行忽略。
    --stdin          从标准输入读清单（与 --in 可混用）

输出
    --out PATH       规则文件路径；默认 stdout
    --name           规则名（默认 IOC_<日期>）
    --condition      all / any / count（count 需配 --min-count），默认 all
    --author/--description  写进 meta
    --nocase         文本字符串加 nocase
    --wide           文本字符串加 wide（默认 ascii + wide）

示例
    python3 yara_from_iocs.py --in iocs.txt --name APT_X_Mutex --condition all -o apt_x.yar
    python3 yara_from_iocs.py --in paths.txt --condition any --author "蓝队" --description "临时狩猎"
    printf 'hex:4D5A90\\nstring:Global\\\\EvilMutex\\n' | python3 yara_from_iocs.py --stdin

说明
    - 纯标准库，不联网，不依赖 yara-python。
    - 生成的规则一定能通过语法；但字符串太短（<4 字节）会提示误报风险。
    - 十六进制通配符只接受 ?? / ? 写法，长度必须为偶数。
"""

import argparse
import re
import sys
from datetime import datetime

NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")


def yara_escape(text):
    """YARA 双引号字符串转义：反斜杠、引号、控制字符。"""
    out = []
    for ch in text:
        code = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif code < 0x20:
            out.append("\\x%02x" % code)
        else:
            out.append(ch)
    return "".join(out)


def normalize_hex(text):
    """'4D 5A 90' / '4d5a90' / '4D??5A' -> '4D 5A 90'（小写 ?? 保留）。"""
    raw = text.strip().replace("0x", "").replace("0X", "")
    raw = re.sub(r"[\s:,\-]", "", raw)
    if len(raw) % 2:
        raise ValueError("十六进制片段长度必须为偶数：%s" % text)
    if not re.fullmatch(r"[0-9a-fA-F?]*", raw):
        raise ValueError("十六进制片段含非法字符：%s" % text)
    parts = []
    for i in range(0, len(raw), 2):
        chunk = raw[i:i + 2]
        parts.append("??" if chunk in ("??", "?") else chunk.upper())
    return " ".join(parts)


def auto_detect(value):
    """裸行自动判别类型。"""
    text = value.strip()
    if re.fullmatch(r"(?:[0-9a-fA-F?]{2}[\s:\-]?)+", text) and len(re.sub(r"[\s:\-]", "", text)) >= 8:
        return "hex"
    if re.match(r"^[A-Za-z]:\\", text) or text.startswith("\\\\"):
        return "file"
    if "/" in text and "://" not in text and len(text.split("/")) >= 3:
        return "file"
    return "string"


def parse_line(line, line_no):
    """解析一行 IOC，返回 (kind, value) 或 None（注释/空行）。"""
    text = line.strip()
    if not text or text.startswith("#") or text.startswith("//"):
        return None
    m = re.match(r"(?i)^(string|str|text|hex|bytes|file|path)\s*[:=]\s*(.+)$", text)
    if m:
        kind = m.group(1).lower()
        value = m.group(2).strip().strip('"').strip("'")
        kind = {"str": "string", "text": "string", "bytes": "hex", "path": "file"}.get(kind, kind)
    else:
        value = text.strip().strip('"').strip("'")
        kind = auto_detect(value)
    if not value:
        return None
    return kind, value


def build_rule(items, name, condition, min_count, author, description, nocase, wide, tags):
    """拼出完整 YARA 规则文本。"""
    strings = []
    index = 1
    for kind, value in items:
        ident = "$s%d" % index
        index += 1
        if kind == "hex":
            pattern = normalize_hex(value)
            strings.append('        %-6s = { %s }' % (ident, pattern))
        else:
            modifiers = []
            if kind == "file":
                modifiers = ["ascii", "wide", "fullword"] if wide else ["ascii", "fullword"]
            else:
                modifiers = ["ascii", "wide"] if wide else ["ascii"]
            if nocase:
                modifiers.append("nocase")
            line = '        %-6s = "%s" %s' % (
                ident, yara_escape(value), " ".join(modifiers))
            strings.append(line.rstrip())

    if condition == "any":
        cond = "any of them"
    elif condition == "count":
        cond = "%d of them" % min_count
    else:
        cond = "all of them"

    today = datetime.now().strftime("%Y-%m-%d")
    lines = []
    lines.append("/*")
    lines.append("    由 yara_from_iocs.py 自动生成，请人工复核后再上线。")
    lines.append("    生成时间：%s" % today)
    lines.append("    说明：字符串越短误报越高；文件路径规则建议配合 filesize / PE 头做二次约束。")
    lines.append("*/")
    lines.append("")
    lines.append("rule %s" % name)
    lines.append("{")
    lines.append("    meta:")
    lines.append('        author      = "%s"' % yara_escape(author))
    lines.append('        date        = "%s"' % today)
    lines.append('        description = "%s"' % yara_escape(description))
    lines.append('        generator   = "yara_from_iocs.py"')
    lines.append('        ioc_count   = %d' % len(items))
    if tags:
        lines.append("    tags:")
        for tag in tags:
            lines.append("        %s" % tag)
    lines.append("")
    lines.append("    strings:")
    lines.extend(strings)
    lines.append("")
    lines.append("    condition:")
    lines.append("        %s" % cond)
    lines.append("}")
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="yara_from_iocs.py",
        description="把字符串/十六进制片段/文件路径清单生成 YARA 规则骨架（自动转义、去重、加 meta 与 condition）。",
        epilog=(
            "示例：\n"
            "  python3 yara_from_iocs.py --in iocs.txt --name APT_X --out apt_x.yar\n"
            "  printf 'string:EvilMutex\\nhex:4D5A90\\n' | python3 yara_from_iocs.py --stdin --condition any\n"
            "  python3 yara_from_iocs.py --in paths.txt --condition count --min-count 2"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--in", dest="inputs", action="append", default=[], metavar="FILE",
                        help="IOC 清单文件，可重复")
    parser.add_argument("--stdin", action="store_true", help="从标准输入追加读取")
    parser.add_argument("--out", "-o", metavar="PATH", help="输出规则文件（默认 stdout）")
    parser.add_argument("--name", default="", help="规则名（默认 IOC_<YYYYmmdd>）")
    parser.add_argument("--condition", choices=["all", "any", "count"], default="all",
                        help="匹配条件：all of them / any of them / N of them（默认 all）")
    parser.add_argument("--min-count", type=int, default=2, help="--condition count 时的 N（默认 2）")
    parser.add_argument("--author", default="Eta 逆向知识库", help="meta.author")
    parser.add_argument("--description", default="由 IOC 清单生成的候选规则，需人工收敛", help="meta.description")
    parser.add_argument("--tag", action="append", default=[], help="额外 tag，可重复")
    parser.add_argument("--nocase", action="store_true", help="文本字符串加 nocase")
    parser.add_argument("--no-wide", action="store_true", help="文本字符串只加 ascii（默认 ascii + wide）")
    args = parser.parse_args(argv)

    name = args.name or ("IOC_" + datetime.now().strftime("%Y%m%d"))
    name = re.sub(r"[^A-Za-z0-9_]", "_", name)
    if not NAME_RE.match(name):
        sys.stderr.write("[错误] 规则名不合法：%s（需字母/下划线开头，仅含字母数字下划线）\n" % name)
        return 2

    raw_lines = []
    for path in args.inputs:
        try:
            with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
                for line_no, line in enumerate(fh, 1):
                    raw_lines.append((path, line_no, line))
        except OSError as exc:
            sys.stderr.write("[错误] 读取失败：%s（%s）\n" % (path, exc))
            return 1
    if args.stdin:
        for line_no, line in enumerate(sys.stdin, 1):
            raw_lines.append(("stdin", line_no, line))

    if not raw_lines:
        sys.stderr.write(
            "[错误] 没有输入。用法：\n"
            "  python3 yara_from_iocs.py --in iocs.txt --name RULE_NAME\n"
            "  printf 'string:EvilMutex\\n' | python3 yara_from_iocs.py --stdin\n"
        )
        return 1

    items = []
    seen = set()
    skipped = []
    for source, line_no, line in raw_lines:
        parsed = parse_line(line, line_no)
        if not parsed:
            continue
        kind, value = parsed
        if kind == "hex":
            try:
                value = normalize_hex(value)
            except ValueError as exc:
                skipped.append("%s:%d %s" % (source, line_no, exc))
                continue
        key = (kind, value.lower() if kind != "hex" else value)
        if key in seen:
            continue
        seen.add(key)
        items.append((kind, value))

    if not items:
        sys.stderr.write("[错误] 清单里没有可用 IOC（全部为空/注释/非法）。\n")
        for note in skipped:
            sys.stderr.write("  %s\n" % note)
        return 1

    short = [v for k, v in items if k != "hex" and 0 < len(v) < 4]
    text = build_rule(
        items, name, args.condition, max(1, args.min_count), args.author,
        args.description, args.nocase, not args.no_wide, args.tag,
    )

    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        except OSError as exc:
            sys.stderr.write("[错误] 写文件失败：%s（%s）\n" % (args.out, exc))
            return 1
        sys.stderr.write("[完成] 规则 %s：%d 条 IOC -> %s\n" % (name, len(items), args.out))
    else:
        sys.stdout.write(text)

    if skipped:
        sys.stderr.write("[提示] 跳过 %d 行：\n" % len(skipped))
        for note in skipped[:10]:
            sys.stderr.write("  %s\n" % note)
    if short:
        sys.stderr.write("[警告] %d 条字符串短于 4 字节，误报率会很高：%s\n"
                         % (len(short), ", ".join(short[:5])))
    if args.condition == "count" and args.min_count > len(items):
        sys.stderr.write("[警告] --min-count %d 大于 IOC 总数 %d，规则永远不会命中。\n"
                         % (args.min_count, len(items)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
