#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bin_triage.py —— PE / ELF 二进制快速分诊（纯标准库）

用途
   拿到一个陌生样本，30 秒内回答：是什么架构、加没加壳、有没有可疑导入、
   有没有 Overlay（附加数据）、入口在哪、哪些节区可写可执行。
   不需要 pefile；如果环境里装了 pefile，会额外做一次交叉校验（不依赖它）。

输入
    bin_triage.py <样本路径> [--json]
    支持 .exe/.dll/.sys（PE32/PE32+，含 ARM64）与 ELF32/ELF64（x86/ARM/MIPS 等）。

输出
    默认：人类可读的中文摘要（stdout）
    --json：结构化 JSON（stdout），字段与上方摘要一一对应
    --entropy-threshold 调整"高熵"判定阈值（默认 7.2）

示例
    python3 bin_triage.py sample.exe
    python3 bin_triage.py ./libfoo.so --json > triage.json
    python3 bin_triage.py suspicious.bin --entropy-threshold 7.0

说明
    - 只读文件，不执行样本，不联网。
    - PE 头按 IMAGE_DOS_HEADER / IMAGE_NT_HEADERS / IMAGE_SECTION_HEADER 结构体手动解析；
      RVA→文件偏移按节表换算，跨节数据（导入表）也能正确读到。
    - 判断"加壳"只是节名/熵/权限的启发式，最终以人工确认为准。
