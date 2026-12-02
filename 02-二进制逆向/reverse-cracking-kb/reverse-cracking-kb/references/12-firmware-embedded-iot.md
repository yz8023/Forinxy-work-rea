# 12 固件与嵌入式 / IoT 逆向

用途：从「一块板子 + 一个更新包」走到「文件系统里的可验证弱点」——固件怎么拿、怎么解、怎么认架构与基址、怎么绕签名、硬件口怎么接。

## 0. 输入与前置

| 项 | 要拿到什么 | 缺了怎么补 |
|---|---|---|
| 固件本体 | `.bin` / `.img` / OTA 包 / 从 Flash 读出的 dump | 依次尝试：厂商下载站 → OTA 抓包 → SPI 直读 |
| 设备身份 | 型号、SoC、Flash 型号、有无串口丝印 | 拆机看丝印；`dmesg` 里找 `mtd` 分区表 |
| 工具链 | binwalk、squashfs-tools、ubi_reader、jefferson、Ghidra | Termux：`pkg install binwalk squashfs-tools file binutils`；UBI 用 `pip install ubi_reader` |
| 硬件 | USB-TTL 串口、CH341A 编程器、杜邦线、万用表 | 只有软件时先做静态解包，硬件留到卡住再上 |

分工原则：静态解包（binwalk/unsquashfs/Ghidra）在 Android 本地直接做；SPI 读取、JTAG、逻辑分析仪这类需要 USB 直通与外设的，交 x86 Linux 主机或树莓派，Termux 的 `termux-usb` 对 CH341A 支持不稳，不作为主路径。

判据：本文件所有工作只有一个终点——在解包出的文件系统或二进制里定位到**可验证的弱点**（能拿到 hash 并破解、能拿到私钥并完成握手、能找到命令注入点并能触发）。只有「看起来旧」「版本号低」不算。

## 1. 固件获取

### 1.1 三条路径的取舍

| 路径 | 成本 | 拿到什么 | 风险点 |
|---|---|---|---|
| 厂商下载站 / 支持页 | 低 | 完整升级包，通常含签名 | 只给最新版，历史漏洞版本已下架 |
| OTA 抓包 | 中 | 设备实际会装的包，含完整 URL 与校验逻辑 | TLS pinning、分片下载、需要中间人证书 |
| SPI Flash 直读 | 高 | 含 bootloader、环境变量、出厂分区、已改配置 | 夹子接触不良导致读出坏块，写回前必须双读比对 |

优先顺序：下载站 → OTA → SPI。SPI 直读是唯一能拿到「设备真实状态」的手段（含被 OTA 覆盖掉的分区、厂商调试配置），但它最慢也最容易把设备搞成砖，放在最后。

### 1.2 OTA 抓包

```bash
# Android 侧做网关：手机开热点，设备连热点，tcpdump 抓 80/443
tcpdump -i any -s 0 -w /data/local/tmp/ota.pcap 'tcp port 80 or tcp port 443'

# 分析：提取所有 URL 与 Host
tshark -r ota.pcap -Y 'http.request' -T fields -e http.host -e http.request.uri | sort -u
# 有 SNI 但无明文：先看证书 CN，再决定是否做中间人
tshark -r ota.pcap -Y 'tls.handshake.extensions_server_name' -T fields -e tls.handshake.extensions_server_name | sort -u

# 中间人（设备不校验时最省事）
mitmproxy --mode transparent --showhost -p 8080
```

设备校验证书时按顺序试：把代理 CA 装进设备信任库（有 root）；用 Frida 在 `TrustManager`/`SSLContext` 层绕过；直接改固件里的 CA bundle（如果解包可行）。抓到 OTA 清单 JSON 后重点看三件事：包 URL、`md5/sha256` 字段、`version` 比较逻辑——**校验逻辑往往比包本身更有价值**。

### 1.3 SPI Flash 直读（CH341A）

```bash
# 1) 识别芯片：读 JEDEC ID，确认容量与型号
flashrom -p ch341a_spi

# 2) 连续读两次，必须完全一致才可信
flashrom -p ch341a_spi -r dump_a.bin
flashrom -p ch341a_spi -r dump_b.bin
sha256sum dump_a.bin dump_b.bin

# 3) 不一致就降速重读（CH341A 默认速率对 3.3V 老芯片偏高）
flashrom -p ch341a_spi -c "W25Q64.V" -r dump_c.bin

# 4) 只读不写时，用 -V 看时序日志判断接触问题
flashrom -p ch341a_spi -r dump_v.bin -V 2>&1 | tail -40
```

