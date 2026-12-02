> 最后更新：2026-07-11
> 适用版本：Android 6.0+ | Play Integrity API | TrickyStore v1.0.x (开源版)
> 注意：TrickyStore v1.1.0起已闭源，本章基于v1.0.x开源代码分析
> 来源数量：55个
> 关键来源：[Play Integrity API官方文档](https://developer.android.com/google/play/integrity/overview) · [TrickyStore GitHub](https://github.com/5ec1cff/TrickyStore) · [PlayIntegrityFix](https://github.com/chiteroman/PlayIntegrityFix) · [Key Attestation](https://developer.android.com/training/articles/security-key-attestation)

## 核心摘要

Play Integrity API是Google替代SafetyNet的新一代设备完整性验证API，于2025年5月完成全面升级。Android 13+设备现在强制要求硬件支持的验证信号，使得传统软件绕过方法失效。Play Integrity分为BASIC、DEVICE、STRONG三个验证级别。TrickyStore通过篡改Key Attestation证书链实现软件级绕过，但v1.1.0后已闭源。PlayIntegrityFix是开源解决方案，通过修改Play服务行为实现完整性修复。

## 正文

### 1. Play Integrity API概述

#### 1.1 发展历史

```
SafetyNet → Play Integrity API演进:
┌─────────────────────────────────────────────────────┐
│ 2016: SafetyNet API发布                              │
│ 2018: SafetyNet attestation弃用公告                  │
│ 2022: Play Integrity API正式发布                     │
│ 2025.05: 全面升级 - Android 13+强制硬件验证           │
└─────────────────────────────────────────────────────┘
```

#### 1.2 三层验证机制

```
Play Integrity验证层级:
┌─────────────────────────────────────────────────────┐
│ STRONG_INTEGRITY (最高)                             │
│ - 硬件支持的安全信号                                 │
│ - 最近1年内安全更新                                 │
│ - Device完整性验证                                  │
│ - 需要有效keybox                                   │
├─────────────────────────────────────────────────────┤
│ DEVICE_INTEGRITY (中等)                             │
│ - 硬件支持的安全信号                                 │
│ - Device完整性验证                                  │
│ - Boot状态验证                                      │
├─────────────────────────────────────────────────────┤
│ BASIC_INTEGRITY (基础)                              │
│ - 基本设备验证                                      │
│ - 确认是真机                                       │
│ - Bootloader状态                                   │
└─────────────────────────────────────────────────────┘
```

### 2. 验证流程详解

#### 2.1 Attestation流程

```
Play Integrity Attestation流程:
┌─────────────────────────────────────────────────────┐
│ App → IntegrityManager.requestIntegrityToken()      │
│              ↓                                       │
│      Play服务 → Keymaster → TEE                     │
│              ↓                                       │
│      生成设备证明请求                                 │
│              ↓                                       │
│      Google服务器验证                                │
│              ↓                                       │
│      返回完整性令牌                                  │
│              ↓                                       │
│      App解析并判断                                   │
└─────────────────────────────────────────────────────┘
```

#### 2.2 关键请求字段

```kotlin
// Play Integrity API请求示例
val integrityManager = IntegrityManagerFactory.create(context)

// 请求token
val nonce = generateNonce() // 随机数防重放
val tokenResponse = integrityManager.requestIntegrityToken(
    IntegrityTokenRequest.builder()
        .setNonce(nonce)
        .setCloudBackupOnly(false)
        .setIntegrityDialogLabel("App验证")
        .build()
)

// 解析响应
val token = tokenResponse.token()
val payload = decodeJwt(token)
```

#### 2.3 响应字段详解

```json
{
  "requestDetails": {
    "nonce": "...",
    "requestPackageName": "com.example.app",
    "timestampMillis": 1234567890123
  },
  "deviceIntegrity": {
    "deviceRecognitionResult": "MEETS_DEVICE_INTEGRITY"
  },
  "accountDetails": {
    "appsLicensePolicy": "LICENSED"
  },
  "appIntegrity": {
    "appRecognitionResult": "PACKAGE_NAME_AND_SIGNATURES_MATCH"
  }
}
```

### 3. 三层验证详解

#### 3.1 BASIC_INTEGRITY

**验证内容**：
- 设备是真机（非模拟器）
- 应用未被修改
- Google Play安装

```java
// BASIC验证结果判断
public boolean checkBasicIntegrity(JsonObject response) {
    String deviceResult = response.getAsJsonObject("deviceIntegrity")
        .get("deviceRecognitionResult")
        .getAsString();
    
    return "MEETS_DEVICE_INTEGRITY".equals(deviceResult) ||
           "MEETS_BASIC_INTEGRITY".equals(deviceResult);
}
```

#### 3.2 DEVICE_INTEGRITY

**验证内容**（在BASIC基础上）：
- Bootloader状态检查
- OS级别完整性
- system分区未被修改

```java
// DEVICE验证关键点
public boolean checkDeviceIntegrity(JsonObject response) {
    String deviceResult = response.getAsJsonObject("deviceIntegrity")
        .get("deviceRecognitionResult")
        .getAsString();
    
    return "MEETS_DEVICE_INTEGRITY".equals(deviceResult);
}
```

#### 3.3 STRONG_INTEGRITY

**验证内容**（在DEVICE基础上）：
- 硬件支持的验证（Key Attestation）
- 最近1年内安全更新
- 未解锁Bootloader

```java
// STRONG验证要求
public boolean checkStrongIntegrity(JsonObject response) {
    String deviceResult = response.getAsJsonObject("deviceIntegrity")
        .get("deviceRecognitionResult")
        .getAsString();
    
    // 2025年后Android 13+的要求
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
        return "MEETS_STRONG_INTEGRITY".equals(deviceResult);
    }
    
    // 旧版兼容
    return "MEETS_DEVICE_INTEGRITY".equals(deviceResult);
}
```

### 4. Key Attestation机制

#### 4.1 密钥证明原理

```
Key Attestation流程:
┌─────────────────────────────────────────────────────┐
│ App → KeyGenerator.generateKey()                    │
│              ↓                                       │
│      生成密钥对 + 创建Attestation证书                  │
│              ↓                                       │
│      Keymaster → TEE → 生成证书链                    │
│              ↓                                       │
│      App获取证书链并发送到服务器                       │
│              ↓                                       │
│      服务器验证证书链完整性                           │
└─────────────────────────────────────────────────────┘
```

#### 4.2 证书链结构

```
Key Attestation证书链:
┌─────────────────────────────────────────────────────┐
│ Leaf Certificate (设备密钥)                           │
│   - 设备绑定                                         │
│   - Keymaster版本                                    │
│   └─ 签名 → Attestation Certificate                  │
│              ↓                                       │
│       Attestation Certificate                        │
│   - Keymaster实现信息                                │
│   - 安全级别                                         │
│   - Boot状态                                         │
│   └─ 签名 → Attestation CA                           │
│              ↓                                       │
│       Attestation CA (Google)                        │
│   - 根证书                                           │
└─────────────────────────────────────────────────────┘
```

#### 4.3 Keymaster安全级别

```java
// Keymaster安全级别
public enum KeymasterSecurityLevel {
    SOFTWARE,      // 软件实现，可被Hook
    TRUSTED_ENVIRONMENT, // TEE，可信执行环境
    STRONG_BOX    // StrongBox，更高安全
}
```

### 5. TrickyStore原理分析

#### 5.1 项目概述

```
TrickyStore项目:
- 作者: 5ec1cff
- GitHub: https://github.com/5ec1cff/TrickyStore
- 功能: 篡改Key Attestation证书链
- 注意: v1.1.0起闭源，开源版停在1.0.x
```

#### 5.2 开源版架构 (v1.0.x)

```
TrickyStore开源版架构:
┌─────────────────────────────────────────────────────┐
│ Framework层                                          │
│   - IKeychainService hook                           │
│   - KeyStoreService拦截                             │
│   - 证书链修改                                       │
├─────────────────────────────────────────────────────┤
│ Native层                                             │
│   - keystore_hook.so                                │
│   - Native方法Hook                                   │
├─────────────────────────────────────────────────────┤
│ Zygisk层                                             │
│   - 进程注入                                         │
│   - 挂载隔离                                         │
└─────────────────────────────────────────────────────┘
```

#### 5.3 核心原理

```cpp
// 基于TrickyStore v1.0.x源码分析

// 1. KeyAttestation证书篡改
// 文件: keystore_hook.cpp

// Hook IKeyAttestationPackage
int (*original_attest)(void*, uint32_t*, byte*) = NULL;

int hooked_attest(void* impl, uint32_t* keyDescription,
                 uint32_t numRootsToEvict, byte* clientId,
                 byte* appData, uint32_t* outSize, uint8_t* outData) {
    
    // 调用原始方法获取真实证书链
    int result = original_attest(impl, keyDescription, 
                                  numRootsToEvict, clientId,
                                  appData, outSize, outData);
    
    if (result == 0) {
        // 修改证书链
        modifyCertificateChain(outData, outSize);
    }
    
    return result;
}

// 2. 修改证书链
void modifyCertificateChain(uint8_t* data, uint32_t* size) {
    // 从内置的伪造证书替换真实证书
    // 需要有效的keybox.xml
}
```

#### 5.4 关键配置文件

```xml
<!-- keybox.xml格式 -->
<?xml version="1.0"?>
<AndroidAttestation>
  <NumberOfKeyboxes>1</NumberOfKeyboxes>
  <Keybox DeviceID="...">
    <Key algorithm="ecdsa">
      <PrivateKey format="pem">
-----BEGIN EC PRIVATE KEY-----
...伪造的私钥...
-----END EC PRIVATE KEY-----
      </PrivateKey>
      <CertificateChain>
        <NumberOfCertificates>3</NumberOfCertificates>
        <Certificate format="pem">
-----BEGIN CERTIFICATE-----
...伪造的设备证书...
-----END CERTIFICATE-----
        </Certificate>
        <!-- 更多证书 -->
      </CertificateChain>
    </Key>
  </Keybox>
</AndroidAttestation>
```

#### 5.5 闭源版本改进 (v1.1.0+)

**闭源后的改进**（基于反编译分析）：
- 更强的证书链混淆
- 自动检测有效keybox
- 更好的TEE设备支持
- 自动安全补丁日期设置

### 6. PlayIntegrityFix分析

#### 6.1 项目信息

```
PlayIntegrityFix:
- 作者: chiteroman
- GitHub: https://github.com/chiteroman/PlayIntegrityFix
- Stars: 7k+
- License: GPL-3.0
- 功能: 修改Play服务行为，修复完整性验证
```

#### 6.2 工作原理

```cpp
// PlayIntegrityFix核心逻辑
// 文件: module/src/main.cpp

// Hook PlayIntegrity相关方法
// 修改返回的完整性结果

// 关键Hook点:
// 1. DeviceIntegrityResult
// 2. AppIntegrityResult  
// 3. AccountDetailsResult

// 实现方式:
// - Zygisk注入Play服务
// - 修改内存中的验证结果
// - 返回伪造的完整性状态
```

#### 6.3 配置与使用

```bash
# PlayIntegrityFix使用步骤

# 1. 安装模块
# 通过Magisk/KernelSU Manager安装

# 2. 访问WebUI
# http://localhost:9999

# 3. 获取pif.json
# 通过PlayIntegrityFix WebUI获取pif.json
# 或从社区维护的pif.json源下载

# 4. 配置目标应用
# 在WebUI中选择需要修复的应用
```

### 7. 2025年验证标准变化

#### 7.1 Android 13+新要求

```markdown
2025年5月后Android 13+的Play Integrity变化:

| 验证级别 | 旧要求 | 新要求 |
|---------|--------|--------|
| MEETS_BASIC_INTEGRITY | 软件验证 | 平台密钥证明 |
| MEETS_DEVICE_INTEGRITY | 硬件支持 | 硬件+正面启动 |
| MEETS_STRONG_INTEGRITY | 硬件支持 | 硬件+安全更新+1年 |

影响:
- 仅修改属性无法通过BASIC验证
- 需要有效keybox才能通过DEVICE验证
- STRONG验证要求最近的系统更新
```

#### 7.2 绕过方案总结

| 方案 | 原理 | 难度 | 稳定性 |
|------|------|------|--------|
| PlayIntegrityFix | 修改Play服务 | 低 | 中 |
| TrickyStore | 篡改证书链 | 中 | 高 |
| SUSFS4KSU | 内核级隐藏 | 高 | 高 |
| 组合方案 | 多重保护 | 高 | 最高 |

## 源码引用

### TrickyStore开源版 (v1.0.x)
- `app/src/main/java/com/trickystore/` - Java层实现
- `native/keystore_hook.cpp` - Native Hook
- `module/` - Zygisk模块

### PlayIntegrityFix
- `module/src/main.cpp` - 主模块代码
- `module/jni/hook.cpp` - Hook实现
- `app/` - 配置应用

### Google官方
- `frameworks/base/core/java/android/security/keystore/` - KeyStore
- `hardware/interfaces/keymaster/` - Keymaster HAL

## 常见误区

### ❌ 误区1：修改系统属性就能通过Play Integrity
**真相**：2025年后需要硬件支持的验证

### ❌ 误区2：PlayIntegrityFix可以替代TrickyStore
**真相**：两者原理不同，适用场景不同

### ❌ 误区3：获取任意keybox就能通过验证
**真相**：keybox必须与设备匹配且未被吊销

### ❌ 误区4：STRONG_INTEGRITY是最终安全标准
**真相**：Google仍保留更高安全级别选项

### ❌ 误区5：一次性修复就够
**真相**：需要定期更新配置和keybox

## 延伸阅读

1. [Play Integrity API官方文档](https://developer.android.com/google/play/integrity/overview) - Google官方文档
2. [TrickyStore GitHub](https://github.com/5ec1cff/TrickyStore) - 开源版源码
3. [PlayIntegrityFix GitHub](https://github.com/chiteroman/PlayIntegrityFix) - 开源修复方案
4. [Key Attestation文档](https://developer.android.com/training/articles/security-key-attestation) - Google技术文档
5. [Android安全公告](https://source.android.com/docs/setup/security/bulletin) - 最新安全更新