"""

import argparse
import json
import math
import os
import struct
import sys
from collections import Counter

# ---------------------------------------------------------------------------
# 常量表
# ---------------------------------------------------------------------------
# 可疑导入「组合」：单个 API 很常见，组合起来才是能力链
IMPORT_CHAINS = [
    ("远程注入链", ["VirtualAllocEx", "WriteProcessMemory", "CreateRemoteThread"],
     "分配远程内存 + 写入 + 建线程，典型 DLL/shellcode 注入"),
    ("进程镂空链", ["NtUnmapViewOfSection", "SetThreadContext", "ResumeThread"],
     "卸载目标映像后换代码，Process Hollowing 特征"),
    ("APC 注入链", ["OpenProcess", "QueueUserAPC", "SetThreadContext"],
     "向目标线程排队 APC 执行代码"),
    ("下载执行链", ["URLDownloadToFileA", "WinExec"], "下载后直接执行"),
    ("下载执行链(W)", ["URLDownloadToFileW", "ShellExecuteW"], "下载后经 shell 执行"),
    ("服务持久化链", ["OpenSCManagerA", "CreateServiceA", "StartServiceA"],
     "创建并启动系统服务（持久化/提权）"),
    ("注册表自启动链", ["RegCreateKeyExA", "RegSetValueExA"], "写 Run 键实现自启动"),
    ("键盘记录链", ["SetWindowsHookExA", "GetAsyncKeyState", "GetForegroundWindow"],
     "全局钩子 + 按键轮询 + 窗口标题采集"),
    ("反调试链", ["IsDebuggerPresent", "NtQueryInformationProcess", "GetTickCount"],
     "调试器检测 + 环境时间差检测"),
    ("令牌提权链", ["OpenProcessToken", "AdjustTokenPrivileges"],
     "打开并调整进程令牌特权"),
    ("凭据枚举链", ["CredEnumerateA", "LsaOpenPolicy"], "枚举保存的凭据与 LSA 策略"),
    ("勒索加密链", ["CryptEncrypt", "FindFirstFileA", "MoveFileExA"],
     "遍历文件 + 加密 + 改名/删除"),
    ("动态加载链", ["LoadLibraryA", "GetProcAddress"], "运行时解析 API，常见于混淆/免杀"),
]

PE_MACHINE = {
    0x014C: "x86 (i386)",
    0x8664: "x86-64 (AMD64)",
    0x01C0: "ARM",
    0x01C4: "ARMv7 (Thumb-2)",
    0xAA64: "ARM64",
    0x0200: "IA64 (Itanium)",
    0x0EBC: "EFI Byte Code",
    0x5032: "RISC-V 32",
    0x5064: "RISC-V 64",
    0x6232: "LoongArch 32",
    0x6264: "LoongArch 64",
}

PE_CHARACTERISTICS = [
    (0x0001, "RELOCS_STRIPPED"),
    (0x0002, "EXECUTABLE_IMAGE"),
    (0x0020, "LARGE_ADDRESS_AWARE"),
    (0x0100, "32BIT_MACHINE"),
    (0x0200, "DEBUG_STRIPPED"),
    (0x0400, "REMOVABLE_RUN_FROM_SWAP"),
    (0x0800, "NET_RUN_FROM_SWAP"),
    (0x1000, "SYSTEM"),
    (0x2000, "DLL"),
    (0x4000, "UP_SYSTEM_ONLY"),
]

SUBSYSTEM = {
    1: "NATIVE (驱动)", 2: "WINDOWS_GUI", 3: "WINDOWS_CUI",
    5: "OS2_CUI", 7: "POSIX_CUI", 9: "WINDOWS_CE_GUI",
    10: "EFI_APPLICATION", 11: "EFI_BOOT_SERVICE_DRIVER",
    12: "EFI_RUNTIME_DRIVER", 13: "EFI_ROM", 14: "XBOX", 16: "WINDOWS_BOOT_APPLICATION",
}

SCN_MEM_EXECUTE = 0x20000000
SCN_MEM_READ = 0x40000000
SCN_MEM_WRITE = 0x80000000
SCN_CNT_CODE = 0x00000020
SCN_CNT_INITIALIZED_DATA = 0x00000040
SCN_MEM_DISCARDABLE = 0x02000000

# PEiD 风格：节区名 -> 壳/保护器
PACKER_SECTIONS = {
    "UPX0": "UPX", "UPX1": "UPX", "UPX2": "UPX", "UPX!": "UPX", ".UPX0": "UPX", ".UPX1": "UPX",
    ".themida": "Themida / WinLicense", ".themida64": "Themida x64", ".winlice": "WinLicense",
    ".vmp0": "VMProtect", ".vmp1": "VMProtect", ".vmp2": "VMProtect",
    ".aspack": "ASPack", ".adata": "ASPack", ".asdata": "ASPack",
    ".nsp0": "NsPack", ".nsp1": "NsPack", ".nsp2": "NsPack",
    ".petite": "Petite", "FSG!": "FSG", ".MPRESS1": "MPRESS", ".MPRESS2": "MPRESS",
    ".packed": "通用加壳器", ".boom": "Themida", "enigma1": "Enigma Protector",
    "enigma2": "Enigma Protector", ".ccg": "CCG Packer", ".perplex": "Perplex",
    ".spack": "Simple Pack", ".svkp": "SVKP", ".y0da": "Yoda Cryptor",
    ".alchemist": "Alchemist", ".mew": "MEW", ".pklstb": "PKLite",
}

# 可疑导入：函数名 -> (分类, 说明)
SUSPICIOUS_IMPORTS = {
    # 内存注入 / 反射加载
    "VirtualAllocEx": ("注入", "在别的进程里分配内存"),
    "VirtualProtect": ("注入", "改内存页权限（常配合 shellcode）"),
    "VirtualProtectEx": ("注入", "改远程进程页权限"),
    "WriteProcessMemory": ("注入", "写入其他进程内存"),
    "ReadProcessMemory": ("注入", "读取其他进程内存"),
    "CreateRemoteThread": ("注入", "在远程进程建线程"),
    "NtCreateThreadEx": ("注入", "底层线程创建"),
    "RtlCreateUserThread": ("注入", "底层线程创建"),
    "QueueUserAPC": ("注入", "APC 注入"),
    "SetThreadContext": ("注入", "线程上下文劫持"),
    "NtUnmapViewOfSection": ("注入", "进程镂空（Process Hollowing）"),
    "ZwUnmapViewOfSection": ("注入", "进程镂空"),
    "CreateProcess": ("进程", "创建进程（看命令行是否可疑）"),
    "CreateProcessA": ("进程", "创建进程"),
    "CreateProcessW": ("进程", "创建进程"),
    "ShellExecuteA": ("进程", "经 shell 启动程序"),
    "ShellExecuteW": ("进程", "经 shell 启动程序"),
    "WinExec": ("进程", "启动程序"),
    "TerminateProcess": ("进程", "结束进程（可能对抗杀软）"),
    # 反调试 / 反沙箱
    "IsDebuggerPresent": ("反调试", "检测调试器"),
    "CheckRemoteDebuggerPresent": ("反调试", "检测远程调试器"),
    "NtQueryInformationProcess": ("反调试", "查询调试端口/父进程"),
    "OutputDebugStringA": ("反调试", "调试输出/反调试技巧"),
    "GetTickCount": ("反沙箱", "时间差检测"),
    "GetTickCount64": ("反沙箱", "时间差检测"),
    "QueryPerformanceCounter": ("反沙箱", "高精度计时检测"),
    "Sleep": ("反沙箱", "延时逃避沙箱"),
    "GetSystemInfo": ("反沙箱", "采集 CPU/环境信息"),
    "GlobalMemoryStatusEx": ("反沙箱", "内存大小检测（沙箱常偏小）"),
    # 持久化 / 注册表 / 服务
    "RegSetValueExA": ("持久化", "写注册表自启动"),
    "RegSetValueExW": ("持久化", "写注册表自启动"),
    "RegCreateKeyExA": ("持久化", "创建注册表键"),
    "RegCreateKeyExW": ("持久化", "创建注册表键"),
    "CreateServiceA": ("持久化", "创建系统服务"),
    "CreateServiceW": ("持久化", "创建系统服务"),
    "OpenSCManagerA": ("持久化", "打开服务管理器"),
    "OpenSCManagerW": ("持久化", "打开服务管理器"),
    "StartServiceA": ("持久化", "启动服务"),
    "StartServiceW": ("持久化", "启动服务"),
    "SetWindowsHookExA": ("键盘记录", "安装全局钩子"),
    "SetWindowsHookExW": ("键盘记录", "安装全局钩子"),
    "GetAsyncKeyState": ("键盘记录", "轮询按键状态"),
    "GetKeyState": ("键盘记录", "按键状态"),
    "GetForegroundWindow": ("键盘记录", "取前台窗口"),
    "MapVirtualKeyA": ("键盘记录", "虚拟键转换"),
    # 网络
    "WSAStartup": ("网络", "初始化 Winsock"),
    "socket": ("网络", "创建套接字"),
    "connect": ("网络", "主动外连"),
    "send": ("网络", "发送数据"),
    "recv": ("网络", "接收数据"),
    "InternetOpenA": ("网络", "WinINet 初始化"),
    "InternetOpenW": ("网络", "WinINet 初始化"),
    "InternetOpenUrlA": ("网络", "下载/访问 URL"),
    "InternetOpenUrlW": ("网络", "下载/访问 URL"),
    "URLDownloadToFileA": ("下载", "下载文件到本地"),
    "URLDownloadToFileW": ("下载", "下载文件到本地"),
    "HttpSendRequestA": ("网络", "发 HTTP 请求"),
    "HttpSendRequestW": ("网络", "发 HTTP 请求"),
    "WinHttpOpen": ("网络", "WinHTTP 初始化"),
    "WinHttpSendRequest": ("网络", "WinHTTP 请求"),
    # 加密 / 编码（勒索、混淆）
    "CryptEncrypt": ("加密", "对称加密（勒索特征之一）"),
    "CryptGenKey": ("加密", "生成密钥"),
    "CryptAcquireContextA": ("加密", "获取加密上下文"),
    "CryptAcquireContextW": ("加密", "获取加密上下文"),
    "BCryptEncrypt": ("加密", "CNG 加密"),
    # 提权 / 凭据
    "OpenProcessToken": ("凭据", "打开进程令牌"),
    "AdjustTokenPrivileges": ("提权", "调整令牌权限"),
    "LookupPrivilegeValueA": ("提权", "查询特权名"),
    "LookupPrivilegeValueW": ("提权", "查询特权名"),
    "CredEnumerateA": ("凭据", "枚举凭据"),
    "CredEnumerateW": ("凭据", "枚举凭据"),
    "LsaOpenPolicy": ("凭据", "LSA 策略访问"),
    # 动态加载 / 反分析
    "LoadLibraryA": ("动态加载", "运行时加载 DLL"),
    "LoadLibraryW": ("动态加载", "运行时加载 DLL"),
    "GetProcAddress": ("动态加载", "运行时解析 API（常配合混淆）"),
    "LdrLoadDll": ("动态加载", "底层 DLL 加载"),
    "NtQuerySystemInformation": ("反分析", "查询系统信息/进程列表"),
    "FindFirstFileA": ("文件", "遍历文件"),
    "FindFirstFileW": ("文件", "遍历文件"),
    "MoveFileExA": ("文件", "移动/删除文件（自删除）"),
    "MoveFileExW": ("文件", "移动/删除文件（自删除）"),
    "DeleteFileA": ("文件", "删除文件"),
    "DeleteFileW": ("文件", "删除文件"),
}

ELF_TYPE = {0: "NONE", 1: "REL (可重定位)", 2: "EXEC (可执行)", 3: "DYN (PIE/共享库)", 4: "CORE (核心转储)"}
ELF_MACHINE = {
    3: "x86", 8: "MIPS", 20: "PowerPC", 21: "PowerPC64", 40: "ARM",
    42: "SuperH", 50: "IA64", 62: "x86-64", 183: "AArch64", 243: "RISC-V",
    258: "LoongArch",
}
ELF_PTYPE = {
    0: "NULL", 1: "LOAD", 2: "DYNAMIC", 3: "INTERP", 4: "NOTE", 5: "SHLIB",
    6: "PHDR", 7: "TLS", 0x6474E550: "GNU_EH_FRAME", 0x6474E551: "GNU_STACK",
    0x6474E552: "GNU_RELRO", 0x6474E553: "GNU_PROPERTY",
}
ELF_SHTYPE = {
    0: "NULL", 1: "PROGBITS", 2: "SYMTAB", 3: "STRTAB", 4: "RELA", 5: "HASH",
    6: "DYNAMIC", 7: "NOTE", 8: "NOBITS", 9: "REL", 10: "SHLIB", 11: "DYNSYM",
    14: "INIT_ARRAY", 15: "FINI_ARRAY", 16: "PREINIT_ARRAY", 17: "GROUP",
    18: "SYMTAB_SHNDX", 0x6FFFFFF6: "GNU_HASH", 0x6FFFFFFD: "GNU_verdef",
    0x6FFFFFFE: "GNU_verneed", 0x6FFFFFFF: "GNU_versym",
}
ELF_SHF_EXEC = 0x4
ELF_SHF_WRITE = 0x1


# ---------------------------------------------------------------------------
# 基础工具
# ---------------------------------------------------------------------------
def entropy(data):
    """香农熵（0-8）。样本太小时返回 0，避免噪声。"""
    if not data:
        return 0.0
    counter = Counter(data)
    total = float(len(data))
    value = 0.0
    for count in counter.values():
        p = count / total
        value -= p * math.log2(p)
    return round(value, 3)


def align(value, alignment):
    if alignment <= 1:
        return value
    return (value + alignment - 1) // alignment * alignment


def read_cstr(data, offset, limit=512):
    """读 C 字符串，越界返回空串。"""
    if offset is None or offset < 0 or offset >= len(data):
        return ""
    end = data.find(b"\x00", offset, min(offset + limit, len(data)))
    if end < 0:
        end = min(offset + limit, len(data))
    return data[offset:end].decode("utf-8", "replace")


def u16(data, offset):
    if offset < 0 or offset + 2 > len(data):
        return 0
    return struct.unpack_from("<H", data, offset)[0]


def u32(data, offset):
    if offset < 0 or offset + 4 > len(data):
        return 0
    return struct.unpack_from("<I", data, offset)[0]


def u64(data, offset):
    if offset < 0 or offset + 8 > len(data):
        return 0
    return struct.unpack_from("<Q", data, offset)[0]


def flags_text(value, table):
    names = [name for bit, name in table if value & bit]
    return ",".join(names) if names else "无"


# ---------------------------------------------------------------------------
# PE
# ---------------------------------------------------------------------------
class PEImage(object):
    def __init__(self, data):
        self.data = data
        self.warnings = []
        if len(data) < 0x40 or data[:2] != b"MZ":
            raise ValueError("不是 PE：缺少 MZ 头")
        self.e_lfanew = u32(data, 0x3C)
        if self.e_lfanew <= 0 or self.e_lfanew + 24 > len(data):
            raise ValueError("不是 PE：e_lfanew 越界（0x%X）" % self.e_lfanew)
        if data[self.e_lfanew:self.e_lfanew + 4] != b"PE\x00\x00":
            raise ValueError("不是 PE：PE 签名缺失")
        coff = self.e_lfanew + 4
        self.machine = u16(data, coff)
        self.number_of_sections = u16(data, coff + 2)
        self.timestamp = u32(data, coff + 4)
        self.size_of_optional = u16(data, coff + 16)
        self.characteristics = u16(data, coff + 18)
        opt = coff + 20
        self.opt_offset = opt
        self.magic = u16(data, opt)
        if self.magic not in (0x10B, 0x20B):
            raise ValueError("未知的可选头 Magic：0x%X" % self.magic)
        self.is_64 = self.magic == 0x20B
        self.entry_rva = u32(data, opt + 16)
        self.image_base = u64(data, opt + 24) if self.is_64 else u32(data, opt + 28)
        self.section_alignment = u32(data, opt + 32)
        self.file_alignment = u32(data, opt + 36)
        self.size_of_image = u32(data, opt + 56)
        self.size_of_headers = u32(data, opt + 60)
        self.subsystem = u16(data, opt + 68)
        self.dll_characteristics = u16(data, opt + 70)
        dd_off = opt + (112 if self.is_64 else 96)
        self.number_of_rva_and_sizes = u32(data, opt + (108 if self.is_64 else 92))
        self.data_dirs = []
        for i in range(min(self.number_of_rva_and_sizes, 16)):
            rva = u32(data, dd_off + i * 8)
            size = u32(data, dd_off + i * 8 + 4)
            self.data_dirs.append((rva, size))
        self.sections = self._parse_sections()

    def _parse_sections(self):
        sections = []
        start = self.opt_offset + self.size_of_optional
        for i in range(self.number_of_sections):
            off = start + i * 40
            if off + 40 > len(self.data):
                self.warnings.append("节表第 %d 项越界，已截断" % (i + 1))
                break
            raw_name = self.data[off:off + 8]
            name = raw_name.split(b"\x00", 1)[0].decode("latin-1", "replace")
            virtual_size = u32(self.data, off + 8)
            virtual_address = u32(self.data, off + 12)
            raw_size = u32(self.data, off + 16)
            raw_ptr = u32(self.data, off + 20)
            characteristics = u32(self.data, off + 36)
            body = b""
            if raw_ptr and raw_size and raw_ptr < len(self.data):
                body = self.data[raw_ptr:min(raw_ptr + raw_size, len(self.data))]
            perms = "".join([
                "R" if characteristics & SCN_MEM_READ else "-",
                "W" if characteristics & SCN_MEM_WRITE else "-",
                "X" if characteristics & SCN_MEM_EXECUTE else "-",
            ])
            sections.append({
                "name": name,
                "virtual_address": virtual_address,
                "virtual_size": virtual_size,
                "raw_size": raw_size,
                "raw_ptr": raw_ptr,
                "characteristics": characteristics,
                "flags": flags_text(characteristics, [
                    (SCN_CNT_CODE, "CODE"),
                    (SCN_CNT_INITIALIZED_DATA, "IDATA"),
                    (SCN_MEM_DISCARDABLE, "DISCARDABLE"),
                ]),
                "perms": perms,
                "entropy": entropy(body) if body else 0.0,
                "_body": body,
            })
        return sections

    def rva_to_offset(self, rva):
        """RVA -> 文件偏移；优先节表，其次头部。失败返回 None。"""
        if rva is None or rva < 0:
            return None
        if rva < self.size_of_headers or not self.sections:
            return rva if rva < len(self.data) else None
        for sec in self.sections:
            span = max(sec["virtual_size"], sec["raw_size"])
            if sec["virtual_address"] <= rva < sec["virtual_address"] + span:
                delta = rva - sec["virtual_address"]
                if delta >= sec["raw_size"]:
                    return None  # 落在未初始化区域（BSS）
                off = sec["raw_ptr"] + delta
                return off if off < len(self.data) else None
        return None

    def imports(self):
        """返回 [{'dll':..., 'functions': [...]}, ...]。"""
        if len(self.data_dirs) < 2:
            return []
        rva, _size = self.data_dirs[1]
        off = self.rva_to_offset(rva)
        if not off:
            return []
        result = []
        thunk_size = 8 if self.is_64 else 4
        for index in range(512):
            desc = off + index * 20
            if desc + 20 > len(self.data):
                break
            oft, _ts, _fc, name_rva, ft = struct.unpack_from("<IIIII", self.data, desc)
            if oft == 0 and name_rva == 0 and ft == 0:
                break
            dll = read_cstr(self.data, self.rva_to_offset(name_rva) or 0)
            thunk_rva = oft or ft
            thunk_off = self.rva_to_offset(thunk_rva)
            functions = []
            if thunk_off:
                for slot in range(4096):
                    pos = thunk_off + slot * thunk_size
                    if pos + thunk_size > len(self.data):
                        break
                    value = struct.unpack_from("<Q" if self.is_64 else "<I", self.data, pos)[0]
                    if value == 0:
                        break
                    ordinal_mask = (1 << 63) if self.is_64 else (1 << 31)
                    if value & ordinal_mask:
                        functions.append("Ordinal_%d" % (value & 0xFFFF))
                    else:
                        name_off = self.rva_to_offset(value & 0x7FFFFFFF)
                        if name_off:
                            functions.append(read_cstr(self.data, name_off + 2, 256))
            result.append({"dll": dll or "(未知 DLL)", "functions": [f for f in functions if f]})
        return result

    def scan(self, entropy_threshold=7.2):
        """汇总成可 JSON 化的 dict。"""
        imports = self.imports()
        total_imports = sum(len(item["functions"]) for item in imports)

        suspicious = []
        seen = set()
        for item in imports:
            for func in item["functions"]:
                meta = SUSPICIOUS_IMPORTS.get(func)
                if meta and func not in seen:
                    seen.add(func)
                    suspicious.append({
                        "function": func,
                        "dll": item["dll"],
                        "category": meta[0],
                        "why": meta[1],
                    })

        category_count = Counter(item["category"] for item in suspicious)

        present = set()
        for item in imports:
            for func in item["functions"]:
                present.add(func)
        import_chains = []
        for chain_name, needed, why in IMPORT_CHAINS:
            if all(func in present for func in needed):
                import_chains.append({
                    "chain": chain_name,
                    "functions": needed,
                    "why": why,
                })

        packer_hits = []
        for sec in self.sections:
            key = sec["name"].strip("\x00")
            if key in PACKER_SECTIONS:
                packer_hits.append({"section": key, "packer": PACKER_SECTIONS[key]})
        # UPX 还会在 overlay / DOS stub 里留 "UPX!" 标记
        if b"UPX!" in self.data[:4096] and not packer_hits:
            packer_hits.append({"section": "(DOS stub)", "packer": "UPX"})

        high_entropy = [
            {"name": sec["name"], "entropy": sec["entropy"], "raw_size": sec["raw_size"]}
            for sec in self.sections
            if sec["entropy"] >= entropy_threshold and sec["raw_size"] >= 512
        ]

        wx_sections = [
            {"name": sec["name"], "perms": sec["perms"], "entropy": sec["entropy"]}
            for sec in self.sections if sec["perms"] == "RWX"
        ]

        overlay_offset = 0
        for sec in self.sections:
            end = sec["raw_ptr"] + sec["raw_size"]
            if end > overlay_offset:
                overlay_offset = end
        overlay_offset = max(overlay_offset, self.size_of_headers)
        overlay_size = max(0, len(self.data) - overlay_offset)
        overlay = {
            "offset": overlay_offset,
            "size": overlay_size,
            "entropy": entropy(self.data[overlay_offset:overlay_offset + 1024 * 1024]) if overlay_size else 0.0,
        } if overlay_size else None

        security_dir = self.data_dirs[4] if len(self.data_dirs) > 4 else (0, 0)
        notes = []
        if overlay and security_dir[1]:
            notes.append("Overlay 可能包含 Authenticode 签名证书表（Security 目录非空），需人工区分。")
        if wx_sections:
            notes.append("存在 RWX 节区：常见于加壳器/自解码载荷。")
        if total_imports == 0 and not any(sec["raw_size"] for sec in self.sections):
            notes.append("导入表为空且无原始数据：高度可疑或文件被截断。")

        return {
            "format": "PE",
            "arch": PE_MACHINE.get(self.machine, "未知(0x%X)" % self.machine),
            "bits": 64 if self.is_64 else 32,
            "magic": "PE32+" if self.is_64 else "PE32",
            "entry_rva": "0x%X" % self.entry_rva,
            "image_base": "0x%X" % self.image_base,
            "size_of_image": self.size_of_image,
            "subsystem": SUBSYSTEM.get(self.subsystem, str(self.subsystem)),
            "characteristics": flags_text(self.characteristics, PE_CHARACTERISTICS),
            "timestamp": self.timestamp,
            "timestamp_utc": _ts_to_utc(self.timestamp),
            "sections": [
                {
                    "name": sec["name"],
                    "virtual_address": "0x%X" % sec["virtual_address"],
                    "virtual_size": sec["virtual_size"],
                    "raw_size": sec["raw_size"],
                    "raw_ptr": "0x%X" % sec["raw_ptr"],
                    "perms": sec["perms"],
                    "flags": sec["flags"],
                    "entropy": sec["entropy"],
                }
                for sec in self.sections
            ],
            "imports": imports,
            "import_count": total_imports,
            "dll_count": len(imports),
            "suspicious_imports": suspicious,
            "suspicious_categories": dict(category_count),
            "import_chains": import_chains,
            "packer_hits": packer_hits,
            "high_entropy_sections": high_entropy,
            "rwx_sections": wx_sections,
            "overlay": overlay,
            "digital_signature_dir": {"rva": "0x%X" % security_dir[0], "size": security_dir[1]},
            "has_digital_signature": bool(security_dir[0] and security_dir[1]),
            "notes": notes,
        }


def _ts_to_utc(timestamp):
    """PE TimeDateStamp -> UTC 字符串；0 或越界返回空。"""
    if not timestamp:
        return ""
    import datetime
    try:
        return datetime.datetime.fromtimestamp(timestamp, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (OverflowError, OSError, ValueError):
        return ""


# ---------------------------------------------------------------------------
# ELF
# ---------------------------------------------------------------------------
class ELFImage(object):
    def __init__(self, data):
        self.data = data
        self.warnings = []
        if len(data) < 16 or data[:4] != b"\x7fELF":
            raise ValueError("不是 ELF：magic 不匹配")
        self.ei_class = data[4]
        self.ei_data = data[5]
        if self.ei_data != 1:
            raise ValueError("仅支持小端 ELF（ei_data=1），当前为 %d" % self.ei_data)
        self.is_64 = self.ei_class == 2
        if self.ei_class not in (1, 2):
            raise ValueError("非法 EI_CLASS：%d" % self.ei_class)
        self.e_type = u16(data, 16)
        self.e_machine = u16(data, 18)
        if self.is_64:
            self.e_entry = u64(data, 24)
            self.e_phoff = u64(data, 32)
            self.e_shoff = u64(data, 40)
            self.e_phentsize = u16(data, 54)
            self.e_phnum = u16(data, 56)
            self.e_shentsize = u16(data, 58)
            self.e_shnum = u16(data, 60)
            self.e_shstrndx = u16(data, 62)
        else:
            self.e_entry = u32(data, 24)
            self.e_phoff = u32(data, 28)
            self.e_shoff = u32(data, 32)
            self.e_phentsize = u16(data, 42)
            self.e_phnum = u16(data, 44)
            self.e_shentsize = u16(data, 46)
            self.e_shnum = u16(data, 48)
            self.e_shstrndx = u16(data, 50)
        self.sections = self._parse_sections()
        self.segments = self._parse_segments()

    def _parse_sections(self):
        sections = []
        if not self.e_shoff or not self.e_shnum:
            self.warnings.append("没有节头表（已 strip 或加壳）")
            return sections
        count = min(self.e_shnum, 128)
        strtab_off = 0
        if self.e_shstrndx and self.e_shstrndx < count:
            strtab_off = self._section_offset(self.e_shstrndx)
        for i in range(count):
            off = self.e_shoff + i * self.e_shentsize
            if off + (64 if self.is_64 else 40) > len(self.data):
                self.warnings.append("节头表第 %d 项越界，已截断" % i)
                break
            name_off = u32(self.data, off)
            sh_type = u32(self.data, off + 4)
            if self.is_64:
                sh_flags = u64(self.data, off + 8)
                sh_addr = u64(self.data, off + 16)
                sh_offset = u64(self.data, off + 24)
                sh_size = u64(self.data, off + 32)
            else:
                sh_flags = u32(self.data, off + 8)
                sh_addr = u32(self.data, off + 12)
                sh_offset = u32(self.data, off + 16)
                sh_size = u32(self.data, off + 20)
            name = read_cstr(self.data, strtab_off + name_off, 64) if strtab_off else ""
            body = b""
            if sh_offset and sh_size and sh_offset < len(self.data):
                body = self.data[sh_offset:min(sh_offset + sh_size, len(self.data))]
            flags = "".join([
                "W" if sh_flags & ELF_SHF_WRITE else "-",
                "X" if sh_flags & ELF_SHF_EXEC else "-",
            ])
            sections.append({
                "name": name or "(unnamed)",
                "type": ELF_SHTYPE.get(sh_type, "0x%X" % sh_type),
                "addr": "0x%X" % sh_addr,
                "offset": sh_offset,
                "size": sh_size,
                "flags": flags,
                "entropy": entropy(body) if body and sh_type != 8 else 0.0,
            })
        return sections

    def _section_offset(self, index):
        off = self.e_shoff + index * self.e_shentsize
        if off + (64 if self.is_64 else 40) > len(self.data):
            return 0
        return u64(self.data, off + 24) if self.is_64 else u32(self.data, off + 16)

    def _parse_segments(self):
        segments = []
        if not self.e_phoff or not self.e_phnum:
            return segments
        for i in range(min(self.e_phnum, 64)):
            off = self.e_phoff + i * self.e_phentsize
            if off + (56 if self.is_64 else 32) > len(self.data):
                self.warnings.append("段头表第 %d 项越界，已截断" % i)
                break
            p_type = u32(self.data, off)
            if self.is_64:
                p_flags = u32(self.data, off + 4)
                p_offset = u64(self.data, off + 8)
                p_vaddr = u64(self.data, off + 16)
                p_filesz = u64(self.data, off + 32)
                p_memsz = u64(self.data, off + 40)
            else:
                p_offset = u32(self.data, off + 4)
                p_vaddr = u32(self.data, off + 8)
                p_filesz = u32(self.data, off + 16)
                p_memsz = u32(self.data, off + 20)
                p_flags = u32(self.data, off + 24)
            flags = "".join([
                "R" if p_flags & 4 else "-",
                "W" if p_flags & 2 else "-",
                "X" if p_flags & 1 else "-",
            ])
            segments.append({
                "type": ELF_PTYPE.get(p_type, "0x%X" % p_type),
                "offset": p_offset,
                "vaddr": "0x%X" % p_vaddr,
                "filesz": p_filesz,
                "memsz": p_memsz,
                "flags": flags,
            })
        return segments

    def scan(self, entropy_threshold=7.2):
        high_entropy = [
            {"name": sec["name"], "entropy": sec["entropy"], "size": sec["size"]}
            for sec in self.sections
            if sec["entropy"] >= entropy_threshold and sec["size"] >= 512
        ]
        interp = ""
        for seg in self.segments:
            if seg["type"] == "INTERP":
                interp = read_cstr(self.data, seg["offset"], 256)
        packed = any(sec["name"] in ("UPX0", "UPX1", "UPX2") for sec in self.sections)
        wx = [seg for seg in self.segments if seg["flags"] == "RWX"]
        notes = []
        if not self.sections:
            notes.append("无节头表：可能被 strip 或加壳。")
        if wx:
            notes.append("存在 RWX 段（JIT 或自解码代码）。")
        if packed:
            notes.append("节名含 UPX：典型 UPX 加壳。")
        return {
            "format": "ELF",
            "arch": ELF_MACHINE.get(self.e_machine, "未知(%d)" % self.e_machine),
            "bits": 64 if self.is_64 else 32,
            "endian": "little",
            "type": ELF_TYPE.get(self.e_type, str(self.e_type)),
            "entry": "0x%X" % self.e_entry,
            "interpreter": interp,
            "stripped": not any(sec["name"] == ".symtab" for sec in self.sections),
            "sections": self.sections,
            "segments": self.segments,
            "high_entropy_sections": high_entropy,
            "packed_guess": "UPX" if packed else "",
            "notes": notes,
        }


# ---------------------------------------------------------------------------
# 人类可读输出
# ---------------------------------------------------------------------------
def render_pe(info):
    lines = []
    lines.append("=" * 72)
    lines.append("PE 分诊报告")
    lines.append("=" * 72)
    lines.append("架构          : %s（%d 位，%s）" % (info["arch"], info["bits"], info["magic"]))
    lines.append("入口 RVA      : %s   镜像基址: %s" % (info["entry_rva"], info["image_base"]))
    lines.append("子系统        : %s" % info["subsystem"])
    lines.append("文件特征      : %s" % info["characteristics"])
    lines.append("编译时间戳    : %s (%s)" % (info["timestamp"], info["timestamp_utc"] or "无效/零"))
    lines.append("数字签名      : %s" % ("有（未校验有效性）" if info["has_digital_signature"] else "无"))
    lines.append("")
    lines.append("-- 节区 ----------------------------------------------------------------")
    lines.append("%-10s %-10s %10s %10s %8s %-5s %6s  %s" % (
        "名称", "虚拟地址", "虚拟大小", "原始大小", "熵", "权限", "属性", "可疑"))
    for sec in info["sections"]:
        mark = ""
        if sec["perms"] == "RWX":
            mark = "RWX!"
        elif sec["entropy"] >= 7.2:
            mark = "高熵"
        lines.append("%-10s %-10s %10d %10d %8.3f %-5s %6s  %s" % (
            sec["name"][:10], sec["virtual_address"], sec["virtual_size"],
            sec["raw_size"], sec["entropy"], sec["perms"], sec["flags"], mark))
    lines.append("")
    lines.append("-- 导入 ----------------------------------------------------------------")
    lines.append("DLL 数：%d，导入函数数：%d" % (info["dll_count"], info["import_count"]))
    for item in info["imports"][:12]:
        shown = ", ".join(item["functions"][:12])
        more = " ..." if len(item["functions"]) > 12 else ""
        lines.append("  %-28s %s%s" % (item["dll"][:28], shown, more))
    if len(info["imports"]) > 12:
        lines.append("  ... 其余 %d 个 DLL 见 --json" % (len(info["imports"]) - 12))
    lines.append("")
    lines.append("-- 可疑导入 ------------------------------------------------------------")
    if info["suspicious_imports"]:
        for item in info["suspicious_imports"]:
            lines.append("  [%-6s] %-26s %s" % (item["category"], item["function"], item["why"]))
        lines.append("  分类统计：%s" % ", ".join(
            "%s=%d" % (k, v) for k, v in sorted(info["suspicious_categories"].items())))
    else:
        lines.append("  （未命中内置规则，不代表安全）")
    if info.get("import_chains"):
        lines.append("  导入组合：")
        for item in info["import_chains"]:
            lines.append("    [%s] %s" % (item["chain"], item["why"]))
    lines.append("")
    lines.append("-- 加壳 / Overlay ------------------------------------------------------")
    if info["packer_hits"]:
        for hit in info["packer_hits"]:
            lines.append("  节名特征：%-14s -> %s" % (hit["section"], hit["packer"]))
    else:
        lines.append("  节名特征：未命中")
    if info["high_entropy_sections"]:
        lines.append("  高熵节区：%s" % ", ".join(
            "%s(%.2f)" % (s["name"], s["entropy"]) for s in info["high_entropy_sections"]))
    if info["rwx_sections"]:
        lines.append("  RWX 节区：%s" % ", ".join(s["name"] for s in info["rwx_sections"]))
    if info["overlay"]:
        lines.append("  Overlay ：偏移 0x%X，大小 %d 字节，熵 %.3f" % (
            info["overlay"]["offset"], info["overlay"]["size"], info["overlay"]["entropy"]))
    else:
        lines.append("  Overlay ：无")
    if info["notes"]:
        lines.append("")
        for note in info["notes"]:
            lines.append("  * %s" % note)
    lines.append("=" * 72)
    return "\n".join(lines)


def render_elf(info):
    lines = []
    lines.append("=" * 72)
    lines.append("ELF 分诊报告")
    lines.append("=" * 72)
    lines.append("类型          : %s" % info["type"])
    lines.append("架构          : %s（%d 位，%s 端）" % (info["arch"], info["bits"], info["endian"]))
    lines.append("入口          : %s" % info["entry"])
    lines.append("解释器        : %s" % (info["interpreter"] or "无（静态链接）"))
    lines.append("符号表        : %s" % ("已 strip" if info["stripped"] else "存在 .symtab"))
    lines.append("")
    lines.append("-- 节区 ----------------------------------------------------------------")
    lines.append("%-18s %-16s %-10s %10s %8s %-4s %6s" % (
        "名称", "类型", "地址", "大小", "熵", "权限", "偏移"))
    for sec in info["sections"]:
        lines.append("%-18s %-16s %-10s %10d %8.3f %-4s 0x%X" % (
            sec["name"][:18], sec["type"], sec["addr"], sec["size"],
            sec["entropy"], sec["flags"], sec["offset"]))
    lines.append("")
    lines.append("-- 段表 ----------------------------------------------------------------")
    lines.append("%-14s %-10s %-12s %10s %10s %-4s" % (
        "类型", "偏移", "虚拟地址", "文件大小", "内存大小", "权限"))
    for seg in info["segments"]:
        lines.append("%-14s 0x%-8X %-12s %10d %10d %-4s" % (
            seg["type"], seg["offset"], seg["vaddr"], seg["filesz"], seg["memsz"], seg["flags"]))
    lines.append("")
    if info["high_entropy_sections"]:
        lines.append("高熵节区：%s" % ", ".join(
            "%s(%.2f)" % (s["name"], s["entropy"]) for s in info["high_entropy_sections"]))
    if info["packed_guess"]:
        lines.append("加壳猜测：%s" % info["packed_guess"])
    if info["notes"]:
        for note in info["notes"]:
            lines.append("  * %s" % note)
    lines.append("=" * 72)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------
def triage(path, entropy_threshold=7.2):
    if not os.path.isfile(path):
        raise SystemExit("[错误] 文件不存在：%s" % path)
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        raise SystemExit("[错误] 读取失败：%s（%s）" % (path, exc))
    if not data:
        raise SystemExit("[错误] 空文件：%s" % path)

    info = {
        "file": os.path.abspath(path),
        "size": len(data),
        "entropy": entropy(data),
        "md5": _hash(data, "md5"),
        "sha1": _hash(data, "sha1"),
        "sha256": _hash(data, "sha256"),
        "magic": data[:16].hex(),
    }

    parsed = None
    errors = []
    if data[:2] == b"MZ":
        try:
            parsed = PEImage(data)
            info.update(parsed.scan(entropy_threshold))
        except ValueError as exc:
            errors.append(str(exc))
    elif data[:4] == b"\x7fELF":
        try:
            parsed = ELFImage(data)
            info.update(parsed.scan(entropy_threshold))
        except ValueError as exc:
            errors.append(str(exc))

    if parsed is None:
        info["format"] = "未知"
        info["notes"] = errors + ["文件头既不是 MZ 也不是 ELF，按原始二进制处理。"]
        info["sections"] = []

    info["pefile_crosscheck"] = _crosscheck_pefile(path, info)

    return info, parsed


def _hash(data, algo):
    import hashlib
    h = hashlib.new(algo)
    h.update(data)
    return h.hexdigest()


def _crosscheck_pefile(path, info):
    """装了 pefile 就顺手交叉校验；没装返回 None，不影响主流程。"""
    if info.get("format") != "PE":
        return None
    try:
        import pefile  # noqa: F401
    except Exception:
        return {"available": False, "note": "未安装 pefile，使用内置结构体解析"}
    try:
        pe = pefile.PE(path, fast_load=True)
        machine = pe.FILE_HEADER.Machine
        sections = len(pe.sections)
        return {
            "available": True,
            "machine": "0x%X" % machine,
            "number_of_sections": sections,
            "match_machine": machine == _machine_value(info),
            "match_sections": sections == len(info.get("sections", [])),
            "note": "已用 pefile 交叉校验（仅头字段）",
        }
    except Exception as exc:  # pefile 对畸形样本会抛各种异常
        return {"available": True, "error": str(exc), "note": "pefile 解析失败，以内置解析为准"}


def _machine_value(info):
    for value, name in PE_MACHINE.items():
        if name == info.get("arch"):
            return value
    return -1


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="bin_triage.py",
        description="PE/ELF 二进制分诊：架构、节区熵、可疑导入、Overlay、加壳特征。",
        epilog=(
            "示例：\n"
            "  python3 bin_triage.py sample.exe\n"
            "  python3 bin_triage.py libfoo.so --json > triage.json\n"
            "  python3 bin_triage.py sample.dll --entropy-threshold 7.0"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("file", help="样本路径（PE 或 ELF）")
    parser.add_argument("--json", action="store_true", help="输出 JSON 而不是摘要")
    parser.add_argument("--entropy-threshold", type=float, default=7.2,
                        help="高熵节区阈值，0-8，默认 7.2")
    args = parser.parse_args(argv)

    if not 0.0 <= args.entropy_threshold <= 8.0:
        sys.stderr.write("[错误] --entropy-threshold 必须在 0-8 之间\n")
        return 2

    info, _parsed = triage(args.file, args.entropy_threshold)

    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0

    print("文件          : %s" % info["file"])
    print("大小          : %d 字节   整体熵: %.3f" % (info["size"], info["entropy"]))
    print("MD5           : %s" % info["md5"])
    print("SHA1          : %s" % info["sha1"])
    print("SHA256        : %s" % info["sha256"])
    print("")
    if info["format"] == "PE":
        print(render_pe(info))
    elif info["format"] == "ELF":
        print(render_elf(info))
    else:
        print("格式          : 未知 / 原始数据")
        print("文件头(hex)   : %s" % info["magic"])
        for note in info.get("notes", []):
            print("  * %s" % note)
    cross = info.get("pefile_crosscheck")
    if cross and cross.get("available") is False:
        print("[提示] 未安装 pefile，已使用内置结构体解析（结果不受影响）。")
    elif cross and cross.get("available"):
        if cross.get("error"):
            print("[提示] pefile 交叉校验失败：%s" % cross["error"])
        else:
            print("[提示] pefile 交叉校验：Machine=%s 节区数=%s（%s）" % (
                cross.get("machine"), cross.get("number_of_sections"),
                "一致" if cross.get("match_machine") and cross.get("match_sections") else "不一致，请人工复核"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
