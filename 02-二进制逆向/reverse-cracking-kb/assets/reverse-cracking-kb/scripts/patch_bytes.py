#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_bytes.py —— 按「文件偏移 + 原始字节 → 新字节」做安全二进制补丁

用途
   逆向/破解验证时最常见的动作：把 `jne` 改成 `jmp`/`nop`、改常量、改校验分支。
   本脚本把这类改动变成可审计的操作：
      - 补丁前必须校验原始字节，不匹配直接拒绝（防止补错位置）；
      - --dry-run 打印十六进制对比，不落盘；
      - --backup 自动生成 .bak；
      - 输出补丁记录（每个偏移的原值/新值 + 文件 SHA256 前后），可直接附进报告。

输入
    --file      目标文件
    --offset    文件偏移，支持 0x1A2B 或十进制
    --orig      原始字节，支持 "74 0A" / "740A" / "\\x74\\x0a"
    --new       新字节，长度必须与 --orig 相同
    或用 --patch 一次给多组：--patch 0x100:9090:cccc（偏移:原值:新值）

输出
    stdout：人类可读摘要 + 十六进制对比
    --record PATH：JSON 补丁记录（默认 <file>.patch.json，传 - 表示不写）
    --json：只输出 JSON 摘要

示例
    # 只看不改
    python3 patch_bytes.py --file crackme.exe --offset 0x2A4 --orig "74 0A" --new "EB 0A" --dry-run

    # 真改，自动备份
    python3 patch_bytes.py --file crackme.exe --offset 0x2A4 --orig "740A" --new "EB0A" --backup

    # 多处一起改
    python3 patch_bytes.py --file app.bin --patch 0x100:9090:cccc --patch 0x200:74:eb --backup

说明
    - 纯标准库；只写目标文件与备份，不联网。
    - 原始字节不匹配时退出码 3，且不做任何写入。
    - 补丁区间重叠会直接报错，避免互相覆盖。
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime


def parse_offset(text):
    """'0x1A2B' / '6699' -> int。失败抛 ValueError。"""
    raw = str(text).strip().replace("_", "")
    if not raw:
        raise ValueError("偏移为空")
    try:
        if raw.lower().startswith("0x"):
            return int(raw, 16)
        if raw.lower().endswith("h"):
            return int(raw[:-1], 16)
        return int(raw, 10)
    except ValueError:
        raise ValueError("无法解析偏移：%s（用 0x 前缀表示十六进制）" % text)


def parse_bytes(text):
    """'74 0A' / '740A' / '\\x74\\x0a' -> bytes。失败抛 ValueError。"""
    raw = str(text).strip()
    if not raw:
        raise ValueError("字节串为空")
    raw = raw.replace("\\x", " ").replace("\\X", " ").replace("0x", " ").replace("0X", " ")
    raw = raw.replace(",", " ").replace("-", " ").replace(":", " ").replace("|", " ")
    tokens = raw.split()
    if len(tokens) == 1 and len(tokens[0]) > 2:
        token = tokens[0]
        if len(token) % 2:
            raise ValueError("十六进制串长度必须是偶数：%s" % text)
        tokens = [token[i:i + 2] for i in range(0, len(token), 2)]
    out = bytearray()
    for token in tokens:
        if not all(c in "0123456789abcdefABCDEF" for c in token) or not 1 <= len(token) <= 2:
            raise ValueError("非法十六进制字节：%s" % token)
        out.append(int(token, 16))
    return bytes(out)


def parse_patch_spec(spec):
    """'0x100:9090:cccc' -> (offset, orig, new)。"""
    parts = str(spec).strip().split(":")
    if len(parts) != 3:
        raise ValueError("--patch 格式应为 偏移:原值:新值，例如 0x100:9090:cccc")
    return parse_offset(parts[0]), parse_bytes(parts[1]), parse_bytes(parts[2])


def sha256(data):
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


def hexdump_window(data, offset, length, base_offset):
    """对比用的十六进制窗口：返回 (偏移, 原块hex, 标尺)。"""
    start = max(0, offset - 8)
    end = min(len(data), offset + length + 8)
    chunk = data[start:end]
    text = " ".join("%02X" % b for b in chunk)
    return start, text


