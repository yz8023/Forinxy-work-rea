# 07 授权与破解（Licensing Crack & Keygen）

用途：把「软件要授权」拆成可验证的校验点，选出「改二进制 / 改内存 / 改授权服务」里成本最低的一路落地，并在算法可逆时推导 keygen。

## 0. 作业线与环境

| 线 | 平台 | 目标 | 工具 |
|---|---|---|---|
| A 线 | 远端 x86_64 Windows 快照 | PE 授权校验、DLL 授权、在线激活 | x64dbg、Ghidra headless、Procmon、Cheat Engine、`python + z3` |
| B 线 | 本地 Android ARM64 + Termux | APK/so 内的授权判断、Unity 游戏内购校验 | jadx、apktool、Frida、`gdb-multiarch` |

统一目录：`workspace/re/samples/<sha8>/`，A 线通过 `ssh analyst@10.0.0.21` 在同名路径操作。开工先固定哈希与版本，记录表从第一分钟开始填（见第 7 节）。

```bash
S=$(sha256sum ~/samples/app.exe | cut -c1-8); mkdir -p workspace/re/samples/$S && cd workspace/re/samples/$S
sha256sum ~/samples/app.exe > hash.txt; file ~/samples/app.exe; diec ~/samples/app.exe
```

## 1. 授权模型分类

| 模型 | 判定依据（静态特征） | 校验时机 | 典型破解入口 |
|---|---|---|---|
| 序列号（离线算法） | 有输入框 + `GetWindowTextA` + 循环逐字符比较 + 常量表 | 点「注册」时 | 校验函数返回值、比较循环 |
| 离线激活码（签名式） | 内嵌 RSA/ECC 公钥、`CryptVerifySignature`、Base64 解码 | 启动 + 注册 | 签名校验结果、公钥替换 |
| 试用期 | 注册表/文件写首次运行时间、`GetSystemTimeAsFileTime` 差值 | 每次启动 | 时间点、`daysLeft` 变量 |
| 在线校验 | `WinHttpSendRequest`/`socket` 到授权域、JSON 里有 `status`/`expire` | 启动 + 定时心跳 | 本地响应伪造、返回体分支 |
| 硬件指纹绑定 | `GetVolumeInformation`、`WMI Win32_BaseBoard`、`MachineGuid`、MAC | 启动 | 指纹函数、比对处 |
| DLL 授权（加密狗/许可 DLL） | 独立 `lic.dll` 导出 `CheckLicense`，主程序 `LoadLibrary` | 启动/功能点 | DLL 代理、导出函数直接 `return 1` |
| 功能级授权（feature flag） | 单函数内 `if (licenseType >= 2)` 分支 | 用功能时 | 分支阈值、枚举值 |
| 订阅/账号体系 | JWT、`refresh_token`、服务端下发权限位 | 每次请求 | 客户端权限位篡改只影响展示，需服务端验证 |

判据：模型判定靠「校验发生的时间点 + 输入物形态」两条即可定：输入框收字符串再本地算 → 序列号；启动即发网络包且返回体含权限位 → 在线校验；存在独立许可 DLL/服务 → DLL 授权。

## 2. 定位校验点五法

### 2.1 字符串搜索（最快，先做）

```bash
# 双语字符串一起搜，很多程序用中文提示
rabin2 -zz workspace/re/samples/$S/app.exe | grep -Ei "注册|激活|授权|invalid|licen|serial|expire|trial" 
strings -el workspace/re/samples/$S/app.exe | grep -Ei "licen|serial|trial"   # UTF-16LE
```

判据：命中「请输入注册码」「Registration failed」这类**紧邻错误提示**的串，它上方的比较就是校验点；只命中版权声明不算。

### 2.2 WinAPI 交叉引用（最稳）

```text
// Ghidra：先在 Symbol Tree 找 MessageBoxA/W，再用 Reference 找调用者
// 或 headless 批量导交叉引用
analyzeHeadless.bat C:\gh proj -import C:\work\ab12cd34\app.exe -postScript XrefsTo.java MessageBoxA
```

```bash
# 先用导入表定位可 hook 的 API（Termux 本地即可，A 线同命令换路径）
rabin2 -i /work/ab12cd34/app.exe | grep -Ei "MessageBox|RegQuery|RegOpen|GetVolume|CreateFile"
```

判据：`MessageBoxA` 的 `lpText` 来自一个局部变量，且该变量在两条分支上分别被赋「成功」「失败」串——这条分支就是校验结果。

### 2.3 消息框断点回溯

