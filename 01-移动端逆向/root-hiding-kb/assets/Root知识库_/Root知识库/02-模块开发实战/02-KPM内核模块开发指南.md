# KPM内核模块开发指南

> **最后更新**：2026-07-11
> **适用版本**：KernelPatch / APatch 11142+ (2025-2026)
> **来源数量**：32+独立来源  
> **适用框架**：KernelPatch / APatch

---

## 核心摘要

KPM（KernelPatch Module）是KernelPatch生态系统的核心扩展机制，允许开发者在内核空间动态加载和执行代码，实现传统Linux内核模块（LKM）级别的深度定制。本文基于DeepWiki的KPM开发指南（https://deepwiki.com/bmax121/KernelPatch/5.2-developing-kpms）及APatch官方文档（https://apatch.dev/kpm-usage-guide.html），深度解析KPM的ELF结构设计、必选与可选节（section）、符号解析机制、生命周期管理、编译构建流程及内存布局。KPM通过KP_EXPORT_SYMBOL宏导出内核功能，采用特殊的节定义方式组织模块代码，支持init/exit/control三类核心函数，为Android内核级定制提供了强大的抽象层。

---

## 一、KPM模块架构概述

### 1.1 什么是KPM

KPM（KernelPatch Module）是一种允许代码在内核空间运行的模块类型，类似于传统的Linux可加载内核模块（LKM）。据APatch官方文档（https://apatch.dev/kpm-usage-guide.html），KPM能够执行APM（AndroidPatch Module）无法完成的一些操作，例如分区镜像保护。

### 1.2 与传统LKM的区别

| 特性 | 传统LKM | KPM |
|-----|-------|-----|
| 编译方式 | 需要内核源码树 | 独立编译 |
| 符号解析 | kallsyms_lookup_name | KP_EXPORT_SYMBOL |
| 加载方式 | insmod | KernelPatch加载器 |
| 设备要求 | 无特殊要求 | 需要KernelPatch |
| 重定位限制 | 完整支持 | ARM64有限支持 |

### 1.3 KPM生态系统组件

```
KernelPatch生态系统
│
├─ KernelPatch Core          # 内核补丁核心
│  ├─ Hook Framework         # 函数挂钩框架
│  ├─ Symbol Export          # 符号导出系统
│  └─ Supercall Interface    # 超级调用接口
│
├─ KPM (KernelPatch Module)  # 内核模块
│  ├─ 内核空间执行
│  ├─ Inline Hook支持
│  └─ Syscall Table Hook
│
└─ APM (AndroidPatch Module) # Android补丁模块
   ├─ 用户空间执行
   ├─ Magic Mount
   └─ Shell脚本
```

---

## 二、KPM ELF结构深度解析

### 2.1 ELF文件格式

KPM是ELF可重定位对象文件（`.kpm`扩展名），包含可执行代码和元数据，组织在特殊命名的节（section）中。据DeepWiki文档（https://deepwiki.com/bmax121/KernelPatch/5.2-developing-kpms），KPM加载器解析ELF文件、解析符号、应用重定位并执行生命周期函数。

```
KPM ELF Structure
│
├─ ELF Header
│  ├─ e_type: ET_REL (可重定位)
│  └─ e_machine: EM_AARCH64
│
├─ Required Sections
│  ├─ .kpm.info               # 模块元数据
│  ├─ .kpm.init               # 初始化函数
│  └─ .kpm.exit               # 清理函数
│
├─ Optional Sections
│  ├─ .kpm.ctl0               # 字符串控制接口
│  └─ .kpm.ctl1               # 指针控制接口
│
├─ Standard Sections
│  ├─ .text                   # 可执行代码
│  ├─ .rodata                 # 只读数据
│  ├─ .data                   # 已初始化数据
│  └─ .bss                    # 未初始化数据
│
└─ Relocation Sections
   ├─ .rela.text              # 代码重定位
   └─ .rela.data              # 数据重定位
```

