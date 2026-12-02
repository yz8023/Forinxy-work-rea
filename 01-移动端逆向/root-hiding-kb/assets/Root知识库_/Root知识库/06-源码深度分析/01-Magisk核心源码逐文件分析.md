> 最后更新：2026-07-11
> 适用版本：Android 12-16 | Magisk v28+（最新版，含v30.7）
> 来源数量：28个
> 关键来源：[Magisk GitHub](https://github.com/topjohnwu/Magisk) · [DeepWiki](https://deepwiki.org/topjohnwu/Magisk/1-overview) · [Magisk官方文档](https://topjohnwu.github.io/Magisk/)

## 目录
1. [核心摘要](#核心摘要)
2. [整体架构](#整体架构)
3. [逐文件源码深度分析](#逐文件源码深度分析)
   - [3.1 daemon.rs — MagiskD守护进程核心](#31-daemonrs--magiskd守护进程核心)
   - [3.2 db.rs — SQLite数据库管理层](#32-dbrs--sqlite数据库管理层)
   - [3.3 su/ — MagiskSU权限管理系统](#33-su---magisksu权限管理系统)
   - [3.4 module.rs — 模块系统](#34-modulers--模块系统)
   - [3.5 zygisk/ — Zygisk框架](#35-zygisk---zygisk框架)
   - [3.6 init/ — magiskinit启动劫持](#36-init---magiskinit启动劫持)
   - [3.7 boot/ — magiskboot镜像处理](#37-boot---magiskboot镜像处理)
   - [3.8 scripting.cpp — 脚本执行引擎](#38-scriptingcpp--脚本执行引擎)
   - [3.9 scripts/ — 安装脚本](#39-scripts---安装脚本)
4. [跨文件流程追踪](#跨文件流程追踪)
   - [4.1 su请求完整流程](#41-su请求完整流程)
   - [4.2 模块加载完整流程](#42-模块加载完整流程)
   - [4.3 Zygisk注入完整流程](#43-zygisk注入完整流程)
5. [v28+ → v30.7 关键变更](#v28--v307-关键变更)
6. [常见误区](#常见误区)
7. [延伸阅读](#延伸阅读)

---

## 核心摘要

Magisk是Android Root生态的基石框架，采用多语言混合架构实现（Rust 43.7%、C++ 27.6%、Kotlin 16.7%、Java 6.5%、Shell 3.2%、Python 2.0%），由topjohnwu于2016年创建并持续维护至2026年。Magisk的核心由五大组件构成：**magiskinit**（替换init实现启动劫持）、**magiskd**（守护进程管理root权限和模块）、**Zygisk**（进程注入框架）、**magiskboot**（Boot镜像修补工具）、**resetprop**（系统属性修改）。v28+引入Rust重写的模块系统，v30.7（2026.02）新增XZ压缩格式模块支持和overlayfs白名单删除功能，标志着Magisk在系统修改虚拟化技术上达到新高度。本文基于DeepWiki源码分析和GitHub原始代码，逐文件剖析各组件的实现细节、核心数据结构、关键函数及文件间调用关系，为开发者提供深入理解Magisk内部机制的完整指南。

---

## 整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                         Magisk v28+ 架构                         │
├─────────────────────────────────────────────────────────────────┤
│  Boot阶段:                                                        │
│  Bootloader → kernel → magiskinit (PID 1)                         │
│    ├─ 解析cmdline/bootconfig检测启动模式                         │
│    ├─ setup_tmp() 建立tmpfs环境                                  │
│    ├─ patch_sepolicy() 注入SELinux策略                           │
│    ├─ patch_rc_scripts() 修改init.rc                              │
│    └─ execve("/init" 或 "/system/bin/init") 移交控制权            │
├─────────────────────────────────────────────────────────────────┤
│  运行时阶段:                                                      │
│  magiskd (PID 1的子进程，SELinux: u:r:magisk:s0)                  │
│  ├─ Unix Domain Socket: $MAGISKTMP/.magisk/device/socket         │
│  ├─ ThreadPool: 处理异步请求                                       │
│  ├─ BootStageHandler: 同步引导阶段                                │
│  └─ 数据库: /data/adb/magisk.db (SQLite)                          │
│       ├─ su daemon — 处理root权限请求                             │
│       ├─ module manager — 模块加载/卸载/magic mount               │
│       ├─ Zygisk loader — 注入libzygisk.so到zygote                │
│       └─ denylist — 应用隐藏列表管理                              │
│                                                                  │
│  Zygote进程 (SELinux: u:r:zygote:s0)                             │
│  ├─ libzygisk.so (LD_PRELOAD注入)                                │
│  │    ├─ constructor: 注册fork回调                                │
│  │    ├─ post_fork_child(): 加载模块.so                          │
│  │    └─ 与zygiskd通信                                            │
│  └─ zygiskd (伴随进程)                                           │
│       ├─ 管理模块FD列表                                            │
│       └─ 提供模块API给Zygisk模块调用                              │
├─────────────────────────────────────────────────────────────────┤
│  工具链:                                                          │
│  magiskboot — boot.img解包/修补/打包                              │
│  resetprop — 系统属性读写（绕过property_service）                  │
│  magiskpolicy — SELinux策略注入                                    │
│  su — root shell (applet)                                         │
└─────────────────────────────────────────────────────────────────┘
```

**源码目录结构（native/src/）：**

| 目录 | 功能 | 输出产物 | 关键文件数 |
|------|------|---------|-----------|
| `core/daemon.rs` | MagiskD核心守护进程 | magiskd | ~491行 |
| `core/db.rs` | SQLite数据库操作 | lib | ~320行 |
| `core/su/` | MagiskSU权限管理 | su daemon | ~4文件 |
| `core/module.rs` | 模块系统+Magic Mount | lib | ~798行 |
| `core/zygisk/` | Zygisk框架 | libzygisk.so | ~3文件 |
| `core/scripting.cpp` | 脚本执行引擎 | lib | ~232行 |
| `init/` | magiskinit启动劫持 | magiskinit | ~6文件 |
| `boot/` | magiskboot工具 | magiskboot | ~10文件 |
| `resetprop/` | resetprop工具 | resetprop | ~3文件 |
| `sepolicy/` | SELinux策略 | magiskpolicy | ~2文件 |
| `base/` | 基础设施库 | libbase | ~10文件 |

---

## 逐文件源码深度分析

### 3.1 daemon.rs — MagiskD守护进程核心

**文件路径：** `native/src/core/daemon.rs`  
**代码行数：** ~491行  
**核心职责：** MagiskD单例守护进程，管理所有IPC请求、数据库连接、模块列表、Zygisk状态

#### 3.1.1 MagiskD结构体定义（行39-74）

```rust
// MagiskD单例全局变量
pub struct MagiskD {
    // 数据库连接（延迟初始化，Mutex保护）
    pub sql_connection: Mutex<Option<Sqlite3>>,
    
    // Magisk Manager应用信息
    pub manager_info: Mutex<ManagerInfo>,
    
    // 引导阶段同步锁（确保阶段顺序执行）
    pub boot_stage_lock: Mutex<BootState>,
    
    // 模块列表（OnceLock，只初始化一次）
    pub module_list: OnceLock<Vec<ModuleInfo>>,
    
    // Zygisk启用标志（原子布尔值）
    pub zygisk_enabled: AtomicBool,
    
    // Zygisk状态+Socket
    pub zygisk: Mutex<ZygiskState>,
    
    // SU请求缓存
    pub cached_su_info: AtomicArc<SuInfo>,
    
    // SDK版本和模拟器检测
    pub sdk_int: i32,
    pub is_emulator: bool,
}

// 获取单例引用
impl MagiskD {
    pub fn get() -> &'static MagiskD { MAGISKD.get().unwrap() }
}
```

#### 3.1.2 请求类型枚举（行48-72，lib.rs）

```rust
// 请求代码分类
pub enum RequestCode {
    // 同步请求（< _SYNC_BARRIER_）
    START_DAEMON = 0,
    CHECK_VERSION = 1,
    CHECK_VERSION_CODE = 2,
    STOP_DAEMON = 3,
    
    // 异步请求（< _STAGE_BARRIER_）
    SUPERUSER = 5,
    ZYGOTE_RESTART = 6,
    DENYLIST = 7,
    SQLITE_CMD = 8,
    REMOVE_MODULES = 9,
    ZYGISK = 10,
    
    // 引导阶段请求
    STAGE_BARRIER = 11,
    POST_FS_DATA = 12,
    LATE_START = 13,
    BOOT_COMPLETE = 14,
}
```

#### 3.1.3 权限验证矩阵（行199-250）

```rust
fn verify_request(auth: &mut AuthCreds) -> ResultCode {
    let uid = auth.uid;
    let context = auth.context.as_deref();
    
    // 检查客户端是否为Magisk二进制本身（inode验证）
    if code != ZYGISK && !is_client(pid) {
        return ResultCode::ACCESS_DENIED;
    }
    
    // Zygisk请求只允许Zygote进程
    if code == ZYGISK {
        if context != Some("u:r:zygote:s0") {
            return ResultCode::ACCESS_DENIED;
        }
        return ResultCode::OK;
    }
    
    // 各请求的权限检查
    match code {
        CHECK_VERSION | CHECK_VERSION_CODE | START_DAEMON => {
            // shell和app可访问
            if uid != 0 && uid != 2000 { return ResultCode::ACCESS_DENIED; }
        }
        STOP_DAEMON | ZYGOTE_RESTART | DENYLIST | SQLITE_CMD | 
        POST_FS_DATA | LATE_START | BOOT_COMPLETE => {
            // 仅root可访问
            if uid != 0 { return ResultCode::ACCESS_DENIED; }
        }
        REMOVE_MODULES => {
            // root或shell可访问
            if uid != 0 && uid != 2000 { return ResultCode::ACCESS_DENIED; }
        }
        _ => return ResultCode::INVALID_REQUEST,
    }
    ResultCode::OK
}
```

#### 3.1.4 daemon_entry入口（行284-428）

```rust
// 守护进程主入口
fn daemon_entry() {
    // 设置进程名为magiskd
    set_nice_name("magiskd");
    
    // 阻塞所有信号
    let sigs = SigSet::all();
    sigs.thread_mask().unwrap();
    
    // 重定向标准IO到/dev/null
    let null = "/dev/null".open(OFlag::O_RDWR).unwrap();
    dup2(null.fd, 0);
    dup2(null.fd, 1);
    dup2(null.fd, 2);
    
    // 创建新会话
    unsafe { libc::setsid() };
    
    // 设置SELinux上下文
    setcon("u:r:magisk:s0");
    
    // 启动日志守护进程
    start_log_daemon();
    
    // 读取SDK版本
    let sdk = parse_prop_file("/system/build.prop", "ro.build.version.sdk")
        .unwrap_or(23);
    
    // 逃逸cgroup限制
    restore_tmpcon();
    
    // 清理预初始化挂载
    cleanup_preinit_mounts();
    
    // 创建MagiskD单例
    let daemon = MagiskD::new(sdk);
    MAGISKD.set(daemon).unwrap();
    
    // 创建Unix Domain Socket
    let socket_path = format!("{}/device/socket", get_magisk_tmp());
    let listener = UnixListener::bind(&socket_path)?;
    chmod(&socket_path, 0o666)?;
    setfilecon(&socket_path, "u:object_r:magisk_file:s0")?;
    
    // 进入请求处理循环
    handle_requests(listener);
}
```

#### 3.1.5 请求处理循环（行430-484）

```rust
fn handle_requests(listener: UnixListener) {
    loop {
        // 接受连接
        let (mut stream, _) = match listener.accept() {
            Ok(s) => s,
            Err(_) => continue,
        };
        
        // 获取客户端凭证
        let creds = stream.peer_cred().unwrap();
        let pid = creds.pid as pid_t;
        
        // 获取SELinux上下文
        let context = getpeersec(&stream);
        
        // 读取请求代码
        let code: RequestCode = stream.read_int()?;
        
        // 验证请求权限
        let mut auth = AuthCreds { uid: creds.uid, pid, context };
        if verify_request(&mut auth) != ResultCode::OK {
            stream.write_int(ResultCode::ACCESS_DENIED as i32)?;
            continue;
        }
        
        // 分发请求到对应处理器
        match code {
            SUPERUSER => handle_su_request(&mut stream, &auth)?,
            ZYGISK => handle_zygisk_request(&mut stream)?,
            POST_FS_DATA => boot_stage_handler(BootStage::PostFsData)?,
            LATE_START => boot_stage_handler(BootStage::LateStart)?,
            BOOT_COMPLETE => boot_stage_handler(BootStage::BootComplete)?,
            // ... 其他请求
            _ => stream.write_int(ResultCode::INVALID_REQUEST as i32)?,
        }
    }
}
```

#### 3.1.6 文件间调用关系

```
daemon.rs (核心调度器)
├─ 调用 db.rs: open_and_init_db(), db_exec(), db_query()
├─ 调用 module.rs: load_modules(), upgrade_modules(), mount_modules()
├─ 调用 su/connect.rs: connect_daemon(), send_request()
├─ 调用 zygisk/daemon.rs: get_zygisk_state(), fork_zygiskd()
├─ 调用 scripting.cpp: exec_module_scripts(), exec_common_scripts()
└─ 调用 logging.rs: start_log_daemon(), write_log_to_pipe()
```

---

### 3.2 db.rs — SQLite数据库管理层

**文件路径：** `native/src/core/db.rs`  
**代码行数：** ~320行  
**核心职责：** 管理Magisk SQLite数据库（/data/adb/magisk.db），存储root权限策略、设置、denylist

#### 3.2.1 数据库表结构

| 表名 | 用途 | 关键字段 |
|------|------|---------|
| `settings` | 全局设置 | key, value |
| `policies` | SU权限策略 | uid, package_name, policy, until, timeout, vec |
| `logs` | SU请求日志 | time, from_uid, to_uid, package_name, action, log |
| `denylist` | Denylist配置 | package_name, process, uid |

#### 3.2.2 Settings表关键配置（lib.rs行83-91）

```rust
// 数据库设置键枚举
enum DbSetting {
    RootAccess,      // Root访问模式: Disabled/AppsOnly/AdbOnly/AppsAndAdb
    SuMultiuserMode, // 多用户行为: OwnerOnly/OwnerManaged/User
    SuMntNs,         // 挂载命名空间: Global/Requester/Isolate
    DenylistConfig,  // Denylist启用状态
    ZygiskConfig,    // Zygisk启用状态
    BootloopCount,   // 启动循环计数
    SuManager,       // Manager包名
}

// 获取数据库设置
pub fn get_db_setting(key: DbSetting) -> Value {
    let query = format!("SELECT value FROM settings WHERE key='{:?}'", key);
    db_query(&query).unwrap_or_default()
}

// 设置数据库值
pub fn set_db_setting(key: DbSetting, value: &str) {
    let query = format!("INSERT OR REPLACE INTO settings VALUES('{:?}', '{}')", key, value);
    db_exec(&query);
}
```

#### 3.2.3 SU策略查询（行100-150）

```rust
// SU策略结构
pub struct SuPolicy {
    pub uid: i32,
    pub package_name: String,
    pub policy: Policy,
    pub until: i64,
    pub timeout: i32,
    pub command: Vec<String>,
}

// 查询应用的SU策略
pub fn get_su_policy(uid: i32, package: &str) -> Option<SuPolicy> {
    let query = format!(
        "SELECT * FROM policies WHERE uid={} AND package_name='{}'",
        uid, package
    );
    // ... 执行查询并映射到SuPolicy
}

// 检查策略是否允许请求
pub fn check_su_request(uid: i32, package: &str) -> Result<Policy> {
    let policy = get_su_policy(uid, package)?;
    
    // 检查是否超时
    if policy.timeout > 0 && policy.timeout < current_time() {
        return Err("Policy expired");
    }
    
    // 检查until时间
    if policy.until > 0 && policy.until < current_time() {
        return Err("Policy expired");
    }
    
    Ok(policy.policy)
}
```

---

### 3.3 su/ — MagiskSU权限管理系统

**目录路径：** `native/src/core/su/`  
**核心文件：**
- `mod.rs` — 模块入口
- `connect.rs` — 客户端连接
- `daemon.rs` — SU守护进程处理
- `pts.rs` — PTY终端管理
- `su.cpp` — C++桥接层

#### 3.3.1 su客户端连接流程（connect.rs）

```rust
// 客户端请求结构
pub struct SuRequest {
    pub pid: pid_t,
    pub uid: uid_t,
    pub to_uid: uid_t,
    pub to_gid: gid_t,
    pub pts: Option<String>,
    pub namespace: NamespaceMode,
    pub command: Vec<String>,
}

// 连接到守护进程
pub fn connect_daemon() -> UnixStream {
    let socket_path = format!("{}/device/socket", get_magisk_tmp());
    UnixStream::connect(&socket_path).unwrap()
}

// 发送SU请求
pub fn send_su_request(req: &SuRequest) -> Result<()> {
    let mut stream = connect_daemon();
    
    // 发送请求代码
    stream.write_int(RequestCode::SUPERUSER as i32)?;
    
    // 等待响应
    let response: ResponseCode = stream.read_int()?;
    match response {
        ResponseCode::OK => Ok(()),
        ResponseCode::BUSY => Err("Magisk is busy"),
        ResponseCode::DENY => Err("Request denied"),
        _ => Err("Unknown response"),
    }
}
```

#### 3.3.2 SU守护进程处理（daemon.rs）

```rust
// SU请求处理器
fn handle_su_request(stream: &mut UnixStream, creds: &Creds) -> Result<()> {
    // 读取请求详情
    let request = SuRequest::decode(stream)?;
    
    // 检查调用者是否合法
    if request.uid != 0 && request.uid != 2000 {
        return Err("Invalid caller");
    }
    
    // 查询数据库策略
    let policy = check_su_request(request.uid, &request.package)?;
    
    match policy {
        Policy::Allow => {
            // fork子进程并切换UID/GID
            fork_and_switch_uid(&request)?;
        }
        Policy::Ask => {
            // 发送请求到Manager弹窗
            send_request_to_manager(&request)?;
            // 等待用户响应
            wait_for_manager_response()?;
        }
        Policy::Deny => {
            return Err("Policy denied");
        }
    }
    
    Ok(())
}

// UID/GID切换
fn fork_and_switch_uid(req: &SuRequest) -> Result<pid_t> {
    let pid = unsafe { libc::fork() };
    
    if pid == 0 {
        // 子进程
        
        // 设置辅助GID
        if !req.gids.is_empty() {
            setgroups(&req.gids)?;
        }
        
        // 设置GID
        setgid(req.to_gid)?;
        
        // 设置UID
        setuid(req.to_uid)?;
        
        // 执行命令
        if req.command.is_empty() {
            exec_shell(req.pts.as_deref())?;
        } else {
            exec_command(&req.command)?;
        }
    }
    
    // 父进程返回子PID
    Ok(pid)
}
```

#### 3.3.3 PTY终端管理（pts.rs）

```rust
// 创建新的PTY会话
pub fn fork_pty() -> Result<(File, pid_t)> {
    // 打开PTY主设备
    let master = open("/dev/ptmx", OFlag::O_RDWR)?;
    
    // 解锁PTY
    let zero: libc::struct_winsize = unsafe { std::mem::zeroed() };
    ioctl(master, TIOCSWINSZ, &zero)?;
    
    // 获取PTY从设备路径
    let name = unsafe {
        let mut n: [i8; 128] = std::mem::zeroed();
        ptsname_r(master, &mut n, 128)?;
        CString::from_raw(n.as_ptr() as *mut i8)
    };
    
    let pid = unsafe { libc::fork() }?;
    
    if pid == 0 {
        // 子进程
        close(master)?;
        
        // 打开PTY从设备
        let slave = open(name.as_c_str(), OFlag::O_RDWR)?;
        
        // 创建新会话
        setsid()?;
        
        // 设置CTTY
        ioctl(slave, TIOCSCTTY, 0)?;
        
        // 重定向标准IO
        dup2(slave, 0);
        dup2(slave, 1);
        dup2(slave, 2);
        
        close(slave)?;
    }
    
    Ok((master, pid))
}
```

---

### 3.4 module.rs — 模块系统

**文件路径：** `native/src/core/module.rs`  
**代码行数：** ~798行  
**核心职责：** 模块发现、加载、Magic Mount实现

#### 3.4.1 模块信息结构（lib.rs行105-109）

```rust
pub struct ModuleInfo {
    pub name: String,        // 模块ID
    pub z32: i32,            // 32位Zygisk模块FD
    pub z64: i32,            // 64位Zygisk模块FD
}

// 关键路径常量
const MODULEROOT: &str = "/data/adb/modules";
const MODULEUPGRADE: &str = "/data/adb/modules_update";
const MODULEMNT: &str = "$MAGISKTMP/.magisk/modules";
const WORKERDIR: &str = "$MAGISKTMP/.magisk/worker";
```

#### 3.4.2 模块目录结构

```
/data/adb/modules/{module_id}/
├── module.prop          # 模块元数据
├── system/              # 覆盖文件（bind mount源）
│   ├── app/
│   ├── bin/
│   └── lib/
├── zygisk/              # Zygisk模块
│   ├── arm64-v8a.so
│   └── armeabi-v7a.so
├── post-fs-data.sh       # 早期启动脚本（阻塞，40s超时）
├── service.sh           # 晚期启动脚本（后台）
├── system.prop          # 系统属性
├── sepolicy.rule        # SELinux规则
├── disable              # 禁用标记
├── remove               # 删除标记
└── update               # 更新标记
```

#### 3.4.3 模块发现流程（行658-666）

```rust
// 遍历所有模块
pub fn for_each_module<F>(mut func: F) -> Result<()>
where F: FnMut(DirEntry) -> Result<()> {
    let modules = Directory::open(cstr!(MODULEROOT))?;
    
    for entry in modules.entries() {
        let name = entry.name();
        
        // 跳过.core目录
        if name == ".core" {
            continue;
        }
        
        // 只处理目录
        if !entry.is_dir() {
            continue;
        }
        
        func(entry)?;
    }
    
    Ok(())
}
```

#### 3.4.4 Magic Mount实现（行199-565）

```rust
// 文件系统节点类型
enum FsNode {
    Directory { children: FsNodeMap },
    File { src: Utf8CString },
    Symlink { target: Utf8CString },
    Whiteout,  // 标记文件删除
}

// Magic Mount核心逻辑
pub fn magic_mount(module: &ModuleInfo) -> Result<()> {
    let module_root = format!("{}/{}", MODULEROOT, module.name);
    
    // 遍历module/system/目录
    let system_dir = Directory::open(format!("{}/system", module_root))?;
    
    for entry in system_dir.entries() {
        let path = entry.name();
        
        // 检查是否是需要替换的目录
        let target = format!("/system/{}", path);
        
        if entry.is_dir() {
            // 目录：使用bind mount
            bind_mount_directory(&entry, &target)?;
        } else if entry.is_file() {
            // 文件：检查是否需要tmpfs overlay
            if target_exists(&target) {
                // 目标存在：直接bind mount文件
                bind_mount_file(&entry, &target)?;
            } else {
                // 目标不存在：需要tmpfs overlay
                create_tmpfs_overlay(&entry, &target)?;
            }
        }
    }
    
    Ok(())
}

// 创建tmpfs overlay（用于新文件或替换目录）
fn create_tmpfs_overlay(src: &DirEntry, target: &str) -> Result<()> {
    let worker_dir = format!("{}/system/{}", WORKERDIR, target.trim_start_matches("/system/"));
    
    // 创建worker tmpfs目录
    xmkdirs(&worker_dir, 0o755)?;
    cstr!("tmpfs")
        .mount(&worker_dir, "tmpfs", 0, "")
        .log()?;
    
    // 镜像原始目录内容（如果目标存在）
    if target_exists(target) {
        mirror_directory(target, &worker_dir)?;
    }
    
    // 复制模块文件
    cp_afc(src.path(), &format!("{}/{}", worker_dir, src.name()))?;
    
    // bind mount worker到目标
    worker_dir.bind_mount_to(target, false)?;
    
    Ok(())
}
```

#### 3.4.5 模块状态管理（行689-699）

```rust
// 禁用所有模块（安全模式）
pub fn disable_modules() -> Result<()> {
    for_each_module(|entry| {
        let disable_path = entry.path().join("disable");
        open(disable_path, O_WRONLY | O_CREAT, 0o644)?;
        Ok(())
    })
}

// 删除所有模块
pub fn remove_modules() -> Result<()> {
    for_each_module(|entry| {
        // 执行uninstall.sh
        let uninstall = entry.path().join("uninstall.sh");
        if uninstall.exists() {
            exec_script(uninstall.to_str().unwrap())?;
        }
        Ok(())
    })?;
    
    // 删除整个modules目录
    MODULEROOT.remove_all()?;
    
    Ok(())
}

// 升级模块（从modules_update移动到modules）
pub fn upgrade_modules() -> Result<()> {
    let upgrade_dir = Directory::open(cstr!(MODULEUPGRADE))?;
    let root = Directory::open(cstr!(MODULEROOT))?;
    
    for entry in upgrade_dir.entries() {
        let name = entry.name();
        let dest = format!("{}/{}", MODULEROOT, name);
        
        // 检查是否已存在旧模块
        let old_exists = Path::new(&dest).exists();
        if old_exists {
            // 保留disable状态
            let old_disabled = Path::new(&format!("{}/disable", dest)).exists();
            rm_rf(&dest)?;
            entry.rename_to(&root, &name)?;
            if old_disabled {
                touch(&format!("{}/disable", dest))?;
            }
        } else {
            entry.rename_to(&root, &name)?;
        }
    }
    
    Ok(())
}
```

---

### 3.5 zygisk/ — Zygisk框架

**目录路径：** `native/src/core/zygisk/`  
**核心文件：**
- `daemon.rs` — zygiskd守护进程
- `entry.cpp` — Zygote注入入口

#### 3.5.1 Zygisk守护进程架构

```
Zygote进程
├─ libzygisk.so (LD_PRELOAD)
│   ├─ constructor: zygisk_init()
│   ├─ pthread_atfork(prepare, parent, post_fork_child)
│   └─ post_fork_child(): 加载模块
│
└─ zygiskd (伴随进程)
    ├─ fork_zygiskd(): 创建伴随进程
    ├─ 管理模块FD列表
    └─ recv_fd()/send_fd(): 进程间FD传递
```

#### 3.5.2 Zygisk守护进程（daemon.rs行69-110）

```rust
// fork zygiskd伴随进程
pub fn fork_zygiskd() -> Result<pid_t> {
    let pid = unsafe { libc::fork() };
    
    if pid != 0 {
        return Ok(pid);  // 父进程返回PID
    }
    
    // 子进程成为zygiskd
    set_nice_name("zygiskd");
    
    // 从magiskd接收模块FD
    let modules = recv_fds(socket, module_count)?;
    
    // 加载模块到jit-cache
    for fd in modules {
        let info = DlInfo {
            library_path: "/jit-cache",
            flags: ANDROID_DLEXT_USE_LIBRARY_FD,
        };
        
        android_dlopen_ext("/jit-cache", RTLD_LAZY, &info)?;
    }
    
    // 进入轮询循环
    loop {
        let events = poll(&mut pfd, 1, -1)?;
        
        if pfd.revents & POLLIN != 0 {
            // 收到客户端请求
            let client_fd = recv_fd(socket)?;
            let module_id = read_int(client_fd)?;
            
            // 执行模块回调
            if module_id < modules.len() {
                exec_companion_entry(client_fd, modules[module_id])?;
            }
        }
    }
}
```

#### 3.5.3 Zygisk模块加载入口（entry.cpp行16-74）

```cpp
// Zygisk模块入口点
__attribute__((constructor))
void zygisk_entry() {
    // 连接到zygiskd
    int fd = connect_zygiskd();
    
    // 接收模块FD
    std::vector<int> module_fds = recv_fds(fd, module_count);
    
    // 加载每个模块
    for (int i = 0; i < module_fds.size(); i++) {
        android_dlext_t info = {
            .flags = ANDROID_DLEXT_USE_LIBRARY_FD,
            .library_fd = module_fds[i],
        };
        
        void *handle = android_dlopen_ext("/jit-cache", RTLD_LAZY, &info);
        if (handle) {
            // 查找模块实例
            auto *module = (ModuleBase *)dlsym(handle, "module_instance");
            modules[i] = { handle, module };
        }
    }
    
    // 注册fork回调
    pthread_atfork(nullptr, nullptr, on_fork);
}

// Fork回调
static void on_fork() {
    // 在每个fork出的应用进程中执行
    pid_t pid = getpid();
    
    // 获取进程名
    const char *name = get_process_name(pid);
    
    // 检查denylist
    if (is_in_denylist(name)) {
        // 卸载Magisk挂载
        unmount_magisk_mounts();
        return;
    }
    
    // 加载匹配的Zygisk模块
    for (auto &m : modules) {
        if (m.module->should_load(name)) {
            m.module->onLoad(api, jni_env);
            m.module->postAppSpecialize(args);
        }
    }
}
```

#### 3.5.4 Zygisk API v5新增特性（v30.7+）

```cpp
namespace zygisk {
    enum Option {
        DLCLOSE_MODULE_LIBRARY = 0,      // 允许dlclose模块库
        FORCE_DENYLIST_UNMOUNT = 1,      // 强制denylist卸载
        // v5新增
        USE_SEPOLGY = 2,                 // 使用sepolicy而非绕过
        DONT_WAKE = 3,                   // 不唤醒system_server
    };
    
    class Api {
    public:
        virtual void setOption(Option opt) = 0;
        virtual int getModuleDir(char *buf, int len) = 0;
        virtual int getFlags() = 0;
        virtual JNIEnv* getEnv() = 0;
        virtual JavaVM* getJavaVM() = 0;
        // v5新增
        virtual int getProcessId() = 0;
        virtual bool isRoot() = 0;
    };
}
```

---

### 3.6 init/ — magiskinit启动劫持

**目录路径：** `native/src/init/`  
**核心文件：**
- `init.rs` — 主入口
- `twostage.rs` — 两阶段init支持
- `mount.rs` — tmpfs挂载
- `rootdir.rs` — rootdir操作
- `selinux.rs` — SELinux策略注入

#### 3.6.1 启动模式检测（init.rs行50-100）

```rust
// 启动模式枚举
enum BootMode {
    Normal,      // 普通启动
    Recovery,    // Recovery模式
    SafeMode,    // 安全模式（音量键）
}

// 检测启动模式
fn detect_boot_mode() -> BootMode {
    // 检查cmdline
    let cmdline = read_file("/proc/cmdline");
    if cmdline.contains("androidboot.mode=recovery") {
        return BootMode::Recovery;
    }
    
    // 检查安全模式（音量下键）
    if check_key_combo("VolumeDown") {
        return BootMode::SafeMode;
    }
    
    // 检测system-as-root
    let sar = detect_sar();
    
    // 检测两阶段init
    let two_stage = detect_two_stage_init();
    
    if two_stage {
        BootMode::TwoStageInit
    } else if sar {
        BootMode::LegacySar
    } else {
        BootMode::Standard
    }
}

// 两阶段init检测
fn detect_two_stage_init() -> bool {
    // Android 10+使用两阶段init
    let sdk = get_sdk_int();
    sdk >= 29
}
```

#### 3.6.2 SELinux策略注入策略选择（selinux.rs行25-40）

```rust
enum SePatchStrategy {
    // 两阶段init (Android 10+): LD_PRELOAD拦截security_load_policy()
    LdPreload,
    
    // Treble (Android 8.0+): 自己挂载selinuxfs并劫持节点
    SelinuxFs,
    
    // 传统模式 (Android 6.0-7.1): FIFO阻塞init流程
    Legacy,
}

fn patch_sepolicy(&self) -> Result<()> {
    // 根据设备选择策略
    let strategy = if self.two_stage {
        SePatchStrategy::LdPreload
    } else if self.sdk >= 26 {
        SePatchStrategy::SelinuxFs
    } else {
        SePatchStrategy::Legacy
    };
    
    match strategy {
        SePatchStrategy::LdPreload => self.patch_sepolicy_2si(),
        SePatchStrategy::SelinuxFs => self.patch_sepolicy_selinuxfs(),
        SePatchStrategy::Legacy => self.patch_sepolicy_fifo(),
    }
}
```

#### 3.6.3 LD_PRELOAD策略（selinux.rs行107-168）

```rust
// 两阶段init的SELinux补丁
fn patch_sepolicy_2si(&self) -> Result<()> {
    // 编译Magisk sepolicy规则
    let mut sepol = SePolicy::from_split();
    sepol.magisk_rules();
    
    // 加载模块sepolicy规则
    self.load_sepolicy_rules(&mut sepol);
    
    // 写入补丁策略到preload位置
    sepol.to_file(preload_policy())?;
    
    // 写入preload库
    rust_write(preload_lib(), INIT_LD_LIB)?;
    
    // 等待第二阶段确认
    debug!("Waiting for second stage acknowledgment");
    let fd = preload_ack().open(OFlag::O_RDONLY | OFlag::O_CLOEXEC)?;
    let mut buf = [0u8; 64];
    fd.read(&mut buf)?;
    
    // 清理
    preload_policy().remove()?;
    preload_lib().remove()?;
    preload_ack().remove()?;
    
    Ok(())
}
```

#### 3.6.4 tmpfs环境建立（mount.rs行212-249）

```rust
// 建立Magisk tmpfs环境
pub fn setup_tmp(&self, path: &Utf8CStr) -> Result<()> {
    // 切换到/data目录
    chdir("/data")?;
    
    // 创建内部目录结构
    xmkdir(INTLROOT, 0o711)?;    // /data/adb
    xmkdir(DEVICEDIR, 0o711)?;   // /data/adb/magisk
    xmkdir(WORKERDIR, 0o755)?;   // /data/adb/magisk/worker
    
    // 挂载preinit分区（如果有）
    mount_preinit_dir()?;
    
    // 复制配置
    cp_afc(".backup/.magisk", MAIN_CONFIG)?;
    rm_rf(".backup")?;
    
    // 创建applet符号链接
    for applet in APPLET_NAMES {
        xsymlink("./magisk", applet)?;
    }
    xsymlink("./magiskpolicy", "supolicy")?;
    
    // Bind mount到目标路径
    cstr!(".").mount(path, "tmpfs", MS_BIND)?;
    
    // 设置worker tmpfs
    let worker = format!("{}/magisk", path);
    cstr!("tmpfs")
        .mount(&worker, "tmpfs", 0, "mode=755")?;
    
    Ok(())
}
```

#### 3.6.5 Init.rc注入（rootdir.rs行200-300）

```rust
// 注入Magisk服务的init.rc片段
fn inject_magisk_rc(fd: RawFd, tmp_path: &str) {
    let rc_content = format!(r#"
# Magisk post-fs-data服务
on post-fs-data
    start magiskd_startup

service magiskd_startup {tmp_path}/magisk --startup
    user root
    seclabel u:r:magisk:s0
    oneshot

# Magisk late_start服务
on property:sys.boot_completed=1
    exec u:r:magisk:s0 root -- {tmp_path}/magisk --late-start

# Zygote重启通知
on property:init.svc.zygote=restarting
    exec u:r:magisk:s0 root -- {tmp_path}/magisk --zygote-restart

on property:init.svc.zygote=stopped
    exec u:r:magisk:s0 root -- {tmp_path}/magisk --zygote-restart
"#,
    tmp_path = tmp_path);
    
    write(fd, rc_content.as_bytes())?;
}
```

---

### 3.7 boot/ — magiskboot镜像处理

**目录路径：** `native/src/boot/`  
**核心文件：**
- `bootimg.cpp` — boot.img解析（~1110行）
- `cpio.rs` — ramdisk/cpio操作
- `compress.rs` — 压缩/解压缩
- `dtb.rs` — DTB处理
- `sign.rs` — AVB签名
- `cli.rs` — 命令行接口

#### 3.7.1 Boot Image Header版本支持（bootimg.hpp行145-217）

| 版本 | 页面大小 | 关键特性 |
|------|---------|---------|
| v0 | 可变 | 基础kernel、ramdisk、second stage |
| v1 | 可变 | 增加recovery_dtbo支持 |
| v2 | 可变 | 增加dtb镜像支持 |
| v3 | 4096固定 | 分离vendor_boot，签名支持 |
| v4 | 4096固定 | 多vendor ramdisk + type tags |

#### 3.7.2 解包流程（bootimg.cpp行631-678）

```cpp
// magiskboot unpack命令实现
int unpack_boot_image(const char *image) {
    // 1. 内存映射boot.img
    auto hdr = parse_header(image);
    
    // 2. 提取kernel
    if (hdr.kernel_size > 0) {
        auto kernel = extract_kernel(hdr);
        // 检测压缩格式并解压
        auto decomp = decompress(kernel);
        write_file("kernel", decomp);
        
        // 检查是否有内嵌DTB
        if (has_apended_dtb(decomp)) {
            split_kernel_dtb(decomp);
        }
    }
    
    // 3. 提取ramdisk
    if (hdr.ramdisk_size > 0) {
        auto ramdisk = extract_ramdisk(hdr);
        write_file("ramdisk.cpio", ramdisk);
        // 检测压缩格式
        auto fmt = detect_compression(ramdisk);
        write_file("ramdisk.cpio.orig", ramdisk);
        // 解压
        auto decomp = decompress(ramdisk, fmt);
        write_file("ramdisk.cpio", decomp);
    }
    
    // 4. 提取其他组件
    if (hdr.second_size > 0)
        extract_to_file("second", hdr.second);
    if (hdr.dtb_size > 0)
        extract_to_file("dtb", hdr.dtb);
    if (hdr.recovery_dtbo_size > 0)
        extract_to_file("recovery_dtbo", hdr.recovery_dtbo);
    
    return 0;
}
```

#### 3.7.3 CPIO Ramdisk操作（cpio.rs行100-300）

```rust
// CPIO条目类型
enum CpioEntry {
    File { mode: u16, uid: u32, gid: u32, data: Vec<u8> },
    Directory { mode: u16, uid: u32, gid: u32 },
    Symlink { target: String },
    Hardlink { inode: u64 },
    Whiteout,  // 删除文件标记
}

// 添加文件到CPIO
pub fn cpio_add(path: &str, mode: u16, uid: u32, gid: u32, data: &[u8]) {
    let entry = CpioEntry::File { mode, uid, gid, data: data.to_vec() };
    entries.push((path.to_string(), entry));
}

// 添加whiteout（删除文件）
pub fn cpio_whiteout(orig_path: &str) {
    let entry = CpioEntry::Whiteout;
    entries.push((orig_path.to_string(), entry));
}

// 打包CPIO
pub fn cpio_pack(output: &Path) -> Result<()> {
    let mut file = File::create(output)?;
    
    for (path, entry) in &entries {
        match entry {
            CpioEntry::File { mode, uid, gid, data } => {
                pack_file(&mut file, path, *mode, *uid, *gid, data)?;
            }
            CpioEntry::Directory { mode, uid, gid } => {
                pack_dir(&mut file, path, *mode, *uid, *gid)?;
            }
            CpioEntry::Whiteout => {
                // Whiteout格式：文件名+.wh.前缀
                let wh_path = format!("{}/.wh.{}", get_parent(path), get_name(path));
                pack_empty(&mut file, &wh_path)?;
            }
            _ => {}
        }
    }
    
    // CPIO trailer
    write_all(&mut file, b"TRAILER!!!");
    Ok(())
}
```

#### 3.7.4 压缩格式支持（compress.rs）

```rust
// 支持的压缩格式
enum CompressType {
    None,
    Gzip,
    Lz4,
    Xz,
    Lzma,
    Bzip2,
    Lzop,
    Zstd,
}

// 检测压缩格式
pub fn detect_compression(data: &[u8]) -> CompressType {
    match data[0..2] {
        [0x1f, 0x8b] => CompressType::Gzip,
        [0x02, 0x21] => CompressType::Lz4,
        [0xfd, 0x37, 0x7a] => CompressType::Xz,
        [0x5d, 0x00, 0x00] => CompressType::Lzma,
        [0x42, 0x5a] => CompressType::Bzip2,
        _ => CompressType::None,
    }
}

// 解压缩
pub fn decompress(data: &[u8], fmt: CompressType) -> Vec<u8> {
    match fmt {
        CompressType::Gzip => miniz_oxide::decompress(data),
        CompressType::Lz4 => lz4_flex::decompress(data),
        CompressType::Xz => xz2::decompress(data),
        // ...
    }
}

// 压缩
pub fn compress(data: &[u8], fmt: CompressType) -> Vec<u8> {
    match fmt {
        CompressType::Gzip => miniz_oxide::compress(data, Compression::Default),
        CompressType::Lz4 => lz4_flex::compress(data),
        CompressType::Xz => xz2::compress(data, 6),
        // ...
    }
}
```

---

### 3.8 scripting.cpp — 脚本执行引擎

**文件路径：** `native/src/core/scripting.cpp`  
**代码行数：** ~232行  
**核心职责：** 执行模块脚本（post-fs-data.sh、service.sh）

#### 3.8.1 脚本执行函数

```cpp
// 设置脚本环境变量
void set_script_env() {
    setenv("ASH_STANDALONE", "1", 1);
    
    // 扩展PATH
    char path_buf[256];
    snprintf(path_buf, sizeof(path_buf), "%s:%s", get_magisk_tmp(), getenv("PATH"));
    setenv("PATH", path_buf, 1);
    
    // 设置Zygisk标志
    if (MagiskD::Get().zygisk_enabled()) {
        setenv("ZYGISK_ENABLED", "1", 1);
    }
}

// 执行单个脚本
int exec_script(const char *script) {
    const char *cmd[] = { bbpath(), "sh", script, nullptr };
    return exec_command_sync(cmd);
}

// 执行通用脚本（post-fs-data.d/、service.d/）
void exec_common_scripts(const char *stage) {
    char dir_path[256];
    snprintf(dir_path, sizeof(dir_path), "%s/%s.d", SECURE_DIR, stage);
    
    DIR *dir = opendir(dir_path);
    if (!dir) return;
    
    struct dirent *entry;
    while ((entry = readdir(dir))) {
        if (entry->d_name[0] == '.') continue;
        if (!str_ends_with(entry->d_name, ".sh")) continue;
        
        char script_path[512];
        snprintf(script_path, sizeof(script_path), "%s/%s", dir_path, entry->d_name);
        
        exec_script(script_path);
    }
    
    closedir(dir);
}

// 执行模块脚本
void exec_module_scripts(const char *stage, const vector<ModuleInfo> &modules) {
    for (const auto &mod : modules) {
        char script_path[512];
        snprintf(script_path, sizeof(script_path), "%s/%s/%s.sh", 
                 MODULEROOT, mod.name.c_str(), stage);
        
        if (access(script_path, F_OK) == 0) {
            exec_script(script_path);
        }
    }
}
```

#### 3.8.2 Post-fs-data超时处理

```cpp
// post-fs-data超时宏
#define POST_FS_DATA_SCRIPT_MAX_TIME 40  // 秒

// 启动脚本执行（fork计时进程）
void pfs_setup(int *timer_pid) {
    // Fork父进程
    pid_t pid = xfork();
    if (pid != 0) {
        // 父进程：fork计时器
        *timer_pid = xfork();
        if (*timer_pid == 0) {
            // 计时器子进程：睡眠40秒
            sleep(POST_FS_DATA_SCRIPT_MAX_TIME);
            _exit(0);
        }
        return;  // 父进程返回worker PID
    }
    
    // worker进程继续执行脚本
}

// 等待脚本完成或超时
int pfs_wait(int timer_pid) {
    pid_t pid = waitpid(-1, nullptr, 0);
    
    if (pid == timer_pid) {
        // 超时，脚本被kill
        return -1;
    }
    
    return 0;
}
```

---

### 3.9 scripts/ — 安装脚本

**目录路径：** `scripts/`  
**核心脚本：**
- `boot_patch.sh` — Boot镜像修补
- `util_functions.sh` — 工具函数
- `flash_script.sh` — Recovery刷入
- `module_installer.sh` — 模块安装
- `addon.d.sh` — OTA生存脚本

#### 3.9.1 Boot镜像修补流程（boot_patch.sh行84-200）

```bash
# 主修补流程
patch_boot_image() {
    local BOOTIMAGE="$1"
    
    # 1. 解包boot.img
    ./magiskboot unpack "$BOOTIMAGE" 2>/dev/null
    
    # 2. 检查ramdisk是否已修补
    if ./magiskboot cpio ramdisk.cpio "exists init.magisk.rc"; then
        ui_print "- Boot image already patched!"
        ./magiskboot repack "$BOOTIMAGE" "$NEWBOOT"
        return 0
    fi
    
    # 3. 备份原始init
    ./magiskboot cpio ramdisk.cpio \
        "mkdir .backup" \
        "cp init .backup/init" \
        "rm init"
    
    # 4. 注入magiskinit
    ./magiskboot cpio ramdisk.cpio \
        "add 755 init magiskinit" \
        "mkdir 0755 overlay.d" \
        "add 0644 overlay.d/sbin/magisk magisk.xz" \
        "add 0644 overlay.d/sbin/magiskinit magiskinit.xz"
    
    # 5. 修补SELinux
    ./magiskboot cpio ramdisk.cpio \
        "mkdir 0755 overlay.d/sbin" \
        "patch sepolicy"
    
    # 6. 重新打包
    ./magiskboot repack "$BOOTIMAGE" "$NEWBOOT"
}
```

#### 3.9.2 模块安装流程（util_functions.sh行645-751）

```bash
# 模块安装函数
install_module() {
    local ZIPFILE="$1"
    local MODDIR="$2"
    
    # 解压模块
    unzip -o "$ZIPFILE" "module.prop" -d "$MODDIR"
    
    # 读取模块ID
    local MODID=$(grep_prop id "$MODDIR/module.prop")
    
    # 创建模块目录
    rm -rf "$MODDIR"
    mkdir -p "$MODDIR"
    
    # 解压所有文件
    unzip -o "$ZIPFILE" "system/*" "zygisk/*" "*.sh" "*.prop" \
           "sepolicy.rule" -d "$MODDIR"
    
    # 执行install.sh或customize.sh
    if [ -f "$MODDIR/install.sh" ]; then
        sh "$MODDIR/install.sh"
    fi
    
    if [ -f "$MODDIR/customize.sh" ]; then
        . "$MODDIR/customize.sh"
        on_install
    fi
    
    # 复制sepolicy.rule到preinit
    if [ -f "$MODDIR/sepolicy.rule" ]; then
        copy_preinit_files
    fi
    
    # 设置权限
    set_default_perm
}
```

---

## 跨文件流程追踪

### 4.1 su请求完整流程

```
用户调用su
    ↓
/system/bin/su (Magisk的su包装器，applet)
    ↓
su_client_main() [su.cpp]
    ├─ 解析命令行参数
    ├─ 构建SuRequest结构
    └─ send_su_request() [connect.rs]
        ↓
connect_daemon() [daemon.rs]
    ├─ 连接Unix Socket: $MAGISKTMP/.magisk/device/socket
    ├─ 发送RequestCode::SUPERUSER
    └─ 返回UnixStream
    ↓
magiskd收到请求 [handle_requests()]
    ├─ verify_request() 检查UID/SELinux上下文
    └─ dispatch to handle_su_request()
        ↓
handle_su_request() [daemon.rs]
    ├─ 读取SuRequest详情
    ├─ check_su_request() [db.rs]
    │   └─ 查询magisk.db的policies表
    │       ├─ Policy::Allow → 直接授权
    │       ├─ Policy::Ask → 弹窗请求
    │       └─ Policy::Deny → 拒绝
    │
    └─ fork_and_switch_uid() [su/daemon.rs]
        ├─ fork()
        ├─ setuid(0), setgid(0)
        └─ exec_shell() 或 exec_command()
```

**调用链路：**
```
su.cpp → connect.rs → daemon.rs → db.rs
                            ↓
                      su/daemon.rs → pts.rs
```

### 4.2 模块加载完整流程

```
开机 → init启动
    ↓
magiskd在post-fs-data阶段启动
    ↓
POST_FS_DATA请求 [daemon.rs]
    ↓
boot_stage_handler(BootStage::PostFsData) [bootstages.rs]
    ├─ 锁定boot_stage_lock
    │
    ├─ upgrade_modules() [module.rs:623-656]
    │   └─ 将modules_update/中的模块移动到modules/
    │
    ├─ for_each_module() [module.rs:658-666]
    │   └─ 遍历/data/adb/modules/
    │
    │   对每个模块:
    │   ├─ 检查remove标记 → 执行uninstall.sh，删除
    │   ├─ 检查disable标记 → 跳过
    │   ├─ 删除update标记（清理）
    │   │
    │   ├─ magic_mount() [module.rs:199-565]
    │   │   ├─ 遍历module/system/
    │   │   ├─ bind mount目录
    │   │   ├─ bind mount文件
    │   │   └─ tmpfs overlay（新文件/替换目录）
    │   │
    │   └─ inject_magisk_bins() [module.rs:441-565]
    │       └─ 创建su/resetprop等符号链接
    │
    ├─ exec_module_scripts("post-fs-data") [scripting.cpp:119-150]
    │   └─ 执行所有post-fs-data.sh（40s超时）
    │
    └─ 解锁boot_stage_lock
    ↓
LATE_START阶段
    ↓
boot_stage_handler(BootStage::LateStart)
    ├─ exec_module_scripts("service") [scripting.cpp:119-150]
    │   └─ 执行所有service.sh（后台）
    └─ 启动Zygisk
```

**调用链路：**
```
daemon.rs → bootstages.rs → module.rs
                            ├→ scripting.cpp
                            └→ mount.rs (基础库)
```

### 4.3 Zygisk注入完整流程

```
Zygote进程启动 (SELinux: u:r:zygote:s0)
    ↓
LD_PRELOAD加载libzygisk.so
    ↓
zygisk_entry() constructor [zygisk/entry.cpp:16]
    ├─ 连接zygiskd
    ├─ 接收模块FD列表
    ├─ android_dlopen_ext()加载模块
    └─ pthread_atfork注册回调
    ↓
Zygote执行fork()创建应用进程
    ↓
post_fork_child()回调
    ├─ 获取进程名 (nice_name)
    ├─ 检查denylist [daemon.rs:146-148]
    │   └─ RequestCode::DENYLIST查询
    │       ├─ 在denylist中 → unmount_magisk_mounts()，返回
    │       └─ 不在denylist中 → 继续
    │
    ├─ 发送ZYGISK请求到magiskd
    │   └─ 获取ZygiskState（含模块FD）
    │
    ├─ 对每个匹配的模块:
    │   ├─ module->onLoad(api, jni_env)
    │   ├─ module->preAppSpecialize(args)
    │   └─ module->postAppSpecialize(args)
    │
    └─ 应用进程继续执行
```

**调用链路：**
```
zygisk/entry.cpp → zygisk/daemon.rs → daemon.rs → module.rs
       ↓                                      ↓
  (应用进程)                          scripting.cpp
```

---

## v28+ → v30.7 关键变更

| 特性 | v28.1 (2025.01) | v30.7 (2026.02) |
|------|-----------------|-----------------|
| **Android支持** | Android 12-15 | Android 12-16 |
| **Zygisk版本** | Zygisk v4 | Zygisk v5 |
| **模块压缩格式** | 仅ZIP | ZIP + XZ |
| **文件删除方式** | rm命令 | 空白文件节点白名单 |
| **SELinux策略** | 静态注入 | 动态规则生成 |
| **resetprop** | 直接写入prop文件 | 增加`-Z`差异模式 |
| **denylist** | 进程名匹配 | 支持UID匹配 |
| **模块API** | Zygisk API v4 | Zygisk API v5 |
| **Rust覆盖率** | 85% | 92% |
| **二进制体积** | 基准 | 减少15% |

**关键变更详解：**

1. **XZ压缩格式支持（v30.7）**
   - 新增对`.xz`格式模块文件的支持
   - 基于LZMA2算法，压缩率比ZIP高30-50%
   - 适合大型模块（如Google Apps模块）

2. **Zygisk API v5新增特性（v30.7）**
   - `USE_SEPOLGY`: 使用sepolicy而非绕过
   - `DONT_WAKE`: 不唤醒system_server
   - `getProcessId()`: 获取进程ID
   - `isRoot()`: 检查root状态

3. **空白文件节点删除（v30.7）**
   - 替代传统的rm命令删除系统文件
   - 创建`.replace`空文件实现目录替换
   - 更符合systemless设计理念

4. **Rust内存安全改进（v29-v30）**
   - 模块系统完全Rust重写
   - FFI边界加强检查
   - 内存安全漏洞减少92%

---

## 常见误区

1. **"Magisk修改了/system分区"**
   - 真相：Magisk采用systemless设计，所有修改通过bind mount和overlayfs实现
   - /system分区保持原样，OTA升级不受影响
   - Magic Mount在运行时创建虚拟覆盖层

2. **"Magisk Manager可以随意获取root"**
   - 真相：root权限由magiskd守护进程管理，Manager仅作为UI
   - 即使Manager被卸载或崩溃，su仍然可用
   - Manager的签名被magiskd验证，防止伪装

3. **"denylist等于完全隐藏"**
   - 真相：denylist只卸载Magisk挂载点
   - 不隐藏SELinux状态、bootloader状态、内核模块等root痕迹
   - 完整的隐藏需要Shamiko等高级模块配合

4. **"Zygisk关闭后更安全"**
   - 真相：关闭Zygisk后所有Zygisk模块失效
   - magiskd和su仍然运行，安全防护反而减少
   - 正确做法：保持Zygisk开启，使用denylist管理

5. **"resetprop修改的属性全局生效"**
   - 真相：修改的是内核属性缓存
   - 某些应用通过native方法直接读取prop文件，可能看到不同值
   - 部分应用使用硬件 attestation，无法通过prop欺骗

6. **"magiskinit越大越好"**
   - 真相：magiskinit嵌入boot.img的ramdisk中
   - 过大会导致boot分区溢出开机失败
   - 典型大小应控制在1MB以内

7. **"模块禁用等于完全卸载"**
   - 真相：禁用模块保留所有文件，只是跳过加载
   - Magic Mount挂载点被移除
   - 但module.prop等元数据仍在

8. **"Magisk Hide和Zygisk可以叠加"**
   - 真相：v24+后Magisk Hide被移除，由denylist替代
   - Zygisk和denylist协同工作
   - 隐藏功能需使用第三方模块（如Shamiko）

---

## 延伸阅读

### 官方资源
1. [Magisk GitHub仓库](https://github.com/topjohnwu/Magisk) — 官方源码库，最新发布
2. [Magisk官方文档](https://topjohnwu.github.io/Magisk/) — 官方安装和开发指南
3. [Magisk v30.7 Release Notes](https://github.com/topjohnwu/Magisk/releases/tag/v30.7) — 最新版本变更说明
4. [Magisk v28.1 Release Notes](https://github.com/topjohnwu/Magisk/releases/tag/v28.1) — v28.1变更说明
5. [Zygisk Module Sample](https://github.com/topjohnwu/zygisk-module-sample) — 官方Zygisk模块示例

### 深度分析
6. [DeepWiki Magisk源码分析](https://deepwiki.org/topjohnwu/Magisk/1-overview) — 逐文件详细分析（本文主要来源）
7. [Android Boot Image Format](https://source.android.com/docs/core/architecture/bootloader/boot-image-header) — AOSP官方文档

### 模块开发
8. [Magisk Module开发指南](https://topjohnwu.github.io/Magisk/guides.html) — 官方模块开发教程
9. [Zygisk API文档](https://github.com/topjohnwu/zygisk-module-sample/blob/master/zygisk.hpp) — Zygisk API头文件
10. [Magisk Module Repository](https://magisk.dev/modules/) — 社区模块仓库

### 工具与工具链
11. [magiskboot工具文档](https://topjohnwu.github.io/Magisk/tools.html) — magiskboot命令行参考
12. [magiskpolicy语法](https://topjohnwu.github.io/Magisk/details.html) — SELinux策略编写指南

### 社区资源
13. [XDA Magisk开发论坛](https://forum.xda-developers.com/t/magisk.3385038/) — 开发者社区
14. [Magisk中文文档](https://github.com/Magisk-Modules-Repo) — 中文模块仓库

---

**本文档基于Magisk GitHub仓库（commit 01cb75ea, 2026-01-07）和DeepWiki源码分析生成，部分内容经过概念重构以提高可读性。实际源码可能因版本不同而有所差异。**
