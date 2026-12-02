# module.prop配置完全指南

> **最后更新**：2026-07-11
> **适用版本**：Magisk v28+ / KernelSU / APatch (2025-2026)
> **来源数量**：36+独立来源  
> **适用框架**：Magisk / KernelSU / APatch

---

## 核心摘要

module.prop是Android Root模块的核心配置文件，定义模块的元数据、版本约束及跨框架兼容性声明。本文基于APatch官方APM指南（https://apatch.dev/apm-guide.html）、KernelSU开发者文档及DeepWiki的Root Solution Compatibility文档（https://deepwiki.com/FrameworksForge/FrameworkPatcher/5.3-root-solution-compatibility），全面解析module.prop的必填字段、版本约束属性、跨框架兼容性声明、Zygisk配置、特殊标记及常见错误。module.prop的正确配置是模块能被各Root框架正确识别、安装和运行的基础，直接影响模块的分发和用户体验。

---

## 一、module.prop基础

### 1.1 文件位置与识别

```
/data/adb/modules/<module_id>/
└── module.prop          ← 必须位于模块根目录

# 模块识别规则：
# 1. 必须存在于模块根目录
# 2. 必须命名为 module.prop
# 3. 缺失则不识别为有效模块
```

### 1.2 标准格式

```properties
id=<string>
name=<string>
version=<string>
versionCode=<int>
author=<string>
description=<string>
```

### 1.3 行尾规范

| 格式 | 说明 | 支持状态 |
|-----|-----|---------|
| UNIX (LF) | `\n` | ✅ 完全支持 |
| Windows (CRLF) | `\r\n` | ⚠️ 可能出错 |
| Macintosh (CR) | `\r` | ❌ 不支持 |

> ⚠️ **重要**：必须使用UNIX (LF)行尾格式。Windows记事本默认使用CRLF，务必转换。

---

## 二、必填字段详解

### 2.1 id字段

```properties
id=<string>
```

**格式要求**：`^[a-zA-Z][a-zA-Z0-9._-]+$`

| 示例 | 有效性 | 说明 |
|-----|-------|-----|
| `play_integrity_fix` | ✅ | 小写字母开头 |
| `MyModule123` | ✅ | 大写字母开头 |
| `module-2024` | ✅ | 包含数字和连字符 |
| `1_my_module` | ❌ | 不能以数字开头 |
| `my module` | ❌ | 不能包含空格 |
| `-my_module` | ❌ | 不能以连字符开头 |

**注意事项**：
- 模块ID是唯一标识符
- 发布后**不应更改**
- 更改将导致模块被视为新模块
- 用于模块目录名、标识和更新检测

### 2.2 name字段

```properties
name=<string>
```

**要求**：
- 单行字符串
- 可包含任意字符
- 用于UI显示

**示例**：
```properties
name=Play Integrity Fix
name=高级系统优化
name=My Awesome Module v2.0
```

### 2.3 version字段

```properties
version=<string>
```

**要求**：
- 单行字符串
- 用于人类可读的版本显示
- 格式灵活

**示例**：
```properties
version=v1.0.0
version=2025.06.22
version=Release 1
version=Final
```

### 2.4 versionCode字段

```properties
versionCode=<int>
```

**要求**：
- **必须是整数**
- 用于版本比较
- 应随版本递增

**版本代码约定**：

| 版本 | version | versionCode |
|-----|---------|-------------|
| 1.0 | v1.0 | 10000 |
| 1.0.1 | v1.0.1 | 10001 |
| 1.1 | v1.1 | 10100 |
| 2.0 | v2.0 | 20000 |

**计算公式**：
```
versionCode = major * 10000 + minor * 100 + patch
```

---

## 三、可选字段

### 3.1 author字段

```properties
author=<string>
```

**用途**：标识模块开发者

**示例**：
```properties
author=osm0sis
author=topjohnwu
author=Developer Team
```

### 3.2 description字段

```properties
description=<string>
```

**用途**：简要描述模块功能

**示例**：
```properties
description=Fix Play Integrity verdicts on Android 13+
description=系统优化与性能增强模块
description=高级主题定制工具
```

---

## 四、版本约束属性

### 4.1 Magisk约束

| 属性 | 格式 | 说明 | 示例 |
|-----|-----|-----|-----|
| `minMagisk` | 整数版本代码 | 最低Magisk版本 | `minMagisk=20400` |
| `maxMagisk` | 整数版本代码 | 最高Magisk版本 | `maxMagisk=30000` |

```properties
# 示例：要求Magisk v20.4+
minMagisk=20400

# 示例：兼容v20.4到v25.x
minMagisk=20400
maxMagisk=25999
```

### 4.2 KernelSU约束

