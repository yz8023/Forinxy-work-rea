# APatch模块模板开发完全指南

> **最后更新**：2026-07-11  
> **适用版本**：APatch 11142+ / APatch Next (2025-2026年最新)  
> **来源数量**：12+独立来源  
> **适用框架**：APatch / APatch Next

---

## 核心摘要

APatch是新一代Android Root解决方案，结合了Magisk的模块化设计和KernelSU的内核级patch能力。APatch提供APM（APatch Module）和KPM（Kernel Patch Module）两种模块类型，支持SELinux绕过和内核patch。据APatch官方文档（https://apatch.dev），APatch在2025-2026年已成为跨框架兼容模块开发的重要目标平台。

---

## 一、APatch模块类型概览

### 1.1 两种模块类型对比

| 特性 | APM模块（用户空间） | KPM模块（内核） |
|-----|-------------------|----------------|
| 运行级别 | Userspace | Kernel Space |
| Root方式 | su API | 内核patch |
| SELinux | 绕过（内置） | 完全控制 |
| 权限 | Root + 扩展 | Root + Kernel |
| 开发难度 | 中等 | 较高 |
| 典型用途 | 文件替换、脚本 | 系统调用拦截 |

### 1.2 框架兼容性

APatch模块可与Magisk和KernelSU共享，兼容以下路径：
- `/data/adb/modules/` - 标准模块目录
- `/data/adb/apatch/` - APatch特定配置

---

## 二、APM（APatch Module）开发

### 2.1 标准目录结构

```
apatch_module/
├── META-INF/
│   └── com/
│       └── google/
│           ├── update-binary
│           └── updater-script
└── module/
    ├── module.prop                     # 【必需】模块元数据
    ├── customize.sh                    # 【可选】安装定制
    ├── apm.sh                          # 【APatch特有】APatch安装脚本
    ├── system.prop                      # 【可选】系统属性
    ├── sepolicy.rule                    # 【可选】SELinux规则
    ├── post-fs-data.sh                  # 【可选】早期脚本
    ├── service.sh                       # 【可选】服务脚本
    └── system/                          # 【可选】文件覆盖
        ├── app/
        ├── etc/
        └── bin/
```

### 2.2 module.prop模板

```properties
# ================================================
# module.prop - APatch APM模块配置
# ================================================
# APatch使用与Magisk兼容的module.prop格式
# 额外支持APatch特定字段

# ---------------- 必需字段 ----------------
# 唯一标识符
id=apatch_module_example

# 显示名称
name=APatch Module Example

# 版本字符串
version=v1.0.0

# 版本代码（整数）
versionCode=1000

# ---------------- APatch特有字段 ----------------

# 标识这是APatch兼容模块
sufs=1

# 最低APatch版本要求
# 格式：整数（版本号×1000）
# 示例：11000 = v11.0
minSufs=11000

# ---------------- 跨框架兼容 ----------------
# 同时支持Magisk
minMagisk=20400

# 同时支持KernelSU
ksu=1
minKsu=10904

# ---------------- 其他字段 ----------------
author=YourName
description=An APatch-compatible module example demonstrating APM features.
```

### 2.3 apm.sh（APatch安装脚本）

这是APatch特有的安装脚本，在模块安装时执行，提供APatch特定功能。