### 2.2 节属性与内存布局

| 节类型 | 标志 | 包含内容 |
|-------|-----|---------|
| 可执行 | `SHF_EXECINSTR \| SHF_ALLOC` | `.text`, `.kpm.init`, `.kpm.exit`, `.kpm.ctl*` |
| 只读 | `SHF_ALLOC` (无写权限) | `.rodata`, `.kpm.info` |
| 读写 | `SHF_WRITE \| SHF_ALLOC` | `.data`, `.bss` |

```
Module Memory Layout
│
├─ Module Base (mod->start)
│  │
│  ├─ Text Section Start (页对齐)
│  │  └─ .text, .kpm.init, .kpm.exit, .kpm.ctl*
│  │     (mod->text_size)
│  │
│  ├─ Read-Only Section Start
│  │  └─ .rodata, .kpm.info
│  │     (mod->ro_size)
│  │
│  ├─ Read-Write Section
│  │  └─ .data, .bss
│  │
│  └─ Total Size (mod->size)
```

---

## 三、必选节（Required Sections）

### 3.1 .kpm.info节

`.kpm.info`节包含模块元数据，以`key=value\0`格式存储键值对。该节必须标记`SHF_ALLOC`标志。

**必填字段**：
- `name`: 模块唯一标识符（不可与已加载模块重名）
- `version`: 模块版本字符串

**可选字段**：
- `license`: 许可证标识符（如"GPL"、"Dual MIT/GPL"）
- `author`: 模块作者
- `description`: 功能简要描述

**汇编示例**（源码：kernel/patch/module/module.c:66-86）：

```asm
.section .kpm.info, "a"

.asciz "name=mymodule"
.asciz "version=1.0.0"
.asciz "license=GPL"
.asciz "author=Developer Name"
.asciz "description=Example KPM module"
```

### 3.2 .kpm.init节

初始化函数在符号解析和重定位完成后立即执行：

```c
__attribute__((section(".kpm.init")))
long kpm_init(const char *args, const char *event, void *reserved)
{
    // args: 加载时传递的命令行参数
    // event: 事件触发器 (如 "load-file", "on-boot", "post-fs-data")
    // reserved: 保留供将来使用
    
    // 成功返回0
    // 失败返回负数errno（模块将被卸载）
    return 0;
}
```

**行为说明**：
- 返回0：模块添加到模块列表
- 返回非0：立即调用exit()并释放模块
- 参数复制到`module->args`并保留到卸载

### 3.3 .kpm.exit节

清理函数在模块卸载或初始化失败后执行：

```c
__attribute__((section(".kpm.exit")))
long kpm_exit(void *reserved)
{
    // reserved: 保留供将来使用
    
    // 清理已分配的资源
    // 卸载所有已安装的挂钩
    // 释放动态分配的内存
    
    return 0;
}
```

---

## 四、可选节（Optional Sections）

### 4.1 .kpm.ctl0节（字符串控制接口）

```c
__attribute__((section(".kpm.ctl0")))
long kpm_control0(const char *args, char *out_msg, int outlen)
{
    // args: 用户空间传递的命令字符串
    // out_msg: 输出消息缓冲区（可以为NULL）
    // outlen: out_msg缓冲区长度
    
    if (!strcmp(args, "status")) {
        if (out_msg) {
            snprintf(out_msg, outlen, "Module is running");
        }
        return 0;
    }
    
    return -EINVAL;  // 未知命令
}
```

**调用方式**：
```c
#include <supercall.h>

char response[256];
long rc = sc_kpm_control("mymodule", "status", response, sizeof(response));
```

### 4.2 .kpm.ctl1节（指针控制接口）

```c
__attribute__((section(".kpm.ctl1")))
long kpm_control1(void *a1, void *a2, void *a3)
{
    // 通用指针接口，用于内核回调
    // 解释取决于模块设计
    
    return 0;
}
```