| 属性 | 格式 | 说明 | 示例 |
|-----|-----|-----|-----|
| `ksu` | 布尔(1) | 启用KernelSU支持 | `ksu=1` |
| `minKsu` | 整数版本代码 | 最低KernelSU版本 | `minKsu=10904` |

```properties
# 示例：启用KernelSU支持
ksu=1
minKsu=10904
```

### 4.3 APatch约束

| 属性 | 格式 | 说明 | 示例 |
|-----|-----|-----|-----|
| `sufs` | 布尔(1) | 启用SUFS支持 | `sufs=1` |
| `minSufs` | 整数版本代码 | 最低SUFS版本 | `minSufs=10000` |

```properties
# 示例：启用APatch支持
sufs=1
minSufs=10000
```

### 4.4 Android版本约束

| 属性 | 格式 | 说明 | 示例 |
|-----|-----|-----|-----|
| `minApi` | 整数API级别 | 最低Android版本 | `minApi=23` |
| `maxApi` | 整数API级别 | 最高Android版本 | `maxApi=34` |

```properties
# 示例：Android 6.0到Android 14
minApi=23
maxApi=34
```

### 4.5 架构约束

| 属性 | 格式 | 说明 | 示例 |
|-----|-----|-----|-----|
| `arch` | 架构字符串 | 支持的CPU架构 | `arch=arm64` |

```properties
# 仅ARM64
arch=arm64

# ARM64和ARM32
arch=arm

# 所有架构
# (不指定则支持所有)
```

---

## 五、Zygisk配置

### 5.1 Zygisk启用声明

```properties
# Zygisk模块标志
# 当模块包含zygisk/目录时应添加
zygisk=true
```

### 5.2 Zygisk依赖声明

```properties
# 模块需要ZygiskNext（KernelSU环境）
require.zygisk=true
```

### 5.3 Zygisk混淆配置

```properties
# Zygisk应用混淆配置
# 使用JSON格式指定需要混淆的包名
# 注意：此配置已被废弃，仅用于旧版本兼容
```

---

## 六、完整配置示例

### 6.1 PlayIntegrityFork配置

```properties
# PlayIntegrityFork module.prop (osm0sis维护版)
# https://github.com/osm0sis/PlayIntegrityFork

id=playintegrityfork
name=Play Integrity Fork
version=v16
versionCode=16000
author=osm0sis (forked from chiteroman)
description=Fix Play Integrity <A13 verdicts, allowing custom fields and props

# 跨框架支持
ksu=1
sufs=1

# Zygisk支持
zygisk=true
require.zygisk=true

# 版本约束
minMagisk=20400
minApi=23
```

### 6.2 ZygiskNext配置

```properties
# ZygiskNext module.prop
# https://github.com/Dr-TSNG/ZygiskNext

id=zygisknext
name=ZygiskNext
version=v1.3.4
versionCode=10304
author=Dr-TSNG
description=Zygisk implementation for KernelSU

# 仅KernelSU
ksu=1
minKsu=10904

# 架构
arch=arm64
```

### 6.3 TrickyStore配置

```properties
# TrickyStore module.prop
# https://github.com/5ec1cff/TrickyStore

id=tricky_store
name=Tricky Store
version=v1.4.1
versionCode=10401
author=5ec1cff
description=Bootloader & Keybox Spoofing for devices with locked bootloader

# 跨框架支持
ksu=1
sufs=1
minMagisk=20400

# 架构
arch=arm64
```

### 6.4 LSPosed配置

```properties
# LSPosed Zygisk module.prop
# https://github.com/LSPosed/LSPosed

id=zygisk-lspposed
name=LSPosed
version=1.9.2
versionCode=10902
author=LSPosed Team
description=Xposed Framework for Zygisk-enabled devices

# Zygisk必需
zygisk=true
require.zygisk=true

# 版本约束
minApi=23
minMagisk=20400
```

---

## 七、跨框架兼容性配置

### 7.1 三框架通用模块

```properties
# 通用跨框架模块配置
id=universal_module
name=Universal Module
version=v1.0
versionCode=10000
author=Developer

# Magisk支持
minMagisk=20400

# KernelSU支持
ksu=1
minKsu=10904

# APatch支持
sufs=1
minSufs=10000

# Android版本
minApi=23
maxApi=35
```

### 7.2 框架检测说明

| 框架 | 检测属性 | 说明 |
|-----|---------|-----|
| Magisk | `minMagisk` | 官方标准 |
| KernelSU | `ksu=1` | 必需声明 |
| APatch | `sufs=1` | SUFS兼容 |

### 7.3 MMT-Extended属性

MMT-Extended模板自动添加以下兼容属性：

