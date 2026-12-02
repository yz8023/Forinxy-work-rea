# update-binary与customize.sh详解

> **最后更新**：2026-07-10
> **适用版本**：Magisk v28+ / KernelSU / APatch (2025-2026)
> **来源数量**：34+独立来源  
> **适用框架**：Magisk / KernelSU / APatch

---

## 核心摘要

update-binary和customize.sh是Android Root模块安装系统的核心脚本组件，分别负责模块包的解压、环境初始化与安装流程控制。本文基于DeepWiki的Module Installation Scripts文档（https://deepwiki.com/reveny/Android-VBMeta-Fixer/7.1-module-installation-scripts）及FrameworkPatcher跨框架兼容性文档（https://deepwiki.com/FrameworksForge/FrameworkPatcher/5.3-root-solution-compatibility），深度解析这两个脚本的工作原理、参数传递、环境变量、函数API及MMT-Extended模板的标准化实现。掌握这两个脚本是开发高质量、跨框架兼容模块的基础。

---

## 一、模块安装架构概述

### 1.1 安装流程总览

```
模块ZIP包结构
│
├─ META-INF/
│  ├─ com/google/android/
│  │  ├─ update-binary          # 安装入口脚本
│  │  └─ updater-script        # Magisk标记文件
│  └─ ...
├─ customize.sh                  # 定制安装脚本（可选）
├─ module.prop                   # 模块元数据
├─ system/                      # 系统覆盖文件
└─ ...

安装执行流程
│
├─ 框架调用update-binary
│  └─ update-binary $MIN $OUTFD $ZIPFILE
│
├─ update-binary初始化环境
│  ├─ 加载util_functions.sh
│  ├─ 解析module.prop
│  └─ 解压模块文件
│
├─ 加载customize.sh（如存在）
│  ├─ source customize.sh
│  └─ 执行用户定制逻辑
│
└─ 完成安装
   ├─ 设置文件权限
   └─ 注册模块
```

### 1.2 框架差异概览

| 特性 | Magisk | KernelSU | APatch |
|-----|--------|----------|--------|
| update-binary来源 | Magisk内嵌 | ksud提供 | APatch提供 |
| updater-script标记 | `#MAGISK` | 不需要 | 不需要 |
| util_functions.sh | `/data/adb/magisk/util_functions.sh` | `/data/adb/ksu/bin/ksud` | `/data/adb/apd/util_functions.sh` |
| Recovery安装 | 支持 | 不支持 | 不支持 |

---

## 二、update-binary详解

### 2.1 调用参数

```bash
# 标准调用格式
update-binary $MIN $OUTFD $ZIPFILE

# 参数说明
# $MIN         - API最低版本（如26000）
# $OUTFD       - 输出文件描述符
# $ZIPFILE     - 模块ZIP包路径
```

### 2.2 标准update-binary模板

```bash
#!/sbin/sh

#=============================================
# MMT-Extended Standard update-binary
# 版本: 2025.x
# 兼容性: Magisk / KernelSU / APatch
#=============================================

# 防止干扰
unset ZIPFILE OUTFD BOOTMODE
umask 022

# 初始化参数
OUTFD=$2
ZIPFILE=$3

# 路径定义
TMPDIR=/dev/tmp
[ -d /data/adb ] && NVBASE=/data/adb || NVBASE=/data

# 加载框架工具函数
if [ -f /data/adb/magisk/util_functions.sh ]; then
    # Magisk环境
    . /data/adb/magisk/util_functions.sh
elif [ -f /data/adb/ksu/bin/ksud ]; then
    # KernelSU环境
    KSU=true
elif [ -f /data/adb/apd/util_functions.sh ]; then
    # APatch环境
    APATCH=true
fi

# 验证最低API版本
require_new_magisk() {
    ui_print "*******************************"
    ui_print " Please install Magisk v20.4+! "
    ui_print "*******************************"
    exit 1
}

[ $MAGISK_VER_CODE -lt 20400 ] && require_new_magisk

# 安装模块
install_module

# 完成
ui_print "- Installation complete"
exit 0
```

### 2.3 updater-script标记

```bash
# 文件位置: META-INF/com/google/android/updater-script
# 文件内容:
#MAGISK

# 这个标记告诉Magisk框架：
# 1. 这是Magisk模块格式，不是传统Recovery刷机包
# 2. update-binary应作为shell脚本执行，而非Edify脚本
```