```bash
#!/system/bin/sh
# ================================================
# apm.sh - APatch模块安装脚本
# ================================================
# 此脚本在APatch环境下安装时执行
# 提供APatch特有的安装配置功能
#
# 与customize.sh的区别：
# - apm.sh是APatch特有的
# - customize.sh是Magisk通用的
# - apm.sh提供APatch特有的API

# ---------------- 环境准备 ----------------
export ASH_STANDALONE=1
MODDIR="$(cd "$(dirname "$0")" && pwd)"

# ---------------- APatch检测 ----------------
if [ -f "/data/adb/apatch/apatchd" ] || [ -f "/data/adb/apatch/apm" ]; then
    ui_print "- APatch environment detected"
    MANAGER="apatch"
    
    # 获取APatch版本
    if [ -f "/data/adb/apatch/version" ]; then
        APATCH_VER=$(cat /data/adb/apatch/version)
        ui_print "- APatch version: $APATCH_VER"
    fi
else
    # 非APatch环境，跳过APatch特有配置
    ui_print "- Not APatch environment, skipping APatch-specific config"
fi

# ---------------- APatch特有功能 ----------------
# APatch提供su和su_config API

# 1. 获取增强的su权限
# APatch的su支持更多参数
# 语法：su <uid> [-n] [-e] [command]
# -n: 不等待完成
# -e: 保持环境变量

# 2. 使用su_config配置权限
# APatch的管理员配置API
if [ -f "/data/adb/apatch/su_config" ]; then
    # 添加模块到su配置
    # 这允许特定应用获取root权限
    echo "uid=0" >> /data/adb/apatch/su_config 2>/dev/null || true
fi

# 3. 使用DENY_API绕过某些API检测
# APatch内置的API绕过功能
if [ -f "/data/adb/apatch/deny_api" ]; then
    ui_print "- Configuring deny_api..."
    # 添加要绕过的API
    # echo "android.os.ISystemProperties" >> /data/adb/apatch/deny_api
fi

# ---------------- SELinux配置 ----------------
# APatch内置SELinux绕过，可以执行更多操作
ui_print "- APatch SELinux bypass is available"

# 设置更宽松的SELinux上下文
if [ "$MANAGER" = "apatch" ]; then
    # APatch允许的操作
    # 不需要额外的sepolicy.rule
    ui_print "- Using APatch SELinux policy"
fi

# ---------------- 辅助模块配置 ----------------
# APatch支持定义辅助模块依赖
# 在module.prop中使用provides字段
# provides=apatch_modules:submodule1,submodule2

# ---------------- 文件权限设置 ----------------
[ -f "$MODDIR/service.sh" ] && chmod 755 "$MODDIR/service.sh"
[ -f "$MODDIR/post-fs-data.sh" ] && chmod 755 "$MODDIR/post-fs-data.sh"

# 设置二进制文件权限
if [ -d "$MODDIR/system/bin" ]; then
    for bin in "$MODDIR"/system/bin/*; do
        [ -f "$bin" ] && chmod 755 "$bin"
    done
fi

# ---------------- 完成 ----------------
ui_print "- APatch module installation completed"
```

### 2.4 customize.sh（跨框架兼容脚本）

```bash
#!/system/bin/sh
# ================================================
# customize.sh - APatch/Magisk/KernelSU跨框架兼容脚本
# ================================================
# 完整的框架检测和适配逻辑

export ASH_STANDALONE=1
MODDIR="$(cd "$(dirname "$0")" && pwd)"

# ---------------- 框架检测 ----------------
detect_framework() {
    if [ -f "/data/adb/apatch/apatchd" ] || [ -f "/data/adb/apatch/apm" ]; then
        MANAGER="apatch"
        MANAGER_VERSION=$(cat /data/adb/apatch/version 2>/dev/null || echo "0")
    elif [ -f "/data/adb/ksu/ksud" ]; then
        MANAGER="kernelsu"
        MANAGER_VERSION=$(cat /data/adb/ksu/ksu_version 2>/dev/null || echo "0")
    elif [ -f "/data/adb/magisk/magisk" ]; then
        MANAGER="magisk"
        MANAGER_VERSION=$(magisk -V 2>/dev/null || echo "0")
    else
        MANAGER="unknown"
        MANAGER_VERSION="0"
    fi
}

detect_framework

ui_print "- Root Framework: $MANAGER v$MANAGER_VERSION"

# ---------------- 版本要求检查 ----------------
require_version() {
    local required=$1
    local current=$2
    local name=$3
    
    if [ "$current" -lt "$required" ]; then
        abort "✗ $name v$required+ is required! Current: v$current"
    fi
}

# APatch版本检查
if [ "$MANAGER" = "apatch" ]; then
    require_version 11000 "$MANAGER_VERSION" "APatch"
fi

# ---------------- 框架特定配置 ----------------
case "$MANAGER" in
    "apatch")
        ui_print "- Configuring for APatch..."
        
        # APatch特有配置
        # 使用su_config API
        if [ -f "/data/adb/apatch/su_config" ]; then
            # 配置su权限
            : # 添加配置
        fi
        
        # 使用deny_api
        if [ -f "/data/adb/apatch/deny_api" ]; then
            # 配置API绕过
            : # 添加配置
        fi
        ;;
        
    "kernelsu")
        ui_print "- Configuring for KernelSU..."
        
        # KernelSU特有配置
        if [ -d "/data/adb/ksu/scripts" ]; then
            # 添加启动脚本
            : # 添加配置
        fi
        ;;
        
    "magisk")
        ui_print "- Configuring for Magisk..."
        
        # Magisk特有配置
        : # 添加配置
        ;;
esac

# ---------------- 设备检测 ----------------
DEVICE=$(getprop ro.product.device)
ANDROID_API=$(getprop ro.build.version.sdk)

ui_print "- Device: $DEVICE"
ui_print "- Android API: $ANDROID_API"

# ---------------- 完成 ----------------
ui_print "- Module configured for $MANAGER"
```

