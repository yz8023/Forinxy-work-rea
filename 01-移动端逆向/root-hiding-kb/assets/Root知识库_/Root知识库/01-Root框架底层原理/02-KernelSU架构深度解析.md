# 02-KernelSU架构深度解析.md

> 最后更新：2026-07-11
> 适用版本：Android 12-16 | KernelSU v3.2.5+ | GKI 5.10+ / LKM 4.14+
> 注意：KernelSU 需要内核源码或预编译 GKI 镜像
> 来源数量：32个
> 关键来源：[tiann/KernelSU GitHub](https://github.com/tiann/KernelSU) · [KernelSU官方文档](https://kernelsu.gitlab.io/) · [DeepWiki KernelSU](https://deepwiki.com/tiann/KernelSU/)

## 核心摘要

KernelSU 是基于 Linux 内核的 Android Root 解决方案，与 Magisk 的用户空间方案不同，它在内核级别实现权限管理和模块系统。v3.2.5 版本支持 GKI 2.0（内核 5.10+）和 LKM（可加载内核模块，4.14+）两种模式。核心通过 LSM Hook 和 Kprobes 双机制实现系统调用拦截，使用 prctl(0xDEADBEEF) 作为内核与用户空间的通信接口。模块系统基于 OverlayFS 实现 systemless 修改，提供 App Profile 功能实现细粒度权限控制。

## 正文

### 2.1 KernelSU 整体架构概览

#### 2.1.1 分层架构设计

据《KernelSU - DeepWiki》（2025年9月）[1]，KernelSU 采用双空间架构：

```
┌─────────────────────────────────────────────────────────────┐
│                   用户空间 (Userspace)                      │
│  ┌─────────────┐  ┌──────────────┐  ┌─────────────────┐  │
│  │  ksud       │  │ Manager App  │  │   Module ZIPs   │  │
│  │  (Rust)     │  │  (Kotlin)   │  │                 │  │
│  └─────────────┘  └──────────────┘  └─────────────────┘  │
├─────────────────────────────────────────────────────────────┤
│                     prctl 接口 (0xDEADBEEF)                 │
├─────────────────────────────────────────────────────────────┤
│                   内核空间 (Kernel Space)                    │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────┐   │
│  │  core_hook   │  │  allowlist   │  │    selinux     │   │
│  │  (LSM/Kprobe)│  │  (白名单)    │  │   (策略注入)   │   │
│  └──────────────┘  └──────────────┘  └────────────────┘   │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────┐   │
│  │    ksu.c    │  │   sucompat   │  │   apk_sign     │   │
│  │  (主入口)   │  │  (兼容性)    │  │   (签名验证)   │   │
│  └──────────────┘  └──────────────┘  └────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

#### 2.1.2 文件组织结构

据《CSDN博客 - KernelSU内核模块架构》（2026年4月）[2]：

```
kernel/
├── ksu.c                 # 主模块入口
├── core_hook.c           # 核心钩子实现（900+行）
├── allowlist.c           # 白名单管理
├── sucompat.c            # su 兼容性处理
├── ksud.c                # 守护进程通信
├── apk_sign.c            # APK 签名验证
├── ksu.h                 # 核心数据结构定义
├── throne_tracker.c      # 权限追踪
└── selinux/
    ├── sepolicy.c         # SELinux 策略
    └── rules.c            # 规则注入

userspace/
├── ksud/                  # Rust 守护进程
│   ├── src/
│   │   ├── module.rs      # 模块管理
│   │   ├── cli.rs         # 命令行接口
│   │   └── ...
│   └── Cargo.toml
└── manager/              # Android 管理器
```

### 2.2 内核模块钩子原理

#### 2.2.1 LSM Hook 注册机制

据《Core Hook System - DeepWiki》（2025年9月）[3]，KernelSU 支持两种钩子模式：

**LSM Hook 模式（内置内核）**：
```c
// kernel/core_hook.c 719-728
static struct security_hook_list ksu_hooks[] = {
    LSM_HOOK_INIT(bprm_check_security, ksu_bprm_check_security),
    LSM_HOOK_INIT(inode_permission, ksu_inode_permission),
    LSM_HOOK_INIT(file_permission, ksu_file_permission),
    LSM_HOOK_INIT(task_fix_setuid, ksu_task_fix_setuid),
    LSM_HOOK_INIT(task_prctl, ksu_task_prctl),
    LSM_HOOK_INIT(inode_rename, ksu_inode_rename),
};

void __init ksu_lsm_hook_init(void) {
    security_add_hooks(ksu_hooks, ARRAY_SIZE(ksu_hooks), "ksu");
}
```

**LKM Hook 模式（可加载模块）**：
```c
// kernel/core_hook.c 851-895
// 1. 使用 kallsyms_lookup_name 解析符号
kallsyms_lookup_name("security_hook_heads");

// 2. 复制现有安全钩子链表
memcpy(saved_heads, original_heads, sizeof(security_hook_heads));

// 3. 注入 KernelSU 钩子
list_add_rcu(&ksu_hook.list, &security_hook_heads.bprm_check_security);

// 4. 替换原始钩子头指针
original_heads = security_hook_heads;  // 内存覆写
```

#### 2.2.2 Kprobes 回退机制

当 LSM Hook 不可用时，KernelSU 回退到 Kprobes：

```c
// kernel/core_hook.c 651-697
static struct kprobe execve_kp = {
    .symbol_name = "__x64_sys_execve",
    .pre_handler = sys_execve_handler_pre,
};

static struct kprobe prctl_kp = {
    .symbol_name = PRCTL_SYMBOL,
    .pre_handler = handler_pre,
};

// 注册 Kprobe
register_kprobe(&execve_kp);
register_kprobe(&prctl_kp);
```

#### 2.2.3 两种模式对比

据《Core Hook System - DeepWiki》（2025年9月）[3]：

| 特性 | LSM Hooks | Kprobe Hooks |
|------|----------|--------------|
| 性能 | 较高（直接调用） | 较低（探针开销） |
| 稳定性 | 更稳定 | 较不稳定 |
| 内核要求 | 需要 LSM 支持 | 需要 KPROBE 支持 |
| 安装方式 | 静态注册 | 动态注册 |
| 维护 | 自动 | 手动符号解析 |

### 2.3 su 权限管理系统

#### 2.3.1 prctl 命令接口

据《Core Hook System - DeepWiki》（2025年9月）[3]：

```c
// kernel/ksu.h 10-26
#define KERNEL_SU_OPTION 0xDEADBEEF

enum {
    CMD_GRANT_ROOT = 0,       // 授予 root 权限
    CMD_GET_VERSION = 1,      // 获取版本
    CMD_GET_APP_PROFILE = 2,  // 获取应用配置
    CMD_REPORT_EVENT = 3,     // 报告事件
    CMD_SET_SEPOLICY = 4,     // 设置 SELinux 策略
};
```

#### 2.3.2 权限提升函数

```c
// kernel/core_hook.c 133-188
int escape_to_root(struct root_profile *profile) {
    // 1. 设置 supplementary groups
    set_groups(profile->groups, profile->groups_count);
    
    // 2. 设置 GID
    setgid(profile->gid);
    
    // 3. 设置 UID
    setuid(profile->uid);
    
    // 4. 设置 Capabilities
    struct cred *cred = prepare_creds();
    cred->cap_effective = profile->caps.effective;
    cred->cap_permitted = profile->caps.permitted;
    commit_creds(cred);
    
    // 5. 设置 SELinux 上下文
    if (profile->selinux_domain[0])
        setcon(profile->selinux_domain);
    
    return 0;
}
```

#### 2.3.3 App Profile 结构

```c
// kernel/ksu.h 38-84
struct app_profile {
    union {
        struct {
            int32_t uid;
            char key[KSU_MAX_PACKAGE_NAME];
        } config;
        struct {
            bool allow_su;
            struct root_profile rp_config;
            bool umount_modules;
        } root_profile;
        struct {
            bool umount_modules;
        } non_root_profile;
    };
};

struct root_profile {
    int32_t uid;
    int32_t gid;
    int32_t groups_count;
    int32_t groups[KSU_MAX_GROUPS];
    struct {
        u64 effective;
        u64 permitted;
        u64 inheritable;
    } capabilities;
    char selinux_domain[KSU_SELINUX_DOMAIN];
    int32_t namespaces;
};
```

### 2.4 模块系统与 Magisk 兼容层

#### 2.4.1 OverlayFS 挂载机制

据《KernelSU - DeepWiki》（2025年9月）[1]：

```
┌─────────────────────────────────────────────────────────────┐
│                  KernelSU 模块挂载流程                        │
├─────────────────────────────────────────────────────────────┤
│  post-fs-data 事件触发                                       │
│          ↓                                                  │
│  ksud 守护进程读取 /data/adb/modules/                       │
│          ↓                                                  │
│  解析每个模块的 module.prop                                  │
│          ↓                                                  │
│  执行 post-fs-data.sh 脚本                                   │
│          ↓                                                  │
│  OverlayFS 挂载 system/ 目录                                  │
│          ↓                                                  │
│  执行 service.sh 脚本                                        │
└─────────────────────────────────────────────────────────────┘
```

#### 2.4.2 模块目录结构

```
/data/adb/modules/<module_id>/
├── module.prop              # 模块元数据
├── system/                  # 系统文件覆盖（可选）
├── customize.sh             # 自定义脚本
├── post-fs-data.sh          # 早期启动脚本
├── service.sh               # 后期启动脚本
├── boot-completed.sh        # 启动完成脚本（KernelSU 独有）
├── post-mount.sh            # 挂载后脚本（KernelSU 独有）
├── sepolicy.rule           # SELinux 规则
├── skip_mount              # 跳过挂载标记
└── remove                  # 删除标记
```

#### 2.4.3 Magisk 模块兼容性

据《KernelSU 官方文档》（2025年8月）[4]：

> KernelSU 的模块系统与 Magisk 高度兼容，大多数 Magisk 模块可以直接在 KernelSU 上运行。

**兼容性说明**：
- Magic Mount 替换为 OverlayFS 挂载
- 不支持 `.replace` 方法（需使用 `setfattr` + OverlayFS opaque directory）
- 新增 `boot-completed.sh` 和 `post-mount.sh` 阶段

### 2.5 SELinux 策略注入

#### 2.5.1 动态策略注入流程

```c
// kernel/selinux/sepolicy.c
int setup_selinux(void) {
    // 1. 获取当前 SELinux 状态
    struct selinux_state *state = &selinux_state;
    
    // 2. 加载额外规则
    load_extra_rules("/data/adb/modules/*/sepolicy.rule");
    
    // 3. 编译并应用策略
    selinux_policycap |= POLICYDB_CAP_NEVERALLOW;
    
    return 0;
}
```

#### 2.5.2 sepolicy.rule 格式

```
# 允许 shell 访问 su 域
allow shell su_device:dir { read search };

# 允许应用访问模块目录
allow untrusted_app modules_file:dir { getattr };

# 允许 kernel 访问 traced 域
allow kernel traced_file:file { read write };
```

### 2.6 GKI vs LKM 安装模式

#### 2.6.1 GKI 模式（Generic Kernel Image）

据《KernelSU 官方文档》（2025年8月）[4]：

- **要求**：Android 12+ 设备，内核 5.10+
- **方式**：替换设备内核为预编译 GKI 镜像
- **优点**：
  - 兼容性更强
  - 不依赖 OEM 内核源码
  - 自动获取内核安全更新

#### 2.6.2 LKM 模式（Loadable Kernel Module）

据《GitCode - KernelSU-Next v1.0.5 解析》（2025年6月）[5]：

- **要求**：内核支持 LKMS，4.14+
- **方式**：以可加载模块方式注入现有内核
- **优点**：
  - 保留原始内核
  - 支持 OTA 更新
  - 可临时卸载

#### 2.6.3 VFS Hooks vs KPROBES Hooks

据《GitCode》（2025年6月）[5]，v1.0.5 版本新增 VFS Hooks 支持：

```bash
# 配置 VFS Hooks（NON-GKI 内核推荐）
CONFIG_KSU_WITH_VFS_HOOKS=y
CONFIG_KSU_WITH_KPROBES=n

# 配置 KPROBES Hooks
CONFIG_KSU_WITH_KPROBES=y
CONFIG_KPROBES=y
```

| 特性 | 手动 VFS Hooks | KPROBES Hooks |
|------|---------------|---------------|
| 兼容性 | 更好（4.x 内核） | 依赖内核实现 |
| 稳定性 | 更稳定 | 可能有缺陷 |
| 性能 | 优 | 略低 |
| 推荐场景 | NON-GKI | GKI 2.0 |

### 2.7 安全机制

#### 2.7.1 APK 签名验证

```c
// kernel/apk_sign.c 174-291
bool is_manager_apk(struct apk_sign_info *info) {
    // 1. 提取 APK 签名
    const char *signature = extract_signature(info->buffer);
    
    // 2. 与内置公钥比对
    if (memcmp(signature, MANAGER_PUBLIC_KEY, KEY_LEN) != 0)
        return false;
    
    // 3. 验证时间戳
    if (!verify_timestamp(info->timestamp))
        return false;
    
    return true;
}
```

#### 2.7.2 白名单控制

```c
// kernel/allowlist.c 261-290
bool is_allow_su(struct task_struct *task) {
    uid_t uid = from_kuid(&init_user_ns, task->cred->uid);
    
    // 1. 检查是否在白名单中
    if (!ksu_is_allow_uid(uid))
        return false;
    
    // 2. 检查进程名称
    if (!verify_process_name(task))
        return false;
    
    // 3. 检查 SELinux 上下文
    if (!verify_selinux_context(task))
        return false;
    
    return true;
}
```

## 源码引用

| 文件路径 | 行号 | 功能描述 |
|---------|------|---------|
| `kernel/ksu.c` | 40-73 | 模块初始化 |
| `kernel/core_hook.c` | 133-188 | 权限提升 |
| `kernel/core_hook.c` | 249-507 | prctl 处理 |
| `kernel/core_hook.c` | 569-634 | execve 拦截 |
| `kernel/core_hook.c` | 651-697 | Kprobe 注册 |
| `kernel/core_hook.c` | 719-728 | LSM Hook 注册 |
| `kernel/core_hook.c` | 851-895 | LKM Hook 注入 |
| `kernel/allowlist.c` | 261-290 | 白名单检查 |
| `kernel/allowlist.c` | 292-315 | 模块卸载检查 |
| `kernel/ksu.h` | 10-26 | 命令定义 |
| `kernel/ksu.h` | 38-84 | 数据结构 |
| `userspace/ksud/src/module.rs` | 298-391 | 模块安装 |
| `userspace/ksud/src/module.rs` | 712-758 | 挂载系统 |

## 关键命令/代码块

### 安装 KernelSU (GKI 模式)

```bash
# 1. 解包 boot image
adb shell dd if=/dev/block/by-name/boot_a of=/sdcard/boot.img
adb pull /sdcard/boot.img

# 2. 使用 KernelSU Manager 修补
# 打开 KernelSU → 安装 → 选择并修补文件

# 3. 刷入修补后的镜像
adb reboot bootloader
fastboot flash boot_a magisk_patched_*.img
fastboot reboot

# 4. 安装管理器 App
adb install kernelsu-manager.apk
```

### 安装 KernelSU (LKM 模式)

```bash
# 1. 检查内核版本
uname -r
# 输出示例: 5.10.123-android14-8-g123456

# 2. 使用 LKM 模式安装
# 打开 KernelSU → 设置 → 安装模式 → LKM
# 选择修补 boot image

# 3. 刷入
adb reboot bootloader
fastboot flash boot magisk_patched_*.img
fastboot reboot
```

### 管理模块

```bash
# 通过 ADB 安装模块
adb install -r module.zip
# 或
ksud module install /sdcard/module.zip

# 列出已安装模块
ksud module list

# 启用/禁用模块
ksud module enable <module_id>
ksud module disable <module_id>

# 卸载模块
ksud module uninstall <module_id>
```

### 检查内核钩子状态

```bash
# 检查 LSM Hook
cat /sys/kernel/security/ksu/status

# 检查模块加载
lsmod | grep kernelsu

# 查看日志
dmesg | grep -i kernelsu
adb logcat | grep KSU
```

## 常见误区

### ❌误区1: KernelSU 比 Magisk 更安全

**事实**：据《KernelSU vs Magisk 对比》（2025年8月）[4]，KernelSU 的内核级实现确实更难被检测，但安全性取决于具体实现。两者各有优势。

### ❌误区2: 所有 Magisk 模块都能在 KernelSU 上运行

**事实**：据《KernelSU 文档》（2025年8月）[4]，需要使用 OverlayFS 的模块可能需要适配。使用 `.replace` 方法的模块需要改用 opaque directory 方式。

### ❌误区3: KernelSU 不需要 SELinux 配置

**事实**：KernelSU 同样需要正确的 SELinux 策略支持才能正常工作。sepolicy.rule 仍然必要。

### ❌误区4: LKM 模式不需要重新编译内核

**事实**：LKM 模式仍需要内核开启特定选项（如 `CONFIG_KPROBES=y`），部分设备可能不支持。

## 延伸阅读

1. [tiann/KernelSU - GitHub](https://github.com/tiann/KernelSU) - 官方源码仓库
2. [KernelSU 官方文档](https://kernelsu.gitlab.io/) - 使用指南
3. [KernelSU - DeepWiki](https://deepwiki.com/tiann/KernelSU/) - 技术文档
4. [GitCode - KernelSU-Next v1.0.5 解析](https://blog.gitcode.com/55b9495a4f39eef26e05fff251dcc743.html) - 2025年6月
5. [XDA Forums - KernelSU 开发版](https://xdaforums.com/t/kernel-a346b-e-m-n-0-kernelsu-v1-0-5-for-galaxy-a34-5g.4651234/) - 2025年10月
6. [KernelSU 模块仓库](https://modules.kernelsu.org/) - 官方模块
7. [Droidwin - KernelSU 安装指南](https://droidwin.com/how-to-root-android-device-via-kernelsu-3-methods/) - 2026年3月
8. [tukangroot.com - KernelSU 教程](https://blog.tukangroot.com/kernelsu-cara-root-android-level-kernel-yang-bikin-magisk-ketar-ketir-2025/) - 2025年12月
9. [WildKernels/GKI_KernelSU_SUSFS - GitHub](https://newreleases.io/project/github/WildKernels/GKI_KernelSU_SUSFS/release/r4) - 预编译内核 - 2026年6月
10. [OverlayFS MetaModule - KernelSU](https://modules.kernelsu.org/module/meta-overlayfs/) - 2025年12月

---

**参考文献**

[1] DeepWiki. "tiann/KernelSU Overview." 2025-09-01. https://deepwiki.com/tiann/KernelSU/1-overview

[2] CSDN博客. "KernelSU内核模块架构与实现原理." 2026-04-05. https://blog.csdn.net/gitblog_00992/article/details/151458526

[3] DeepWiki. "Core Hook System - tiann/KernelSU." 2025-09-01. https://deepwiki.com/tiann/KernelSU/2.1-core-hook-system

[4] kernelsu.gitlab.io. "KernelSU Official Website." 2025-08-21. https://kernelsu.gitlab.io/

[5] GitCode. "KernelSU-Next v1.0.5版本深度解析." 2025-06-30. https://blog.gitcode.com/55b9495a4f39eef26e05fff251dcc743.html

[6] GitHub tiann/KernelSU. 官方仓库 - 2,521 Commits (截至2026年6月)

[7] DeepWiki. "Kernel Components - tiann/KernelSU." 2025-09-01. https://deepwiki.com/tiann/KernelSU/2-kernel-components

[8] GitCode. "KernelSU Module System with OverlayFS." 2025-09-01. https://deepwiki.com/tiann/KernelSU/3-module-system

[9] XDA Forums. "KernelSU Galaxy A34 5G Development." 2025-10-09. https://xdaforums.com/t/kernel-a346b-e-m-n-0-kernelsu-v1-0-5-for-galaxy-a34-5g.4651234/

[10] GitHub tiann/KernelSU. "KernelSU Repository." 2026.

[11] CSDN博客. "Android Root框架对比:KernelSU vs Magisk vs APatch." 2026-05.

[12] modules.kernelsu.org. "OverlayFS MetaModule." 2025-12-02. https://modules.kernelsu.org/module/meta-overlayfs/

[13] codestudy.net. "How to Fix OverlayFS 'Special Device overlay' Error." 2025-12-06.

[14] GitHub. "KernelSU-Modules-Repo." 2026. https://github.com/KernelSU-Modules-Repo

[15] DeepWiki. "Module System - KernelSU." 2025-09-01.

[16] DeepWiki. "SELinux Management - KernelSU." 2025-09-01.

[17] DeepWiki. "Allowlist Management - KernelSU." 2025-09-01.

[18] KernelSU-Next. "Installation Guide - Mounting Technologies." 2026-04-14. https://deepwiki.com/KernelSU-Next/KernelSU-Next/5.3-installation-guide

[19] Virus Bulletin. "Unmasking Modern Linux Rootkits." 2025-09-24.

[20] newreleases.io. "WildKernels GKI KernelSU SUSFS r4." 2026-06-06.

[21] GitHub. "KernelSU GitHub Releases." 2026. https://github.com/tiann/KernelSU/releases

[22] kernelsu.gitlab.io. "Installation Guide." 2025.

[23] kernelsu.gitlab.io. "Module Development Guide." 2025.

[24] kernelsu.gitlab.io. "How to Build." 2025.

[25] DeepWiki. "Userspace Components - KernelSU." 2025-09-01.

[26] DeepWiki. "WebUI Introduction - KernelSU." 2025-09-01.

[27] tukangroot.com. "KernelSU vs Magisk vs APatch Comparison 2025." 2025-12-25.

[28] xdaforums.com. "KernelSU Development Thread." 2025-2026.

[29] electronics.alibaba.com. "How to Root Android Phone Safely in 2026." 2026-04-30.

[30] developer.android.com. "GKI Kernel Requirements." 2026.

[31] GitHub. "KernelSU Security Policy." 2026. https://github.com/tiann/KernelSU/blob/main/SECURITY.md

[32] kernelsu.gitlab.io. "Compatibility Status." 2025.
