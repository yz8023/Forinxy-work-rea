# 11 YARA 规则工程与分诊流水线

用途：把「一堆不知名样本」压成「可解释的家族命中 + IOC + 报告」——规则怎么写才不误报、怎么跑得快、怎么批量扫、怎么接沙箱与脱壳服务。

## 0. 输入与前置

| 项 | 要拿到什么 | 缺了怎么补 |
|---|---|---|
| 样本集 | 待分诊文件（APK / PE / ELF / 固件切片 / 内存 dump） | 按魔数抽：`file` 或 `xxd -l 16`，统一落 `cases/_inbox/` |
| YARA 版本 | `yara -v` ≥ 4.3，`pe` / `math` / `hash` / `dex` 模块齐全 | 低版本删掉 `dex` 逻辑，改用 `uint32(0)` 判 DEX 魔数 |
| 规则库 | 自研 `rules/` + 第三方（YARA-Rules、Elastic、Neo23x0） | 第三方只当「参考标签」，不进判定链 |
| 良性基线 | 系统文件、办公软件、常见 SDK 的 SHA256 清单 | 用 `hash.sha256(0, filesize)` 做规则内排除 + 外部白名单双保险 |

判据：分诊开工前必须能回答「这条规则命中了样本的哪几个字节、这些字节为什么恶意」。答不出来就是没分诊完，只是打了个标签。

## 1. 字符串选择三原则

规则质量 90% 取决于串选得好不好，写法是次要的。

1. **唯一性**：串必须只属于目标家族。验证方法是在良性语料上跑一遍，命中数必须为 0；不为 0 就加长串或加前缀。
2. **稳定性**：跨编译、跨版本、跨加壳阶段仍然存在。优先选 C2 协议路径、配置结构魔数、加密常量表、错误提示短语；避开编译器样板、版本号、通用 API 名。
3. **可解释性**：每一条串都要能写一句「它是什么」。写不出语义的串一律删掉——那是熵，不是特征。

配套的数量纪律：单条规则 3~8 个串。串越多越容易在版本迭代里失配，也越容易被单点替换打掉。

```bash
# 挑候选串：频次 + 长度过滤，先看出现 1~3 次的稀有串
strings -a -n 6 sample.bin | sort | uniq -c | sort -rn | head -60
strings -a -n 8 sample.bin | grep -Ei 'http|\.php|/gate|token|User-Agent' | sort -u
```

## 2. text / hex / regex 的用法边界

| 类型 | 什么时候用 | 写法示例 | 主要坑 |
|---|---|---|---|
| `text`（默认） | 明文字符串、URL 路径、注册表键、API 名 | `$a = "Software\\Microsoft\\Windows\\CurrentVersion\\Run"` | 默认区分大小写且是 ASCII；宽字符要另写 `wide` |
| `ascii` + `wide` | 同串可能以 ANSI 与 UTF-16LE 两种形式出现 | `$a = "cmd.exe" ascii wide` | 两个修饰符各占一条串位，`#` 计数会翻倍 |
| `hex` | 指令序列、结构体魔数、跳转 stub | `$h = { 60 E8 00 00 00 00 5D 81 ED }` | 头部不能写 `??`；通配符与 `[2-6]` 跳跃区间都会显著变慢 |
| `regex` | 域名族、URL 路径变体、编码后的串 | `$r = /https?:\/\/[a-z0-9]{6,12}\.(top|xyz|cc)\/[a-z]{4,8}\.php/` | `nocase`（即 `/i`）在大文件上是灾难；`.*` 跨全文回溯会被拒绝编译 |
| `xor`（4.3+） | 单字节异或混淆的 C2 串 | `$x = "powershell -w hidden" xor(0x01-0xff) ascii` | 等价 255 条串，必须配 `filesize < 5MB` 门 |

```bash
# 单条草稿规则打良性语料，命中必须是 0；再打恶意语料看覆盖率
yara -r -w drafts/one.yar /data/local/tmp/benign/ | wc -l
yara -r -w drafts/one.yar /data/local/tmp/malware/family_x/ | wc -l
```

## 3. condition 与模块用法