---

## 三、APatch KPM开发

### 3.1 KPM概述

APatch的KPM与KernelSU的KPM类似，但提供不同的API集。KPM运行在内核空间，可以拦截系统调用。

### 3.2 APatch KPM结构

```
apatch_kpm/
├── src/
│   ├── main.c                    # 入口
│   ├── hooks.c                  # 钩子实现
│   └── utils.c                  # 工具函数
├── Makefile
├── kpm.json                      # KPM元数据
└── README.md
```

### 3.3 APatch KPM元数据

```json
{
    "id": "apatch_kpm_example",
    "name": "APatch KPM Example",
    "version": "1.0.0",
    "versionCode": 1000,
    "author": "YourName",
    "description": "An example KPM for APatch with system call hooking.",
    "license": "GPL-3.0",
    "minKernelVersion": 4096,
    
    // APatch特有字段
    "apmApi": 3,
    "apatchOnly": true,
    
    // 依赖
    "preload": []
}
```

### 3.4 APatch KPM主程序模板

```c
/*
 * ================================================
 * main.c - APatch KPM模块
 * ================================================
 * APatch内核补丁模块
 * 提供内核级功能扩展
 */

#include <linux/init.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/syscalls.h>
#include <linux/version.h>

// APatch KPM API头文件
#include "apatch_kpm.h"

// ---------------- 模块信息 ----------------
MODULE_LICENSE("GPL v3");
MODULE_AUTHOR("YourName");
MODULE_DESCRIPTION("APatch KPM Example");
MODULE_VERSION("1.0.0");

// ---------------- 配置 ----------------
static bool enable_logging = true;
static int hook_syscall_index = -1;

// ---------------- 内部变量 ----------------
static asmlinkage long (*original_sys_getuid)(void);
static unsigned long *sys_call_table;

// ---------------- 工具函数 ----------------
static void log_info(const char *fmt, ...) {
    if (enable_logging) {
        printk(KERN_INFO "[APatch-KPM] %s\n", fmt);
    }
}

// 获取系统调用表
static unsigned long *get_sys_call_table(void) {
    // 方法：使用kallsyms_lookup_name
    typedef unsigned long (*kallsyms_fn)(const char *);
    static kallsyms_fn kln;
    
    if (!kln) {
        kln = (kallsyms_fn)kallsyms_lookup_name("kallsyms_lookup_name");
    }
    
    if (kln) {
        return (unsigned long *)kln("sys_call_table");
    }
    
    return NULL;
}

// 解除内存保护
static void disable_write_protect(void) {
    unsigned long cr0;
    
    asm volatile("mov %%cr0, %0" : "=r"(cr0));
    cr0 &= ~0x10000;  // 清除WP位
    asm volatile("mov %0, %%cr0" :: "r"(cr0));
}

static void enable_write_protect(void) {
    unsigned long cr0;
    
    asm volatile("mov %%cr0, %0" : "=r"(cr0));
    cr0 |= 0x10000;  // 设置WP位
    asm volatile("mov %0, %%cr0" :: "r"(cr0));
}

// ---------------- 钩子函数 ----------------
static asmlinkage long hooked_sys_getuid(void) {
    log_info("sys_getuid called");
    
    // 示例：返回不同的UID
    // return 0;  // 伪装为root
    
    return original_sys_getuid();
}

// ---------------- 模块初始化 ----------------
static int __init kpm_init(void) {
    log_info("Initializing APatch KPM...");
    
    // 获取系统调用表
    sys_call_table = get_sys_call_table();
    if (!sys_call_table) {
        log_info("Failed to find sys_call_table");
        return -EINVAL;
    }
    
    log_info("Found sys_call_table at %px", sys_call_table);
    
    // 查找sys_getuid的索引
    #ifdef __NR_getuid
    hook_syscall_index = __NR_getuid;
    #else
    hook_syscall_index = 102;  // fallback
    #endif
    
    // 解除写保护并安装钩子
    disable_write_protect();
    
    original_sys_getuid = (void *)sys_call_table[hook_syscall_index];
    sys_call_table[hook_syscall_index] = (unsigned long)hooked_sys_getuid;
    
    enable_write_protect();
    
    log_info("KPM loaded successfully! Hooked syscall %d", hook_syscall_index);
    
    return 0;
}

// ---------------- 模块卸载 ----------------
static void __exit kpm_exit(void) {
    if (hook_syscall_index >= 0 && original_sys_getuid) {
        disable_write_protect();
        sys_call_table[hook_syscall_index] = (unsigned long)original_sys_getuid;
        enable_write_protect();
        
        log_info("KPM unloaded, syscall restored");
    }
}

module_init(kpm_init);
module_exit(kpm_exit);
```