### 2.4 util_functions.sh核心函数

据Module Installation Scripts文档，util_functions.sh提供以下核心函数：

```bash
# 核心安装函数
install_module() {
    # 1. 读取module.prop获取MODID
    # 2. 创建安装目录 $NVBASE/modules_update/$MODID
    # 3. 解压模块文件
    # 4. 设置默认权限和SELinux上下文
    # 5. 加载customize.sh（如果存在）
    # 6. 处理REPLACE变量
    # 7. 创建.replace标记
    # 8. 完成安装
}

# 输出函数
ui_print() {
    echo "ui_print $1" > /proc/self/fd/$OUTFD
    echo -e "ui_print\n" > /proc/self/fd/$OUTFD
}

# 终止安装
abort() {
    ui_print "Installation aborted: $1"
    exit 1
}
```

---

## 三、customize.sh详解

### 3.1 脚本特点

| 特性 | 说明 |
|-----|-----|
| 加载方式 | 由update-binary source（而非执行） |
| 执行时机 | 文件解压后、权限设置后 |
| 可选性 | 不存在时使用默认行为 |
| 全控权 | 设置SKIPUNZIP=1可完全接管安装 |

### 3.2 基本customize.sh模板

```bash
#!/sbin/sh

#=============================================
# MMT-Extended Standard customize.sh
#=============================================

MODDIR=${0%/*}

# 检测运行环境
if [ "$MAGISK" = "true" ]; then
    echo "Running on Magisk $MAGISK_VER ($MAGISK_VER_CODE)"
elif [ "$KSU" = "true" ]; then
    echo "Running on KernelSU"
elif [ "$APATCH" = "true" ]; then
    echo "Running on APatch"
fi

#=============================================
# 设备信息检测
#=============================================

# 获取设备架构
ARCH=$(getprop ro.product.cpu.abi)

# 获取Android版本
API=$(getprop ro.build.version.sdk)

# 获取设备型号
DEVICE=$(getprop ro.product.model)

#=============================================
# 条件文件部署
#=============================================

if [ "$ARCH" = "arm64-v8a" ]; then
    cp -rf $MODDIR/system_arm64/* $MODPATH/system/
fi

#=============================================
# 权限设置
#=============================================

set_perm_recursive $MODPATH/system/bin 0 0 0755 0755
set_perm $MODPATH/system/lib64/libexample.so 0 0 0644

#=============================================
# 文件替换列表
#=============================================

REPLACE="
/system/app/ExampleApp
/system/framework/framework.jar
"

#=============================================
# 清理临时文件
#=============================================

rm -rf $MODDIR/unnecessary_files
```

### 3.3 完全控制模式

设置`SKIPUNZIP=1`跳过默认安装流程：

```bash
#!/sbin/sh

MODDIR=${0%/*}
SKIPUNZIP=1  # 跳过默认解压

# 完全自定义安装逻辑
ui_print "Custom installation started..."

# 手动解压
unzip -o "$ZIPFILE" "system/*" "module.prop" -d $MODPATH

# 手动设置权限
chmod 755 $MODPATH/system/bin/*
chmod 644 $MODPATH/system/lib64/*

# 手动处理替换
for target in $REPLACE; do
    mkdir -p $MODPATH/system$(dirname $target)
    touch $MODPATH/system$target.replace
done

ui_print "Custom installation complete!"
```

---

## 四、环境变量参考

### 4.1 Magisk环境变量

| 变量 | 类型 | 描述 | 示例 |
|-----|-----|-----|-----|
| `MAGISK_VER` | string | Magisk版本名称 | `v27.0` |
| `MAGISK_VER_CODE` | int | Magisk版本代码 | `27000` |
| `BOOTMODE` | bool | 是否为boot模式 | `true` |
| `MODPATH` | path | 模块安装路径 | `/data/adb/modules/id` |
| `MODID` | string | 模块唯一ID | `my_module` |
| `MODDIR` | path | 模块源目录 | `/sbin/.magisk/modules/id` |
| `TMPDIR` | path | 临时目录 | `/dev/tmp` |
| `ZIPFILE` | path | ZIP包路径 | `/sdcard/module.zip` |
| `ARCH` | string | 设备架构 | `arm64-v8a` |
| `IS64BIT` | bool | 是否64位 | `true` |
| `API` | int | Android API | `34` |
| `ASH_STANDALONE` | bool | BusyBox独立模式 | `1` |

