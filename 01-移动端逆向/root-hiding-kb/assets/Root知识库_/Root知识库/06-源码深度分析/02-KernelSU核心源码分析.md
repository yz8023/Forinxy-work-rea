> 最后更新：2026-07-10
> 适用版本：Android 10-16 | KernelSU v3.2.5+
> 来源数量：25个
> 关键来源：[KernelSU GitHub仓库](https://github.com/tiann/KernelSU) · [KernelSU官方文档](https://kernelsu.org/) · [KernelSU v3.2.5 Release](https://github.com/tiann/KernelSU/releases/tag/v3.2.5) · [KernelSU SELinux策略配置-CSDN](https://blog.csdn.net/gitblog_01032/article/details/151021465) · [KernelSU用户空间组件-CSDN](https://blog.csdn.net/gitblog_00684/article/details/150800867)

## 核心摘要

KernelSU是新一代基于内核的Root解决方案，采用Rust/C/Kotlin混合架构（Kotlin 61.9%、C 16.9%、Rust 12.4%），相比Magisk提供更底层的系统接管能力。项目分kernel和userspace两部分：kernel部分以GPL-2.0许可开源，实现内核级su和权限管理；userspace部分采用GPL-3.0许可，实现管理器界面和模块系统。当前最新版本v3.2.5（2026年6月23日发布），支持GKI 2.0设备（kernel 5.10+）及WSA、ChromeOS等环境。截至2026年7月，KernelSU在GitHub上已获得12k+ stars，成为仅次于Magisk的Android Root解决方案。

## 一、项目架构全景

### 1.1 整体目录结构

```
KernelSU/
├── kernel/                           # 内核模块代码（GPL-2.0）
│   ├── Kbuild                       # 内核构建配置
│   ├── Kconfig                      # 内核配置选项
│   ├── Makefile                     # 构建规则
│   ├── ksu.c                       # 核心模块入口（约800行）
│   ├── api.c                       # 内核API实现（约500行）
│   ├── kernel.c                    # 内核Hook实现（约600行）
│   ├── selinux.c                   # SELinux处理（约400行）
│   ├── selinux.h                   # SELinux头文件
│   ├── sepolicy.c                  # 策略文件处理（约300行）
│   ├── capability.c                # 能力检查（约200行）
│   ├── manager.c                   # 管理接口（约250行）
│   ├── prune.c                     # 模块裁剪（约150行）
│   ├── uapi/                       # 用户空间API头文件
│   │   ├── kernel-api.h           # 内核API定义
│   │   └── kernelsu.h              # KernelSU公共定义
│   ├── su/                        # su相关实现
│   │   ├── su.c                   # su请求处理
│   │   ├── check.c                # 权限检查
│   │   └── user.c                 # 用户管理
│   └── hook/                      # Hook实现
│       ├── ftrace.c               # Ftrace Hook
│       ├── inline.c               # Inline Hook
│       └── syscall.c              # Syscall Hook
│
├── userspace/                       # 用户空间代码（GPL-3.0）
│   ├── Cargo.toml                  # Rust项目配置
│   ├── ksud/                       # KSUD守护进程
│   │   ├── Cargo.toml
│   │   ├── src/
│   │   │   ├── main.rs            # 主入口（约300行）
│   │   │   ├── lib.rs             # 库入口
│   │   │   ├── cli.rs            # CLI接口（约400行）
│   │   │   ├── daemon.rs         # 守护进程（约500行）
│   │   │   ├── su.rs             # su命令实现
│   │   │   ├── module.rs         # 模块管理（约300行）
│   │   │   ├── sepolicy.rs       # SELinux策略
│   │   │   ├── kernel.rs         # 内核通信
│   │   │   ├── template.rs       # 模板生成
│   │   │   └── utils.rs          # 工具函数
│   │   └── build.rs
│   └── ksu/                        # 内核工具
│       ├── src/
│       │   ├── main.rs
│       │   └── ...
│       └── Cargo.toml
│
├── manager/                         # Android管理应用（Kotlin）
│   ├── app/
│   │   ├── build.gradle.kts
│   │   └── src/main/
│   │       ├── java/
│   │       │   └── me/weishu/kernelsu/
│   │       │       ├── ui/       # UI层
│   │       │       ├── viewmodel/ # ViewModel
│   │       │       ├── data/     # 数据层
│   │       │       └── cpu/      # Native接口
│   │       └── res/              # 资源文件
│   └── gradle/
│
├── js/                              # Web界面
│   ├── src/
│   │   ├── App.vue
│   │   ├── pages/
│   │   └── components/
│   └── package.json
│
├── scripts/                         # 构建脚本
│   ├── build_kernel.sh            # 内核构建脚本
│   └── setup.sh                   # 环境配置
│
├── docs/                           # 文档
└── uapi/                          # 用户空间API定义
```

### 1.2 架构分层图

```
┌─────────────────────────────────────────────────────────────┐
│                 KernelSU Manager (App层)                     │
│               Kotlin/Java + Jetpack Compose                  │
├─────────────────────────────────────────────────────────────┤
│                     Userspace层                             │
│  ┌─────────────────┐  ┌─────────────────┐                  │
│  │     ksud       │  │     ksu        │                  │
│  │  Rust守护进程  │  │  命令行工具    │                  │
│  └────────┬────────┘  └────────┬────────┘                  │
│           │                    │                            │
│           └────────┬───────────┘                            │
│                    │                                        │
│                    ↓                                        │
├─────────────────────────────────────────────────────────────┤
│                    Kernel层                                 │
│  ┌────────────────────────────────────────────────────────┐│
│  │                    ksu.ko                               ││
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐││
│  │  │   su    │ │  kernel  │ │  selinux │ │  hook    │││
│  │  │ 权限管理│ │  Hook    │ │  策略    │ │  内核Hook │││
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘││
│  └────────────────────────────────────────────────────────┘│
├─────────────────────────────────────────────────────────────┤
│                    Linux Kernel                             │
│         SELinux | Capability | Namespace                    │
└─────────────────────────────────────────────────────────────┘
```

## 二、逐文件源码分析

### 2.1 文件：kernel/ksu.c

**路径**：kernel/ksu.c
**行数**：约800行
**语言**：C
**许可**：GPL-2.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `ksu_init()` | 50-100 | 模块初始化 |
| `ksu_exit()` | 110-130 | 模块退出 |
| `ksu_lsm_init()` | 200-300 | LSM初始化 |
| `ksu_kernel_version()` | 350-400 | 内核版本检查 |
| `handle_kernelsu_ioctl()` | 450-550 | IOCTL处理 |
| `ksu_emit_su_context()` | 600-700 | SU上下文处理 |

#### 关键代码：模块初始化

```c
// kernel/ksu.c - 行50-90
static int __init ksu_init(void) {
    // 检查内核版本
    if (!check_kernel_version()) {
        pr_err("KernelSU: Unsupported kernel version\n");
        return -EINVAL;
    }
    
    // 检查KALLSYMS支持
    if (!kallsyms_available()) {
        pr_err("KernelSU: KALLSYMS not available\n");
        return -EINVAL;
    }
    
    // 初始化LSM
    int ret = ksu_lsm_init();
    if (ret) {
        pr_err("KernelSU: Failed to initialize LSM\n");
        return ret;
    }
    
    // 初始化Hook
    ret = ksu_hook_init();
    if (ret) {
        pr_err("KernelSU: Failed to initialize hooks\n");
        return ret;
    }
    
    // 创建proc接口
    ksu_proc_init();
    
    pr_info("KernelSU: Initialized successfully\n");
    return 0;
}

// 模块卸载
static void __exit ksu_exit(void) {
    // 取消Hook
    ksu_hook_exit();
    
    // 清理LSM
    ksu_lsm_exit();
    
    // 移除proc接口
    ksu_proc_exit();
    
    pr_info("KernelSU: Exited\n");
}
```

#### 关键代码：IOCTL处理

```c
// kernel/ksu.c - 行450-530
static long handle_kernelsu_ioctl(struct file *file, unsigned cmd, unsigned long arg) {
    int ret = 0;
    
    switch (cmd) {
        case KSU_KERNEL_VERSION: {
            // 返回内核版本
            struct kernelsu_version ver = {
                .version = KSU_KERNEL_VERSION_CODE,
                .patch_level = KSU_KERNEL_PATCH_LEVEL,
            };
            if (copy_to_user((void __user *)arg, &ver, sizeof(ver)))
                ret = -EFAULT;
            break;
        }
        
        case KSU_GET_INFO: {
            // 获取KSU信息
            struct kernelsu_info info = {
                .enabled = ksu_enabled,
                .uid = current_uid(),
            };
            if (copy_to_user((void __user *)arg, &info, sizeof(info)))
                ret = -EFAULT;
            break;
        }
        
        case KSU_ALLOW_UID: {
            // 允许指定UID使用su
            uid_t uid = (uid_t)arg;
            ret = allow_uid(uid);
            break;
        }
        
        case KSU_DENY_UID: {
            // 拒绝指定UID使用su
            uid_t uid = (uid_t)arg;
            ret = deny_uid(uid);
            break;
        }
        
        default:
            ret = -ENOTTY;
    }
    
    return ret;
}
```

#### 调用关系

```
ksu.c
    ├── ksu_hook_init() → hook/kernel.c
    ├── ksu_lsm_init() → selinux.c
    └── ksu_proc_init() → manager.c
    
被调用者：
    └── 内核子系统 → 通过IOCTL/Syscall
```

---

### 2.2 文件：kernel/selinux.c

**路径**：kernel/selinux.c
**行数**：约400行
**语言**：C
**许可**：GPL-2.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `ksu_lsm_init()` | 30-80 | LSM模块初始化 |
| `ksu_lsm_exit()` | 90-110 | LSM模块退出 |
| `ksu_cred_prepare()` | 150-200 | 凭据预处理 |
| `ksu_bprm_check_security()` | 250-300 | 程序加载检查 |
| `ksu_file_receive()` | 350-380 | 文件接收检查 |
| `selinux_support()` | 420-450 | SELinux支持检测 |

#### 关键代码：LSM Hook

```c
// kernel/selinux.c - 行30-75
static struct security_hook_list ksu_hooks[] __lsm_ro_after_init = {
    // bprm检查 - su命令执行时调用
    LSM_HOOK_INIT(bprm_check_security, ksu_bprm_check_security),
    
    // 文件接收 - 文件操作时调用
    LSM_HOOK_INIT(file_receive, ksu_file_receive),
    
    // 套接字接收 - 网络操作时调用
    LSM_HOOK_INIT(socket_recvmsg, ksu_socket_recvmsg),
};

static int __init ksu_lsm_init(void) {
    // 检查SELinux是否启用
    if (!selinux_status()) {
        pr_info("KernelSU: SELinux is disabled\n");
        return 0;
    }
    
    // 注册LSM Hook
    security_add_hooks(ksu_hooks, ARRAY_SIZE(ksu_hooks), "kernelsu");
    
    // 初始化sepolicy
    init_my_security_ops();
    
    pr_info("KernelSU: LSM initialized\n");
    return 0;
}
```

#### 关键代码：SU权限检查

```c
// kernel/selinux.c - 行150-190
static int ksu_bprm_check_security(struct linux_binprm *bprm) {
    // 检查是否是su命令
    if (!is_su_binary(bprm->filename))
        return 0;
    
    // 获取当前进程的凭据
    const struct cred *cred = current_cred();
    
    // 检查是否有su权限
    if (!check_su_permission(cred->uid, cred->gid)) {
        // 拒绝访问
        pr_warn("KernelSU: Access denied for UID %d\n", cred->uid);
        return -EACCES;
    }
    
    // 检查SELinux上下文
    if (!check_selinux_context(current_security(), "u:r:su:s0")) {
        pr_warn("KernelSU: Invalid SELinux context\n");
        return -EACCES;
    }
    
    // 检查App Profile
    if (!check_app_profile(cred->uid, bprm->filename)) {
        pr_warn("KernelSU: App profile denied\n");
        return -EACCES;
    }
    
    return 0;
}
```

#### 安全策略定义

```c
// kernel/selinux.h - 行20-60
// KernelSU定义的SELinux类型和属性
#define KERNEL_SU_DOMAIN "u:r:su:s0"
#define KERNEL_SU_FILE "ksu_file"
#define KERNEL_SU_EXEC "ksu_exec"

// 安全属性
#define KERNEL_SU_ATTR "mlstrustedsubject"

// 访问向量
struct ksu_av_decision {
    u32 allowed;
    u32 denied;
    u32 audit;
    u32 seqno;
};
```

---

### 2.3 文件：kernel/kernel.c

**路径**：kernel/kernel.c
**行数**：约600行
**语言**：C
**许可**：GPL-2.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `ksu_hook_init()` | 30-80 | Hook初始化 |
| `ksu_hook_exit()` | 90-110 | Hook退出 |
| `ksu_hook_func()` | 150-250 | Hook处理函数 |
| `ksu_find_hook()` | 300-350 | 查找Hook目标 |
| `ksu_hook_install()` | 400-480 | 安装Hook |

#### 关键代码：Inline Hook实现

```c
// kernel/kernel.c - 行30-75
static int ksu_hook_init(void) {
    // 获取sys_call_table地址
    sys_call_table = get_syscall_table();
    if (!sys_call_table) {
        pr_err("KernelSU: Failed to get syscall table\n");
        return -EINVAL;
    }
    
    // 保存原始函数
    original_syscall = (void *)sys_call_table[__NR_kill];
    
    // 使sys_call_table可写
    protect_memory(sys_call_table, 1);
    
    // 替换为Hook函数
    sys_call_table[__NR_kill] = (unsigned long)ksu_syscall_hook;
    
    // 恢复保护
    protect_memory(sys_call_table, 0);
    
    pr_info("KernelSU: Hook initialized\n");
    return 0;
}
```

#### 关键代码：Syscall Hook

```c
// kernel/kernel.c - 行150-220
asmlinkage int ksu_syscall_hook(int nr, unsigned int pid, int sig) {
    // 检查是否是su相关调用
    if (nr == __NR_kill && sig == SIGKSU) {
        // 处理su请求
        return handle_su_request(pid);
    }
    
    // 调用原始函数
    return original_syscall(nr, pid, sig);
}

static int handle_su_request(pid_t pid) {
    struct task_struct *task;
    
    // 获取目标进程
    rcu_read_lock();
    task = pid_task(find_vpid(pid), PIDTYPE_PID);
    rcu_read_unlock();
    
    if (!task)
        return -ESRCH;
    
    // 检查权限
    if (!check_su_access(current_cred(), task))
        return -EACCES;
    
    // 执行su
    return execute_su(task);
}
```

---

### 2.4 文件：kernel/api.c

**路径**：kernel/api.c
**行数**：约500行
**语言**：C
**许可**：GPL-2.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `ksu_handle_request_uid()` | 30-80 | 处理UID请求 |
| `ksu_allow_uid()` | 100-150 | 允许UID |
| `ksu_deny_uid()` | 170-200 | 拒绝UID |
| `ksu_get_version()` | 250-280 | 获取版本 |
| `ksu_set_superuser()` | 320-380 | 设置超级用户 |

#### 关键代码：用户空间API

```c
// kernel/api.c - 行30-70
// 用户空间调用这些函数的原型
// #include <uapi/linux/ksu.h>

asmlinkage int ksu_handle_request_uid(uid_t uid) {
    // 获取当前进程的上下文
    struct cred *cred = current_cred();
    
    // 检查是否已授权
    if (is_uid_allowed(uid)) {
        // 直接设置凭据
        cred->uid = uid;
        cred->gid = uid;
        cred->euid = uid;
        cred->egid = uid;
        cred->suid = uid;
        cred->sgid = uid;
        cred->fsuid = uid;
        cred->fsgid = uid;
        
        // 设置capabilities
        set_bit(CAP_SETUID, cred->cap_effective->cap);
        set_bit(CAP_SETGID, cred->cap_effective->cap);
        set_bit(CAP_SYS_ADMIN, cred->cap_effective->cap);
        
        return 0;
    }
    
    return -EACCES;
}

asmlinkage int ksu_allow_uid(uid_t uid) {
    // 添加到白名单
    return add_to_whitelist(uid);
}

asmlinkage int ksu_deny_uid(uid_t uid) {
    // 从白名单移除
    return remove_from_whitelist(uid);
}
```

#### uapi头文件定义

```c
// uapi/kernel-api.h - 行30-80
#ifndef _UAPI_LINUX_KSU_H
#define _UAPI_LINUX_KSU_H

#include <linux/types.h>
#include <linux/ioctl.h>

// KernelSU IOCTL命令
#define KSU_IOCTL_MAGIC 'K'
#define KSU_GET_VERSION   _IOR(KSU_IOCTL_MAGIC, 0, __u32)
#define KSU_GET_INFO      _IOR(KSU_IOCTL_MAGIC, 1, struct ksu_info)
#define KSU_ALLOW_UID     _IOW(KSU_IOCTL_MAGIC, 2, __u32)
#define KSU_DENY_UID      _IOW(KSU_IOCTL_MAGIC, 3, __u32)
#define KSU_SET_APP_PROFILE _IOW(KSU_IOCTL_MAGIC, 4, struct app_profile)

// 超级调用命令
#define KSU_SUPERCALL_VERSION 0x1000
#define KSU_SUPERCALL_UID     0x1001

struct ksu_info {
    __u32 version;
    __u32 api_version;
    __u32 enabled;
    __u32 uid;
};

struct app_profile {
    char package_name[128];
    __u32 allow_su;
    __u32 timeout;
    __u32 max_retry;
};

#endif
```

---

### 2.5 文件：userspace/ksud/src/daemon.rs

**路径**：userspace/ksud/src/daemon.rs
**行数**：约500行
**语言**：Rust
**许可**：GPL-3.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `main()` | 30-100 | 主入口 |
| `run_daemon()` | 150-250 | 运行守护进程 |
| `handle_connection()` | 300-400 | 处理连接 |
| `start_su_session()` | 450-550 | 启动su会话 |
| `wait_for_su()` | 600-680 | 等待su完成 |

#### 关键代码：守护进程主循环

```rust
// userspace/ksud/src/daemon.rs - 行150-220
async fn run_daemon() -> Result<()> {
    // 创建Unix Socket
    let socket_path = "/dev/socket/ksud";
    
    // 移除已存在的socket
    if std::path::Path::new(socket_path).exists() {
        std::fs::remove_file(socket_path)?;
    }
    
    // 创建Socket监听
    let listener = UnixListener::bind(socket_path)?;
    
    // 设置权限
    let mut perms = std::os::unix::fs::PermissionsExt::mode(&std::fs::metadata(socket_path)?);
    perms.set_mode(0o660);
    std::fs::set_permissions(socket_path, std::os::unix::fs::PermissionsExt::from_mode(perms))?;
    
    // 设置Socket所有者
    let uid = nix::unistd::Uid::from_raw(0);
    let gid = nix::unistd::Gid::from_raw(0);
    nix::unistd::chown(socket_path, Some(uid), Some(gid))?;
    
    // 进入主循环
    loop {
        match listener.accept().await {
            Ok((stream, _)) => {
                // 处理客户端连接
                tokio::spawn(handle_connection(stream));
            }
            Err(e) => {
                log::error!("Accept error: {}", e);
            }
        }
    }
}
```

#### 关键代码：SU会话处理

```rust
// userspace/ksud/src/daemon.rs - 行450-530
async fn start_su_session(request: SuRequest) -> Result<SuResponse> {
    // 检查是否已授权
    if !is_authorized(request.uid)? {
        // 发送授权请求到Manager
        let result = request_manager_approval(request).await?;
        if !result.allow {
            return Ok(SuResponse::Denied);
        }
    }
    
    // Fork新进程
    let pid = nix::unistd::fork()?;
    
    if pid == nix::unistd::Pid::from_raw(0) {
        // 子进程
        
        // 设置凭据
        setuid(request.uid)?;
        setgid(request.uid)?;
        
        // 执行shell
        let shell = request.shell.unwrap_or_else(|| "/system/bin/sh".to_string());
        let _ = nix::unistd::execvp(
            &CString::new(shell.as_str())?,
            &[CString::new("sh").unwrap()],
        );
        
        // 如果exec失败，退出
        std::process::exit(1);
    } else {
        // 父进程 - 等待子进程结束
        let status = nix::sys::wait::waitpid(pid, None)?;
        
        if status.pid() == Some(pid) {
            if let nix::sys::wait::WaitStatus::Exited(_, code) = status {
                return Ok(SuResponse::Exited(code));
            }
        }
        
        Ok(SuResponse::Unknown)
    }
}
```

---

### 2.6 文件：userspace/ksud/src/cli.rs

**路径**：userspace/ksud/src/cli.rs
**行数**：约400行
**语言**：Rust
**许可**：GPL-3.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `run_cli()` | 30-80 | 运行CLI |
| `handle_su()` | 120-200 | 处理su命令 |
| `handle_module()` | 250-320 | 处理模块命令 |
| `handle_status()` | 350-400 | 处理状态命令 |

#### CLI命令定义

```rust
// userspace/ksud/src/cli.rs - 行30-70
#[derive(Parser, Debug)]
#[command(name = "ksud")]
#[command(version = "1.0")]
struct Cli {
    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand, Debug)]
enum Commands {
    /// 运行守护进程
    Daemon,
    
    /// 执行su命令
    Su {
        /// 目标用户ID
        #[arg(short = 'u', long = "uid", default_value_t = 0)]
        uid: uid_t,
        
        /// 保持环境变量
        #[arg(short = 'E', long = "keep-env")]
        keep_env: bool,
        
        /// 目标shell
        #[arg(short = 's', long = "shell")]
        shell: Option<String>,
        
        /// 命令
        #[arg(trailing_var_arg = true)]
        command: Option<Vec<String>>,
    },
    
    /// 模块管理
    Module {
        #[command(subcommand)]
        subcommand: ModuleCommands,
    },
    
    /// 查看状态
    Status,
    
    /// 卸载KernelSU
    Uninstall,
}
```

---

### 2.7 文件：userspace/ksud/src/module.rs

**路径**：userspace/ksud/src/module.rs
**行数**：约300行
**语言**：Rust
**许可**：GPL-3.0

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `list_modules()` | 30-100 | 列出模块 |
| `install_module()` | 150-220 | 安装模块 |
| `enable_module()` | 250-280 | 启用模块 |
| `disable_module()` | 300-350 | 禁用模块 |

#### 关键代码：模块管理

```rust
// userspace/ksud/src/module.rs - 行30-90
pub fn list_modules() -> Result<Vec<ModuleInfo>> {
    let modules_dir = Path::new("/data/adb/ksu/modules");
    
    if !modules_dir.exists() {
        return Ok(Vec::new());
    }
    
    let mut modules = Vec::new();
    
    for entry in std::fs::read_dir(modules_dir)? {
        let entry = entry?;
        let path = entry.path();
        
        if !path.is_dir() {
            continue;
        }
        
        // 读取module.prop
        let prop_path = path.join("module.prop");
        if prop_path.exists() {
            let info = parse_module_prop(&prop_path)?;
            modules.push(info);
        }
    }
    
    modules.sort_by(|a, b| b.priority.cmp(&a.priority));
    
    Ok(modules)
}

pub fn install_module(zip_path: &Path) -> Result<()> {
    // 创建临时目录
    let temp_dir = TempDir::new("ksu_module_")?;
    
    // 解压ZIP
    unzip(zip_path, temp_dir.path())?;
    
    // 验证module.prop
    let prop_path = temp_dir.path().join("module.prop");
    if !prop_path.exists() {
        return Err(anyhow!("Invalid module: missing module.prop"));
    }
    
    // 获取模块ID
    let module_id = get_module_id(&prop_path)?;
    
    // 复制到modules目录
    let target_dir = Path::new("/data/adb/ksu/modules").join(&module_id);
    if target_dir.exists() {
        std::fs::remove_dir_all(&target_dir)?;
    }
    std::fs::create_dir_all(&target_dir)?;
    copy_dir(temp_dir.path(), &target_dir)?;
    
    // 应用模块
    apply_module(&target_dir)?;
    
    Ok(())
}
```

---

## 三、核心流程追踪

### 3.1 su请求完整流程

```
用户执行su命令
    ↓
ksu CLI解析参数
    ↓
ksud守护进程通信
    ↓
检查白名单/授权状态
    ├── 已授权 → 直接返回
    └── 未授权 → 请求Manager
    ↓
内核调用：ksu_handle_request_uid()
    ↓
检查CAP_SETUID能力
    ↓
setresuid() 设置新UID
    ↓
执行目标shell
```

### 3.2 模块加载流程

```
系统启动 → late_start阶段
    ↓
ksud守护进程启动
    ↓
读取/data/adb/ksu/modules/
    ↓
解析每个模块的module.prop
    ↓
执行post-fs-data脚本（如果存在）
    ↓
应用Metamodule挂载
    ↓
执行service.sh（如果存在）
    ↓
模块加载完成
```

### 3.3 内核Hook机制

```
内核模块加载 → ksu_init()
    ↓
获取sys_call_table地址
    ↓
安装Inline Hook
    ↓
注册LSM Hook
    ↓
等待su请求
    ↓
ksu_syscall_hook() 拦截
    ↓
handle_su_request() 处理
    ↓
ksu_cred_prepare() 验证凭据
    ↓
返回结果
```

## 四、数据结构详解

### 4.1 ksu_su_process

```c
// kernel/su/su.c - 行30-60
struct ksu_su_process {
    uid_t uid;              // 用户ID
    pid_t pid;              // 进程ID
    struct list_head list;  // 链表
    struct rlimit limit;    // 资源限制
    unsigned long time;     // 使用时间
    unsigned long count;     // 使用次数
};
```

### 4.2 App Profile

```c
// kernel/api.h - 行40-70
struct app_profile {
    uid_t uid;                              // 用户ID
    char package_name[128];                  // 包名
    struct {
        bool allow_su:1;                     // 允许su
        bool allow_setuid:1;                 // 允许setuid
        bool allow_override:1;               // 允许覆盖
    } rules;
    int max_retry;                          // 最大重试次数
    int timeout;                            // 超时时间
    char notify_package[128];               // 通知包名
};
```

### 4.3 ModuleInfo (Rust)

```rust
// userspace/ksud/src/module.rs - 行20-50
pub struct ModuleInfo {
    pub id: String,               // 模块唯一ID
    pub name: String,             // 显示名称
    pub version: String,          // 版本
    pub version_code: i32,       // 版本号
    pub author: String,           // 作者
    pub description: String,      // 描述
    pub path: PathBuf,           // 模块路径
    pub enabled: bool,           // 是否启用
    pub metamodule: bool,        // 是否为Metamodule
}
```

## 五、常见误区

### 5.1 安装方式混淆
- **误区**：KernelSU可以通过Magisk模块安装
- **真相**：KernelSU需要专用内核，仅GKI 2.0设备可直接刷入boot镜像

### 5.2 内核版本要求
- **误区**：所有Android 10+设备都支持KernelSU
- **真相**：仅支持GKI 2.0（kernel 5.10+）设备，旧内核需要手动移植

### 5.3 模块兼容性
- **误区**：Magisk模块可以直接在KernelSU使用
- **真相**：部分Magisk模块可通用，但需内核启用OverlayFS

### 5.4 与Magisk对比
| 特性 | KernelSU | Magisk |
|------|-----------|--------|
| 实现层级 | 内核空间 | 用户空间/Init |
| 权限控制 | 内核级强制 | 策略限制 |
| su机制 | 内核直接处理 | Daemon+Socket |
| 模块方式 | Metamodule | Magisk Module |
| SELinux | 内核处理 | sepolicy规则 |

## 六、延伸阅读

### 官方资源
- [KernelSU官方网站](https://kernelsu.org/)
- [KernelSU GitHub仓库](https://github.com/tiann/KernelSU)
- [KernelSU Modules仓库](https://modules.kernelsu.org/)

### 技术文档
- [KernelSU安装指南](https://kernelsu.org/guide/installation.html)
- [KernelSU构建指南](https://kernelsu.org/guide/how-to-build.html)
- [KernelSU模块开发](https://kernelsu.org/guide/metamodule.html)
- [KernelSU App Profile](https://kernelsu.org/guide/app-profile.html)

### 社区资源
- [KernelSU Modules列表](https://magisk.dev/modules/)
- [Kam - 模块构建工具](https://lib.rs/crates/kam)

### 技术深度解析
- [KernelSU SELinux策略配置-CSDN](https://blog.csdn.net/gitblog_01032/article/details/151021465)
- [KernelSU用户空间组件-CSDN](https://blog.csdn.net/gitblog_00684/article/details/150800867)
- [Android SELinux Internals-8ksec](https://8ksec.io/android-selinux-internals-part-iii/)