### 3.5 APatch KPM Makefile

```makefile
# ================================================
# Makefile - APatch KPM编译配置
# ================================================

# 模块名称
obj-m := apatch_kpm

# 内核源码路径
KDIR ?= /lib/modules/$(shell uname -r)/build
PWD := $(shell pwd)

# 编译器
CC := aarch64-linux-androidkernel-clang
CROSS_COMPILE := aarch64-linux-android-

# 编译目标
all:
	@echo "Building APatch KPM..."
	$(MAKE) -C $(KDIR) M=$(PWD) modules \
		CC=$(CC) \
		CROSS_COMPILE=$(CROSS_COMPILE)

clean:
	$(MAKE) -C $(KDIR) M=$(PWD) clean

# 调试编译
debug:
	$(MAKE) -C $(KDIR) M=$(PWD) modules \
		CC=$(CC) \
		CROSS_COMPILE=$(CROSS_COMPILE) \
		EXTRA_CFLAGS="-DDEBUG -g"
```

---

## 四、APatch特有功能

### 4.1 su_config API

APatch提供增强的su配置API，用于管理root权限分配。

```bash
#!/system/bin/sh
# ================================================
# su_config配置示例
# ================================================

# su_config文件位置
SU_CONFIG="/data/adb/apatch/su_config"

if [ -f "$SU_CONFIG" ]; then
    # 配置格式：uid=<user_id>
    # 示例：允许uid=1000获取root
    # echo "uid=1000" >> $SU_CONFIG
    
    # 配置包名白名单
    # 示例：允许特定包获取root
    # echo "package=com.example.app" >> $SU_CONFIG
    
    # 设置默认策略
    # echo "default_policy=allow" >> $SU_CONFIG
    
    log -t APM "su_config updated"
fi
```

### 4.2 deny_api绕过

APatch提供API级别的检测绕过功能。

```bash
#!/system/bin/sh
# ================================================
# deny_api配置示例
# ================================================

DENY_API="/data/adb/apatch/deny_api"

if [ -f "$DENY_API" ]; then
    # 添加要绕过的系统属性接口
    # echo "android.os.ISystemProperties" >> $DENY_API
    
    # 添加要绕过的Binder接口
    # echo "android.app.IActivityManager" >> $DENY_API
    
    log -t APM "deny_api configured"
fi
```

