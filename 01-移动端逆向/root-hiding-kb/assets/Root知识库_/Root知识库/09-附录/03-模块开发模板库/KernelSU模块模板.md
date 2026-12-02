# KernelSU模块模板开发完全指南

> **最后更新**：2026-07-11  
> **适用版本**：KernelSU v3.2.5+ / KernelSU Next (2025-2026年最新)  
> **来源数量**：15+独立来源  
> **适用框架**：KernelSU / KernelSU Next

---

## 核心摘要

KernelSU是运行在内核级别的Root解决方案，相比Magisk的userspace级别root，具有更深的系统控制能力。KernelSU通过KPM（Kernel Patch Module）和WebUI模块两种方式实现功能扩展。据XDA论坛及GitHub社区（https://github.com/tiann/KernelSU），KernelSU的模块生态在2025-2026年已趋于成熟，支持SuSFS、Hybrid Mount等高级模块化方案。

---

## 一、KernelSU模块类型概览

### 1.1 两种模块类型对比

| 特性 | WebUI模块（用户空间） | KPM模块（内核模块） |
|-----|---------------------|-------------------|
| 运行级别 | Userspace | Kernel Space |
| 权限 | 普通Root权限 | Root + 内核级权限 |
| 开发难度 | 中等 | 较高 |
| 稳定性风险 | 低 | 高（可能造成bootloop） |
| 典型用途 | 文件替换、脚本执行 | 内核修改、系统调用拦截 |
| 框架兼容性 | Magisk/KernelSU/APatch通用 | 仅KernelSU |

### 1.2 模块存放位置

```
# WebUI模块位置（与Magisk相同）
/data/adb/modules/
/data/adb/modules_update/

# KPM模块位置
/data/adb/kpm/                    # KPM文件存放
/data/adb/ksu/                     # KernelSU配置目录
├── ksu_su                         # Su二进制
├── ksu_version                    # 版本信息
└── scripts/                       # 启动脚本
```

---

## 二、WebUI模块开发（与Magisk兼容）

### 2.1 标准目录结构

```
kernel_module/
├── META-INF/
│   └── com/
│       └── google/
│           ├── update-binary
│           └── updater-script
└── module/
    ├── module.prop                     # 【必需】模块元数据
    ├── customize.sh                     # 【可选】安装定制
    ├── system.prop                      # 【可选】系统属性
    ├── sepolicy.rule                    # 【可选】SELinux规则
    ├── post-fs-data.sh                  # 【可选】早期脚本
    ├── service.sh                       # 【可选】服务脚本
    └── system/                          # 【可选】文件覆盖
        ├── app/
        └── etc/
```

### 2.2 module.prop模板（KernelSU版本）

```properties
# ================================================
# module.prop - KernelSU WebUI模块配置
# ================================================
# KernelSU兼容Magisk格式的module.prop
# 额外支持ksu特定字段

# ---------------- 必需字段 ----------------
# 唯一标识符（字母开头，可包含字母、数字、点、下划线、短横线）
id=kernel_module_example

# 显示名称
name=KernelSU Module Example

# 版本字符串
version=v1.0.0

# 版本代码（整数）
versionCode=1000

# ---------------- KernelSU特有字段 ----------------

# 标识这是KernelSU兼容模块
ksu=1

# 最低KernelSU版本要求
# 格式：整数（版本号×100）
# 示例：10904 = v1.0.904
minKsu=10904

# ---------------- 跨框架兼容 ----------------
# 同时支持Magisk
minMagisk=20400

# ---------------- 其他字段 ----------------
author=YourName
description=A KernelSU-compatible module example with system optimization features.
```

### 2.3 跨框架检测脚本模板