| 表达式 | 回答什么问题 | 典型用法 |
|---|---|---|
| `uint16(0) == 0x5A4D` | 是不是 MZ | 最低成本的入口门 |
| `pe.is_pe` / `pe.is_dll()` | 结构是否合法 PE / DLL | 内存 dump 上常为 false，改用偏移判断 |
| `pe.number_of_sections` | 节区数是否异常 | 加壳样本常见 2~3 节且名字乱码 |
| `pe.sections[i].name` | 节区名 | `UPX0` / `.themida` / 随机名 |
| `pe.entry_point` + `pe.image_base` | 入口是否落在最后一节 | 典型 packer 特征 |
| `pe.imphash()` | 导入表指纹 | 同一 builder 生成的样本 imphash 相同 |
| `pe.number_of_imports` | 导入是否极少 | loader 常见 < 10 |
| `math.entropy(offset, size)` | 某段是否加密/压缩 | `math.entropy(0, filesize) > 7.2` |
| `hash.sha256(0, filesize)` | 哈希排除 | 白名单直接 `not` 掉 |
| `for any i in (0..pe.number_of_sections-1)` | 遍历节区 | 节区名/熵批量判断 |
| `#a >= 3 and @a[1] < 0x1000` | 出现次数 + 首个偏移 | 「串在前 4KB」这类结构约束 |
| `filesize < 5MB` | 性能门 | 所有重规则第一行就写 |

`condition` 的写法纪律：**先门控、后特征、再计数**。门控（`filesize` / MZ / 架构）放最前，引擎可以整文件跳过。

## 4. 性能陷阱

| 陷阱 | 代价 | 修法 |
|---|---|---|
| 短于 4 字节的串（`"MZ"`、`"cmd"`） | 命中爆炸，状态机吃内存 | 加长或改成带上下文的 hex |
| 以通配符开头的 hex（`{ ?? 4D 5A }`） | 无法建索引，退化成逐字节扫 | 把已知字节提前到首位 |
| 正则带 `/i` 且含量词 | 每字节一次大小写归一 | 拆成小写/大写精确串，或加 `filesize` 门 |
| `for any i in (0..filesize)` | O(n²)，大文件直接超时 | 改成固定窗口或 `uint32(offset)` 递推 |
| 未编译规则（`.yar` 直跑） | 每次重编 AST，慢 3~10 倍 | `yarac` 编译成 `.yarc`，扫描用 `-C` |
| 无 `--timeout` | 单个畸形样本卡死整批 | 统一加 `--timeout 60` |

## 5. private / global / tag / meta 规范

| 关键字 | 作用 | 本技能约定 |
|---|---|---|
| `private` | 命中不输出，只作内部判定 | 所有辅助子规则都是 private（如 `is_pe_file`） |
| `global` | 所有规则共享的前置条件 | 只用于整批公共门，滥用会让全部规则静默失效 |
| `tag` | 检索维度 | 固定四维：家族、平台、阶段、来源，如 `tag emotet loader win pe` |
| `meta` | 可审计元数据 | 必填 `author`/`date`/`description`/`reference`/`hash`/`severity`/`tlp`/`confidence` |

```yara
rule Family_Stage_Platform
{
    meta:
        author      = "eta-reverse-kb"
        date        = "2026-11-12"
        description = "一句话说明命中的是什么行为，不要写「疑似恶意」"
        reference   = "https://example.invalid/report"
        hash        = "样本 sha256，用于回归"
        severity    = "high"
        confidence  = "medium"
        tlp         = "AMBER"
    strings:
        $a = "..." ascii
    condition:
        filesize < 5MB and uint16(0) == 0x5A4D and $a
}
```

`confidence` 三档含义写进 `README`：`high` 单条即可定性；`medium` 需配合沙箱或第二条规则；`low` 仅作线索，禁止单独进报告结论。

## 6. 四条可直接使用的规则

### 6.1 Emotet 风格 loader（stage-1 位置无关 stub）

```yara
import "math"

private rule is_pe_file
{
    condition:
        uint16(0) == 0x5A4D and uint32(uint32(0x3C)) == 0x00004550
}

rule Loader_EmotetStyle_PIC_Stub
{
    meta:
        author      = "eta-reverse-kb"
        date        = "2026-11-12"
        description = "pushad + delta-call + pop ebp 的位置无关加载 stub，配合高熵与极少导入判定 Emotet 风格 stage-1"
        severity    = "high"
        confidence  = "medium"
    strings:
        // pushad; call $+5; pop ebp; sub ebp, imm32 —— 取当前 EIP 的标准手法
        $stub1 = { 60 E8 00 00 00 00 5D 81 ED }
        // 变体：pop ebp; mov ebp, esp
        $stub2 = { 60 E8 00 00 00 00 5D 8B E5 }
        $api1  = "LoadLibraryA" ascii          // 动态解析 API
        $api2  = "GetProcAddress" ascii
        $s1    = "Mozilla/5.0 (Windows NT 6.1" ascii wide
    condition:
        is_pe_file and filesize < 8MB
        and pe.number_of_sections >= 2 and pe.number_of_sections <= 5
        and pe.number_of_imports < 12
        and math.entropy(0, filesize) > 7.1
        and any of ($stub*)
        and 1 of ($api*, $s1)
}
```