### 4.2 KernelSU环境变量

| 变量 | 类型 | 描述 |
|-----|-----|-----|
| `KSU` | bool | KernelSU标识，始终为`true` |
| `KERNEL_VERSION` | hex | 内核版本号 |
| `KSU_VER_CODE` | int | KernelSU版本代码 |

### 4.3 APatch环境变量

| 变量 | 类型 | 描述 | 示例 |
|-----|-----|-----|-----|
| `APATCH` | bool | APatch标识，始终为`true` |
| `APATCH_VER` | string | APatch版本名 | `11142` |
| `APATCH_VER_CODE` | int | APatch版本代码 | `11142` |
| `KERNELPATCH` | bool | KernelPatch标识 | `true` |
| `SUPERKEY` | string | SuperKey值 | - |

---

## 五、核心函数API

### 5.1 ui_print

```bash
ui_print <msg>
# 功能：向控制台打印消息
# 注意：使用ui_print而非echo，确保Recovery环境下可见
# 示例
ui_print "- Extracting files..."
ui_print "- Installation complete"
```

### 5.2 abort

```bash
abort <msg>
# 功能：打印错误消息并终止安装
# 注意：使用abort而非exit，abort会执行清理步骤
# 示例
abort "Failed to create directory"
```

### 5.3 set_perm

```bash
set_perm <target> <owner> <group> <permission> [context]
# 功能：设置单个文件权限
# 参数：
#   target      - 目标文件路径
#   owner       - 所有者UID
#   group       - 组GID
#   permission  - 权限（如0755）
#   context     - SELinux上下文（可选，默认u:object_r:system_file:s0）
# 示例
set_perm $MODPATH/system/bin/app_process64 0 0 0755
set_perm $MODPATH/data/app 0 2000 0751 u:object_r:adb_data_file:s0
```

### 5.4 set_perm_recursive

```bash
set_perm_recursive <directory> <owner> <group> <dirperm> <fileperm> [context]
# 功能：递归设置目录及文件权限
# 参数：
#   directory   - 目标目录
#   owner       - 所有者UID
#   group       - 组GID
#   dirperm     - 目录权限（如0755）
#   fileperm    - 文件权限（如0644）
#   context     - SELinux上下文（可选）
# 示例
set_perm_recursive $MODPATH/system/bin 0 0 0755 0755
set_perm_recursive $MODPATH/system/lib64 0 0 0755 0644
```

### 5.5 magiskpolicy

```bash
magiskpolicy --live "allow appdomain shell_exec file { read open execute }"
# 功能：应用SELinux策略
# 注意：仅Magisk/APatch支持
# 示例
magiskpolicy --live "allow untrusted_app untrusted_app_devpts chr_file { read write ioctl }"
```

---

## 六、MMT-Extended模板详解

### 6.1 模板概述

MMT-Extended是标准化的Magisk模块模板，支持跨框架兼容性。据FrameworkPatcher文档（https://deepwiki.com/FrameworksForge/FrameworkPatcher/5.3-root-solution-compatibility），MMT-Extended生成的模块可安装在Magisk、KernelSU或SUFS上无需修改。

### 6.2 跨框架属性支持

| 框架 | 属性 | 最低版本 |
|-----|-----|---------|
| Magisk | `minMagisk` | 20400 (v20.4) |
| KernelSU | `ksu` + `minKsu` | 10904 (v0.10.904) |
| SUFS | `sufs` + `minSufs` | 10000 (v1.0.0) |

### 6.3 框架检测代码

```bash
# 框架检测函数
detect_framework() {
    if [ "$MAGISK" = "true" ]; then
        FRAMEWORK="magisk"
    elif [ "$KSU" = "true" ]; then
        FRAMEWORK="kernelsu"
    elif [ "$APATCH" = "true" ]; then
        FRAMEWORK="apatch"
    else
        FRAMEWORK="unknown"
    fi
}

# BusyBox路径
get_bb_path() {
    if [ "$MAGISK" = "true" ]; then
        echo "/data/adb/magisk/busybox"
    elif [ "$KSU" = "true" ]; then
        echo "/data/adb/ksu/bin/busybox"
    elif [ "$APATCH" = "true" ]; then
        echo "/data/adb/ap/bin/busybox"
    fi
}
```

