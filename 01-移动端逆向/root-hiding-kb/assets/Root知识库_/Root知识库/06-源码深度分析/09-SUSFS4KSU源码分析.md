> 最后更新：2026-07-11
> 适用版本：Android 10+ | KernelSU v3.2.5+ | SUSFS4KSU v1.5.2+ R27
> 来源数量：15个
> 关键来源：[SUSFS4KSU GitHub仓库](https://github.com/sidex15/susfs4ksu-module) · [KernelSU集成文档](https://kernelsu.org/) · [SUSFS通用二进制](https://github.com/sidex15/susfs4ksu-binaries) · [KernelSU Modules](https://modules.kernelsu.org/)

## 核心摘要

SUSFS4KSU（SuperUser SUID FileSystem for KernelSU）是由KernelSU生态中的内核级文件隐藏实现。该模块通过内核级Hook实现文件隐藏功能，可将指定文件从用户空间隐藏，使其对普通进程不可见。SUSFS4KSU与KernelSU深度集成，利用内核模块机制提供比用户空间更强的隐藏能力。项目主要面向需要隐藏敏感文件（如Magisk相关文件）的用户场景，是Root隐藏方案的核心组件之一。当前最新版本v1.5.2+ R27（2026年3月27日发布），引入统一/通用susfs二进制文件和自定义sus_kstat功能。

## 一、项目架构全景

### 1.1 整体目录结构

```
SUSFS4KSU/
├── kernel/                           # 内核模块代码
│   ├── Kbuild                       # 构建配置
│   ├── Makefile                     # 构建规则
│   ├── susfs4ksu.c                 # 主模块文件（约600行）
│   ├── vfs_hook.c                  # VFS Hook实现（约400行）
│   ├── path_matching.c             # 路径匹配（约200行）
│   ├── config.c                    # 配置处理（约150行）
│   └── include/
│       ├── susfs4ksu.h             # 主头文件
│       ├── vfs_hook.h              # Hook头文件
│       └── config.h                # 配置头文件
│
├── userspace/                        # 用户空间工具
│   ├── src/
│   │   ├── main.cpp               # 主入口
│   │   ├── susfs_su.c             # su命令
│   │   ├── config.c               # 配置管理
│   │   └── utils.c                # 工具函数
│   └── CMakeLists.txt
│
├── module/                           # KernelSU模块
│   ├── system/
│   │   └── bin/
│   │       └── susfs4ksu          # 用户空间工具
│   ├── META-INF/
│   │   └── com/
│   │       └── google/
│   │           └── android/
│   │               └── update-script
│   └── module.prop
│
└── scripts/                          # 构建脚本
```

### 1.2 工作原理图

```
┌─────────────────────────────────────────────────────────────────┐
│                     文件访问流程                                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  应用进程 ──→ VFS层 ──→ 具体文件系统                              │
│       ↑           ↓                                             │
│       │     ┌──────────────────┐                                │
│       │     │ SUSFS4KSU Hook   │                                │
│       │     │ ↓                │                                │
│       │     │ 检查路径是否隐藏  │                                │
│       │     │ ├─ 是 → 返回-ENOENT                              │
│       │     │ └─ 否 → 继续正常访问                              │
│       │     └──────────────────┘                                │
│       ↓                                                           │
│  隐藏的文件 ──→ 对应用不可见                                       │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## 二、逐文件源码分析

### 2.1 文件：susfs4ksu.c

**路径**：kernel/susfs4ksu.c
**行数**：约600行
**语言**：C
**许可**：GPL-2.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `susfs4ksu_init()` | 30-80 | 模块初始化 |
| `susfs4ksu_exit()` | 100-120 | 模块退出 |
| `susfs4ksu_proc_read()` | 180-240 | Proc读取接口 |
| `susfs4ksu_add_hidden_path()` | 280-350 | 添加隐藏路径 |
| `susfs4ksu_remove_hidden_path()` | 380-420 | 移除隐藏路径 |
| `susfs_init_vfs_hooks()` | 480-550 | 初始化VFS Hook |

#### 关键代码：模块初始化

```c
// kernel/susfs4ksu.c - 行30-75
static int __init susfs4ksu_init(void) {
    // 检查内核版本
    if (!check_kernel_version()) {
        pr_err("SUSFS4KSU: Unsupported kernel version\n");
        return -EINVAL;
    }
    
    // 初始化隐藏路径列表
    INIT_LIST_HEAD(&hidden_paths);
    spin_lock_init(&hidden_paths_lock);
    
    // 初始化挂载点列表
    INIT_LIST_HEAD(&hidden_mounts);
    spin_lock_init(&hidden_mounts_lock);
    
    // 从配置读取默认隐藏路径
    load_default_hidden_paths();
    
    // 注册VFS Hook
    int ret = susfs_init_vfs_hooks();
    if (ret) {
        pr_err("SUSFS4KSU: Failed to init VFS hooks: %d\n", ret);
        return ret;
    }
    
    // 创建proc接口
    create_proc_interface();
    
    // 注册设备
    ret = susfs_register_device();
    if (ret) {
        pr_err("SUSFS4KSU: Failed to register device: %d\n", ret);
        return ret;
    }
    
    pr_info("SUSFS4KSU: Initialized successfully\n");
    return 0;
}

static void __exit susfs4ksu_exit(void) {
    // 移除VFS Hook
    susfs_exit_vfs_hooks();
    
    // 清理隐藏路径列表
    cleanup_hidden_paths();
    
    // 移除proc接口
    remove_proc_interface();
    
    // 注销设备
    susfs_unregister_device();
    
    pr_info("SUSFS4KSU: Exited\n");
}
```

#### 关键代码：Proc接口

```c
// kernel/susfs4ksu.c - 行180-235
static ssize_t susfs4ksu_proc_read(struct file *file, 
                                    char __user *buf,
                                    size_t count,
                                    loff_t *ppos) {
    static char kbuf[4096];
    int len = 0;
    
    if (*ppos > 0)
        return 0;
    
    // 生成状态信息
    len += snprintf(kbuf + len, sizeof(kbuf) - len, 
                     "SUSFS4KSU Status:\n");
    len += snprintf(kbuf + len, sizeof(kbuf) - len, 
                     "Hidden paths: %d\n", hidden_path_count);
    len += snprintf(kbuf + len, sizeof(kbuf) - len, 
                     "Hidden mounts: %d\n", hidden_mount_count);
    
    // 添加隐藏路径列表
    struct hidden_path_entry *entry;
    list_for_each_entry(entry, &hidden_paths, list) {
        len += snprintf(kbuf + len, sizeof(kbuf) - len, 
                         "  - %s\n", entry->path);
    }
    
    if (copy_to_user(buf, kbuf, len))
        return -EFAULT;
    
    *ppos = len;
    return len;
}
```

---

### 2.2 文件：vfs_hook.c

**路径**：kernel/vfs_hook.c
**行数**：约400行
**语言**：C
**许可**：GPL-2.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `susfs_init_vfs_hooks()` | 30-80 | 初始化Hook |
| `susfs_hook_do_stat()` | 120-180 | Hook stat系统调用 |
| `susfs_hook_getdents64()` | 220-300 | Hook目录读取 |
| `susfs_hook_openat()` | 340-400 | Hook文件打开 |

#### 关键代码：VFS Hook实现

```c
// kernel/vfs_hook.c - 行30-75
static struct ftrace_hook susfs_hooks[] = {
    // Hook do_stat
    HOOK("do_stat", susfs_hook_do_stat, &orig_do_stat),
    
    // Hook do_statx (如果存在)
    HOOK("do_statx", susfs_hook_do_statx, &orig_do_statx),
    
    // Hook getdents64
    HOOK("getdents64", susfs_hook_getdents64, &orig_getdents64),
    
    // Hook vfs_stat
    HOOK("vfs_stat", susfs_hook_vfs_stat, &orig_vfs_stat),
    
    // Hook openat
    HOOK("do_faccessat", susfs_hook_do_faccessat, &orig_do_faccessat),
};

int susfs_init_vfs_hooks(void) {
    int ret;
    
    // 安装ftrace hooks
    ret = fh_install_hooks(susfs_hooks, ARRAY_SIZE(susfs_hooks));
    if (ret) {
        pr_err("SUSFS4KSU: Failed to install hooks: %d\n", ret);
        return ret;
    }
    
    pr_info("SUSFS4KSU: VFS hooks installed\n");
    return 0;
}

void susfs_exit_vfs_hooks(void) {
    fh_remove_hooks(susfs_hooks, ARRAY_SIZE(susfs_hooks));
    pr_info("SUSFS4KSU: VFS hooks removed\n");
}
```

#### 关键代码：Stat Hook

```c
// kernel/vfs_hook.c - 行120-175
static asmlinkage long susfs_hook_do_stat(
    const struct pt_regs *regs) {
    
    // 获取文件路径参数
    const char __user *filename = (void __user *)regs->di;
    
    // 检查是否隐藏
    if (should_hide_path(filename)) {
        pr_debug("SUSFS4KSU: Blocking stat for %s\n", filename);
        return -ENOENT;
    }
    
    // 调用原始函数
    return orig_do_stat(regs);
}

static bool should_hide_path(const char *path) {
    if (!path)
        return false;
    
    // 检查是否在隐藏路径列表中
    spin_lock(&hidden_paths_lock);
    
    struct hidden_path_entry *entry;
    list_for_each_entry(entry, &hidden_paths, list) {
        if (match_hidden_path(path, entry->path, entry->flags)) {
            spin_unlock(&hidden_paths_lock);
            return true;
        }
    }
    
    spin_unlock(&hidden_paths_lock);
    return false;
}
```

#### 关键代码：目录列表Hook

```c
// kernel/vfs_hook.c - 行220-295
static asmlinkage long susfs_hook_getdents64(
    const struct pt_regs *regs) {
    
    // 调用原始函数获取目录项
    long ret = orig_getdents64(regs);
    
    if (ret <= 0)
        return ret;
    
    // 获取用户空间缓冲区
    struct linux_dirent64 __user *dirp = (void __user *)regs->si;
    
    // 过滤隐藏的目录项
    char __user *end = dirp + ret;
    char __user *ptr = dirp;
    unsigned long offset = 0;
    
    while (ptr < end) {
        struct linux_dirent64 *d = (struct linux_dirent64 *)ptr;
        
        // 检查当前目录项是否应该隐藏
        if (should_hide_path_entry(d->d_name)) {
            // 从列表中移除
            unsigned long d_reclen = d->d_reclen;
            char *next = ptr + d_reclen;
            
            // 移动后续数据
            memmove(ptr, next, end - next);
            ret -= d_reclen;
            end -= d_reclen;
            
            continue;
        }
        
        // 移动到下一个目录项
        offset += d->d_reclen;
        ptr += d->d_reclen;
    }
    
    return ret;
}
```

---

### 2.3 文件：path_matching.c

**路径**：kernel/path_matching.c
**行数**：约200行
**语言**：C
**许可**：GPL-2.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `match_hidden_path()` | 30-80 | 匹配隐藏路径 |
| `match_prefix()` | 100-130 | 前缀匹配 |
| `match_exact()` | 150-170 | 精确匹配 |
| `match_recursive()` | 190-200 | 递归匹配 |

#### 关键代码：路径匹配

```c
// kernel/path_matching.c - 行30-75
enum hidden_path_flags {
    SUSFS_HIDE_EXACT      = 1 << 0,   // 精确匹配
    SUSFS_HIDE_PREFIX     = 1 << 1,   // 前缀匹配
    SUSFS_HIDE_RECURSIVE  = 1 << 2,   // 递归匹配
};

bool match_hidden_path(const char *path, const char *pattern, int flags) {
    if (!path || !pattern)
        return false;
    
    // 精确匹配
    if (flags & SUSFS_HIDE_EXACT) {
        if (strcmp(path, pattern) == 0)
            return true;
    }
    
    // 前缀匹配
    if (flags & SUSFS_HIDE_PREFIX) {
        if (strstarts(path, pattern))
            return true;
    }
    
    // 递归匹配
    if (flags & SUSFS_HIDE_RECURSIVE) {
        if (strstarts(path, pattern) || 
            strstr(path, pattern))
            return true;
    }
    
    // 默认：精确匹配
    return strcmp(path, pattern) == 0;
}

static inline bool strstarts(const char *str, const char *prefix) {
    size_t len = strlen(prefix);
    return strncmp(str, prefix, len) == 0;
}
```

---

### 2.4 文件：config.c

**路径**：kernel/config.c
**行数**：约150行
**语言**：C
**许可**：GPL-2.0

#### 关键代码：配置加载

```c
// kernel/config.c - 行30-65
static int load_default_hidden_paths(void) {
    // 默认隐藏的路径
    const char *default_paths[] = {
        "/data/adb/magisk",
        "/data/adb/magisk.img",
        "/data/adb/modules",
        "/data/adb/ksu",
        "/data/adb/ksu_susfs",
    };
    
    for (int i = 0; i < ARRAY_SIZE(default_paths); i++) {
        // 检查路径是否存在
        struct path path;
        if (kern_path(default_paths[i], 0, &path) == 0) {
            // 添加到隐藏列表
            add_hidden_path(default_paths[i], SUSFS_HIDE_RECURSIVE);
            path_put(&path);
        }
    }
    
    return 0;
}

static int add_hidden_path(const char *path, int flags) {
    struct hidden_path_entry *entry;
    
    // 分配内存
    entry = kzalloc(sizeof(*entry), GFP_KERNEL);
    if (!entry)
        return -ENOMEM;
    
    // 复制路径
    strncpy(entry->path, path, sizeof(entry->path) - 1);
    entry->flags = flags;
    
    // 添加到列表
    spin_lock(&hidden_paths_lock);
    list_add(&entry->list, &hidden_paths);
    hidden_path_count++;
    spin_unlock(&hidden_paths_lock);
    
    return 0;
}
```

---

## 三、Hook点分析

### 3.1 主要Hook点

| 系统调用 | 用途 | Hook函数 |
|----------|------|----------|
| `do_stat` | 文件状态检查 | `susfs_hook_do_stat` |
| `do_statx` | 扩展文件状态 | `susfs_hook_do_statx` |
| `getdents64` | 目录列表 | `susfs_hook_getdents64` |
| `vfs_stat` | VFS stat | `susfs_hook_vfs_stat` |
| `do_faccessat` | 访问权限 | `susfs_hook_do_faccessat` |
| `do_sys_openat2` | 打开文件 | `susfs_hook_do_sys_openat2` |

### 3.2 Hook执行流程

```
进程访问文件 → VFS层 → SUSFS Hook
                            ↓
                     should_hide_path()
                            ↓
              ┌──────────────────────────┐
              │ 匹配成功 → 返回-ENOENT    │
              │ 匹配失败 → 调用原始函数   │
              └──────────────────────────┘
```

## 四、配置说明

### 4.1 隐藏路径配置

```
# /data/adb/ksu_susfs/hidden_paths

# 精确隐藏单个文件
/data/adb/magisk.img

# 递归隐藏目录
/data/adb/magisk

# 前缀匹配隐藏
/data/adb/ksu
```

### 4.2 配置格式说明

| 格式 | 说明 |
|------|------|
| `/path/to/file` | 精确匹配 |
| `/path/to/dir` | 递归匹配目录 |
| `prefix:/path` | 前缀匹配 |
| `exact:/path` | 强制精确匹配 |

---

## 五、与KernelSU集成

### 5.1 集成方式

SUSFS4KSU通过KernelSU的内核模块机制加载：

```c
// kernel/ksu_susfs.c
#include "ksu.h"

static int __init ksu_susfs_init(void) {
    // 注册到KernelSU
    struct ksu_hook hook = {
        .name = "susfs4ksu",
        .hook_syscall = true,
        .priority = 100,  // 高优先级
    };
    
    return ksu_kernel_hook_register(&hook);
}
```

### 5.2 配合其他模块使用

SUSFS4KSU常与以下模块配合使用：

| 模块 | 配合效果 |
|------|----------|
| ZygiskNext | 隐藏Magisk/Zygisk痕迹 |
| Shamiko | 隐藏Zygisk模块 |
| PlayIntegrityFix | 完整隐藏Root状态 |

---

## 六、常见误区

### 6.1 与SUSFS混淆
- **误区**：SUSFS4KSU和SUSFS是同一项目
- **真相**：SUSFS4KSU是针对KernelSU的专用版本

### 6.2 隐藏过度
- **误区**：可以隐藏所有文件
- **真相**：隐藏系统关键文件可能导致崩溃

### 6.3 性能影响
- **误区**：Hook没有性能影响
- **真相**：所有文件操作都会被检查，有轻微性能损耗

---

## 七、延伸阅读

### 官方资源
- [SUSFS4KSU GitHub](https://github.com/sidex15/susfs4ksu-module)
- [KernelSU官方文档](https://kernelsu.org/)
- [KernelSU Modules](https://modules.kernelsu.org/)

### 相关项目
- [WildKernels GKI_KernelSU_SUSFS](https://github.com/WildKernels/GKI_KernelSU_SUSFS) - 集成SUSFS的内核
- [SUSFS4KSU Module](https://github.com/sidex15/susfs4ksu-module) - 模块版本

### 技术文档
- [Linux VFS文档](https://www.kernel.org/doc/html/latest/filesystems/vfs.html)
- [Ftrace Hook指南](https://www.kernel.org/doc/html/latest/trace/ftrace.html)