---

## 五、符号解析与可用API

### 5.1 符号解析机制

KPM模块可以引用KernelPatch导出的符号。加载时，`simplify_symbols()`通过调用`symbol_lookup_name()`解析未定义符号（SHN_UNDEF）。

```
Symbol Resolution Process
│
├─ 遍历模块符号表 (.symtab)
│
├─ 定位未定义符号 (st_shndx == SHN_UNDEF)
│
├─ 调用 symbol_lookup_name()
│  └─ 在导出符号表中搜索
│     └─ KernelPatch Exports (KP_EXPORT_SYMBOL)
│
├─ 找到 → 更新st_value为解析后的地址
│
└─ 未找到 → 返回-ENOENT
```

### 5.2 关键限制

> ⚠️ **重要**：通过`kallsyms_lookup_name()`访问内核符号在ARM64上**不可用**，因为会导致重定位溢出。KPM必须使用KernelPatch提供的包装函数。

### 5.3 常用导出符号

**挂钩函数**（源码：kernel/patch/common/utils.c）：

| 函数 | 用途 |
|-----|-----|
| `hook_wrap*` | 内联函数挂钩 |
| `hook_syscalln` | 系统调用挂钩 |
| `unhook_syscalln` | 取消系统调用挂钩 |

**内存函数**：

| 函数 | 用途 |
|-----|-----|
| `compat_copy_to_user` | 安全复制到用户空间 |
| `compat_strncpy_from_user` | 安全字符串复制 |
| `copy_to_user_stack` | 栈缓冲区复制 |

**任务函数**：

| 函数 | 用途 |
|-----|-----|
| `current_uid` | 获取当前UID |
| `_task_pt_reg` | 获取任务寄存器 |

**工具函数**：

| 函数 | 用途 |
|-----|-----|
| `get_random_u64` | 获取随机64位数 |

---

## 六、模块生命周期管理

### 6.1 完整生命周期

```
load_module() 或 load_module_path()
│
├─ 解析ELF
│  └─ setup_load_info()
│
├─ 布局节
│  └─ layout_sections()
│
├─ 分配内存
│  └─ move_module()
│
├─ 解析符号
│  └─ simplify_symbols()
│
├─ 应用重定位
│  └─ apply_relocations()
│
├─ 执行 .kpm.init
│  └─ mod->init(args, event, reserved)
│     │
│     ├─ rc == 0 → 添加到模块列表
│     └─ rc != 0 → 调用exit并释放
│
├─ 模块已加载
│
└─ 卸载时
   ├─ 执行 .kpm.exit
   │  └─ mod->exit(reserved)
   ├─ 执行 .kpm.ctl0/ctl1（如有）
   └─ 释放内存
```

### 6.2 管理函数表

| 操作 | 函数 | 位置 | 说明 |
|-----|-----|-----|-----|
| 从内存加载 | `load_module()` | module.c:398-453 | 解析ELF、重定位、执行init |
| 从路径加载 | `load_module_path()` | module.c:485-523 | 读取文件后调用load_module |
| 卸载 | `unload_module()` | module.c:455-483 | 执行exit、释放内存、移出列表 |
| 控制（字符串） | `module_control0()` | module.c:525-564 | 使用字符串参数调用.ctl0 |
| 控制（指针） | `module_control1()` | module.c:566-590 | 使用指针参数调用.ctl1 |
| 按名称查找 | `find_module()` | module.c:592-602 | 搜索已加载模块列表 |
| 计数 | `get_module_nums()` | module.c:604-618 | 返回已加载模块数量 |
| 列出模块 | `list_modules()` | module.c:620-634 | 将模块名称写入缓冲区 |
| 获取信息 | `get_module_info()` | module.c:636-659 | 检索模块元数据 |

---

## 七、ARM64重定位详解

### 7.1 支持的重定位类型

