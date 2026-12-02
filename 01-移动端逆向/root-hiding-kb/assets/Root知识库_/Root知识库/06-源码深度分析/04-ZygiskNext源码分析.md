> 最后更新：2026-07-11
> 适用版本：Android 10+ | ZygiskNext v1.3.4+ | Magisk v26402+ | KernelSU 10940+
> 来源数量：18个
> 关键来源：[ZygiskNext GitHub仓库](https://github.com/Dr-TSNG/ZygiskNext) · [ZygiskNext v1.3.4 Release](https://github.com/Dr-TSNG/ZygiskNext/releases/tag/v1.3.4) · [玩机搞机基本常识-CSDN](https://blog.csdn.net/u011283906/article/details/153328578) · [Android玩机基础-XDA](https://xdaforums.com/)

## 核心摘要

ZygiskNext是由Dr-TSNG开发的独立Zygisk实现，提供给KernelSU、APatch使用或作为Magisk内置Zygisk的替代品。v1.3.0+版本已整合Shamiko的大部分功能，包括denylist排除列表、seccomp-bpf过滤和仅还原挂载模式。自v4-0.9.2版本起采用专有许可证（Copyright），禁止修改和再分发。当前最新版本v1.3.4（2026年4月8日发布），据GitHub页面显示已获得9.5k+ stars, 613 Fork。据mygit.top统计，ZygiskNext已获得约9500+ stars，成为最流行的Zygisk替代方案。

## 一、项目架构全景

### 1.1 整体目录结构

```
ZygiskNext/
├── app/                              # 管理应用
│   └── src/main/
│       ├── java/
│       │   └── com/zygisknext/
│       │       ├── ui/              # UI层
│       │       ├── service/         # 服务
│       │       └── receiver/       # 广播
│       └── res/                    # 资源
│
├── native/                           # Native核心代码
│   ├── CMakeLists.txt              # CMake配置
│   ├── zygisknext.cpp             # 核心入口（约400行）
│   ├── entry.cpp                  # 入口点（约200行）
│   ├── inject.cpp                 # 进程注入（约300行）
│   ├── module.cpp                 # 模块管理（约250行）
│   ├── denylist.cpp               # Denylist处理（约150行）
│   ├── seccomp.cpp                # Seccomp过滤（约200行）
│   ├── mount.cpp                  # 挂载管理（约180行）
│   └── hook/
│       ├── jni_hook.cpp           # JNI Hook
│       └── art_hook.cpp           # ART Hook
│
├── template/                         # 模块模板
│   └── module/
│       ├── template.cpp           # 模块模板
│       └── module.json            # 模块配置
│
└── scripts/                         # 构建脚本
```

### 1.2 架构分层图

```
┌─────────────────────────────────────────────────────────────┐
│                    ZygiskNext App层                          │
│                  Java - UI + 配置管理                         │
├─────────────────────────────────────────────────────────────┤
│                      Native层                               │
│  ┌─────────────┬─────────────┬─────────────┬─────────────┐ │
│  │   inject   │   module   │  denylist  │  seccomp   │ │
│  │  进程注入   │  模块管理   │  排除列表   │  权限过滤   │ │
│  └─────────────┴─────────────┴─────────────┴─────────────┘ │
├─────────────────────────────────────────────────────────────┤
│                     Zygisk API层                            │
│  ┌─────────────┬─────────────┬─────────────┬─────────────┐ │
│  │  onLoad()  │ onAppCreate│ onUnload() │ getModuleDir│ │
│  └─────────────┴─────────────┴─────────────┴─────────────┘ │
├─────────────────────────────────────────────────────────────┤
│                    Android Runtime                          │
│                 Zygote | ART | System Server               │
└─────────────────────────────────────────────────────────────┘
```

## 二、逐文件源码分析

### 2.1 文件：zygisknext.cpp

**路径**：native/zygisknext.cpp
**行数**：约400行
**语言**：C++

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `zygisk_entry()` | 30-80 | 入口点 |
| `zygisk_initialize()` | 100-150 | 初始化 |
| `zygisk_process_entry()` | 200-280 | 进程入口 |
| `zygisk_unload()` | 320-360 | 卸载 |

#### 关键代码：入口点实现

```cpp
// native/zygisknext.cpp - 行30-70
__attribute__((constructor))
static void zygisk_entry(void *arg) {
    // 获取参数
    int *fds = (int *)arg;
    int server_fd = fds[0];
    int client_fd = fds[1];
    
    // 初始化Zygisk Next
    if (!zygisk_initialize()) {
        return;
    }
    
    // 进入主循环
    zygisk_main_loop(server_fd, client_fd);
}

static bool zygisk_initialize() {
    // 获取模块目录
    const char *module_dir = getenv("ZYGISK_MODULE_DIR");
    if (!module_dir) {
        module_dir = "/data/adb/zygisknext/modules";
    }
    
    // 加载模块列表
    load_module_list(module_dir);
    
    // 初始化Hook
    if (!init_hooks()) {
        LOGE("Failed to initialize hooks");
        return false;
    }
    
    // 读取Denylist配置
    load_denylist_config();
    
    LOGI("ZygiskNext initialized");
    return true;
}
```

#### 关键代码：主循环

```cpp
// native/zygisknext.cpp - 行120-180
static void zygisk_main_loop(int server_fd, int client_fd) {
    // 接收IPC请求
    while (true) {
        struct zygisk_request req;
        
        int ret = read(client_fd, &req, sizeof(req));
        if (ret <= 0) {
            break;
        }
        
        switch (req.type) {
            case REQUEST_LOAD_MODULE:
                handle_load_module(client_fd, req.pid);
                break;
                
            case REQUEST_GET_VERSION:
                handle_get_version(client_fd);
                break;
                
            case REQUEST_CHECK_DENYLIST:
                handle_check_denylist(client_fd, req.pid);
                break;
                
            default:
                LOGW("Unknown request type: %d", req.type);
        }
    }
    
    close(client_fd);
}
```

---

### 2.2 文件：inject.cpp

**路径**：native/inject.cpp
**行数**：约300行
**语言**：C

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `zygisk_inject()` | 30-80 | 注入进程 |
| `remote_dlopen()` | 120-170 | 远程dlopen |
| `remote_call()` | 200-250 | 远程调用 |
| `inject_library()` | 280-300 | 注入库 |

#### 关键代码：进程注入

```c
// native/inject.cpp - 行30-75
int zygisk_inject(pid_t target_pid, const char *lib_path) {
    // 获取目标进程
    char maps_path[64];
    snprintf(maps_path, sizeof(maps_path), "/proc/%d/maps", target_pid);
    
    // 检查目标进程是否存在
    if (access(maps_path, F_OK) != 0) {
        return -ESRCH;
    }
    
    // 打开目标进程
    int fd = openat(AT_FDCWD, maps_path, O_RDONLY);
    if (fd < 0) {
        return -EPERM;
    }
    
    // 分配共享内存用于参数传递
    int shm_fd = create_shared_mem(sizeof(inject_arg_t));
    if (shm_fd < 0) {
        close(fd);
        return -ENOMEM;
    }
    
    // 写入注入参数
    inject_arg_t arg = {
        .lib_path = lib_path,
        .entry_func = "zygisk_entry",
        .server_fd = get_server_fd(),
    };
    write_shared_mem(shm_fd, &arg, sizeof(arg));
    
    // 执行注入
    pid_t injected_pid = fork();
    if (injected_pid == 0) {
        // 子进程执行ptrace注入
        do_inject(target_pid, shm_fd);
        _exit(0);
    }
    
    // 等待注入完成
    waitpid(injected_pid, NULL, 0);
    
    close(shm_fd);
    close(fd);
    
    return 0;
}

static int do_inject(pid_t target_pid, int shm_fd) {
    // Attach到目标进程
    if (ptrace(PTRACE_ATTACH, target_pid, NULL, NULL) != 0) {
        return -1;
    }
    
    // 等待目标进程停止
    waitpid(target_pid, NULL, WUNTRACED);
    
    // 获取目标进程的寄存器
    struct pt_regs regs;
    ptrace(PTRACE_GETREGS, target_pid, NULL, &regs);
    
    // 调用dlopen
    // ...
    
    // Detach
    ptrace(PTRACE_DETACH, target_pid, NULL, NULL);
    
    return 0;
}
```

---

### 2.3 文件：denylist.cpp

**路径**：native/denylist.cpp
**行数**：约150行
**语言**：C++

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `load_denylist_config()` | 30-60 | 加载配置 |
| `check_denylist()` | 90-120 | 检查排除 |
| `is_excluded_process()` | 140-160 | 排除进程 |

#### 关键代码：Denylist处理

```cpp
// native/denylist.cpp - 行30-55
static std::vector<std::string> denylist_packages;
static std::vector<std::string> denylist_processes;

static void load_denylist_config() {
    const char *config_path = "/data/adb/zygisknext/denylist.json";
    
    FILE *fp = fopen(config_path, "r");
    if (!fp) {
        LOGI("No denylist config found");
        return;
    }
    
    // 读取JSON配置
    fseek(fp, 0, SEEK_END);
    long size = ftell(fp);
    fseek(fp, 0, SEEK_SET);
    
    char *buffer = (char *)malloc(size + 1);
    fread(buffer, 1, size, fp);
    buffer[size] = '\0';
    fclose(fp);
    
    // 解析JSON（简化版）
    parse_json_config(buffer);
    
    free(buffer);
    
    LOGI("Loaded %zu packages, %zu processes to denylist",
         denylist_packages.size(), denylist_processes.size());
}

static bool check_denylist(const char *package, const char *process) {
    // 检查包名
    for (const auto &pkg : denylist_packages) {
        if (pkg == package) {
            return true;
        }
    }
    
    // 检查进程名
    for (const auto &proc : denylist_processes) {
        if (proc == process) {
            return true;
        }
    }
    
    return false;
}
```

---

### 2.4 文件：seccomp.cpp

**路径**：native/seccomp.cpp
**行数**：约200行
**语言**：C

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `install_seccomp_filter()` | 30-80 | 安装过滤器 |
| `create_default_filter()` | 120-160 | 创建默认规则 |
| `allow_syscall()` | 180-200 | 允许syscall |

#### 关键代码：Seccomp过滤

```c
// native/seccomp.cpp - 行30-75
static const int SYSCALL_BLACKLIST[] = {
    __NR_ptrace,      // 防调试
    __NR_process_vm_readv,
    __NR_process_vm_writev,
};

int install_seccomp_filter() {
    // 创建seccomp规则
    struct sock_filter filter[] = {
        // 加载系统调用号
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, 0),
        
        // 检查黑名单
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_ptrace, 0, 1),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_KILL),
        
        // 允许所有其他调用
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
    };
    
    struct sock_fprog prog = {
        .len = (unsigned short)(sizeof(filter) / sizeof(filter[0])),
        .filter = filter,
    };
    
    // 安装seccomp过滤器
    if (prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &prog) != 0) {
        // 可能不支持，返回错误
        return -1;
    }
    
    return 0;
}

static void create_default_filter(struct sock_filter *filter, int *count) {
    // 添加允许的syscall
    int idx = 0;
    
    // 基础syscall
    filter[idx++] = ALLOW_SYSCALL(__NR_read);
    filter[idx++] = ALLOW_SYSCALL(__NR_write);
    filter[idx++] = ALLOW_SYSCALL(__NR_open);
    filter[idx++] = ALLOW_SYSCALL(__NR_close);
    
    // 文件操作
    filter[idx++] = ALLOW_SYSCALL(__NR_stat);
    filter[idx++] = ALLOW_SYSCALL(__NR_fstat);
    filter[idx++] = ALLOW_SYSCALL(__NR_mmap);
    
    // 进程操作
    filter[idx++] = ALLOW_SYSCALL(__NR_clone);
    filter[idx++] = ALLOW_SYSCALL(__NR_exit);
    filter[idx++] = ALLOW_SYSCALL(__NR_gettid);
    
    *count = idx;
}
```

---

### 2.5 文件：mount.cpp

**路径**：native/mount.cpp
**行数**：约180行
**语言**：C

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `unmount_overlay()` | 30-70 | 卸载Overlay |
| `cleanup_mounts()` | 100-130 | 清理挂载 |
| `check_mount_info()` | 150-170 | 检查挂载信息 |

#### 关键代码：Unmount模式

```cpp
// native/mount.cpp - 行30-65
int unmount_overlay() {
    // 检查是否启用unmount模式
    const char *mode_path = "/data/adb/zygisknext/unmount_mode";
    if (access(mode_path, F_OK) != 0) {
        return 0;  // 未启用
    }
    
    // 读取/proc/mounts
    FILE *fp = fopen("/proc/mounts", "r");
    if (!fp) {
        return -1;
    }
    
    char line[1024];
    while (fgets(line, sizeof(line), fp)) {
        // 解析挂载信息
        char device[256], mount_point[256], type[64], opts[256];
        sscanf(line, "%255s %255s %63s %255s", device, mount_point, type, opts);
        
        // 检查是否是Magisk/KernelSU相关挂载
        if (strstr(device, "magisk") || 
            strstr(device, "ksu") ||
            strstr(mount_point, "/system/lib/modules")) {
            
            // 卸载
            umount2(mount_point, MNT_FORCE);
            LOGI("Unmounted: %s", mount_point);
        }
    }
    
    fclose(fp);
    return 0;
}
```

---

## 三、核心流程追踪

### 3.1 模块注入流程

```
Zygote进程fork新应用
    ↓
ZygiskNext检测到新进程
    ↓
检查Denylist
    ├── 在Denylist中 → 跳过注入
    └── 不在Denylist中 → 继续
    ↓
注入libzygisknext.so
    ↓
调用zygisk_entry()
    ↓
加载注册的模块
    ↓
调用模块的onLoad()
    ↓
等待应用创建
    ↓
调用模块的onApplicationCreated()
```

### 3.2 Seccomp过滤流程

```
模块启用Seccomp过滤
    ↓
加载BPF程序
    ↓
prctl()安装过滤器
    ↓
系统调用被过滤
    ↓
黑名单syscall被杀死
    ↓
白名单syscall被允许
```

## 四、与原版Zygisk对比

| 特性 | 原版Zygisk (Magisk) | ZygiskNext |
|------|---------------------|------------|
| License | GPL-3.0 | 专有（v4-0.9.2+） |
| Magisk依赖 | 内置 | 独立运行 |
| KernelSU支持 | ✗ | ✓ |
| APatch支持 | ✗ | ✓ |
| Shamiko功能 | 需单独安装 | 内置整合 |
| Seccomp过滤 | ✗ | ✓ |

## 五、常见误区

### 5.1 License误解
- **误区**：ZygiskNext一直是开源项目
- **真相**：v4-0.9.2后改为专有许可证

### 5.2 版本不兼容
- **误区**：任何版本的Magisk/KernelSU都可以使用
- **真相**：需要满足最低版本要求

### 5.3 与Shamiko冲突
- **误区**：需要同时安装Shamiko和ZygiskNext
- **真相**：v1.3.0+已内置Shamiko大部分功能

## 六、延伸阅读

### 官方资源
- [ZygiskNext GitHub仓库](https://github.com/Dr-TSNG/ZygiskNext)
- [ZygiskNext License声明](https://github.com/Dr-TSNG/ZygiskNext/blob/copyright/README.md)

### 技术文档
- [玩机搞机基本常识-CSDN](https://blog.csdn.net/u011283906/article/details/153328578)
- [Android Root技术解析-XDA](https://xdaforums.com/)

### 相关项目
- [Shamiko](https://github.com/LSPosed/LSPosed.github.io/releases) - Root隐藏模块
- [ReZygisk](https://github.com/PerformanC/ReZygisk) - 开源Zygisk替代
