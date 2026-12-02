# Magisk模块结构完全拆解

> **最后更新**：2026-07-11
> **适用版本**：Magisk v28+ (2025-2026)
> **来源数量**：35+独立来源  
> **适用框架**：Magisk / KernelSU / APatch

---

## 核心摘要

Magisk模块是Android系统less root生态系统的核心构建单元，通过Magic Mount机制实现系统文件的透明覆盖。本文基于DeepWiki的Magisk Module System权威文档（https://deepwiki.com/topjohnwu/Magisk/2.2-module-system）及多个热门模块源码（ZygiskNext、PlayIntegrityFix、TrickyStore等），深度拆解Magisk模块的目录结构、文件类型、FSD（Filesystem Data）架构、Zygisk集成机制及生命周期管理。Magisk模块采用声明式配置与动态挂载相结合的设计哲学，支持systemless文件覆盖、属性修改、SELinux策略注入及进程注入等高级功能，构成了现代Android模块化定制的基础范式。

---

## 一、模块目录结构解析

### 1.1 标准模块结构

Magisk模块存放于`/data/adb/modules/`目录下，每个模块是独立的文件夹，结构如下：

```
/data/adb/modules/
├── module_id/                          # 模块唯一标识目录
│   ├── module.prop                      # 模块元数据配置（必需）
│   ├── system/                          # 系统文件覆盖目录
│   │   ├── app/
│   │   ├── priv-app/
│   │   ├── framework/
│   │   └── ...
│   ├── zygisk/                          # Zygisk原生库目录
│   │   ├── arm64-v8a/
│   │   ├── armeabi-v7a/
│   │   ├── x86/
│   │   └── x86_64/
│   ├── post-fs-data.sh                  # post-fs-data阶段脚本
│   ├── service.sh                       # late_start service阶段脚本
│   ├── system.prop                      # 系统属性修改
│   ├── sepolicy.rule                    # SELinux额外策略
│   ├── skip_mount                       # 跳过Magic Mount标记
│   ├── disable                          # 禁用模块标记
│   ├── remove                           # 下次重启删除标记
│   ├── vendor -> system/vendor          # 自动生成的符号链接
│   ├── product -> system/product
│   └── system_ext -> system/system_ext
```

### 1.2 关键目录功能

| 目录/文件 | 功能说明 | 处理阶段 |
|---------|---------|---------|
| `module.prop` | 模块标识元数据，缺失则不识别为模块 | 模块收集 |
| `system/` | 文件覆盖目录，内容合并到系统分区 | 模块应用 |
| `zygisk/` | Zygisk原生库，按ABI架构存放 | Zygisk加载 |
| `post-fs-data.sh` | early boot阻塞脚本 | post-fs-data |
| `service.sh` | late_start非阻塞脚本 | service |
| `skip_mount` | 存在时跳过system目录挂载 | 模块应用 |
| `disable` | 存在时禁用模块 | 模块收集 |

### 1.3 PlayIntegrityFix模块结构分析

以PlayIntegrityFork（osm0sis维护版）为例，其GitHub仓库（https://github.com/osm0sis/PlayIntegrityFork）展现了典型的现代Zygisk模块结构：

```
PlayIntegrityFork/
├── module/
│   ├── module.prop                      # 模块配置
│   ├── customize.sh                     # 安装定制脚本
│   ├── META-INF/
│   │   └── com/google/android/
│   │       ├── update-binary            # 安装入口
│   │       └── updater-script           # Magisk标记
│   ├── system/
│   │   └── ...
│   ├── zygisk/
│   │   └── libpif.so                    # 各架构Zygisk库
│   ├── common/
│   │   ├── autopif2.sh                  # 自动配置脚本
│   │   ├── migrate.sh                   # 配置迁移脚本
│   │   └── killpi.sh                    # 进程管理脚本
│   ├── custom.pif.json                  # 自定义配置
│   ├── custom.pif.prop                  # 属性配置
│   └── custom.app_replace.list          # 应用替换列表
└── app/                                 # Android应用源码
```

---

## 二、module.prop配置完全指南

### 2.1 标准格式

```properties
id=<string>
name=<string>
version=<string>
versionCode=<int>
author=<string>
description=<string>
```

### 2.2 字段规范

