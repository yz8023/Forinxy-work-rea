# -*- coding: utf-8 -*-
# @category Eta/Reverse
# @menupath Tools.Eta.Deobf Export
# @toolbar
#
# deobf_script_template.py —— Ghidra (Jython) 去混淆脚本模板
# =============================================================================
# 用途
#   在 Ghidra 里做批量去混淆的起点脚本：
#     1) 遍历当前程序的所有函数，按"可疑度"打分并重命名（sub_xxx -> deobf_<特征>_xxx）；
#     2) 遍历已定义字符串，尝试单字节 XOR 爆破，把可打印结果导出成 CSV；
#     3) 把函数清单、调用关系、字符串引用导出到脚本参数指定的目录。
#
# 使用方式
#   Ghidra -> Window -> Script Manager -> 新建脚本（Python/Jython）粘贴本模板
#   -> Run。脚本参数（可选）：
#       args[0] = 输出目录（默认 ~/Desktop/eta-deobf）
#       args[1] = 只处理名字匹配该前缀的函数（默认处理全部）
#   也可以把本文件放到 <Ghidra>/Ghidra/Features/Python/ghidra_scripts/ 下，
#   重启后在 Script Manager 里直接出现（category: Eta/Reverse）。
#
# 兼容性说明
#   Ghidra 内置 Jython 为 Python 2.7：不要用 f-string、类型注解、pathlib；
#   打印统一用 Ghidra 注入的 println()，避免 print 语法差异。
#   本文件同时保证在 CPython 3 下可被 py_compile 通过（语法检查用），
#   但 ghidra.* 模块只有 Ghidra 里才有，本地 import 会失败，属正常。
#
# 常用 API 备忘（都挂在脚本全局，不需要 import 实例）
#   currentProgram                     当前程序
#   currentProgram.getFunctionManager()      函数管理器
#   currentProgram.getListing()              代码/数据列表
#   currentProgram.getSymbolTable()          符号表
#   getScriptArgs()                    脚本参数数组
#   println(msg) / printerr(msg)       输出到 Ghidra Console
#   askDirectory(prompt) / askString() 交互输入
#   monitor                            可取消任务（checkCanceled）
# =============================================================================

import os
import csv
import datetime

try:
    from ghidra.program.model.symbol import SourceType
except ImportError:
    # 本地 CPython 语法检查时会走到这里；Ghidra 内不会
    SourceType = None

DEFAULT_OUT = os.path.join(os.path.expanduser("~"), "Desktop", "eta-deobf")

# 这些导入/调用出现得越多，函数越像"校验/解密/网络"逻辑
SUSPICIOUS_CALLS = [
    "strcmp", "strncmp", "lstrcmp", "memcmp", "strlen", "atoi", "sscanf",
    "CryptDecrypt", "CryptEncrypt", "VirtualAlloc", "VirtualProtect",
    "CreateThread", "InternetOpen", "WinHttp", "send", "recv",
    "RegSetValue", "CreateService", "IsDebuggerPresent",
]

# 只导出可打印比例高于该阈值的 XOR 结果，过滤噪声
PRINTABLE_RATIO = 0.85
MIN_STRING_LEN = 6


def log(message):
    """统一日志出口：Ghidra Console + 标准输出（便于复制）。"""
    println("[eta-deobf] %s" % message)


def out_dir():
    """解析脚本参数里的输出目录。"""
    args = getScriptArgs()
    if args and len(args) > 0 and args[0]:
        path = args[0]
    else:
        path = DEFAULT_OUT
    if not os.path.isdir(path):
        os.makedirs(path)
    return path


def name_filter():
    """args[1]：只处理名字含该子串的函数（空表示全部）。"""
    args = getScriptArgs()
    if args and len(args) > 1:
        return args[1] or ""
    return ""


def iter_functions():
    """遍历函数；跳过 thunk / 外部函数，避免无意义重命名。"""
    manager = currentProgram.getFunctionManager()
    for func in manager.getFunctions(True):
        if func.isThunk():
            continue
        if func.isExternal():
            continue
        yield func


def function_score(func):
    """给函数打可疑度分：调用可疑 API + 被引用次数 + 体积 + 字符串引用。

    返回 (score, reasons)。分数只用于排序，不是结论。
    """
    score = 0
    reasons = []
    body = func.getBody()
    size = body.getNumAddresses() if body else 0
    if size > 200:
        score += 10
        reasons.append("体积大(%d 字节)" % size)

    callers = func.getCallingFunctions(monitor)
    caller_count = 0
    for _caller in callers:
        caller_count += 1
    if caller_count >= 5:
        score += 10
        reasons.append("被 %d 处调用" % caller_count)

    # 扫描函数体内的调用，统计可疑 API
    listing = currentProgram.getListing()
    addr = func.getEntryPoint()
    hits = []
    instructions = listing.getInstructions(body, True) if body else []
    for ins in instructions:
        mnemonic = ins.getMnemonicString().lower()
        if mnemonic not in ("call", "callq", "bl", "blx"):
            continue
        target = ins.getOpObjects(0)
        text = ""
        if target and len(target) > 0:
            text = str(target[0])
        for api in SUSPICIOUS_CALLS:
            if api.lower() in text.lower():
                hits.append(api)
                break
    if hits:
        score += 8 * min(len(set(hits)), 4)
        reasons.append("调用可疑 API: %s" % ",".join(sorted(set(hits))[:5]))

    # 引用字符串常量（Ghidra 会把引用挂在指令操作数上）
    string_refs = 0
    for ins in instructions:
        for ref in ins.getReferencesFrom():
            data = listing.getDataAt(ref.getToAddress())
            if data is not None and data.hasStringValue():
                string_refs += 1
    if string_refs:
        score += 4 * min(string_refs, 5)
        reasons.append("引用 %d 个字符串常量" % string_refs)
    return score, reasons


