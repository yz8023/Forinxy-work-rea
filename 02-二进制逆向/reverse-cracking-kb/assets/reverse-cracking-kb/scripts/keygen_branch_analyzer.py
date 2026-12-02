#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""keygen_branch_analyzer.py —— 从反汇编文本里找"校验分支"和断点

用途
   crackme / 序列号校验的静态初筛：给一段 objdump / radare2 / IDA 导出的反汇编
   文本，脚本按启发式找出：
     1) cmp / test 与条件跳转（jcc）的配对，判定"成功侧"与"失败侧"；
     2) 调用 strcmp / lstrcmp / memcmp 之后的返回值校验；
     3) 提示正确 / 错误字符串的位置（"Correct"、"Wrong"、"注册码错误"…）；
     4) 循环结构（校验长度、逐字符比较、异或/位移解密）；
   并给出候选断点地址（校验 cmp 处、跳转处、跳转目标处），方便动态调试时直奔主题。

输入
    --in FILE       反汇编文本；不给则读 stdin
    --window N      向前回溯多少条指令寻找 cmp/test（默认 6）
    --json          输出 JSON 而不是文本报告

输出
    stdout：候选校验点清单（地址、指令、配对、原因、建议断点、置信度）
    --json：同样的内容结构化，便于喂给后续脚本
    报告末尾固定打印"静态启发式，需人工确认"。

示例
    objdump -d -M intel crackme.exe > dis.txt
    python3 keygen_branch_analyzer.py --in dis.txt
    r2 -q -c 'pd 400' ./crackme > r2.txt && python3 keygen_branch_analyzer.py --in r2.txt --json

说明
    - 纯静态文本分析，不加载二进制、不执行、不联网。
    - 地址解析支持 0x401000、401000:、00401000 三种写法。
    - 置信度只是排序用的启发式分值（0-100），不是成功率。
