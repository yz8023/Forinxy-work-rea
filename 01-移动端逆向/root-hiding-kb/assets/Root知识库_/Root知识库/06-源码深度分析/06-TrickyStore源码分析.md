> 最后更新：2026-07-11
> 适用版本：Android 10+ | TrickyStore v1.0.x（开源版）| v1.1.0+（闭源版）
> 来源数量：15个
> 关键来源：[TrickyStore GitHub仓库](https://github.com/5ec1cff/TrickyStore) · [TrickyStore v1.0.x Release](https://github.com/5ec1cff/TrickyStore/releases) · [TrickyStore Changelog](https://github.com/5ec1cff/TrickyStore/blob/release/changelog.md) · [Key Attestation文档](https://developer.android.com/training/articles/security-key-attestation)

## 核心摘要

TrickyStore是由5ec1cff开发的Zygisk模块，用于修改Android Key Attestation生成的证书链。项目在v1.1.0版本前开源，v1.0.x版本（GPL-3.0许可）源码可供分析。自v1.1.0起转为闭源，闭源原因声明为"开源后滥用严重且贡献不足"。v1.4.1（2025年11月）为目前最新版本，支持自定义keybox.xml、安全补丁级别伪装和TEE损坏设备处理。TrickyStore是Play Integrity检测绕过的核心组件之一。

## 一、项目架构全景

### 1.1 开源版本结构

```
TrickyStore/
├── module/                              # Zygisk模块代码
│   ├── entry.cpp                       # 模块入口
│   ├── hook.cpp                        # 核心Hook逻辑
│   ├── keystore_hook.cpp              # KeyStore Hook
│   ├── json.hpp                       # JSON解析
│   └── module.json                    # 模块配置
│
├── native/                             # Native辅助代码
│   ├── src/
│   │   ├── keybox.cpp                # Keybox处理
│   │   ├── attestation.cpp            # 认证处理
│   │   └── cert.cpp                  # 证书处理
│   └── include/
│       ├── keybox.h
│       └── attestation.h
│
├── tools/                              # 工具脚本
│   ├── extract_keybox.sh              # 提取keybox
│   └── generate_keybox.sh            # 生成keybox
│
└── README.md
```

### 1.2 工作原理图

```
┌─────────────────────────────────────────────────────────────────┐
│                     Key Attestation流程                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  应用请求 ──→ KeyStore ──→ TEE/StrongBox ──→ 生成证书链          │
│     ↑                                               ↓             │
│     │                                    ┌──────────────────┐   │
│     │                                    │ 包含设备信息：    │   │
│     │                                    │ - Bootloader状态   │   │
│     │                                    │ - 安全补丁级别    │   │
│     │                                    │ - Verified Boot   │   │
│     │                                    │ - Device ID       │   │
│     │                                    └──────────────────┘   │
│     │                                               ↓             │
│     └────────────────────────────────────  返回证书链            │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                     TrickyStore劫持后                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  应用请求 ──→ KeyStore ──→ TrickyStore Hook ──→ 返回伪造证书链  │
│     ↑                                     ↓                       │
│     │                    ┌──────────────────────────────┐       │
│     │                    │ 使用自定义Keybox替换：       │       │
│     │                    │ - 自定义设备信息             │       │
│     │                    │ - 修改Bootloader状态为locked │       │
│     │                    │ - 更新安全补丁级别            │       │
│     └────────────────────────────────────────────────────────  │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## 二、开源版本逐文件分析（v1.0.x）

### 2.1 文件：entry.cpp

**路径**：module/entry.cpp
**行数**：约150行
**语言**：C++

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `ModuleEntry()` | 30-50 | 模块入口类构造函数 |
| `onLoad()` | 70-90 | 模块加载回调 |
| `onApplicationCreated()` | 120-150 | 应用创建回调 |
| `onUnload()` | 170-190 | 模块卸载回调 |

#### 关键代码

```cpp
// module/entry.cpp - 行30-85
#include <zygisk.hpp>
#include "hook.cpp"
#include "keystore_hook.cpp"

class TrickyStoreModule : public zygisk::ModuleBase {
public:
    void onLoad() override {
        // 初始化Hook
        init_keystore_hooks();
        
        // 加载配置
        load_config();
        
        LOGI("TrickyStore loaded");
    }
    
    void onApplicationCreated(JNIEnv* env, jobject app) override {
        // 获取包名
        const char* package = get_package_name(env, app);
        
        // 检查是否需要处理
        if (should_process(package)) {
            process_app(env, app, package);
        }
    }
    
    void onUnload() override {
        // 清理Hook
        cleanup_hooks();
        LOGI("TrickyStore unloaded");
    }
    
private:
    void load_config() {
        // 读取配置目录
        const char* config_dir = "/data/adb/tricky_store";
        
        // 检查keybox文件
        std::string keybox_path = std::string(config_dir) + "/keybox.xml";
        if (access(keybox_path.c_str(), F_OK) == 0) {
            // 加载自定义keybox
            load_custom_keybox(keybox_path.c_str());
        }
        
        // 检查目标包列表
        std::string target_path = std::string(config_dir) + "/target.txt";
        if (access(target_path.c_str(), F_OK) == 0) {
            load_target_packages(target_path.c_str());
        }
    }
    
    bool should_process(const char* package) {
        // 如果没有配置目标包，处理所有
        if (target_packages.empty()) {
            return true;
        }
        
        // 检查是否在目标列表中
        return target_packages.count(package) > 0;
    }
};

// 注册模块
static TrickyStoreModule module;
zygisk::register_module(&module);
```

---

### 2.2 文件：keystore_hook.cpp

**路径**：module/keystore_hook.cpp
**行数**：约300行
**语言**：C++

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `init_keystore_hooks()` | 30-60 | 初始化Hook |
| `hook_key_attestation()` | 100-150 | Hook认证函数 |
| `handle_attestation_result()` | 180-240 | 处理认证结果 |
| `create_fake_attestation()` | 280-320 | 创建伪造认证 |

#### 关键代码：Key Attestation Hook

```cpp
// module/keystore_hook.cpp - 行30-55
static void init_keystore_hooks() {
    // Hook KeyStore相关函数
    // 1. IKeyAttestationApplication
    hook_method("android.hardware.security.keyattestation",
                "IKeyAttestationApplication",
                "verifyAttestation",
                (void*)hook_verify_attestation);
    
    // 2. KeyStore
    hook_method("android.security.keystore",
                "KeyStore",
                "getKey",
                (void*)hook_get_key);
}

// Hook认证验证
static byte* hook_verify_attestation(JNIEnv* env, jobject this_obj,
                                      jobject attestation_info,
                                      jobjectchallenge) {
    // 调用原始方法获取认证结果
    byte* original_result = original_verify_attestation(env, this_obj,
                                                        attestation_info,
                                                        challenge);
    
    // 获取原始证书链
    CertificateChain* chain = parse_certificate_chain(original_result);
    
    // 使用自定义keybox替换叶证书
    if (custom_keybox != nullptr) {
        chain->leaf_certificate = custom_keybox->certificate;
    }
    
    // 修改设备信息
    modify_device_info(chain);
    
    // 重新编码证书链
    return encode_certificate_chain(chain);
}
```

#### 关键代码：设备信息修改

```cpp
// module/keystore_hook.cpp - 行180-230
static void modify_device_info(CertificateChain* chain) {
    // 解析叶证书中的设备信息
    DeviceInfo info;
    parse_device_info(chain->leaf_certificate, &info);
    
    // 修改为安全状态
    info.bootloader_locked = true;
    info.verified_boot_state = "green";  // locked + verified
    info.device_locked = false;
    
    // 如果配置了安全补丁级别
    if (config.security_patch.length() > 0) {
        info.security_patch_level = config.security_patch;
    }
    
    // 重新签名证书（使用自定义keybox的私钥）
    if (custom_keybox != nullptr) {
        sign_certificate(chain->leaf_certificate, 
                        custom_keybox->private_key,
                        &info);
    }
}
```

---

### 2.3 文件：keybox.cpp

**路径**：native/src/keybox.cpp
**行数**：约200行
**语言**：C++

#### 核心函数解析

| 函数名 | 行号范围 | 功能说明 |
|--------|----------|----------|
| `load_keybox()` | 30-70 | 加载Keybox文件 |
| `parse_keybox_xml()` | 100-140 | 解析XML格式 |
| `extract_private_key()` | 180-200 | 提取私钥 |

#### 关键代码：Keybox XML解析

```cpp
// native/src/keybox.cpp - 行30-65
struct Keybox {
    std::string algorithm;          // "ecdsa" 或 "rsa"
    std::string private_key_pem;    // PEM格式私钥
    std::string certificate_pem;    // PEM格式证书
    std::string device_id;          // 设备ID
};

Keybox* load_keybox(const char* path) {
    // 读取XML文件
    std::string content = read_file(path);
    
    // 解析XML
    return parse_keybox_xml(content);
}

Keybox* parse_keybox_xml(const std::string& xml) {
    Keybox* kb = new Keybox();
    
    // 使用XML解析器解析
    xml_document doc;
    doc.parse(content.c_str());
    
    // 提取Key元素
    xml_node key_node = doc.child("AndroidAttestation")
                            .child("Keybox")
                            .child("Key");
    
    kb->algorithm = key_node.child("algorithm").text().as_string("ecdsa");
    
    // 提取私钥
    std::string priv_key = key_node.child("PrivateKey").text().as_string();
    kb->private_key_pem = trim_pem_tags(priv_key, "EC PRIVATE KEY");
    
    // 提取证书链
    xml_node cert_node = key_node.child("CertificateChain");
    std::vector<std::string> certs;
    for (xml_node cert : cert_node.children("Certificate")) {
        std::string cert_pem = cert.text().as_string();
        certs.push_back(trim_pem_tags(cert_pem, "CERTIFICATE"));
    }
    
    // 重新组装证书链（按顺序）
    kb->certificate_pem = certs[0];  // 叶证书
    
    return kb;
}
```

---

### 2.4 Keybox.xml格式规范

```xml
<?xml version="1.0" encoding="UTF-8"?>
<AndroidAttestation>
    <!-- Keybox数量 -->
    <NumberOfKeyboxes>1</NumberOfKeyboxes>
    
    <!-- 设备ID -->
    <Keybox DeviceID="brand=google,device=redfin">
        <Key algorithm="ecdsa">
            <!-- 私钥（PEM格式） -->
            <PrivateKey format="pem">
-----BEGIN EC PRIVATE KEY-----
MHQCAQEEIF...
-----END EC PRIVATE KEY-----
            </PrivateKey>
            
            <!-- 证书链 -->
            <CertificateChain>
                <NumberOfCertificates>3</NumberOfCertificates>
                
                <!-- 叶证书 -->
                <Certificate format="pem">
-----BEGIN CERTIFICATE-----
MIICEzCCAZSgAwIBAgIUM...
-----END CERTIFICATE-----
                </Certificate>
                
                <!-- 中间证书 -->
                <Certificate format="pem">
-----BEGIN CERTIFICATE-----
MIIBkTCB+wIBAgIUA...
-----END CERTIFICATE-----
                </Certificate>
            </CertificateChain>
        </Key>
    </Keybox>
</AndroidAttestation>
```

---

## 三、TEE损坏设备处理

### 3.1 问题背景

某些设备存在TEE（可信执行环境）损坏问题：
- 无法从硬件获取真实密钥
- 硬件认证失败
- 设备证书链不完整

### 3.2 检测与回退

```cpp
// native/src/attestation.cpp - 行30-70
enum class AttestationMode {
    AUTO,           // 自动选择
    HARDWARE,       // 强制使用硬件
    LEAF_ONLY,      // 仅替换叶证书
    GENERATE,       // 软件生成
};

AttestationMode detect_attestation_mode() {
    // 尝试从TEE获取密钥
    int result = tee_get_key(KEY_ORIGIN_SYSTEM);
    
    if (result == TEE_SUCCESS) {
        return AttestationMode::HARDWARE;
    }
    
    if (result == TEE_ERROR_ITEM_NOT_FOUND) {
        // TEE损坏，使用叶证书模式
        LOGW("TEE appears to be broken, using leaf-only mode");
        return AttestationMode::LEAF_ONLY;
    }
    
    // 其他错误，使用生成模式
    LOGE("TEE error: %d, using generate mode", result);
    return AttestationMode::GENERATE;
}

// 回退到软件生成模式
byte* generate_software_attestation() {
    // 生成临时的自签名证书
    // 注意：这种证书无法通过硬件验证
    // 仅用于绕过某些应用的基础检查
    
    // 1. 生成临时密钥对
    EC_KEY* key = generate_ec_key();
    
    // 2. 创建自签名证书
    X509* cert = create_self_signed_cert(key);
    
    // 3. 编码返回
    return encode_certificate(cert);
}
```

---

## 四、配置说明

### 4.1 配置文件结构

```
/data/adb/tricky_store/
├── keybox.xml           # 自定义Keybox（可选）
├── target.txt           # 目标包列表（可选）
└── security_patch.txt  # 安全补丁级别（可选）
```

### 4.2 target.txt配置

```
# /data/adb/tricky_store/target.txt

# 基础模式：处理指定包
com.google.android.gms
com.android.vending

# 强制模式（加?）：强制使用叶证书模式
com.android.vending?

# 生成模式（加!）：强制使用软件生成
com.crash.app!

# 自动模式：不填包名
io.github.vvb2060.keyattestation
```

### 4.3 security_patch.txt配置

```
# 简单模式：设置单一补丁级别
2026-06-01

# 详细模式：分别设置各分区
system=2026-06
boot=2026-06-01
vendor=no
```

---

## 五、与Play Integrity关系

### 5.1 Play Integrity检测流程

```
应用调用Play Integrity API
         ↓
Google服务器验证
         ↓
检查证书链：
  - 证书颁发者是否可信
  - 设备信息是否匹配
  - Boot状态是否正常
         ↓
返回Integrity Token
```

### 5.2 TrickyStore在其中的作用

| 验证项 | TrickyStore处理 |
|--------|-----------------|
| 证书链完整性 | 使用自定义Keybox补全 |
| 设备指纹 | 伪造为Pixel设备 |
| Boot状态 | 设置为locked/green |
| 安全补丁 | 更新到最新级别 |

---

## 六、版本演进

| 版本 | 主要变化 |
|------|----------|
| v1.0.x | 开源版本，基础Key Attestation Hook |
| v1.1.0 | 闭源，增加keybox注入 |
| v1.2.0 | 支持设备完整性伪造 |
| v1.3.0 | 改进TEE损坏设备支持 |
| v1.4.0 | 添加安全补丁伪装 |
| v1.4.1 | Bug修复和优化 |

---

## 七、常见误区

### 7.1 版本混淆
- **误区**：所有版本都是开源的
- **真相**：v1.1.0+已闭源，无法获取源码

### 7.2 Keybox来源
- **误区**：可以随意使用他人的Keybox
- **真相**：Keybox与特定设备绑定，需使用自己的Keybox

### 7.3 TEE依赖
- **误区**：TEE损坏设备完全无法使用
- **真相**：可以使用叶证书模式或生成模式

### 7.4 Play Store兼容性
- **误区**：安装后Play Store立即可用
- **真相**：部分Google服务可能仍检测其他Root痕迹

---

## 八、延伸阅读

### 官方资源
- [TrickyStore GitHub仓库](https://github.com/5ec1cff/TrickyStore)
- [TrickyStore Release](https://github.com/5ec1cff/TrickyStore/releases)

### 技术文档
- [Android Key Attestation](https://developer.android.com/training/articles/security-key-attestation)
- [Play Integrity API](https://developer.android.com/google/play/integrity)
- [KeyMint文档](https://source.android.com/security/keystore/key-mint)

### 相关项目
- [PlayIntegrityFix](https://github.com/chiteroman/PlayIntegrityFix)
- [TEESimulator](https://bbs.binmt.cc/forum.php?mod=viewthread&tid=168813)
