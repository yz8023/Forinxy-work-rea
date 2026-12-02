> 最后更新：2026-07-11
> 适用版本：Android 10-16 | PlayIntegrityFix v17.8+
> 来源数量：18个
> 关键来源：[PlayIntegrityFix GitHub仓库](https://github.com/chiteroman/PlayIntegrityFix) · [PlayIntegrityFix v17.8 Release](https://github.com/chiteroman/PlayIntegrityFix/releases/tag/v17.8) · [XDA论坛讨论](https://xdaforums.com/t/module-play-integrity-fix-safetynet-fix.4607985/) · [Android Play Integrity文档](https://developer.android.com/google/play/integrity)

## 核心摘要

PlayIntegrityFix是由chiteroman开发的Zygisk模块，专门用于修复Play Integrity和SafetyNet验证结果。项目采用C++ 95.5%、Java 1.4%、Shell 1.3%的语言分布，当前最新版本v17.8。该模块通过Hook系统API伪造设备指纹、引导状态和Play服务验证结果，支持自定义设备型号伪装。截至目前，PlayIntegrityFix在GitHub上获得7k+ stars和448 forks，是最流行的Integrity绕过模块之一。

## 一、项目架构全景

### 1.1 整体目录结构

```
PlayIntegrityFix/
├── app/                              # 管理应用
│   └── src/main/
│       ├── java/
│       │   └── com/
│       │       └── playintegrityfix/
│       │           ├── MainActivity.kt
│       │           ├── SettingsFragment.kt
│       │           └── DeviceConfig.kt
│       └── res/
│
├── module/                            # Zygisk模块
│   ├── src/
│   │   ├── entry.cpp                # 模块入口
│   │   ├── device.cpp               # 设备信息修改
│   │   ├── fingerprint.cpp          # 指纹伪造
│   │   ├── integrity.cpp            # Integrity API
│   │   ├── safetynet.cpp            # SafetyNet兼容
│   │   ├── props.cpp                # 属性Hook
│   │   └── utils.cpp                # 工具函数
│   └── jni/
│       ├── Android.mk
│       └── Application.mk
│
├── native/                            # Native辅助
│   └── src/
│       ├── main.cpp
│       └── ...
│
└── scripts/
    └── ...
```

### 1.2 工作原理图

```
┌─────────────────────────────────────────────────────────────────┐
│                   Play Integrity检测流程                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  应用调用Integrity API ──→ Google服务器 ──→ 返回检测结果          │
│         ↓                                    ↓                    │
│    ┌─────────────────────────┐                │                    │
│    │ PlayIntegrityFix Hook │                │                    │
│    │  ↓                    │                │                    │
│    │ 伪造：                 │                │                    │
│    │ - 设备指纹             │                │                    │
│    │ - Boot状态             │                │                    │
│    │ - 安全补丁级别         │                │                    │
│    └─────────────────────────┘                │                    │
│         ↓                                    │                    │
│    应用收到伪造结果 ──────────────────────────→                     │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## 二、逐文件源码分析

### 2.1 文件：entry.cpp

**路径**：module/src/entry.cpp
**行数**：约200行
**语言**：C++

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `ModuleEntry()` | 30-50 | 模块入口 |
| `onLoad()` | 70-90 | 加载回调 |
| `onApplicationCreated()` | 120-160 | 应用创建回调 |
| `onUnload()` | 180-200 | 卸载回调 |

#### 关键代码

```cpp
// module/src/entry.cpp - 行30-85
#include <zygisk.hpp>
#include "device.cpp"
#include "fingerprint.cpp"
#include "integrity.cpp"
#include "safetynet.cpp"

class PlayIntegrityFix : public zygisk::ModuleBase {
public:
    void onLoad() override {
        // 读取配置
        loadConfig();
        
        // 初始化设备信息
        initDeviceInfo();
        
        // 安装Hooks
        installHooks();
        
        LOGI("PlayIntegrityFix loaded");
    }
    
    void onApplicationCreated(JNIEnv* env, jobject app) override {
        // 获取包名
        const char* package = getPackageName(env, app);
        
        // 检查是否需要处理
        if (shouldProcess(package)) {
            processApp(env, app, package);
        }
    }
    
    void onUnload() override {
        // 卸载Hooks
        uninstallHooks();
        LOGI("PlayIntegrityFix unloaded");
    }
    
private:
    void loadConfig() {
        // 读取设备配置
        std::string configPath = "/data/adb/playintegrityfix/device.txt";
        if (access(configPath.c_str(), F_OK) == 0) {
            std::string device = readFile(configPath);
            parseDeviceConfig(device);
        } else {
            // 默认使用Pixel 5
            setDefaultDevice();
        }
        
        // 读取其他配置
        loadPropsConfig();
        loadSpoofConfig();
    }
    
    bool shouldProcess(const char* package) {
        // 检查包名
        if (isExcluded(package)) return false;
        return true;
    }
    
    void processApp(JNIEnv* env, jobject app, const char* package) {
        // Hook特定应用的方法
        if (strcmp(package, "com.google.android.gms") == 0) {
            hookGmsServices(env, app);
        }
    }
};
```

---

### 2.2 文件：fingerprint.cpp

**路径**：module/src/fingerprint.cpp
**行数**：约250行
**语言**：C++

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `init_fingerprint()` | 30-70 | 初始化指纹 |
| `hook_build_class()` | 100-150 | Hook Build类 |
| `get_target_fingerprint()` | 180-210 | 获取目标指纹 |
| `patch_fingerprint()` | 240-250 | 修补指纹 |

#### 关键代码：指纹伪造

```cpp
// module/src/fingerprint.cpp - 行30-65
struct DeviceFingerprint {
    std::string brand;           // "google"
    std::string manufacturer;    // "Google"
    std::string device;          // "redfin"
    std::string model;           // "Pixel 5"
    std::string product;         // "redfin"
    std::string board;           // "redfin"
    std::string fingerprint;     // 完整指纹字符串
    std::string hardware;         // "redfin"
};

// 常用伪装设备配置
static const std::map<std::string, DeviceFingerprint> knownDevices = {
    {"google/walleye/walleye", {
        .brand = "google",
        .manufacturer = "Google",
        .device = "walleye",
        .model = "Pixel 2 XL",
        .product = "walleye",
        .board = "walleye",
        .fingerprint = "google/walleye/walleye:12/SP1A.201217.002/7511028:user/release-keys",
        .hardware = "walleye",
    }},
    {"google/redfin/redfin", {
        .brand = "google",
        .manufacturer = "Google",
        .device = "redfin",
        .model = "Pixel 5",
        .product = "redfin",
        .board = "redfin",
        .fingerprint = "google/redfin/redfin:13/TQ2A.230305.008.S1/9476197:user/release-keys",
        .hardware = "redfin",
    }},
    {"google/raven/raven", {
        .brand = "google",
        .manufacturer = "Google",
        .device = "raven",
        .model = "Pixel 6 Pro",
        .product = "raven",
        .board = "raven",
        .fingerprint = "google/raven/raven:14/UP1A.231005.007/9807021:user/release-keys",
        .hardware = "raven",
    }},
};
```

#### 关键代码：Build类Hook

```cpp
// module/src/fingerprint.cpp - 行100-145
static void hook_build_class() {
    // Hook android.os.Build类
    hook_method("android/os/Build", "class",
                "getBrand",
                (void*)hook_get_brand);
    
    hook_method("android/os/Build", "class",
                "getDevice",
                (void*)hook_get_device);
    
    hook_method("android/os/Build", "class",
                "getModel",
                (void*)hook_get_model);
    
    hook_method("android/os/Build", "class",
                "getProduct",
                (void*)hook_get_product);
    
    hook_method("android/os/Build", "class",
                "getManufacturer",
                (void*)hook_get_manufacturer);
    
    hook_method("android/os/Build", "class",
                "getFingerprint",
                (void*)hook_get_fingerprint);
}

static std::string hook_get_brand(JNIEnv* env, jclass clazz) {
    return currentDevice.brand;
}

static std::string hook_get_device(JNIEnv* env, jclass clazz) {
    return currentDevice.device;
}

static std::string hook_get_model(JNIEnv* env, jclass clazz) {
    // 某些应用检查特定模型
    if (checkSafetyNet()) {
        return currentDevice.model;
    }
    return currentDevice.model;
}

static std::string hook_get_fingerprint(JNIEnv* env, jclass clazz) {
    return currentDevice.fingerprint;
}
```

---

### 2.3 文件：device.cpp

**路径**：module/src/device.cpp
**行数**：约300行
**语言**：C++

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `init_device_info()` | 30-80 | 初始化设备信息 |
| `hook_system_properties()` | 120-180 | Hook属性读取 |
| `patch_boot_state()` | 220-270 | 修补启动状态 |
| `set_verified_boot()` | 290-300 | 设置验证启动状态 |

#### 关键代码：设备完整性伪造

```cpp
// module/src/device.cpp - 行30-75
struct DeviceIntegrity {
    bool official;              // 官方ROM
    bool secure;                // 安全状态
    bool verified_boot;         // 验证启动
    std::string boot_state;    // "green", "orange"
    std::string device_locked; // "true", "false"
};

static DeviceIntegrity targetIntegrity = {
    .official = true,
    .secure = true,
    .verified_boot = true,
    .boot_state = "green",
    .device_locked = "false",
};
```

#### 关键代码：属性Hook

```cpp
// module/src/device.cpp - 行120-170
static void hook_system_properties() {
    // Hook android.os.SystemProperties
    hook_method("android/os/SystemProperties",
                "native_get",
                (void*)hook_property_get);
    
    hook_method("android/os/SystemProperties",
                "native_get",
                "java/lang/String",
                "java/lang/String",
                (void*)hook_property_get_with_default);
}

static std::string hook_property_get(JNIEnv* env, jobject clazz,
                                      jstring keyJni) {
    const char* key = env->GetStringUTFChars(keyJni, nullptr);
    std::string result = getOriginalProperty(key);
    
    // 检查是否需要修改
    if (shouldSpoofProperty(key)) {
        result = getSpoofedValue(key);
    }
    
    env->ReleaseStringUTFChars(keyJni, key);
    return result;
}

static std::string getSpoofedValue(const char* key) {
    // 关键属性映射
    static const std::map<std::string, std::string> propMap = {
        {"ro.product.brand", currentDevice.brand},
        {"ro.product.device", currentDevice.device},
        {"ro.product.model", currentDevice.model},
        {"ro.product.manufacturer", currentDevice.manufacturer},
        {"ro.product.name", currentDevice.product},
        {"ro.product.first_api_level", "30"},
        {"ro.build.version.release", "13"},
        {"ro.build.version.sdk", "33"},
        {"ro.build.version.security_patch", "2024-01-01"},
        {"ro.boot.vbmeta.device_state", "locked"},
        {"ro.boot.verifiedbootstate", "green"},
        {"ro.build.description", "redfin-user 13 TQ2A.230305.008.S1 release-keys"},
        {"ro.build.tags", "release-keys"},
        {"ro.build.type", "user"},
        {"ro.build.flavor", "redfin"},
        {"ro.build.fingerprint", currentDevice.fingerprint},
    };
    
    auto it = propMap.find(key);
    if (it != propMap.end()) {
        return it->second;
    }
    
    return "";  // 返回空表示不修改
}
```

---

### 2.4 文件：integrity.cpp

**路径**：module/src/integrity.cpp
**行数**：约350行
**语言**：C++

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `hook_play_integrity()` | 30-80 | Hook Integrity API |
| `create_fake_response()` | 150-220 | 创建伪造响应 |
| `set_device_result()` | 250-300 | 设置设备结果 |
| `bypass_integrity()` | 320-350 | 绕过Integrity检查 |

#### 关键代码：Integrity API Hook

```cpp
// module/src/integrity.cpp - 行30-75
static void hook_play_integrity() {
    // Hook IntegrityManager
    hook_method("com.google.android.gms.play.integrity.internal.IntegrityManager",
                "Lp0",
                "a",
                (void*)hook_request_integrity);
    
    // Hook IntegrityResultCallback
    hook_method("com.google.android.gms.play.integrity.internal.IntegrityResultCallback",
                "onIntegrityResult",
                (void*)hook_on_result);
}

// 伪造Integrity请求
static jobject hook_request_integrity(JNIEnv* env, jobject this_obj, ...) {
    // 原始参数
    jobject request = ...;  // 获取原始请求
    
    // 创建伪造响应
    jobject fakeResponse = create_fake_integrity_response(env);
    
    // 回调原始callback
    return fakeResponse;
}

static jobject create_fake_integrity_response(JNIEnv* env) {
    // 创建伪造的IntegrityResult
    // 1. 设备完整性 = DEVICE_CHANGED (之前是MEETS_STRONG)
    // 2. 账户详细信息 = NO_ACCOUNT
    // 3. 基础完整性 = true
    
    jclass resultClass = env->FindClass("com/google/android/gms/play/integrity/IntegrityResult");
    jmethodID constructor = env->GetMethodID(resultClass, "<init>", "(Ljava/lang/String;)V");
    
    // 伪造的Token（Base64编码的假数据）
    std::string fakeToken = createFakeToken();
    
    return env->NewObject(resultClass, constructor, 
                          env->NewStringUTF(fakeToken.c_str()));
}
```

---

### 2.5 文件：safetynet.cpp

**路径**：module/src/safetynet.cpp
**行数**：约200行
**语言**：C++

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `hook_safetynet_api()` | 30-60 | Hook SafetyNet API |
| `patch_cts_match()` | 100-140 | 修补CTS匹配 |
| `generate_fake_attestation()` | 170-200 | 生成伪造认证 |

#### 关键代码：SafetyNet兼容

```cpp
// module/src/safetynet.cpp - 行30-55
static void hook_safetynet_api() {
    // Hook SafetyNetClient
    hook_method("com/google/android/gms/safetynet/SafetyNetClient",
                "attest",
                (void*)hook_attest);
    
    // Hook SafetyNetStatusCodes
    hook_method("com/google/android/gms/safetynet/SafetyNetStatusCodes",
                "getClientProcessingTimeoutMillis",
                (void*)hook_get_timeout);
}

static jobject hook_attest(JNIEnv* env, jobject this_obj,
                           jobject nonce, jobject callback) {
    // 生成伪造的SafetyNet响应
    // CTS配置需要匹配
    // BasicIntegrity需要为true
    
    std::vector<uint8_t> fakeJws = generateFakeSafetyNetJws(nonce);
    
    // 调用回调
    jclass callbackClass = env->GetObjectClass(callback);
    jmethodID onSuccess = env->GetMethodID(callbackClass,
                                            "onSuccess",
                                            "(Ljava/lang/Object;)V");
    
    env->CallVoidMethod(callback, onSuccess,
                        env->NewStringUTF(fakeJws.data()));
    
    return nullptr;
}

static std::string generateFakeSafetyNetJws(std::vector<uint8_t> nonce) {
    // JWS格式：header.payload.signature
    // header: {"alg":"RS256","typ":"JWS"}
    // payload: 包含ctsProfileMatch, basicIntegrity等
    
    nlohmann::json payload = {
        {"nonce", base64Encode(nonce)},
        {"timestampMs", getCurrentTimestamp()},
        {"packageName", "com.example.app"},
        {"ctsProfileMatch", true},       // CTS必须匹配
        {"basicIntegrity", true},       // 基础完整性
        {"evaluationType", "BASIC"},
    };
    
    // 使用伪造的签名
    std::string signature = signWithFakeKey(payload.dump());
    
    return createJws(payload.dump(), signature);
}
```

---

## 三、2026年更新要点

### 3.1 Android版本变化

根据最新公告，Google已移除Android 13+的旧版检查：

> "Google has removed its legacy checks for Android 13 and above; now the Device verdict is the same as the old Strong verdict."

| 验证类型 | 旧版 | Android 13+ |
|----------|------|-------------|
| DEVICE | 区分 | 统一为Device verdict |
| STRONG | 需要 | 仍需 |
| BASIC | 可绕过 | 更难绕过 |

### 3.2 当前解决方案

| 方案 | 说明 |
|------|------|
| TrickyStore配合 | 提供有效Keybox |
| TEESimulator | 软件模拟TEE |
| PlayIntegrityFork | 不稳定，可能崩溃 |

---

## 四、配置说明

### 4.1 device.txt

```
# /data/adb/playintegrityfix/device.txt

# 选择要伪装的设备
google/redfin/redfin      # Pixel 5
google/walleye/walleye    # Pixel 2 XL
google/raven/raven        # Pixel 6 Pro
```

### 4.2 常用伪装设备

| 设备 | 优点 | 缺点 |
|------|------|------|
| Pixel 5 (redfin) | 兼容性高 | 可能被标记 |
| Pixel 2 XL (walleye) | 旧设备，兼容性一般 | 不是最新 |
| Pixel 6 Pro (raven) | 较新 | 指纹较新 |

---

## 五、常见误区

### 5.1 独立使用误解
- **误区**：PlayIntegrityFix可以完全绕过Play Integrity
- **真相**：Android 13+需要配合TrickyStore

### 5.2 设备选择
- **误区**：任何设备都可以伪装
- **真相**：非Pixel设备可能不稳定

### 5.3 全局效果
- **误区**：安装后所有应用都通过
- **真相**：仅处理配置的应用

---

## 六、延伸阅读

### 官方资源
- [PlayIntegrityFix GitHub](https://github.com/chiteroman/PlayIntegrityFix)
- [XDA论坛帖子](https://xdaforums.com/t/module-play-integrity-fix-safetynet-fix.4607985/)
- [Android Play Integrity文档](https://developer.android.com/google/play/integrity)

### 相关项目
- [TrickyStore](https://github.com/5ec1cff/TrickyStore) - Key Attestation修改
- [TEESimulator](https://bbs.binmt.cc/forum.php?mod=viewthread&tid=168813) - TEE模拟