def describe(data, patches):
    """构造人类可读的对比表。"""
    lines = []
    lines.append("%-10s %-24s %-24s %s" % ("偏移", "原字节", "新字节", "上下文"))
    lines.append("-" * 78)
    for item in patches:
        offset = item["offset"]
        orig = item["orig"]
        new = item["new"]
        actual = data[offset:offset + len(orig)]
        start, context = hexdump_window(data, offset, len(orig), 0)
        mark = "<<<" if actual == orig else "!! 不匹配"
        lines.append("0x%-8X %-24s %-24s %s" % (
            offset,
            " ".join("%02X" % b for b in orig),
            " ".join("%02X" % b for b in new),
            mark,
        ))
        lines.append("           实际: %-39s 窗口@0x%X: %s" % (
            " ".join("%02X" % b for b in actual), start, context))
    lines.append("-" * 78)
    return "\n".join(lines)


def build_summary(path, data, patches, applied, dry_run, backup_path, record_path):
    return {
        "tool": "patch_bytes.py",
        "generated_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "file": os.path.abspath(path),
        "size": len(data),
        "dry_run": dry_run,
        "applied": applied,
        "backup": backup_path or "",
        "record": record_path or "",
        "sha256_before": sha256(data),
        "sha256_after": sha256(data) if not applied else sha256(data),
        "patches": [
            {
                "offset": item["offset"],
                "offset_hex": "0x%X" % item["offset"],
                "orig_hex": " ".join("%02X" % b for b in item["orig"]),
                "new_hex": " ".join("%02X" % b for b in item["new"]),
                "length": len(item["orig"]),
            }
            for item in patches
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="patch_bytes.py",
        description="按文件偏移打二进制补丁：校验原字节、可选备份、输出十六进制对比与补丁记录。",
        epilog=(
            "示例：\n"
            "  python3 patch_bytes.py --file crackme.exe --offset 0x2A4 --orig '74 0A' --new 'EB 0A' --dry-run\n"
            "  python3 patch_bytes.py --file crackme.exe --offset 0x2A4 --orig 740A --new EB0A --backup\n"
            "  python3 patch_bytes.py --file app.bin --patch 0x100:9090:cccc --patch 0x200:74:eb --backup"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--file", required=True, help="目标文件")
    parser.add_argument("--offset", help="文件偏移（0x 前缀为十六进制）")
    parser.add_argument("--orig", help="原始字节，如 '74 0A'")
    parser.add_argument("--new", help="新字节，长度必须与 --orig 相同")
    parser.add_argument("--patch", action="append", default=[], metavar="OFF:ORIG:NEW",
                        help="批量补丁，可重复，例如 0x100:9090:cccc")
    parser.add_argument("--dry-run", action="store_true", help="只展示对比，不写文件")
    parser.add_argument("--backup", action="store_true", help="写入前生成 .bak（已存在则加时间戳）")
    parser.add_argument("--record", metavar="PATH",
                        help="补丁记录 JSON 路径；默认 <file>.patch.json，'-' 表示不写")
    parser.add_argument("--json", action="store_true", help="只输出 JSON 摘要")
    args = parser.parse_args(argv)

    # 组装补丁列表
    specs = []
    if args.offset is not None or args.orig or args.new:
        missing = [name for name, value in (("--offset", args.offset), ("--orig", args.orig), ("--new", args.new)) if not value]
        if missing:
            sys.stderr.write("[错误] 单条模式需要同时提供 --offset、--orig、--new；缺少：%s\n" % ", ".join(missing))
            return 2
        specs.append((args.offset, args.orig, args.new))
    for spec in args.patch:
        parts = spec.split(":")
        if len(parts) != 3:
            sys.stderr.write("[错误] --patch 格式应为 偏移:原值:新值：%s\n" % spec)
            return 2
        specs.append(tuple(parts))

    if not specs:
        sys.stderr.write("[错误] 没有补丁内容。用 --offset/--orig/--new 或 --patch 指定。\n\n")
        parser.print_help(sys.stderr)
        return 2

    try:
        patches = []
        for offset_text, orig_text, new_text in specs:
            offset = parse_offset(offset_text)
            orig = parse_bytes(orig_text)
            new = parse_bytes(new_text)
            if len(orig) != len(new):
                raise ValueError("原字节 %d 字节与新字节 %d 字节长度不同（偏移 %s）"
                                 % (len(orig), len(new), offset_text))
            patches.append({"offset": offset, "orig": orig, "new": new})
    except ValueError as exc:
        sys.stderr.write("[错误] 参数解析失败：%s\n" % exc)
        return 2

    if not os.path.isfile(args.file):
        sys.stderr.write("[错误] 文件不存在：%s\n" % args.file)
        return 1

    try:
        with open(args.file, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        sys.stderr.write("[错误] 读取失败：%s（%s）\n" % (args.file, exc))
        return 1

    # 越界 / 重叠检查
    patches.sort(key=lambda p: p["offset"])
    for item in patches:
        end = item["offset"] + len(item["orig"])
        if item["offset"] < 0 or end > len(data):
            sys.stderr.write("[错误] 补丁越界：偏移 0x%X 长度 %d，文件只有 %d 字节\n"
                             % (item["offset"], len(item["orig"]), len(data)))
            return 2
    for prev, cur in zip(patches, patches[1:]):
        if prev["offset"] + len(prev["orig"]) > cur["offset"]:
            sys.stderr.write("[错误] 补丁区间重叠：0x%X 与 0x%X\n" % (prev["offset"], cur["offset"]))
            return 2

    # 原字节必须匹配
    mismatch = []
    for item in patches:
        actual = data[item["offset"]:item["offset"] + len(item["orig"])]
        if actual != item["orig"]:
            mismatch.append((item, actual))
    if mismatch:
        print("[拒绝] 原始字节不匹配，未做任何修改：", file=sys.stderr)
        for item, actual in mismatch:
            print("  偏移 0x%X：期望 %s，实际 %s" % (
                item["offset"],
                " ".join("%02X" % b for b in item["orig"]),
                " ".join("%02X" % b for b in actual) or "(越界)",
            ), file=sys.stderr)
        return 3

    before = sha256(data)
    patched = bytearray(data)
    for item in patches:
        patched[item["offset"]:item["offset"] + len(item["new"])] = item["new"]
    patched_bytes = bytes(patched)

    def say(text=""):
        """--json 时保持 stdout 是纯 JSON，人类可读信息全部静音。"""
        if not args.json:
            print(text)

    say("文件          : %s（%d 字节）" % (os.path.abspath(args.file), len(data)))
    say("补丁数        : %d" % len(patches))
    say("SHA256 前     : %s" % before)
    say("")
    say(describe(data, patches))
    say("")

    record_path = args.record
    if record_path is None:
        record_path = args.file + ".patch.json"
    elif record_path == "-":
        record_path = ""

    if args.dry_run:
        say("SHA256 后     : %s（模拟）" % sha256(patched_bytes))
        say("[dry-run] 未写入文件。去掉 --dry-run 才会落盘。")
        summary = build_summary(args.file, patched_bytes, patches, False, True, "", record_path)
        summary["sha256_before"] = before
        summary["sha256_after"] = sha256(patched_bytes)
        if record_path:
            _write_record(record_path, summary)
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    backup_path = ""
    if args.backup:
        backup_path = args.file + ".bak"
        if os.path.exists(backup_path):
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            backup_path = "%s.%s.bak" % (args.file, stamp)
        try:
            shutil.copy2(args.file, backup_path)
        except OSError as exc:
            sys.stderr.write("[错误] 备份失败，已中止：%s（%s）\n" % (backup_path, exc))
            return 1
        say("备份          : %s" % backup_path)

    try:
        with open(args.file, "wb") as fh:
            fh.write(patched_bytes)
    except OSError as exc:
        sys.stderr.write("[错误] 写入失败：%s（%s）\n" % (args.file, exc))
        if backup_path:
            sys.stderr.write("  可用备份恢复：copy \"%s\" \"%s\"\n" % (backup_path, args.file))
        return 1

    after = sha256(patched_bytes)
    say("SHA256 后     : %s" % after)
    say("[完成] 已写入 %d 处补丁。" % len(patches))

    summary = build_summary(args.file, patched_bytes, patches, True, False, backup_path, record_path)
    summary["sha256_before"] = before
    summary["sha256_after"] = after
    if record_path:
        _write_record(record_path, summary)
        say("补丁记录      : %s" % record_path)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def _write_record(path, summary):
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    except OSError as exc:
        sys.stderr.write("[提示] 补丁记录写入失败：%s（%s）\n" % (path, exc))


if __name__ == "__main__":
    sys.exit(main())