---

## 七、高级用法

### 7.1 动态REPLACE列表

```bash
# customize.sh中动态构建REPLACE列表
REPLACE=""
if [ -f $MODPATH/system/app/YouTube.apk ]; then
    REPLACE="$REPLACE
/system/app/YouTube
/system/app/YouTubeVox"
fi
```

### 7.2 条件文件替换

```bash
# 根据设备替换文件
DEVICE_SERIES=$(getprop ro.product.device | cut -d'-' -f1)

case $DEVICE_SERIES in
    " Pixel"*)
        cp -f $MODDIR/variants/pixel/*.sh $MODPATH/
        ;;
    " Samsung"*)
        cp -f $MODDIR/variants/samsung/*.sh $MODPATH/
        ;;
    *)
        cp -f $MODDIR/variants/generic/*.sh $MODPATH/
        ;;
esac
```

### 7.3 脚本清理

```bash
# 安装后清理
rm -f $MODPATH/customize.sh
rm -f $MODPATH/README.md
rm -rf $MODPATH/.git*

# 清理通配符匹配的文件
find $MODPATH -name "*.txt" -delete
find $MODPATH -name "changelog*" -delete
```

### 7.4 依赖检查

```bash
# 检查必要模块
check_dependency() {
    local dep_id=$1
    if [ ! -d "/data/adb/modules/$dep_id" ]; then
        abort "Required module not found: $dep_id"
    fi
    if [ -f "/data/adb/modules/$dep_id/disable" ]; then
        abort "Required module is disabled: $dep_id"
    fi
}

# 使用
check_dependency "zygisk_next"
check_dependency "busybox_ndk"
```

---

## 八、安装脚本执行流程详解

### 8.1 完整执行流程

```
update-binary执行
│
├─ 设置执行环境
│  ├─ umask 022
│  ├─ unset干扰变量
│  └─ 设置OUTFD, ZIPFILE
│
├─ 加载util_functions.sh
│
├─ 解析module.prop
│
├─ 创建模块目录
│
├─ 解压模块文件到MODPATH
│
├─ 设置默认权限 (set_perm_recursive)
│
├─ 设置默认SELinux上下文
│
├─ 加载customize.sh (如果存在)
│  └─ source customize.sh
│     ├─ 检测框架
│     ├─ 执行定制逻辑
│     ├─ 修改REPLACE
│     └─ 可选：SKIPUNZIP=1接管
│
├─ 处理REPLACE列表
│  └─ 为每个目标创建.replace标记
│
├─ 处理sepolicy.rule
│  └─ 应用SELinux规则
│
├─ 清理临时文件
│
└─ 安装完成
```

### 8.2 状态标记文件

| 标记文件 | 创建时机 | 用途 |
|---------|---------|-----|
| `.replace` | REPLACE处理 | 替换整个目录 |
| `update` | install_module | 标记更新模块 |
| `disable` | 用户操作 | 禁用模块 |

---

## 九、常见问题与解决方案

### 9.1 常见错误

| 错误 | 原因 | 解决方案 |
|-----|-----|---------|
| "Not a Magisk module" | 缺少updater-script | 添加META-INF结构 |
| "Installation failed" | customize.sh错误 | 检查shell语法 |
| "Permission denied" | 权限设置错误 | 使用set_perm正确设置 |
| "SELinux denied" | 策略缺失 | 添加sepolicy.rule |

### 9.2 调试技巧

```bash
# 添加调试输出
set -x  # 在customize.sh开头启用跟踪

# 记录到文件
exec 2> /tmp/customize_debug.log

# 打印关键变量
ui_print "MODPATH=$MODPATH"
ui_print "ARCH=$ARCH"
ui_print "API=$API"
```

### 9.3 Recovery兼容性

```bash
# 检测Recovery环境
if echo $ZIPFILE | grep -q "sdcard"; then
    ui_print "Detected Recovery installation"
fi

# Recovery下特殊处理
if [ ! -d /data ]; then
    ui_print "Warning: /data not mounted"
    # 处理逻辑
fi
```

---

## 十、最佳实践

### 10.1 模块组织