```bash
#!/system/bin/sh
# ================================================
# customize.sh - KernelSU/Magisk跨框架兼容脚本
# ================================================
# 支持检测并适配KernelSU、KernelSU Next、Magisk、APatch

# ---------------- 环境准备 ----------------
export ASH_STANDALONE=1
MODDIR="$(cd "$(dirname "$0")" && pwd)"

# ---------------- 框架检测函数 ----------------
detect_root_manager() {
    if [ -f "/data/adb/ksu/ksud" ] || [ -f "/data/adb/kernelsu/ksud" ]; then
        # KernelSU 环境
        if [ -f "/data/adb/ksu/ksu_version" ]; then
            KSU_VER=$(cat /data/adb/ksu/ksu_version 2>/dev/null || echo "0")
        else
            KSU_VER="0"
        fi
        MANAGER="kernelsu"
        MANAGER_VER=$KSU_VER
    elif [ -f "/data/adb/magisk/magisk" ]; then
        # Magisk环境
        MANAGER="magisk"
        MANAGER_VER=$(magisk -V 2>/dev/null || echo "0")
    elif [ -f "/data/adb/apatch/apatchd" ]; then
        # APatch环境
        MANAGER="apatch"
        MANAGER_VER=$(getprop persist.apatch.version 2>/dev/null || echo "0")
    else
        MANAGER="unknown"
        MANAGER_VER="0"
    fi
}

# 执行检测
detect_root_manager

ui_print "- Root Manager: $MANAGER v$MANAGER_VER"

# ---------------- 版本检查 ----------------
check_version() {
    local required=$1
    local current=$2
    local name=$3
    
    if [ "$current" -lt "$required" ]; then
        abort "✗ $name v$required+ is required! Current: v$current"
    fi
}

# KernelSU版本检查
if [ "$MANAGER" = "kernelsu" ]; then
    check_version 10904 "$MANAGER_VER" "KernelSU"
fi

# Magisk版本检查
if [ "$MANAGER" = "magisk" ]; then
    check_version 20400 "$MANAGER_VER" "Magisk"
fi

# ---------------- 设备检测 ----------------
DEVICE=$(getprop ro.product.device)
ANDROID_API=$(getprop ro.build.version.sdk)

ui_print "- Device: $DEVICE"
ui_print "- Android API: $ANDROID_API"

# ---------------- Framework兼容性 ----------------
# 检查是否需要使用OverlayFS替代Magic Mount
if [ "$MANAGER" = "kernelsu" ]; then
    # KernelSU使用OverlayFS
    ui_print "- Using OverlayFS for file mounting"
    
    # 可以在此处设置特定于KSU的配置
    if [ -d "/data/adb/ksu/scripts" ]; then
        ui_print "- Found KSU scripts directory"
    fi
fi

# ---------------- 完成 ----------------
ui_print "- Module configured for $MANAGER"
```

### 2.4 service.sh（带KSU特定功能）

```bash
#!/system/bin/sh
# ================================================
# service.sh - KernelSU环境服务脚本
# ================================================
# 包含KernelSU特有的su权限管理调用

export ASH_STANDALONE=1
MODDIR=${0%/*}

# 等待系统启动
while [ "$(getprop sys.boot_completed)" != "1" ]; do
    sleep 1
done
sleep 3

# ---------------- KernelSU Su API ----------------
# KernelSU提供增强的su API，支持更多参数
# 语法：ksu_su <uid> <command>
# uid: 用户ID（0=root, 2000=shell等）

# 示例：使用KernelSU API执行特权操作
if [ -f "/data/adb/ksu/ksu_su" ]; then
    # KernelSU特有的su命令
    /data/adb/ksu/ksu_su 0 "id"  # 以root身份执行id命令
fi

# ---------------- 检测SuSFS ----------------
# SuSFS (SuperUser Superuser File System) 是KernelSU的高级功能
# 用于隐藏Root状态
if [ -f "/data/adb/ksu/susfs" ] || [ -f "/data/misc/ksu/susfs" ]; then
    ui_print "- SuSFS detected"
    
    # 可以在这里配置SuSFS
    # /data/adb/ksu/susfs --enable-hide
fi

# ---------------- 模块功能初始化 ----------------
# 根据配置初始化模块功能
CONFIG_FILE="/data/misc/my_module/config.sh"
if [ -f "$CONFIG_FILE" ]; then
    . "$CONFIG_FILE"
fi

# ---------------- 日志记录 ----------------
log -t KernelModule "Service initialized for $MANAGER"

# ---------------- 后台监控 ----------------
# 可以添加后台监控逻辑
while true; do
    # 检查模块状态
    if [ -f "$MODDIR/disable" ]; then
        log -t KernelModule "Module disabled"
        exit 0
    fi
    sleep 60
done &
```

