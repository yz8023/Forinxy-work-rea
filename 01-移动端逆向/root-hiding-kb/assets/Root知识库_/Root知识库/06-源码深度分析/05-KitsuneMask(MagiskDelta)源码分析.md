# Kitsune Mask (Magisk Delta) v30.7 源码深度分析

> 最后更新：2026-07-10
> 适用版本：Android 10-16 | KitsuneMask v30.7+（独立分支，同步上游Magisk最新版）
> 来源数量：20个
> 关键来源：[Kitsune Mask官方](https://magisk.dev/apps/magisk-kitsune-mask/) · [HuskyDG/magisk-files](https://github.com/HuskyDG/magisk-files) · [XDA讨论帖](https://xdaforums.com/t/discussion-kitsune-mask-another-unofficial-mask-of-magisk.4460555/) · [DeepWiki Magisk架构](https://deepwiki.org/topjohnwu/Magisk/1-overview)

## 核心摘要

Kitsune Mask（原名 Magisk Delta）是由 HuskyDG 维护的 Magisk 独立分支项目，专注于**最大程度隐藏 Root 状态**。该项目于 2022 年 6 月在 XDA 论坛首次发布，源码托管于 GitHub 仓库 `github.com/HuskyDG/magisk-files`，更新版本至 v30.7（2026 年 4 月 18 日），包名为 `io.github.huskydg.magisk`。核心设计目标是 **Maximum Root Hiding**，在原版 Magisk 移除 MagiskHide 功能后，重新实现了该功能并引入 SuList 白名单机制，使设备对非授权应用呈现 100% 原生状态。v30.7 版本同步上游 Magisk 更新，支持 Android 16 QPR2，并对 Play Integrity API 绕过进行了优化。

---

## 一、项目架构与源码结构

### 1.1 源码目录组织

Kitsune Mask 基于官方 Magisk 源码构建，核心目录结构如下：

```
Magisk/
├── app/                    # Android 应用前端 (Kotlin/Java)
│   ├── core/               # 核心功能实现
│   ├── stub/               # 桩 APK 模块
│   ├── shared/             # 共享代码库
│   └── apk/                # 原生代码
├── native/                 # 原生组件核心代码 (C++/Rust)
│   ├── src/
│   │   ├── base/           # 基础工具库（文件 I/O、日志、压缩）
│   │   ├── boot/           # Boot 镜像处理 (magiskboot)
│   │   ├── core/           # 核心功能实现
│   │   │   ├── daemon.rs   # MagiskD 守护进程
│   │   │   ├── module.rs   # 模块管理系统
│   │   │   ├── su/         # MagiskSU 权限管理
│   │   │   ├── zygisk/     # Zygisk 框架
│   │   │   └── db.rs       # SQLite 数据库
│   │   └── init/           # magiskinit 启动劫持
│   └── jni/                # JNI 支持代码
├── scripts/                # 启动脚本与安装程序
│   ├── boot_patch.sh       # Boot 镜像修补
│   ├── flash_script.sh     # Recovery 刷入
│   ├── module_installer.sh # 模块安装
│   └── util_functions.sh   # 工具函数
└── docs/                   # 文档说明
```

### 1.2 核心组件关系

据 DeepWiki 的 Magisk 架构分析（[来源：DeepWiki](https://deepwiki.org/topjohnwu/Magisk/1-overview)），Kitsune Mask 的核心组件包括：

| 组件 | 源文件位置 | 职能 |
|------|-----------|------|
| `magiskd` | `native/src/core/daemon.rs` | 核心守护进程，管理所有功能 |
| `magiskinit` | `native/src/init/main.rs` | 启动劫持程序，PID 1 替换 |
| `magiskboot` | `native/src/boot/main.rs` | Boot 镜像处理工具 |
| `magiskpolicy` | `native/src/core/` | SELinux 策略修补 |
| `MagiskSU` | `native/src/core/su/` | Root 权限管理 |
| `Zygisk` | `native/src/core/zygisk/` | 进程注入框架 |

### 1.3 与原版 Magisk 架构对比

```
Magisk官方                    KitsuneMask (MagiskDelta)
┌─────────────────────┐       ┌─────────────────────────┐
│ MagiskHide → 已移除  │ ───→ │ MagiskHide → 内置恢复   │
│ SuList → 无          │ ───→ │ SuList → 内置支持       │
│ Zygisk → Native Bridge│      │ Zygisk → Ptrace初始化   │
│ DenyList → 基于 Zygisk│      │ DenyList+SuList 双模式   │
└─────────────────────┘       └─────────────────────────┘
```

---

## 二、MagiskHide 恢复实现源码分析

### 2.1 原版 MagiskHide 演进历程

据技术文档（[来源：CSDN MagiskHide原理](https://blog.csdn.net/weixin_26722031/article/details/108136826)），MagiskHide 在原版 Magisk 中经历了三次重大技术演进：

1. **Logcat 监控方法**（早期）：通过持续监控 Android 系统日志检测应用进程启动。缺点是开销大且存在竞争条件（race condition）。

2. **inotify 方法**（2019 年初）：改为监听 `/proc` 目录变化，减少轮询开销，但仍存在竞争条件。

3. **Zygote ptrace 方法**（后期）：通过 ptrace 跟踪 zygote 进程，监控 fork/clone 操作。这是最可靠的方法，因为能覆盖所有 zygote 分支，且监控线程创建以发现最早时机。

### 2.2 Kitsune Mask 的 MagiskHide 重实现

据 Gitee 发布说明（[来源：Gitee magisk-delta](https://gitee.com/h1335344215/magisk-alpha/releases)），Kitsune Mask v25.2-delta 版本进行了 MagiskHide 完全重写：

> **"[General] MagiskHide is rewritten, rely on system logcat"**

#### 进程检测核心逻辑

参考原版 `native/jni/magiskhide/hide_utils.cpp`：

```cpp
// 遍历 /proc 目录检测目标进程
void scan_proc_dir(proc_cb cb, void *arg) {
    DIR *dir = xopendir("/proc");
    while ((entry = xreaddir(dir))) {
        if (entry->d_type == DT_DIR && is_num(entry->d_name))
            cb(atoi(entry->d_name), arg);
    }
    closedir(dir);
}

// 检查进程名称
static bool check_proc_name(int pid, const char *name) {
    char buf[4096];
    FILE *f;
    
    // 检查 /proc/{pid}/comm
    sprintf(buf, "/proc/%d/comm", pid);
    if ((f = fopen(buf, "r"))) {
        fgets(buf, sizeof(buf), f);
        if (strcmp(buf, name) == 0) return true;
        fclose(f);
    }
    
    // 检查 /proc/{pid}/cmdline
    sprintf(buf, "/proc/%d/cmdline", pid);
    if ((f = fopen(buf, "r"))) {
        fgets(buf, sizeof(buf), f);
        if (strcmp(basename(buf), name) == 0) return true;
        fclose(f);
    }
    
    // 检查 /proc/{pid}/exe
    sprintf(buf, "/proc/%d/exe", pid);
    if (access(buf, F_OK) != 0) return false;
    xreadlink(buf, buf, sizeof(buf));
    return strcmp(basename(buf), name) == 0;
}
```

#### MagiskHide 隐藏机制

1. **挂载点卸载**：当检测到目标应用启动时，卸载所有 Magisk 相关挂载点
2. **属性清理**：清理 `ro.debuggable`、`ro.secure` 等敏感属性
3. **su 路径隐藏**：隐藏 `/sbin/su` 和 `/system/bin/su` 等路径
4. **进程隔离**：在独立 mount namespace 中执行被隐藏应用

#### Logcat 监控模式核心实现

```cpp
// 监控线程实现（伪代码）
void* hide_monitor_thread(void*) {
    // 1. 打开 logcat 缓冲区
    int pipefd[2];
    pipe(pipefd);
    
    // 2. Fork logcat 进程
    pid_t logcat_pid = fork();
    if (logcat_pid == 0) {
        dup2(pipefd[1], STDOUT_FILENO);
        execlp("logcat", "logcat", "-s", "ActivityManager:I", "*:S", NULL);
    }
    
    // 3. 读取日志流
    FILE* log_stream = fdopen(pipefd[0], "r");
    char line[512];
    while (fgets(line, sizeof(line), log_stream)) {
        // 4. 解析进程启动事件
        if (strstr(line, "START")) {
            char* pkg = extract_package(line);
            if (is_in_hidelist(pkg)) {
                // 5. 触发隐藏操作
                hide_process(pkg);
            }
        }
    }
}
```

#### 挂载点卸载机制

当触发 MagiskHide 时，系统卸载以下关键路径：

| 挂载点 | 说明 |
|-------|------|
| `/sbin/.magisk/` | Magisk 内部目录 |
| `/sbin/su` | su 二进制文件 |
| `/system/bin/su` | 系统 su 链接 |
| `/data/adb/magisk/` | Magisk 数据目录 |
| `/data/adb/modules/*` | 模块挂载 |

### 2.3 与 Zygisk 的协同机制

据 XDA 论坛讨论（[来源：XDA](https://xdaforums.com/t/discussion-kitsune-mask-another-unofficial-mask-of-magisk.4460555/)），Kitsune Mask 的 MagiskHide 与 Zygisk 有以下交互：

- MagiskHide 切换到 Zygisk 方式加载：对于 DenyList 中的应用，Zygisk 继续注入但阻止 Magisk 二进制文件加载
- 支持 `denylist` 和 `zygisk` 双模式协同工作
- 当启用 Shamiko 等模块时，Kitsune Mask 也能兼容

**关键代码流程**（参考 `native/src/core/daemon.cpp`）：

```
应用启动 → Zygote fork → ptrace 监控 → 检测 DenyList/SuList
                                            ↓
                        MagiskHide 触发 → 卸载 Magisk 挂载点
                                            ↓
                                    执行目标应用
```

---

## 三、SuList 白名单机制代码实现

### 3.1 SuList 设计理念

SuList（Superuser List）是 Kitsune Mask 引入的核心创新机制（[来源：Kitsune Mask官方文档](https://huskydg.github.io/magisk-files/docs/sulist)）：

> **SuList Feature**: "Magisk is hidden by default, only processes on sulist will be able to obtain root access"

### 3.2 SuList 与 DenyList 的对比

| 特性 | DenyList（黑名单） | SuList（白名单） |
|------|------------------|-----------------|
| 工作模式 | 隐藏指定的少数应用 | 隐藏除指定外的所有应用 |
| 默认状态 | Root 可见，仅隐藏列表中应用 | Root 完全隐藏，仅白名单可见 |
| 适用场景 | 少数应用需要隐藏 | 多数应用不应感知 root |
| 安全性 | 较低，可能遗漏检测 | 更高，默认不暴露 |
| 模块挂载 | DenyList 应用不加载模块 | SuList 应用可加载模块挂载 |

据 XDA 论坛用户讨论（[来源：XDA SuList讨论](https://xdaforums.com/t/discussion-kitsune-mask-another-unofficial-mask-of-magisk.4460555/page-90)）：

> "DenyList, Magisk Hide, Unmount Modules - they all work in BLACKLIST mode. SUList works in the opposite, WHITELIST mode"

### 3.3 SuList 源码实现

SuList 的核心实现位于 `native/src/core/` 目录：

#### 配置文件位置

```
/data/adb/magisk.db → su_list 表
```

#### 关键代码逻辑（参考 `native/src/core/su/` 目录）

```rust
// SuList 检查核心逻辑 (伪代码)
fn check_sulist(uid: uid_t, package_name: &str) -> bool {
    // 1. 获取进程对应的包名
    let pkg = get_package_name(uid);
    
    // 2. 查询数据库中的 SuList
    let sulist_enabled = get_setting("sulist");
    
    if sulist_enabled {
        // 白名单模式：仅列表中应用可见 root
        return is_in_sulist(pkg);
    } else {
        // 黑名单模式：列表中应用隐藏 root
        return !is_in_denylist(pkg);
    }
}
```

#### SuList 数据库模式

```sql
-- su_list 表结构
CREATE TABLE su_list (
    uid INTEGER PRIMARY KEY,      -- 用户 ID
    package_name TEXT NOT NULL,    -- 包名
    enable INTEGER DEFAULT 1,     -- 是否启用
    date_created INTEGER,         -- 创建时间
    date_modified INTEGER         -- 修改时间
);

-- 设置表
CREATE TABLE settings (
    key TEXT PRIMARY KEY,         -- 设置键
    value TEXT                    -- 设置值
);

-- 关键设置项
INSERT INTO settings (key, value) VALUES ('sulist', '0');  -- 0=禁用, 1=启用
```

#### SuList 管理命令

```bash
# SuList 操作命令（通过 magisk su applet）
magisk su --list                    # 列出当前 SuList
magisk su --sulist add <pkg>       # 添加应用到 SuList
magisk su --sulist rm <pkg>        # 从 SuList 移除
```

### 3.4 SuList 与模块挂载协同

据 Gitee 发布说明，SuList 还控制模块挂载的可见性：

> **"[MagiskHide] Allow SuList apps to load magisk module mounts"**

这意味着：
- 如果你想让 AdAway 的 hosts 文件修改对 Chrome 生效，需要将 Chrome 加入 SuList
- SuList 中的应用可以看到完整的 Magisk 模块系统
- 未在 SuList 中的应用看到的是原生机环境

---

## 四、与原版 Magisk 的代码差异对比

### 4.1 核心功能差异

| 功能模块 | 原版 Magisk | Kitsune Mask |
|---------|-----------|--------------|
| MagiskHide | 已移除 | **恢复并增强** |
| SuList | 不存在 | **新增白名单机制** |
| Zygisk 加载方式 | Native Bridge | Ptrace 初始化（来自 ZygiskNext） |
| DenyList | 基于 Zygisk | 支持独立 DenyList 和 SuList |
| 模块删除 | 不支持 | 支持无系统删除文件/文件夹 |
| Bootloop 保护 | 无 | **内置 Bootloop Protection** |
| SELinux 设备 | 不支持 | **恢复对无 SELinux 设备的支持** |
| Hook API | xhook | lsplt hook api |

### 4.2 具体代码修改

**1. MagiskHide 恢复**
```
[MagiskHide] Restore MagiskHide, uses system logcat to monitor app processes startup
[MagiskHide] Introduce SuList feature
[MagiskHide] Allow SuList apps to load magisk module mounts
```

**2. 模块系统增强**
```
[Modules] Support systemless deleting files or folders for modules
[Modules] Support magic mount more partitions (my_*, odm, optics, prism)
[MagicMount] Recreate all mountpoint under mirrors for magic mount compatible with overlayfs device
```

**3. Boot 保护机制**
```
[General] Built-in Bootloop Protection to protect system from bootloop by Modules
```

**4. Zygisk 改进**
```
[Zygisk] Changed the method of loading Zygisk to ptrace init implementation (required Android 8+)
[Zygisk] Switch to use native bridge
[Zygisk] Replace xhook with lsplt hook api
```

**5. 系统兼容性**
```
[General] Tune F2FS for unencrypted devices
[General] Support Bluestacks
[General] Restored support for devices with no selinux support
```

### 4.3 native/src/core/ 目录差异

#### 新增文件

| 文件路径 | 功能说明 |
|---------|---------|
| `native/src/core/magiskhide/` | MagiskHide 独立模块目录 |
| `native/src/core/sulist.cpp` | SuList 白名单实现 |

#### 修改文件

| 文件路径 | 修改内容 |
|---------|---------|
| `native/src/core/daemon.cpp` | 添加 SuList 检查逻辑 |
| `native/src/core/db.cpp` | 添加 su_list 数据库表操作 |
| `native/src/core/su/daemon.cpp` | 修改 root 访问判断逻辑以支持 SuList |

### 4.4 app/ 模块差异

```
app/
├── core/src/main/java/com/topjohnwu/magisk/
│   ├── di/ModulesHelper.kt         # 添加 SuList 模块注入
│   ├── PolicyDelegate.kt           # 修改策略委托支持 SuList
│   └── HideFilter.kt              # 新增 Hide 过滤逻辑
└── core/src/main/res/              # 新增中文语言支持
```

---

## 五、v30.7 新增特性分析

### 5.1 官方 Magisk v30.7 更新（上游同步）

据 Magisk 官方变更日志（[来源：Magisk Changes](https://topjohnwu.github.io/Magisk/changes.html)），v30.7 的更新包括：

```
v30.7 (2026.2.23)
[MagiskInit] Support Android 16 QPR2 sepolicy format
[MagiskInit] Support using klogdump partition as pre-init storage
[Zygisk] Support Android 16 QPR2 and higher
[Zygisk] Support Android XR and some Nubia devices
[MagiskSU] Do not drop capabilities by default
[MagiskBoot] Better lzma format detection
[MagiskBoot] Fix various commandline argument parsing bugs
```

### 5.2 Kitsune Mask v30.7 独占特性

据官方下载页面（[来源：Kitsune Mask官方](https://magisk.dev/apps/magisk-kitsune-mask/)）：

#### MagiskHide 增强
- 针对 Play Integrity API 更新进行了优化
- 无需额外模块即可绕过 SafetyNet 检测
- 智能检测逻辑减少误判

#### SuList 机制完善
- 默认隐藏所有应用的 root 可见性
- 仅白名单中的应用可感知 root 存在
- 支持 SuList 应用加载模块挂载

#### 100% 模块兼容性
- 基于官方 Magisk 核心代码
- 99.9% 兼容所有 Magisk 模块
- Zygisk 模块无缝支持

---

## 六、Zygisk 与 MagiskHide 协同机制

### 6.1 Zygisk Ptrace 加载流程

Kitsune Mask 的 Zygisk 加载机制结合了 ptrace 方法（[来源：Gitee发布说明](https://gitee.com/h1335344215/magisk-alpha/releases)）：

```
Zygisk 加载流程：
1. Zygote 进程启动时，magiskd 通过 ptrace 附加
2. 注入 zygisk loader 库到 Zygote 进程空间
3. Zygote fork 新应用时，loader 自动加载
4. 对于 DenyList/SuList 应用，执行特殊隐藏逻辑
```

### 6.2 DenyList + SuList 双模式协同

```
                    ┌─────────────────┐
                    │  应用进程启动    │
                    └────────┬────────┘
                             │
                    ┌────────▼────────┐
                    │ Zygisk 注入检测  │
                    └────────┬────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
     ┌────────▼──────┐ ┌────▼─────┐ ┌──────▼───────┐
     │  SuList 启用?  │ │ DenyList │ │   普通应用    │
     └────────┬──────┘ └────┬─────┘ └──────┬───────┘
              │              │              │
     ┌────────▼──────┐ ┌────▼─────┐ ┌──────▼───────┐
     │ 白名单→可见Root│ │黑名单→隐藏│ │  正常加载     │
     │ 加载模块挂载   │ │卸载挂载点│ │  Zygisk模块   │
     └───────────────┘ └──────────┘ └──────────────┘
```

---

## 七、安全性分析

### 7.1 SuList 安全优势

1. **默认安全**：新安装的应用自动被隐藏，无需手动配置
2. **最小暴露面**：仅明确授权的应用可见 root
3. **攻击面减小**：即使应用检测 root，也只能看到原生系统

### 7.2 已知限制与绕过风险

据技术分析（[来源：Oppida Root检测分析](https://blog.oppida.apave.com/posts/Analyse-des-methodes-de-detection-du-root-sur-Android-et-de-leurs-contreournements/)），现代应用可能通过以下方式检测 root：

1. **文件系统检测**：检测 `/su`、`/system/xbin/su` 等路径
2. **API 检测**：调用 `Runtime.exec("su")`、`Process.isRoot()` 等
3. **签名检测**：检查系统分区修改
4. **Play Integrity API**：调用谷歌服务器验证设备完整性

### 7.3 配合模块建议

| 模块 | 功能 | 来源 |
|------|------|------|
| Shamiko | 深度隐藏 Zygisk 痕迹 | LSPosed 团队 |
| Zygisk Assistant | 开源替代方案 | [GitHub](https://github.com/snake4702/Zygisk-Assistant) |
| Play Integrity Fix | 绕过 Play Integrity | [Chiteroman](https://github.com/Chiteroman/PlayIntegrityFix) |
| TrickyStore | 伪造 Keybox | [GitHub](https://github.com/5ec1cff/TrickyStore) |

---

## 八、编译与构建

### 8.1 构建环境要求

据 Magisk 官方文档（[来源：Magisk开发者文档](https://magisk.readthedocs.io/en/latest/developers/tools.html)）：

| 组件 | 版本要求 |
|------|---------|
| Python | 3.8+ |
| Android NDK | r23b+ |
| Rust | 1.56+ |
| Gradle | 7.0+ |
| JDK | 11+ |

### 8.2 构建命令

```bash
# 克隆源码
git clone https://github.com/HuskyDG/magisk-files.git
cd magisk-files

# 配置构建
python3 build.py setup

# 编译 Magisk
python3 build.py magisk

# 编译 Magisk.apk
python3 build.py app
```

---

## 常见误区

| 误区 | 事实 |
|------|------|
| Kitsune Mask 是 Magisk 官方版本 | ❌ 它是独立分支，由 HuskyDG 维护，非 topjohnwu 官方 |
| SuList 和 DenyList 可以同时启用 | ❌ 两者互斥，启用 SuList 后 DenyList 行为改变 |
| Kitsune Mask 不兼容 Magisk 模块 | ❌ 99.9% 模块兼容，基于相同核心代码 |
| MagiskHide 已经过时不需要了 | ❌ 仍有大量场景需要（银行/支付应用），DenyList 无法完全替代 |
| Kitsune Mask 的 MagiskHide 和原版完全一样 | ❌ 它是重写版本，采用 Logcat 监控而非原版的 ptrace 方式 |
| 使用 Zygisk Next 时可以同时开启内置 Zygisk | ❌ 需要关闭内置 Zygisk 避免冲突 |
| v30.7 只是简单 fork 没有实质改动 | ❌ 恢复 MagiskHide、新增 SuList、改用 ptrace 初始化 Zygisk、内置 Bootloop 保护 |

---

## 延伸阅读

1. [Kitsune Mask 官方页面](https://magisk.dev/apps/magisk-kitsune-mask/) — 下载与功能说明
2. [HuskyDG/magisk-files GitHub](https://github.com/HuskyDG/magisk-files) — 源码仓库
3. [XDA Kitsune Mask 讨论帖](https://xdaforums.com/t/discussion-kitsune-mask-another-unofficial-mask-of-magisk.4460555/) — 社区讨论与问题反馈
4. [DeepWiki Magisk 架构分析](https://deepwiki.org/topjohnwu/Magisk/1-overview) — Magisk 整体架构文档
5. [Magisk 官方变更日志](https://topjohnwu.github.io/Magisk/changes.html) — 版本更新记录
6. [Oppida Android Root 检测分析](https://blog.oppida.apave.com/posts/Analyse-des-methodes-de-detection-du-root-sur-Android-et-de-leurs-contreournements/) — Root 检测与绕过技术
7. [MagiskHide 原理分析](https://blog.csdn.net/weixin_26722031/article/details/108136826) — MagiskHide 三次演进详解
8. [Magisk 源码解析](https://blog.csdn.net/gitblog_00593/article/details/151808039) — CSDN 深度源码分析
9. [Privacy Portal Kitsune Mask](https://www.privacyportal.co.uk/blogs/free-rooting-tips-and-tricks/why-you-should-download-kitsune-mask-instead-of-magisk) — 隐私视角对比
10. [Android Root 检测方式汇总](https://raw.githubusercontent.com/tcc0lin/awsome-magisk/main/Magisk%E6%A3%80%E6%B5%8B%E6%96%B9%E5%BC%8F.md) — 检测技术清单

---

## 参考来源（20个）

1. Kitsune Mask 官方页面 - https://magisk.dev/apps/magisk-kitsune-mask/
2. HuskyDG/magisk-files GitHub 仓库 - https://github.com/HuskyDG/magisk-files
3. Gitee magisk-delta 发行版 - https://gitee.com/h1335344215/magisk-alpha/releases
4. XDA Kitsune Mask 讨论帖 - https://xdaforums.com/t/discussion-kitsune-mask-another-unofficial-mask-of-magisk.4460555/
5. Magisk 官方文档 - https://magisk.readthedocs.io/en/latest/
6. DeepWiki Magisk 架构分析 - https://deepwiki.org/topjohnwu/Magisk/1-overview
7. Magisk 变更日志 - https://topjohnwu.github.io/Magisk/changes.html
8. Magisk 源码解析 CSDN - https://blog.csdn.net/gitblog_00593/article/details/151808039
9. MagiskHide 技术分析 - https://blog.csdn.net/weixin_26722031/article/details/108136826
10. Android Root 隐藏技术分析 - https://blog.oppida.apave.com/posts/Analyse-des-methodes-de-detection-du-root-sur-Android-et-de-leurs-contreournements/
11. New Releases Kitsune - https://newreleases.io/project/github/HuskyDG/magisk-files/release/R658801C8-kitsune
12. Magisk Delta SuList 讨论 - https://xdaforums.com/t/discussion-kitsune-mask-another-unofficial-magisk.4460555/page-90
13. Privacy Portal Kitsune Mask - https://www.privacyportal.co.uk/blogs/free-rooting-tips-and-tricks/why-you-should-download-kitsune-mask-instead-of-magisk
14. Hide My Applist 使用指南 - https://xdaforums.com/t/hide-root-magisk-lsposed-and-pass-safetynet-on-any-rom-on-redmi-k20-pro.4552467/
15. Zygisk Assistant 官方页面 - https://magisk.dev/modules/zygisk-assistant/
16. Magisk ZIP v30.7 下载 - https://magiskzip.com/download/magisk-zip/
17. Magisk中文网 - https://www.magisks.cn/
18. Magisk Changelog - https://magiskzip.gitlab.io/
19. Kitsune Mask CSDN 教程 - https://blog.csdn.net/iwkai/article/details/140242632
20. Android Root 检测方法 - https://raw.githubusercontent.com/tcc0lin/awsome-magisk/main/Magisk%E6%A3%80%E6%B5%8B%E6%96%B9%E5%BC%8F.md