判据：命中的样本必须同时满足「入口在最后一个节区内」且「`objdump -d` 能看到 `pushad` 后紧跟 `call $+5`」。只有高熵没有 stub 的归到 `packed_generic`，不算 loader。

### 6.2 Cobalt Strike beacon 内存特征

```yara
rule CobaltStrike_Beacon_InMemory
{
    meta:
        author      = "eta-reverse-kb"
        date        = "2026-11-12"
        description = "内存镜像中的 CS beacon：MZ/PE 头 + 配置块魔数 + 反射加载/后渗透串，需 2 项以上佐证"
        severity    = "critical"
        confidence  = "medium"
    strings:
        $mz    = { 4D 5A }
        $pe    = "PE\x00\x00"
        $cfg   = { 00 01 00 01 00 02 }          // 配置块起始魔数
        $mask1 = { 69 68 69 68 }                // 常见 XOR 掩码，随版本变化
        $ref   = "ReflectiveLoader" ascii
        $post1 = "screenshot" ascii
        $post2 = "keylogger" ascii
        $post3 = "portscan" ascii
    condition:
        filesize < 64MB
        and $mz at 0 and $pe and $cfg
        and 2 of ($mask*, $ref, $post*)
}
```

判据：`$cfg` 附近 4KB 内必须能找到可解的 4 字节密钥，解出的配置前 2 字节是 `0x0001`。解得出来才算 Beacon 实锤，解不出来只记「疑似 CS 配置块」。

### 6.3 UPX 加壳通用检出

```yara
import "math"

rule Packer_UPX_Generic
{
    meta:
        author      = "eta-reverse-kb"
        date        = "2026-11-12"
        description = "UPX 加壳通用识别：节区名 / 魔数 / 高熵三路取二，覆盖改过节区名的变种"
        severity    = "info"
        confidence  = "high"
    strings:
        $upx_magic = { 55 50 58 21 }            // "UPX!"
        $sec0      = "UPX0" ascii
        $sec1      = "UPX1" ascii
        $ver       = /UPX [34]\.[0-9]{2}/ ascii
        $l_info    = "$Info: This file is packed with the UPX executable packer" ascii
    condition:
        uint16(0) == 0x5A4D and filesize < 20MB
        and (
              (2 of ($sec*))
            or ($upx_magic and 1 of ($ver, $l_info))
            or ($upx_magic and math.entropy(pe.sections[pe.number_of_sections-1].raw_data_offset, 4096) > 7.0)
        )
}
```

判据：`upx -d` 能成功还原且还原后节区数变化，确认标准 UPX；`upx -d` 失败但 `$upx_magic` 命中，说明是改过的 UPX，转 05 号文件的脱壳流程。

### 6.4 Android 恶意 SDK 特征

```yara
rule Android_Malicious_SDK_DynamicLoader
{
    meta:
        author      = "eta-reverse-kb"
        date        = "2026-11-12"
        description = "APK/DEX 内的恶意 SDK：动态加载外部 DEX + 反射调用 + 设备信息采集组合"
        severity    = "high"
        confidence  = "medium"
    strings:
        $dex_magic = { 64 65 78 0A }                        // "dex\n"
        $load1 = "Ldalvik/system/DexClassLoader;" ascii
        $load2 = "Ldalvik/system/InMemoryDexClassLoader;" ascii
        $load3 = "Ldalvik/system/PathClassLoader;" ascii
        $refl  = "Ljava/lang/reflect/Method;->invoke" ascii
        $hide1 = "Landroid/app/ActivityThread;->currentActivityThread" ascii
        $dev1  = "/proc/self/maps" ascii
        $dev2  = "getDeviceId" ascii
        $url   = /https?:\/\/[a-z0-9]{6,16}\.(top|xyz|cc|shop|cyou)\/[a-z0-9_]{3,10}\.php/ ascii
    condition:
        filesize < 60MB
        and ($dex_magic at 0 or uint32(0) == 0x04034b50)     // 直接是 dex，或是 APK(ZIP)
        and 1 of ($load*) and $refl
        and 1 of ($hide*, $dev*)
        and $url
}
```

