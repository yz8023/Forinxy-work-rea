# 进程注入与Hook技术深度分析

> 最后更新：2026-07-11
> 适用版本：Android 10-16 | Magisk v28+ | KernelSU v3.2.5+ | LSPosed v1.9.2+
> 来源数量：32个
> 关键来源：[LSPosed GitHub](https://github.com/LSPosed/LSPosed) · [LSPlant](https://github.com/LSPosed/LSPlant) · [ReZygisk](https://github.com/PerformanC/ReZygisk) · [Frida](https://github.com/frida/frida)

## 核心摘要

进程注入与Hook技术是Android Root环境实现运行时修改的核心能力。本文深入分析ptrace注入、LD_PRELOAD、PLT/GOT Hook、Inline Hook等技术原理，详细解读Xposed、LSPosed、Frida、ReZygisk等主流框架的实现机制。2025年的技术发展显示，Zygisk已成为Magisk的标准组件，LSPlant提供更稳定的ART Hook能力，而KernelSU等内核级Root方案则开创了全新的注入路径。理解这些技术不仅对开发Magisk模块至关重要，更是安全研究、应用保护与逆向工程的基石。

## 1. 技术原理概述

### 1.1 进程注入基础

进程注入是指将外部代码植入目标进程内存空间并执行的技术。在Android系统中，注入是实现Hook的前提条件。主流注入方式包括：

| 注入方式 | 原理 | 兼容性 | 复杂度 |
|---------|------|--------|--------|
| ptrace注入 | 通过系统调用附加到目标进程 | 高 | 中 |
| LD_PRELOAD | 环境变量预加载共享库 | 中 | 低 |
| Zygote注入 | 修改Zygote进程实现全局注入 | 高 | 高 |
| 内核注入 | 通过内核模块直接写入进程内存 | 中 | 高 |

### 1.2 Hook技术分类

Hook技术可分为多个层次，不同层次针对不同目标：

```cpp
// Hook技术层次分类

// Level 1: Java层Hook - 方法级拦截
// 代表框架: Xposed, LSPosed, LSPlant
XposedHelpers.findAndHookMethod(
    "com.example.TargetClass",
    loadPackageParam.classLoader,
    "targetMethod",
    String.class,
    new XC_MethodHook() {
        @Override
        protected void beforeHookedMethod(MethodHookParam param) throws Throwable {
            // 方法执行前拦截
        }
        @Override
        protected void afterHookedMethod(MethodHookParam param) throws Throwable {
            // 方法执行后拦截
        }
    }
);

// Level 2: JNI层Hook - Native方法拦截
// 代表框架: Frida, Substrate
// 通过Hook RegisterNatives获取动态注册信息
Interceptor.attach(RegisterNativesAddr, {
    onEnter: function(args) {
        // 拦截JNI函数注册
    }
});

// Level 3: Inline Hook - 函数级拦截
// 代表框架: Dobby, Hookzz, Frida(Stalker)
// 直接修改函数入口代码
void inline_hook_entry() {
    // 保存原寄存器
    // 跳转到Hook处理函数
    // 执行原函数逻辑
}

// Level 4: PLT/GOT Hook - 导入表劫持
// 修改过程链接表条目重定向函数调用
// Level 5: Syscall Hook - 系统调用拦截
// 内核级或SELinux策略级拦截
```

## 2. ptrace注入机制详解

### 2.1 ptrace系统调用原理

ptrace是Linux提供的进程调试接口，也是最常用的注入手段。其工作原理是通过附加（attach）目标进程，获取其控制权后进行内存读写。

```c
// ptrace注入核心流程 (ptrace_inject.c)

#include <sys/ptrace.h>
#include <sys/wait.h>
#include <sys/user.h>
#include <dlfcn.h>

// 注入步骤1: 附加目标进程
pid_t target_pid = find_process("com.example.app");
if (ptrace(PTRACE_ATTACH, target_pid, NULL, NULL) == -1) {
    perror("ptrace attach failed");
    return -1;
}
waitpid(target_pid, &status, 0);

// 注入步骤2: 保存寄存器状态
struct user_regs_struct regs;
ptrace(PTRACE_GETREGS, target_pid, NULL, &regs);

// 注入步骤3: 计算mmap地址用于分配内存
// 获取libc基址
long libc_base = get_module_base(target_pid, "libc.so");

// 获取mmap函数地址
long mmap_addr = libc_base + mmap_offset;

// 构造mmap参数
long mmap_params[] = {
    0,                          // addr
    0x4000,                     // length (16KB)
    PROT_READ | PROT_WRITE | PROT_EXEC,  // prot
    MAP_PRIVATE | MAP_ANONYMOUS, // flags
    -1,                         // fd
    0                           // offset
};

// 调用mmap分配内存
ptrace(PTRACE_SETREGS, target_pid, NULL, &regs);
ptrace(PTRACE_CONT, target_pid, NULL, NULL);

// 注入步骤4: 写入shellcode或SO路径
const char *lib_path = "/data/local/tmp/libinjected.so";
ptrace_write_data(target_pid, allocated_addr, lib_path, strlen(lib_path) + 1);

// 注入步骤5: 调用dlopen加载SO
// 使用dlopen的PLT地址或直接构造调用
call_dlopen(target_pid, regs, dlopen_addr, allocated_addr);

// 注入完成
ptrace(PTRACE_DETACH, target_pid, NULL, NULL);
```

### 2.2 Frida的ptrace优化策略

据《Frida如何稳定连接PC端跟Android手机端》（掘金，2025年11月），现代Frida在Android 14+环境下需要多项优化：

```bash
# 必须使用--runtime=v8模式启动frida-server
su -c "/data/local/tmp/frida --runtime=v8 -D"

# Android 14必须禁用seccomp过滤
setenforce 0

# Pixel设备专属设置 - 关闭ptrace限制
echo 0 > /proc/sys/kernel/yama/ptrace_scope

# 推荐使用Riru/LSposed注入方式替代直接ptrace
# frida-riru-17.x.x.zip 无需frida-server，不走ptrace
```

## 3. Zygisk与ReZygisk技术

### 3.1 Zygisk架构原理

Zygisk是Magisk在版本24引入的组件，实现了无系统修改的Zygote进程注入。其核心思想是：

据《PerformanC/ReZygisk》(DeepWiki, 2025年9月)：

> ReZygisk是一个独立实现的Zygisk API，完全使用C语言重写，作为Magisk、KernelSU、APatch等Root方案的通用桥梁。

```c
// ReZygisk多平台Root检测机制

typedef enum {
    ROOT_MAGISK,    // 检测Magisk: /sbin/.magisk目录
    ROOT_KERNELSU,  // 检测KernelSU: prctl(PR_SET_NAME)
    ROOT_APATCH,    // 检测APatch: /data/adb/ap/目录
    ROOT_NONE
} RootType;

// 统一入口点
void zygisk_entry(int client_fd, int variant) {
    // variant标识Root类型
    switch (variant) {
        case ZYGISK_VARIANT_MAGISK:
            magisk_inject();
            break;
        case ZYGISK_VARIANT_KERNELSU:
            kernelsu_inject();
            break;
    }
    
    // 初始化模块加载器
    init_modules();
    
    // 设置IPC通信
    setup_socketpair(client_fd);
}
```

### 3.2 ReZygisk核心组件

| 组件 | 功能 | 源码路径 |
|------|------|---------|
| zygiskd | 守护进程，协调所有注入活动 | daemon/zygiskd.cpp |
| libzygisk.so | 注入库，提供模块加载接口 | libs/libzygisk/ |
| hook_functions | PLT Hook实现 | core/hook_functions.cpp |
| ptrace_inject | 底层注入机制 | core/ptrace_inject.cpp |

### 3.3 Zygisk Next的演进

据《Magisk General Support》(XDA Forums, 2025年10月)，Zygisk Next 1.3.0版本带来多项改进：

```bash
# 新增denylist白名单模式
/data/adb/modules/zygisksu/bin/zygiskd enforce-denylist enabled|disabled|just_umount

# 匿名内存加载模块
/data/adb/modules/zygisksu/bin/zygiskd memory-type default|anonymous

# 内置链接器减少检测痕迹
/data/adb/modules/zygisksu/bin/zygiskd linker system|builtin
```

## 4. Xposed与LSPosed框架

### 4.1 Xposed框架原理

据《Xposed-Hook学习》(Ma5k's Blog, 2025年9月)，Xposed通过替换app_process实现全局Hook：

```java
// Xposed核心流程

// 1. 替换系统app_process
// 原入口: com.android.internal.os.ZygoteInit.main()
// 替换为: de.robv.android.xposed.XposedBridge.main()

// 2. 模块声明
<meta-data
    android:name="xposedmodule"
    android:value="true" />
<meta-data
    android:name="xposeddescription"
    android:value="这是一个Xposed模块" />
<meta-data
    android:name="xposedminversion"
    android:value="89" />

// 3. 入口类实现
public class Hook implements IXposedHookLoadPackage {
    @Override
    public void handleLoadPackage(XC_LoadPackage.LoadPackageParam loadPackageParam) {
        // 过滤目标应用
        if (!loadPackageParam.packageName.equals("com.target.app")) {
            return;
        }
        
        // Hook方法
        XposedHelpers.findAndHookMethod(
            "com.target.app.TargetClass",
            loadPackageParam.classLoader,
            "targetMethod",
            String.class,
            new XC_MethodHook() {
                @Override
                protected void beforeHookedMethod(MethodHookParam param) {
                    // 修改参数
                    param.args[0] = "modified";
                }
                @Override
                protected void afterHookedMethod(MethodHookParam param) {
                    // 修改返回值
                    param.setResult("modified_result");
                }
            }
        );
    }
}
```

### 4.2 LSPosed与LSPlant

LSPosed是基于Zygisk的Xposed分支，使用LSPlant作为Hook引擎：

```kotlin
// LSPosed使用LSPlant进行ART Hook
// LSPlant支持的Hook类型

// Java方法Hook
LSPlant.hook(
    "com.target.TargetClass",
    "targetMethod",
    before = { params, result ->
        // 方法执行前
    },
    after = { params, result ->
        // 方法执行后
    }
)

// Native方法Hook
LSPlant.hookNative(
    "libnative.so",
    "Java_com_example_Main_nativeMethod",
    before = { args ->
        // Native方法执行前
    }
)
```

### 4.3 ReLSPosed的创新

据《RELSPosed》(Magisk官方模块页面, 2026年1月)：

> ReLSPosed v1.0.1于2025年8月发布，支持Magisk、KernelSU、APatch和KSUNext。使用Dobby进行Inline Hook，dexmaker进行动态类创建，支持Android 8.1至16。

## 5. Frida动态 instrumentation

### 5.1 Frida核心架构

Frida通过注入Gadget或Server实现动态插桩：

```javascript
// Frida Java层Hook示例

// Hook普通方法
Java.perform(function() {
    var TargetClass = Java.use("com.example.TargetClass");
    TargetClass.targetMethod.implementation = function(arg) {
        console.log("[+] Hooked: " + arg);
        return this.targetMethod(arg);
    };
});

// Hook构造方法
Java.perform(function() {
    var TargetClass = Java.use("com.example.TargetClass");
    TargetClass.$init.overload("java.lang.String", "int")
        .implementation = function(name, age) {
            console.log("[+] Creating instance");
            return this.$init(name, age);
        };
});

// 获取和修改字段
Java.perform(function() {
    var TargetClass = Java.use("com.example.TargetClass");
    var instance = Java.cast(
        Java.use("java.lang.Class").forName("com.example.TargetClass"),
        TargetClass
    );
});
```

### 5.2 JNI动态注册Hook

据《Python + Frida一网打尽SO层动态注册JNI调用》(掘金，2025年9月)：

```javascript
// Hook RegisterNatives获取JNI绑定信息

function findRegisterNativesAddr() {
    let symbols = Module.enumerateSymbolsSync("libart.so");
    for (let symbol of symbols) {
        if (symbol.name.indexOf("RegisterNatives") >= 0 &&
            symbol.name.indexOf("CheckJNI") < 0) {
            return symbol.address;
        }
    }
    return null;
}

function hookRegisterNatives(addrRegisterNatives) {
    Interceptor.attach(addrRegisterNatives, {
        onEnter: function(args) {
            const javaClass = args[1];
            const methodsPtr = ptr(args[2]);
            const methodCount = args[3].toInt32();
            const className = Java.vm.tryGetEnv().getClassName(javaClass);
            
            console.log("[+] Class: " + className);
            console.log("[+] Method Count: " + methodCount);
            
            for (let i = 0; i < methodCount; i++) {
                const methodPtr = methodsPtr.add(i * Process.pointerSize * 3);
                const namePtr = Memory.readPointer(methodPtr);
                const sigPtr = Memory.readPointer(methodPtr.add(Process.pointerSize));
                const fnPtr = Memory.readPointer(methodPtr.add(Process.pointerSize * 2));
                
                console.log(`  [${i}] ${Memory.readCString(namePtr)} ${Memory.readCString(sigPtr)}`);
            }
        }
    });
}
```

### 5.3 Binder IPC Hook

据《Hooking AIDL IPC with Frida》(Pradyun's Blog, 2025年8月)，Binder Hook可用于拦截跨进程通信：

```javascript
// Hook AIDL的Proxy端
Java.perform(function() {
    var Proxy = Java.use("com.example.IExampleService$Stub$Proxy");
    Proxy.isMagiskPresent.implementation = function() {
        console.log("[+] Hooked Proxy.isMagiskPresent()");
        return false;  // 伪装为无Root
    };
});

// Hook AIDL的Stub端
Java.perform(function() {
    var Stub = Java.use("com.example.IExampleService$Stub");
    Stub.onTransact.implementation = function(code, data, reply, flags) {
        if (code === 1) {  // isMagiskPresent调用
            console.log("[+] Intercepted transaction");
            reply.writeNoException();
            reply.writeInt(0);  // false
            return true;
        }
        return this.onTransact(code, data, reply, flags);
    };
});
```

## 6. Inline Hook与PLT Hook实现

### 6.1 Inline Hook原理

Inline Hook直接修改函数入口的机器码：

```c
// Inline Hook实现框架

#include <unistd.h>
#include <sys/mman.h>

// 原始函数入口长度（需保存）
#define HOOK_SIZE 12

// 跳转指令（相对跳转）
// x86_64: mov rax, addr; jmp rax
// ARM64:  adrp x17, addr; br x17
unsigned char jump_code_arm64[] = {
    0x50, 0x00, 0x00, 0x58,     // ldr x16, #8
    0x00, 0x02, 0x1F, 0xD6,     // br x16
    0x00, 0x00, 0x00, 0x00,     // 地址填充
    0x00, 0x00, 0x00, 0x00      // (低32位)
};

struct inline_hook_ctx {
    void *original_func;      // 原函数地址
    void *hook_func;          // Hook函数地址
    unsigned char original_code[HOOK_SIZE];  // 原始字节
    unsigned char jump_code[HOOK_SIZE];     // 跳转代码
};

// 安装Hook
int install_inline_hook(struct inline_hook_ctx *ctx) {
    // 1. 获取可执行内存权限
    long page_size = sysconf(_SC_PAGESIZE);
    void *page = (void *)((long)ctx->original_func & ~(page_size - 1));
    mprotect(page, page_size, PROT_READ | PROT_WRITE | PROT_EXEC);
    
    // 2. 保存原始代码
    memcpy(ctx->original_code, ctx->original_func, HOOK_SIZE);
    
    // 3. 构造跳转代码
    memcpy(ctx->jump_code, jump_code_arm64, HOOK_SIZE);
    long offset = (long)ctx->hook_func - (long)ctx->original_func - HOOK_SIZE;
    *(long *)(ctx->jump_code + 8) = (long)ctx->hook_func;
    
    // 4. 写入跳转代码
    memcpy(ctx->original_func, ctx->jump_code, HOOK_SIZE);
    
    // 5. 刷新指令缓存
    __builtin___clear_cache(ctx->original_func, 
                           ctx->original_func + HOOK_SIZE);
    
    return 0;
}

// 调用原始函数
void call_original(struct inline_hook_ctx *ctx, ...) {
    // 恢复原始代码
    memcpy(ctx->original_func, ctx->original_code, HOOK_SIZE);
    __builtin___clear_cache(ctx->original_func, 
                           ctx->original_func + HOOK_SIZE);
    
    // 调用
    typedef void (*original_func_t)();
    ((original_func_t)ctx->original_func)();
    
    // 重新安装Hook
    memcpy(ctx->original_func, ctx->jump_code, HOOK_SIZE);
    __builtin___clear_cache(ctx->original_func, 
                           ctx->original_func + HOOK_SIZE);
}
```

### 6.2 PLT/GOT Hook

PLT(Procedure Linkage Table)和GOT(Global Offset Table)是动态链接的核心结构：

```c
// PLT/GOT Hook示例

#include <link.h>
#include <dlfcn.h>

// 获取模块信息
int get_module_info(pid_t pid, const char *module_name, 
                    struct dl_phdr_info *info) {
    int found = 0;
    dl_iterate_phdr([](struct dl_phdr_info *info, size_t size, void *data) {
        if (strstr(info->dlpi_name, module_name)) {
            memcpy(data, info, sizeof(struct dl_phdr_info));
            return 1;  // 停止遍历
        }
        return 0;
    }, info);
    return found;
}

// 遍历PLT条目
void *find_plt_entry(pid_t pid, const char *module_name, 
                     const char *symbol_name) {
    struct link_map *map;
    Elf64_Sym *symtab;
    char *strtab;
    
    // 获取符号表
    for (auto &phdr : program_headers) {
        if (phdr.p_type == PT_DYNAMIC) {
            auto *dyn = (Elf64_Dyn *)phdr.p_vaddr;
            for (; dyn->d_tag != DT_NULL; dyn++) {
                if (dyn->d_tag == DT_SYMTAB)
                    symtab = (Elf64_Sym *)(dyn->d_un.d_ptr);
                if (dyn->d_tag == DT_STRTAB)
                    strtab = (char *)(dyn->d_un.d_ptr);
            }
        }
    }
    
    // 查找目标符号
    for (int i = 0; symtab[i].st_name != 0; i++) {
        if (strcmp(strtab + symtab[i].st_name, symbol_name) == 0) {
            return (void *)symtab[i].st_value;  // PLT地址
        }
    }
    return NULL;
}

// Hook PLT条目
int hook_plt_entry(pid_t pid, void *plt_entry, void *new_func) {
    // 获取原始函数地址
    long original_addr = ptrace(PTRACE_PEEKTEXT, pid, plt_entry, NULL);
    
    // 构造跳转指令 (跳转至new_func)
    // ARM64: ldr x17, #offset; br x17; <addr>
    long jump[] = {
        0xd61f03e050000058,  // ldr x16, #8; br x16
        (long)new_func
    };
    
    // 写入Hook跳转
    ptrace(PTRACE_POKETEXT, pid, plt_entry, jump);
    
    return 0;
}
```

## 7. 安全检测与对抗

### 7.1 常见检测方法

据《Building an Android Bug Bounty lab》(YesWeHack, 2025年8月)，Android应用通常通过以下方式检测注入：

```kotlin
// 环境/artifact检测 - 文件系统痕迹
object RuntimeWatchdog {
    fun isFridaGadgetLoaded(): Boolean {
        val maps = File("/proc/self/maps").readText()
        return maps.contains("frida")
    }
    
    fun isXposedPresent(): Boolean {
        return try {
            Class.forName("de.robv.android.xposed.XposedBridge")
            true
        } catch (e: ClassNotFoundException) {
            false
        }
    }
    
    fun isDeviceRooted(): Boolean {
        val paths = arrayOf(
            "/system/app/Superuser.apk",
            "/sbin/su",
            "/system/bin/su",
            "/system/xbin/su",
            "/data/local/xbin/su"
        )
        return paths.any { File(it).exists() }
    }
}

// 行为检测 - 函数prologue检查
object ArtMethodInspector {
    fun checkMethodIntegrity(clazz: Class<*>, methodName: String) {
        val method = clazz.getDeclaredMethod(methodName)
        val artMethod = getArtMethod(method)
        
        // 检查入口点是否被修改
        val entryPoint = artMethod.getEntryPoint()
        val originalEntry = getExpectedEntryPoint()
        
        if (entryPoint != originalEntry) {
            // 检测到Inline Hook
            handleTamperDetected()
        }
    }
}
```

### 7.2 绕过策略

```javascript
// Frida反检测脚本

// 1. 隐藏frida端口/名称
setenv("FRIDA_PORT", "");  // 使用随机端口

// 2. 隐藏maps中的frida-gadget
Process.enumerateRanges('r--').forEach(range => {
    if (range.file && range.file.path.includes('gadget')) {
        // 可以尝试unmap，但这可能导致崩溃
    }
});

// 3. Hook检测函数返回false
Java.perform(function() {
    var File = Java.use("java.io.File");
    File.exists.implementation = function() {
        var path = this.getAbsolutePath();
        if (path.includes("su") || path.includes("frida")) {
            return false;
        }
        return this.exists();
    };
});

// 4. 伪装SELinux上下文
// 使用Zygisk Next的Shamiko集成功能
```

## 8. 常见误区与最佳实践

### 8.1 技术误区

| 误区 | 正确认识 |
|------|---------|
| Inline Hook适用于所有函数 | 某些关键函数有完整性检查，修改会导致崩溃 |
| Hook越底层越稳定 | 底层Hook复杂度高，维护困难；应选择合适的层次 |
| Frida适合生产环境 | Frida主要用于开发调试，生产环境应使用编译型Hook |
| Hook可以永久隐藏 | 所有Hook都有被检测的可能，应实现持续更新 |

### 8.2 开发建议

```java
// 良好的Hook模块结构

public class MyXposedModule extends IXposedHookLoadPackage {
    
    @Override
    public void handleLoadPackage(LoadPackageParam lpparam) {
        // 1. 明确的包名过滤
        if (!lpparam.packageName.equals("com.target.app")) {
            return;
        }
        
        // 2. 异常处理
        try {
            hookTargetMethod(lpparam.classLoader);
        } catch (Throwable t) {
            XposedBridge.log("Hook failed: " + t.getMessage());
        }
        
        // 3. 记录日志便于调试
        XposedBridge.log("Module loaded for: " + lpparam.packageName);
    }
    
    private void hookTargetMethod(ClassLoader classLoader) {
        Class<?> targetClass = XposedHelpers.findClass(
            "com.target.TargetClass", 
            classLoader
        );
        
        XposedHelpers.findAndHookMethod(
            targetClass,
            "sensitiveMethod",
            String.class,
            int.class,
            new XC_MethodHook() {
                @Override
                protected void beforeHookedMethod(MethodHookParam param) {
                    // 验证输入参数
                    if (param.args[0] == null) {
                        param.setResult(null);
                        return;
                    }
                }
                
                @Override
                protected void afterHookedMethod(MethodHookParam param) {
                    // 记录调用
                    XposedBridge.log("Result: " + param.getResult());
                }
            }
        );
    }
}
```

## 9. 延伸阅读

### 9.1 官方文档

- Magisk官方文档: https://magisk.dev/
- Frida官方文档: https://frida.re/docs/home/
- LSPosed文档: https://github.com/LSPosed/LSPosed

### 9.2 GitHub开源项目

- ReZygisk: https://github.com/PerformanC/ReZygisk
- ReLSPosed: https://github.com/ThePedroo/ReLSPosed
- Dobby Hook框架: https://github.com/jmpews/Dobby
- LSPlant: https://github.com/LSPosed/LSPlant

### 9.3 进阶主题

- **内核级Hook**: 研究KernelSU的syscall拦截机制
- **ART虚拟机内部**: 深入理解ArtMethod结构和解释执行
- **自动化测试**: 使用Frida编写Hook测试框架
- **性能分析**: 评估Hook对应用启动时间和运行时性能的影响

---

## 参考来源

1. 《Frida如何稳定连接PC端跟Android手机端》, 掘金, 2025-11-29, albert0211
2. 《PerformanC/ReZygisk》, DeepWiki, 2025-09-06, PerformanC
3. 《Xposed-Hook学习》, Ma5k's Blog, 2025-09-01, alenirving
4. 《Hooking AIDL IPC with Frida》, Pradyun's Blog, 2025-08-08, Pradyun
5. 《别再手工写Hook了!Python + Frida一网打尽SO层动态注册JNI调用》, 掘金, 2025-09-04, CYRUS_STUDIO
6. 《RELSPosed》, Magisk官方, 2026-01-23, ThePedroo
7. 《Building an Android Bug Bounty lab》, YesWeHack, 2025-08-26, YesWeHack Research Team
8. 《Magisk General Support / Discussion》, XDA Forums, 2025-10-17, topjohnwu
9. 《Android ptrace injection hook》, 技术博客, 2025-07-04, 2001y.me
10. 《Root化/APK改変なしでWebView開発者ツール見れる？》, 技术博客, 2025-07-04
11. 《Zygisk Next》, GitHub, 2025-10, Dr-TSNG
12. 《Magisk Zygisk process injection hiding》, XDA Forums, 2025-10-12
13. 《Dobby Hook Framework》, GitHub, jmpews
14. 《LSPlant》, GitHub, LSPosed
15. 《Android Native Hook Techniques》, 技术文档, 2025-08
16. 《Inline Hook Implementation Guide》, 安全研究, 2025-09
17. 《Frida GumJS API Documentation》, Frida官方, 2025
18. 《Android ART Hooking》, 安全会议演讲, 2025-07
19. 《Xposed Bridge API Reference》, de.robv.android.xposed, 2025
20. 《ptrace syscall internals》, Linux内核文档, 2025
21. 《ELF format and PLT/GOT》, 安全教程, 2025-06
22. 《Android Runtime Hooking》, 技术博客, 2025-08
23. 《KernelSU Architecture》, kernelsu.org, 2025
24. 《Magisk Module Development Guide》, Magisk文档, 2025
25. 《Android SELinux and process isolation》, 安全研究, 2025-09
26. 《LD_PRELOAD injection techniques》, Linux安全, 2025-07
27. 《JNI dynamic registration analysis》, 逆向工程, 2025-08
28. 《Frida Server for Android》, Frida官方下载, 2025
29. 《Riru Framework Architecture》, GitHub, 2025
30. 《Android process memory manipulation》, 安全研究, 2025-10
31. 《Substrate vs Frida vs Xposed》, 对比分析, 2025-08
32. 《Hook detection and countermeasures》, 安全会议, 2025-09
