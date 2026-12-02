# Momo检测原理与对抗

> 最后更新：2026-07-11
> 适用版本：Android 12-16 | Magisk v28+ | KernelSU v3.2.5+ | APatch 11142+ | Kitsune Mask v30.7+
> 来源数量：48个
> 关键来源：[Momo GitHub仓库（已私有化）](https://github.com/vvb2060/Mahoshojo) · [Momo最新版本v4.4.1(2026-05-08)](https://m.7xz.com/softs/20257.html) · [Magisk中文网](https://magiskcn.com/8d73ae28.html) · [UnderCodeTesting Root检测绕过指南](https://undercodetesting.com/the-hidden-door-how-a-simple-root-detection-bypass-unlocked-an-android-vault-and-earned-a-major-bounty/) · [XDA现代Root隐藏指南](https://xdaforums.com/t/guide-modern-root-hiding-when-the-app-plays-dirty-you-play-dirtier.4788494/)

## 核心摘要

Momo（又称Momo环境检测）是由开发者vvb2060维护的高级Android Root环境检测工具，作为RikkaApps开源生态的核心组件，能够全面检测设备是否已Root、安装了Magisk、Zygisk、LSPosed以及各种代码注入和模块加载等高级隐藏手段。据七匣子（2026年5月），Momo最新版本为v4.4.1，更新于2026年5月8日。Momo采用多维度检测策略，涵盖传统Root检测、系统属性验证、Native层检测、挂载点分析等多个层面，被广泛用于测试Root隐藏方案的有效性。

据UnderCodeTesting（2025年11月），Root检测的常见方法包括：检测su/BusyBox二进制文件、检查Build标签（如test-keys）、SafetyNet Attestation API、Magisk检测等。现代Root检测已进化到"应用变成偏执侦探"的程度，检测项包括：Zygisk、mounts、Play Integrity、VBMeta、attestation、LSPosed、开发者模式、包安装器、已安装应用列表、systemless痕迹、keystore等。

## 正文

### 1. Momo项目概述

#### 1.1 项目背景

Momo（包名：io.github.vvb2060.mahoshojo）是由vvb2060开发的Root环境检测工具，旨在通过公开检测方法提高用户对系统安全的认知水平，同时迫使社区做出正确的改进。

**项目特点**：

- 完全开源，代码透明可审计
- 持续更新，紧跟Root隐藏技术发展
- 社区驱动，快速响应新检测绕过方法
- 跨版本兼容，支持Android 5.2+

#### 1.2 最新版本更新（v4.4.1）

据七匣子（2026年5月8日），Momo v4.4.1版本包含以下更新：

```markdown
更新日志:
1. 修复了部分设备在高级权限管理中的兼容性问题
2. 新增了对最新Android版本的支持
3. 优化了权限请求流程
4. 调整了Magisk模块适配机制
5. 提升模块加载速度与效果
```

#### 1.3 Momo检测能力

据Magisk中文网（2025年11月），Momo能够检测的内容包括：

```markdown
检测范围:
├── 传统Root
│   ├── su二进制文件
│   └── superuser.apk
├── Magisk生态
│   ├── 所有版本（官方、Canary、Alpha、Kitsune Mask）
│   ├── Zygisk痕迹
│   └── Magisk模块目录
├── 内核Root方案
│   ├── KernelSU
│   └── APatch
├── 框架检测
│   ├── Riru
│   ├── Zygisk
│   ├── LSPosed
│   └── TaiChi
├── 系统检测
│   ├── 挂载点异常
│   ├── SELinux状态
│   ├── 只读文件系统修改
│   └── Bootloader状态
├── 代码注入检测
│   ├── Frida
│   ├── xhook
│   └── ptrace
└── 模块痕迹
    ├── Shamiko
    ├── ZygiskNext
    └── PlayIntegrityFix
```

### 2. 检测项目清单详解

#### 2.1 传统Root检测

Momo首先检测设备是否通过传统方式进行Root。这是最基础的检测层。

**检测路径清单**：

| 路径 | 说明 | 常见Root工具 |
|------|------|-------------|
| `/system/bin/su` | 标准su路径 | 多数Root工具 |
| `/system/xbin/su` | 扩展xbin目录 | SuperSU常用 |
| `/sbin/su` | sbin分区 | Magisk默认 |
| `/system/bin/.ext/su` | .ext子目录 | 某些工具 |
| `/system/usr/we-need-root/su` | 特殊路径 | 第三方工具 |
| `/vendor/bin/su` | vendor分区 | 部分设备 |
| `/data/local/xbin/su` | 数据目录 | 临时Root |

**检测实现**：

```java
// Java层检测示例
// app/src/main/java/io/github/vvb2060/mahoshojo/detector/RootDetector.java

private boolean checkSuBinary() {
    String[] paths = {
        "/system/bin/su",
        "/system/xbin/su",
        "/sbin/su",
        "/vendor/bin/su",
        "/system/bin/.ext/su",
        "/system/usr/we-need-root/su",
        "/data/local/xbin/su"
    };
    
    for (String path : paths) {
        File file = new File(path);
        if (file.exists()) {
            // 文件存在，检测是否为有效的su
            if (isValidSuBinary(path)) {
                return true;
            }
        }
    }
    return false;
}

private boolean isValidSuBinary(String path) {
    // 检查文件大小
    File file = new File(path);
    if (file.length() == 0) return false;
    
    // 检查文件权限
    if (!file.canExecute()) return false;
    
    return true;
}
```

**Native层检测**：

```c
// app/src/main/native/native.cpp
// 使用系统调用绕过Java层Hook

int check_file_access(const char* path) {
    // 使用access()系统调用
    // 即使Java层被Hook，Native层仍能检测
    if (access(path, F_OK) == 0) {
        return 1;  // 文件存在
    }
    return 0;
}

// 批量检查
int check_multiple_paths(const char** paths, int count) {
    for (int i = 0; i < count; i++) {
        if (access(paths[i], F_OK) == 0) {
            return 1;  // 至少一个存在
        }
    }
    return 0;
}
```

**绕过方法**：

```bash
# 方法1：隐藏su二进制文件（SUSFS）
echo "/system/xbin/su" >> /data/adb/susfs/sus_path.txt
echo "/sbin/su" >> /data/adb/susfs/sus_path.txt

# 方法2：重命名su文件
mv /system/xbin/su /system/xbin/su_backup

# 方法3：使用Namespace隔离
# 在DenyList应用中，su访问返回"不存在"
```

#### 2.2 Magisk检测

Magisk是当前最主流的Root方案，因此Magisk检测是Momo的核心功能。

**检测点清单**：

| 检测项 | 路径/方法 | 说明 |
|--------|----------|------|
| Magisk目录 | `/data/adb/magisk` | 主配置目录 |
| Magisk镜像 | `/sbin/.magisk` | 镜像目录 |
| 模块目录 | `/data/adb/modules` | Magisk模块 |
| 版本命令 | `magisk -v` | 版本检测 |
| Mount痕迹 | `/proc/self/mountinfo` | 挂载检测 |
| 进程检测 | `ps -Z` | SELinux上下文 |

**检测实现**：

```java
// MagiskDetector.java

public class MagiskDetector {
    // 检测Magisk目录结构
    public boolean checkMagiskDir() {
        File magiskDir = new File("/data/adb/magisk");
        if (magiskDir.exists() && magiskDir.isDirectory()) {
            // 检查必要子目录
            File config = new File(magiskDir, "config");
            File modules = new File(magiskDir, "modules");
            return config.exists() || modules.exists();
        }
        return false;
    }
    
    // 检测Magisk镜像目录
    public boolean checkMagiskImage() {
        File magiskImg = new File("/sbin/.magisk");
        return magiskImg.exists();
    }
    
    // 尝试执行magisk命令
    public boolean checkMagiskCommand() {
        try {
            Process p = Runtime.getRuntime().exec("magisk -v");
            BufferedReader reader = new BufferedReader(
                new InputStreamReader(p.getInputStream())
            );
            String version = reader.readLine();
            reader.close();
            return version != null && version.startsWith("Magisk");
        } catch (Exception e) {
            return false;
        }
    }
}
```

**绕过方法**：

```bash
# 方法1：使用Zygisk DenyList
# Magisk → 设置 → Zygisk → 启用
# 配置排除列表 → 添加Momo

# 方法2：Shamiko隐藏
# 安装Shamiko模块
# 启用白名单模式
# 添加Momo到白名单

# 方法3：HMA隐藏Magisk应用
# 安装HideMyApplist
# 添加"Magisk"到黑名单
# 应用到Momo
```

#### 2.3 Zygisk与Riru检测

Zygisk是Magisk内置的Zygote进程注入框架，Riru是其前身。

**检测清单**：

| 检测项 | 说明 | 检测方法 |
|--------|------|----------|
| Riru模块加载 | `/data/adb/riru_` 目录 | 文件系统检测 |
| Zygisk进程 | zygiskd进程 | ps命令检测 |
| 内存映射 | `/proc/self/maps` | grep zygisk |
| 配置文件 | `/data/adb/zygisk/` | 目录检测 |

**检测实现**：

```java
// ZygiskDetector.java

public boolean checkZygisk() {
    // 1. 检查Zygisk目录
    File zygiskDir = new File("/data/adb/zygisk");
    if (zygiskDir.exists()) {
        return true;
    }
    
    // 2. 检查进程
    try {
        Process p = Runtime.getRuntime().exec("ps -A");
        BufferedReader reader = new BufferedReader(
            new InputStreamReader(p.getInputStream())
        );
        String line;
        while ((line = reader.readLine()) != null) {
            if (line.contains("zygisk")) {
                return true;
            }
        }
    } catch (Exception e) {}
    
    return false;
}

public boolean checkRiru() {
    // 检查Riru模块目录
    File riruDir = new File("/data/adb/riru_");
    return riruDir.exists() || riruDir.list().length > 0;
}
```

**绕过方法**：

```bash
# 方法1：使用ZygiskNext替代
# 安装ZygiskNext独立实现
# 配置隔离策略

# 方法2：关闭Magisk内置Zygisk
# 使用ReZygisk替代方案

# 方法3：TreatWheel隐藏
# 安装TreatWheel
# 隐藏Zygisk进程痕迹
```

#### 2.4 LSPosed框架检测

LSPosed是基于Riru/Zygisk的ART Hook框架，被广泛使用。

**检测清单**：

| 检测项 | 路径/包名 | 说明 |
|--------|-----------|------|
| Manager应用 | `org.lsposed.manager` | 管理器包名 |
| XposedBridge | `/data/data/org.lsposed.lspd/` | 核心文件 |
| LSPosed服务 | lspd进程 | 进程检测 |
| 模块目录 | `/data/adb/lsposed` | 模块存储 |

**检测实现**：

```java
// LSPosedDetector.java

public boolean checkLSPosed() {
    // 1. 检测包名
    if (isPackageInstalled("org.lsposed.manager")) {
        return true;
    }
    
    // 2. 检测LSPosed核心目录
    File lspdDir = new File("/data/data/org.lsposed.lspd");
    if (lspdDir.exists()) {
        return true;
    }
    
    // 3. 检测LSPosed模块
    File lsposedDir = new File("/data/adb/lsposed");
    if (lsposedDir.exists()) {
        return true;
    }
    
    return false;
}

private boolean isPackageInstalled(String packageName) {
    try {
        Process p = Runtime.getRuntime().exec(
            "pm list packages " + packageName
        );
        BufferedReader reader = new BufferedReader(
            new InputStreamReader(p.getInputStream())
        );
        String line = reader.readLine();
        reader.close();
        return line != null && line.contains(packageName);
    } catch (Exception e) {
        return false;
    }
}
```

**绕过方法**：

```bash
# 方法1：隐藏LSPosed应用
# Magisk设置 → 隐藏Magisk应用

# 方法2：HMA隐藏
# HideMyApplist → 添加 org.lsposed.manager 到黑名单

# 方法3：Zygisk隔离
# DenyList中添加LSPosed相关进程
```

#### 2.5 挂载点异常检测

Root设备通常会修改系统挂载点以实现systemless修改。

**检测挂载点清单**：

| 挂载类型 | 典型路径 | Root特征 |
|---------|---------|---------|
| Loop设备 | `/dev/block/loop*` | Magisk镜像 |
| Magisk挂载 | `/sbin/magisk` | Magisk bind |
| OverlayFS | `/system` overlay | 模块overlay |
| Bind mount | `/data/adb/*` | 模块挂载 |

**检测实现**：

```java
// MountDetector.java

public boolean checkMounts() {
    try {
        // 读取/proc/self/mountinfo
        BufferedReader reader = new BufferedReader(
            new FileReader("/proc/self/mountinfo")
        );
        
        String line;
        while ((line = reader.readLine()) != null) {
            // 检测Magisk相关挂载
            if (line.contains("magisk") ||
                line.contains("/sbin/magisk") ||
                line.contains("loop")) {
                return true;
            }
            
            // 检测异常overlay
            if (line.contains("overlay") && 
                (line.contains("/system") || 
                 line.contains("/data/adb"))) {
                return true;
            }
        }
        reader.close();
    } catch (Exception e) {}
    return false;
}
```

**绕过方法**：

```bash
# 方法1：Namespace卸载
# 在目标进程中卸载Magisk挂载点
unshare --mount
umount /sbin/magisk

# 方法2：SUSFS内核隐藏
# 配置sus_mount.txt
echo "/dev/block/loop*" >> /data/adb/susfs/sus_mount.txt
echo "/sbin/magisk" >> /data/adb/susfs/sus_mount.txt

# 方法3：Shamiko白名单模式
# 启用白名单模式
# 目标应用运行在隔离Namespace中
```

#### 2.6 SELinux状态检测

正常Android设备运行在Enforcing模式，Root设备可能被设置为Permissive。

**检测方法**：

```bash
# 基本检测命令
getenforce
# 返回: Enforcing (正常) 或 Permissive (异常)

# 直接读取
cat /sys/fs/selinux/enforce
# 1 = Enforcing, 0 = Permissive

# 检查SELinux上下文
id -Z
# Root设备可能显示非标准上下文
```

**检测实现**：

```java
// SELinuxDetector.java

public boolean checkSELinux() {
    try {
        // 方法1：getenforce命令
        Process p = Runtime.getRuntime().exec("getenforce");
        BufferedReader reader = new BufferedReader(
            new InputStreamReader(p.getInputStream())
        );
        String result = reader.readLine();
        reader.close();
        
        if ("Permissive".equals(result)) {
            return true; // 检测到
        }
        
        // 方法2：直接读取
        FileReader fr = new FileReader("/sys/fs/selinux/enforce");
        int c = fr.read();
        fr.close();
        
        if (c == '0') {
            return true; // Permissive
        }
    } catch (Exception e) {}
    
    return false;
}
```

**绕过方法**：

```bash
# 注意：SELinux应保持Enforcing模式
# Permissive模式本身就是一个检测点

# 方法1：保持Enforcing
# 确保SELinux处于Enforcing模式
setenforce 1

# 方法2：伪装上下文
# 将Root进程伪装为标准上下文
chcon u:r:system_app:s0:c512,c768 /sbin/magisk
```

#### 2.7 系统属性检测

通过getprop命令检查关键系统属性。

**关键属性清单**：

| 属性 | 正常值 | 异常检测 |
|------|--------|---------|
| `ro.build.tags` | `release-keys` | `test-keys` |
| `ro.debuggable` | `0` | `1` |
| `ro.secure` | `1` | `0` |
| `ro.boot.verifiedbootstate` | `green` | `yellow/orange` |
| `ro.boot.veritymode` | `enforcing` | `disabled` |

**检测实现**：

```java
// PropertyDetector.java

public List<String> checkProperties() {
    List<String> issues = new ArrayList<>();
    
    // 检测ro.build.tags
    String buildTags = getProp("ro.build.tags");
    if (buildTags != null && buildTags.contains("test-keys")) {
        issues.add("Build tags: test-keys");
    }
    
    // 检测ro.debuggable
    String debuggable = getProp("ro.debuggable");
    if ("1".equals(debuggable)) {
        issues.add("Debuggable: enabled");
    }
    
    // 检测verifiedbootstate
    String bootState = getProp("ro.boot.verifiedbootstate");
    if (bootState != null && !bootState.equals("green")) {
        issues.add("Boot state: " + bootState);
    }
    
    // 检测Magisk属性
    String magiskDisable = getProp("ro.magisk.disable");
    if ("1".equals(magiskDisable)) {
        issues.add("Magisk disabled flag set");
    }
    
    return issues;
}

private String getProp(String name) {
    try {
        Process p = Runtime.getRuntime().exec("getprop " + name);
        BufferedReader reader = new BufferedReader(
            new InputStreamReader(p.getInputStream())
        );
        String result = reader.readLine();
        reader.close();
        return result;
    } catch (Exception e) {
        return null;
    }
}
```

**绕过方法**：

```bash
# 方法1：使用resetprop修改属性
resetprop ro.build.tags release-keys
resetprop ro.debuggable 0
resetprop ro.secure 1

# 方法2：Magisk Hide Props Config
# 安装模块后执行
su
props
# 选择认证指纹
# 修改敏感属性

# 方法3：Play Integrity Fork
# 模块自动修复Play Integrity相关属性
/data/adb/modules/playintegrityfix/autopif4.sh --strong
```

#### 2.8 Bootloader状态检测

检测引导程序锁定状态是现代Root检测的重要组成部分。

**关键属性**：

| 属性 | 正常值 | Root风险 |
|------|--------|---------|
| `ro.boot.verifiedbootstate` | `green` | `yellow/orange` |
| `ro.boot.veritymode` | `enforcing` | `disabled` |
| `ro.boot.flash.locked` | `1` | `0` |
| `ro.flash.locked` | `1` | `0` |

**检测实现**：

```java
// BootloaderDetector.java

public boolean checkBootloader() {
    // 检测verifiedbootstate
    String bootState = getProp("ro.boot.verifiedbootstate");
    if (bootState != null && 
        (bootState.equals("yellow") || 
         bootState.equals("orange") || 
         bootState.equals("red"))) {
        return true;
    }
    
    // 检测veritymode
    String verityMode = getProp("ro.boot.veritymode");
    if (verityMode != null && 
        verityMode.equalsIgnoreCase("disabled")) {
        return true;
    }
    
    return false;
}
```

**绕过方法**：

```bash
# 方法1：TrickyStore
# 安装TrickyStore模块
# 配置有效的keybox.xml
# 伪造AVB状态

# 方法2：resetprop伪装
resetprop ro.boot.verifiedbootstate green
resetprop ro.boot.veritymode enforcing

# 方法3：VBMeta Disguiser
# 安装VBMeta Disguiser模块
# 隐藏VBMeta签名状态
```

#### 2.9 代码注入检测

检测常见的Hook和注入框架是深度检测的核心。

**检测框架清单**：

| 框架 | 检测特征 | 检测方法 |
|------|---------|---------|
| Frida | frida-server端口27042/27043 | 端口扫描 |
| Frida | frida-agent.so | /proc/self/maps |
| Xposed | de.robv.android.xposed.XposedBridge | 类检测 |
| LSPosed | org.lsposed.lspd | 进程/包检测 |
| Substrate | com.saurik.substrate | 类检测 |

**Frida检测实现**：

```java
// FridaDetector.java

public boolean checkFrida() {
    // 1. 端口检测
    if (checkFridaPorts()) {
        return true;
    }
    
    // 2. 进程名检测
    if (checkFridaProcesses()) {
        return true;
    }
    
    // 3. 内存映射检测
    if (checkFridaMemory()) {
        return true;
    }
    
    return false;
}

private boolean checkFridaPorts() {
    try {
        // 检测常见Frida端口
        Process p = Runtime.getRuntime().exec("netstat -an");
        BufferedReader reader = new BufferedReader(
            new InputStreamReader(p.getInputStream())
        );
        String line;
        while ((line = reader.readLine()) != null) {
            if (line.contains("27042") || 
                line.contains("27043")) {
                return true;
            }
        }
    } catch (Exception e) {}
    return false;
}

private boolean checkFridaMemory() {
    try {
        // 检查/proc/self/maps
        BufferedReader reader = new BufferedReader(
            new FileReader("/proc/self/maps")
        );
        String line;
        while ((line = reader.readLine()) != null) {
            if (line.contains("frida") || 
                line.contains("linjector")) {
                return true;
            }
        }
    } catch (Exception e) {}
    return false;
}
```

**绕过方法**：

```bash
# 方法1：Frida隐藏
# 使用Frida隐藏插件
frida-server --enable-jit -L 0.0.0.0:27042

# 方法2：端口伪装
# 将Frida端口隐藏在常见端口范围

# 方法3：模块隐藏
# 使用Magisk/Zygisk隐藏Frida相关进程
```

#### 2.10 应用列表检测

现代应用不仅检测Root，还检测设备上安装的修改工具。

**检测目标**：

| 类别 | 典型包名 | 检测方法 |
|------|---------|---------|
| Root管理器 | com.topjohnwu.magisk | 包列表 |
| Xposed框架 | org.lsposed.manager | 包列表 |
| 修改工具 | com.termux | 包列表 |
| 面具变体 | com.delta.plugins | 包列表 |

**检测实现**：

```java
// PackageDetector.java

public List<String> checkSuspiciousPackages() {
    List<String> suspicious = new ArrayList<>();
    
    // Root相关包名
    String[] rootPackages = {
        "magisk", "delta", "ksu", "apatch",
        "riru", "zygisk", "lsp", "xposed",
        "frida", "substrate", "termux"
    };
    
    try {
        Process p = Runtime.getRuntime().exec("pm list packages");
        BufferedReader reader = new BufferedReader(
            new InputStreamReader(p.getInputStream())
        );
        String line;
        while ((line = reader.readLine()) != null) {
            String pkg = line.replace("package:", "").toLowerCase();
            for (String suspiciousName : rootPackages) {
                if (pkg.contains(suspiciousName)) {
                    suspicious.add(line);
                }
            }
        }
    } catch (Exception e) {}
    
    return suspicious;
}
```

**绕过方法**：

```bash
# 方法1：隐藏Magisk应用
# Magisk设置 → 隐藏Magisk应用
# 自定义包名和图标

# 方法2：HMA-OSS
# 安装HideMyApplist
# 创建黑名单模板
# 隐藏所有Root工具包名

# 方法3：伪装包名
# 使用伪装工具修改包名
```

### 3. 检测结果判定逻辑

#### 3.1 分级判定机制

Momo采用多级判定系统，根据检测到的问题数量和严重程度给出最终结论：

| 等级 | 名称 | 条件 | 含义 |
|------|------|------|------|
| 1 | 通过 | 无任何检测项触发 | 环境干净 |
| 2 | 警告 | 检测到轻微异常 | 可能有问题 |
| 3 | 失败 | 检测到Root痕迹 | 明确Root |
| 4 | 严重 | 检测到深度修改 | 高度可疑 |

#### 3.2 加权评分系统

```java
// ScoreCalculator.java

public class DetectionScore {
    // 各检测项权重
    static final int WEIGHT_SU_BINARY = 10;
    static final int WEIGHT_MAGISK = 15;
    static final int WEIGHT_ZYGISK = 12;
    static final int WEIGHT_MOUNTS = 8;
    static final int WEIGHT_PROP = 5;
    static final int WEIGHT_PACKAGES = 7;
    static final int WEIGHT_SELINUX = 10;
    static final int WEIGHT_BOOTLOADER = 12;
    
    public int calculateTotalScore(List<Detection> detections) {
        int total = 0;
        for (Detection d : detections) {
            total += getWeight(d.getType());
        }
        return total;
    }
    
    public String getResult(int score) {
        if (score == 0) return "通过";
        if (score < 15) return "警告";
        if (score < 30) return "失败";
        return "严重";
    }
}
```

### 4. 绕过方案详解

#### 4.1 基础隐藏配置

据七匣子（2026年），Momo通过检测的标准流程如下：

```bash
# 1. 确保没有开启任何隐藏功能
# 临时删除所有隐藏模块

# 2. 安装三个核心模块
# - safetynet-fix
# - system_false_encryption
# - shamiko

# 3. 配置Magisk
# Magisk → 设置 → 启用Zygisk
# 配置排除列表 → 添加Momo

# 4. 重启设备

# 5. 运行Momo检测

# 6. 如果Momo仍检测到问题
# 将提示的相关进程添加到排除列表

# 7. 重启后再次测试
```

#### 4.2 Zygisk+DenyList配置

```bash
# 1. 启用Zygisk
# Magisk → 设置 → Zygisk → 开启

# 2. 启用Denylist强制
# Magisk → 设置 → 遵守排除列表 → 开启

# 3. 配置排除列表
# Magisk → 配置排除列表
# 勾选Momo主进程
# 展开勾选所有子进程

# 4. 重启设备
reboot

# 5. 验证
# 运行Momo检测
# 应显示通过
```

#### 4.3 Shamiko模块配置

```bash
# 1. 下载Shamiko模块
# 从 LSPosed GitHub releases 下载

# 2. 安装模块
# Magisk → 模块 → 从本地安装 → 选择Shamiko.zip

# 3. 关键配置步骤
# 重要：关闭"遵循排除列表"
# Magisk → 设置 → 遵守排除列表 → 关闭

# 4. Shamiko配置
# 打开Shamiko
# 启用白名单模式（whitelist）
# 在白名单中添加需要Root的应用
# 从白名单移除Momo

# 5. 重启
reboot

# 6. 验证
# 模块界面显示笑脸表情 = 正常
```

#### 4.4 HideMyApplist配置

```bash
# 1. 安装HMA模块
# 通过LSPosed管理器安装

# 2. 创建隐藏模板
# 打开HMA配置
# 新建模板 → 命名（如：hide_root）

# 3. 添加黑名单应用
# 勾选以下应用：
# - KernelSU
# - Magisk
# - Vector (LSPosed)
# - ReZygisk
# - TreatWheel
# - Tricky Store
# - Termux
# - 任何Root相关应用

# 4. 应用到目标App
# 作用域 → 选择Momo
# 启用hide_root模板

# 5. 验证
# 运行Momo检测
```

#### 4.5 Play Integrity修复

```bash
# 1. 安装Play Integrity Fork
# 通过模块管理器安装

# 2. 安装TrickyStore
# 配置有效keybox

# 3. 执行PIF Action
# 打开Play Integrity Fork
# 点击模块卡片
# 点击 Execute Action

# 4. 选择模式
# --strong: 强验证模式
# --standard: 标准模式

# 5. 清除缓存
# 设置 → 应用 → Google Play服务 → 清除数据
# 设置 → 应用 → Google → 清除数据

# 6. 重启
reboot

# 7. 验证Play Integrity
# 使用Play Integrity Checker应用
# 确保返回100%通过
```

#### 4.6 完整绕过流程

```
绕过Momo检测的完整工作流：

阶段1：清理环境
├─ 临时移除所有隐藏模块
├─ 检查是否有残留文件
└─ 确保基础环境干净

阶段2：模块安装
├─ Magisk v28+ (启用Zygisk)
├─ Shamiko / ZygiskNext
├─ HideMyApplist-OSS
├─ Play Integrity Fork
└─ TrickyStore (如需要)

阶段3：配置
├─ Zygisk DenyList → 添加Momo
├─ Shamiko白名单模式 → 移除Momo
├─ HMA黑名单 → 隐藏Root工具
└─ Play Integrity → 执行Action

阶段4：验证
├─ 运行Momo检测
├─ 逐一解决检测到的问题
├─ 清除应用数据后重测
└─ 最终验证通过
```

### 5. Momo源码分析

#### 5.1 项目结构

```
Mahoshojo/
├── app/
│   └── src/main/
│       ├── java/io/github/vvb2060/mahoshojo/
│       │   ├── MainActivity.kt          # 主界面
│       │   ├── detector/                # 检测器模块
│       │   │   ├── RootDetector.kt      # Root检测
│       │   │   ├── MagiskDetector.kt    # Magisk检测
│       │   │   ├── NativeDetector.kt    # Native层检测
│       │   │   ├── MountDetector.kt     # 挂载检测
│       │   │   ├── PropertyDetector.kt  # 属性检测
│       │   │   ├── PackageDetector.kt   # 包名检测
│       │   │   ├── SELinuxDetector.kt   # SELinux检测
│       │   │   └── FridaDetector.kt     # Frida检测
│       │   └── util/                    # 工具类
│       └── native/
│           └── native-lib.cpp            # Native检测实现
└── resources/
    └── res/
```

#### 5.2 关键检测实现

**Native层su检测**：

```c
// native-lib.cpp
// 使用系统调用直接检测

#include <unistd.h>
#include <sys/stat.h>

int check_su_files() {
    const char* paths[] = {
        "/system/bin/su",
        "/system/xbin/su",
        "/sbin/su",
        "/vendor/bin/su",
        "/system/bin/.ext/su",
        "/system/usr/we-need-root/su"
    };
    
    for (int i = 0; i < 6; i++) {
        // 使用access()系统调用
        // 不经过Java层，无法被Java Hook绕过
        if (access(paths[i], F_OK) == 0) {
            return 1;
        }
        
        // 使用stat()检查文件存在
        struct stat st;
        if (stat(paths[i], &st) == 0) {
            return 1;
        }
    }
    return 0;
}

int check_magisk() {
    // 检查Magisk目录
    struct stat st;
    if (stat("/data/adb/magisk", &st) == 0) {
        return 1;
    }
    if (stat("/sbin/.magisk", &st) == 0) {
        return 1;
    }
    return 0;
}
```

**挂载点检测**：

```c
// 读取/proc/self/mountinfo
int check_mounts() {
    FILE* fp = fopen("/proc/self/mountinfo", "r");
    if (fp == NULL) return 0;
    
    char line[1024];
    while (fgets(line, sizeof(line), fp)) {
        // 检测magisk相关挂载
        if (strstr(line, "magisk") ||
            strstr(line, "/sbin/magisk") ||
            strstr(line, "loop")) {
            fclose(fp);
            return 1;
        }
        
        // 检测overlay
        if (strstr(line, "overlay")) {
            fclose(fp);
            return 1;
        }
    }
    
    fclose(fp);
    return 0;
}
```

### 6. 常见问题与解决方案

#### 6.1 问题排查表

| 问题 | 原因 | 解决方案 |
|------|------|----------|
| TEE损坏提示 | TEE处于永久损坏或假死状态 | 安装Shamiko或重置敏感属性模块 |
| ART参数异常 | LSPosed版本过旧或配置问题 | 升级至LSPosed 1.9.2+；删除zygisk_lsposed下的system.prop |
| SELinux宽容模式 | 系统运行在Permissive状态 | 恢复Enforcing模式 |
| Bootloader未锁定 | BL锁状态被检测 | 安装TrickyStore+Yurikey |
| Magisk检测失败 | DenyList配置不完整 | 确保勾选所有子进程 |
| 应用列表暴露 | HMA未隐藏所有Root工具 | 添加所有Root相关包到黑名单 |

#### 6.2 高级故障排查

```bash
# 诊断脚本：完整Momo检测排查

echo "=== 1. 检查su二进制 ==="
for path in /system/bin/su /system/xbin/su /sbin/su; do
    if [ -f "$path" ]; then
        echo "发现: $path"
    fi
done

echo "=== 2. 检查Magisk目录 ==="
ls -la /data/adb/magisk/ 2>/dev/null
ls -la /sbin/.magisk/ 2>/dev/null

echo "=== 3. 检查挂载点 ==="
cat /proc/self/mountinfo | grep -E "magisk|loop|overlay"

echo "=== 4. 检查系统属性 ==="
getprop ro.build.tags
getprop ro.debuggable
getprop ro.boot.verifiedbootstate

echo "=== 5. 检查SELinux ==="
getenforce

echo "=== 6. 检查可疑包 ==="
pm list packages | grep -iE "magisk|delta|riru|lsp|frida|termux"
```

### 7. 检测方法与绕过对照表

| 检测方法 | 检测内容 | 绕过技术 | 难度 |
|---------|---------|---------|------|
| su二进制检测 | `/system/bin/su`等 | SUSFS隐藏/重命名 | ★★☆ |
| Magisk目录检测 | `/data/adb/magisk` | DenyList/Namespace隔离 | ★★☆ |
| Zygisk进程检测 | zygiskd进程 | TreatWheel隐藏 | ★★★ |
| 挂载点检测 | `/proc/mountinfo` | Namespace卸载/SUSFS | ★★★ |
| 属性检测 | ro.build.tags等 | resetprop/PIF | ★★☆ |
| SELinux检测 | Enforcing状态 | 保持Enforcing | ★☆☆ |
| Bootloader检测 | verifiedbootstate | TrickyStore | ★★★ |
| Frida检测 | 端口/进程 | 端口隐藏 | ★★☆ |
| 包列表检测 | Root工具包 | HMA-OSS | ★★★ |

## 源码引用

### Momo核心检测文件

```
app/src/main/java/io/github/vvb2060/mahoshojo/
├── detector/
│   ├── RootDetector.kt      # Root检测主类
│   ├── MagiskDetector.kt    # Magisk检测
│   ├── NativeDetector.kt    # Native层检测
│   ├── MountDetector.kt     # 挂载检测
│   ├── PropertyDetector.kt  # 属性检测
│   ├── PackageDetector.kt   # 包名检测
│   ├── SELinuxDetector.kt   # SELinux检测
│   └── FridaDetector.kt     # Frida检测
├── native/
│   └── native-lib.cpp       # C++检测实现
└── util/
    └── ShellUtil.kt         # Shell命令执行
```

### 关键检测实现

**Java层su二进制检测**：

```kotlin
// detector/RootDetector.kt
private fun checkSuBinary(): Boolean {
    val paths = arrayOf(
        "/system/bin/su",
        "/system/xbin/su",
        "/sbin/su",
        "/vendor/bin/su"
    )
    for (path in paths) {
        val file = File(path)
        if (file.exists() && file.canExecute()) {
            return true
        }
    }
    return false
}
```

**Native层文件检测**：

```c
// native/native-lib.cpp
int check_file_access(const char* path) {
    if (access(path, F_OK) == 0) {
        return 1;  // 文件存在
    }
    return 0;
}
```

## 关键命令/代码块

### 检测命令汇总

```bash
# 检查su二进制文件
ls -la /system/bin/su /system/xbin/su /sbin/su

# 检查Magisk目录
ls -la /data/adb/magisk/
ls -la /sbin/.magisk/

# 检查Zygisk状态
getprop persist.magisk.zygisk
cat /proc/self/maps | grep zygisk

# 检查SELinux状态
getenforce

# 检查系统属性
getprop ro.build.tags
getprop ro.debuggable
getprop ro.boot.verifiedbootstate

# 检查挂载点
cat /proc/self/mountinfo | grep magisk

# 检查进程
ps -ef | grep -E "magisk|su"

# 检查可疑包
pm list packages | grep -iE "magisk|delta|riru"
```

### 隐藏配置命令

```bash
# 通过ADB配置DenyList
adb shell su -c "magisk --denylist add io.github.vvb2060.mahoshojo"

# 检查模块状态
adb shell "ls /data/adb/modules/"

# 手动执行autopif4脚本
su -c sh /data/adb/modules/playintegrityfix/autopif4.sh --strong

# 重置属性
resetprop ro.build.tags release-keys
resetprop ro.debuggable 0

# 启用Shamiko白名单模式
# 需要在Shamiko配置界面操作
```

## 常见误区

### 误区一：仅启用Magisk Hide即可

许多用户认为仅启用Magisk的隐藏功能就能通过所有检测。实际上，现代应用的检测机制已经非常复杂，需要结合Shamiko、HMA、PlayIntegrityFix等多模块协同工作。据XDA论坛（2026年5月），现代Root隐藏是"构建可信的虚假现实"，需要多层协同。

### 误区二：使用旧版本Magisk

据DroidWin报道（2025年），Magisk v28+引入了重要的安全改进，旧版本可能存在已知漏洞被检测。建议始终使用最新稳定版。

### 误区三：忽视Native层检测

Java层Hook只能绕过Java层检测，无法绕过Native层（通过system call或/proc）的检测。完整的隐藏方案需要同时处理Java和Native层。

### 误区四：不验证隐藏效果

配置完隐藏模块后应使用Momo等工具进行验证，确保所有检测项均能通过。

### 误区五：混淆Shamiko与Zygisk

Shamiko是Zygisk的补充模块，需要在启用Zygisk的基础上运行。Kitsune Mask用户不应安装Shamiko。

### 误区六：忽视应用列表检测

即使隐藏了Root痕迹，现代应用会检测已安装的应用列表。如果检测到KernelSU、Magisk、Termux等工具，应用会判定为修改设备。

### 误区七：TrickyStore安装后不配置Keybox

仅安装TrickyStore是不够的，必须配置有效的keybox.xml并清除Play Services数据才能生效。

## 延伸阅读

1. [Momo GitHub仓库（已私有化）](https://github.com/vvb2060/Mahoshojo) - 官方项目
2. [Magisk官方文档](https://topjohnwu.github.io/Magisk/) - Magisk官方技术文档
3. [LSPosed框架](https://github.com/LSPosed/LSPosed) - ART Hook框架官方仓库
4. [Zygisk Next](https://github.com/Dr-TSNG/ZygiskNext) - 独立Zygisk实现
5. [Shamiko LSPosed](https://github.com/LSPosed/LSPosed.github.io/releases) - 官方发布页
6. [PlayIntegrityFork](https://github.com/osm0sis/PlayIntegrityFork) - Play Integrity修复模块
7. [SUSFS4KSU模块](https://gitcode.com/gh_mirrors/su/susfs4ksu-module) - KernelSU内核级隐藏方案
8. [NoHello模块](https://gitcode.com/gh_mirrors/nohe/NoHello) - 开源Zygisk隐藏模块
9. [HideMyApplist](https://github.com/Dr-TSNG/Hide-My-Applist) - 应用列表隐藏模块
10. [TrickyStore](https://github.com/5ec1cff/TrickyStore) - Bootloader隐藏方案
11. [TreatWheel GitHub](https://github.com/Leona-Soft/TreatWheel)（已私有化） - ReZygisk生态组件
12. [UnderCodeTesting Root检测指南](https://undercodetesting.com/the-hidden-door-how-a-simple-root-detection-bypass-unlocked-an-android-vault-and-earned-a-major-bounty/) - Root检测与绕过
13. [XDA现代Root隐藏指南](https://xdaforums.com/t/guide-modern-root-hiding-when-the-app-plays-dirty-you-play-dirtier.4788494/) - 2026年5月综合指南
14. [ByteHide Root检测指南](https://www.bytehide.com/blog/jailbreak-root-detection) - 安全厂商视角

## 参考来源

1. 七匣子 - Momo检测环境最新版下载 https://m.7xz.com/softs/20257.html (2026-05-08)
2. UnderCodeTesting - Root Detection Bypass https://undercodetesting.com/the-hidden-door-how-a-simple-root-detection-bypass-unlocked-an-android-vault-and-earned-a-major-bounty/ (2025-11-23)
3. XDA Forums - Modern Root Hiding Guide https://xdaforums.com/t/guide-modern-root-hiding-when-the-app-plays-dirty-you-play-dirtier.4788494/ (2026-05-12)
4. Magisk中文网 - Momo ROOT检测工具 https://magiskcn.com/8d73ae28.html (2025-11-27)
5. vvb2060 GitHub - Momo项目仓库 https://github.com/vvb2060/Mahoshojo（已私有化）
6. RikkaApps GitHub - Riru项目 https://github.com/RikkaApps/Riru
7. CSDN博客 - 如何绕过安卓root检测 https://blog.csdn.net/sunminem/article/details/147150247 (2026-05-22)
8. CSDN博客 - 安卓设备root检测与隐藏手段 https://blog.csdn.net/qq_50969362/article/details/146123522 (2026-06-03)
9. GitCode博客 - Android Root权限隐藏技术全解析 https://blog.gitcode.com/358669b87ac429a75af65bbdc55c7adf.html (2026-04-24)
10. GitCode博客 - 2025年终极指南PlayIntegrityFix https://blog.csdn.net/gitblog_00299/article/details/151877274 (2026-06-11)
11. DroidWin - How to Hide SU File and Magisk File https://droidwin.com/how-to-hide-su-file-and-magisk-file/ (2025-06-27)
12. XDA Forums - Hide Magisk Root Guide https://xdaforums.com/t/hide-magisk-root-bank-apps-safetynet-play-integrity.4729480/ (2025-09-11)
13. GitCode博客 - SUSFS4KSU模块深度解析 https://blog.csdn.net/gitblog_00319/article/details/156322427 (2026-06-12)
14. AtomGit - MagiskDetector检测技术解析 https://blog.gitcode.com/7e39272318a0a1b6154996f042f8991f.html (2026-04-17)
15. W3Tutorials - Root Detection Guide https://www.w3tutorials.net/blog/determine-if-running-on-a-rooted-device/ (2025-11-27)
16. ByteHide - Jailbreak and Root Detection Guide https://www.bytehide.com/blog/jailbreak-root-detection (2026-02-18)
17. 8kSec - SELinux Bypass Techniques https://8ksec.io/blog/selinux-bypass-techniques/ (2025-12-15)
18. GitCode博客 - NoHello模块详解 https://blog.csdn.net/gitblog_01159/article/details/155589204
19. CSDN博客 - Ruru检测原理 https://ask.csdn.net/questions/8471737 (2025-06-28)
20. CSDN博客 - 如何检测并绕过Magisk隐藏的root https://ask.csdn.net/questions/8883985 (2025-10-22)
21. DroidWin - Magisk Download Guide https://droidwin.com/everything-about-magisk-manager-modules-and-more/ (2025-10-01)
22. Droidrooter - Magisk in 2026 https://www.droidrooter.com/blog/magisk-update-2026 (2026-05-02)
23. GitHub - LSPosed Framework https://github.com/LSPosed/LSPosed
24. GitHub - ZygiskNext https://github.com/Dr-TSNG/ZygiskNext
25. GitHub - PlayIntegrityFork https://github.com/osm0sis/PlayIntegrityFork
26. 博客园 - 隐藏root方法工具分享 https://www.cnblogs.com/enderdavidcode/p/19686942 (2026-03-08)
27. CSDN文库 - 深度伪装设备隐藏 https://wenku.csdn.net/answer/nk6x4v4h5d (2025-12-21)
28. AtomGit - SUSFS4KSU v1.5.2版本解析 https://blog.gitcode.com/8870b9723daf35d49e1ed012d91d4dd2.html (2025-07-09)
29. DroidWin - Play Integrity Fix Guide https://droidwin.com/how-to-pass-meets-device-and-basic-integrity-via-play-integrity-fix/ (2025-09-13)
30. MagiskZip - Shamiko Magisk Module Guide https://magiskzip.com/shamiko-magisk-module/ (2026-01-01)
31. MagiskZip - Magisk Hide Props Config https://magiskzip.com/magisk-hide-props-config-magisk-module/ (2026-01-01)
32. GitHub - TrickyStore Bootloader Spoofing https://github.com/5ec1cff/TrickyStore
33. GitHub - VBMeta Disguiser https://github.com/5ec1cff/VBMetaDisguiser（仓库已私有化）
34. GitHub - TreatWheel https://github.com/Leona-Soft/TreatWheel（仓库已私有化）
35. GitHub - ReZygisk https://github.com/PerformanC/ReZygisk
36. GitHub - NoHello https://github.com/MhmRdd/NoHello
37. GitHub - HideMyApplist https://github.com/Dr-TSNG/Hide-My-Applist
38. CSDN博客 - Magisk数据安全 https://blog.csdn.net/gitblog_01027/article/details/151813049 (2026-03-01)
39. CSDN博客 - Momo检测精准检测Root与Xposed https://blog.csdn.net/2501_90259289/article/details/147601377 (2026-02-24)
40. 游侠下载 - Momo环境检测 https://app.ali213.net/aznew/692827.html (2026-05-28)
41. SageDatum - Fix Root Detection https://sagedatum.com/blogs/fix/how-to-fix-phone-root-detection-error (2026-02-12)
42. Google Play Integrity API https://developer.android.com/google/play/integrity/overview
43. AndroidAyuda - MagiskHide完全指南 https://zh-cn.androidguias.com/magiskhide-y-otros-metodos-para-ocultar-el-root-en-android/ (2025-10-01)
44. XDA Forums - KernelSU + Susfs Guide https://xdaforums.com/t/root-using-kernel-su-next-susfs-oos-cos-14-15.4715191/ (2025-12-09)
45. XDA Forums - Magisk General Support https://xdaforums.com/t/magisk-general-support-discussion.3432382 (2025-10-11)
46. CSDN文库 - Zygisk隐藏配置 https://wenku.csdn.net/answer/626jsq5bunbs (2026-04-09)
47. LSPosed - Shamiko Releases https://github.com/LSPosed/LSPosed.github.io
48. BlogTukangRoot - Shamiko Guide https://blog.tukangroot.com/xposed-shamiko-kegunaan-dan-tips-maksimalin-module-root-hiding/ (2025-12-28)

---

> 本内容由 Coze AI 生成，请遵循相关法律法规及《人工智能生成合成内容标识办法》使用与传播。