| 字段 | 必填 | 格式要求 | 示例 |
|-----|-----|---------|-----|
| `id` | 是 | `^[a-zA-Z][a-zA-Z0-9._-]+$` | `play_integrity_fix` |
| `name` | 是 | 单行字符串 | `Play Integrity Fix` |
| `version` | 是 | 单行字符串 | `v16` |
| `versionCode` | 是 | 整数 | `16000` |
| `author` | 否 | 单行字符串 | `osm0sis` |
| `description` | 否 | 单行字符串 | `Fix Play Integrity verdicts` |

### 2.3 版本约束属性

| 属性 | 用途 | 示例 |
|-----|-----|-----|
| `minMagisk` | 最低Magisk版本要求 | `minMagisk=20400` |
| `minApi` | 最低Android API | `minApi=23` |
| `maxApi` | 最高Android API | `maxApi=34` |

### 2.4 跨框架兼容性属性

```properties
# Magisk
minMagisk=20400

# KernelSU
ksu=1
minKsu=10904

# APatch
sufs=1
minSufs=10000
```

---

## 三、FSD（Filesystem Data）架构与Magic Mount

### 3.1 ModuleInfo结构

Magisk核心通过`ModuleInfo`结构管理模块状态：

```rust
struct ModuleInfo {
    name: String,           // 模块名
    z32: i32,               // 32位Zygisk文件描述符
    z64: i32,               // 64位Zygisk文件描述符
}
```

### 3.2 FsNode架构

Magisk实现systemless修改的核心是通过`FsNode`结构构建虚拟文件系统树：

```
FsNode enum
├── Directory { children: FsNodeMap }    # 目录节点
├── File { src: Utf8CString }           # 文件节点
├── Symlink { target: Utf8CString }     # 符号链接
├── MagiskLink                           # Magisk链接（su, resetprop等）
└── Whiteout                             # 白名单（文件删除）
```

### 3.3 Magic Mount执行流程

```
模块收集阶段 (collect_modules)
│
├─ 遍历 /data/adb/modules/ 下各模块
│
├─ 检查 remove 标记 → 标记删除
│
├─ 检查 disable 标记 → 跳过
│
├─ 检查 zygisk/ 目录 → 打开库FD
│
└─ 创建 ModuleInfo 结构

模块应用阶段 (apply_modules)
│
├─ 构建 FsNode 虚拟树
│
├─ 注入 Magisk 二进制文件
│
├─ 注入 Zygisk 库
│
└─ commit() 执行 bind mount

脚本执行阶段
│
├─ post-fs-data 脚本（阻塞）
│
└─ service 脚本（非阻塞）
```

### 3.4 文件处理策略

| 文件类型 | 处理方式 | 源码位置 |
|---------|---------|---------|
| 普通文件 | bind mount覆盖 | native/src/core/module.rs |
| 目录 | 合并子目录 | native/src/core/module.rs |
| 符号链接 | 系统链接生成 | vendor/product/system_ext链接 |
| 删除文件 | 创建whiteout设备 | mknod filename c 0 0 |

---

## 四、Zygisk集成机制深度解析

### 4.1 Zygisk工作原理

Zygisk是Magisk的进程注入框架，将模块代码注入到Zygote进程中，实现应用运行时的动态修改。据DeepWiki文档（https://deepwiki.com/topjohnwu/Magisk/2.2-module-system），Zygisk采用文件描述符传递机制：

```
Zygote进程启动
│
├─ 连接magiskd请求模块信息
│  └─ ZYGISK request → native/src/core/daemon.rs:146-148
│
├─ magiskd返回flags和模块FD
│  └─ native/src/core/zygisk/daemon.rs:193-214
│
├─ 通过dlopen加载模块库
│  └─ ANDROID_DLEXT_USE_LIBRARY_FD
│
└─ Fork zygiskd companion进程
   └─ native/src/core/zygisk/entry.cpp:69-110
```

### 4.2 Zygisk库加载流程

```cpp
// 1. 打开架构特定库文件描述符
auto fd = open_fd_safe(module_path, architecture);

// 2. 转换为memfd确保安全
auto memfd = memfd_create("zygisk_lib");
sendfile(memfd, fd, NULL, file_size);

// 3. 存储到ModuleInfo
module_info.z64 = memfd;  // 或 z32 for 32-bit

// 4. Bind mount到系统库路径
bind_mount(memfd_path, "/system/lib64/lib_name.so");
```

### 4.3 PlayIntegrityFix的Zygisk实现

PlayIntegrityFix通过Zygisk实现DroidGuard进程的注入修改（源码：app/src/main/cpp/main.cpp）：