```text
;; x64dbg 脚本：断提示框，再从返回地址往上找判定
bpx MessageBoxA
run
;; 命中后看栈：Caller 返回地址 < addr
;; 在该返回地址上一条指令往上找 test/cmp，即校验结果
```

判据：从 `MessageBoxA` 返回地址向上 32 字节内出现 `test eax,eax` / `cmp byte ptr [rbp-X],0` 后接 `je/jne`，即定位成功；向上找不到就换「字符串断点」：`bpx` 在提示串所在函数的入口。

### 2.4 内存值搜索（试用期与状态位）

```text
Cheat Engine（远端机）：先扫已知值（如 30，4 Bytes）-> 重启再扫锁定项 ->
右键 Find out what writes to this address -> 拿到递减指令即试用计数
```

判据：找到「递减写入」的那条指令即试用计数；若写入来自 `GetSystemTimeAsFileTime` 差值计算，则是「按时间戳算」模型，改初始时间点比改计数更省事。

### 2.5 调用图从入口向下找判定分支

```text
// 入口 -> 主窗口初始化 -> 注册检查 -> 分支结构；用 Ghidra 的 Call Graph 或 x64dbg 的 trace
TraceIntoConditional        // 记录所有条件跳转及其命中/未命中
```

判据：trace 里出现「同一函数被调用两次，一次走成功分支一次走失败分支」，说明分支由外部输入决定，锁定该函数即锁定校验逻辑。

## 3. 打补丁策略与取舍

### 3.1 六种手法

| 手法 | 具体做法 | 适用 | 副作用 |
|---|---|---|---|
| 条件跳转反转 | `je` ↔ `jne`，`jz` ↔ `jnz` | 单点布尔校验 | 版本升级即失效，需重定位 |
| NOP 填充 | 把 `call Check` 整段填 `90` | 校验可完全跳过 | 后续依赖返回值处读到脏值会崩 |
| 函数头 `ret` + 返回值 | 函数首字节改 `B8 01 00 00 00 C3`（`mov eax,1; ret`），ARM64 改 `mov w0,#1; ret` | 独立校验函数（DLL 导出最常见） | 函数有副作用（写注册表）时副作用丢失 |
| 导入表 hook | 改 IAT 指向自写桩函数 | 校验走系统 API（`RegQueryValue`） | 需可写节 + 重定向 |
| DLL 代理/劫持 | 复制原 DLL 为 `xxx_orig.dll`，自写 `xxx.dll` 转发导出并拦 `CheckLicense` | 授权逻辑在独立 DLL | 依赖导出表完整，漏导出即崩 |
| 资源/配置改法 | 改 `.config`/`.ini`/内嵌 JSON 里的 `trial=true`、`maxDays=30` | 校验参数外置 | 只对「参数化」试用有效 |

### 3.2 具体命令

```text
// ① 反转跳转（x64dbg 命令行，地址来自断点命中处）
asm 0x00402C1A, "jne 0x00402C30"

// ② 整段 NOP（把 5 字节 call 变 5 个 90）
fill 0x00402C10, 90, 5

// ③ 函数头强制返回 1（x86）
//    先看函数首字节，再覆盖为 mov eax,1 ; ret
asm 0x00403F00, "mov eax, 1"
asm 0x00403F05, "ret"

// ④ ARM64 版（libnative.so 内 CheckLicense）
//    mov w0, #1 ; ret  =>  20 00 80 52 C0 03 5F D6
```

```bash
# ⑤ DLL 代理：先列全部导出（漏一个就启动报"找不到入口点"），再逐个写 .def 转发
objdump -p /work/ab12cd34/lic.dll | sed -n '/Export Address Table/,/^$/p'
```

```c
// ⑥ DLL 代理桩（lic.cpp，最小可编译版本）
#include <windows.h>
#pragma comment(linker, "/export:CheckLicense=lic_orig.CheckLicense")
extern "C" __declspec(dllexport) int __cdecl CheckLicense(const char* key) {
    return 1;                      // 原函数未调用，直接放行
}
```

判据（补丁生效）：改后重启程序，注册状态显示为已授权，且**功能实际可用**（导出/保存/打印等受限功能真的能跑），只看标题栏文字算未生效。

### 3.3 改二进制 / 改内存 / 改授权服务器 取舍

| 维度 | 改二进制 | 改内存（运行时） | 改授权服务器 |
|---|---|---|---|
| 落地成本 | 低（定位到即可） | 中（要注入/调试器常驻） | 高（要起服务、改 hosts、过 TLS） |
| 可复用性 | 每次升级重做 | 换版本通常仍可用（按特征扫） | 复用性最好，版本无关 |
| 稳定性 | 高 | 中（时序敏感，易崩） | 高 |
| 校验强度对抗 | 只过本地校验；有文件完整性/签名校验时暴露 | 过内存校验；过不了「自我校验文件」 | 连服务端签名/证书校验一起过 |
| 适用场景 | 单机离线授权、试用期 | 反调试强、需动态观察的样本 | 在线激活、订阅制、心跳校验 |
| 典型失败点 | 升级后偏移全变 | 附加进程被检测 | 证书 pinning、双向 TLS |