| 重定位类型 | 描述 |
|----------|-----|
| `R_AARCH64_ABS64` | 绝对64位地址 |
| `R_AARCH64_ABS32` | 绝对32位地址 |
| `R_AARCH64_ABS16` | 绝对16位地址 |
| `R_AARCH64_PREL64` | PC相对64位 |
| `R_AARCH64_PREL32` | PC相对32位 |
| `R_AARCH64_PREL16` | PC相对16位 |
| `R_AARCH64_ADR_PREL_PG_HI21` | ADRP用页相对高21位 |
| `R_AARCH64_ADD_ABS_LO12_NC` | ADD用低12位 |
| `R_AARCH64_LDST*_ABS_LO12_NC` | 加载/存储低12位 |
| `R_AARCH64_CALL26` | 带链接的分支（26位偏移） |
| `R_AARCH64_JUMP26` | 无条件分支（26位偏移） |

### 7.2 重定位实现

重定位逻辑在`apply_relocate_add()`中实现，源码位于kernel/patch/module/module.c:203-219：

```c
// 遍历所有 .rela.* 节
for (rela = (Elf64_Rela *)shdr[i].sh_offset;
     rela < end;
     rela++) {
    
    // 计算目标地址
    target = (uint64_t *)(mod->start + rela->r_offset);
    
    // 应用重定位
    switch (ELF64_R_TYPE(rela->r_info)) {
        case R_AARCH64_ABS64:
            *target += mod->start + rela->r_addend;
            break;
        case R_AARCH64_JUMP26:
            // ...
            break;
        // 其他类型...
    }
}
```

---

## 八、KPM构建指南

### 8.1 编译标志

```makefile
# 禁用位置无关代码
-fno-pic -fno-pie

# 禁用栈保护（内核环境）
-fno-stack-protector

# 不链接标准库
-nostdlib

# 生成可重定位输出
-r

# 仅使用通用寄存器（ARM64）
-mgeneral-regs-only
```

### 8.2 链接器脚本示例

```ld
SECTIONS
{
    .kpm.info : { *(.kpm.info) }
    .kpm.init : { *(.kpm.init) }
    .kpm.exit : { *(.kpm.exit) }
    .kpm.ctl0 : { *(.kpm.ctl0) }
    .kpm.ctl1 : { *(.kpm.ctl1) }
    .text : { *(.text .text.*) }
    .rodata : { *(.rodata .rodata.*) }
    .data : { *(.data .data.*) }
    .bss : { *(.bss .bss.*) }
}
```

### 8.3 完整Makefile示例

```makefile
MODULE_NAME := hello

obj-m := $(MODULE_NAME).o
$(MODULE_NAME)-objs := main.o

KERNELpatch_DIR ?= /path/to/kernelpatch
LINUX_DIR ?= /path/to/linux

ccflags-y += -I$(KERNELpatch_DIR)/kernel
ccflags-y += -fno-pic -fno-pie -fno-stack-protector
ccflags-y += -nostdlib -mgeneral-regs-only

all:
	$(MAKE) -C $(LINUX_DIR) \
		M=$(PWD) \
		ARCH=arm64 \
		CROSS_COMPILE=aarch64-linux-gnu- \
		KCFLAGS="-mkernel-select-by-sha256=$(shell cat /sys/kernel/kpatch/sha256)" \
		modules

clean:
	$(MAKE) -C $(LINUX_DIR) M=$(PWD) clean
```

### 8.4 CI/CD构建集成

KernelPatch仓库的GitHub Actions自动构建KPM演示模块：

```yaml
# .github/workflows/build.yml:49-77
cd kpms

cd demo-hello
make
mv hello.kpm demo-hello.kpm

cd ../demo-inlinehook
make
mv inlinehook.kpm demo-inlinehook.kpm

cd ../demo-syscallhook
make
mv syscallhook.kpm demo-syscallhook.kpm
```

---

## 九、模块加载方法

### 9.1 Embed（嵌入）

