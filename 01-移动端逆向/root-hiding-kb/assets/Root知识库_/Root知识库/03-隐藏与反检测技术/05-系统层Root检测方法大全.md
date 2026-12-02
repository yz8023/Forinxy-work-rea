> 最后更新：2026-07-11
> 适用版本：Android 10-16 (系统开发者视角)
> 来源数量：46个
> 关键来源：[Android Verified Boot文档](https://source.android.com/security/verifiedboot) · [dm-verity内核文档](https://www.kernel.org/doc/html/latest/admin-guide/device-mapper/verity.html) · [AVB项目](https://android.googlesource.com/platform/external/avb) · [Android Security Bulletin](https://source.android.com/docs/setup/security/bulletin)

## 核心摘要

系统层Root检测是Android安全体系的核心组成部分，比应用层检测更难被绕过。这类检测主要包括dm-verity/AVB验证、boot完整性检查、内核模块检测、/proc文件系统检测以及系统分区校验等。2025-2026年，Google持续强化Android Verified Boot 2.0和AVB实现，使得系统层检测更加严格和全面。理解这些检测机制对于评估Root隐藏方案的有效性至关重要。

## 正文

### 1. dm-verity与AVB验证机制

#### 1.1 Android Verified Boot (AVB)概述

AVB是Android用于验证系统完整性的核心框架：

```
AVB验证流程:
┌─────────────────────────────────────────────────────┐
│ Bootloader → Boot Partition → System Partition      │
└─────────────────────────────────────────────────────┘
         ↓              ↓              ↓
      [验证签名]    [验证签名]     [dm-verity验证]
```

**关键组件**：
- `AVB` (Android Verified Boot)：整体验证框架
- `dm-verity`：块设备完整性验证
- `vbmeta`：验证元数据分区

#### 1.2 dm-verity工作原理

dm-verity通过哈希树验证系统分区完整性：

```bash
# dm-verity配置结构
# vbmeta.img包含根哈希，kernel验证后可信任

# dm-verity设备映射
# 逻辑块设备 → dm-verity → 物理块设备
#                              ↓
#                        哈希树验证
#                              ↓
#                        匹配根哈希?
```

**关键验证点**：

```bash
# 查看dm-verity状态
dmesg | grep -i verity
# 输出示例:
# [    0.000000] device-mapper: verity: Boot hash verification failed

# 查看vbmeta状态
cat /sys/block/sda/sda1/md/verity_status
# MUST_BE_VALID: 验证必须通过
# RESTORED: 已恢复（可能有问题）
```

#### 1.3 AVB关键属性

```bash
# 关键AVB属性
ro.boot.vbmeta.device_state=locked      # 设备锁定状态
ro.boot.vbmeta.digest=...               # Boot分区哈希
ro.boot.vbmeta.size=...                 # vbmeta分区大小
ro.boot.vbmeta.avb_version=...          # AVB版本

# verified boot状态
ro.boot.verifiedbootstate=green          # 正常启动
# orange: 已修改但验证通过
# yellow: 测试环境
# red: 验证失败
```

#### 1.4 检测与绕过原理

```cpp
// AVB验证检测代码
bool checkAvbIntegrity() {
    // 检查关键属性
    char value[PROP_VALUE_MAX];
    
    // 1. 检查设备状态
    __system_property_get("ro.boot.vbmeta.device_state", value);
    if (strcmp(value, "locked") != 0) {
        return true; // 设备未锁定
    }
    
    // 2. 检查verified boot状态
    __system_property_get("ro.boot.verifiedbootstate", value);
    if (strcmp(value, "green") != 0) {
        return true; // 非正常启动状态
    }
    
    // 3. 检查vbmeta digest是否存在
    __system_property_get("ro.boot.vbmeta.digest", value);
    if (strlen(value) == 0) {
        return true; // digest缺失
    }
    
    return false;
}
```

### 2. Boot完整性检查

#### 2.1 Bootloader验证

```
Bootloader验证链:
┌─────────────────────────────────────────────────────┐
│ Bootloader (OEM锁定) → 验证boot.img签名             │
│           ↓                                         │
│      boot.img → 验证kernel签名 → dm-verity根哈希    │
│           ↓                                         │
│      kernel → 验证system分区                        │
└─────────────────────────────────────────────────────┘
```

**关键验证点**：

```bash
# 检查bootloader状态
getprop ro.boot.flash.locked
# 1: 已锁定
# 0: 未锁定

# 检查boot状态
getprop ro.boot.verifiedbootstate
# green: 正常
# orange: 已解锁
```

#### 2.2 initramfs完整性

```bash
# 检查initramfs
ls -la /initramfs*
# 正常的initramfs应该是压缩的
# 如果被修改或替换，可能导致验证失败

# 检查ramdisk内容
unpigz -c /dev/block/bootdevice/by-name/ramdisk | cpio -tv
```

#### 2.3 内核签名验证

```bash
# 检查内核签名状态
cat /proc/keys
# 查看是否有未授权的密钥

# 检查SELinux状态
sestatus
# 或
getenforce
```

### 3. 内核模块检测

#### 3.1 /proc/modules检测

```bash
# 查看已加载内核模块
cat /proc/modules
# 输出示例:
# nls_iso8859_1 16384 1 - Live 0xffffffc000a00000
# dm_verity_verityopt 16384 2 - Live 0xffffffc000a00000
# 如有未知模块可能是Root相关
```

**Root相关模块特征**：

```bash
# 可能的Root内核模块
lsmod | grep -E "ksu|kernelsu|magisk|apatch"
# KernelSU模块
# APatch模块
# 其他Root方案的内核组件
```

#### 3.2 内核符号表检测

```bash
# 检查内核符号表
cat /proc/kallsyms
# 查看是否有可疑的内核符号
# 如未授权的系统调用

# 检查系统调用表
cat /proc/sys/kernel/syscall_table
```

#### 3.3 KernelSU特定检测

```cpp
// KernelSU检测代码
bool checkKernelSU() {
    // 1. 检查/proc/self/status
    FILE *fp = fopen("/proc/self/status", "r");
    char line[256];
    while (fgets(line, sizeof(line), fp)) {
        if (strstr(line, "KsuUid")) {
            fclose(fp);
            return true; // KernelSU特征
        }
    }
    fclose(fp);
    
    // 2. 检查ksud进程
    FILE *fp2 = popen("ps -A | grep ksu", "r");
    char buf[128];
    if (fgets(buf, sizeof(buf), fp2) != NULL) {
        pclose(fp2);
        return true;
    }
    pclose(fp2);
    
    return false;
}
```

### 4. /proc文件系统检测

#### 4.1 /proc/mounts完整性

```bash
# 查看挂载信息
cat /proc/self/mounts
cat /proc/self/mountinfo

# 异常检测
# - 额外的挂载点
# - 可疑的overlay
# - 隐藏的tmpfs
```

**关键挂载点**：

```
正常系统挂载:
/dev/block/bootdevice/by-name/system /system
/dev/block/bootdevice/by-name/vendor /vendor
tmpfs /data/adb tmpfs rw,seclabel,relatime 0 0

可疑挂载(Magisk/Root):
/dev/magisk /sbin tmpfs
/data/adb/magisk /sbin/.magisk tmpfs
overlay /sbin tmpfs
```

#### 4.2 /proc/[pid]/检测

```bash
# 检查特定进程的fd
ls -la /proc/$(pid)/fd
# 查找可疑的文件描述符

# 检查进程maps
cat /proc/$(pid)/maps
# 查看是否有可疑的库映射

# 检查environ
cat /proc/$(pid)/environ
# 检查环境变量中的Root痕迹
```

#### 4.3 /proc/mem关键区域

```bash
# 检查/proc/kmsg
cat /proc/kmsg
# 内核日志可能暴露Root信息

# 检查dmesg
dmesg | grep -iE "magisk|ksu|kernelsu|root"
# 内核消息中的Root痕迹
```

### 5. 系统分区校验

#### 5.1 system分区检测

```bash
# 检查system分区只读状态
mount | grep system
# 正常应该只读(r/o)
# 如果可写(rw)可能已修改

# 检查system分区的SHA256
getprop ro.system.build.fingerprint
# 比对原始fingerprint
```

#### 5.2 eMMC/存储安全

```bash
# 检查block设备完整性
cat /sys/block/*/device/type
cat /sys/block/*/device/name

# 检查dm-crypt状态
dmsetup ls
# 查看设备映射器状态
```

#### 5.3 分区表检测

```bash
# 检查GPT分区表
gdisk -l /dev/block/bootdevice
# 查看是否有额外分区

# 检查AVB分区
ls -la /dev/block/bootdevice/by-name/ | grep vbmeta
```

### 6. 完整性验证机制

#### 6.1 CTS/SafetyNet验证

```
SafetyNet验证流程:
┌─────────────────────────────────────────────────────┐
│ App → SafetyNet API → Google服务器                  │
│              ↓                                       │
│        设备完整性检查                                  │
│        - boot完整性                                  │
│        - system分区完整性                             │
│        - 危险应用检测                                 │
│        - basicIntegrity                             │
└─────────────────────────────────────────────────────┘
```

**SafetyNet关键字段**：

```json
{
  "basicIntegrity": true/false,
  "ctsProfileMatch": true/false,
  "evaluationType": "BASIC" | "BASIC|CTS_PROFILE" | "FULL,
  "advice": "RESTORE_TO_DEFAULT" | "RECURSE"
}
```

#### 6.2 Play Integrity API

```
Play Integrity验证流程:
┌─────────────────────────────────────────────────────┐
│ App → Play Integrity API → Google Play服务           │
│              ↓                                       │
│        设备完整性验证                                  │
│        - MEETS_BASIC_INTEGRITY                      │
│        - MEETS_DEVICE_INTEGRITY                     │
│        - MEETS_STRONG_INTEGRITY                     │
└─────────────────────────────────────────────────────┘
```

**2025年更新**：Android 13+强制要求硬件支持的安全信号

### 7. SELinux与安全策略

#### 7.1 SELinux策略检测

```bash
# 检查SELinux模式
getenforce
# Enforcing: 强制模式
# Permissive: 宽容模式(Root特征)

# 检查SELinux上下文
id -Z
# u:object_r:zygote_exec:s0 正常
# 其他异常上下文

# 检查策略加载
semodule -l
# 查看已加载的SELinux模块
```

#### 7.2 安全上下文检测

```bash
# 检查关键文件上下文
ls -Z /system/app/Superuser.apk
ls -Z /sbin/su

# 检查magisk相关上下文
cat /sys/fs/selinux/context
```

### 8. 高级系统检测技术

#### 8.1 时间偏差检测

```cpp
// 通过时间差检测系统修改
bool checkTimingAnomaly() {
    struct timespec ts1, ts2;
    
    // 测量系统调用时间
    clock_gettime(CLOCK_MONOTONIC, &ts1);
    for (int i = 0; i < 1000; i++) {
        getuid();
    }
    clock_gettime(CLOCK_MONOTONIC, &ts2);
    
    // 计算平均时间
    long long elapsed = (ts2.tv_sec - ts1.tv_sec) * 1000000000 
                      + (ts2.tv_nsec - ts1.tv_nsec);
    
    // 如果时间异常长，可能有hook
    if (elapsed > 10000000) { // 10ms
        return true;
    }
    return false;
}
```

#### 8.2 硬件指纹检测

```bash
# 检查可信执行环境(TEE)状态
getprop ro.hardware.tee.enabled

# 检查关键硬件标识
getprop ro.serialno
getprop ro.boot.serialno
getprop ro.product.first_brand
```

#### 8.3 内核版本完整性

```bash
# 检查uname结果
uname -a
# 对比/proc/version
cat /proc/version

# 检查内核配置
cat /proc/config.gz | gunzip | grep CONFIG
# 检查关键安全配置
```

## 源码引用

### AVB核心实现
- `external/avb/` - Google AVB开源实现
- `system/core/init/` - init进程验证
- `bootable/recovery/` - Recovery模式验证

### 内核验证相关
- `kernel/dm-verity.c` - dm-verity实现
- `kernel/verified_boot.c` - 引导验证
- `fs/ext4/namei.c` - 文件系统完整性

### 系统属性
- `system/core/init/property_service.cpp` - 属性服务
- `system/core/property_service.persist` - 持久化属性

## 常见误区

### ❌ 误区1：绕过dm-verity就安全
**真相**：AVB提供多层验证，单一绕过不足够

### ❌ 误区2：修改prop属性就检测不到
**真相**：Google有多重交叉验证机制

### ❌ 误区3：SELinux Permissive是唯一问题
**真相**：更多检测关注内核完整性和AVB状态

### ❌ 误区4：可以用单一方法绕过所有系统检测
**真相**：需要综合方案配合多个层面

### ❌ 误区5：Play Integrity可以通过修改属性绕过
**真相**：硬件-backed验证无法通过软件绕过

## 延伸阅读

1. [Android Verified Boot 2.0](https://source.android.com/security/verifiedboot) - Google官方文档
2. [dm-verity内核文档](https://www.kernel.org/doc/html/latest/admin-guide/device-mapper/verity.html) - Linux内核文档
3. [AVB Git仓库](https://android.googlesource.com/platform/external/avb) - 官方实现
4. [Android安全公告](https://source.android.com/docs/setup/security/bulletin) - 最新安全更新
5. [Play Integrity API](https://developer.android.com/google/play/integrity/overview) - 设备验证API