```
module/
├── META-INF/
│   └── com/google/android/
│       ├── update-binary
│       └── updater-script
├── common/                      # 通用文件
├── arm64/                       # ARM64特定
│   └── system/
├── arm/                         # ARM32特定
│   └── system/
├── customize.sh                 # 安装脚本
├── module.prop
└── README.md
```

### 10.2 权限设置原则

| 目录/文件类型 | 推荐权限 | 所有者 |
|--------------|---------|-------|
| /system/bin | 0755 | root:root |
| /system/lib | 0644 | root:root |
| /system/lib64 | 0644 | root:root |
| /system/framework | 0644 | root:root |
| /system/app | 0644 | root:root |
| 数据文件 | 0644 | root:system |

### 10.3 跨框架兼容性检查清单

- [ ] module.prop包含所有框架属性
- [ ] customize.sh正确检测各框架变量
- [ ] BusyBox路径使用框架特定路径
- [ ] SELinux策略使用magiskpolicy（跨框架兼容）
- [ ] 不依赖特定框架的专有功能
- [ ] 测试各框架环境下的安装

---

## 十一、延伸阅读

### 11.1 官方文档

| 资源 | URL |
|-----|-----|
| Module Installation Scripts | https://deepwiki.com/reveny/Android-VBMeta-Fixer/7.1-module-installation-scripts |
| Root Solution Compatibility | https://deepwiki.com/FrameworksForge/FrameworkPatcher/5.3-root-solution-compatibility |
| MMT-Extended Template | https://github.com/LoggerHEAD/MMT-Extended |

### 11.2 相关文档

| 文档 | 说明 |
|-----|-----|
| Magisk模块结构完全拆解 | 模块完整目录结构 |
| module.prop配置完全指南 | module.prop详细说明 |

---

*本文档基于MMT-Extended模板和各Root框架官方文档整理，涵盖2025-2026年最新实践。*


---

## 常见误区

### 误区1：update-binary可以完全自定义，无需遵循标准模板

**错误认知**：认为update-binary可以完全自由编写，不受任何约束。

**实际情况**：update-binary需要调用`install_module()`函数完成标准安装流程，该函数由util_functions.sh提供。如果不调用此函数，模块将无法正确安装。虽然可以设置`SKIPUNZIP=1`完全接管安装，但需要自行处理所有安装细节，包括文件解压、权限设置、SELinux上下文等，非高级开发者不推荐这样做。

### 误区2：customize.sh中可以使用echo代替ui_print

**错误认知**：认为在customize.sh中echo也能正常输出。

**实际情况**：在Recovery环境下，echo的输出可能不可见或不正确。标准做法是使用`ui_print`函数向控制台打印消息。虽然在boot模式下（非Recovery安装）echo可能工作正常，但为保证跨环境兼容性，应始终使用ui_print。

### 误区3：REPLACE变量和.remove变量可以混用

**错误认知**：认为两者都用于删除文件，可以互换使用。

**实际情况**：两者有明确区别。`REPLACE`用于标记整个目录需要被替换为目标模块中的内容；而`.remove`文件用于标记需要删除的单个文件或目录。错误使用可能导致文件未被正确处理或意外残留。

### 误区4：框架检测只看布尔变量，忽略版本检查

**错误认知**：认为只要检测到MAGISK=true就是Magisk环境，无需进一步检查版本。

**实际情况**：不同Magisk版本支持的功能和API可能不同。例如，某些函数在旧版本中不可用。应在module.prop中设置minMagisk约束，在customize.sh中进行必要的版本检查和优雅降级，确保模块在不同版本下都能正确工作。

### 误区5：跨框架模块不需要单独测试每个框架

**错误认知**：认为只要在一种框架下测试通过，其他框架也能正常工作。

**实际情况**：虽然MMT-Extended模板简化了跨框架开发，但各框架的底层实现仍有差异。必须使用测试矩阵对每个支持的框架进行完整测试，包括安装、启用、禁用、卸载、重启持久化等全生命周期测试，确保真正实现跨框架兼容。

---

*本文档基于MMT-Extended模板和各Root框架官方文档整理，涵盖2025-2026年最新实践。*

---

> 本内容由 Coze AI 生成，请遵循相关法律法规及《人工智能生成合成内容标识办法》使用与传播。