选择顺序：先判「校验是否完全本地」——是则改二进制；本地校验带完整性自检则改内存（每次启动注入）；校验在服务端则只能改授权服务器（见第 5 节）。三者混用时以「最小改动点」为准，能改一处配置解决就不打补丁。

## 4. keygen 推导

### 4.1 从算法到约束

顺序永远是：**先看清校验的数学结构，再决定用穷举、解方程还是直接逆函数**。

| 结构 | 识别特征 | 求解方式 |
|---|---|---|
| 逐位比较（无耦合） | 循环里 `cmp al, [table+i]` | 直接读 table |
| 校验和（sum/CRC16/CRC32） | 末尾算一个值再比 | 反解 CRC（下面给代码） |
| 模运算 | `idiv`/`div` 后取余 | 同余方程，取逆元 |
| 线性变换（异或常量、加法偏移） | `xor`/`add` 逐字节 | 直接逆运算 |
| 多变量耦合（名字 + 序列号） | 名字每位参与运算 | z3 建模 |

```python
# CRC16 逆推：CRC 对 GF(2) 是线性的，给定目标值可解线性方程组；先用"补末字节"验证模型
def crc16(data, poly=0x1021, init=0xFFFF):
    crc = init
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ poly) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc

def crc16_fix_last(payload: bytes, target: int, poly=0x1021, init=0xFFFF):
    for b in range(256):                       # 末字节可解时，一题一解
        if crc16(payload + bytes([b]), poly, init) == target:
            return payload + bytes([b])
    return None

print(crc16_fix_last(b"ETA-2026-", 0x1D0F))
```

```python
# z3 模板：名字 -> 序列号（耦合型）
from z3 import *
name = "Alice"
s = Solver()
sn = [BitVec(f's{i}', 8) for i in range(16)]          # 16 位序列号
charset = b"0123456789ABCDEFGHJKLMNPQRSTUVWXYZ"
for c in sn:
    s.add(Or([c == ch for ch in charset]))            # 限定字符集
nsum = Sum([ZeroExt(16, sn[i]) for i in range(16)])
s.add(nsum % 97 == 42)                                # 校验位约束（按样本实际式子改）
s.add(sn[0] == ord('A'), sn[1] == ord('L'))           # 前缀固定
if s.check() == sat:
    m = s.model()
    print("".join(chr(m[c].as_long()) for c in sn))
```

```python
# 校验位逆推：末位是前 N 位的加权和 mod 36
def gen(prefix: str) -> str:
    w = [2, 3, 5, 7, 11, 13, 17, 19]
    s = sum(ord(c) * w[i % len(w)] for i, c in enumerate(prefix))
    return prefix + "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"[s % 36]

print(gen("ETA-2026"))
```

判据（keygen 正确）：生成的号在**原版未修改程序**上通过校验，且连续生成 50 个全部通过（排除巧合命中单个分支）；再者换一台干净机器（无注册表残留）同样通过。

### 4.2 字符集与格式对齐

反编译里先确认三件事，否则 keygen 生成的串永远差一位：大小写是否被 `toupper` 归一化（比较循环前出现 `call toupper` 即大小写无关）；分隔符 `-` 是否参与运算（多数实现先剔除）；长度是「精确等于」还是「大于等于」（`cmp eax,10` + `jne 失败` 即精确 10 位）。

## 5. 在线校验绕过

### 5.1 本地回环授权服务

```bash
# 1) 抓真实请求（远端机 Frida hook WinHttp / 本机 tcpdump）
ssh analyst@10.0.0.21 'frida -l winhttp_log.js -f C:\work\ab12cd34\app.exe'
# 2) 照响应字段起本地服务，字段少一个就会被判非法
cat > /work/ab12cd34/lic_server.py <<'PY'
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get('Content-Length', 0)))
        b = json.dumps({"status":"ok","expire":"2099-12-31","features":["pro","export"]}).encode()
        self.send_response(200); self.send_header('Content-Type','application/json')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
HTTPServer(('0.0.0.0', 8443), H).serve_forever()
PY
python /work/ab12cd34/lic_server.py &
# 3) hosts 重定向（授权域 → 本机）
echo "127.0.0.1 lic.vendor.example" >> /c/Windows/System32/drivers/etc/hosts
```