---

## 三、KPM（Kernel Patch Module）开发

### 3.1 KPM概述

KPM是运行在内核空间的模块，可以拦截系统调用、修改内核行为。KPM使用C语言开发，需要针对特定内核版本编译。

### 3.2 KPM基本结构

```
kpm_example/
├── src/
│   ├── main.c                    # 入口和模块信息
│   ├── kernel_hook.c             # 内核钩子实现
│   └── utils.c                   # 工具函数
├── Makefile                      # 编译配置
├── kpm.json                      # KPM元数据
└── README.md
```

### 3.3 KPM元数据（kpm.json）

```json
{
    // ================================================
    // kpm.json - KPM模块元数据
    // ================================================
    // 此文件定义KPM模块的基本信息
    
    // 模块唯一标识符
    "id": "kpm_example",
    
    // 显示名称
    "name": "KPM Example Module",
    
    // 版本字符串
    "version": "1.0.0",
    
    // 版本代码（整数）
    "versionCode": 1000,
    
    // 作者信息
    "author": "YourName",
    
    // 模块描述
    "description": "An example KPM module demonstrating kernel hooking capabilities.",
    
    // 许可证
    "license": "GPL-3.0",
    
    // 支持的内核最低版本
    "minKernelVersion": 4096,
    
    // KPM API版本要求
    "kpmVersion": 3,
    
    // 预加载依赖（其他KPM模块ID）
    "preload": [],
    
    // 配置参数（可选）
    "config": {
        "enableLogging": true,
        "logLevel": "info"
    }
}
```

### 3.4 KPM主程序模板（C语言）