判据：命中后必须解包确认 `classes.dex` 里 `DexClassLoader` 的参数来自 `assets/` 或网络下载的 `.jar/.dex`。只命中 `PathClassLoader` 的多半是正常插件框架（RePlugin、Tinker），归为低置信。

## 7. 误报控制流程

| 步骤 | 做什么 | 通过标准 |
|---|---|---|
| 1 哈希白名单 | `rules/_whitelist.yar` 或 `whitelist.sha256` 文本，扫描前过滤 | 已知良性文件全部被排除 |
| 2 良性回归 | 300+ 真实良性文件（系统 APK、常用 PE、正常 ELF） | 命中数为 0，或每条命中都有解释 |
| 3 分家族验证 | 同一规则打「同家族 / 他家族 / 良性」三组 | 见下方矩阵 |
| 4 弱特征降级 | 只靠结构、熵、节区名的规则 | 一律 `confidence=low` + `severity=info` |
| 5 重叠检查 | 同家族多条规则互斥性 | 单样本不会报出两个家族 |

| 规则状态 | 同家族命中率 | 他家族命中率 | 良性命中数 | 结论 |
|---|---|---|---|---|
| 目标 | ≥ 80% | ≤ 5% | 0 | 可用 |
| 示例 | 92%（23/25） | 3%（2/60） | 0 | 可用，2 个他家族样本人工复核 |
| 需修 | 40% | 20% | 7 | 串太通用，回第 1 节重选 |

## 8. 批量扫描

```bash
# 编译一次反复使用；-w 关掉「规则可能过慢/过通用」警告；-p 并行；--timeout 单文件上限
yarac rules/all.yar build/all.yarc
yara -C -r -w -p 8 --timeout 60 build/all.yarc /data/local/tmp/samples/ \
  > reports/scan.txt 2> reports/scan.err
# 按规则名统计命中分布
yara -C -r -w -p 8 build/all.yarc /data/local/tmp/samples/ | awk '{print $1}' | sort | uniq -c | sort -rn
```

yara-python 并发骨架（超时 + 内存上限 + 命中可解释输出）：

```python
# scan.py —— 并发扫描 + 单文件超时 + 偏移/字节级证据
import os, sys, json, resource
from concurrent.futures import ProcessPoolExecutor, as_completed
import yara

RULES, TIMEOUT, MAX_SIZE = "build/all.yarc", 60, 64 << 20

def limit_mem():                      # 每进程 1GB，防畸形样本吃穿内存
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))

def scan(path):
    if os.path.getsize(path) > MAX_SIZE:
        return {"file": path, "skipped": "too_large"}
    try:
        matches = yara.compile(RULES).match(path, timeout=TIMEOUT)
    except yara.TimeoutError:
        return {"file": path, "error": "timeout"}
    except yara.Error as e:
        return {"file": path, "error": str(e)}
    out = []
    for m in matches:
        # 每条命中都带上 rule/tag/meta/偏移/原始字节，保证结论可解释
        ev = [{"id": s.identifier, "offset": i.offset, "bytes": i.matched_data[:32].hex()}
              for s in m.strings for i in s.instances[:3]]
        out.append({"rule": m.rule, "tags": m.tags, "meta": m.meta, "evidence": ev})
    return {"file": path, "matches": out}

def main(root):
    paths = [os.path.join(dp, f) for dp, _, fs in os.walk(root) for f in fs]
    res = []
    with ProcessPoolExecutor(max_workers=min(8, os.cpu_count() or 4),
                             initializer=limit_mem) as ex:
        for fu in as_completed([ex.submit(scan, p) for p in paths]):
            res.append(fu.result())
    json.dump(res, open("reports/scan.json", "w"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/data/local/tmp/samples")
```

Termux 上两点：`resource.setrlimit` 在 proot 内可能受限，失败就删掉 `initializer`；`max_workers` 别超过 4，手机内存顶不住。

## 9. 与沙箱 / UnpacMe 的联动

| 环节 | 做什么 | 拿回什么 |
|---|---|---|
| 静态前置 | 全套 YARA + `pe imphash` + 字符串熵 | 候选家族、加壳判断、是否需脱壳 |
| 脱壳服务 | UnpacMe / CAPE 自动 unpack | 去壳 PE 或内存 dump，落 `cases/<sha>/unpacked/` |
| 动态沙箱 | CAPE / 自建 Cuckoo 跑网络行为 | C2、URI 路径、UA、证书、落地文件 |
| 回灌 | 把 dump 与落地文件重跑**同一套**规则 | 内存规则（6.2）只在 dump 上有效，必须在这步跑 |
| 反哺 | 沙箱里看到的 UA、URI 变体补进 `strings` | 提升下一批分诊速度 |

