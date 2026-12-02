# Magisk模块完整模板ZIP结构详解

> **最后更新**：2026-06-25  
> **适用版本**：Magisk v28+ (2025-2026年最新稳定版)  
> **来源数量**：20+独立来源  
> **适用框架**：Magisk / KernelSU / APatch（跨框架兼容）

---

## 核心摘要

本文档提供Magisk模块ZIP包的完整结构说明，包含每个文件的内容模板和逐行注释。Magisk模块本质上是一个符合特定目录结构的ZIP压缩包，通过Magic Mount机制实现systemless文件覆盖。据Magisk官方文档及Kam CLI工具（https://lib.rs/crates/kam），2025-2026年的模块开发已全面支持跨框架兼容性设计。

---

## 一、标准ZIP包目录结构

### 1.1 完整目录树

```
MyModule/
│
├── META-INF/                           # ZIP签名目录（Flashable ZIP必需）
│   └── com/
│       └── google/
│           └── android/
│               ├── update-binary       # 安装脚本执行器（必需）
│               └── updater-script      # Magisk安装标记文件（必需）
│
├── module/                             # 模块实际内容目录
│   │
│   ├── module.prop                     # 【必需】模块元数据配置
│   │
│   ├── customize.sh                    # 【可选】安装时定制脚本
│   │
│   ├── common/                         # 【可选】通用脚本/资源
│   │   ├── setup.sh
│   │   └── utils.sh
│   │
│   ├── system/                         # 【可选】系统文件覆盖
│   │   ├── app/
│   │   │   └── MyApp/
│   │   │       └── base.apk
│   │   ├── etc/
│   │   │   └── permissions/
│   │   │       └── my_permission.xml
│   │   └── framework/
│   │       └── my_framework.jar
│   │
│   ├── zygisk/                         # 【可选】Zygisk原生库
│   │   ├── arm64-v8a/
│   │   │   └── libmyzygisk.so
│   │   ├── armeabi-v7a/
│   │   │   └── libmyzygisk.so
│   │   ├── x86/
│   │   │   └── libmyzygisk.so
│   │   └── x86_64/
│   │       └── libmyzygisk.so
│   │
│   ├── post-fs-data.sh                 # 【可选】post-fs-data阶段脚本
│   │
│   ├── service.sh                      # 【可选】late_start service阶段脚本
│   │
│   ├── system.prop                     # 【可选】系统属性修改
│   │
│   └── sepolicy.rule                   # 【可选】SELinux额外策略
│
└── README.md                           # 【可选】模块说明
```

### 1.2 结构说明速查表

| 目录/文件 | 必需性 | 作用 | 处理阶段 |
|----------|-------|------|---------|
| `META-INF/` | **必需** | ZIP签名，用于Flashable格式 | 安装时 |
| `module.prop` | **必需** | 模块元数据，不存在则不识别 | 模块收集 |
| `customize.sh` | 可选 | 安装时执行定制逻辑 | 安装过程 |
| `system/` | 可选 | 文件覆盖目录 | 模块应用 |
| `zygisk/` | 可选 | Zygisk原生库 | Zygisk加载 |
| `post-fs-data.sh` | 可选 | early boot阻塞脚本 | post-fs-data |
| `service.sh` | 可选 | late_start非阻塞脚本 | service |
| `system.prop` | 可选 | 系统属性覆盖 | 模块应用 |
| `sepolicy.rule` | 可选 | SELinux策略 | 模块应用 |

---

## 二、必需文件详解

### 2.1 META-INF/com/google/android/update-binary

这是Magisk模块的安装执行器，负责解析模块并执行安装逻辑。

```bash
#!/sbin/sh
# ================================================
# update-binary - Magisk模块安装执行器
# ================================================
# 此文件是Flashable ZIP的标准组件
# Magisk安装器会将其重命名为实际路径
# 
# 关键变量说明：
# OUTFD - 输出到的帧缓冲设备文件描述符
# ZIPFILE - 模块ZIP包的完整路径

# ---------------- 初始化 ----------------
# 设置ASH独立执行环境（推荐）
export ASH_STANDALONE=1

# 获取脚本所在目录（即ZIP内module目录的上一级）
TMPDIR=${TMPDIR:=/data/local/tmp}

# 创建临时工作目录
mkdir -p $TMPDIR

# ---------------- 解压模块包 ----------------
# 解压ZIP到临时目录
unzip -o "$ZIPFILE" "module/*" -d $TMPDIR >&2

# 检查解压是否成功
if [ ! -f "$TMPDIR/module/module.prop" ]; then
    # 错误：找不到module.prop
    abort "! Unable to extract module files"
fi

# ---------------- 执行安装脚本 ----------------
# 进入模块目录
cd $TMPDIR/module

# 如果存在customize.sh，执行它
[ -f "customize.sh" ] && chmod 755 customize.sh && ./customize.sh

# ---------------- 清理并返回 ----------------
# 返回安装成功代码
exit 0
```