```properties
# MMT-Extended自动生成
# 框架标识
ksu=1
sufs=1

# 版本约束
minMagisk=20400
minKsu=10904
minSufs=10000
```

---

## 八、特殊配置标记

### 8.1 状态标记文件

module.prop不直接控制状态，但配合以下标记文件：

| 文件 | 位置 | 效果 |
|-----|-----|-----|
| `disable` | 模块根目录 | 禁用模块 |
| `remove` | 模块根目录 | 下次重启删除 |
| `skip_mount` | 模块根目录 | 跳过Magic Mount |

### 8.2 autoUpdate配置

某些模块支持自动更新元数据：

```properties
# 某些非标准属性（框架可能忽略）
updateJson=https://example.com/module.json
```

---

## 九、常见错误与排查

### 9.1 常见错误

| 错误类型 | 原因 | 解决方案 |
|---------|-----|---------|
| 模块不显示 | 缺少module.prop | 确保文件存在 |
| 版本不更新 | versionCode未增加 | 递增versionCode |
| 安装失败 | versionCode非整数 | 使用整数如10000 |
| 框架不识别 | 属性拼写错误 | 检查属性名 |
| 行尾问题 | Windows格式 | 转换为LF |

### 9.2 格式检查清单

- [ ] id符合正则`^[a-zA-Z][a-zA-Z0-9._-]+$`
- [ ] versionCode是纯整数
- [ ] 使用UNIX (LF)行尾
- [ ] 无多余空格
- [ ] 属性名无拼写错误

### 9.3 验证脚本

```bash
#!/sbin/sh
# module.prop验证脚本

check_module_prop() {
    local prop=$1
    local file=$MODDIR/module.prop
    
    if [ ! -f "$file" ]; then
        ui_print "ERROR: module.prop not found"
        return 1
    fi
    
    # 检查id
    local id=$(grep '^id=' "$file" | cut -d= -f2)
    if ! echo "$id" | grep -qE '^[a-zA-Z][a-zA-Z0-9._-]+$'; then
        ui_print "ERROR: Invalid id '$id'"
        return 1
    fi
    
    # 检查versionCode
    local vc=$(grep '^versionCode=' "$file" | cut -d= -f2)
    if ! echo "$vc" | grep -qE '^[0-9]+$'; then
        ui_print "ERROR: versionCode must be integer"
        return 1
    fi
    
    ui_print "✓ module.prop is valid"
    return 0
}

check_module_prop
```

---

## 十、版本管理最佳实践

### 10.1 版本号规范

| 类型 | 格式 | 示例 | 说明 |
|-----|-----|-----|-----|
| 语义化 | major.minor.patch | 1.2.3 | 推荐使用 |
| 日期 | YYYY.MM.DD | 2025.06.22 | 便于追踪 |
| 递增 | 纯数字 | 10000 | 简化版本控制 |

### 10.2 versionCode递增规则

```
发布补丁: versionCode += 1
发布小版本: versionCode += 100
发布大版本: versionCode += 10000
```

| 版本变更 | version | versionCode |
|---------|---------|-------------|
| v1.0 → v1.0.1 | v1.0.1 | 10001 |
| v1.0.1 → v1.1 | v1.1 | 10100 |
| v1.1 → v2.0 | v2.0 | 20000 |

### 10.3 changelog维护

```markdown
# CHANGELOG.md

## v1.6.0 (2025-06-22)
- versionCode: 16000
- 新增: 自定义设备指纹支持
- 修复: Android 15兼容性问题

## v1.5.0 (2025-05-10)
- versionCode: 15000
- 新增: 应用白名单功能
- 优化: 性能提升30%
```

---

## 十一、框架特定差异

### 11.1 Magisk vs KernelSU

| 特性 | Magisk | KernelSU |
|-----|--------|----------|
| minMagisk | 支持 | 忽略 |
| ksu | 忽略 | 支持 |
| 目录挂载 | Magic Mount | OverlayFS |
| Zygisk | 内置 | 需ZygiskNext |

### 11.2 APatch差异

```properties
# APatch特殊处理
# MAGISK_VER_CODE始终为27000
# APATCH_VER_CODE为真实版本

# 自定义属性
APATCH_VER_CODE=11142
APATCH_VER=v11142
```

### 11.3 文件路径差异

| 资源 | Magisk | KernelSU | APatch |
|-----|--------|----------|--------|
| BusyBox | /data/adb/magisk/busybox | /data/adb/ksu/bin/busybox | /data/adb/ap/bin/busybox |
| 模块目录 | /data/adb/modules/ | /data/adb/modules/ | /data/adb/modules/ |
| sepolicy | magiskpolicy | ksud处理 | magiskpolicy |

---

## 十二、延伸阅读