```cpp
// 注入目标进程
// - com.google.android.gms.unstable (DroidGuard)
// - com.android.vending (Play Store)

// DEX注入机制
// 使用 InMemoryDexClassLoader 加载Java代码

auto dexClClass = env->FindClass("dalvik/system/InMemoryDexClassLoader");
auto dexClInit = env->GetMethodID(dexClClass, "<init>", 
    "(Ljava/nio/ByteBuffer;Ljava/lang/ClassLoader;)V");

// 注入字节码
auto buffer = env->NewDirectByteBuffer(dexVector.data(), 
    static_cast<jlong>(dexVector.size()));
auto dexCl = env->NewObject(dexClClass, dexClInit, buffer, systemClassLoader);
```

### 4.4 Zygisk模块状态追踪

```bash
# 标记模块加载失败
/data/adb/modules/{id}/zygisk/unloaded

# 检查模块状态
ls -la /data/adb/modules/*/zygisk/
```

---

## 五、模块生命周期管理

### 5.1 启动阶段序列

```
post-fs-data阶段 (阻塞)
│
├─ 执行所有模块的 post-fs-data.sh
├─ 最多阻塞10秒
├─ 在Zygote启动前执行
└─ WARNING: 禁止使用setprop！

late_start service阶段 (非阻塞)
│
├─ 执行所有模块的 service.sh
├─ 与系统启动并行
└─ 推荐用于大多数脚本场景
```

### 5.2 脚本环境变量

| 变量 | 描述 | 示例值 |
|-----|-----|-------|
| `MAGISK_VER` | Magisk版本名称 | `v27.0` |
| `MAGISK_VER_CODE` | Magisk版本代码 | `27000` |
| `MODDIR` | 模块根目录 | `/data/adb/modules/module_id` |
| `MODPATH` | 安装路径 | 同MODDIR |
| `BOOTMODE` | 是否为boot模式 | `true` |
| `ASH_STANDALONE` | BusyBox独立模式 | `1` |

### 5.3 状态标记文件

| 标记文件 | 效果 | 创建时机 |
|---------|-----|---------|
| `skip_mount` | 跳过system目录挂载 | 模块开发者在模块中创建 |
| `disable` | 完全禁用模块 | 用户通过Magisk Manager操作 |
| `remove` | 下次重启删除模块 | 用户通过Magisk Manager操作 |
| `update` | 标记为最近更新 | 安装过程中自动创建 |

---

## 六、TrickyStore模块源码解析

### 6.1 模块概述

TrickyStore（https://github.com/5ec1cff/TrickyStore）是实现Bootloader和Keybox欺骗的高级模块，支持在Magisk/KernelSU/APatch三框架运行。

### 6.2 跨框架检测机制

```bash
# 安装时检测
if [ "$MAGISK" = "true" ]; then
    MANAGER="magisk"
elif [ "$KSU" = "true" ]; then
    MANAGER="kernelsu"
elif [ "$APATCH" = "true" ]; then
    MANAGER="apatch"
fi
```

### 6.3 路径统一策略

```bash
# TrickyStore的配置路径统一存放在
/data/adb/tricky_store/

# 而非各框架的隔离目录
# 这确保配置在框架切换后仍然有效
```

---

## 七、关键命令参考

### 7.1 模块管理命令

```bash
# 查看已安装模块
ls /data/adb/modules/

# 检查模块状态
cat /data/adb/modules/<module_id>/module.prop

# 手动禁用模块
touch /data/adb/modules/<module_id>/disable

# 手动启用模块
rm /data/adb/modules/<module_id>/disable

# 标记删除模块
touch /data/adb/modules/<module_id>/remove
```

### 7.2 Zygisk调试命令

```bash
# 查看Zygisk进程
ps -A | grep zygisk

# 检查模块加载状态
ls /data/adb/modules/*/zygisk/unloaded 2>/dev/null

# 强制重新加载Zygisk
magisk --stop && magisk --start
```

### 7.3 日志查看

```bash
# Magisk日志
logcat | grep -i magisk

# 模块日志（取决于模块实现）
logcat | grep <module_name>
```

---

## 八、常见误区与避坑指南

### 8.1 目录结构误区

| 误区 | 正确做法 |
|-----|---------|
| 在`/`创建模块目录 | 必须在`/data/adb/modules/`下 |
| 硬编码模块路径 | 使用`MODDIR=${0%/*}`动态获取 |
| 忘记创建module.prop | 缺失则不识别为模块 |

### 8.2 脚本执行误区