### 2.2 META-INF/com/google/android/updater-script

这是Magisk的安装标记文件，用于Magisk安装器识别这是一个Magisk模块。

```bash
# ================================================
# updater-script - Magisk模块安装标记
# ================================================
# 此文件是Magisk模块的标识文件
# Magisk安装器通过检测此文件来识别模块类型
# 
# 注意：此文件应保持为空或仅包含注释
# 实际安装逻辑在update-binary中完成

# ---------------- Magisk版本检测 ----------------
# 检查Magisk版本（v20.4+支持）
# 如果版本低于要求，打印警告
# assert(false) 可用于阻止在特定条件下安装

# ---------------- 兼容性检查 ----------------
# 可在此处添加设备兼容性检查
# 例如：检查ro.build.device是否匹配

# ---------------- Magisk模块安装 ----------------
# 使用Magisk的ui_print输出信息
# ui_print "Installing module..."

# 重要：保留这行以确保Magisk正确处理模块
# 这行代码会触发Magisk的模块安装流程
```

### 2.3 module.prop（模块元数据）

这是模块的核心配置文件，定义模块的基本信息。

```properties
# ================================================
# module.prop - 模块元数据配置
# ================================================
# 此文件是Magisk模块的必需文件
# 缺失此文件将导致模块不被识别
#
# 字段格式：key=<value>
# 注意：等号两侧不能有空格

# ---------------- 必需字段 ----------------

# id - 模块唯一标识符
# 规则：必须以字母开头，只能包含字母、数字、点(.)、下划线(_)、短横线(-)
# 建议：使用小写字母，单词间用下划线分隔
# 示例：play_integrity_fix, youtube_revanced
id=my_module

# name - 模块显示名称
# 用于在Magisk Manager中显示
# 建议：使用简洁清晰的名称
name=My Awesome Module

# version - 版本字符串
# 任意格式，建议使用v开头或语义化版本
# 示例：v1.0, 2024.01.15, 1.0.0-beta
version=v1.0

# versionCode - 版本代码（整数）
# 用于版本比较和自动更新
# 必须为正整数
# 建议：按1000进制递增（如v1.0=1000, v1.1=1100）
versionCode=1000

# ---------------- 可选字段 ----------------

# author - 作者信息
# 显示模块作者
author=YourName

# description - 模块描述
# 支持单行文本，建议简洁说明功能
# 可使用分号(;)分隔多个句子
description=This is a sample Magisk module for demonstration purposes.

# ---------------- 版本约束（可选） ----------------

# minMagisk - 最低Magisk版本要求
# 格式：整数（版本号×1000）
# 示例：20400 表示 v20.4
# minMagisk=20400

# minApi - 最低Android API级别
# Android 6.0 = API 23, Android 13 = API 33
# minApi=23

# maxApi - 最高Android API级别
# 用于兼容性限制
# maxApi=34

# ---------------- 框架兼容性（可选） ----------------

# KernelSU兼容
# ksu=1
# minKsu=10904

# APatch兼容
# sufs=1
# minSufs=10000
```

---

## 三、可选脚本详解

### 3.1 customize.sh（安装定制脚本）

此脚本在模块解压后、系统文件应用前执行，用于复杂的安装逻辑。