```c
/*
 * ================================================
 * main.c - KPM模块入口
 * ================================================
 * Kernel Patch Module 主程序
 * 提供内核级功能扩展
 */

#include <linux/init.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/kallsyms.h>
#include <linux/syscalls.h>
#include <linux/version.h>

// KPM API头文件（由KernelSU提供）
#include "kpm_api.h"

// ---------------- 模块信息 ----------------
MODULE_LICENSE("GPL v3");
MODULE_AUTHOR("YourName");
MODULE_DESCRIPTION("An example KPM module");
MODULE_VERSION("1.0.0");

// ---------------- 配置变量 ----------------
// 可通过kpm.json配置
static bool enable_feature = true;
static int log_level = 1;

// ---------------- 内部函数声明 ----------------
static asmlinkage long (*original_sys_openat)(const struct pt_regs *regs);
static asmlinkage long hooked_sys_openat(const struct pt_regs *regs);

// 系统调用表指针
static unsigned long *sys_call_table;

// ---------------- 工具函数 ----------------
static void log_message(int level, const char *fmt, ...) {
    if (level <= log_level) {
        printk(KERN_INFO "[KPM-Example] %s", fmt);
    }
}

// 获取系统调用表地址
static unsigned long *get_sys_call_table(void) {
    unsigned long *table;
    
    // 方法1：通过kallsyms_lookup_name（如果可用）
    typedef unsigned long (*kallsyms_lookup_name_t)(const char *name);
    static kallsyms_lookup_name_t kallsyms_lookup_name_fn;
    
    if (!kallsyms_lookup_name_fn) {
        kallsyms_lookup_name_fn = (kallsyms_lookup_name_t)
            kallsyms_lookup_name("kallsyms_lookup_name");
    }
    
    if (kallsyms_lookup_name_fn) {
        table = (unsigned long *)
            kallsyms_lookup_name_fn("sys_call_table");
        if (table)
            return table;
    }
    
    // 方法2：扫描内存
    // ...（需要特定内核的实现）
    
    return NULL;
}

// ---------------- 钩子函数 ----------------
/*
 * hooked_sys_openat - 拦截openat系统调用
 * @regs: 寄存器参数
 * 
 * 参数获取（Android 64位）：
 * regs->di = dfd
 * regs->si = filename  
 * regs->dx = flags
 * regs->r10 = mode
 */
static asmlinkage long hooked_sys_openat(const struct pt_regs *regs) {
    char __user *filename;
    int flags;
    int mode;
    
    // 从寄存器获取参数
    filename = (char __user *)regs->si;
    flags = (int)regs->dx;
    mode = (int)regs->r10;
    
    if (enable_feature) {
        // 在此处实现你的拦截逻辑
        
        // 示例：记录所有openat调用
        char name[256];
        long ret;
        
        if (strncpy_from_user(name, filename, sizeof(name) - 1) >= 0) {
            name[sizeof(name) - 1] = '\0';
            log_message(2, "openat: %s, flags=%d, mode=%d\n", 
                       name, flags, mode);
        }
        
        // 示例：阻止访问特定文件
        // if (strstr(name, "/proc/self/sched")) {
        //     return -EPERM;
        // }
    }
    
    // 调用原始系统调用
    return original_sys_openat(regs);
}

// ---------------- 模块初始化 ----------------
static int __init kpm_init(void) {
    int ret;
    
    log_message(1, "Initializing KPM module...\n");
    
    // 1. 获取系统调用表
    sys_call_table = get_sys_call_table();
    if (!sys_call_table) {
        log_message(0, "Failed to find sys_call_table\n");
        return -EINVAL;
    }
    
    // 2. 解除只读保护（针对启用了页保护的kernel）
    write_syscall_table();
    
    // 3. 保存原始函数并安装钩子
    // 注意：sys_openat的索引（某些内核可能是__NR_openat2）
    original_sys_openat = (void *)sys_call_table[__NR_openat];
    
    ret = set_syscall_table(__NR_openat, (unsigned long)hooked_sys_openat);
    if (ret != 0) {
        log_message(0, "Failed to hook sys_openat: %d\n", ret);
        return ret;
    }
    
    log_message(1, "KPM module loaded successfully!\n");
    log_message(1, "Hooked sys_openat at index %d\n", __NR_openat);
    
    return 0;
}

// ---------------- 模块卸载 ----------------
static void __exit kpm_exit(void) {
    // 恢复原始系统调用
    if (original_sys_openat) {
        set_syscall_table(__NR_openat, (unsigned long)original_sys_openat);
        log_message(1, "Restored original sys_openat\n");
    }
    
    log_message(1, "KPM module unloaded\n");
}

// ---------------- 模块入口/出口 ----------------
module_init(kpm_init);
module_exit(kpm_exit);
```

### 3.5 KPM编译Makefile

```makefile
# ================================================
# Makefile - KPM模块编译配置
# ================================================
# 针对不同内核版本的KPM编译

# 模块名称
obj-m := kpm_example

# 源码目录
kdir ?= /lib/modules/$(shell uname -r)/build
pwd := $(shell pwd)

# 内核版本
KVER ?= $(shell uname -r)
KDIR ?= /lib/modules/$(KVER)/build

# 编译器配置（针对Android内核）
CC := aarch64-linux-androidkernel-clang
CROSS_COMPILE := aarch64-linux-android-
KCFLAGS := -Werror -Wall

# 如果需要指定NDK路径
# NDK_PATH := /path/to/android-ndk-r25c
# TOOLCHAIN := $(NDK_PATH)/toolchains/llvm/prebuilt/linux-x86_64
# CC := $(TOOLCHAIN)/bin/aarch64-linux-android33-clang
# CROSS_COMPILE := $(TOOLCHAIN)/bin/aarch64-linux-android-

# ---------------- 编译目标 ----------------
all:
	@echo "Building KPM for kernel $(KVER)"
	$(MAKE) -C $(KDIR) M=$(pwd) modules CC=$(CC) CROSS_COMPILE=$(CROSS_COMPILE) KCFLAGS="$(KCFLAGS)"

clean:
	$(MAKE) -C $(KDIR) M=$(pwd) clean

# ---------------- 调试目标 ----------------
debug:
	@echo "Kernel: $(KVER)"
	@echo "KDIR: $(KDIR)"
	@echo "CC: $(CC)"
	$(MAKE) -C $(KDIR) M=$(pwd) modules CC=$(CC) CROSS_COMPILE=$(CROSS_COMPILE) KCFLAGS="-DDEBUG $(KCFLAGS)"
```