读之前必须做的三件事：断电（不要带电夹）、确认电压是 3.3V 而非 1.8V（1.8V 芯片直上 3.3V 会烧）、夹子夹紧后先只读不写。写回只在「改固件验证」时做，且写回前 `diff` 确认只有目标字节不同。

### 1.4 UART / JTAG / SWD 接入与引脚识别

| 接口 | 最少引脚 | 识别方法 | 典型用途 |
|---|---|---|---|
| UART | GND + TX + RX（3 线） | 万用表找 GND（与屏蔽壳/大电容负极通）；上电瞬间 TX 有 3.3V 跳变；波特率试 115200/57600/38400 | 拿 shell、看 bootlog、进 u-boot |
| JTAG | TCK/TMS/TDI/TDO + GND（+TRST） | JTAGulator 自动扫；或用 `openocd` 试探 | 读/写 Flash、改内存、断点调试 |
| SWD | SWDIO + SWCLK + GND（+nRESET） | 常见于 Cortex-M（nRF52、STM32）；丝印常标 `SWD`/`SWCLK` | 读受保护 Flash、绕 APPROTECT |
| eMMC/SPI 测试点 | CLK/CMD/DAT0 | 板上有 4~6 个一排的测试点 | 大容量存储读取 |

```bash
# UART 串口登录（3.3V TTL，绝不要接 5V）
picocom -b 115200 /dev/ttyUSB0
# 无 picocom 时
stty -F /dev/ttyUSB0 115200 raw -echo && cat /dev/ttyUSB0
# 上电瞬间抓 bootlog 并存档
timeout 20 cat /dev/ttyUSB0 | tee bootlog.txt

# 波特率自动探测（常见候选循环）
for b in 115200 57600 38400 9600 230400; do
  echo "== $b"; stty -F /dev/ttyUSB0 $b raw -echo; timeout 3 cat /dev/ttyUSB0 | head -c 200; echo
done

# openocd：读 Flash 到文件（以 STM32 为例，接口按实际改）
openocd -f interface/ftdi/ft2232.cfg -f target/stm32f1x.cfg \
  -c "init; reset halt; dump_image flash.bin 0x08000000 0x10000; shutdown"
```

判据：UART 能进 shell 且提示符是 `#`（root）说明拿到最高权限入口；只能看到 bootlog 说明 TX 通但 RX 没接对或者登录被禁用，回头查 RX 焊盘。

## 2. 解包

| 文件系统 / 容器 | 识别特征 | 工具与命令 |
|---|---|---|
| SquashFS | 魔数 `hsqs`（LE）/ `sqsh`（BE） | `unsquashfs -d rootfs -f fw.squashfs`；老版本用 `sasquatch` |
| JFFS2 | 魔数 `0x1985`，节点结构 | `jefferson -d out jffs2.img`；`--page-size` 按 Flash 页大小调 |
| UBIFS / UBI | `UBI#` 魔数，含 LEB 卷 | `ubireader_extract_images fw.ubi` 再 `ubireader_extract_files -o out ubi.img` |
| cramfs | 魔数 `0x28cd3d45` | `binwalk -e` 自动调 `cramfsck`；或 `cramfsck -x out fw.cramfs` |
| initramfs / cpio | `070701` 或 gzip 后 cpio | `binwalk -e`；手工 `dd` 后 `cpio -idmv < initramfs.cpio` |
| uImage / FIT | `0x27051956` 头 | `binwalk -e`；`dumpimage -T flat_dt -l fw.itb` |
| TRX / 厂商私有 | 厂商魔数，常见在 0x0 | `binwalk fw.bin` 先看签名表，再 `dd` 切分 |