纪律：沙箱报告里的家族名只作参考，判定必须以本地规则的字节级证据为准。两者冲突时报告里写两个并注明来源。

## 10. 「分诊→家族→配置→IOC→报告」流水线

```
cases/
├── _inbox/                    # 原始样本，只读
├── <sha256>/
│   ├── meta.json              # 大小/类型/来源/首见时间/哈希
│   ├── unpacked/              # 脱壳产物与内存 dump
│   ├── cfg/                   # 解出的配置（JSON）
│   └── report.md              # 单样本报告
rules/{families,generic}/      # 家族规则与加壳/语言规则
build/all.yarc                 # yarac 产物
reports/                       # 批次级扫描结果与统计
```

```python
def pipeline(path):
    meta = identify(path)                       # file / magics / ssdeep / imphash
    hits = yara_scan(path)                      # 静态规则
    if any(h.meta.get("severity") == "info" and "pack" in h.rule.lower() for h in hits):
        hits += yara_scan(unpack(path))         # 内存规则只在这一步才有效
    fam = decide_family(hits)
    cfg = extract_config(fam, path)             # 家族专用配置解析器
    return write_report(meta, hits, fam, cfg, harvest_iocs(cfg, hits))

def decide_family(hits):
    strong = [h for h in hits if h.meta.get("confidence") == "high"]
    if len(strong) == 1:
        return strong[0].rule                   # 只有单条 high 才允许独占家族名
    if len(strong) > 1:
        return "conflict:" + "+".join(h.rule for h in strong)   # 交人工裁决
    return "unclassified"
```

`conflict:` 前缀是刻意的：多条 high 规则同时命中说明规则集内部有重叠，必须回头修规则，而不是在报告里挑一个好看的名字。

## 11. 判据

| 检查项 | 通过标准 |
|---|---|
| 可解释 | 每条命中能给出文件偏移、命中字节、以及该字节在样本中的语义 |
| 可复现 | 同一份 `build/all.yarc` 与同一样本，两次扫描结果一致 |
| 可区分 | 同家族 ≥ 80%，他家族 ≤ 5%，良性为 0 |
| 非通用特征 | 至少一条串不是编译器样板、不是通用 API 名、不是纯结构特征 |
| 结论分级 | `confidence=low` 的命中不进报告结论，只在附录列线索 |
| 规则可维护 | 每条规则有 `meta.hash` 指向回归样本，改规则能立刻验证 |

只要「可解释」不通过，无论命中多少条，该样本状态一律标记 `unclassified`，不允许写家族名。

## 12. 常见坑

1. **把 `strings` 输出直接当规则串**。里面有大量编译器样板（`RuntimeLibrary`、`GCC: (`），命中率极高但毫无判别力。
2. **在 APK 上直接扫 `classes.dex` 的串**。APK 是 ZIP，dex 被 deflate 压缩，YARA 看不到明文，必须先 `unzip -o` 或 `apktool d` 解出再扫。
3. **内存规则拿去扫磁盘文件**。6.2 的 `$cfg` 在磁盘 PE 上极少出现，扫文件会得到「零命中」的错误安全感。
4. **`pe` 模块在内存 dump 上误判**。dump 常从 `MZ` 起始但 PE 头被页边界截断，`pe.is_pe` 为 false；改用 `$pe` 串 + `uint32(uint32(0x3C))` 手工校验。
5. **`-w` 关警告等于关误报**。`-w` 只关「规则可能过慢/过通用」的提示，不改变匹配行为。误报靠白名单与语料回归压。
6. **`yarac` 编译后忘记重编**。改了 `.yar` 却在扫旧 `.yarc`，出现「规则明明改了没生效」的经典事故；把 `yarac` 写进扫描脚本第一步。
7. **`filesize` 写在 `condition` 末尾**。引擎无法提前剪枝，大文件仍然全量建索引。门控必须第一个。
8. **`global` 规则滥用**。一条 `global` 不成立会让整批规则静默失效，且 `yara` 不报错，排查极耗时。
9. **同一家族多条规则互相重叠**。报告出现「既是 A 又是 B」，读者直接失去信任；用 `decide_family` 的 `conflict:` 机制强制暴露。