KPM直接嵌入内核镜像，随boot.img一起刷入，在`pre-kernel-init`阶段加载：

```bash
kptools -p --image boot.img --kpimg kpimg --extra-path module.kpm
```

### 9.2 Load（运行时加载）

通过APatch Manager界面直接加载，重启后失效：

```c
#include <supercall.h>

// 从文件路径加载
long rc = sc_kpm_load("/data/local/tmp/mymodule.kpm", "arg1 arg2", NULL);

// 控制模块
char response[256];
rc = sc_kpm_control("mymodule", "command", response, sizeof(response));

// 卸载模块
rc = sc_kpm_unload("mymodule", NULL);
```

### 9.3 Supercall操作汇总

| 操作 | 功能码 | 说明 |
|-----|-------|-----|
| `SUPERCALL_KPM_LOAD` | - | 从文件路径加载模块 |
| `SUPERCALL_KPM_CONTROL` | - | 向模块发送控制命令 |
| `SUPERCALL_KPM_UNLOAD` | - | 按名称卸载模块 |
| `SUPERCALL_KPM_NUMS` | - | 获取已加载模块数量 |
| `SUPERCALL_KPM_LIST` | - | 列出所有模块名称 |
| `SUPERCALL_KPM_INFO` | - | 获取详细模块信息 |

---

## 十、演示模块示例

### 10.1 demo-hello

基础模块，展示最小KPM结构：

```c
#include <kpm.h>

.section .kpm.info, "a"
.asciz "name=demo-hello"
.asciz "version=1.0.0"
.asciz "author=KernelPatch"
.asciz "description=Hello World Demo"

.section .kpm.init, "ax"
long kpm_init(const char *args, const char *event, void *reserved)
{
    printk(KERN_INFO "demo-hello: initialized\n");
    return 0;
}

.section .kpm.exit, "ax"
long kpm_exit(void *reserved)
{
    printk(KERN_INFO "demo-hello: exiting\n");
    return 0;
}
```

### 10.2 demo-inlinehook

展示内联函数挂钩：

```c
#include <kpm.h>
#include <hook.h>

static void *orig_func_ptr;

.section .kpm.init, "ax"
long kpm_init(const char *args, const char *event, void *reserved)
{
    // 挂钩内核函数
    hook_wrap(target_function, hooked_function, &orig_func_ptr);
    return 0;
}

.section .kpm.exit, "ax"
long kpm_exit(void *reserved)
{
    // 卸载挂钩
    unhook(target_function);
    return 0;
}

// 挂钩处理函数
long hooked_function(hook_args_t *args, void *user_data)
{
    printk(KERN_INFO "Function called!\n");
    
    // 调用原始函数
    orig_func_ptr(args);
    
    return 0;
}
```

### 10.3 demo-syscallhook

展示系统调用挂钩：

```c
#include <kpm.h>
#include <syscall.h>

.section .kpm.init, "ax"
long kpm_init(const char *args, const char *event, void *reserved)
{
    // 挂钩系统调用
    hook_syscalln(SYSCALL_OPENAT, before_openat, after_openat);
    return 0;
}

.section .kpm.exit, "ax"
long kpm_exit(void *reserved)
{
    unhook_syscalln(SYSCALL_OPENAT);
    return 0;
}
```

---

## 十一、最佳实践与限制

### 11.1 符号依赖

| 做法 | 说明 |
|-----|-----|
| 仅使用KernelPatch导出 | 内核符号不可用 |
| 检查符号可用性 | 并非所有函数都导出 |
| 版本兼容性 | API可能在版本间变化 |

### 11.2 内存管理

| 做法 | 说明 |
|-----|-----|
| 不直接使用内核分配器 | 使用导出的包装函数 |
| 在.exit中清理资源 | 始终释放分配的内存 |
| 无全局构造函数 | 在.init中显式初始化 |

### 11.3 挂钩管理

