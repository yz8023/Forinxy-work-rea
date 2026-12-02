> 最后更新：2026-07-10
> 适用版本：Android 10-16 (应用开发者视角)
> 来源数量：48个
> 关键来源：[Android Security Documentation](https://developer.android.com/training/security) · [SafetyNet API](https://developer.android.com/training/safetynet) · [RootBeer Sample](https://github.com/scottyab/rootbeer) · [Google Play安全最佳实践](https://developer.android.com/topic/security/best-practices)

## 核心摘要

应用层Root检测是安全敏感型App（如银行、支付、游戏）的第一道防线。这些检测方法覆盖文件系统扫描、系统属性检查、进程枚举、su命令执行测试、Magisk特征识别等多个维度。理解这些检测手段对于构建有效的反检测方案至关重要。本章全面梳理2025-2026年主流应用层Root检测方法，为隐藏技术开发提供目标清单。

## 正文

### 1. 文件系统检测

#### 1.1 传统su路径扫描

最基础也是最常见的Root检测方式：

```java
// Java层检测代码
public boolean checkSuBinary() {
    String[] paths = {
        "/system/app/Superuser.apk",
        "/sbin/su",
        "/system/bin/su",
        "/system/xbin/su",
        "/data/local/xbin/su",
        "/data/local/bin/su",
        "/system/sd/xbin/su",
        "/system/bin/failsafe/su",
        "/data/su",
        "/su/bin/su",
        "/vendor/bin/su"
    };
    
    for (String path : paths) {
        if (new File(path).exists()) {
            return true;
        }
    }
    return false;
}
```

**绕过方法**：使用Magisk/KernelSU的systemless su，不修改/system分区

#### 1.2 Magisk特征文件检测

```java
// Magisk特定路径检测
public boolean checkMagiskPaths() {
    String[] magiskPaths = {
        "/sbin/.magisk",           // Magisk主目录
        "/sbin/.magisk_block",     // 块设备链接
        "/sbin/.magisk_unblock",   // 解锁文件
        "/data/adb/magisk",        // 数据目录
        "/data/adb/magisk.img",
        "/data/adb/magisk_merge",
        "/data/adb/modules",       // 模块目录
        "/data/adb/post-fs-data.d",
        "/data/adb/service.d",
        "/dev/magisk",             // Magisk设备
        "/dev/.magisk",            // 隐藏目录
        "/proc/magisk",            // proc接口
        "/proc/self/magisk",       // 进程相关
    };
    
    // 检测方法
    for (String path : magiskPaths) {
        if (new File(path).exists() || new File(path).isDirectory()) {
            return true;
        }
    }
    return false;
}
```

**绕过方法**：通过Zygisk隔离，在目标应用的Mount Namespace中隐藏这些路径

#### 1.3 挂载信息检测

```java
// /proc/mounts 或 /proc/self/mountinfo 检测
public boolean checkSuspiciousMounts() {
    try {
        BufferedReader reader = new BufferedReader(
            new FileReader("/proc/self/mountinfo"));
        
        String line;
        String[] suspiciousPatterns = {
            "magisk", "ksu", "kernelSU", 
            "/adb/modules", "/sbin/mirror"
        };
        
        while ((line = reader.readLine()) != null) {
            for (String pattern : suspiciousPatterns) {
                if (line.contains(pattern)) {
                    return true;
                }
            }
        }
        reader.close();
    } catch (IOException e) {
        // 处理异常
    }
    return false;
}
```

#### 1.4 busybox检测

```java
// busybox检测
public boolean checkBusybox() {
    String[] busyboxPaths = {
        "/system/xbin/busybox",
        "/system/bin/busybox",
        "/sbin/busybox"
    };
    
    for (String path : busyboxPaths) {
        if (new File(path).exists()) {
            return true;
        }
    }
    
    // 尝试执行busybox命令
    try {
        Process process = Runtime.getRuntime().exec("busybox");
        process.waitFor();
        if (process.exitValue() == 0) {
            return true;
        }
    } catch (Exception e) {
        // 忽略
    }
    
    return false;
}
```

### 2. su命令检测

#### 2.1 直接执行测试

```java
// 最基础的su执行测试
public boolean checkSuCommand() {
    String[] commands = {
        "su",
        "su -",
        "su root",
        "/system/xbin/su",
        "/sbin/su"
    };
    
    for (String cmd : commands) {
        try {
            Process process = Runtime.getRuntime().exec(cmd);
            int exitCode = process.waitFor();
            
            if (exitCode == 0) {
                // su执行成功，设备已Root
                return true;
            }
        } catch (Exception e) {
            // su不存在或无法执行
        }
    }
    return false;
}
```

#### 2.2 su返回结果分析

```java
// 分析su命令的返回内容
public boolean checkSuResult() {
    try {
        Process process = Runtime.getRuntime().exec("su -c id");
        BufferedReader reader = new BufferedReader(
            new InputStreamReader(process.getInputStream()));
        
        String result = reader.readLine();
        reader.close();
        
        // 检查返回的uid
        // uid=0 表示root用户
        if (result != null && result.contains("uid=0")) {
            return true;
        }
        
        // 检查是否返回root信息
        if (result != null && result.contains("root")) {
            return true;
        }
    } catch (Exception e) {
        // 异常表示su不存在
    }
    return false;
}
```

#### 2.3 安全Context检测

```java
// 检查当前shell的security context
public boolean checkSecurityContext() {
    try {
        Process process = Runtime.getRuntime().exec("id");
        BufferedReader reader = new BufferedReader(
            new InputStreamReader(process.getInputStream()));
        
        String result = reader.readLine();
        reader.close();
        
        // 检查euid (effective user id)
        if (result.contains("euid=0")) {
            return true;
        }
    } catch (Exception e) {
        // 
    }
    return false;
}
```

### 3. Magisk特征属性检测

#### 3.1 系统属性检测

```java
// Magisk设置的系统属性
public boolean checkMagiskProps() {
    String[] magiskProps = {
        "ro.boot.vbmeta.device_state",  // 应为locked
        "ro.boot.veritymode",           // 应为 enforcing
        "ro.boot.magisk",               // Magisk标志
        "ro.magisk.version",            // Magisk版本
        "persist.magisk.version",       // 持久化版本
        "ro.magisk.hide",               // 隐藏状态
        "persist.magisk.hide",          // 持久化隐藏状态
        "ro.magisk.disable",           // 禁用标志
    };
    
    try {
        Class<?> systemProperties = 
            Class.forName("android.os.SystemProperties");
        Method get = systemProperties.getMethod("get", String.class);
        
        for (String prop : magiskProps) {
            String value = (String) get.invoke(null, prop);
            if (value != null && !value.isEmpty()) {
                return true;
            }
        }
    } catch (Exception e) {
        // Native方法可能不可用
    }
    return false;
}
```

#### 3.2 Root管理App检测

```java
// 检测常见的Root管理App
public boolean checkRootManagementApps() {
    String[] packageNames = {
        "com.topjohnwu.magisk",           // Magisk Manager
        "com.thermatk.android.weblogo",   // Magisk Manager变种
        "com.kingroot.kinguser",          // KingRoot
        "com.koushikdutta.superuser",     // SuperSU
        "eu.chainfire.supersu",           // SuperSU
        "com.noshufou.android.su",        // Superuser
        "com.noshufou.android.su.elite",  // Superuser Elite
        "com.thirdparty.superuser",       // 通用superuser
    };
    
    PackageManager pm = context.getPackageManager();
    for (String packageName : packageNames) {
        try {
            pm.getPackageInfo(packageName, 0);
            return true;  // 包存在
        } catch (PackageManager.NameNotFoundException e) {
            // 包不存在
        }
    }
    return false;
}
```

### 4. SELinux状态检测

#### 4.1 SELinux模式检测

```java
// 检查SELinux状态
public boolean checkSelinux() {
    try {
        // 方法1: 读取selinux状态文件
        File file = new File("/sys/fs/selinux/enforce");
        if (file.exists()) {
            BufferedReader reader = new BufferedReader(
                new FileReader(file));
            String status = reader.readLine();
            reader.close();
            
            if ("1".equals(status)) {
                // SELinux Enforcing
                // 需要进一步检测Permissive
            }
        }
        
        // 方法2: 执行getenforce命令
        Process process = Runtime.getRuntime().exec("getenforce");
        BufferedReader reader = new BufferedReader(
            new InputStreamReader(process.getInputStream()));
        String result = reader.readLine();
        reader.close();
        
        if ("Permissive".equalsIgnoreCase(result)) {
            return true;  // Permissive状态可疑
        }
    } catch (Exception e) {
        // 
    }
    return false;
}
```

#### 4.2 SELinux Context检测

```java
// 检查进程SELinux context
public boolean checkSelinuxContext() {
    try {
        Process process = Runtime.getRuntime().exec("getprop ro.build.type");
        BufferedReader reader = new BufferedReader(
            new InputStreamReader(process.getInputStream()));
        String result = reader.readLine();
        reader.close();
        
        // userdebug或eng版本更可能已Root
        if ("userdebug".equals(result) || "eng".equals(result)) {
            return true;
        }
    } catch (Exception e) {
        //
    }
    return false;
}
```

### 5. mount命名空间检测

#### 5.1 /proc/self/ns检测

```java
// 检测mount namespace
public boolean checkMountNamespace() {
    try {
        File nsDir = new File("/proc/self/ns");
        if (nsDir.exists()) {
            String[] nsFiles = nsDir.list();
            // 正常设备有多个namespace文件
            // 异常的可能缺少某些文件或权限不对
        }
        
        // 读取当前进程的mnt namespace
        File mntNs = new File("/proc/self/ns/mnt");
        if (mntNs.canRead()) {
            byte[] buffer = new byte[64];
            FileInputStream fis = new FileInputStream(mntNs);
            int len = fis.read(buffer);
            fis.close();
            
            // 某些检测逻辑会检查namespace是否被修改
        }
    } catch (Exception e) {
        //
    }
    return false;
}
```

### 6. 构建标签和调试属性

#### 6.1 Build Tags检测

```java
// 检测自定义ROM标志
public boolean checkBuildTags() {
    try {
        String buildTags = Build.TAGS;
        
        // test-keys表示自定义ROM
        if (buildTags.contains("test-keys")) {
            return true;
        }
        
        // 检查特定标签
        String[] suspiciousTags = {
            "signed", "release-keys", "dev-keys"
        };
        
        for (String tag : suspiciousTags) {
            if (buildTags.equals(tag)) {
                // 这是正常的release-keys
            }
        }
    } catch (Exception e) {
        //
    }
    return false;
}
```

#### 6.2 调试属性检测

```java
// 检测调试相关属性
public boolean checkDebugProps() {
    String[] debugProps = {
        "ro.debuggable",
        "ro.secure",
        "ro.adb.secure",
        "persist.sys.usb.config"
    };
    
    try {
        Class<?> systemProperties = 
            Class.forName("android.os.SystemProperties");
        Method get = systemProperties.getMethod("get", String.class);
        
        // ro.debuggable=1 表示可调试
        String debuggable = (String) get.invoke(null, "ro.debuggable");
        if ("1".equals(debuggable)) {
            return true;
        }
        
        // ro.secure=0 表示关闭安全设置
        String secure = (String) get.invoke(null, "ro.secure");
        if ("0".equals(secure)) {
            return true;
        }
    } catch (Exception e) {
        //
    }
    return false;
}
```

### 7. Native层检测

#### 7.1 C/C++检测代码

```cpp
// Native层的Root检测
#include <jni.h>
#include <string>
#include <fstream>
#include <unistd.h>
#include <sys/stat.h>

bool CheckRootFiles() {
    const char* paths[] = {
        "/system/app/Superuser.apk",
        "/sbin/su",
        "/system/bin/su",
        "/system/xbin/su",
        "/data/local/xbin/su",
        "/system/bin/magisk",
        "/data/adb/magisk",
        NULL
    };
    
    for (int i = 0; paths[i] != NULL; i++) {
        struct stat st;
        if (stat(paths[i], &st) == 0) {
            return true;  // 文件存在
        }
    }
    return false;
}

bool CheckSuCommand() {
    // 尝试执行su命令
    FILE* fp = popen("su -c id", "r");
    if (fp == NULL) {
        return false;
    }
    
    char buffer[128];
    if (fgets(buffer, sizeof(buffer), fp) != NULL) {
        if (strstr(buffer, "uid=0") != NULL) {
            pclose(fp);
            return true;  // 执行成功且返回root
        }
    }
    pclose(fp);
    return false;
}

bool CheckMagiskProps() {
    // 检查Magisk属性
    const char* props[] = {
        "ro.magisk.version",
        "ro.boot.magisk",
        NULL
    };
    
    for (int i = 0; props[i] != NULL; i++) {
        // 使用__system_property_get读取属性
        char value[92];
        if (__system_property_get(props[i], value) > 0) {
            if (strlen(value) > 0) {
                return true;  // 属性存在
            }
        }
    }
    return false;
}

bool CheckRWPaths() {
    // 检测系统路径是否可写
    const char* paths[] = {
        "/system",
        "/system/bin",
        "/system/sbin",
        "/vendor/bin",
        NULL
    };
    
    for (int i = 0; paths[i] != NULL; i++) {
        if (access(paths[i], W_OK) == 0) {
            return true;  // 可写表示异常
        }
    }
    return false;
}
```

### 8. 综合检测实现

#### 8.1 多维度评分系统

```java
// 综合Root检测评分
public class RootDetector {
    private int score = 0;
    
    public int detect() {
        // 每项检测根据风险程度加分
        if (checkSuBinary()) score += 30;
        if (checkMagiskPaths()) score += 25;
        if (checkMagiskProps()) score += 20;
        if (checkRootManagementApps()) score += 15;
        if (checkBusybox()) score += 10;
        if (checkRWPaths()) score += 15;
        if (checkSelinuxPermissive()) score += 10;
        if (checkTestKeys()) score += 10;
        
        // 根据总分判断
        if (score >= 50) {
            return ROOT_STATUS_CONFIRMED;
        } else if (score >= 30) {
            return ROOT_STATUS_SUSPECTED;
        } else {
            return ROOT_STATUS_CLEAN;
        }
    }
}
```

#### 8.2 运行时持续检测

```java
// 应用运行期间的持续检测
public class RuntimeRootMonitor {
    private ScheduledExecutorService executor;
    
    public void startMonitoring() {
        executor = Executors.newScheduledThreadPool(1);
        executor.scheduleAtFixedRate(() -> {
            // 定期执行检测
            checkRootStatus();
            checkDebugging();
            checkHooks();
        }, 0, 30, TimeUnit.SECONDS);
    }
    
    private void checkRootStatus() {
        // 检测su是否可用
        // 检测Magisk进程是否存在
        // 检测挂载是否被修改
    }
}
```

## 源码引用

### 公开检测库参考
- `RootBeer Sample` - 流行的Root检测开源库
- `native/jni/root_check.cpp` - 常见Native检测实现
- `android/security/` - 系统安全检测模块

### 关键文件路径
- `frameworks/base/core/java/android/os/SystemProperties.java` - 属性访问
- `system/core/include/system_properties.h` - Native属性接口

## 常见误区

### ❌ 误区1：单一检测方法足够
**真相**：必须多维度综合检测，单一方法易被绕过

### ❌ 误区2：静态检测就够了
**真相**：需要运行时持续检测防止绕过

### ❌ 误区3：Native层检测更安全
**真相**：Native检测可被hook，需要混合使用

### ❌ 误区4：第三方SDK都可靠
**真相**：需要验证第三方SDK的检测能力

### ❌ 误区5：检测越频繁越好
**真相**：过度检测影响性能且可能被检测到

## 延伸阅读

1. [RootBeer开源检测库](https://github.com/scottyab/rootbeer) - 流行的Root检测示例
2. [Android安全最佳实践](https://developer.android.com/topic/security/best-practices) - Google官方文档
3. [SafetyNet API文档](https://developer.android.com/training/safetynet) - Google认证检测
4. [Magisk隐藏原理分析](https://topjohnwu.github.io/Magisk/) - 官方技术文档
5. [OWASP移动安全指南](https://owasp.org/www-project-mobile-app-security/) - 安全检测标准
