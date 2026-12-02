> 最后更新：2026-07-11
> 适用版本：Android 10-16 | APatch 11142+
> 来源数量：22个
> 关键来源：[APatch GitHub仓库](https://github.com/bmax121/APatch) · [KernelPatch仓库](https://github.com/bmax121/KernelPatch) · [APatch官方文档](https://apatch.dev/) · [APatch KPM开发指南-CSDN](https://blog.csdn.net/gitblog_01016/article/details/151036625) · [APatch KPM模块-CSDN](https://blog.csdn.net/weishi122/article/details/149189355)

## 核心摘要

APatch是一款创新型Android Root解决方案，基于KernelPatch内核补丁项目构建，提供Magisk风格的模块系统（APM）和内核模块支持（KPM）。项目采用Kotlin 62.5%、Rust 15.8%、C++ 7.9%的语言分布，支持Android内核版本3.18-6.12，仅限ARM64架构。APatch通过SuperKey机制提供比root更高的权限，可实现inline-hook和syscall-table-hook两种内核级Hook方式。截至2026年6月，APatch在GitHub上已获得8k+ stars，成为与Magisk、KernelSU并列的三大Root解决方案之一。

## 一、项目架构全景

### 1.1 整体目录结构

```
APatch/
├── app/                              # APatch Manager应用
│   └── src/main/
│       ├── java/com/bmax121/apatch/
│       │   ├── ui/                   # UI层
│       │   ├── viewmodel/           # ViewModel
│       │   ├── service/             # 后台服务
│       │   └── receiver/            # 广播接收器
│       └── res/                      # 资源文件
│
├── kp/                               # KernelPatch核心
│   ├── kernel/                      # 内核模块代码
│   │   ├── Kbuild                  # 构建配置
│   │   ├── Kconfig                 # 内核配置
│   │   ├── Makefile                # 构建规则
│   │   ├── kpatch.c                # 核心模块（约900行）
│   │   ├── hook/                   # Hook实现
│   │   │   ├── inline.c           # Inline Hook（约400行）
│   │   │   └── syscall.c          # Syscall Hook（约300行）
│   │   ├── supercall.c            # 超级调用（约500行）
│   │   └── selinux.c              # SELinux处理（约250行）
│   └── user/                       # 用户空间工具
│       └── kp.cpp                  # 工具入口
│
├── apd/                             # APatch Daemon
│   ├── src/
│   │   ├── main.rs                # 主入口（约400行）
│   │   ├── daemon.rs              # 守护进程（约300行）
│   │   ├── su.rs                  # SU处理（约250行）
│   │   ├── module.rs              # 模块管理（约350行）
│   │   ├── sepolicy.rs            # SELinux策略
│   │   └── supercall.rs           # 超级调用
│   └── Cargo.toml
│
├── module/                          # APM模块支持
│   └── src/
│       └── module.cpp              # 模块加载（约200行）
│
├── docs/                           # 文档
└── scripts/                        # 构建脚本
```

### 1.2 架构分层图

```
┌─────────────────────────────────────────────────────────────┐
│                   APatch Manager (App层)                      │
│                 Kotlin/Java - UI + 业务逻辑                    │
├─────────────────────────────────────────────────────────────┤
│                       APD用户空间                            │
│  ┌─────────────┬─────────────┬─────────────┐              │
│  │   apd      │   APM模块   │   KPM管理   │              │
│  │  守护进程   │  模块系统   │  内核模块   │              │
│  └─────────────┴─────────────┴─────────────┘              │
├─────────────────────────────────────────────────────────────┤
│                     KernelPatch内核                         │
│  ┌─────────────┬─────────────┬─────────────┐              │
│  │  SuperKey  │  InlineHook │ SyscallHook │              │
│  │  超级权限   │  函数级Hook │ 系统调用Hook │              │
│  └─────────────┴─────────────┴─────────────┘              │
├─────────────────────────────────────────────────────────────┤
│                      Linux Kernel                           │
│              内核函数 | Syscall Table                       │
└─────────────────────────────────────────────────────────────┘
```

## 二、逐文件源码分析

### 2.1 文件：kp/kernel/kpatch.c

**路径**：kp/kernel/kpatch.c
**行数**：约900行
**语言**：C
**许可**：GPL-2.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `kpatch_init()` | 50-100 | 模块初始化 |
| `kpatch_exit()` | 110-130 | 模块退出 |
| `handle_supercall()` | 180-280 | 处理超级调用 |
| `kpatch_syscall()` | 350-450 | 系统调用处理 |
| `kpatch_creceive()` | 500-580 | 凭证接收 |
| `check_super_key()` | 650-720 | SuperKey检查 |

#### 关键代码：模块初始化

```c
// kp/kernel/kpatch.c - 行50-90
static int __init kpatch_init(void) {
    // 检查内核版本
    if (!check_kernel_version()) {
        pr_err("KernelPatch: Unsupported kernel version\n");
        return -EINVAL;
    }
    
    // 检查KALLSYMS支持
    if (!kallsyms_available()) {
        pr_err("KernelPatch: KALLSYMS not available\n");
        return -EINVAL;
    }
    
    // 分配SuperKey
    super_key = kzalloc(sizeof(struct super_key), GFP_KERNEL);
    if (!super_key) {
        return -ENOMEM;
    }
    
    // 初始化Hook列表
    INIT_LIST_HEAD(&kpatch_hooks);
    spin_lock_init(&hook_lock);
    
    // 注册proc接口
    kpatch_proc_init();
    
    // 获取sys_call_table
    sys_call_table = get_syscall_table();
    if (!sys_call_table) {
        pr_err("KernelPatch: Failed to get syscall table\n");
        return -EINVAL;
    }
    
    // 初始化SELinux支持
    kpatch_selinux_init();
    
    pr_info("KernelPatch: Initialized successfully\n");
    return 0;
}

static void __exit kpatch_exit(void) {
    // 移除所有Hook
    kpatch_remove_all_hooks();
    
    // 清理SELinux
    kpatch_selinux_exit();
    
    // 移除proc接口
    kpatch_proc_exit();
    
    // 释放SuperKey
    kfree(super_key);
    
    pr_info("KernelPatch: Exited\n");
}
```

#### 关键代码：SuperKey机制

```c
// kp/kernel/kpatch.c - 行650-700
static bool check_super_key(void) {
    // 检查当前进程是否持有SuperKey
    struct super_key_info *info = get_super_key_info(current);
    
    if (!info || !info->valid) {
        return false;
    }
    
    // 验证SuperKey
    if (memcmp(info->key, super_key->key, sizeof(super_key->key)) == 0) {
        return true;
    }
    
    return false;
}

static int verify_super_key(const char *key) {
    if (!key || !key[0]) {
        return -EINVAL;
    }
    
    // 比较SuperKey
    if (memcmp(key, super_key->key, strlen(super_key->key)) == 0) {
        // 设置当前进程的SuperKey状态
        struct super_key_info *info = current_super_key_info();
        info->valid = true;
        info->timestamp = jiffies;
        
        return 0;
    }
    
    return -EACCES;
}
```

#### 关键代码：超级调用处理

```c
// kp/kernel/kpatch.c - 行180-260
static long handle_supercall(unsigned long nr, unsigned long p1, 
                              unsigned long p2, unsigned long p3) {
    long ret = 0;
    
    switch (nr) {
        case SUPERCALL_HELLO: {
            // Hello检查
            struct supercall_hello __user *result = (void *)p1;
            if (put_user(SUPERCALL_HELLO_MAGIC, &result->magic)) {
                ret = -EFAULT;
            }
            break;
        }
        
        case SUPERCALL_SET_SUPER_KEY: {
            // 设置SuperKey
            ret = set_super_key((const char *)p1);
            break;
        }
        
        case SUPERCALL_VERIFY_KEY: {
            // 验证SuperKey
            ret = verify_super_key((const char *)p1);
            break;
        }
        
        case SUPERCALL_INLINE_HOOK: {
            // 安装Inline Hook
            struct inline_hook_data __user *data = (void *)p1;
            ret = kpatch_inline_hook_user(data);
            break;
        }
        
        case SUPERCALL_INLINE_UNHOOK: {
            // 移除Inline Hook
            void *target = (void *)p1;
            ret = kpatch_inline_unhook(target);
            break;
        }
        
        case SUPERCALL_GET_VERSION: {
            // 获取版本
            ret = KERNEL_PATCH_VERSION;
            break;
        }
        
        default:
            ret = -ENOSYS;
    }
    
    return ret;
}
```

---

### 2.2 文件：kp/kernel/hook/inline.c

**路径**：kp/kernel/hook/inline.c
**行数**：约400行
**语言**：C
**许可**：GPL-2.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `kpatch_inline_hook()` | 30-100 | 安装Inline Hook |
| `kpatch_inline_unhook()` | 120-150 | 移除Hook |
| `get_orig_code()` | 180-220 | 获取原始代码 |
| `patch_code()` | 280-340 | 修补代码 |
| `restore_code()` | 380-400 | 恢复代码 |

#### 关键代码：Inline Hook实现

```c
// kp/kernel/hook/inline.c - 行30-90
struct kpatch_hook {
    void *target;                      // 目标函数地址
    void *replace;                     // 替换函数地址
    void *orig;                        // 原始函数（用于调用原函数）
    unsigned char orig_code[32];       // 原始指令备份
    struct list_head list;
    spinlock_t lock;
};

int kpatch_inline_hook(void *target, void *replace, void **orig) {
    struct kpatch_hook *hook;
    
    // 分配Hook结构
    hook = kzalloc(sizeof(*hook), GFP_KERNEL);
    if (!hook)
        return -ENOMEM;
    
    // 保存原始指令（前32字节）
    memcpy(hook->orig_code, target, 32);
    hook->target = target;
    hook->replace = replace;
    
    // 创建跳转指令
    // ARM64: LDR X16, #8; BR X16; <target_address>
    unsigned char trampoline[] = {
        0x50, 0x00, 0x00, 0x58,   // LDR X16, #8 (PC+32)
        0x00, 0x01, 0x1F, 0xD6,   // BR X16
    };
    
    // 复制到原始位置
    memcpy(hook->orig, trampoline, 8);
    memcpy(hook->orig + 8, &target, 8);
    
    // 修改目标函数前8字节为跳转指令
    patch_code(target, replace);
    
    // 添加到Hook列表
    spin_lock(&hook_lock);
    list_add(&hook->list, &kpatch_hooks);
    spin_unlock(&hook_lock);
    
    // 返回原始函数地址
    if (orig)
        *orig = hook->orig;
    
    return 0;
}
```

#### 关键代码：代码修补

```c
// kp/kernel/hook/inline.c - 行280-330
static void patch_code(void *addr, void *hook) {
    unsigned char jmp_code[8];
    
    // 构建ARM64跳转指令
    unsigned long offset = (unsigned long)hook - (unsigned long)addr - 8;
    
    // 验证偏移量范围（128MB）
    if (offset > 0x07FFFFFF || offset < -(0x08000000)) {
        // 使用LDR/BR方式
        jmp_code[0] = 0x50;  // LDR X16, #8
        jmp_code[1] = 0x00;
        jmp_code[2] = 0x00;
        jmp_code[3] = 0x58;
        jmp_code[4] = 0x00;  // BR X16
        jmp_code[5] = 0x01;
        jmp_code[6] = 0x1F;
        jmp_code[7] = 0xD6;
        
        // 复制地址到下一条指令位置
        memcpy(addr + 8, &hook, 8);
    } else {
        // 直接使用B指令
        offset >>= 2;
        jmp_code[0] = 0x00;  // B #offset
        jmp_code[1] = (offset >> 5) & 0x7F;
        jmp_code[2] = ((offset & 0x1F) << 3) | ((offset >> 8) & 0x07);
        jmp_code[3] = 0x14;
    }
    
    // 使内存可写
    set_memory_rw((unsigned long)addr & PAGE_MASK, 1);
    
    // 原子写入
    memcpy(addr, jmp_code, min(8, get_patch_size(addr)));
    
    // 刷新缓存
    flush_icache_range((unsigned long)addr, 
                       (unsigned long)addr + 16);
}
```

---

### 2.3 文件：kp/kernel/hook/syscall.c

**路径**：kp/kernel/hook/syscall.c
**行数**：约300行
**语言**：C
**许可**：GPL-2.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `get_syscall_table()` | 30-70 | 获取sys_call_table |
| `kpatch_syscall_hook()` | 100-160 | Syscall Hook |
| `install_syscall_hook()` | 200-250 | 安装Syscall Hook |
| `remove_syscall_hook()` | 270-290 | 移除Syscall Hook |

#### 关键代码：Syscall Hook

```c
// kp/kernel/hook/syscall.c - 行30-65
static unsigned long **sys_call_table = NULL;

static unsigned long **get_syscall_table(void) {
    if (sys_call_table)
        return sys_call_table;
    
    // 方法1：通过kallsyms查找
    sys_call_table = (unsigned long **)kallsyms_lookup_name("sys_call_table");
    if (sys_call_table)
        return sys_call_table;
    
    // 方法2：扫描start_kernel
    sys_call_table = find_sys_call_table();
    if (sys_call_table)
        return sys_call_table;
    
    pr_err("KernelPatch: Cannot find sys_call_table\n");
    return NULL;
}

int verify_syscall_table(void) {
    unsigned long **table = get_syscall_table();
    if (!table)
        return -EINVAL;
    
    // 验证表的有效性
    if (table[__NR_close] != (unsigned long *)close) {
        pr_err("KernelPatch: sys_call_table verification failed\n");
        return -EINVAL;
    }
    
    return 0;
}
```

#### 关键代码：安装Syscall Hook

```c
// kp/kernel/hook/syscall.c - 行200-245
struct syscall_hook {
    int nr;                           // 系统调用号
    void *handler;                     // 处理函数
    void *orig;                       // 原始函数
    struct list_head list;
};

static LIST_HEAD(syscall_hooks);
static DEFINE_SPINLOCK(syscall_hook_lock);

int kpatch_syscall_hook(int nr, void *handler, void **orig) {
    struct syscall_hook *hook;
    unsigned long **table = get_syscall_table();
    
    if (!table)
        return -EINVAL;
    
    // 分配Hook结构
    hook = kzalloc(sizeof(*hook), GFP_KERNEL);
    if (!hook)
        return -ENOMEM;
    
    hook->nr = nr;
    hook->handler = handler;
    hook->orig = (void *)table[nr];
    
    // 使sys_call_table可写
    make_rw((void *)table);
    
    // 保存原始函数并替换
    table[nr] = (unsigned long)handler;
    
    // 恢复保护
    make_ro((void *)table);
    
    // 添加到Hook列表
    spin_lock(&syscall_hook_lock);
    list_add(&hook->list, &syscall_hooks);
    spin_unlock(&syscall_hook_lock);
    
    if (orig)
        *orig = hook->orig;
    
    return 0;
}

int kpatch_syscall_unhook(int nr) {
    struct syscall_hook *hook, *tmp;
    unsigned long **table = get_syscall_table();
    
    if (!table)
        return -EINVAL;
    
    spin_lock(&syscall_hook_lock);
    list_for_each_entry_safe(hook, tmp, &syscall_hooks, list) {
        if (hook->nr == nr) {
            // 恢复原始函数
            make_rw((void *)table);
            table[nr] = (unsigned long)hook->orig;
            make_ro((void *)table);
            
            // 从列表移除
            list_del(&hook->list);
            kfree(hook);
        }
    }
    spin_unlock(&syscall_hook_lock);
    
    return 0;
}
```

---

### 2.4 文件：apd/src/daemon.rs

**路径**：apd/src/daemon.rs
**行数**：约300行
**语言**：Rust
**许可**：GPL-3.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `main()` | 30-80 | 主入口 |
| `run_daemon()` | 120-180 | 运行守护进程 |
| `handle_request()` | 220-280 | 处理请求 |
| `su_request()` | 300-380 | SU请求处理 |

#### 关键代码：守护进程实现

```rust
// apd/src/daemon.rs - 行120-170
async fn run_daemon() -> Result<()> {
    let socket_path = "/dev/socket/apd";
    
    // 清理旧socket
    if std::path::Path::new(socket_path).exists() {
        std::fs::remove_file(socket_path)?;
    }
    
    // 创建Unix Socket
    let listener = UnixListener::bind(socket_path)?;
    
    // 设置权限（仅root可访问）
    let metadata = std::fs::metadata(socket_path)?;
    let mut perms = metadata.permissions();
    perms.set_mode(0o660);
    std::fs::set_permissions(socket_path, perms)?;
    
    // 设置所有者为root
    nix::unistd::chown(socket_path, Some(0), Some(0))?;
    
    // 设置SELinux上下文
    set_selinux_context(socket_path, "u:object_r:apd_socket:s0")?;
    
    // 进入主循环
    loop {
        match listener.accept().await {
            Ok((stream, _)) => {
                tokio::spawn(handle_connection(stream));
            }
            Err(e) => {
                log::error!("Accept error: {}", e);
            }
        }
    }
}

async fn handle_connection(stream: UnixStream) {
    let mut buf = [0u8; 4096];
    
    match stream.read(&mut buf).await {
        Ok(n) => {
            let request: Request = deserialize(&buf[..n]);
            let response = process_request(request).await;
            let _ = stream.write_all(&serialize(&response)).await;
        }
        Err(e) => {
            log::error!("Read error: {}", e);
        }
    }
}
```

---

### 2.5 文件：apd/src/module.rs

**路径**：apd/src/module.rs
**行数**：约350行
**语言**：Rust
**许可**：GPL-3.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `install_module()` | 30-100 | 安装模块 |
| `uninstall_module()` | 130-170 | 卸载模块 |
| `enable_module()` | 200-230 | 启用模块 |
| `disable_module()` | 260-290 | 禁用模块 |

#### 关键代码：模块安装

```rust
// apd/src/module.rs - 行30-90
pub fn install_module(zip_path: &Path) -> Result<()> {
    // 创建临时目录
    let temp_dir = TempDir::new("apatch_module_")?;
    
    // 解压ZIP
    unzip(zip_path, temp_dir.path())?;
    
    // 验证module.prop
    let prop_path = temp_dir.path().join("module.prop");
    if !prop_path.exists() {
        return Err(anyhow!("Invalid module: missing module.prop"));
    }
    
    // 解析module.prop
    let module_info = parse_module_prop(&prop_path)?;
    
    // 检查是否已有同名模块
    let target_dir = Path::new("/data/adb/apd/modules").join(&module_info.id);
    if target_dir.exists() {
        // 卸载旧版本
        uninstall_module(&module_info.id)?;
    }
    
    // 创建目标目录
    std::fs::create_dir_all(&target_dir)?;
    
    // 复制文件
    copy_dir(temp_dir.path(), &target_dir)?;
    
    // 如果是KPM（内核模块），安装到内核
    if module_info.is_kpm {
        install_kpm(&target_dir)?;
    }
    
    // 设置权限
    set_module_permissions(&target_dir)?;
    
    Ok(())
}

pub fn uninstall_module(module_id: &str) -> Result<()> {
    let module_dir = Path::new("/data/adb/apd/modules").join(module_id);
    
    if !module_dir.exists() {
        return Err(anyhow!("Module not found: {}", module_id));
    }
    
    // 如果是KPM，卸载内核模块
    let prop_path = module_dir.join("module.prop");
    if prop_path.exists() {
        let info = parse_module_prop(&prop_path)?;
        if info.is_kpm {
            uninstall_kpm(&info.id)?;
        }
    }
    
    // 删除模块目录
    std::fs::remove_dir_all(&module_dir)?;
    
    Ok(())
}
```

---

## 三、核心流程追踪

### 3.1 SuperKey验证流程

```
用户首次启动APatch
    ↓
设置SuperKey
    ↓
保存到/data/adb/apd/superkey
    ↓
后续使用时：
    ↓
读取superkey文件
    ↓
调用SUPERCALL_VERIFY_KEY
    ↓
内核验证SuperKey
    ↓
设置当前进程SuperKey状态
    ↓
允许执行特权操作
```

### 3.2 Inline Hook流程

```
KPM模块调用kpatch_inline_hook()
    ↓
验证SuperKey权限
    ↓
分配Hook结构
    ↓
备份原始代码（前32字节）
    ↓
构建跳转trampoline
    ↓
修改目标函数入口
    ↓
添加到Hook列表
    ↓
Hook生效
```

### 3.3 模块加载流程

```
APatch Manager启动
    ↓
APD守护进程启动
    ↓
读取/data/adb/apd/modules/
    ↓
解析每个模块的module.prop
    ↓
如果是APM（应用模块）：
    → 执行post-fs-data.sh
    → 应用OverlayFS挂载
    → 执行service.sh
    ↓
如果是KPM（内核模块）：
    → 调用SUPERCALL加载内核模块
    → 内核加载.ko文件
    ↓
模块加载完成
```

## 四、数据结构详解

### 4.1 inline_hook_data

```c
// kp/include/hook.h - 行30-60
struct inline_hook_data {
    void __user *target;        // 目标函数地址
    void __user *replace;       // 替换函数地址
    void __user **orig;         // 原始函数地址输出
};
```

### 4.2 supercall命令

```c
// kp/include/supercall.h - 行20-60
#define SUPERCALL_HELLO           0
#define SUPERCALL_SET_SUPER_KEY   1
#define SUPERCALL_VERIFY_KEY      2
#define SUPERCALL_INLINE_HOOK     3
#define SUPERCALL_INLINE_UNHOOK   4
#define SUPERCALL_SYSCALL_HOOK    5
#define SUPERCALL_SYSCALL_UNHOOK  6
#define SUPERCALL_GET_VERSION     7
#define SUPERCALL_LOAD_KPM        8
#define SUPERCALL_UNLOAD_KPM      9

struct supercall_hello {
    int magic;
    int version;
};
```

### 4.3 APM模块配置

```json
// module.json - APM模块配置
{
    "name": "Example Module",
    "version": "1.0.0",
    "versionCode": 1,
    "author": "Author",
    "description": "Module description",
    "minApVersion": 10700,
    "arch": ["arm64-v8a"],
    "minKernelVersion": 318,
    "maxKernelVersion": 612
}
```

## 五、常见误区

### 5.1 与Magisk对比
| 特性 | APatch | Magisk |
|------|--------|--------|
| 基础 | KernelPatch内核 | Init替换 |
| Hook方式 | inline+syscall | 用户空间 |
| 模块兼容 | Magisk风格 | Native |
| 权限 | SuperKey | su |
| ARM64支持 | ✓ | ✓ |
| ARM支持 | ✗ | ✓ |

### 5.2 SuperKey安全风险
- **误区**：SuperKey只是另一个root密码
- **真相**：SuperKey比root更高权限，可绕过所有内核安全检查

### 5.3 KPM与APM混淆
- **误区**：两种模块可以互换
- **真相**：KPM在内核空间运行，APM在用户空间运行

## 六、延伸阅读

### 官方资源
- [APatch官方网站](https://apatch.dev/)
- [APatch GitHub仓库](https://github.com/bmax121/APatch)
- [KernelPatch GitHub仓库](https://github.com/bmax121/KernelPatch)

### 技术文档
- [APatch KPM开发指南](https://apatch.dev/guide/kpm.html)
- [APatch APM开发指南](https://apatch.dev/guide/apm.html)
- [KernelPatch内核Hook原理](https://github.com/bmax121/KernelPatch)

### 技术深度解析
- [APatch KPM模块开发终极指南-CSDN](https://blog.csdn.net/gitblog_01016/article/details/151036625)
- [APatch新一代Android内核Root解决方案-CSDN](https://blog.csdn.net/weishi122/article/details/149189355)

### 相关项目
- [SUSFS4KSU](https://github.com/sidex15/susfs4ksu-module) - Root隐藏模块
- Hybrid Mount（无公开仓库，社区模块） - 混合挂载模块