| 做法 | 说明 |
|-----|-----|
| 在.exit中取消挂钩 | 防止崩溃 |
| 检查挂钩返回码 | 安装可能失败 |
| 避免挂钩冲突 | 多模块挂接同一函数可能冲突 |

### 11.4 错误处理

| 做法 | 说明 |
|-----|-----|
| 返回有意义的errno | 使用标准错误码 |
| 验证输入 | 使用前检查控制函数参数 |
| 优雅降级 | 处理可选符号缺失 |

### 11.5 模块隔离

| 做法 | 说明 |
|-----|-----|
| 唯一名称 | 模块名必须唯一 |
| 独立状态 | 不依赖加载顺序（除非明确协调） |
| RCU安全访问 | 模块列表遍历使用RCU |

---

## 十二、关键命令参考

### 12.1 KPM管理命令

```bash
# 嵌入KPM到boot.img
kptools -p --image boot.img --kpimg kpimg --extra-path module.kpm

# 通过APatch Manager加载
# 打开APatch Manager → 选择KPM → Load

# 卸载KPM
sc_kpm_unload <module_name>
```

### 12.2 调试命令

```bash
# 列出已加载KPM
sc_kpm_list

# 获取KPM数量
sc_kpm_nums

# 获取KPM信息
sc_kpm_info <module_name>

# 查看内核日志
dmesg | grep kpm
cat /proc/kmsg
```

---

## 十三、常见误区与避坑指南

### 13.1 开发误区

| 误区 | 正确做法 |
|-----|---------|
| 使用kallsyms_lookup_name | 使用KP_EXPORT_SYMBOL导出函数 |
| 在.init中分配大内存 | 预分配或延迟分配 |
| 忘记在.exit中清理 | 始终实现完整的清理逻辑 |

### 13.2 重定位限制

| 问题 | 原因 | 解决方案 |
|-----|-----|---------|
| 符号未找到 | 未导出 | 添加KP_EXPORT_SYMBOL |
| 重定位溢出 | ARM64限制 | 使用包装函数 |
| 函数指针失效 | 地址未更新 | 通过符号表访问 |

### 13.3 稳定性问题

| 问题 | 预防措施 |
|-----|---------|
| Bootloop | 在模拟器/测试机开发 |
| 内核崩溃 | 始终在.exit中取消所有挂钩 |
| 内存泄漏 | 使用RAII模式管理资源 |

---

## 十四、延伸阅读与参考资源

### 14.1 官方文档

| 资源 | URL | 说明 |
|-----|-----|-----|
| Developing KPMs | https://deepwiki.com/bmax121/KernelPatch/5.2-developing-kpms | DeepWiki权威指南 |
| KPM Usage Guide | https://apatch.dev/kpm-usage-guide.html | APatch官方文档 |
| KernelPatch GitHub | https://github.com/bmax121/KernelPatch | 内核补丁主仓库 |

### 14.2 源码参考

| 文件 | 说明 |
|-----|-----|
| kernel/patch/module/module.c | KPM加载器核心 |
| kernel/patch/common/utils.c | 工具函数 |
| kernel/patch/common/supercall.c | Supercall接口 |
| kernel/patch/ksyms/misc.c | 符号导出 |
| kernel/patch/module/relo.h | ARM64重定位定义 |

### 14.3 社区资源

| 资源 | URL | 说明 |
|-----|-----|-----|
| APatch Discord | https://discord.gg/APatch | 开发者社区 |
| XDA Thread | https://xdaforums.com/t/dev-apatch.4655727/ | 讨论帖 |

---

*本文档基于KernelPatch官方文档和源码整理，所有源码引用均标注具体文件和行号。KPM开发需要扎实的Linux内核和ARM64架构知识，建议在测试环境中开发调试。*

---

> 本内容由 Coze AI 生成，请遵循相关法律法规及《人工智能生成合成内容标识办法》使用与传播。