判据：程序日志/网络抓包显示请求打到 `127.0.0.1`，且界面进入 Pro 状态、功能可用；只把 hosts 改掉但程序仍报网络错误，说明它走的是 IP 直连或证书校验（见 5.2）。

### 5.2 证书 pinning 绕过（客户端侧）

```js
// 三个层次：Java 层（Android）、OkHttp、原生 OpenSSL
Java.perform(function () {
  try {
    var X509TrustManager = Java.use('javax.net.ssl.X509TrustManager');
    var TM = Java.registerClass({
      name: 'eta.TrustAll', implements: [X509TrustManager],
      methods: {
        checkClientTrusted: function () {},
        checkServerTrusted: function () {},
        getAcceptedIssuers: function () { return []; }
      }
    });
    var SSLContext = Java.use('javax.net.ssl.SSLContext');
    SSLContext.init.overload('[Ljavax.net.ssl.KeyManager;', '[Ljavax.net.ssl.TrustManager;', 'java.security.SecureRandom')
      .implementation = function (km, tm, sr) { this.init(km, [TM.$new()], sr); };
  } catch (e) { console.log('java layer skipped: ' + e); }

  try {
    var Pinner = Java.use('okhttp3.CertificatePinner');
    Pinner.check.overload('java.lang.String', 'java.util.List').implementation = function () { return; };
  } catch (e) { console.log('okhttp3 not present'); }
});

// 原生层：拦 SSL_CTX_set_verify 把模式改成 SSL_VERIFY_NONE
var setv = Module.findExportByName(null, 'SSL_CTX_set_verify');
if (setv) Interceptor.attach(setv, { onEnter(args) { args[1] = ptr(0); } });
```

判据：抓包能看到明文 JSON（HTTP/2 帧解出 `status`），且程序不报 `SSL handshake failed`；两者只满足其一说明 pinning 在别的实现里（BoringSSL 内联或自研校验），继续在 `SSL_get_verify_result` 上打点。

### 5.3 时间回拨检测

| 检测方式 | 特征 | 绕过 |
|---|---|---|
| 本地时间与文件时间比对 | 读自身 exe 的 `LastWriteTime` 与系统时间比 | 改 exe 时间戳到未来 |
| 单调计数 + 上次运行时间 | 注册表存 `lastRun`，本次 < 上次判回拨 | 每次改注册表值成「当前 - 1 天」 |
| 网络时间（NTP/HTTP Date） | `WinHttp` 收 `Date` 头后比对 | 本地服务返回固定 `Date` |
| 试用文件写入次数 | 文件里带计数器与 HMAC | 备份初版文件回滚（HMAC 一致） |

```text
// x64dbg 定位时间比对：断在 GetSystemTimeAsFileTime，看返回值被减去了什么
bpx GetSystemTimeAsFileTime
```

## 6. 三道实战

### 6.1 实战一：序号型 crackme（16 位大写字母数字）

目标：输入 16 位序列号，程序校验前 4 位固定 `ETA-`，后 12 位每 4 位一组，各组和相等，末组为前两组之差的绝对值。

1. **字符串定位**：`strings -a crackme1.exe | grep -i "invalid"` → 得到提示串地址 `0x00404010`。
2. **交叉引用**：在 Ghidra 里对该地址 `References → Show References to`，得校验函数 `FUN_004017A0`。
3. **读算法**：反编译见 `strncmp(input, "ETA-", 4)`、三组 `sum` 比较、`abs(a-b)` 比较。
4. **约束求解**：

```python
from itertools import product
import string
chars = string.ascii_uppercase + string.digits
def group_by_sum(want):                    # 找出所有 2 字符组合，其 ASCII 和等于 want
    return next("".join(c) for c in product(chars, repeat=2) if sum(map(ord, c)) == want)
def gen():
    for a in product(chars, repeat=2):
        for b in product(chars, repeat=2):
            g1, g2 = "".join(a), "".join(b)
            s1, s2 = sum(map(ord, g1)), sum(map(ord, g2))
            try:
                g3, g4 = group_by_sum(s1), group_by_sum(abs(s1 - s2))
            except StopIteration:
                continue
            return f"ETA-{g1}-{g2}-{g3}-{g4}"
print(gen())
```

5. **验证**：原版程序输入该号，出现 `Registered`；再用 3 个不同首组重复生成，全部通过。

判据：keygen 输出在原版通过，且 patch 未参与；若只有自己补丁后的版本通过，说明约束抄错。

### 6.2 实战二：基于名字的 keyfile

