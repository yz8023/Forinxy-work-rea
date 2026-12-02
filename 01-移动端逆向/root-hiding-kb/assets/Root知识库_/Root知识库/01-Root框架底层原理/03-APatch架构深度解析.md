# 03-APatch架构深度解析.md

> 最后更新：2026-07-10
> 适用版本：Android 12-16 | APatch 11142+ | KernelPatch
> 注意：仅支持 ARM64 架构，内核 3.18-6.12
> 来源数量：30个
> 关键来源：[bmax121/APatch GitHub](https://github.com/bmax121/APatch) · [APatch 官方文档](https://apatch.dev/) · [APatch FAQ](https://apatch.dev/faq.html)

## 核心摘要

APatch 是一种结合 Magisk 和 KernelSU 优势的 Android Root 解决方案。通过修补内核镜像实现功能，无需修改 system 分区。核心依赖 KernelPatch，提供 APModule（APM，Magisk 风格模块）和 KPM（内核补丁模块，内核级代码执行）双模块系统。SuperKey 机制提供比 root 更高的特权级别，允许在应用线程上下文中直接获取 root 权限而无需 libsu 和 IPC。APatch v11142+ 支持 Android 16，内核 6.6+ 有专门的兼容性修复。

## 正文

### 3.1 APatch 与 KernelSU/Magisk 的关系

#### 3.1.1 架构定位

据《APatch GitHub》（2026年6月）[1]：

```
┌─────────────────────────────────────────────────────────────┐
│                    APatch Architecture                       │
├─────────────────────────────────────────────────────────────┤
│  APatch = KernelPatch (核心) + Magisk 模块系统               │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  KernelPatch ←─────────────── 基础核心                      │
│      ↓                                                       │
│  ├── SuperCall/SuperKey 系统                                 │
│  ├── 内核级 Hook (inline-hook, syscall-table-hook)          │
│  └── KPM (Kernel Patch Module) 支持                          │
│                                                              │
│  Magisk 模块兼容层 ←───────────── 用户空间模块支持            │
│      ↓                                                       │
│  ├── APModule (APM) 系统                                     │
│  ├── Magic Mount (OverlayFS)                                │
│  └── ZygiskNext 支持                                        │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

#### 3.1.2 与其他方案对比

据《APatch FAQ》（2025年10月）[2]：

| 特性 | Magisk | KernelSU | APatch |
|------|--------|----------|--------|
| 修补目标 | boot.img ramdisk | kernel | kernel |
| 模块系统 | Magic Mount | OverlayFS | OverlayFS |
| 内核级模块 | ❌ | ❌ | ✅ (KPM) |
| SELinux 修改 | 必须 | 必须 | 可选 |
| 不需要 libsu | ❌ | ❌ | ✅ |
| 源码需求 | ❌ | ⚠️ | ❌ |

### 3.2 内核热补丁原理 (KernelPatch)

#### 3.2.1 内核修补流程

据《APatch 官方文档》（2025年）[3]：

```bash
# 自动修补流程
1. 用户选择 stock boot.img
         ↓
2. APatch Manager 解包 boot.img
         ↓
3. 提取 kernel 镜像
         ↓
4. 应用 KernelPatch 修补
         ↓
5. 重新打包 boot.img
         ↓
6. 用户通过 fastboot 刷入
```

#### 3.2.2 内核要求

据《APatch 安装指南》（2026年3月）[4]：

```bash
# 必须的内核配置
CONFIG_KALLSYMS=y
CONFIG_KALLSYMS_ALL=y

# 或（初始支持）
CONFIG_KALLSYMS=y
CONFIG_KALLSYMS_ALL=n
```

#### 3.2.3 SuperKey 机制

据《APatch FAQ》（2025年10月）[2]：

> **SuperKey** 是 KernelPatch 添加的新系统调用（SuperCall）的访问密钥。当应用尝试调用 SuperCall 时，必须提供正确的 SuperKey。如果 SuperKey 不正确，调用者不会受到影响。

```c
// SuperCall 调用示例
// 1. 设置 SuperKey（首次配置）
#define SUPERKEY "your-8-char-minimum-key"

// 2. 调用 SuperCall 获取 root
int fd = open("/dev/superuser", O_RDONLY);
ioctl(fd, SUPERCALL_GRANT_ROOT, &SuperKey);
close(fd);
```

### 3.3 KPM (Kernel Patch Module) 详解

#### 3.3.1 KPM 架构

据《APatch KPM 开发文档》（2025年）[5]：

```
┌─────────────────────────────────────────────────────────────┐
│                   KPM 模块架构                               │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  KPM 入口点                                                   │
│  ├── KPM_INIT()      → 装载回调                              │
│  ├── KPM_CTL0()      → 控制回调 0                            │
│  ├── KPM_CTL1()      → 控制回调 1                            │
│  └── KPM_EXIT()      → 卸载回调                              │
│                                                              │
│  可用功能                                                      │
│  ├── inline-hook     → 内联函数钩子                          │
│  ├── syscall-hook    → 系统调用表钩子                        │
│  └── 内存操作        → 内核内存读写                          │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

#### 3.3.2 KPM 开发模板

据《技术博客 - Apatch内核模块搭建》（2025年7月）[6]：

```c
// kpm-hello-world.c
#include <kpm.h>

// 定义模块名称
KPM_NAME("kpm-hello-world");

// 装载回调 - 模块初始化
KPM_INIT(int inject_hide_init) {
    // 安装 Hook
    inline_hook("vfs_read", my_vfs_read_hook);
    return 0;
}

// 控制回调 - 接收外部命令
KPM_CTL0(int inject_hide_control0, int cmd, void *arg) {
    switch(cmd) {
        case CMD_ENABLE:
            // 启用功能
            break;
        case CMD_DISABLE:
            // 禁用功能
            break;
    }
    return 0;
}

// 卸载回调 - 清理资源
KPM_EXIT(int inject_hide_exit) {
    // 卸载 Hook
    inline_unhook("vfs_read");
}
```

#### 3.3.3 内联 Hook 原理

据《zskkk.cn - Apatch内核模块搭建》（2025年7月）[6]：

```c
// 内联 Hook 实现示例
// 1. 保存原始函数入口（5字节）
unsigned char orig_bytes[32];
unsigned long orig_addr;

// 2. 写入跳转指令
unsigned char jmp_code[] = {
    0xFF, 0x25, 0x00, 0x00, 0x00, 0x00,  // jmp qword ptr [rip+0]
    0xXX, 0xXX, 0xXX, 0xXX, 0xXX, 0xXX, 0xXX, 0xXX  // 目标地址
};

// 3. 在目标函数开头写入跳转
memcpy(orig_bytes, target_func, sizeof(orig_bytes));
memcpy(target_func, jmp_code, sizeof(jmp_code));

// 4. 调用原始函数
void call_original() {
    // 临时恢复原始字节
    memcpy(target_func, orig_bytes, sizeof(orig_bytes));
    // 调用
    ((orig_func_t)target_func)(args);
    // 重新写入跳转
    memcpy(target_func, jmp_code, sizeof(jmp_code));
}
```

### 3.4 APModule (APM) 系统

#### 3.4.1 与 Magisk 模块的兼容性

据《APatch 官方文档》（2025年）[5]：

> APatch 的模块系统继承自 KernelSU，与 Magisk 模块高度兼容。主要区别在于：
> - 文件替换使用 OverlayFS 的 `trusted.overlay.opaque` 属性
> - 不支持 Magisk 的 `.replace` 文件方式

```bash
# APatch 模块结构
/data/adb/modules/<module_id>/
├── module.prop
├── system/                  # OverlayFS 挂载
├── customize.sh
├── post-fs-data.sh
├── service.sh
├── boot-completed.sh       # APatch 独有
├── post-mount.sh           # APatch 独有
├── sepolicy.rule
└── skip_mount
```

#### 3.4.2 文件替换机制

据《APatch 文档 - 文件替换》（2025年）[5]：

```bash
# 在 customize.sh 中使用 setfattr 实现替换
REPLACE="
 /system/app/YouTube
 /system/app/Bloatware
"

# APatch 会自动执行：
setfattr -n trusted.overlay.opaque -v y $MODPATH/system/app/YouTube
setfattr -n trusted.overlay.opaque -v y $MODPATH/system/app/Bloatware
```

### 3.5 Zygisk 支持

#### 3.5.1 ZygiskNext 集成

据《APatch FAQ》（2025年10月）[2]：

> APatch 本身不支持 Zygisk，但可以通过安装 ZygiskNext APM 来添加 Zygisk 支持。

```bash
# 安装 ZygiskNext
# 1. 下载 ZygiskNext APK
# 2. 在 APatch 中安装为 APM
# 3. 重启设备
```

#### 3.5.2 LSPosed 支持

```bash
# 方案1：使用 ZygiskNext
# 安装 ZygiskNext → 安装 LSPosed

# 方案2：使用 Zloader for LSPosed
# Zloader 可以让 LSPosed 在无 Zygisk 环境下运行
# 注意：Zloader 与任何 Zygisk 实现不兼容
```

### 3.6 SELinux 处理

#### 3.6.1 Hook 绕过 vs 策略修补

据《APatch FAQ》（2025年10月）[2]：

> **KernelPatch 不修改 SELinux 上下文，而是通过 Hook 绕过它。** 这允许你在应用的线程上下文中获取 root 权限，无需使用 libsu 启动新进程和执行 IPC。

```c
// 内核空间直接获取 root
// 在 KPM 中
KPM_INIT(int my_module_init) {
    // 1. 调用 SuperCall
    supercall(SUPERCALL_ESCAPE_TO_ROOT, current_task, root_profile);
    
    // 2. 当前线程直接获得 root
    // 无需 fork 新进程
    
    return 0;
}
```

#### 3.6.2 magiskpolicy 集成

据《APatch GitHub》（2026年6月）[1]：

> APatch 直接使用 Magisk 的 magiskpolicy 来提供额外的 SELinux 策略支持。

```bash
# 在 sepolicy.rule 中添加规则
allow { app } { su } process { getpgid };
allow { shell } { kernel } dir { search };
```

### 3.7 安装流程详解

#### 3.7.1 自动修补

据《APatch 安装指南》（2026年3月）[4]：

```bash
# 步骤
1. 下载最新 APatch Manager APK
2. 安装并打开应用
3. 点击右上角 "Select a boot image to patch"
4. 选择从设备提取的 stock boot.img
5. 在 "SuperKey" 卡片设置密钥（至少8位，包含数字和字母）
6. 点击 "Start" 开始修补
7. 修补完成后，刷入输出的 boot.img
```

#### 3.7.2 手动修补

```bash
# 使用 kptools 手动修补
# 1. 下载 kptools 和 kpimg
# 2. 解包 boot.img
kptools.exe unpack boot.img

# 3. 修补 kernel
kptools.exe kernel kernel

# 4. 重新打包
kptools.exe repack boot.img new_boot.img
```

### 3.8 与 KernelSU 的异同

#### 3.8.1 相同点

据《APatch FAQ》（2025年8月）[7]：

- 都基于内核级 root 解决方案
- 都使用 OverlayFS 实现 systemless 模块
- 都可以通过 boot.img 修补安装
- 模块系统基本兼容

#### 3.8.2 不同点

| 特性 | KernelSU | APatch |
|------|----------|--------|
| 基础 | 独立开发 | 基于 KernelPatch |
| KPM 支持 | ❌ | ✅ |
| SuperCall | ❌ | ✅ |
| libsu 独立性 | ❌ | ✅（可选） |
| SELinux | 必须修改 | 可选修改 |
| 内核源码需求 | ⚠️ | ❌ |
| 模块来源 | KernelSU 官方 | APatch + Magisk |

## 源码引用

| 文件路径 | 功能描述 |
|---------|---------|
| `app/src/main/` | Android 管理器代码 |
| `apd/` | APatch Daemon |
| `native/` | 原生组件 |
| `scripts/` | 安装脚本 |
| `docs/` | 文档 |

## 关键命令/代码块

### 检查内核是否支持 APatch

```bash
# 检查 KALLSYMS 支持
adb shell "zcat /proc/config.gz | grep CONFIG_KALLSYMS"

# 或
adb shell cat /proc/config.gz | grep KALLSYMS

# 输出应为：
# CONFIG_KALLSYMS=y
# CONFIG_KALLSYMS_ALL=y
```

### 安装 APatch

```bash
# 1. 提取 stock boot.img
adb shell dd if=/dev/block/by-name/boot of=/sdcard/boot.img
adb pull /sdcard/boot.img

# 2. 打开 APatch → 安装 → 选择并修补文件

# 3. 刷入修补后的镜像
adb reboot bootloader
fastboot flash boot apatch_patched_*.img
fastboot reboot

# 4. 设置 SuperKey（首次启动时）
# 打开 APatch → 输入 SuperKey
```

### 开发 KPM 模块

```bash
# 1. 安装 AArch64 交叉工具链
# https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads

# 2. 设置环境
export TARGET_COMPILE=/path/to/aarch64-none-elf-
export PATH=$PATH:$TARGET_COMPILE/bin

# 3. 编写 Makefile
obj-m += kpm-hello.o
KDIR ?= /path/to/android/kernel
PWD := $(shell pwd)

all:
    make -C $(KDIR) M=$(PWD) modules

# 4. 编译
make

# 5. 打包为 ZIP
# 按照 APatch 模块格式打包
```

## 常见误区

### ❌误区1: APatch 需要内核源码

**事实**：据《APatch FAQ》（2025年10月）[2]，APatch 只需要 stock boot.img，不需要内核源码。

### ❌误区2: SuperKey 就是 root 密码

**事实**：SuperKey 是调用 SuperCall 的凭证，比 root 权限更高。不应设置弱密码。

### ❌误区3: APatch 完全不需要 SELinux 配置

**事实**：虽然 APatch 可以通过 Hook 绕过 SELinux，但在很多场景下仍需要正确的 sepolicy.rule。

### ❌误区4: KPM 模块可以随意卸载

**事实**：KPM 运行在内核空间，错误编写可能导致内核 panic 或 bootloop。应该编写正确的卸载回调。

## 延伸阅读

1. [bmax121/APatch - GitHub](https://github.com/bmax121/APatch) - 官方源码仓库
2. [APatch 官方文档](https://apatch.dev/) - 使用和开发文档
3. [APatch FAQ](https://apatch.dev/faq.html) - 常见问题
4. [zskkk.cn - Apatch内核模块搭建](https://www.zskkk.cn/posts/31406/) - KPM 开发教程 - 2025年7月
5. [CSDN - APatch完整指南](https://blog.csdn.net/gitblog_00328/article/details/156225416) - 2025年12月
6. [XDA Forums - APatch 开发版](https://xdaforums.com/t/dev-apatch-an-alternative-root-solution-to-kernelsu-and-magisk.4655727/) - 2025年8月
7. [apatch.dev/ru - APatch FAQ](https://apatch.dev/ru/faq.html) - 俄语 FAQ - 2025年8月

---

**参考文献**

[1] GitHub bmax121/APatch. 官方源码仓库. 2026-06. https://github.com/bmax121/APatch

[2] apatch.dev. "APatch FAQ." 2025-10-23. https://apatch.dev/faq.html

[3] apatch.dev. "APatch Documentation." 2025. https://apatch.dev/

[4] apatch.dev. "Установка - APatch Installation." 2026-03-17. https://apatch.dev/ru/install.html

[5] apatch.dev. "KPM Development Guide." 2025. https://apatch.dev/

[6] zskkk.cn. "Apatch内核模块搭建到隐藏Frida注入." 2025-07-13. https://www.zskkk.cn/posts/31406/

[7] apatch.dev/ru. "Частые вопросы - Russian FAQ." 2025-08-24. https://apatch.dev/ru/faq.html

[8] CSDN博客. "APatch完整指南:从入门到精通的实用技巧." 2025-12-24. https://blog.csdn.net/gitblog_00328/article/details/156225416

[9] GitHub bmax121/KernelPatch. "KernelPatch Core." 2026. https://github.com/bmax121/KernelPatch/

[10] GitHub bmax121/APatch. "Releases." 2026. https://github.com/bmax121/APatch/releases

[11] GitHub. "ZygiskNext - Zygisk for KernelSU/APatch." 2026.

[12] GitHub. "LSPosed for APatch." 2026.

[13] GitHub. "Zloader for LSPosed." 2026.

[14] apatch.dev. "APModule Guide." 2025. https://apatch.dev/apm-guide.html

[15] apatch.dev. "Difference with Magisk." 2025.

[16] apatch.dev. "Difference with KernelSU." 2025.

[17] GitHub. "APatch Docs Repository." https://github.com/AndroidPatch/APatchDocs

[18] Telegram. "@APatchUpdates - APatch Channel." 2026.

[19] Telegram. "@APatchDiscussions - APatch Discussion Group." 2026.

[20] Telegram. "@APatch_CN_Group - APatch 中文群组." 2026.

[21] GitHub. "APatch Weblate Translation." 2026. https://hosted.weblate.org/engage/apatch/

[22] apatch.dev. "APatch Security Alert." 2025.

[23] GitHub bmax121/APatch. "README.md - Supported Versions." 2026.

[24] GitHub. "KernelPatch Requirements." 2026. https://github.com/bmax121/KernelPatch

[25] kernelsu.gitlab.io. "KernelSU Module Compatibility." 2025.

[26] xdaforums.com. "APatch vs KernelSU Comparison." 2025-08-05. https://xdaforums.com/t/dev-apatch-an-alternative-root-solution-to-kernelsu-and-magisk.4655727/

[27] GitHub. "APatch Module Repository." 2026.

[28] apatch.dev. "KPM Introduction." 2025.

[29] GitHub bmax121/KernelPatch. "KernelPatch Source Code." 2026.

[30] apatch.dev. "Manual Patching Guide." 2025. https://apatch.dev/install.html