```bash
# 1) 先只看不切：拿到分区/文件系统偏移表
binwalk fw.bin

# 2) 熵视图，判断哪些段是压缩/加密（熵 ~1.0 的段无法直接解）
binwalk -E fw.bin        # 生成 PNG，看曲线

# 3) 递归解包，-M 深度递归，-e 自动提取
binwalk -eM --directory out fw.bin

# 4) 只按签名切割，不执行外部解压器（安全，先拿到碎片）
binwalk --dd='.*' -C fw.bin

# 5) 手工切分某段（示例：偏移 0x100000，长度 0x600000）
dd if=fw.bin of=part.bin bs=1 skip=$((0x100000)) count=$((0x600000)) status=progress
file part.bin

# 6) UBI 两步走
ubireader_extract_images fw.bin -o ubi_out
ubireader_extract_files -o rootfs ubi_out/*.ubi.img

# 7) 解完立刻做一次清单
find rootfs -type f | wc -l
find rootfs -type f -perm -4000 -o -type f -perm -2000 | head -30
```

## 3. 架构与加载基址识别

### 3.1 架构判定

```bash
file rootfs/bin/busybox
readelf -h rootfs/usr/sbin/httpd | head -20
# 批量统计架构分布，决定 Ghidra 只需开哪几个处理器
find rootfs -type f -exec file {} \; 2>/dev/null | grep -oE 'ARM|MIPS|Intel 80386|x86-64|Xtensa' | sort | uniq -c
```

| 现象 | 结论 | Ghidra 处理器选择 |
|---|---|---|
| `ELF 32-bit LSB, ARM, EABI5` | ARM32 小端（最常见） | `ARM:LE:32:v7` 或 `v8` |
| `ELF 64-bit LSB, ARM aarch64` | ARM64 | `AARCH64:LE:64:v8A` |
| `ELF 32-bit MSB, MIPS` | MIPS 大端（路由器常见） | `MIPS:BE:32:default` |
| `ELF 32-bit LSB, MIPS` | MIPS 小端 | `MIPS:LE:32:default` |
| `ELF 32-bit LSB, Xtensa` | ESP32 系 | 需社区 Xtensa 扩展；否则用 `xtensa-esp32-elf-objdump -d` |
| 无 ELF 头，纯二进制 | bootloader / 裸机 | `BinaryLoader` + 手工指定基址 |

### 3.2 裸二进制加载基址的四种推法

| 方法 | 做法 | 可靠性 |
|---|---|---|
| u-boot 环境变量 | 串口进 u-boot，`printenv` 看 `loadaddr` / `kernel_addr` | 高 |
| 头部字段 | uImage 头 `0x30` 处是 `ih_load`；FIT 有 `load` 属性 | 高 |
| 字符串交叉引用 | Ghidra 里从字面量反查 xref，看引用地址落在哪个区间 | 中 |
| MMIO 常量 | 出现 `0x40000000` / `0x3F000000` 类常量说明外设基址，减去偏移反推 RAM 基址 | 中 |

```bash
# Ghidra 无头加载裸固件并指定基址
analyzeHeadless /data/local/tmp/ghidra_proj fwproj \
  -import fw_stage2.bin \
  -processor "ARM:LE:32:v7" \
  -loader BinaryLoader -loader-baseAddr 0x80008000 \
  -scriptPath scripts -postScript FindCmdInjection.java
```

判据：加载后随机找 3 个字符串字面量，其 xref 解出来的指针值必须落在 `[base, base+size)` 内。若三个全落在区间外，基址错了，换一个重开，别在错误基址上做任何分析。

### 3.3 外设寄存器与 SVD

Ghidra 的 `SVD` 支持能把寄存器名映射到 MMIO 地址，读代码时可读性提升极大：

1. 从厂商 CMSIS 包或芯片手册拿到 `.svd` 文件。
2. Ghidra → `Window → SVD Register Viewer`（或 `Processor Manual`）。
3. 选择对应外设基址，导入 SVD。
4. 反编译结果里 `*(undefined4 *)0x40011004` 会显示成 `USART1->BRR` 之类。

没有 SVD 时，退一步做一张手工映射表存到 `notes/mmio.md`，至少把 UART、GPIO、Flash 控制器三个基址记下来——命令注入常出现在「读 UART/GPIO 值再拼命令」的代码里。

## 4. 文件系统分析

按价值排序的检查清单，逐项执行并记录「有/无 + 路径」：