目标：`user.key` 内含 `Name: Alice` 与 32 位 hex 摘要，程序按名字算 `sha1(name + salt)` 比对。

1. **找 keyfile 路径**：Procmon 过滤 `Path contains .key`，得 `C:\ProgramData\App\user.key`。
2. **读解析逻辑**：在 `CreateFileA` 返回后断，回溯到解析函数，识别 `Name:` 前缀与 `\r\n` 分割。
3. **找 salt**：`strings -a app.exe | grep -E "^[A-Za-z0-9]{8,32}$"`，逐个试；确认 salt 来自只读数据段 `0x00409000`。
4. **生成 keyfile**：

```python
import hashlib, pathlib
name, salt = "Alice", b"S4lt_2026"
digest = hashlib.sha1(name.encode() + salt).hexdigest()
pathlib.Path("/work/ab12cd34/user.key").write_bytes(f"Name: {name}\r\nKey: {digest}\r\n".encode())
print(digest)
```

5. **验证**：把 keyfile 放进目标路径，启动后显示授权用户 `Alice` 且功能解锁；把文件里的名字改一个字符应立刻失效（证明校验真的在读文件，而非缓存）。

判据：改名字即失效、改回即恢复，双向验证通过。

### 6.3 实战三：带 CRC 的注册码

目标：注册码 = 8 位 Base32 数据 + 4 位 CRC32 十进制，程序解码后比对 CRC。

1. **定位 CRC 常量**：搜索 `0xEDB88320` 或表；反编译见 `for` 循环 8 次右移 + 异或。
2. **确认截断方式**：`crc & 0xFFFF` 还是 `crc % 10000`（看 `and` 掩码或 `div`）。
3. **写生成器**（承接 4.1 的 `crc16` 思路，换 CRC32）：

```python
import binascii, base64
def make(prefix: bytes = b"ETA2026"):
    body = base64.b32encode(prefix).decode()[:8]
    c = binascii.crc32(body.encode()) & 0xFFFFFFFF
    tail = str(c % 10000).zfill(4)
    return f"{body}-{tail}"
for p in (b"ETA2026", b"GOOD001", b"TEST999"):
    print(make(p))
```

判据：三个码在原版全部通过、第 9 位改错即被拒；批量 20 个通过率 100%，非法码拒绝率 100%。

## 7. 破解记录表字段

每完成一个校验点就追加一行，字段固定：

| 字段 | 说明 | 示例 |
|---|---|---|
| id | 递增编号 | `C-003` |
| 样本 SHA256 | 全量哈希 | `3f9a...c1` |
| 版本 | 文件版本/内部版本 | `4.2.1 (build 4412)` |
| 校验点地址 | RVA 或 VA + 模块 | `app.exe+0x2C1A` |
| 校验函数 | 函数名或 `sub_xxx` | `sub_402B00` |
| 模型 | 序列号/试用/在线/DLL | `序列号` |
| 观测证据 | 断点日志、截图路径 | `bp MessageBoxA @0x402C3A` |
| 补丁内容 | 原字节 → 新字节 | `74 12 → EB 12` |
| 落地方式 | 二进制/内存/服务 | `二进制` |
| 验证结果 | 通过/失败 + 证据 | `注册成功 + 导出功能可用` |
| 复现步骤 | 3 行内可重放 | `隐藏→启动→F9→asm patch` |
| 失效风险 | 升级/自检触发条件 | `升级后偏移变动；有启动自检` |

## 8. 判据与常见坑

**判据汇总**

校验点：断点命中处上方 32 字节内出现 `cmp/test` + 条件跳转，且两个分支对应「成功/失败」串。补丁：功能真的可用（非仅文字变化），且干净环境重放三次一致。keygen：在原版（未打补丁）上通过且批量全过。在线校验：抓包确认请求落到自建服务，且服务端返回被程序接受。

**常见坑**

- 只反转界面按钮的可见性，实际功能调用仍检授权，点导出就崩；必须验证功能路径。
- 有的程序把校验放在 `WinMain` 之前的 TLS 回调里，断在 `WinMain` 已经太晚；先在 `mainCRTStartup` 下断。
- 反调试与校验耦合：破解后程序校验「代码段是否被改」，需同时 patch 自检（见 06 文件的完整性自检项）。
- 在线校验把结果缓存在本地，改了缓存仍被心跳覆盖；必须同时处理心跳周期（把心跳响应也伪造）。
- 改完二进制忘了修 PE 校验和，某些加载器直接拒绝；`pefile` 里 `generate_checksum()` 补上。
- 记录表不写「原字节」，回溯时改错位置无从恢复；每次 `patchesave` 并留备份副本。