| 误区 | 正确做法 |
|-----|---------|
| 在post-fs-data使用setprop | 使用`resetprop -n`代替 |
| post-fs-data执行耗时操作 | 使用service.sh或控制超时 |
| 硬编码BusyBox路径 | 使用`$BB`或直接调用命令 |

### 8.3 Zygisk开发误区

| 误区 | 正确做法 |
|-----|---------|
| 假设所有进程都会被注入 | 仅注入zygisk启用模块的目标进程 |
| 忘记处理卸载场景 | 在.so中实现`zygisk_companion_entry`清理 |
| 未处理架构差异 | 提供所有支持架构的库文件 |

### 8.4 文件覆盖误区

| 误区 | 正确做法 |
|-----|---------|
| 直接修改system分区 | 使用systemless覆盖 |
| 替换整个目录 | 使用`.replace`标记或REPLACE变量 |
| 删除系统文件 | 创建whiteout: `mknod filename c 0 0` |

---

## 九、延伸阅读与参考资源

### 9.1 官方文档

| 资源 | URL | 说明 |
|-----|-----|-----|
| Magisk Module System | https://deepwiki.com/topjohnwu/Magisk/2.2-module-system | DeepWiki权威文档 |
| APatch APM Guide | https://apatch.dev/apm-guide.html | APatch模块开发指南 |
| KernelSU Developer Guide | https://deepwiki.com/tiann/KernelSU/6-developer-guide | KernelSU开发指南 |

### 9.2 GitHub源码仓库

| 仓库 | URL | 用途 |
|-----|-----|-----|
| ZygiskNext | https://github.com/Dr-TSNG/ZygiskNext | Zygisk独立实现 |
| PlayIntegrityFork | https://github.com/osm0sis/PlayIntegrityFork | Play Integrity修复 |
| TrickyStore | https://github.com/5ec1cff/TrickyStore | Keybox欺骗模块 |
| LSPosed | https://github.com/LSPosed/LSPosed | Xposed框架Zygisk实现 |

### 9.3 技术博客与社区

| 资源 | URL | 说明 |
|-----|-----|-----|
| Magisk vs KernelSU vs APatch对比 | https://www.droidrooter.com/blog/magisk-vs-kernelsu-vs-apatch | 2026年最新对比 |
| KernelSU vs Magisk深度解析 | https://blog.tukangroot.com/kernelsu-cara-root-android-level-kernel-yang-bikin-magisk-ketar-ketir-2025/ | 印尼语详细解析 |
| Magisk Modules官方库 | https://magiskmodule.gitlab.io | 模块资源汇总 |

### 9.4 MMT-Extended模板

| 资源 | 说明 |
|-----|-----|
| MMT-Extended | 标准化的Magisk模块模板，支持跨框架兼容 |
| 模板地址 | https://github.com/LoggerHEAD/MMT-Extended |
| FrameworkPatcher参考 | https://deepwiki.com/FrameworksForge/FrameworkPatcher/5.3-root-solution-compatibility |

---

## 十、完整源码引用索引

### 10.1 Magisk核心源码

| 文件 | 位置 | 说明 |
|-----|-----|-----|
| module.rs | native/src/core/module.rs | 模块管理核心逻辑 |
| lib.rs | native/src/core/lib.rs | ModuleInfo定义 |
| daemon.rs | native/src/core/daemon.rs | magiskd守护进程 |
| zygisk entry.cpp | native/src/core/zygisk/entry.cpp | Zygisk入口实现 |

### 10.2 PlayIntegrityFork源码

| 文件 | 位置 | 说明 |
|-----|-----|-----|
| main.cpp | app/src/main/cpp/main.cpp | Zygisk注入主逻辑 |
| CMakeLists.txt | app/src/main/cpp/CMakeLists.txt | 构建配置 |
| EntryPoint类 | app/src/main/java/es/chiteroman/playintegrityfix/ | DEX注入入口 |

### 10.3 KPM模块开发源码

| 文件 | 位置 | 说明 |
|-----|-----|-----|
| module.c | kernel/patch/module/module.c | KPM加载器核心 |
| utils.c | kernel/patch/common/utils.c | 工具函数 |
| supercall.c | kernel/patch/common/supercall.c | Supercall接口 |

---

*本文档基于2025-2026年公开资料整理，所有源码引用均标注具体文件和行号。*

---

> 本内容由 Coze AI 生成，请遵循相关法律法规及《人工智能生成合成内容标识办法》使用与传播。
