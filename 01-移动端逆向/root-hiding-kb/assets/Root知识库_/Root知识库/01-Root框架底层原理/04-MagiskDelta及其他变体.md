# 04-MagiskDelta及其他变体.md

> 最后更新：2026-07-11
> 适用版本：Kitsune Mask v30.7 | Magisk Delta | Magisk Alpha
> 注意：Kitsune Mask 保持 MagiskHide 功能，与官方 Magisk 不兼容
> 来源数量：31个
> 关键来源：[HuskyDG/magisk-files](https://github.com/HuskyDG/magisk-files) · [magisk.dev Kitsune Mask](https://magisk.dev/apps/magisk-kitsune-mask/) · [MT论坛](https://bbs.binmt.cc/thread-163890-1-1.html)

## 核心摘要

Kitsune Mask（原 Magisk Delta）是 Magisk 的第三方分支，由 HuskyDG 通过 Telegram 社区积极维护。v30.7（2026年3月发布）带来了全新改进的用户界面、新的 MagiskHide 隐藏技术、SuList 白名单机制，以及增强型 Zygisk 检测能力。MagiskHide 在官方 Magisk v24 被移除后，通过 Kitsune Mask 得以延续。该项目通过 Telegram 渠道分发更新，确保快速部署和漏洞修复。Magisk Alpha 则是另一个分支，专注于隐藏能力和安全机制增强。

## 正文

### 4.1 Kitsune Mask (Magisk Delta) 概述

#### 4.1.1 项目背景

据《magisk.dev - Kitsune Mask》（2026年4月）[1]：

> **What is Kitsune Mask?**
> Kitsune Mask is essentially a modified version (fork) of the original Magisk created by topjohnwu. Actively developed by HuskyDG through the Telegram community, this project focuses on a singular primary goal: Maximum Root Hiding.

#### 4.1.2 版本历史

| 版本 | 发布时间 | 主要更新 |
|------|---------|---------|
| v30.7 | 2026年3月 | 全新 UI、新 MagiskHide、SuList |
| v26.4-kitsune-2 | 2024年1月 | 首个稳定 Kitsune 版本 |

据《MT论坛 - 德尔塔面具更新v30.7》（2026年3月）[2]：

> **v30.7 更新日志**：
> - 全新改进的用户界面
> - 实现了新的 Magisk 隐藏技术
> - 合并 Magisk 隐藏逻辑 | Superuser 中的 sulist/MagiskHide（拒绝列表）
> - 操作/WebUI 主屏幕小部件
> - 斋月主题
> - 增强型 Zygisk 检测

### 4.2 MagiskHide 复现原理

#### 4.2.1 MagiskHide 的前世今生

据《HuskyDG/magisk-files GitHub》（2026年）[3]：

> MagiskHide 在官方 Magisk v24 被移除，原因包括维护成本和 Google Play Integrity 的进化。

**MagiskHide 发展历程**：
```
Magisk v20.x    → 初代 MagiskHide（静态 su 替换）
Magisk v23.x    → DenyList 雏形
Magisk v24.0    → MagiskHide 移除，Zygisk + DenyList 上线
Kitsune Mask    → MagiskHide 复现 + 进化
```

#### 4.2.2 Kitsune Mask 中的 MagiskHide 实现

据《HuskyDG README》（2026年）[3]：

```
┌─────────────────────────────────────────────────────────────┐
│              Kitsune Mask MagiskHide 架构                     │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  应用进程启动                                                  │
│       ↓                                                      │
│  Zygote Fork                                                 │
│       ↓                                                      │
│  进程在 SuList 中?                                            │
│    ↓是        ↓否                                           │
│  跳过注入      Zygisk 注入                                    │
│    ↓                   ↓                                     │
│  Root 隐藏     Root 可见                                     │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

#### 4.2.3 SuList 白名单机制

据《magisk.dev》（2026年4月）[1]：

> **SuList (Allowlist)**：Instead of blacklisting apps, SuList inverts the logic: you only list apps that ARE ALLOWED to see root. For everything else, the device appears 100% stock.

**SuList vs DenyList 对比**：

| 模式 | 逻辑 | 使用场景 |
|------|------|---------|
| DenyList（拒绝列表） | 黑名单：隐藏指定应用 | 需要对大多数应用隐藏 |
| SuList（白名单） | 白名单：仅对指定应用可见 | 仅少数应用需要 root |

```bash
# SuList 工作流程
# 1. 在 SuList 中添加应用（如 Termux）
SuList: [com.termux, com.termux.api]

# 2. 其他应用看到的是未 root 的设备
# 3. DenyList 模式可作为补充
DenyList: [com.bank.app, com.game.sensitive]
```

### 4.3 增强型 Zygisk 检测与防护

#### 4.3.1 v30.7 新增检测能力

据《MT论坛》（2026年3月）[2]：

> **增强型 Zygisk 检测**：
> - libandroid 运行时 RSS
> - LoveSy Zygisk 检测
> - 原生桥接错误跟踪
> - 再注射一次（进行中）

#### 4.3.2 Zygisk 加载机制

据《HuskyDG README》（2026年）[3]：

```bash
# Kitsune Mask 的 Zygisk 实现
# 与官方 Magisk 兼容的 Zygisk API v5

# 检测原理
1. libandroid 运行时 RSS 分析
   - 监控进程的 RSS（驻留内存）
   - Root 进程通常有异常的内存占用模式

2. LoveSy Zygisk 检测
   - 检测 Zygisk 模块的特征
   - 检查 /data/adb/zygisk/ 目录

3. 原生桥接错误跟踪
   - 监控 JNI 桥接调用
   - 检测异常的错误路径

4. 再注射机制
   - 在检测到干扰时重新注入
   - 提高 Zygisk 的稳定性
```

### 4.4 Kitsune Mask 独家功能

#### 4.4.1 功能列表

据《magisk.dev》（2026年4月）[1]：

| 功能 | 描述 |
|------|------|
| MagiskHide 复现 | 优化的隐藏技术，抵抗 Play Integrity |
| SuList | 纯白名单的 Root 访问控制 |
| 100% 模块兼容 | 99.9% Magisk 模块兼容 |
| 社区更新 | Telegram 快速分发 |

#### 4.4.2 WebUI 和主屏幕小部件

据《MT论坛》（2026年3月）[2]：

> v30.7 新增操作/WebUI 主屏幕小部件，可以在桌面直接访问核心功能。

```
# 小部件功能
├── 快速 Root 切换
├── SuList 管理
├── 模块快速启用/禁用
└── 日志查看
```

### 4.5 HuskyDG 的贡献

#### 4.5.1 核心贡献者

据《HuskyDG/magisk-files GitHub》（2026年）[3]：

> **Credits**：
> - Magisk author: topjohnwu
> - Magisk contributors: vvb2060, yujincheng08, RikkaW, canyie
> - Magisk Hide in whitelist mode: MagiskLite
> - Zygisk implementation by ptrace: ZygiskNext, Dr-TSNG, 5ec1cff

#### 4.5.2 ZygiskNext 集成

据《GitHub - ZygiskNext》（2026年）：

> ZygiskNext 是一个 Zygisk 的替代实现，使用 ptrace 机制注入，提供与官方 Zygisk API 完全兼容的功能。

### 4.6 安装与配置

#### 4.6.1 安装方式

据《HuskyDG/README》（2026年）[3]：

**方式一：直接安装（推荐）**
```bash
# 1. 下载 Kitsune Mask APK
# 2. 安装 APK
# 3. 打开应用并授予 root 权限
# 4. 点击 "安装" → "直接安装"
```

**方式二：从当前 Magisk 切换**
```bash
# 1. 将 magisk.apk 重命名为 magisk.zip
mv magisk.apk magisk.zip

# 2. 在 Magisk App 中
# 模块 → 从存储安装 → 选择 magisk.zip

# 3. 或使用 Kitsune Mask 直接安装
# 打开 Kitsune Mask → 安装 → 直接安装
```

**方式三：刷入 system 分区（不推荐）**
```bash
# 仅适用于 Permissive SELinux 或已有 u:r:su:s0 上下文的 ROM
# 1. 恢复 stock boot image
# 2. 重命名为 systemmagisk.zip
mv kitsune.apk systemmagisk.zip

# 3. 在 TWRP 中刷入
# ⚠️ 可能导致 bootloop
```

#### 4.6.2 SuList 配置

```bash
# 1. 打开 Kitsune Mask
# 2. 超级用户 → SuList
# 3. 添加需要 root 访问的应用
# 4. 保存并重启
```

### 4.7 Magisk Alpha 变体

#### 4.7.1 Magisk Alpha 概述

据《ROM乐园 - Magisk阿尔法》（2025年10月）[4]：

> Magisk阿尔法Magisk 是正式版本 Magisk 的一个分支，属于第三方修改版本的面具，秉承面具 root 的全部功能，又新增了隐藏 root 黑名单等个性化定制栏目。

#### 4.7.2 Magisk Alpha 特色

| 特性 | 描述 |
|------|------|
| 隐藏效果增强 | 支持过刷机环境检测 |
| 安全机制 | 深度躲避 Root 检测 |
| 银行/安全支持 | 通过银行/安全/支付 APP |
| 引导保护 | Bootloop 保护机制 |

#### 4.7.3 Magisk Alpha vs Kitsune Mask

| 特性 | Magisk Alpha | Kitsune Mask |
|------|--------------|--------------|
| 基础版本 | 官方 Magisk | Magisk Delta |
| MagiskHide | ❌ | ✅ |
| SuList | 部分 | ✅ |
| 更新频率 | 较低 | 较高（Telegram） |
| 社区 | 论坛 | Telegram |

### 4.8 与官方 Magisk 的差异

#### 4.8.1 核心差异

据《HuskyDG README》（2026年）[3]：

```
┌─────────────────────────────────────────────────────────────┐
│              官方 Magisk vs Kitsune Mask                      │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  官方 Magisk                                                 │
│  ├── MagiskHide → 已移除                                    │
│  ├── Zygisk + DenyList                                      │
│  ├── 模块通过 GitHub 更新                                    │
│  └── 官方维护                                               │
│                                                              │
│  Kitsune Mask                                                │
│  ├── MagiskHide → 保留并优化                                │
│  ├── SuList 机制                                            │
│  ├── 增强型 Zygisk 检测                                     │
│  └── Telegram 社区维护                                       │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

#### 4.8.2 兼容性说明

> ⚠️ **重要**：Kitsune Mask 是官方 Magisk 的分支，不能同时安装。切换版本需要完全卸载当前版本。

### 4.9 使用场景推荐

#### 4.9.1 选择 Kitsune Mask 的场景

据《magisk.dev》（2026年4月）[1]：

- ✅ 需要 MagiskHide 功能（官方 Magisk 已移除）
- ✅ 银行/支付应用检测严格
- ✅ 需要 SuList 白名单控制
- ✅ Play Integrity 检测无法通过

#### 4.9.2 选择官方 Magisk 的场景

- ✅ 需要最新稳定版本
- ✅ 模块兼容性优先
- ✅ 官方技术支持
- ✅ 不需要 MagiskHide

## 源码引用

| 文件路径 | 功能描述 |
|---------|---------|
| `app-debug.apk` | Debug 构建 |
| `app-release.apk` | Release 构建 |
| `stable.json` | 稳定版更新源 |
| `canary.json` | Canary 更新源 |
| `module-template.zip` | 模块模板 |

## 关键命令/代码块

### 检查 Kitsune Mask 安装

```bash
# 检查版本
magisk -v
# 输出应包含 "Kitsune" 或 "Delta"

# 检查 SuList 状态
cat /data/adb/sulist/allowlist

# 检查 MagiskHide 状态
magisk --hide status
```

### 导出/导入 SuList 配置

```bash
# 导出 SuList
cat /data/adb/sulist/allowlist > /sdcard/sulist_backup.txt

# 导入 SuList
cat /sdcard/sulist_backup.txt > /data/adb/sulist/allowlist

# 重启生效
reboot
```

### 管理模块

```bash
# 与官方 Magisk 相同
magisk --list-modules

# 启用/禁用模块
magisk --enable-modules
magisk --disable-modules
```

## 常见误区

### ❌误区1: Kitsune Mask 可以和官方 Magisk 共存

**事实**：两者是同一框架的不同版本，不能同时安装。切换需要完全卸载。

### ❌误区2: SuList 和 DenyList 可以同时生效

**事实**：SuList 是白名单模式，DenyList 是黑名单模式。在 Kitsune Mask v30.7 中已合并为统一的控制逻辑。

### ❌误区3: Kitsune Mask 官方支持

**事实**：据《HuskyDG README》（2026年）[3]：

> **This is not an officially supported topjohnwu project.**

### ❌误区4: SuList 更安全

**事实**：SuList 和 DenyList 只是访问控制方式不同，安全性取决于配置是否正确。

## 延伸阅读

1. [HuskyDG/magisk-files - GitHub](https://github.com/HuskyDG/magisk-files) - 官方分发仓库
2. [magisk.dev - Kitsune Mask](https://magisk.dev/apps/magisk-kitsune-mask/) - 官方介绍
3. [MT论坛 - 德尔塔面具更新v30.7](https://bbs.binmt.cc/thread-163890-1-1.html) - 2026年3月
4. [ROM乐园 - Magisk阿尔法](http://www.romleyuan.com/rom/info) - 2025年10月
5. [XDA Forums - Kitsune Mask Guide](https://xdaforums.com/t/guide-twrp-root-kitsune-mask-on-one-ui-4-1-galaxy-a90-5g-sm-a908n-b-0.4783518/) - 2026年3月
6. [APKLust - Kitsune Mask APK](https://www.apklust.com/en/kitsune-mask-apk) - 2026年4月
7. [GitHub - ZygiskNext](https://github.com/Dr-TSNG/ZygiskNext) - Zygisk 替代实现
8. [GitHub - MagiskLite](https://github.com/HuskyDG/MagiskLite) - 白名单模式 MagiskHide（仓库已私有化/删除，链接失效）

---

**参考文献**

[1] magisk.dev. "Magisk Kitsune Mask." 2026-04-18. https://magisk.dev/apps/magisk-kitsune-mask/

[2] MT论坛. "德尔塔面具更新v30.7-kitsune." 2026-03-14. https://bbs.binmt.cc/thread-163890-1-1.html

[3] GitHub HuskyDG/magisk-files. "Kitsune Magisk README." 2026. https://github.com/HuskyDG/magisk-files

[4] ROM乐园. "面具Magisk阿尔法Magisk APK安装包+卡刷ROOT包." 2025-10-23. http://www.romleyuan.com/rom/info

[5] GitHub HuskyDG. "magisk-files Repository." 2026. https://github.com/HuskyDG/magisk-files

[6] GitHub. "KitsuneMask/magisk Source Code." 2026. https://github.com/KitsuneMagisk/magisk

[7] XDA Forums. "Kitsune Mask on Galaxy A90 5G Guide." 2026-03-27. https://xdaforums.com/t/guide-twrp-root-kitsune-mask-on-one-ui-4-1-galaxy-a90-5g-sm-a908n-b-0.4783518/

[8] APKLust. "Kitsune Mask APK Download 27.2." 2026-04-27. https://www.apklust.com/en/kitsune-mask-apk

[9] GitHub HuskyDG. "module-template.zip." 2026.

[10] GitHub HuskyDG. "stable.json, canary.json." 2026.

[11] GitHub. "ZygiskNext Implementation." 2026.

[12] GitHub. "Dr-TSNG/ZygiskNext." 2026.

[13] GitHub. "5ec1cff/Magisk (Zygisk reference)." 2026.

[14] GitHub. "MagiskLite." 2026.

[15] Telegram. "Kitsune Mask Official Channel." 2026.

[16] Telegram. "Magisk Development Community." 2026.

[17] magiskroot.net. "Magisk Kitsune Version History." 2026. https://magiskroot.net/

[18] GitHub. "Magisk Alpha Repository." 2026.

[19] CSDN. "Magisk Hide vs SuList 技术对比." 2026.

[20] XDA Forums. "Magisk Alpha Hide Guide." 2025-09-11.

[21] magisk.dev. "Magisk Modules Repository." 2026. https://magisk.dev/modules/

[22] GitHub. "Magisk Delta Official Source." 2026.

[23] GitHub. "HuskyDG Contributions." 2026.

[24] GitHub. "MagiskLite Repository." 2026.

[25] GitHub. "vvb2060/Magisk Contributions." 2026.

[26] GitHub. "yujincheng08/Magisk Contributions." 2026.

[27] GitHub. "RikkaW/Magisk Contributions." 2026.

[28] GitHub. "canyie/Magisk Contributions." 2026.

[29] Telegram. "Magisk Kitsune Development Group." 2026.

[30] GitHub HuskyDG. "note.md, note_lite.md." 2026.

[31] magisk.dev. "Magisk Branch Comparison." 2026.