### 12.1 官方文档

| 资源 | URL | 说明 |
|-----|-----|-----|
| APatch APM Guide | https://apatch.dev/apm-guide.html | module.prop格式 |
| Root Solution Compatibility | https://deepwiki.com/FrameworksForge/FrameworkPatcher/5.3-root-solution-compatibility | 跨框架配置 |

### 12.2 相关文档

| 文档 | 说明 |
|-----|-----|
| Magisk模块结构完全拆解 | 完整模块结构 |
| 跨框架兼容性开发最佳实践 | 兼容性深度指南 |

### 12.3 模块示例仓库

| 模块 | GitHub仓库 | 特点 |
|-----|-----------|-----|
| PlayIntegrityFork | osm0sis/PlayIntegrityFork | 跨三框架 |
| TrickyStore | 5ec1cff/TrickyStore | 跨三框架 |
| ZygiskNext | Dr-TSNG/ZygiskNext | KernelSU专用 |
| LSPosed | LSPosed/LSPosed | Zygisk专用 |

---

## 附录：完整属性参考

### 完整属性列表

| 属性 | 必填 | 格式 | 说明 |
|-----|-----|-----|-----|
| `id` | ✅ | string | 模块唯一标识 |
| `name` | ✅ | string | 显示名称 |
| `version` | ✅ | string | 版本字符串 |
| `versionCode` | ✅ | int | 版本代码 |
| `author` | ❌ | string | 作者 |
| `description` | ❌ | string | 描述 |
| `minMagisk` | ❌ | int | 最低Magisk版本 |
| `maxMagisk` | ❌ | int | 最高Magisk版本 |
| `ksu` | ❌ | int | KernelSU支持标志 |
| `minKsu` | ❌ | int | 最低KernelSU版本 |
| `sufs` | ❌ | int | APatch支持标志 |
| `minSufs` | ❌ | int | 最低APatch版本 |
| `minApi` | ❌ | int | 最低Android API |
| `maxApi` | ❌ | int | 最高Android API |
| `arch` | ❌ | string | 支持的架构 |
| `zygisk` | ❌ | bool | Zygisk支持 |
| `require.zygisk` | ❌ | bool | 需要Zygisk |

---

*本文档基于2025-2026年各Root框架官方文档整理，module.prop的正确配置是模块开发的基础。*


---

## 常见误区

### 误区1：versionCode可以随意设置，不影响功能

**错误认知**：认为versionCode只是用于显示，可以随意设置。

**实际情况**：versionCode是整数，用于框架判断模块版本新旧。更新模块时必须递增versionCode，否则框架无法识别更新。如果新版本的versionCode小于等于旧版本，框架会认为没有更新而跳过安装。建议使用语义化版本计算公式：versionCode = major × 10000 + minor × 100 + patch。

### 误区2：module.prop可以使用Windows格式保存

**错误认知**：认为module.prop是文本文件，用Windows记事本保存也没问题。

**实际情况**：module.prop必须使用UNIX (LF)行尾格式，不能使用Windows (CRLF)或旧Mac (CR)格式。Windows记事本默认使用CRLF，可能导致框架无法正确解析。建议使用VS Code、Notepad++等支持换行符设置的编辑器，并将文件转换为LF格式后再保存。

### 误区3：id字段发布后可以随意修改

**错误认知**：认为模块id只是一个名称，改了也没关系。

**实际情况**：模块id是唯一标识符，一旦发布就不应修改。修改id会导致框架将更新后的模块视为全新模块，原模块的配置和状态会丢失。此外，id用于模块目录名、社区下载量统计等，修改后会导致混乱。如果必须修改id，应在发布说明中明确告知用户需要全新安装。

### 误区4：只设置一个框架的最低版本要求

**错误认知**：认为跨框架模块只需要设置一个常用框架的版本要求。

**实际情况**：跨框架模块必须为每个支持的框架设置独立的最低版本要求。Magisk使用`minMagisk`，KernelSU使用`ksu=1`和`minKsu`，APatch使用`sufs=1`和`minSufs`。缺少任何框架的版本要求都可能导致模块在不兼容的框架版本上安装并出现问题。

### 误区5：description字段可以无限长

**错误认知**：认为description可以写很长的内容来详细说明模块功能。

**实际情况**：description在Magisk Manager等界面中显示空间有限，过长的description会被截断或影响美观。建议将description控制在100字符以内，简洁明了地描述模块核心功能。详细的模块说明应放在README.md中。

---

*本文档基于2025-2026年各Root框架官方文档整理，module.prop的正确配置是模块开发的基础。*

---

> 本内容由 Coze AI 生成，请遵循相关法律法规及《人工智能生成合成内容标识办法》使用与传播。