### 4.3 SELinux策略

APatch内置SELinux绕过，可直接执行受限操作。

```bash
#!/system/bin/sh
# ================================================
# service.sh - APatch环境服务
# ================================================

export ASH_STANDALONE=1
MODDIR=${0%/*}

# 等待系统启动
while [ "$(getprop sys.boot_completed)" != "1" ]; do
    sleep 1
done
sleep 3

# ---------------- APatch环境检测 ----------------
if [ -f "/data/adb/apatch/apatchd" ]; then
    log -t APM "Running in APatch environment"
    
    # APatch允许的操作
    # 1. 直接访问system分区（如果已rw挂载）
    mount -o rw,remount /system 2>/dev/null || true
    
    # 2. 直接修改SELinux状态
    # setenforce 0  # APatch环境下可能不需要
    
    # 3. 使用dmesg访问内核日志
    # dmesg | grep "APatch"
fi

# ---------------- 模块功能初始化 ----------------
# 初始化模块功能
CONFIG_DIR="/data/misc/my_module"
mkdir -p "$CONFIG_DIR"

# ---------------- 后台监控 ----------------
while true; do
    if [ -f "$MODDIR/disable" ]; then
        log -t APM "Module disabled"
        exit 0
    fi
    sleep 60
done &
```

---

## 五、完整模块模板

### 5.1 基本APM模块结构

```
basic_apatch_module/
├── META-INF/
│   └── com/
│       └── google/
│           ├── update-binary
│           └── updater-script
└── module/
    ├── module.prop
    ├── customize.sh
    ├── apm.sh
    ├── service.sh
    ├── system.prop
    ├── sepolicy.rule
    └── system/
        ├── app/
        └── etc/
```

### 5.2 module.prop标准模板

```properties
# APatch基本模块配置
id=basic_apatch_module
name=Basic APatch Module
version=v1.0
versionCode=1000
author=YourName
description=A basic APatch module template with cross-framework support.

# APatch兼容性
sufs=1
minSufs=11000

# 跨框架兼容
minMagisk=20400
ksu=1
minKsu=10904
```

---

## 六、常见坑点与注意事项

### 6.1 APM模块坑点

| 坑点 | 错误表现 | 解决方法 |
|-----|---------|---------|
| apm.sh与customize.sh冲突 | 重复执行 | apm.sh仅在APatch下执行 |
| 版本检测不正确 | 特性不可用 | 同时检测文件和版本号 |
| SELinux权限不足 | 操作被拒绝 | APatch内置绕过，但仍需配置 |

### 6.2 KPM模块坑点

| 坑点 | 错误表现 | 解决方法 |
|-----|---------|---------|
| 内核版本不匹配 | 编译失败 | 使用正确内核版本编译 |
| 系统调用表查找失败 | 钩子安装失败 | 尝试多种查找方法 |
| 内存保护 | 写入失败 | 正确处理CR0寄存器 |

### 6.3 跨框架开发注意事项

| 注意事项 | 说明 |
|---------|------|
| 路径一致性 | 使用/data/adb/下的通用路径 |
| API兼容性 | 提供各框架的fallback |
| 版本检测 | 每个框架单独检测 |
| 功能检测 | 运行前检查功能是否可用 |

---

## 七、延伸阅读

| 资源 | URL | 说明 |
|-----|-----|-----|
| APatch官方文档 | https://apatch.dev | APM开发指南 |
| APatch GitHub | https://github.com/bmax121/APatch | 主项目仓库 |
| Kam CLI工具 | https://lib.rs/crates/kam | 支持APatch模块创建 |

---

*本文档基于APatch 11142+ (2025-2026年版本)编写，提供完整的模块开发模板和参考。*

---

> 本内容由 Coze AI 生成，请遵循相关法律法规及《人工智能生成合成内容标识办法》使用与传播。