"""

import argparse
import json
import re
import sys

JCC = {
    "je", "jz", "jne", "jnz", "jg", "jge", "jl", "jle", "ja", "jae", "jb", "jbe",
    "js", "jns", "jo", "jno", "jp", "jnp", "jpe", "jpo", "jcxz", "jecxz", "jrcxz",
    "loop", "loope", "loopne", "loopz", "loopnz",
}
CMP_LIKE = {"cmp", "test", "sub", "add", "xor", "and", "or", "bt"}
CALL = {"call", "callq", "bl", "blx"}
STRCMP_HINTS = (
    "strcmp", "strncmp", "stricmp", "_stricmp", "lstrcmp", "lstrcmpi", "memcmp",
    "wcscmp", "wcsncmp", "_mbscmp", "comparestring", "rtlcompare",
)
CRYPTO_HINTS = ("xor", "rol", "ror", "shl", "shr", "imul", "mul", "add", "sub", "not")
SUCCESS_WORDS = (
    "correct", "congrat", "success", "valid", "accepted", "welcome", "unlocked",
    "right", "good", "pass", "ok!", "注册成功", "正确", "成功", "已注册", "通过",
)
FAIL_WORDS = (
    "wrong", "invalid", "incorrect", "failed", "failure", "denied", "error",
    "nope", "bad", "try again", "注册失败", "错误", "失败", "无效", "试用",
)
EXITWORDS = ("exit", "terminateprocess", "abort", "raise", "throw")

ADDR_RE = re.compile(r"^(?:0x)?([0-9a-fA-F]{4,16}):?$")
HEXBYTES_RE = re.compile(r"^(?:[0-9a-fA-F]{2})+$")
TARGET_RE = re.compile(r"(?:0x)?([0-9a-fA-F]{4,16})")


def looks_like_address(token):
    if not ADDR_RE.match(token):
        return None
    return int(token.rstrip(":").replace("0x", "").replace("0X", ""), 16)


def parse_disassembly(text):
    """把反汇编文本解析成指令列表。坏行静默跳过。"""
    instructions = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(";") or line.startswith("#") or line.startswith("//"):
            continue
        # 去掉行尾注释（objdump 用 #，radare2 用 ;）
        body = re.split(r"\s+[#;]\s", line, maxsplit=1)[0].strip()
        tokens = body.split()
        if not tokens:
            continue
        address = looks_like_address(tokens[0])
        if address is None:
            continue
        rest = tokens[1:]
        # 跳过 objdump 的机器码列：83 f8 05 / 83f805
        while rest and HEXBYTES_RE.match(rest[0]) and len(rest[0]) <= 16:
            if len(rest[0]) <= 2:
                rest = rest[1:]
                continue
            rest = rest[1:]
        if not rest:
            continue
        mnemonic = rest[0].lower()
        operands = " ".join(rest[1:]).strip()
        instructions.append({
            "addr": address,
            "addr_hex": "0x%X" % address,
            "mnemonic": mnemonic,
            "operands": operands,
            "text": "%s %s" % (mnemonic, operands),
            "raw": line,
        })
    return instructions


def split_operands(operands):
    """按逗号切操作数，忽略 [] 内的逗号。"""
    parts, depth, buf = [], 0, []
    for ch in operands:
        if ch in "[(":
            depth += 1
        elif ch in "])":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if buf:
        parts.append("".join(buf).strip())
    return [p for p in parts if p]


def jump_target(operands):
    m = TARGET_RE.search(operands)
    if not m:
        return None
    return int(m.group(1), 16)


def word_in(word, text):
    """按词边界匹配提示词，避免 'invalid' 命中 'valid'。"""
    pattern = r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])"
    return re.search(pattern, text) is not None


def find_strings(instructions):
    """从原始行（含注释）里捞提示字符串，返回 {指令地址: [(kind, word)]}。"""
    hits = {}
    for ins in instructions:
        low = ins.get("raw", ins["text"]).lower()
        for word in SUCCESS_WORDS:
            if word_in(word, low):
                hits.setdefault(ins["addr"], []).append(("success", word))
                break
        for word in FAIL_WORDS:
            if word_in(word, low):
                hits.setdefault(ins["addr"], []).append(("fail", word))
                break
    return hits


def analyze(instructions, window=6):
    """核心启发式：返回 stats 与 candidates。"""
    stats = {
        "instructions": len(instructions),
        "cmp": 0, "test": 0, "jcc": 0,
        "call": 0, "strcmp_calls": 0,
        "loops": 0,
    }
    candidates = []
    strings = find_strings(instructions)

    for index, ins in enumerate(instructions):
        mnemonic = ins["mnemonic"]
        if mnemonic in ("cmp", "cmpq", "cmpl"):
            stats["cmp"] += 1
        if mnemonic in ("test", "testq", "testl"):
            stats["test"] += 1
        if mnemonic in CALL:
            stats["call"] += 1
            low = ins["operands"].lower()
            if any(hint in low for hint in STRCMP_HINTS):
                stats["strcmp_calls"] += 1
        if mnemonic in JCC:
            stats["jcc"] += 1

    for index, ins in enumerate(instructions):
        mnemonic = ins["mnemonic"]
        if mnemonic not in JCC:
            continue

        target = jump_target(ins["operands"])
        backward = bool(target is not None and target <= ins["addr"])
        if backward:
            stats["loops"] += 1

        # 往回找比较指令 / strcmp 调用
        compare = None
        strcmp_call = None
        crypto_ops = []
        for back in range(1, window + 1):
            pos = index - back
            if pos < 0:
                break
            prev = instructions[pos]
            prev_m = prev["mnemonic"]
            if compare is None and prev_m in CMP_LIKE:
                compare = prev
            if strcmp_call is None and prev_m in CALL and any(
                    hint in prev["operands"].lower() for hint in STRCMP_HINTS):
                strcmp_call = prev
            if prev_m in ("xor", "rol", "ror", "shl", "shr", "imul", "mul"):
                crypto_ops.append(prev_m)
            if compare and strcmp_call:
                break

        # 命中任一特征才记为候选
        if not compare and not strcmp_call and not backward:
            continue

        reasons = []
        score = 30
        operands = ins["operands"]

        if compare:
            reasons.append("紧邻比较指令 `%s`" % compare["text"])
            score += 25
            cmp_ops = split_operands(compare["operands"])
            if len(cmp_ops) == 2 and cmp_ops[0] == cmp_ops[1]:
                reasons.append("比较双方相同（恒等/恒不等）")
                score += 10
            if len(cmp_ops) == 2 and re.search(r"0x[0-9a-fA-F]+|\b\d+\b", cmp_ops[1]):
                reasons.append("与常量比较（长度/固定值校验的常见形态）")
                score += 5
        if strcmp_call:
            reasons.append("调用字符串比较 `%s` 后校验返回值（%s）" % (
                strcmp_call["operands"], "典型序列号校验"))
            score += 30

        if mnemonic in ("jne", "jnz"):
            reasons.append("jne/jnz：不相等才跳；若比较的是校验返回值，跳过失败/成功路径")
            score += 5
        if mnemonic in ("je", "jz"):
            reasons.append("je/jz：相等才跳；常见于 test eax,eax 后的成功分支")
            score += 5
        if backward:
            reasons.append("向后跳（循环）：逐字符/逐字节比较或解密循环")
            score += 10
        if crypto_ops:
            reasons.append("附近出现算术/位运算：%s（可能是算法校验）" % ",".join(sorted(set(crypto_ops))))
            score += 5

        # 提示字符串：只认「跳转目标正好是 push 提示语」或「成功后下落第一条就是提示语」
        target_strings = strings.get(target, []) if target is not None else []
        next_addr = instructions[index + 1]["addr"] if index + 1 < len(instructions) else None
        fallthrough_strings = strings.get(next_addr, []) if next_addr is not None else []
        near_strings = []
        for kind, word in target_strings:
            near_strings.append({"kind": kind, "word": word, "where": "跳转目标", "addr": "0x%X" % target})
        for kind, word in fallthrough_strings:
            near_strings.append({"kind": kind, "word": word, "where": "下落路径", "addr": "0x%X" % next_addr})
        if target_strings and fallthrough_strings:
            score += 12
            reasons.append("跳转目标与下落路径分别对应提示字符串：判定分支特征明显")
        elif target_strings:
            score += 10
            reasons.append("跳转目标直接落在提示字符串的 push 上")
        elif fallthrough_strings:
            score += 8
            reasons.append("跳转不成立时立即输出提示字符串")

        breakpoints = []
        if compare:
            breakpoints.append({"addr": compare["addr_hex"], "why": "比较指令处（看寄存器/内存值）"})
        breakpoints.append({"addr": ins["addr_hex"], "why": "条件跳转处（改 ZF/SF 或直接改跳转）"})
        if target is not None:
            breakpoints.append({"addr": "0x%X" % target, "why": "跳转目标（成功/失败路径入口）"})
        if strcmp_call:
            breakpoints.append({"addr": strcmp_call["addr_hex"], "why": "strcmp 调用处（看两个入参）"})

        candidates.append({
            "index": len(candidates) + 1,
            "addr": ins["addr_hex"],
            "instruction": ins["text"],
            "jump_kind": "backward" if backward else "forward",
            "jump_target": ("0x%X" % target) if target is not None else "",
            "paired_compare": compare["text"] if compare else "",
            "paired_compare_addr": compare["addr_hex"] if compare else "",
            "strcmp_call": strcmp_call["text"] if strcmp_call else "",
            "strcmp_call_addr": strcmp_call["addr_hex"] if strcmp_call else "",
            "strings": near_strings,
            "reasons": reasons,
            "confidence": max(10, min(score, 98)),
            "suggested_breakpoints": breakpoints,
        })

    candidates.sort(key=lambda c: (-c["confidence"], c["addr"]))
    # 只保留前 40 条，避免长反汇编刷屏
    trimmed = candidates[:40]
    for pos, cand in enumerate(trimmed, 1):
        cand["index"] = pos

    loops = [
        {"addr": ins["addr_hex"], "instruction": ins["text"], "target": "0x%X" % jump_target(ins["operands"])}
        for ins in instructions
        if ins["mnemonic"] in JCC and jump_target(ins["operands"]) is not None
        and jump_target(ins["operands"]) <= ins["addr"]
    ][:20]

    string_rows = []
    for addr in sorted(strings):
        for kind, word in strings[addr]:
            string_rows.append((addr, kind, word, "指令引用"))

    return {
        "stats": stats,
        "candidates": trimmed,
        "loops": loops,
        "strings": [
            {"addr": "0x%X" % addr, "kind": kind, "word": word, "where": where}
            for addr, kind, word, where in string_rows[:30]
        ],
        "note": "静态启发式结果，仅用于缩小范围；下断点/改跳转前必须动态确认。",
    }


def render(result):
    stats = result["stats"]
    lines = []
    lines.append("=" * 78)
    lines.append("校验分支候选分析（静态启发式）")
    lines.append("=" * 78)
    lines.append("指令总数 %d | cmp %d | test %d | 条件跳转 %d | call %d | strcmp 类 %d | 循环 %d"
                 % (stats["instructions"], stats["cmp"], stats["test"], stats["jcc"],
                    stats["call"], stats["strcmp_calls"], stats["loops"]))
    lines.append("")
    if not result["candidates"]:
        lines.append("没有找到明显候选。建议：")
        lines.append("  1) 确认反汇编包含完整函数体（objdump -d 而不是只看头部）；")
        lines.append("  2) 校验可能被内联成算术运算，先搜 'Wrong'/'invalid' 字符串交叉引用；")
        lines.append("  3) 用动态调试在 GetWindowText/strlen 下断，回溯调用栈。")
    for cand in result["candidates"]:
        lines.append("-" * 78)
        lines.append("#%d  %s  %s   置信度 %d" % (
            cand["index"], cand["addr"], cand["instruction"], cand["confidence"]))
        if cand["paired_compare"]:
            lines.append("    配对比较 : %s @ %s" % (cand["paired_compare"], cand["paired_compare_addr"]))
        if cand["strcmp_call"]:
            lines.append("    strcmp   : %s @ %s" % (cand["strcmp_call"], cand["strcmp_call_addr"]))
        if cand["jump_target"]:
            lines.append("    跳转目标 : %s（%s）" % (cand["jump_target"], cand["jump_kind"]))
        for reason in cand["reasons"]:
            lines.append("    理由     : %s" % reason)
        if cand["strings"]:
            lines.append("    附近字符串: %s" % ", ".join(
                "%s(%s)" % (s["word"], s["addr"]) for s in cand["strings"]))
        lines.append("    建议断点 : %s" % "；".join(
            "%s %s" % (bp["addr"], bp["why"]) for bp in cand["suggested_breakpoints"]))
    if result["strings"]:
        lines.append("")
        lines.append("提示字符串：")
        for item in result["strings"][:15]:
            lines.append("  %s  [%s] %s" % (item["addr"], item["kind"], item["word"]))
    lines.append("")
    lines.append(result["note"])
    lines.append("=" * 78)
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="keygen_branch_analyzer.py",
        description="从 objdump/radare2 反汇编文本里启发式定位校验分支，给出候选断点。",
        epilog=(
            "示例：\n"
            "  objdump -d -M intel crackme.exe > dis.txt\n"
            "  python3 keygen_branch_analyzer.py --in dis.txt\n"
            "  python3 keygen_branch_analyzer.py --in r2.txt --window 8 --json"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--in", "-i", dest="input", metavar="FILE", help="反汇编文本；缺省读 stdin")
    parser.add_argument("--window", type=int, default=6, help="向前回溯指令条数（默认 6）")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    if args.window < 1 or args.window > 64:
        sys.stderr.write("[错误] --window 取值 1-64\n")
        return 2

    if args.input:
        try:
            with open(args.input, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as exc:
            sys.stderr.write("[错误] 读取失败：%s（%s）\n" % (args.input, exc))
            return 1
    else:
        text = sys.stdin.read()

    if not text.strip():
        sys.stderr.write(
            "[错误] 输入为空。用法：\n"
            "  objdump -d -M intel crackme.exe > dis.txt\n"
            "  python3 keygen_branch_analyzer.py --in dis.txt\n"
        )
        return 1

    instructions = parse_disassembly(text)
    if not instructions:
        sys.stderr.write("[错误] 没解析出任何指令。检查格式：每行应以 0x401000/401000: 之类的地址开头。\n")
        return 1

    result = analyze(instructions, args.window)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(render(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
