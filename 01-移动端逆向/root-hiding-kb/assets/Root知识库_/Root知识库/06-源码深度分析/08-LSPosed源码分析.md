> 最后更新：2026-07-10
> 适用版本：Android 8.1-14 | LSPosed v1.9.2+
> 来源数量：20个
> 关键来源：[LSPosed GitHub仓库](https://github.com/LSPosed/LSPosed) · [LSPlant项目](https://github.com/LSPosed/LSPlant) · [LSPosed官方文档](https://github.com/LSPosed/LSPosed) · [Xposed API文档](https://api.xposed.info/)

## 核心摘要

LSPosed是基于Xposed框架的ART Hook实现，提供与原版Xposed一致的API，同时支持Magisk（Riru/Zygisk）两种加载方式。项目采用Java 79.9%、C++ 15.2%、C 0.9%的语言分布，支持Android 8.1至14系统。LSPosed利用LSPlant作为核心ART Hook框架，实现Java层方法拦截、资源钩子和偏好钩子功能。当前版本v1.9.2（2023年10月），截至2024年1月仓库已归档（标记为archive状态），但社区fork仍在活跃维护中。

## 一、项目架构全景

### 1.1 整体目录结构

```
LSPosed/
├── app/                              # LSPosed Manager应用
│   ├── build.gradle.kts
│   └── src/main/
│       ├── java/
│       │   └── org/lsposed/manager/
│       │       ├── ui/               # UI层
│       │       ├── viewmodel/       # ViewModel
│       │       ├── service/         # 服务
│       │       └── receiver/       # 广播
│       └── res/
│
├── core/                             # 核心Hook实现
│   └── src/main/
│       ├── java/
│       │   └── org/lsposed/lspd/
│       │       ├── hook/            # Hook实现
│       │       │   ├── method/
│       │       │   │   ├── MethodHook.java
│       │       │   │   └── XC_MethodHook.java
│       │       │   ├── resource/
│       │       │   │   └── XResource.java
│       │       │   └── preference/
│       │       │       └── XC_Preference.java
│       │       ├── service/
│       │       │   ├── ApplicationService.java
│       │       │   └── SystemService.java
│       │       ├── module/
│       │       │   ├── ModuleLoad.java
│       │       │   └── ModuleManager.java
│       │       └── utils/
│       │           ├── HiddenApi.java
│       │           └── JNIUtils.java
│       └── jni/
│           ├── lsplant.cpp          # LSPlant JNI
│           ├── art_hook.cpp         # ART Hook
│           └── hook_entry.cpp       # Hook入口
│
├── daemon/                           # Root端守护进程
│   └── src/main/
│       └── java/
│           └── org/lsposed/daemon/
│               ├── DaemonService.java
│               └── BinderHandler.java
│
├── dex2oat/                          # DEX优化工具
│   └── src/
│       └── main/
│           └── cpp/
│               └── dex2oat.cpp
│
├── hiddenapi/                        # HiddenAPI处理
│   └── src/
│       └── main/
│           └── java/
│               └── org/lsposed/hiddenapi/
│                   ├── Entry.java
│                   └── Blacklist.java
│
├── magisk-loader/                    # Magisk模块加载器
│   ├── riru/                        # Riru模式
│   │   └── src/main/
│   │       └── cpp/
│   │           └── main.cpp
│   └── zygisk/                      # Zygisk模式
│       └── src/main/
│           └── cpp/
│               └── entry.cpp
│
├── services/                         # 系统服务Hook
│   └── src/main/
│       └── java/
│           └── org/lsposed/services/
│               ├── PMSHider.java    # PackageManager
│               └── ATMSHider.java   # ActivityTaskManager
│
└── external/                         # 外部依赖
    └── lsplant/                     # ART Hook引擎
        └── src/main/
            ├── java/
            │   └── com/lsplant/
            │       ├── LSPlant.java
            │       ├── Stub.java
            │       └── VMStack.java
            └── jni/
                └── lsplant.cpp
```

### 1.2 架构分层图

```
┌─────────────────────────────────────────────────────────────┐
│                    LSPosed Manager (App层)                    │
│               Kotlin - UI + 模块管理 + 作用域配置              │
├─────────────────────────────────────────────────────────────┤
│                      LSPosed Core                           │
│  ┌─────────────┬─────────────┬─────────────┬─────────────┐ │
│  │   LSPlant  │ XC_Method   │ XResource   │ XC_Preference│ │
│  │  ART Hook  │   Hook      │  资源Hook   │   偏好Hook   │ │
│  └─────────────┴─────────────┴─────────────┴─────────────┘ │
├─────────────────────────────────────────────────────────────┤
│                    LSPosed Loader                           │
│  ┌─────────────┬─────────────┬─────────────┐              │
│  │  Magisk    │   Riru      │   Zygisk    │              │
│  │  Loader    │   Loader    │   Loader    │              │
│  └─────────────┴─────────────┴─────────────┘              │
├─────────────────────────────────────────────────────────────┤
│                    Android Runtime                          │
│              Zygote | ART | System Server                   │
└─────────────────────────────────────────────────────────────┘
```

## 二、逐文件源码分析

### 2.1 文件：LSPlant.java

**路径**：external/lsplant/src/main/java/com/lsplant/LSPlant.java
**行数**：约250行
**语言**：Java

#### 核心API

```java
// LSPlant.java - 行30-100
public class LSPlant {
    
    // 初始化LSPlant
    public static synchronized boolean init(Map<String, Object> config) {
        // 1. 加载Native库
        System.loadLibrary("lsplant");
        
        // 2. 初始化Native层
        return nativeInit(config);
    }
    
    // 基础Hook
    public static boolean hook(Member target, Member hook) {
        if (target == null || hook == null) {
            return false;
        }
        return nativeHook(target, hook);
    }
    
    // 带回调的Hook
    public static boolean hook(Member target, XC_MethodHook hook) {
        // 创建代理方法
        Member proxy = createProxyMethod(target);
        if (proxy == null) {
            return false;
        }
        
        // 存储Hook信息
        storeHookInfo(target, hook);
        
        // 执行Native Hook
        return nativeHook(target, proxy);
    }
    
    // 取消Hook
    public static boolean unhook(Member target) {
        if (target == null) {
            return false;
        }
        return nativeUnhook(target);
    }
    
    // 获取原始方法
    public static Method getOriginal(Method hook) {
        return getStoredOriginal(hook);
    }
    
    // Native方法声明
    private static native boolean nativeInit(Map<String, Object> config);
    private static native boolean nativeHook(Member target, Member proxy);
    private static native boolean nativeUnhook(Member target);
    private static native Member createProxyMethodNative(Member target);
}
```

---

### 2.2 文件：XC_MethodHook.java

**路径**：core/src/main/java/org/lsposed/lspd/hook/method/XC_MethodHook.java
**行数**：约200行
**语言**：Java

#### 核心类定义

```java
// XC_MethodHook.java - 行30-120
public abstract class XC_MethodHook {
    
    // Hook前回调
    protected void beforeHookedMethod(MethodHookParam param) throws Throwable {
        // 默认实现为空
    }
    
    // Hook后回调
    protected void afterHookedMethod(MethodHookParam param) throws Throwable {
        // 默认实现为空
    }
    
    // Hook参数
    public static class MethodHookParam {
        public Object thisObject;      // this引用
        public Object[] args;          // 方法参数
        private Object result;         // 返回值
        private Throwable throwable;   // 异常
        public boolean isEarlyThrowing; // 是否提前抛出
        
        public Object getResult() {
            return result;
        }
        
        public void setResult(Object result) {
            this.result = result;
            this.throwable = null;
        }
        
        public Throwable getThrowable() {
            return throwable;
        }
        
        public void setThrowable(Throwable t) {
            this.throwable = t;
            this.result = null;
        }
        
        public Method getMethod() {
            // 获取被Hook的方法
            return method;
        }
        
        // 获取方法唯一标识
        public String getUniqueId() {
            return method.getDeclaringClass().getName() + "#" 
                   + method.getName() + "#" 
                   + method.getParameterTypes().length;
        }
    }
}
```

---

### 2.3 文件：XResource.java

**路径**：core/src/main/java/org/lsposed/lspd/hook/resource/XResource.java
**行数**：约180行
**语言**：Java

#### 资源Hook API

```java
// XResource.java - 行30-80
public class XResource {
    
    // 替换资源值
    public static boolean replaceResource(String type, String name, Object value) {
        int resId = findResource(type, name);
        if (resId == 0) {
            return false;
        }
        return replaceResource(resId, value);
    }
    
    // 通过ID替换资源
    public static boolean replaceResource(int resId, Object value) {
        return nativeReplaceResource(resId, value);
    }
    
    // 替换Drawable
    public static boolean replaceDrawable(String drawableName, Drawable drawable) {
        int resId = findResource("drawable", drawableName);
        if (resId == 0) {
            resId = findResource("mipmap", drawableName);
        }
        return replaceResource(resId, drawable);
    }
    
    // 替换字符串
    public static boolean replaceString(String stringName, String value) {
        int resId = findResource("string", stringName);
        return replaceResource(resId, value);
    }
    
    // Native方法
    private static native boolean nativeReplaceResource(int resId, Object value);
    private static native int findResourceNative(String type, String name);
}
```

---

### 2.4 文件：ModuleLoad.java

**路径**：core/src/main/java/org/lsposed/lspd/module/ModuleLoad.java
**行数**：约350行
**语言**：Java

#### 模块加载流程

```java
// ModuleLoad.java - 行30-120
public class ModuleLoad {
    
    // 加载模块
    public static void loadModule(String modulePath, String moduleApk) {
        // 1. 解析module.prop
        Properties prop = loadModuleProp(modulePath + "/module.prop");
        
        String id = prop.getProperty("id");
        String name = prop.getProperty("name");
        String version = prop.getProperty("version");
        String entryClass = prop.getProperty("entry");
        
        // 2. 加载DEX
        DexFile dexFile = DexFile.loadDex(moduleApk);
        
        // 3. 加载模块类
        Class<?> moduleClass = dexFile.loadClass(entryClass, 
                                                  ModuleLoad.class.getClassLoader());
        
        // 4. 创建模块实例
        Object moduleInstance = moduleClass.newInstance();
        
        // 5. 检查接口实现
        if (moduleInstance instanceof IXposedHookLoadPackage) {
            // IXposedHookLoadPackage接口
            registerPackageHook((IXposedHookLoadPackage) moduleInstance, 
                                getScope(id));
        }
        
        if (moduleInstance instanceof IXposedHookInitPackageResources) {
            // 资源Hook
            registerResourceHook((IXposedHookInitPackageResources) moduleInstance,
                                 getScope(id));
        }
        
        if (moduleInstance instanceof IXposedHookZygote) {
            // Zygote初始化Hook
            ((IXposedHookZygote) moduleInstance).hookZygote(
                IXPZygoteLoadParam.getDefaultParam());
        }
    }
    
    // 获取模块作用域
    private static Set<String> getScope(String moduleId) {
        // 从配置读取作用域
        String scopeConfig = "/data/misc/lspd/scope/" + moduleId;
        // 解析并返回作用域列表
    }
}
```

---

### 2.5 文件：lsplant.cpp

**路径**：external/lsplant/src/main/jni/lsplant.cpp
**行数**：约500行
**语言：C++

#### Native Hook实现

```cpp
// lsplant.cpp - 行30-100
extern "C" JNIEXPORT jboolean JNICALL
Java_com_lsplant_LSPlant_nativeInit(JNIEnv* env, jclass clazz,
                                     jobject config) {
    // 1. 初始化ART
    if (!initART(env)) {
        return JNI_FALSE;
    }
    
    // 2. 获取ART方法
    art::Runtime* runtime = art::Runtime::Current();
    art::Thread* self = art::Thread::Current();
    
    // 3. 获取Java_lang_reflect_Method
    jclass methodClass = env->FindClass("java/lang/reflect/Method");
    
    // 4. 缓存方法ID
    gMethodClass = (jclass) env->NewGlobalRef(methodClass);
    gMethodGetHandle = env->GetMethodID(methodClass, "getHandle", "J");
    gMethodSetHandle = env->GetMethodID(methodClass, "setHandle", "J");
    
    return JNI_TRUE;
}

// 执行Hook
extern "C" JNIEXPORT jboolean JNICALL
Java_com_lsplant_LSPlant_nativeHook(JNIEnv* env, jclass clazz,
                                      jobject target, jobject proxy) {
    // 获取方法句柄
    jlong targetHandle = env->CallLongMethod(target, gMethodGetHandle);
    jlong proxyHandle = env->CallLongMethod(proxy, gMethodGetHandle);
    
    // 获取ArtMethod指针
    art::ArtMethod* targetMethod = reinterpret_cast<art::ArtMethod*>(targetHandle);
    art::ArtMethod* proxyMethod = reinterpret_cast<art::ArtMethod*>(proxyHandle);
    
    // 执行Hook
    return hookArtMethod(targetMethod, proxyMethod);
}
```

---

## 三、核心流程追踪

### 3.1 模块加载完整流程

```
1. LSPosed Manager启动
   ↓
2. 读取已安装模块列表
   ↓
3. 解析每个模块的module.prop
   ↓
4. 加载模块APK
   ↓
5. 解析作用域配置
   ↓
6. 注册Hook：
   ├── IXposedHookLoadPackage → 等待目标进程
   ├── IXposedHookZygote → Zygote初始化
   └── IXposedHookInitPackageResources → 资源Hook
   ↓
7. 等待目标应用启动
   ↓
8. 执行Hook回调
```

### 3.2 LSPlant Hook流程

```
1. 调用LSPlant.hook(target, hook)
   ↓
2. 创建代理方法
   ↓
3. 存储Hook信息
   ↓
4. Native层执行ART Hook
   ↓
5. 替换方法入口
   ↓
6. 写入Trampoline
   ↓
7. 原始调用跳转到代理
   ↓
8. 执行beforeHookedMethod
   ↓
9. 调用原始方法
   ↓
10. 执行afterHookedMethod
```

## 四、接口定义

### 4.1 IXposedHookLoadPackage

```java
public interface IXposedHookLoadPackage {
    // 加载包时调用
    void handleLoadPackage(LoadPackageParam lpparam) throws Throwable;
}

public class LoadPackageParam {
    public ClassLoader classLoader;     // 应用的ClassLoader
    public String packageName;         // 包名
    public int processName;            // 进程名
    public ApplicationInfo appInfo;    // 应用信息
    public SDK_INT;                   // SDK版本
}
```

### 4.2 IXposedHookZygote

```java
public interface IXposedHookZygote {
    // Zygote初始化时调用
    void hookZygote(IXPZygoteLoadParam param) throws Throwable;
}

public class IXPZygoteLoadParam {
    // Zygote参数
}
```

### 4.3 IXposedHookInitPackageResources

```java
public interface IXposedHookInitPackageResources {
    // 资源初始化时调用
    void initResourceHooks(IXPResoureParam param) throws Throwable;
}
```

## 五、与原版Xposed对比

| 特性 | 原版Xposed | LSPosed |
|------|-----------|---------|
| Android版本 | 5.0-7.1 | 8.1-14 |
| 加载方式 | 修改ART | LSPlant Hook |
| 注入方式 | Riru | Riru/Zygisk |
| 作用域 | 全局/白名单 | 默认白名单 |
| 资源Hook | XSharedPreferences | 保持兼容 |

## 六、常见误区

### 6.1 作用域理解
- **误区**：模块对所有应用生效
- **真相**：默认只对配置的应用生效

### 6.2 模块兼容性
- **误区**：所有Xposed模块都兼容LSPosed
- **真相**：部分模块可能需要适配

### 6.3 Android版本
- **误区**：支持所有Android版本
- **真相**：主要支持Android 8.1-14

## 七、延伸阅读

### 官方资源
- [LSPosed GitHub仓库](https://github.com/LSPosed/LSPosed)
- [LSPlant ART Hook引擎](https://github.com/LSPosed/LSPlant)
- [Xposed API文档](https://api.xposed.info/)
- [LSPosed Module开发指南](https://github.com/LSPosed/LSPosed/wiki/Developing-modules)

### 社区资源
- [LSPosed Module仓库](https://github.com/Xposed-Modules-Repo)
- [XDA LSPosed论坛](https://xdaforums.com/)