| # | 目标 | 命令 | 命中含义 |
|---|---|---|---|
| 1 | 硬编码凭据 | `grep -rIn -E 'password|passwd|admin:|root:' rootfs/etc rootfs/usr/share 2>/dev/null \| head -50` | 出厂口令，可直接登录 |
| 2 | 密码哈希 | `cat rootfs/etc/shadow rootfs/etc/passwd` | 有 hash 就能离线破解，是实锤 |
| 3 | 私钥 | `find rootfs -type f \( -name '*.pem' -o -name '*.key' -o -name '*.crt' \) -exec ls -l {} \;` | TLS 私钥泄露 → 可解密流量 |
| 4 | 启动脚本 | `cat rootfs/etc/inittab rootfs/etc/init.d/* rootfs/etc/rc.local 2>/dev/null` | 找 `telnetd`、`dropbear`、`debug` 服务 |
| 5 | 调试后门 | `grep -rIn -E 'telnetd\|utelnetd\|dropbear\|gdbserver\|diag' rootfs/etc rootfs/etc/init.d` | 未鉴权调试口 |
| 6 | 硬编码密钥 | `grep -rIn -E 'AES_KEY\|secret\|0x[0-9a-f]{32}' rootfs/usr/lib 2>/dev/null \| head` | 固件/配置解密密钥 |
| 7 | 更新校验脚本 | `find rootfs -name '*update*' -o -name '*upgrade*' -o -name '*ota*'` | 看是否真的验签 |
| 8 | 证书信任库 | `ls rootfs/etc/ssl/certs rootfs/etc/ca-certificates` | 自签 CA 意味着可做中间人 |
| 9 | SUID 二进制 | `find rootfs -type f -perm -4000` | 提权面 |
| 10 | Web 根目录 | `grep -rIn 'DocumentRoot\|/www\|/web' rootfs/etc/*.conf` | 找 CGI，命令注入高发区 |

```bash
# 把「命令拼接」类危险调用一次性捞出来（静态，不下设备）
for f in $(find rootfs -type f -perm -u+x -size -2M); do
  strings -a "$f" | grep -qE 'system|popen|/bin/sh' && echo "== $f" && \
  strings -a "$f" | grep -E 'system|popen|/bin/sh|%s' | head -8
done

# 反编译层面找拼接：Ghidra 脚本里搜 system/popen 的调用参数是否为 sprintf 结果
```

## 5. 签名与加密绕过

### 5.1 四类常见弱点

| 弱点 | 表现 | 验证方式 |
|---|---|---|
| 对称密钥硬编码 | 二进制里出现 16/32 字节常量，紧跟 `EVP_aes_256_cbc` 之类调用 | 用该常量解固件头，能解出 `hsqs`/`UBI#` 即成功 |
| RSA 验签分支可 patch | 验签函数返回 0/1，调用处 `cmp`+`b.eq` | patch 成恒真后固件能装 |
| 校验只覆盖部分区域 | 头部有 CRC 但只覆盖前 N 字节 | 改后面的字节不触发拒绝 |
| 降级/回滚无保护 | 旧版本固件能直接刷入 | 装旧版成功即确认 |

### 5.2 ARM64 验签分支的定位与 patch

```bash
# 1) 定位：找错误提示串，反查 xref
strings -a -t x rootfs/usr/sbin/upgrade | grep -i -E 'signature|verify|invalid|checksum'

# 2) 反汇编定位比较指令
objdump -d rootfs/usr/sbin/upgrade | grep -B4 -A4 'bl.*verify'
```

三种常见模式与改法（ARM64 小端）：

| 原指令 | 字节 | 含义 | patch 为 | 字节 |
|---|---|---|---|---|
| `cmp w0, #0` | `1F 00 00 71` | 比较返回值 | `mov w0, #1` | `20 00 80 52` |
| `b.eq fail` | `xx xx xx 54` | 相等则跳失败 | `nop` | `1F 20 03 D5` |
| `cbnz w0, fail` | `xx xx xx 35` | 非零则跳失败 | `nop` | `1F 20 03 D5` |

ARM32 对应：`cmp r0, #0` = `00 00 50 E3`，`mov r0, #1` = `01 00 A0 E3`，`bx lr` = `1E FF 2F E1`。

```bash
# 3) patch（按文件偏移改，改完立刻记偏移到 notes/patches.md）
printf '\x20\x00\x80\x52' | dd of=upgrade bs=1 seek=$((0x1234)) conv=notrunc
# 4) 验证：反汇编确认，且跑一次 dry-run
objdump -d upgrade | sed -n '/1234:/,+2p'
```

### 5.3 安全启动链的弱点位置