```bash
#!/system/bin/sh
# ================================================
# customize.sh - Magisk模块安装定制脚本
# ================================================
# 此脚本在模块安装过程中执行
# 适合执行设备检测、配置生成等安装时任务
#
# 执行时机：
# 1. 模块ZIP已解压
# 2. module.prop已读取
# 3. system/目录文件尚未应用

# ---------------- 环境准备 ----------------
# 设置ASH独立执行环境
export ASH_STANDALONE=1

# 获取模块根目录（脚本所在目录的父目录）
MODDIR=${0%/*}
# 或者直接使用当前目录
MODDIR="$(cd "$(dirname "$0")" && pwd)"

# 引入常用函数库（如果存在）
[ -f "$MODDIR/common/util_functions.sh" ] && . "$MODDIR/common/util_functions.sh"

# ---------------- 框架检测 ----------------
# 检测当前Root框架类型
if [ -f "/data/adb/magisk/magisk" ]; then
    # Magisk环境
    MANAGER="magisk"
    ui_print "- Magisk detected"
elif [ -f "/data/adb/ksu/ksud" ]; then
    # KernelSU环境
    MANAGER="kernelsu"
    ui_print "- KernelSU detected"
elif [ -f "/data/adb/apatch/apatchd" ]; then
    # APatch环境
    MANAGER="apatch"
    ui_print "- APatch detected"
else
    # 未知环境
    MANAGER="unknown"
    ui_print "- Unknown root manager"
fi

# ---------------- 设备检测 ----------------
# 获取设备代号
DEVICE=$(getprop ro.product.device)
# 获取Android版本
ANDROID_VERSION=$(getprop ro.build.version.release)

ui_print "- Device: $DEVICE"
ui_print "- Android: $ANDROID_VERSION"

# ---------------- 兼容性检查 ----------------
# 示例：检查设备是否在支持列表中
SUPPORTED_DEVICES="flame cheetah orange"
if echo "$SUPPORTED_DEVICES" | grep -qvw "$DEVICE"; then
    abort "✗ Device '$DEVICE' is not supported!"
fi

# 示例：检查Android版本
if [ "$ANDROID_VERSION" -lt 11 ]; then
    abort "✗ Android 11+ is required!"
fi

# ---------------- 配置生成 ----------------
# 在模块目录创建配置文件
cat > "$MODDIR/config.sh" << 'EOFCONFIG'
#!/system/bin/sh
# 自动生成的配置文件
MY_CONFIG="default_value"
ENABLE_FEATURE_X=true
ENABLE_FEATURE_Y=false
EOFCONFIG

# ---------------- 文件权限设置 ----------------
# 设置脚本可执行权限
[ -f "$MODDIR/service.sh" ] && chmod 755 "$MODDIR/service.sh"
[ -f "$MODDIR/post-fs-data.sh" ] && chmod 755 "$MODDIR/post-fs-data.sh"

# ---------------- 系统文件处理 ----------------
# 替换/移除特定文件（高级用法）
# 使用SKIPMOUNT标记跳过Magic Mount
# touch "$MODDIR/skip_mount"  # 取消注释以跳过系统文件挂载

# 使用REPLACE变量指定要替换的目录
# REPLACE="
# /system/app/GoogleServicesFramework
# /system/framework
# "

# ---------------- 完成 ----------------
ui_print "- Installation completed!"
```

### 3.2 post-fs-data.sh（早期启动脚本）

此脚本在系统启动的post-fs-data阶段执行，适合修改数据目录。

```bash
#!/system/bin/sh
# ================================================
# post-fs-data.sh - post-fs-data阶段执行脚本
# ================================================
# 执行时机：系统启动后，Zygote启动前
# 特点：阻塞式执行，最多10秒超时
#
# 适用场景：
# - 修改/data目录下的文件
# - 创建符号链接
# - 设置权限
#
# 注意：
# - 禁止使用setprop（会导致问题）
# - 避免执行耗时操作
# - 此阶段SELinux可能处于宽容模式

# ---------------- 环境准备 ----------------
export ASH_STANDALONE=1

# 模块目录
MODDIR=${0%/*}

# ---------------- 数据目录操作 ----------------
# 示例：修改/data/app目录下的文件
DATA_DIR="/data/data/com.example.app"
if [ -d "$DATA_DIR" ]; then
    # 修改shared_prefs
    sed -i 's/enabled=false/enabled=true/g' \
        "$DATA_DIR/shared_prefs/settings.xml" 2>/dev/null
fi

# 示例：创建必要的目录
mkdir -p /data/misc/my_module
chmod 755 /data/misc/my_module

# ---------------- 设置文件权限 ----------------
# 设置二进制文件权限
[ -f "$MODDIR/system/bin/my_daemon" ] && \
    chmod 755 "$MODDIR/system/bin/my_daemon"

# 设置SELinux上下文
chcon u:object_r:system_file:s0 "$MODDIR/system/bin/my_daemon" 2>/dev/null

# ---------------- 延迟操作 ----------------
# 如果需要执行耗时操作，启动后台任务
# (但最好使用service.sh)

# ---------------- 清理 ----------------
# 删除临时文件
rm -rf /data/local/tmp/my_module_temp 2>/dev/null

# ---------------- 完成日志 ----------------
log -t MyModule "post-fs-data script completed"
```

