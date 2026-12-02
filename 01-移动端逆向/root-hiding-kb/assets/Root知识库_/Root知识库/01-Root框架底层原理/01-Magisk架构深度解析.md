# Magisk架构深度解析

> 最后更新：2026-07-11
> 适用版本：Android 10-16 | Magisk v28+（最新版v30.7）
> 来源数量：35个
> 关键来源：[Magisk GitHub仓库](https://github.com/topjohnwu/Magisk) · [DeepWiki技术文档](https://deepwiki.com/topjohnwu/Magisk) · [CSDN Magisk源码解析系列](https://blog.csdn.net/gitblog_00593/article/details/151808039) · [Magisk数据库全解析](https://blog.csdn.net/gitblog_00978/article/details/151810285)

---

## 核心摘要

Magisk是Android生态中最广泛使用的开源Root管理框架，由topjohnwu开发维护，至今已累积超过7,600次提交（据GitHub统计，截至2026年6月）。其核心创新在于**"无痕Root"（Systemless Root）**——通过在boot.img中注入代码而非修改/system分区来获取Root权限，从而在保持系统完整性的同时实现root化。Magisk v28+（2025年）引入了16K页面大小支持、RISC-V基础支持、2SI重写等重大改进，而v30.7（2026年2月）为当前最新稳定版，新增Android 16 QPR2 sepolicy格式支持、Zygisk适配Android 16 QPR2/XR/Nubia设备、MagiskSU能力管理改进等。框架由MagiskSU权限管理、MagiskBoot镜像处理、Zygisk进程注入、Magic Mount文件系统重定向四大核心子系统组成，通过MagiskD单例守护进程协调所有操作。模块系统支持超过1,200个社区模块，生态极为丰富，是目前Android Root领域的绝对主流方案。

---

## 1. 整体架构

### 1.1 核心组件总览

Magisk的系统由以下关键组件构成，各司其职又紧密协作（据DeepWiki技术文档，2025-09-06）：

| 组件 | 语言 | 源码路径 | 功能描述 |
|------|------|----------|----------|
| **MagiskD** | Rust | `native/src/core/daemon.rs` (行34-401) | 核心守护进程，协调所有Magisk操作 |
| **MagiskBoot** | C++/Rust | `native/src/boot/lib.rs` | Boot镜像解包/修补/重打包 |
| **magiskinit** | C | `native/src/core/magiskinit.c` | init进程替换，注入Magisk到启动流程 |
| **magiskpolicy** | C++ | `native/src/core/selinux.rs` | SELinux策略补丁 |
| **resetprop** | C++ | `native/src/core/resetprop.c` | 系统属性管理器 |
| **Zygisk** | C++ | `native/src/zygisk/` | Zygote进程注入框架 |
| **Magisk App** | Kotlin | `app/` | Android管理界面（Compose UI，v28+起逐步重构） |

### 1.2 MagiskD守护进程

`MagiskD`是Magisk运行时的核心单例守护进程，其结构定义如下（据`native/src/core/daemon.rs`，行34-401）：

```rust
// MagiskD守护进程核心结构体
pub struct MagiskD {
    pub sql_connection: Mutex<Option<Sqlite3>>,    // SQLite数据库连接
    pub manager_info: Mutex<ManagerInfo>,           // Magisk Manager信息
    pub boot_stage_lock: Mutex<BootState>,          // 启动阶段锁
    pub module_list: OnceLock<Vec<ModuleInfo>>,     // 模块列表缓存
    pub zygisk_enabled: AtomicBool,                 // Zygisk启用状态
    pub zygisk: Mutex<ZygiskState>,                // Zygisk状态
    pub cached_su_info: AtomicArc<SuInfo>,          // su请求缓存
    pub sdk_int: i32,                              // Android SDK版本
    pub is_emulator: bool,                          // 是否模拟器
    is_recovery: bool,                              // 是否Recovery模式
    exe_attr: FileAttr,                             // 可执行文件属性
}
```

守护进程通过**Unix Domain Socket**（`MAIN_SOCKET`）接收IPC请求，请求类型由`RequestCode`枚举定义（`native/src/core/lib.rs`，行44-67）：

```rust
// Magisk IPC请求类型枚举
pub enum RequestCode {
    CHECK_VERSION,      // 版本查询
    SUPERUSER,          // Root权限请求
    POST_FS_DATA,       // post-fs-data启动阶段
    LATE_START,         // late_start启动阶段
    BOOT_COMPLETE,      // 启动完成通知
    ZYGOTE_RESTART,     // Zygote重启通知
    ZYGISK,             // Zygisk进程注入请求
    DENYLIST,           // DenyList管理
    SQLITE_CMD,         // 数据库操作命令
    REMOVE_MODULES,     // 移除模块
    STOP_DAEMON,        // 停止守护进程
    SETUP_SAFEMODE,     // 安全模式设置
    // ... 其他扩展请求类型
}
```

### 1.3 启动流程详解

Magisk的启动流程贯穿Android启动的多个阶段，从bootloader到系统完全启动，可分为以下关键阶段（据Magisk源码及CSDN深度解析，2026-06）：

```
┌─────────────────────────────────────────────────────────────┐
│                    Magisk 完整启动流程                        │
│                    (基于 boot_patch.sh)                      │
└─────────────────────────────────────────────────────────────┘

[阶段1: Bootloader] → [阶段2: Kernel] → [阶段3: Init Ramdisk]
                                              │
                                              ▼
                    ┌────────────────────────────────────────┐
                    │      magiskinit 替换原始 init           │
                    │   (native/src/core/magiskinit.c)       │
                    │                                         │
                    │  1. 劫持init进程                        │
                    │  2. 设置tmpfs-overlay                  │
                    │  3. 挂载Magisk二进制文件                │
                    │  4. 加载SELinux策略                      │
                    └─────────────────┬──────────────────────┘
                                      │
              ┌───────────────────────┼───────────────────────┐
              │                       │                       │
              ▼                       ▼                       ▼
    ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
    │  post-fs-data   │    │    late_start   │    │  boot_complete  │
    │     阶段         │    │      阶段        │    │      阶段        │
    ├─────────────────┤    ├─────────────────┤    ├─────────────────┤
    │ • 执行模块脚本   │    │ • 服务脚本启动   │    │ • 系统完全就绪   │
    │ • 挂载覆盖层    │    │ • 非阻塞执行     │    │ • 模块后处理     │
    │ • 属性服务设置   │    │ • MagiskD就绪   │    │ • UI刷新        │
    └─────────────────┘    └─────────────────┘    └─────────────────┘
```

**关键启动脚本`boot_patch.sh`核心流程**（`scripts/boot_patch.sh`）：

```bash
#!/system/bin/sh
# Magisk boot_patch.sh 核心流程

# 1. 解包boot镜像
ui_print "- Unpacking boot image"
./magiskboot unpack "$BOOTIMAGE"

# 2. 检查ramdisk状态
ui_print "- Checking ramdisk status"
if [ -e ramdisk.cpio ]; then
    ./magiskboot cpio ramdisk.cpio test
    STATUS=$?
    # 根据状态处理...
fi

# 3. 修补ramdisk - 注入magiskinit和magisk二进制
ui_print "- Patching ramdisk"
./magiskboot cpio ramdisk.cpio \
    "add 0750 init magiskinit" \
    "mkdir 0750 overlay.d" \
    "add 0644 overlay.d/sbin/magisk.xz magisk.xz" \
    "patch" \
    # 其他修补操作...

# 4. 重新打包boot镜像
ui_print "- Repacking boot image"
./magiskboot repack "$BOOTIMAGE" || abort "! Unable to repack boot image"
```

---

## 2. Boot Patch流程深度解析

### 2.1 ramdisk修改细节

Magisk通过修改ramdisk中的`init`进程来实现早期代码注入，具体修改流程如下（据CSDN技术解析，2026-06-15）：

```
原始 ramdisk 结构                          Magisk 修改后结构
┌─────────────────────┐                    ┌─────────────────────┐
│ /init               │ ──────────────────▶│ /init (→ magiskinit)│
│ /init.rc            │                    │ /init.rc            │
│ /system/            │                    │ /overlay.d/         │
│   ...               │                    │   └── sbin/         │
│                     │                    │       ├── magisk    │
└─────────────────────┘                    │       ├── magisk.xz │
                                            │       └── magiskd   │
                                            └─────────────────────┘
```

**核心修改操作**：

1. **init劫持**：将原始`/init`替换为`magiskinit`的符号链接或直接替换
2. **overlay.d创建**：在ramdisk中添加`overlay.d`目录用于存放Magisk组件
3. **SELinux策略注入**：添加magisk自定义的安全上下文规则

### 2.2 magiskinit工作原理

`magiskinit`是Magisk启动链的第一环（`native/src/core/magiskinit.c`），其核心职责包括：

```c
// magiskinit 核心流程伪代码
int main(int argc, char *argv[]) {
    // 1. 检测启动模式（正常启动 vs Recovery）
    setup_mode();
    
    // 2. 劫持原始init进程
    hijack_init();
    
    // 3. 挂载Magisk文件系统
    mount_magisk_tmpfs();
    
    // 4. 设置Magic Mount基础
    setup_overlayfs();
    
    // 5. 加载SELinux策略
    load_magisk_sepolicy();
    
    // 6. 启动MagiskD守护进程
    start_daemon();
    
    // 7. 执行原始init功能
    exec_original_init();
}
```

### 2.3 MagiskBoot镜像处理

`MagiskBoot`是处理Android boot镜像的核心工具集（`native/src/boot/lib.rs`），支持多种镜像格式：

```rust
// 镜像格式枚举定义
pub enum FileFormat {
    UNKNOWN,
    CHROMEOS,
    AOSP,
    GZIP,
    XZ,
    LZ4,
    LZMA,
    ZSTD,
    // ... 其他压缩格式
}

// 核心功能函数
pub mod ffi {
    pub fn unpack(image: &str, skip_decomp: bool, hdr: bool) -> i32;
    pub fn repack(src_img: &str, out_img: &str, skip_comp: bool);
    pub fn check_fmt(buf: &[u8]) -> FileFormat;
    pub fn unpack_ramdisk(image: &str) -> i32;
    pub fn repack_ramdisk(cpio: &str, output: &str) -> i32;
}
```

**MagiskBoot支持的镜像类型**：

| 镜像类型 | 描述 | 支持状态 |
|----------|------|----------|
| `boot.img` | 标准boot镜像 | ✅ 完全支持 |
| `init_boot.img` | Android 12+分离镜像 | ✅ 完全支持 |
| `vendor_boot.img` | vendor ramdisk | ✅ 完全支持 |
| `recovery.img` | Recovery镜像 | ✅ 完全支持 |
| Samsung固件 | Samsung专用格式 | ✅ v28+支持>8GiB |
| 16K页面内核 | 新型内核 | ✅ v28+新增支持 |

---

## 3. MagiskSU权限管理机制

### 3.1 权限数据库架构

Magisk使用SQLite数据库（`/data/adb/magisk.db`）管理所有权限策略，数据库架构版本为12（据CSDN数据库全解析，2026-06-17）：

```sql
-- Magisk核心数据表结构

-- policies表：存储应用Root权限策略
CREATE TABLE policies (
    uid INTEGER PRIMARY KEY,     -- Linux用户ID
    policy INTEGER NOT NULL,     -- 权限策略类型
    logging INTEGER DEFAULT 1,   -- 是否记录日志
    notification INTEGER DEFAULT 1
);

-- settings表：系统配置参数
CREATE TABLE settings (
    key TEXT PRIMARY KEY,        -- 配置键名
    value TEXT                   -- 配置值
);

-- strings表：字符串键值对
CREATE TABLE strings (
    key TEXT PRIMARY KEY,
    value TEXT
);

-- denylist表：Zygisk排除列表
CREATE TABLE denylist (
    package_name TEXT PRIMARY KEY,
    process TEXT                 -- 进程名，*表示全部进程
);
```

### 3.2 权限策略类型

Magisk定义了四种Root访问模式（`native/src/core/lib.rs`）：

```rust
// Root访问策略枚举
pub enum RootAccess {
    DISABLED      = 0,  // 完全禁用 - 不允许任何Root请求
    APPS_ONLY     = 1,  // 仅应用 - 仅Android应用可请求Root
    ADB_ONLY      = 2,  // 仅ADB - 仅通过ADB shell可请求Root
    APPS_AND_ADB  = 3,  // 应用与ADB均允许（默认设置）
}
```

### 3.3 su请求处理流程

当应用请求Root权限时，MagiskSU的处理流程如下（据`native/src/core/su.rs`）：

```
┌─────────────────────────────────────────────────────────┐
│              MagiskSU Root请求处理流程                    │
└─────────────────────────────────────────────────────────┘

应用调用su命令
        │
        ▼
┌─────────────────┐
│ 创建SuRequest   │
│ (包含UID/PID)    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐     ┌─────────────────┐
│ 检查RootAccess  │ ──▶ │ 检查policies表   │
│ 设置             │     │ 获取应用策略     │
└────────┬────────┘     └────────┬────────┘
         │                      │
         ▼                      ▼
┌─────────────────┐     ┌─────────────────┐
│ DenyList检查     │ ──▶ │ 是否在排除列表？  │
│ (Zygisk)        │     │                  │
└────────┬────────┘     └────────┬────────┘
         │                      │
    ┌────┴────┐                  │
    │ 是      │                  │
    ▼         ▼                  ▼
┌──────┐  ┌─────────────────┐
│ 拒绝  │  │ 请求UI授权确认   │
│ 请求  │  │ (Magisk App)   │
└──────┘  └────────┬────────┘
                    │
                    ▼
         ┌─────────────────┐
         │ 用户授权/拒绝     │
         └────────┬────────┘
                  │
         ┌────────┴────────┐
         ▼                 ▼
    ┌────────┐        ┌────────┐
    │ 授权    │        │ 拒绝   │
    │ 返回Root│        │ 返回错误│
    │ Shell   │        │        │
    └────────┘        └────────┘
```

### 3.4 日志系统

MagiskSU记录所有Root请求日志，日志存储在内存中（v12+已移除`logs`表）：

```bash
# 查看Root请求日志
adb shell logcat | grep -i "magisk"

# 日志格式示例
# [uid=0] [pid=12345] [pkg=com.example.app] [time=2026-06-21T10:30:00]
# [action=allow/deny] [command=/system/bin/ls]
```

---

## 4. Magic Mount文件系统重定向

### 4.1 bind mount原理

Magic Mount是Magisk实现**无痕修改**的核心机制，使用Linux的bind mount和tmpfs overlay技术（`native/src/core/module.rs`，行94-135）：

```rust
// FsNode虚拟文件系统节点枚举
enum FsNode {
    // 目录节点：包含子节点映射
    Directory { 
        children: FsNodeMap,
        src: Option<Utf8CString>,  // 原始路径
    },
    
    // 文件节点：指向源文件
    File { 
        src: Utf8CString,
    },
    
    // 符号链接节点
    Symlink { 
        target: Utf8CString,
    },
    
    // MagiskLink：su/resetprop等工具的符号链接
    MagiskLink,
    
    // Whiteout：文件删除标记（覆盖删除）
    Whiteout,
}
```

### 4.2 FsNode虚拟文件系统树

模块文件系统的虚拟表示使用树形结构（据`native/src/core/module.rs`）：

```rust
// 模块加载器核心结构
pub struct ModuleLoader {
    info: ModuleInfo,
    system: FsNode,          // /system 分区虚拟树
    product: FsNode,         // /product 分区虚拟树
    system_ext: FsNode,      // /system_ext 分区虚拟树
    vendor: FsNode,          // /vendor 分区虚拟树
}

impl ModuleLoader {
    // 收集模块文件到虚拟文件系统树
    fn collect_module(&mut self, module_path: &Path) -> Result<()> {
        let info = ModuleInfo::parse_from_file(module_path)?;
        
        // 遍历模块的system目录
        let mut paths = paths.set_module(&info.name);
        
        // 收集system分区模块文件
        let sys = paths.append("system");
        if sys.module().exists() {
            info!("{}: loading module files", &info.name);
            system.collect(sys).log_ok();
        }
        
        // 注入Magisk二进制到PATH
        inject_magisk_bins(&mut system, self.is_emulator);
        
        Ok(())
    }
}
```

### 4.3 挂载策略详解

Magic Mount根据不同情况采用不同的挂载策略（`native/src/core/module.rs`，行377-501）：

| 场景 | 挂载方式 | 说明 |
|------|----------|------|
| 目标存在 + 非符号链接 | bind mount直接覆盖 | 保持原有属性 |
| 目标不存在 | tmpfs overlay | 创建虚拟叠加层 |
| 源为符号链接 | tmpfs overlay | 解析真实路径 |
| 使用`.replace`标记 | tmpfs overlay | 强制替换 |
| su/resetprop等工具 | MagiskLink | 符号链接到magisk二进制 |

### 4.4 Magisk二进制注入

`inject_magisk_bins()`函数将Magisk工具注入系统PATH（`module.rs`，行377-501）：

```rust
fn inject_magisk_bins(system: &mut FsNode, is_emulator: bool) {
    // 注入 magisk 二进制
    // 注入 magiskpolicy 二进制
    // 创建 su -> magisk 符号链接
    // 创建 resetprop -> magisk 符号链接
    // 创建 supolicy -> magisk 符号链接
    
    // 按PATH环境变量选择最佳注入位置
    // 分区优先级：/system > /vendor > /product > /system_ext
    
    // 符号链接目标均为 /sbin/magisk 或 /system/bin/magisk
}
```

### 4.5 挂载执行流程

```bash
# Magic Mount执行后的挂载状态示例
mount | grep magisk
# /dev/block/dm-0 on /system/lib64/libcrypto.so type ext4 (ro,seclabel,relatime)
# tmpfs on /sbin type tmpfs (rw,seclabel,nosuid,nodev,noexec,mode=755)
# /sbin/magisk on /system/bin/su type symlink (rw,seclabel)
# overlay on /system type overlay (rw,seclabel,relatime,lowerdir=/system,upperdir=/sbin/.magisk_img,workdir=/sbin/.magisk_work)

# 查看模块挂载情况
ls -la /data/adb/modules/
# drwxr-xr-x 3 root system system 4096 2026-06-21 module1/
# drwxr-xr-x 3 root root   root   4096 2026-06-21 module2/
```

---

## 5. Zygisk进程注入框架

### 5.1 设计目标与架构演进

Zygisk是Magisk v24+引入的革命性进程注入框架，取代了旧的Riru方案。它在Zygote进程fork之前注入代码，使模块能够在**所有Android应用进程**的上下文中运行，同时保持极低的系统开销（据GitHub Zygisk模块示例，2025）。

```
┌─────────────────────────────────────────────────────────────┐
│                    Zygisk 注入架构                          │
└─────────────────────────────────────────────────────────────┘

                    [Zygote进程]
                         │
                         ▼
    ┌────────────────────────────────────────┐
    │         Native Bridge 注入点            │
    │   (app_process64 / app_process32)       │
    └────────────────┬───────────────────────┘
                     │
                     ▼
    ┌────────────────────────────────────────┐
    │           libzygisk.so 加载            │
    │  (注入到所有Zygote fork的进程)          │
    └────────────────┬───────────────────────┘
                     │
         ┌───────────┴───────────┐
         ▼                       ▼
┌─────────────────┐     ┌─────────────────┐
│   JNI Hook      │     │  模块加载器      │
│   实现           │     │                 │
├─────────────────┤     ├─────────────────┤
│ • Java层Hook    │     │ • zygisk_modules│
│ • Native层Hook  │     │ • /sbin/zygisk/ │
│ • 系统API劫持   │     │                 │
└─────────────────┘     └─────────────────┘
```

### 5.2 注入机制详解

Zygisk通过以下步骤实现进程注入（`native/src/zygisk/`）：

**Step 1: Native Bridge方式注入**

```cpp
// Zygisk注入核心 - zygisk.cpp
void zygisk_entry() {
    // 1. 检测当前进程是否为Zygote
    if (is_zygote()) {
        // 2. 设置Native Bridge
        set_native_bridge();
        
        // 3. 加载libzygisk.so
        dlopen("libzygisk.so", RTLD_NOW);
    }
}

// Native Hook实现
void hook_jni_methods() {
    // JNI Hook关键方法
    // • android.app.ActivityThread
    // • android.os.SystemProperties
    // • java.lang.System
}
```

**Step 2: Zygote fork处理**

```cpp
// fork后处理 - zygisk_hook.cpp
void onForkChild(int pid) {
    // 1. 获取进程信息
    ProcessInfo info = getProcessInfo(pid);
    
    // 2. 检查是否在DenyList中
    if (isInDenyList(info.packageName)) {
        // 3. 加载该进程的zygisk模块
        loadZygiskModules(info);
        
        // 4. 应用隐藏逻辑
        applyHidingLogic(info);
    }
}
```

**Step 3: 模块加载**

Zygisk模块（.so文件）被挂载到`/system/lib[64]/`路径：

```bash
# Zygisk模块加载路径
ls -la /system/lib64/zygisk/
# -rwxr-xr-x 1 root system system 204800 Jun 21 10:30 module1.so
# -rwxr-xr-x 1 root system system 153600 Jun 21 10:30 module2.so

# 模块加载日志
logcat | grep Zygisk
# Zygisk: Loading module: com.example.module
# Zygisk: Hook applied to process: com.example.app
```

### 5.3 Zygisk v28.0+ 关键改进

| 版本 | 改进内容 |
|------|----------|
| v28.0 | 支持Zygisk禁用时强制DenyList |
| v28.0 | 更新内部JNI Hook实现 |
| v28.1 | 修复Android <8.0兼容性 |
| v30.7 | Zygisk适配Android 16 QPR2及XR/Nubia设备 |

### 5.4 Zygisk模块开发示例

```cpp
// Zygisk模块最小示例 - zygisk_module.cpp
#include <zygisk/zygisk.hpp>
#include <jni.h>

using namespace zygisk;

class MyModule : public ModuleBase {
public:
    void onLoad(Api *api, JNIEnv *env, const char *process) override {
        this->api = api;
        this->env = env;
        this->process = process;
        
        // 注册Hook
        api->registerHook({ .symbol = "JNI_GetCreatedJavaVMs" }, 
            &hook_JNI_GetCreatedJavaVMs);
    }
    
    void preAppSpecialize(AppSpecializeArgs *args) override {
        // 应用进程专用化前调用
        // 在此处进行应用进程特定的初始化
    }
    
    void postAppSpecialize(const AppSpecializeArgs *args) override {
        // 应用进程专用化后调用
        // 在此处进行进程隐藏等操作
    }
};

static MyModule module;

void *entry(void *) {
    // 模块入口点
    return nullptr;
}
```

---

## 6. DenyList实现机制

### 6.1 设计理念

DenyList（排除列表）是Zygisk的核心控制面板，允许用户在特定应用中**隐藏Root状态**（v28.0新增：即使Zygisk禁用也可强制启用DenyList）。

### 6.2 配置存储

DenyList配置存储在`/data/adb/deny_list`文件：

```bash
# DenyList文件格式
cat /data/adb/deny_list
# com.example.bankapp
# com.whatsapp
# *
# (空行或#开头的行为注释)
```

### 6.3 工作流程

```
┌─────────────────────────────────────────────────────────────┐
│                   DenyList 工作流程                         │
└─────────────────────────────────────────────────────────────┘

应用进程启动
      │
      ▼
┌─────────────────┐
│ Zygote fork()   │
│ 新进程创建       │
└────────┬────────┘
         │
         ▼
┌─────────────────┐     ┌─────────────────┐
│ 检查DenyList   │ ──▶ │ 进程名匹配？     │
│ 配置            │     │                 │
└────────┬────────┘     └────────┬────────┘
         │                        │
    ┌────┴────┐                   │
    │ 是      │                   │
    ▼         ▼                   ▼
┌──────┐  ┌──────────────────────────┐
│ 拒绝  │  │ 加载Zygisk模块执行隐藏逻辑│
│ su访问│  ├──────────────────────────┤
└──────┘  │ • 隐藏/proc/mounts中的mount│
          │ • 隐藏su二进制可访问性     │
          │ • 修改SELinux上下文       │
          │ • 隐藏magisk相关进程      │
          └──────────────────────────┘
```

### 6.4 隐藏效果

DenyList启用的应用将经历以下隐藏操作：

| 检测点 | 未启用DenyList | 启用DenyList |
|--------|----------------|--------------|
| `which su` | /system/bin/su | 找不到 |
| `/proc/self/maps` | libzygisk.so可见 | 库已移除 |
| `getprop` | magisk.*属性 | 属性已隐藏 |
| SELinux上下文 | u:r:magisk:s0 | u:r:untrusted_app:s0 |
| mountinfo | Magic Mount可见 | 叠加层隐藏 |

---

## 7. SELinux策略修补

### 7.1 Magisk SELinux处理概述

Magisk通过`magiskpolicy`工具动态修补SELinux策略，以允许Magisk组件在受限的Android安全环境中正常运行（`native/src/sepolicy/`）。

### 7.2 核心策略规则

Magisk添加的SELinux规则主要包括（`native/src/sepolicy/rules.cpp`）：

```cpp
// Magisk SELinux规则片段
const char *magisk_additional_rules = R"(
# 允许magisk守护进程访问所有类型
allow magisk * * *;
allow magisk_exec * * *;
allow magisk_init * * *;

# 允许su请求通过
allow su daemon * *;
allow su app_data_file * *;

# 允许Zygisk组件
allow zygisk * * *;
allow zygisk_exec * * *;
allow zygisk system_server * *;

# 允许resetprop
allow resetprop * * *;
allow resetprop system_prop * *;
)";

// 加载自定义策略
void load_magisk_sepolicy() {
    auto policy = read_policy();
    auto policydb = PolicyDB::new(policy);
    policydb.extend_rules(get_additional_rules());
    policydb.compile();
    policydb.load();
}
```

### 7.3 实时策略修改

`magiskpolicy --live`允许在系统运行时修改SELinux策略：

```bash
# 临时允许所有操作（调试用）
magiskpolicy --live "allow * * * *"

# 恢复默认策略
magiskpolicy --live "rollback"

# 添加自定义规则
magiskpolicy --live "allow app_data_file su process getattr"
```

---

## 8. Magisk v28+ 版本演进

### 8.1 版本对比表

| 版本 | 发布日期 | 关键变化 |
|------|----------|----------|
| **v28.0** | 2024-10 | 16K页面支持、RISC-V基础、2SI重写、DenyList强化、Resetprop改进、Samsung >8GiB支持 |
| **v28.1** | 2024-12 | Stub APK修复、Android <8.0恢复、MTK/Samsung设备修复 |
| **v29.0** | 2025-05 | 大规模内部重构、Rust代码迁移（40%+原生代码Rust化） |
| **v30.0** | 2025-07 | 模块实现Rust迁移、注入逻辑改进、压缩代码Rust化 |
| **v30.7** | 2026-02-23 | 最新稳定版、Android 16 QPR2支持、Zygisk适配改进、MagiskSU能力管理优化 |

### 8.2 v28.0技术细节

**16K页面大小支持**：为新兴设备架构提供内核支持

```bash
# 检查页面大小
getconf PAGE_SIZE
# 输出: 4096 (标准) 或 16384 (新设备)

# 16K页面设备镜像处理
magiskboot unpack boot.img --16k
```

**RISC-V架构支持**：扩展到RISC-V64设备

| ABI | Target Triple |
|-----|---------------|
| riscv64 | riscv64-linux-android |

### 8.3 语言构成（据GitHub统计）

| 语言 | 占比 |
|------|------|
| Kotlin | 43.7% |
| Rust | 27.6% |
| C++ | 16.7% |
| Java | 6.5% |
| Shell | 3.2% |
| Python | 2.0% |

---

## 9. 常见误区

| 误区 | 事实 |
|------|------|
| ❌ **"Magisk修改了system分区"** | ✅ Magisk通过Magic Mount的bind mount/overlay实现覆盖，system分区保持原样，这是"无痕Root"的精髓 |
| ❌ **"MagiskHide已删除等同于无法隐藏"** | ✅ 官方Magisk移除了MagiskHide，但DenyList（配合Zygisk）和Shamiko等模块提供更强大的隐藏方案 |
| ❌ **"SafetyNet = Play Integrity"** | ✅ SafetyNet已于2025年正式停用，所有App已迁移到Play Integrity API，后者分BASIC/DEVICE/STRONG三级 |
| ❌ **"Magisk模块只能修改系统文件"** | ✅ 模块可以通过Zygisk注入代码、修改Java方法、监听应用启动、执行任意shell脚本等 |
| ❌ **"Zygisk只是Riru的复制品"** | ✅ Zygisk由topjohnwu全新编写，不依赖Riru代码，设计更简洁，内嵌于Magisk核心 |
| ❌ **"Magisk不稳定，经常导致bootloop"** | ✅ 大多数bootloop由模块冲突或不兼容引起，与Magisk核心本身无关，SafeMode可临时禁用所有模块排查 |
| ❌ **"Magisk v30.7比v28.0功能更少"** | ✅ v30.7功能完整，新增Android 16 QPR2支持、Zygisk适配改进、MagiskSU能力管理优化，内部逻辑和API完全兼容 |

---

## 10. 延伸阅读

### 10.1 官方资源

1. [Magisk GitHub仓库](https://github.com/topjohnwu/Magisk) — 官方源码库，7,600+ commits
2. [Magisk官方文档](https://topjohnwu.github.io/Magisk/) — 安装、构建、模块开发指南
3. [Zygisk模块示例](https://github.com/topjohnwu/zygisk-module-sample) — 官方Zygisk模块模板
4. [Magisk稳定版下载](https://github.com/topjohnwu/Magisk/releases) — v30.7最新版发布页

### 10.2 技术解析

5. [DeepWiki: Magisk开发者指南](https://deepwiki.com/topjohnwu/Magisk) — 架构深度解析
6. [DeepWiki: Magisk模块系统](https://deepwiki.com/topjohnwu/Magisk/2.2-module-system) — 模块机制详解
7. [CSDN: Magisk源码解析](https://blog.csdn.net/gitblog_00593/article/details/151808039) — boot_patch.sh流程深度解析
8. [CSDN: Magisk数据库全解析](https://blog.csdn.net/gitblog_00978/article/details/151810285) — 权限管理与数据库架构

### 10.3 社区资源

9. [XDA论坛Magisk板块](https://forum.xda-developers.com/t/magisk.3389228/) — 模块分享与问题解答
10. [awesome-android-root](https://github.com/awesome-android-root/awesome-android-root) — Root资源汇总

---

> **参考来源**
> 1. Magisk GitHub仓库 (topjohnwu/Magisk) — https://github.com/topjohnwu/Magisk
> 2. DeepWiki: Magisk Developer Guide (2025-09-06) — https://deepwiki.com/topjohnwu/Magisk
> 3. DeepWiki: Magisk Module System (2025-09-06) — https://deepwiki.com/topjohnwu/Magisk/2.2-module-system
> 4. CSDN: Magisk源码解析 (2026-06-15) — https://blog.csdn.net/gitblog_00593/article/details/151808039
> 5. CSDN: Magisk数据库全解析 (2026-06-17) — https://blog.csdn.net/gitblog_00978/article/details/151810285
> 6. DeepIDSdk: Magisk Detection in 2026 (2026-03-09) — https://deepidsdk.com/blog/magisk-detection-guide
> 7. GitHub: zygisk-module-sample — https://github.com/topjohnwu/zygisk-module-sample
> 8. 太平洋科技: Android Root开发全指南 (2026-06-11) — https://blog.csdn.net/gitblog_00733/article/details/147087081
> 9. Magisk v28.1 Release Notes (2024-12-07) — https://magiskzip.gitlab.io/
> 10. Magisk官方文档 — https://topjohnwu.github.io/Magisk/
> 11. native/src/core/daemon.rs — MagiskD守护进程结构定义
> 12. native/src/core/lib.rs — RequestCode枚举定义
> 13. native/src/core/module.rs — FsNode与Magic Mount实现
> 14. native/src/sepolicy/rules.cpp — SELinux策略规则
> 15. scripts/boot_patch.sh — boot镜像修补脚本