信任链从 BootROM → SPL → u-boot → kernel → rootfs 逐级校验，弱点几乎总在「某一级忘了校验下一级」或「校验用的公钥可控」：

1. BootROM 通常不可改，放弃。
2. SPL/u-boot 如果接受任意 kernel 镜像 → 直接换 kernel 拿 shell。
3. u-boot 环境变量可写（`saveenv` 能落盘）→ 改 `bootargs` 加 `init=/bin/sh`。
4. kernel cmdline 未受保护 → 同上。
5. rootfs 校验如果只在 OTA 时做、启动时不验 → 直接改 rootfs。

判据：每一级都要给出「校验了什么、用什么密钥、失败后走哪条分支」。能在任意一级证明「校验可跳过且系统仍正常启动」，安全启动即被绕过。

## 6. 硬件侧攻击

### 6.1 UART 拿 shell 的典型路径

1. 接 GND+TX 看 bootlog，记下 u-boot 倒计时与按键（常见 `Hit any key to stop autoboot`）。
2. 上电瞬间连按，进 u-boot。
3. `printenv` / `setenv bootargs ... init=/bin/sh` / `boot`。
4. 进系统后 `mount -o remount,rw /` 固化修改（只在自有设备上做）。

### 6.2 JTAG / SWD 读写

```bash
# SWD 读受保护 Flash（nRF52 系需先解 APPROTECT，否则读到全 0 或报错）
openocd -f interface/cmsis-dap.cfg -f target/nrf52.cfg \
  -c "init; reset halt; flash read_bank 0 fw.bin 0 0x80000; shutdown"

# 通用：先探测，拿不到 IDCODE 就是接线/供电/保护三者之一
openocd -f interface/jlink.cfg -f target/stm32f4x.cfg -c "init; scan_chain; shutdown"
```

拿到全 `0xFF` 或全 `0x00` 时的排查顺序：供电是否共地 → SWDIO/SWCLK 是否接反 → 芯片是否处于读保护（此时需要 mass erase 或 glitch）。

### 6.3 Glitch（电压/时钟毛刺）简述

原理：在 BootROM 做读保护判断的那几个时钟周期内拉低电压，让比较指令取到错误值，从而跳过保护。工程要素：目标时刻（用串口输出的固定字符串做触发）、毛刺宽度（几十到几百纳秒）、重复次数（几百到几千次）。工具是 ChipWhisperer 这类。本技能只要求能说清「为什么能过」和「触发点怎么找」，不要求自制设备。

## 7. 典型漏洞与判据

| 漏洞类型 | 代码形态 | 触发方式 | 判据 |
|---|---|---|---|
| 命令注入 | `sprintf(buf, "ping -c1 %s", user); system(buf)` | HTTP 参数带 `;id` | 回显里有 `uid=` |
| 未鉴权调试接口 | `inittab` 起 `telnetd -l /bin/sh` | `telnet ip 23` | 直接拿 `#` 提示符 |
| OTA 无签名 | 升级接口只查 `md5` 或什么都不查 | 上传自造固件 | 设备接受并重启进新固件 |
| 默认口令 | `passwd` 里 `admin:$1$...` 对应公开默认值 | 登录页 | 登录成功进管理页 |
| 路径穿越 | `fopen("/www/" + user_path)` | `GET /../../etc/shadow` | 返回文件内容 |
| 私钥硬编码 | 固件内含 `server.key` | 提取后做 TLS 握手 | 握手成功即证明是同一私钥 |
| CGI 提权 | CGI 以 root 跑且调 `system` | 注入后 `id` | 返回 `uid=0` |

## 8. 公开研究作为方法参照

| 研究 | 用了什么手法 | 抽象出的通用步骤 |
|---|---|---|
| Game Boy（DMG） | 卡带槽即总线，通过 CPU 执行小段代码把 ROM 分 bank 读进 RAM 再经串口吐出 | 目标地址空间不可直接读时，用目标自己的 CPU 当代读器 |
| Game & Watch（STM32 系） | SOP8 夹子直读 SPI Flash，按 STM32 内存布局切出固件与资源 | 先读全片 dump，再按已知 SoC 的地址映射切分区 |
| AirTag（nRF52） | SWD 接出 + 处理 APPROTECT 读保护，提取固件与密钥材料 | 读保护不是终点，找保护判断的实现与触发条件 |
| iPhone Lightning JTAG | Lightning 接口的调试引脚复用（IDBUS/SWD），配合 BootROM 层漏洞 | 先做接口复用识别，再判断保护在哪一级（硬件不可改就往上一级找） |
| BitLocker | 不打硬件，打信任链：TPM 度量、恢复密钥、冷启动/DMA | 保护强度取决于信任链最弱一环，先画出完整信任链再找缺口 |