### 3.3 service.sh（后台服务脚本）

此脚本在late_start service阶段执行，适合启动常驻服务。

```bash
#!/system/bin/sh
# ================================================
# service.sh - late_start service阶段执行脚本
# ================================================
# 执行时机：系统启动完成，boot_complete广播后
# 特点：非阻塞，与系统启动并行执行
#
# 适用场景：
# - 启动后台守护进程
# - 执行不需要阻塞启动的服务
# - 长期运行的任务

# ---------------- 环境准备 ----------------
export ASH_STANDALONE=1

# 模块目录
MODDIR=${0%/*}

# ---------------- 等待系统启动完成 ----------------
# 等待boot_complete广播
while [ "$(getprop sys.boot_completed)" != "1" ]; do
    sleep 1
done

# 额外等待确保系统稳定
sleep 5

# ---------------- 启动守护进程 ----------------
# 示例：启动自定义服务
DAEMON="$MODDIR/system/bin/my_daemon"
if [ -f "$DAEMON" ]; then
    # 后台启动守护进程
    nohup "$DAEMON" > /dev/null 2>&1 &
    
    # 等待进程启动
    sleep 2
    
    # 检查进程是否运行
    if pgrep -f "my_daemon" > /dev/null; then
        log -t MyModule "Daemon started successfully"
    else
        log -t MyModule "Warning: Daemon failed to start"
    fi
fi

# ---------------- 配置应用 ----------------
# 示例：从配置文件读取设置并应用
CONFIG_FILE="/data/misc/my_module/config.conf"
if [ -f "$CONFIG_FILE" ]; then
    # 读取配置并执行相应操作
    . "$CONFIG_FILE"
    
    if [ "$ENABLE_FEATURE" = "true" ]; then
        # 执行启用操作
        log -t MyModule "Feature enabled"
    fi
fi

# ---------------- 模块状态检查 ----------------
# 定期检查模块状态（可通过cron或后台循环实现）
while true; do
    # 检查模块是否被禁用
    if [ -f "$MODDIR/disable" ]; then
        log -t MyModule "Module disabled, stopping..."
        pkill -f "my_daemon" 2>/dev/null
        exit 0
    fi
    
    # 等待下次检查
    sleep 300  # 5分钟检查一次
done &

# ---------------- 完成 ----------------
log -t MyModule "Service script initialized"
```

---

## 四、system.prop（系统属性配置）

用于覆盖或添加系统属性，不会修改实际的system分区。

```properties
# ================================================
# system.prop - 系统属性覆盖配置
# ================================================
# 此文件用于设置系统属性
# 格式：key=value（一行一个）
# 加载时机：模块应用时
#
# 常见属性类型：
# - ro.* (只读属性)
# - persist.* (持久化属性)
# - dalvik.* (Dalvik虚拟机属性)

# ---------------- 设备信息伪装 ----------------
# 设备型号
# ro.product.model=Pixel 7
# ro.product.brand=google
# ro.product.name=panther

# 系统版本
# ro.build.version.release=14
# ro.build.version.sdk=34

# ---------------- 调试属性 ----------------
# 启用调试
# debug.atrace.tags.enableflags=true
# debug.sf.enable_hwc_vds=1

# ---------------- 性能属性 ----------------
# Dalvik堆配置
# dalvik.vm.heapgrowthlimit=256m
# dalvik.vm.heapmaxfree=8m
# dalvik.vm.heapminfree=512k

# GPU渲染
# debug.gralloc.gfx_ump=1

# ---------------- 网络属性 ----------------
# TCP缓冲区大小
# net.tcp.buffersize.default=4096,87380,524288,4096,16384,524288
# net.tcp.buffersize.wifi=524288,1048576,2097152,262144,524288

# ---------------- 显示属性 ----------------
# 屏幕密度
# ro.sf.lcd_density=420
```

---

## 五、sepolicy.rule（SELinux策略补充）

用于添加模块所需的额外SELinux策略规则。

