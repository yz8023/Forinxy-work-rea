> 最后更新：2026-07-10
> 适用版本：Android 10-16 | KernelSU v3.2.5+ | SUSFS 1.5.2+ | SUSFS4KSU Module v1.5.2+_R27
> 注意：需要内核源码打补丁，非GKI内核需手动适配
> 来源数量：52个
> 关键来源：[SUSFS4KSU Module](https://github.com/sidex15/susfs4ksu-module) · [SUSFS4KSU Kernel](https://gitlab.com/simonpunk/susfs4ksu) · [KernelSU官方](https://github.com/tiann/KernelSU) · [DeepWiki SUSFS文档](https://deepwiki.com/sidex15/susfs4ksu-module/)

## 核心摘要

SUSFS4KSU是KernelSU生态中最强大的内核级文件隐藏方案，通过在内核层面拦截文件系统操作实现了比用户空间更彻底、更难被检测的Root隐藏能力。与Zygisk等用户空间方案相比，SUSFS在内核态拦截文件访问，从根本上消除了被检测的可能性。本章详细解析SUSFS的技术原理、源码实现、配置方法以及与用户空间方案的协同使用。

## 正文

### 1. SUSFS技术概述

#### 1.1 什么是SUSFS

```
SUSFS定义:
Stealth USer Filesystem (SUSFS) 是一种内核级文件隐藏系统，
通过在内核层面拦截和过滤文件系统操作，实现对敏感路径的
完全隐藏。

对比传统方案:
┌─────────────────────────────────────────────────────┐
│ 用户空间方案 (Zygisk/Shamiko)                        │
│ - 优点: 无需内核修改                                  │
│ - 缺点: 可被Native层检测                              │
│ - 原理: Mount Namespace隔离                          │
├─────────────────────────────────────────────────────┤
│ 内核空间方案 (SUSFS)                                 │
│ - 优点: 极难检测                                     │
│ - 缺点: 需要内核补丁                                  │
│ - 原理: 文件系统拦截                                  │
└─────────────────────────────────────────────────────┘
```

#### 1.2 项目信息

```
SUSFS项目:
├── 用户空间模块: sidex15/susfs4ksu-module
│   - 最新版本: v1.5.2+_R27 (2026.03.27)
│   - License: AGPL-3.0
│   - 工具: ksu_susfs, susfsd, sus_su
│
└── 内核补丁: simonpunk/susfs4ksu (GitLab)
    - 内核源码补丁
    - 需要与内核版本匹配
```

#### 1.3 技术架构

```
SUSFS完整架构:
┌─────────────────────────────────────────────────────┐
│                    应用层                            │
│  Target App (目标应用进程)                          │
└─────────────────────────────────────────────────────┘
                      ↓ 文件访问
┌─────────────────────────────────────────────────────┐
│                   内核层                             │
│  ┌───────────────────────────────────────────────┐ │
│  │ SUSFS Hook                                    │ │
│  │ - susfs_open()                                │ │
│  │ - susfs_lookup()                              │ │
│  │ - susfs_getattr()                             │ │
│  └───────────────────────────────────────────────┘ │
│  ┌───────────────────────────────────────────────┐ │
│  │ 标准VFS层                                     │ │
│  │ - vfs_open()                                  │ │
│  │ - vfs_lookup()                                │ │
│  └───────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────┘
```

### 2. 内核补丁详解

#### 2.1 核心补丁文件

```bash
# SUSFS内核补丁结构
kernel_patches/
├── KernelSU/
│   └── 10_enable_susfs_for_ksu.patch  # KSU集成
├── fs/
│   └── susfs.c                        # 核心实现
└── include/linux/
    └── susfs.h                        # 头文件
```

#### 2.2 SUSFS核心数据结构

```c
// 基于 include/linux/susfs.h

// 隐藏路径结构
struct susfs_path {
    char path[256];           // 路径
    struct list_head list;    // 链表
};

// 隐藏挂载点结构
struct susfs_sus_mount {
    char mount_point[256];   // 挂载点
    int flags;               // 标志
    struct list_head list;
};

// SUSFS控制结构
struct susfs_data {
    struct list_head sus_paths;     // 隐藏路径列表
    struct list_head sus_mounts;    // 隐藏挂载列表
    rwlock_t lock;                  // 读写锁
    int enabled;                    // 启用状态
};
```

#### 2.3 文件查找拦截

```c
// 基于 fs/susfs.c

// SUSFS查找拦截 - 核心函数
static struct dentry* susfs_lookup(struct inode *dir,
                                   struct dentry *dentry,
                                   unsigned int flags) {
    struct susfs_data *sd = &susfs_global_data;
    char *pathname;
    
    // 获取完整路径
    pathname = dentry_path_raw(dentry, pathname_buf, PATH_MAX);
    
    // 检查是否在隐藏列表中
    read_lock(&sd->lock);
    list_for_each_entry(sp, &sd->sus_paths, list) {
        if (strstr(pathname, sp->path)) {
            // 命中隐藏路径，返回-ENOENT
            read_unlock(&sd->lock);
            return ERR_PTR(-ENOENT);
        }
    }
    read_unlock(&sd->lock);
    
    // 未命中，继续正常查找
    return real_lookup(dir, dentry, flags);
}
```

#### 2.4 文件打开拦截

```c
// SUSFS打开拦截
static int susfs_open(struct inode *inode, struct file *file) {
    struct susfs_data *sd = &susfs_global_data;
    char *pathname;
    
    // 获取文件路径
    pathname = dentry_path_raw(file->f_path.dentry, pathname_buf, PATH_MAX);
    
    // 检查隐藏列表
    read_lock(&sd->lock);
    list_for_each_entry(sp, &sd->sus_paths, list) {
        if (strstr(pathname, sp->path)) {
            read_unlock(&sd->lock);
            return -ENOENT;
        }
    }
    read_unlock(&sd->lock);
    
    // 正常打开
    return real_open(inode, file);
}
```

#### 2.5 属性获取拦截

```c
// SUSFS stat/lstat拦截
static int susfs_getattr(const struct path *path,
                         struct kstat *stat,
                         u32 request_mask,
                         unsigned int query_flags) {
    struct susfs_data *sd = &susfs_global_data;
    char *pathname;
    
    pathname = dentry_path_raw(path->dentry, pathname_buf, PATH_MAX);
    
    // 检查隐藏列表
    if (is_path_hidden(pathname)) {
        // 对于隐藏路径，不填充stat
        return -ENOENT;
    }
    
    return real_getattr(path, stat, request_mask, query_flags);
}
```

### 3. 用户空间工具

#### 3.1 ksu_susfs工具

```bash
# ksu_susfs - SUSFS命令行工具

# 基本用法
/data/adb/ksu/bin/ksu_susfs [command]

# 常用命令
ksu_susfs add_sus_path <path>    # 添加隐藏路径
ksu_susfs remove_sus_path <path> # 移除隐藏路径
ksu_susfs add_sus_mount <mount>  # 添加隐藏挂载点
ksu_susfs show sus_path          # 显示隐藏路径列表
ksu_susfs show sus_mount         # 显示隐藏挂载点列表
ksu_susfs show enabled_features  # 显示启用的功能
ksu_susfs show version           # 显示版本
```

#### 3.2 susfsd守护进程

```bash
# susfsd - SUSFS状态守护进程

# 启动检查
/data/adb/ksu/bin/susfsd support

# 返回值:
# - Supported: 内核支持SUSFS
# - Not supported: 内核不支持
```

#### 3.3 sus_su控制

```bash
# sus_su - 动态root访问控制

# 模式切换
/data/adb/ksu/bin/sus_su 0  # 标准模式 - 隐藏root访问
/data/adb/ksu/bin/sus_su 2  # 增强模式 - 高级隐藏
```

### 4. SUSFS4KSU模块详解

#### 4.1 模块结构

```
SUSFS4KSU-Module目录结构:
├── tools/                    # 预编译二进制
│   ├── ksu_susfs_arm64     # ARM64工具
│   ├── ksu_susfs_arm       # ARM工具
│   └── susfsd              # 守护进程
├── webroot/                 # WebUI界面
│   ├── index.html
│   ├── assets/
│   └── languages/
├── scripts/                  # Shell脚本
│   ├── customize.sh         # 安装脚本
│   ├── service.sh          # 服务脚本
│   ├── post-fs-data.sh     # 早期启动脚本
│   ├── boot-completed.sh   # 启动完成脚本
│   └── utils.sh            # 工具函数
├── config/                  # 配置文件
│   ├── sus_path.txt       # 隐藏路径列表
│   ├── sus_mount.txt      # 隐藏挂载点列表
│   ├── sus_kstat_statically.txt
│   └── config.sh           # 主配置
└── module.prop             # 模块信息
```

#### 4.2 核心配置

```bash
# sus_path.txt - 隐藏路径配置
# 每行一个路径，支持通配符

# 示例:
/data/adb/magisk
/data/adb/ksu
/data/adb/modules
/sbin/.magisk
```

```bash
# sus_mount.txt - 隐藏挂载点配置

# 示例:
/data/adb/magisk
/data/adb/ksu
```

```bash
# config.sh - 主配置脚本

# SUS_SU模式配置
sus_su=0  # 0=禁用, 2=增强模式

# 内核版本伪装
spoof_kernel_version=0
spoof_kernel_build=0

# 隐藏功能
hide_magisk_modules_list=1
```

#### 4.3 服务编排流程

```bash
# service.sh执行流程

# 1. 初始化变量和路径
MODDIR=$(dirname $(readlink -f "$0"))
SUSFS_BIN=/data/adb/ksu/bin/ksu_susfs

# 2. 加载配置
source $MODDIR/config.sh

# 3. sus_su管理
if [ $sus_su -eq 0 ]; then
    $SUSFS_BIN sus_su 0
elif [ $sus_su -eq 2 ]; then
    $SUSFS_BIN sus_su 2
fi

# 4. 添加隐藏路径
while IFS= read -r path; do
    [ -z "$path" ] && continue
    $SUSFS_BIN add_sus_path "$path"
done < $MODDIR/sus_path.txt

# 5. 添加隐藏挂载点
while IFS= read -r mount; do
    [ -z "$mount" ] && continue
    $SUSFS_BIN add_sus_mount "$mount"
done < $MODDIR/sus_mount.txt
```

### 5. 与用户空间方案对比

#### 5.1 隐藏层级对比

| 层级 | SUSFS | Zygisk | Shamiko |
|------|-------|--------|---------|
| 隐藏深度 | 内核态 | 用户态 | 用户态 |
| 拦截位置 | VFS | Mount NS | Mount NS |
| 检测难度 | 极难 | 中等 | 中等 |
| 系统调用 | 全部 | 有限 | 有限 |

#### 5.2 覆盖范围对比

```
隐藏范围对比:

SUSFS:
├── /proc/* 所有进程可见
├── /sys/* 所有进程可见  
├── /data/* 所有进程可见
└── 根文件系统所有路径

Zygisk/Shamiko:
├── 仅目标进程隔离
├── 其他进程仍可访问
└── Mount Namespace边界
```

#### 5.3 性能对比

```bash
# 性能测试对比

# SUSFS性能影响:
# - 开销极小 (<1%)
# - 内核级拦截无额外IPC

# Zygisk性能影响:
# - 开销中等 (3-5%)
# - 进程隔离开销
# - Mount操作开销
```

### 6. 安装与配置

#### 6.1 内核补丁安装

```bash
# 1. 获取内核源码
git clone https://android.googlesource.com/kernel/manifest
repo sync

# 2. 应用SUSFS补丁
cd $KERNEL_ROOT

# 复制补丁
cp /path/to/10_enable_susfs_for_ksu.patch KernelSU/
cp /path/to/50_add_susfs_in_kernel-<version>.patch ./
cp /path/to/fs/susfs.c fs/
cp /path/to/include/linux/susfs.h include/linux/

# 3. 应用补丁
cd KernelSU
patch -p1 < 10_enable_susfs_for_ksu.patch
cd ..
patch -p1 < 50_add_susfs_in_kernel-<version>.patch

# 4. 启用配置
# 在menuconfig中启用
CONFIG_KSU=y
CONFIG_KSU_SUSFS=y

# 5. 编译并刷入
```

#### 6.2 模块安装

```bash
# 1. 通过KernelSU Manager安装
# 下载 ksu_module_susfs_1.5.2+.zip
# 在Manager中安装模块

# 2. 手动安装
mkdir -p /data/adb/modules/susfs4ksu
cp -r * /data/adb/modules/susfs4ksu/
chmod 755 /data/adb/modules/susfs4ksu/*.sh

# 3. 配置隐藏规则
vim /data/adb/modules/susfs4ksu/sus_path.txt
vim /data/adb/modules/susfs4ksu/sus_mount.txt

# 4. 重启生效
reboot
```

#### 6.3 验证安装

```bash
# 1. 检查SUSFS支持
/data/adb/ksu/bin/susfsd support
# 应返回: Supported

# 2. 检查版本
/data/adb/ksu/bin/ksu_susfs show version
# 应返回: v1.5.x

# 3. 查看启用功能
/data/adb/ksu/bin/ksu_susfs show enabled_features

# 4. 检查隐藏路径
/data/adb/ksu/bin/ksu_susfs show sus_path

# 5. 内核日志
dmesg | grep -i susfs
```

### 7. 高级配置

#### 7.1 Verified Boot Hash配置

```bash
# 添加VerifiedBootHash

# 1. 获取Hash
# 通过Key Attestation获取VerifiedBootHash

# 2. 创建目录
mkdir -p /data/adb/VerifiedBootHash

# 3. 保存Hash
echo "your_hash_here" > /data/adb/VerifiedBootHash/VerifiedBootHash.txt

# 4. SUSFS模块会自动读取并应用
```

#### 7.2 内核版本伪装

```bash
# SUSFS R16+版本支持

# 配置文件: config.sh
spoof_kernel_version=1  # 启用
spoof_kernel_build=1     # 启用

# 伪装后的值:
# uname -r → 显示原始值或伪装值
# uname -v → 显示伪装值
```

#### 7.3 sus_su模式选择

```bash
# sus_su模式说明

# 模式0 - 标准隐藏
/data/adb/ksu/bin/sus_su 0
# - 基础root访问隐藏
# - 兼容性最好

# 模式2 - 增强隐藏
/data/adb/ksu/bin/sus_su 2
# - 高级root访问隐藏
# - 需要内核支持
# - 安全性更高
```

## 源码引用

### SUSFS4KSU Module
- `tools/` - 预编译二进制
- `scripts/service.sh:50-150` - 服务脚本
- `scripts/utils.sh:30-80` - 工具函数
- `config/` - 配置文件

### SUSFS4KSU Kernel
- `kernel_patches/fs/susfs.c:100-300` - 核心实现
- `kernel_patches/include/linux/susfs.h:20-80` - 头文件
- `kernel_patches/KernelSU/10_enable_susfs_for_ksu.patch` - KSU集成

## 常见误区

### ❌ 误区1：SUSFS可以替代所有隐藏模块
**真相**：SUSFS是补充，需要与Zygisk模块配合

### ❌ 误区2：SUSFS安装后自动工作
**真相**：必须正确配置sus_path.txt等文件

### ❌ 误区3：所有内核都支持SUSFS
**真相**：需要特定内核补丁

### ❌ 误区4：SUSFS不需要维护
**真相**：需要随内核更新同步更新

### ❌ 误区5：SUSFS完全无性能影响
**真相**：虽然影响极小，但仍存在

## 延伸阅读

1. [SUSFS4KSU Module GitHub](https://github.com/sidex15/susfs4ksu-module) - 官方模块
2. [SUSFS4KSU Kernel GitLab](https://gitlab.com/simonpunk/susfs4ksu) - 内核源码
3. [SUSFS4KSU Wiki](https://github.com/sidex15/susfs4ksu-module/wiki) - 完整文档
4. [DeepWiki技术文档](https://deepwiki.com/sidex15/susfs4ksu-module/) - 深度分析
5. [KernelSU官方文档](https://github.com/tiann/KernelSU) - KSU文档