这五个案例的共同结构：**确定目标存储/保护位置 → 找到能访问它的最小接口 → 判断保护实现在哪一层 → 选择在可改的那一层动手**。固件逆向完全可以照这个结构走一遍。

## 9. 通用工作流

1. **建案**：`cases/<device_model>/`，记录型号、SoC、Flash 型号、固件来源与 sha256。
2. **拿固件**：下载站 → OTA → SPI，拿到即 `sha256sum` 存 `meta.txt`。
3. **看布局**：`binwalk fw.bin` + `binwalk -E`，把偏移表贴进 `notes/layout.md`。
4. **解包**：按第 2 节表格逐层解，解到文件系统为止；解不开的段记「疑似加密」并记熵值。
5. **认架构与基址**：`file`/`readelf` 统计，裸二进制按 3.2 四法推基址并验证。
6. **弱点扫描**：按第 4 节清单十项走一遍，每项写「有/无 + 路径」。
7. **验证**：对每个候选弱点走第 7 节判据列，能验证的升为 finding，不能验证的降为线索。
8. **写报告**：`report.md` 结构固定为 设备信息 / 固件来源 / 分区表 / 文件系统清单 / 弱点清单（含判据与证据）/ 修复建议。

## 10. 判据

| 层级 | 通过标准 |
|---|---|
| 解包成功 | 至少拿到一个可 `ls` 的根文件系统，且 `bin/busybox` 能 `file` 出架构 |
| 基址正确 | 3 个字符串 xref 解出的指针全部落在 `[base, base+size)` |
| 弱点可验证 | 弱点能落到第 7 节某一行的判据列，且有一条命令/一次交互能复现 |
| 证据完整 | 每个 finding 有：文件路径、偏移或行号、原始字节/配置片段、复现命令 |
| 不越界 | 只在自有设备或授权范围内做写操作；只读分析不写回 Flash |

核心判据再强调一次：**能否在解包文件系统里定位到可验证的弱点**。只有版本号旧、只有「可能有后门」的猜测，一律进附录不进结论。

## 11. 常见坑

1. **`binwalk -e` 递归爆内存**。手机上是 `binwalk -eM` 加 `--directory` 分目录，且先 `--dd` 只切不解。
2. **SquashFS 大小端搞反**。`unsquashfs` 报 `Can't find a valid squashfs superblock` 时先看魔数是 `hsqs` 还是 `sqsh`，大端要用 `-be` 或换 `sasquatch`。
3. **JFFS2 页大小不对**。解出来一堆乱码或 `jefferson` 报错，加 `--page-size=2048`/`4096` 重试。
4. **UBI 直接 `unsquashfs`**。UBI 不是文件系统，必须先 `ubireader_extract_images` 抽出卷镜像再 `ubireader_extract_files`。
5. **Ghidra 忘设基址**。`BinaryLoader` 默认基址 0，所有指针都飞到 0 附近，反编译全是 `undefined`。基址一定要显式给。
6. **SPI 只读一次就开工**。单次读取可能含坏块，必须双读比对 `sha256` 一致才可信。
7. **UART 不共地**。只接 TX/RX 不接 GND，看到的全是乱码，然后误判波特率不对，浪费半天。
8. **patch 后没重算校验**。改完二进制直接刷，bootloader 因 CRC 拒绝启动，误以为 patch 失败。改完先找头部 CRC 字段一起改。
9. **把 `strings` 里的 URL 当 C2**。固件里大量 URL 是升级地址、NTP、统计上报，必须看引用它的代码是否在「远程命令」路径上。
10. **忽视 `inittab` 与 `rc.local`**。绝大多数「未鉴权调试口」不是漏洞代码造成的，是启动脚本主动起的服务，先看启动脚本比反汇编快十倍。
11. **写回 Flash 前不备份**。一旦写坏，没有原始 dump 就只能拆焊。永远先留 `dump_a.bin` 的只读副本。