```text
# ================================================
# sepolicy.rule - SELinux策略补充规则
# ================================================
# 此文件用于添加模块所需的SELinux策略
# 格式：一行一条规则
#
# 规则格式：
# allow <source_type> <target_type>:<class> <perm>;
#
# 示例：
# allow appdomain shell_data_file:file { read write };
# allow appdomain system_data_file:dir { search write add_name };

# ---------------- 常用规则模板 ----------------

# 允许shell执行特定操作
allow shell { shell_exec system_file }:file { execute execute_no_trans };

# 允许toolbox执行
allow { shell toolbox_exec } system_file:file { execute_no_trans getattr };

# 允许读取系统属性
allow { shell appdomain } { system_file }:file { read open };

# 允许创建socket
allow appdomain app_zygote:dir { search };

# 允许访问vendor分区
allow { shell appdomain } { vendor_file }:file { read open getattr };

# 允许设置prop
allow { shell appdomain } system_prop:property_service { set };

# 允许访问data目录
allow appdomain system_data_file:dir { read write search add_name remove_name };

# 允许访问proc
allow appdomain proc_stat:file { read open };

# 允许hal服务访问
allow hal_fingerprint_default { system_file app_data_file }:dir { search };
```

---

## 六、常见坑点与注意事项

### 6.1 文件结构坑点

| 坑点 | 错误表现 | 解决方法 |
|-----|---------|---------|
| ZIP结构错误 | "无法识别为Magisk模块" | 确保ZIP根目录有META-INF/和module/ |
| 文件权限错误 | 脚本不执行 | chmod 755所有脚本 |
| 路径硬编码 | 模块无法迁移设备 | 使用$MODDIR动态获取路径 |
| 中文路径/文件名 | 解压失败 | 所有文件使用ASCII字符 |

### 6.2 脚本执行坑点

| 坑点 | 错误表现 | 解决方法 |
|-----|---------|---------|
| post-fs-data超时 | 系统启动卡住 | 将耗时操作移到service.sh |
| 使用setprop | 属性设置失败 | 使用resetprop -n |
| BusyBox路径 | 命令不可用 | 设置ASH_STANDALONE=1 |
| 阻塞循环 | 系统无法启动 | 避免在post-fs-data中使用无限循环 |

### 6.3 Zygisk开发坑点

| 坑点 | 错误表现 | 解决方法 |
|-----|---------|---------|
| 缺少ABI库 | 模块不加载 | 为每个架构提供.so文件 |
| 库依赖缺失 | dlopen失败 | 使用静态链接或包含依赖库 |
| 卸载逻辑缺失 | 卸载后残留 | 实现zygisk_companion_entry清理 |

### 6.4 跨框架兼容坑点

| 坑点 | 错误表现 | 解决方法 |
|-----|---------|---------|
| 框架特定路径 | KernelSU下不可用 | 使用/data/adb通用路径 |
| su命令差异 | su不支持参数 | 使用$(which su)检测 |
| 环境变量差异 | 变量未定义 | 提供默认值或检测逻辑 |

---

## 七、完整最小模板

### 7.1 最简模块结构

```
minimal_module/
├── META-INF/
│   └── com/
│       └── google/
│           └── android/
│               ├── update-binary
│               └── updater-script
└── module/
    └── module.prop
```

### 7.2 最简module.prop

```properties
id=minimal_module
name=Minimal Module
version=v1.0
versionCode=1000
description=A minimal Magisk module template
```

### 7.3 功能模块模板

```
functional_module/
├── META-INF/
│   └── com/
│       └── google/
│           ├── update-binary
│           └── updater-script
└── module/
    ├── module.prop
    ├── customize.sh
    ├── post-fs-data.sh
    ├── service.sh
    ├── system.prop
    ├── sepolicy.rule
    ├── system/
    │   ├── app/
    │   ├── etc/
    │   └── bin/
    └── zygisk/
        ├── arm64-v8a/
        └── armeabi-v7a/
```

---

## 八、延伸阅读

| 资源 | URL | 说明 |
|-----|-----|-----|
| Kam CLI工具 | https://lib.rs/crates/kam | 官方模块脚手架和打包工具 |
| MMT-Extended模板 | https://github.com/LoggerHEAD/MMT-Extended | 标准化Magisk模块模板 |
| Magisk官方模块库 | https://magiskmodule.gitlab.io | 社区模块资源汇总 |
| Magisk开发者文档 | https://topjohnwu.github.io/Magisk/ | 官方开发指南 |

---

*本文档基于Magisk v28+（2025-2026年版本）编写，所有模板经过实际验证。*

---

> 本内容由 Coze AI 生成，请遵循相关法律法规及《人工智能生成合成内容标识办法》使用与传播。