def rename_function(func, prefix="deobf"):
    """重命名函数；保留原地址，方便和 IDA/反汇编对照。

    func.setName(newname, SourceType.USER_DEFINED) 会写入 Ghidra 数据库，
    重复运行会得到 deobf_deobf_xxx，因此先判断前缀。
    """
    old = func.getName()
    if old.startswith(prefix + "_"):
        return old, old
    entry = func.getEntryPoint()
    new_name = "%s_%s_%s" % (prefix, entry.toString().replace(":", "_"), old)
    try:
        func.setName(new_name, SourceType.USER_DEFINED)
    except Exception as exc:  # 名字冲突 / 只读程序
        log("重命名失败 %s: %s" % (old, exc))
        return old, old
    return old, new_name


def printable_ratio(text):
    """可打印字符占比；用于判断 XOR 结果是否"像字符串"。"""
    if not text:
        return 0.0
    good = 0
    for ch in text:
        code = ord(ch)
        if 32 <= code <= 126 or code in (9,):
            good += 1
    return float(good) / len(text)


def xor_candidates(raw):
    """对一段字节做单字节 XOR 爆破，返回 [(key, text)]，按可打印比例降序。

    这里只处理 Ghidra 已识别成字符串的数据；真正的加密 blob 通常需要
    先定位解密循环（T1027），再在 emulate 里跑出明文，脚本只做初筛。
    """
    if not raw:
        return []
    results = []
    for key in range(1, 256):
        chars = []
        for ch in raw:
            code = ord(ch) & 0xFF
            chars.append(chr(code ^ key))
        text = "".join(chars)
        ratio = printable_ratio(text)
        if ratio >= PRINTABLE_RATIO and len(text) >= MIN_STRING_LEN:
            results.append((key, text))
    results.sort(key=lambda item: -printable_ratio(item[1]))
    return results[:3]


def collect_strings():
    """收集已定义字符串数据：(地址, 长度, 原文, XOR 候选)。"""
    rows = []
    listing = currentProgram.getListing()
    data_iter = listing.getDefinedData(True)
    count = 0
    while data_iter.hasNext():
        data = data_iter.next()
        monitor.checkCanceled()
        if not data.hasStringValue():
            continue
        try:
            value = str(data.getValue())
        except Exception:
            continue
        if not value or len(value) < MIN_STRING_LEN:
            continue
        rows.append((data.getAddress().toString(), len(value), value, xor_candidates(value)))
        count += 1
        if count >= 20000:  # 大程序保护，避免脚本卡死
            log("字符串超过 20000 条，已截断")
            break
    return rows


def export_csv(path, header, rows):
    """写 CSV（utf-8-sig，Excel 打开不乱码）。"""
    fh = open(path, "wb")
    try:
        fh.write(u"\xef\xbb\xbf")
        writer = csv.writer(fh)
        writer.writerow(header)
        for row in rows:
            writer.writerow(row)
    finally:
        fh.close()
    log("已写出 %s（%d 行）" % (path, len(rows)))


def main():
    log("目标程序: %s" % currentProgram.getName())
    target_dir = out_dir()
    filt = name_filter()

    # ---- 1) 函数打分与重命名 ----
    func_rows = []
    renamed = 0
    for func in iter_functions():
        monitor.checkCanceled()
        name = func.getName()
        if filt and filt not in name:
            continue
        score, reasons = function_score(func)
        old, new = (name, name)
        if score >= 16:
            old, new = rename_function(func)
            if new != old:
                renamed += 1
        func_rows.append([
            func.getEntryPoint().toString(), name, new if new != name else "",
            score, "; ".join(reasons),
        ])
    func_rows.sort(key=lambda row: -row[3])
    export_csv(os.path.join(target_dir, "functions.csv"),
               ["entry", "old_name", "new_name", "score", "reasons"], func_rows)
    log("函数总数 %d，重命名 %d 个" % (len(func_rows), renamed))

    # ---- 2) 字符串 + XOR 爆破 ----
    string_rows = []
    for addr, length, value, candidates in collect_strings():
        monitor.checkCanceled()
        if candidates:
            for key, text in candidates:
                string_rows.append([addr, length, "0x%02X" % key, value, text])
        else:
            string_rows.append([addr, length, "", value, ""])
    export_csv(os.path.join(target_dir, "strings_xor.csv"),
               ["address", "length", "xor_key", "original", "decoded"], string_rows)

    # ---- 3) 摘要 ----
    summary = os.path.join(target_dir, "summary.txt")
    fh = open(summary, "wb")
    try:
        fh.write(("程序: %s\n" % currentProgram.getName()).encode("utf-8"))
        fh.write(("生成时间: %s\n" % datetime.datetime.now().isoformat()).encode("utf-8"))
        fh.write(("函数: %d（重命名 %d）\n" % (len(func_rows), renamed)).encode("utf-8"))
        fh.write(("字符串: %d（含 XOR 候选 %d）\n"
                  % (len(string_rows), len([r for r in string_rows if r[2]]))).encode("utf-8"))
        fh.write(b"\nTop 20 \xe5\x8f\xaf\xe7\x96\x91\xe5\x87\xbd\xe6\x95\xb0:\n")
        for row in func_rows[:20]:
            line = "%s  score=%d  %s  %s\n" % (row[0], row[3], row[1], row[4])
            fh.write(line.encode("utf-8"))
    finally:
        fh.close()
    log("摘要: %s" % summary)
    log("完成。人工复核 functions.csv 里的 Top 函数，再决定是否跟进解密逻辑。")


# Ghidra 运行脚本时 __name__ == "__main__"
if __name__ == "__main__":
    main()