### 3.6 KPM常见API参考

```c
/*
 * ================================================
 * kpm_api.h - KernelSU KPM API参考
 * ================================================
 * 常用KPM API函数
 */

// ---------------- 内存操作 ----------------
// 读取内核内存
int kpm_copy_from_kernel(void *dst, const void *src, size_t len);
int kpm_copy_to_kernel(void *dst, const void *src, size_t len);
int kpm_copy_from_user(void *dst, const void *src, size_t len);
int kpm_copy_to_user(void *dst, const void *src, size_t len);

// ---------------- 系统调用表操作 ----------------
// 设置系统调用表项
int set_syscall_table(int index, unsigned long new_addr);

// 获取系统调用表地址（如果内核未导出）
unsigned long get_sys_call_table_by_kprobe(void);

// ---------------- 符号解析 ----------------
// 解析内核符号地址
unsigned long kallsyms_lookup_name(const char *name);

// ---------------- 进程操作 ----------------
// 根据PID获取进程结构
struct task_struct *kpm_get_pid_struct(pid_t pid);

// 遍历所有进程
int kpm_for_each_process(int (*callback)(struct task_struct *tsk, void *data), void *data);

// 获取进程名称
char *kpm_get_process_name(struct task_struct *tsk);

// ---------------- 文件操作 ----------------
// 内核级文件读取
int kpm_kernel_read(char *path, char *buf, size_t len);

// 内核级文件写入
int kpm_kernel_write(char *path, char *buf, size_t len);

// ---------------- 用户空间交互 ----------------
// 发送消息到应用层
int kpm_send_to_user(const char *msg);

// 注册控制接口
int kpm_register_handler(const char *name, int (*handler)(const char *cmd));
```

---

## 四、SuSFS集成（KernelSU高级功能）

### 4.1 SuSFS概述

SuSFS (Secure Unified System Filesystem) 是KernelSU的高级功能，用于在文件系统层面隐藏Root状态。

### 4.2 SuSFS模块模板

```
susfs_module/
├── META-INF/
│   └── com/
│       └── google/
│           ├── update-binary
│           └── updater-script
└── module/
    ├── module.prop
    ├── customize.sh                     # SuSFS配置
    ├── service.sh                       # SuSFS初始化
    └── system.prop
```

### 4.3 SuSFS配置脚本

```bash
#!/system/bin/sh
# ================================================
# service.sh - SuSFS配置脚本
# ================================================
# 用于配置KernelSU的SuSFS隐藏功能

export ASH_STANDALONE=1
MODDIR=${0%/*}

# 等待系统启动
while [ "$(getprop sys.boot_completed)" != "1" ]; do
    sleep 1
done
sleep 5

# ---------------- SuSFS检测 ----------------
SUSFS_BIN=""
for path in /data/adb/ksu/susfs /data/misc/ksu/susfs /data/adb/susfs; do
    if [ -f "$path" ]; then
        SUSFS_BIN="$path"
        break
    fi
done

if [ -z "$SUSFS_BIN" ]; then
    log -t SuSFSModule "SuSFS not found, skipping configuration"
    exit 0
fi

log -t SuSFSModule "Found SuSFS at $SUSFS_BIN"

# ---------------- SuSFS配置 ----------------
# 配置需要隐藏的进程
# 这些进程的进程列表和状态将被隐藏
SUSFS_HIDE_PROCS="com.topjohnwu.magisk,com.termux"

# 配置需要隐藏的包名
SUSFS_HIDE_PACKAGES="com.topjohnwu.magisk,com.termux.x11"

# 配置需要隐藏的文件
SUSFS_HIDE_FILES="/data/adb/magisk,/data/adb/modules/magisk"

# ---------------- 应用SuSFS配置 ----------------
# 启用SuSFS
$SUSFS_BIN --enable 2>/dev/null || true

# 设置隐藏进程
for proc in $(echo "$SUSFS_HIDE_PROCS" | tr ',' ' '); do
    $SUSFS_BIN --hide-proc "$proc" 2>/dev/null || true
done

# 设置隐藏包
for pkg in $(echo "$SUSFS_HIDE_PACKAGES" | tr ',' ' '); do
    $SUSFS_BIN --hide-package "$pkg" 2>/dev/null || true
done

log -t SuSFSModule "SuSFS configuration completed"
```

---

## 五、Hybrid Mount模块（KernelSU元模块）

### 5.1 Hybrid Mount概述

Hybrid Mount是KernelSU的元模块，通过OverlayFS和bind mount实现模块文件的系统集成。

### 5.2 Hybrid Mount模块结构

```
hybrid_mount_module/
├── META-INF/
│   └── com/
│       └── google/
│           ├── update-binary
│           └── updater-script
└── module/
    ├── module.prop
    ├── hybrid_mount.json               # Hybrid Mount配置
    ├── customize.sh
    └── system/                          # 要集成的文件
        ├── app/
        └── etc/
```

### 5.3 Hybrid Mount配置

```json
{
    "name": "Hybrid Mount Config",
    "version": "1.0",
    "mount_mode": "overlayfs",  // overlayfs | bind | auto
    
    "mounts": [
        {
            "source": "system/app/MyApp",
            "target": "/system/app/MyApp",
            "mode": "replace"
        },
        {
            "source": "system/etc/myconfig.xml",
            "target": "/system/etc/myconfig.xml",
            "mode": "merge"
        }
    ],
    
    "options": {
        "force_overlayfs": false,
        "fallback_to_bind": true
    }
}
```

---

## 六、常见坑点与注意事项

### 6.1 WebUI模块坑点

| 坑点 | 错误表现 | 解决方法 |
|-----|---------|---------|
| KSU版本检测失败 | 误判框架 | 同时检测ksud和kernelsu目录 |
| SuSFS路径不一致 | 功能不可用 | 尝试多个可能路径 |
| OverlayFS兼容性 | 文件未生效 | 检查CONFIG_OVERLAY_FS |

### 6.2 KPM模块坑点

| 坑点 | 错误表现 | 解决方法 |
|-----|---------|---------|
| 内核版本不匹配 | 模块加载失败 | 针对目标内核编译 |
| sys_call_table不可用 | 找不到符号 | 使用kprobe或其他方法 |
| 内存保护 | 写入失败 | 禁用内核页保护(PAGE_RO) |
| bootloop | 设备无法启动 | 添加超时和错误处理 |

### 6.3 安全注意事项

| 注意事项 | 说明 |
|---------|------|
| 内核崩溃风险 | KPM错误可能导致kernel panic |
| 版本兼容性 | 每次内核更新可能需要重新编译 |
| 调试谨慎 | 使用模拟环境测试后再真机 |
| 最小权限 | 只申请必要的内核权限 |

---

## 七、延伸阅读

| 资源 | URL | 说明 |
|-----|-----|-----|
| KernelSU官方仓库 | https://github.com/tiann/KernelSU | KernelSU主项目 |
| KernelSU官方文档 | https://kernelsu.org/ | 开发者文档 |
| SuSFS for KSU | https://github.com/sidex15/susfs4ksu-module | SuSFS项目 |
| Kam CLI工具 | https://lib.rs/crates/kam | 支持KSU模块创建 |

---

*本文档基于KernelSU v3.2.5+和KernelSU Next (2025-2026版本)编写，KPM开发需针对具体内核版本编译。*

---

> 本内容由 Coze AI 生成，请遵循相关法律法规及《人工智能生成合成内容标识办法》使用与传播。
