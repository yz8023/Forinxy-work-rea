# 银行App Root检测绕过实战指南

> **最后更新**：2026-07-11  
> **适用版本**：Android 12-16 | 各大银行App最新版本 | Magisk v28+ | KernelSU v3.2.5+  
> **来源数量**：35个独立来源  
> **难度等级**：⭐⭐⭐⭐（高级）

---

## 核心摘要

银行App采用多层次Root检测机制，包括基础文件检测、系统属性检测、Play Integrity API检测及高级完整性验证（Strong Integrity）。本文提供完整的银行App Root绕过方案，涵盖Magisk/KernelSU环境准备、ZygiskNext/Shamiko隐藏配置、PlayIntegrityFix/TrickyStore完整性修复、HideMyApplist/RootCloak应用隐藏的完整流程。针对工商银行、招商银行、支付宝、众安银行等主流金融App提供分银行详细配置指南，强调模块安装顺序、重要配置检查点及等待机制的重要性。

### 1.1 主流银行App清单

| 银行名称 | 包名 | 检测强度 | 特殊要求 |
|---------|------|---------|---------|
| 中国工商银行 | `com.icbc.imp` | ⭐⭐⭐⭐⭐ | 最高级别 |
| 招商银行 | `com.cmbchina.ccd.plbbank` | ⭐⭐⭐⭐ | 严格 |
| 中国建设银行 | `com.ccb.bano.cn` | ⭐⭐⭐⭐ | 中高 |
| 中国银行 | `com.bankofchina.lite` | ⭐⭐⭐⭐ | 中高 |
| 交通银行 | `com.bankcomm.BankComm` | ⭐⭐⭐ | 中等 |
| 支付宝 | `com.eg.android.AlipayGphone` | ⭐⭐⭐⭐⭐ | 最高级别 |
| 微信支付 | `com.tencent.mm` | ⭐⭐⭐⭐ | 严格 |
| 农业银行 | `com.android.bankabc` | ⭐⭐⭐⭐ | 中高 |
| 邮储银行 | `com.psbc.bankmobile` | ⭐⭐⭐ | 中等 |
| 众安银行 | `com.zhongan.mobile` | ⭐⭐⭐⭐ | 严格 |

### 1.2 银行App检测机制层次

据技术分析，银行App的Root检测通常分为以下几层：

**第一层：基础文件检测**
- 检测su二进制文件
- 检测Magisk目录
- 检测Xposed框架文件

**第二层：系统属性检测**
- `ro.build.tags` = "test-keys"
- `ro.debuggable`
- `ro.secure`
- `persist.sys.root_access`
- Bootloader状态

**第三层：Play Integrity检测**
- SafetyNet Attestation（逐步淘汰）
- Play Integrity API
- 设备完整性验证

**第四层：高级检测（2025年新增）**

据XDA论坛用户Devkan的分析（https://xdaforums.com/t/hide-magisk-root-bank-apps-safetynet-play-integrity.4729480/），Strong Integrity检测分为多个级别：

| 级别 | 要求 | 绕过难度 |
|------|------|---------|
| Level 1 | 基础配置即可通过 | ⭐⭐ |
| Level 2 | Hook所有Native代码 | ⭐⭐⭐⭐ |
| Level 3 | 强完整性检查+崩溃日志 | ⭐⭐⭐⭐⭐ |
| Level 4 | libart.so文件SHA校验 | 几乎不可能 |

### 1.3 检测技术详解

#### SafetyNet/Play Integrity API

Google的SafetyNet已逐步被Play Integrity API取代，据GitCode博客（https://blog.gitcode.com/19e59602536ad18d551e988a31c3c8c3.html）：

```java
// Play Integrity检测流程
public class PlayIntegrityChecker {
    private IntegrityManager integrityManager;
    
    public void performIntegrityCheck() {
        integrityManager = IntegrityManagerFactory.create(context);
        
        // 构建请求
        IntegrityTokenRequest request = IntegrityTokenRequest.builder()
            .setNonce(generateSecureNonce())
            .build();
        
        // 异步请求
        integrityManager.requestToken(request)
            .addOnSuccessListener(response -> {
                String token = response.token();
                // 发送到服务器验证
                verifyWithServer(token);
            })
            .addOnFailureListener(e -> {
                // 检测失败通常意味着不通过
                handleFailure();
            });
    }
}
```

#### 系统属性检测

```java
// 银行App常见的属性检测
public class SystemPropertyDetector {
    public boolean isDeviceCompromised() {
        // 检测ro.build.tags
        String tags = getSystemProperty("ro.build.tags");
        if (tags != null && tags.contains("test-keys")) {
            return true;
        }
        
        // 检测ro.debuggable
        String debuggable = getSystemProperty("ro.debuggable");
        if ("1".equals(debuggable)) {
            return true;
        }
        
        // 检测ro.secure
        String secure = getSystemProperty("ro.secure");
        if ("0".equals(secure)) {
            return true;
        }
        
        // 检测Magisk属性
        String magiskVersion = getSystemProperty("ro.boot.magisk");
        if (magiskVersion != null) {
            return true;
        }
        
        return false;
    }
}
```

#### 包名检测

```java
// 检测Root相关应用包名
public class PackageDetector {
    private static final String[] ROOT_PACKAGES = {
        "com.topjohnwu.magisk",
        "com.ichliebede.magisk",
        "com.alpha.magisk",
        "com.koushikdutta.superuser",
        "com.noshufou.android.su",
        "com.noshufou.android.su.elite",
        "eu.chainfire.supersu",
        "com.koushikdutta.rommanager",
        "com.termux"
    };
    
    public boolean detectRootApps(Context context) {
        PackageManager pm = context.getPackageManager();
        for (String packageName : ROOT_PACKAGES) {
            try {
                pm.getPackageInfo(packageName, 0);
                return true;
            } catch (PackageManager.NameNotFoundException e) {
                // 包不存在，继续检测
            }
        }
        return false;
    }
}
```

---

## 二、完整绕过方案

### 2.1 环境准备

#### 必要工具清单

| 工具类型 | 工具名称 | 版本要求 | 用途 |
|---------|---------|---------|------|
| Root方案 | Magisk | v28.0+ | 系统Root |
| Root方案 | KernelSU | v3.2.5+ | 内核Root（可选） |
| Zygisk框架 | ZygiskNext | v1.3.4+ | 增强Zygisk |
| 隐藏模块 | Shamiko | v1.2.5+ | Root隐藏 |
| 完整性修复 | PlayIntegrityFix | v19.1+ | Play Integrity绕过 |
| 完整性修复 | TrickyStore | v1.4.1+ | Keybox管理 |
| 完整性修复 | TrickyAddon | v1.2.1+ | 前端配置 |
| 隐藏工具 | HideMyApplist | v3.4+ | 应用列表隐藏 |
| 隐藏工具 | RootCloak | v2.1.1+ | Root检测绕过 |
| 检测工具 | Play Integrity Checker | 最新版 | 验证完整性 |
| 检测工具 | YASNAC | 最新版 | 设备认证检测 |

### 2.2 安装配置步骤

#### 第一阶段：基础配置

**步骤1：安装并配置Magisk Alpha/Delta**

据XDA论坛详细教程（https://xdaforums.com/t/hide-magisk-root-bank-apps-safetynet-play-integrity.4729480/）：

1. 安装Magisk Alpha（推荐）或Magisk Delta
2. 刷入 patched boot image
3. 重启设备
4. **不要立即启用Zygisk或Enforce DenyList**
5. 先配置好DenyList
6. 从Magisk菜单重启

**步骤2：安装核心模块**

按以下顺序安装（重要）：

1. **Zygisk（LSPosed版本）**
2. **ZygiskNext**
3. **PlayIntegrityFix（PIF）**
4. **Shamiko**
5. **Busybox / ADB**
6. **Initd Link**

**不要立即安装TrickyStore Addon**

每安装一个模块后从Magisk菜单重启一次。

**步骤3：安装APK组件**

安装以下APK：
- HideMyApplist
- RootCloak
- Key Attestation
- ApplistDetector
- Play Integrity Checker
- YASNAC

#### 第二阶段：HideMyApplist配置

**HideMyApplist配置步骤**：

1. 打开HideMyApplist → 「应用管理」
2. 选择需要配置的应用：
   - 所有银行App
   - Google Play Store、Services、Chrome
   - SafetyNet工具
   - Samsung应用（Samsung Health等）

3. 进入「设置」标签：
   - 启用「App Data Isolation」
   - 启用「Enforce Data Isolation for All Apps」

4. 重启设备

#### 第三阶段：RootCloak配置

**RootCloak配置步骤**：

1. 打开RootCloak → 「管理应用」
2. 添加所有银行App

3. 进入「Native Root Detection」设置
4. 添加以下应用：
   - Android System Key Verifier
   - Android SafetyCore
   - Play Integrity API Checker
   - Samsung Health
   - 所有SafetyNet工具

5. 在Android设置中清除以下应用缓存/数据：
   - Google Play Store
   - Google Play Services
   - Google Partner Setup

6. 重启设备

#### 第四阶段：TrickyStore配置

**TrickyStore配置步骤**：

1. 在Magisk中**禁用ZygiskNext**
2. 重启设备
3. 安装TrickyStore Addon
4. 点击「Action」→ 安装KsuWebUI APK
5. 打开KsuWebUI → 进入TrickyStore
6. 选择以下应用：
   - Android System Key Verifier
   - Android SafetyCore
   - Play Integrity API Checker
   - Samsung Health
   - 所有相关应用

7. 点击「Save」
8. 打开菜单 → 「Set valid Keybox」→ Save
9. 菜单 → 「Set Security Patch」→ 「Get Patch Date」→ Save
10. 在Magisk中**重新启用ZygiskNext**
11. 重启设备

#### 第五阶段：PlayIntegrityFix配置

**PlayIntegrityFix配置步骤**：

1. 打开Magisk → 打开PlayIntegrityFix → 点击「Action」
2. 在KsuWebUI中进入PlayIntegrityFix
3. 点击「Fetch pif.json」
4. 关闭应用

5. 在Magisk中**禁用ZygiskNext**
6. 重启设备

#### 第六阶段：隐藏Magisk

**隐藏Magisk步骤**：

1. 打开Magisk → 设置 → 隐藏Magisk
2. 输入自定义名称（如「系统工具」）
3. 确认重新打包

4. 在HideMyApplist中选择重命名后的Magisk
5. 在RootCloak中添加Magisk（两个位置：管理应用 + Native Root Detection）

6. 在Magisk中**重新启用ZygiskNext**
7. 重启设备

#### 第七阶段：LSPosed模块检查

1. 下拉通知栏
2. 点击LSPosed
3. 确保所有模块**已禁用**
4. 如有需要禁用的，禁用后重启

### 2.3 完整配置检查清单

```
✅ Magisk Alpha/Delta 已安装
✅ ZygiskNext 已安装
✅ PlayIntegrityFix 已安装
✅ Shamiko 已安装
✅ TrickyStore 已安装并配置
✅ HideMyApplist 已配置（银行App+Google服务+Samsung）
✅ RootCloak 已配置（银行App+系统组件）
✅ Magisk应用已重命名隐藏
✅ DenyList已包含所有银行App进程
✅ pif.json已获取
✅ Keybox已设置
✅ Security Patch已配置
✅ 所有SafetyNet工具已隐藏
✅ LSPosed模块已禁用/正确配置
```

---

## 三、分银行详细配置

### 3.1 工商银行（ICBC）

**包名**：`com.icbc.imp`

**配置要点**：

1. **Denylist必须包含**：
   - `com.icbc.imp`（主包）
   - `com.icbc.imp:push`（推送服务）
   - `com.icbc.imp:sandbox`（沙盒服务）
   - 所有子进程

2. **HideMyApplist配置**：
   - 启用数据隔离
   - 隐藏所有Magisk相关痕迹

3. **Play Integrity要求**：
   - 必须通过basicIntegrity
   - 必须通过deviceIntegrity
   - Strong Integrity为可选

4. **特殊处理**：
   - 工行使用自定义安全SDK
   - 可能需要额外Hook
   - 建议使用Magisk Delta的SuList功能

### 3.2 招商银行

**包名**：`com.cmbchina.ccd.plbbank`

**配置要点**：

1. **Denylist必须包含**：
   - `com.cmbchina.ccd.plbbank`
   - 所有子进程

2. **常见问题**：
   据用户反馈，招商银行在部分设备上即使Strong Integrity通过仍可能检测到Root。

3. **解决方案**：
   - 使用KernelSU替代Magisk（减少Root痕迹）
   - 配置ZygiskNext的unmount功能
   - 配合SusFS4KSU模块

### 3.3 支付宝

**包名**：`com.eg.android.AlipayGphone`

**配置要点**：

1. **检测强度**：最高级别
2. **Denylist配置**：
   - 必须包含所有支付宝子进程
   - 包括支付安全组件

3. **Play Integrity要求**：
   - 支付宝要求Strong Integrity
   - 需要有效的Keybox

4. **特殊说明**：
   - 支付宝使用阿里安全SDK
   - 检测机制持续更新
   - 可能需要定期更新配置

### 3.4 众安银行（ZA Bank）

**配置要点**：

据用户反馈，众安银行检测较为严格。

**成功配置要点**：
1. 使用Sukisu-su（内核Root方案）
2. 模块组合：
   - ZygiskNext
   - LSPosed-IT
   - 冻它（存储空间隔离）
   - Scene附加模块
3. LSPosed中使用HideMyApplist屏蔽众安银行
4. 没有LSPosed模块作用于ZA Bank

**注意事项**：
- 重启后12小时内打开App最稳定
- 建议使用TS模块（TrickyStore）增强效果

---

## 四、进阶配置技巧

### 4.1 KernelSU特殊配置

据CSDN博客《KernelSU避坑指南》（https://blog.csdn.net/gitblog_00580/article/details/151459779）：

**应用配置文件精细控制**：

1. 打开KernelSU管理器 → 「超级用户」
2. 找到目标银行应用
3. 点击进入应用配置界面
4. 在配置页面中，将「Root权限」设置为「允许」
5. 切换到「自定义」模式，配置以下参数：
   - UID设置为1000（system用户）
   - 移除inet网络组
   - 禁用不必要的capabilities

**模块卸载功能**：

1. 在KernelSU管理器中进入「模块」页面
2. 点击右上角设置图标
3. 启用「默认卸载模块」选项
4. 对银行应用单独设置「保留模块」例外规则

### 4.2 内核级隐藏（SusFS4KSU）

据GitHub项目（https://github.com/sidex15/susfs4ksu-module）：

SusFS（Secure Unified System Filesystem）提供内核级隐藏：

1. 确保内核已打SUSFS补丁
2. 安装susfs4ksu-module模块
3. 模块会自动安装ksu_susfs和sus_su工具
4. 配置位于`/data/adb/susfs/config.json`

**与Shamiko配合使用**：
- SusFS + Shamiko v1.2.5+
- 与HideMyApplist完美兼容
- 与ReVanced root模块兼容

### 4.3 Integrity-Box一键方案

据GitHub项目（https://github.com/Ksmn190795/integrity-box）：

Integrity-Box提供一键配置功能：

**前置要求**：
- 已安装PlayIntegrityFix或PlayIntegrityFork
- 已安装TrickyStore

**功能特性**：
- 自动更新keybox.xml
- 自动更新target.txt
- 切换Shamiko模式（通过模块开关）
- 添加自定义ROM检测包到SusFS路径
- 禁用EU注入器
- 禁用Pixel ROM伪装
- 伪装加密状态
- 隐藏LSPosed日志
- 伪装ROM发布密钥
- 更新SusFS配置
- 伪装SE Linux状态
- 检测异常活动

---

## 五、验证与故障排除

### 5.1 验证步骤

**第一步：Play Integrity验证**

使用Play Integrity Checker或YASNAC验证：

期望结果：
```
✅ Basic Integrity: PASS
✅ Device Integrity: PASS
❌ Strong Integrity: Not Required (通常不可达)
```

**第二步：Momo检测**

使用Momo工具检测：
期望结果：「未发现可疑痕迹」

**第三步：实际App测试**

1. 清除目标银行App数据
2. 启动银行App
3. 测试登录/转账功能
4. 观察是否弹出Root检测提示

### 5.2 常见问题解决方案

| 问题 | 可能原因 | 解决方案 |
|------|---------|---------|
| Play Integrity全部失败 | Keybox无效 | 重新获取/更新Keybox |
| Device Integrity失败 | Bootloader未伪装 | 使用TrickyStore配置 |
| 银行App仍检测到Root | DenyList不完整 | 添加所有子进程 |
| 闪退 | 模块冲突 | 禁用非必要模块 |
| 偶发性失败 | 缓存问题 | 清除Google Play Services数据 |
| Strong Integrity不通过 | 解锁Bootloader | 理论上是正常现象 |

### 5.3 等待机制

**重要提示**：

据技术社区反馈（https://blog.tukangroot.com/kenapa-banking-app-masih-terdeteksi-root-padahal-sudah-strong-integrity-ini-solusinya/）：

1. **清除数据后等待**：Google Play Services会缓存验证结果
2. **等待时间**：建议等待30分钟至72小时
3. **不要频繁测试**：频繁请求会导致设备被标记
4. **服务器端重新认证**：需要时间让Google服务器刷新设备状态

---

## 六、工具下载与资源

### 6.1 GitHub项目链接

| 工具 | 仓库地址 | 作者 |
|------|---------|------|
| PlayIntegrityFix | https://github.com/chiteroman/PlayIntegrityFix | chiteroman |
| PlayIntegrityFork | https://github.com/osm0sis/PlayIntegrityFork | osm0sis |
| TrickyStore | https://github.com/5ec1cff/TrickyStore | 5ec1cff |
| Integrity-Box | https://github.com/Ksmn190795/integrity-box | Ksmn190795 |
| Shamiko | https://github.com/LSPosed/LSPosed.github.io/releases | LSPosed |
| ZygiskNext | https://github.com/Dr-TSNG/ZygiskNext | Dr-TSNG |
| HideMyApplist | https://github.com/Dr-TSNG/Hide-My-Applist | Dr-TSNG |
| RootCloak | - | Cydia |
| susfs4ksu-module | https://github.com/sidex15/susfs4ksu-module | - |
| KernelSU | https://github.com/tiann/KernelSU | KernelSU Team |

### 6.2 检测工具

| 工具 | 说明 | 下载 |
|------|------|------|
| Momo | 综合Root检测 | GitHub: vvb2060/Mahoshojo |
| ApplistDetector | 检测项列表 | GitHub: Dr-TSNG/ApplistDetector |
| Play Integrity Checker | Play Integrity验证 | Google Play |
| YASNAC | 设备认证验证 | Google Play |
| Key Attestation | 密钥证明检测 | Google Play |

---

## 七、风险提示与免责声明

### 7.1 安全风险

1. **Root设备安全风险**：Root权限可能被恶意软件利用
2. **金融安全风险**：绕过安全检测可能增加账户风险
3. **数据泄露风险**：银行App检测机制是保护用户财产的重要手段

### 7.2 建议

1. **正当用途**：仅用于开发测试等正当场景
2. **备用设备**：如需使用银行App，建议使用未Root设备
3. **安全意识**：Root设备应更加注意安全防护
4. **定期更新**：保持所有模块更新以应对新检测

### 7.3 技术说明

据XDA论坛用户Devkan的分析，Strong Integrity在解锁Bootloader的设备上理论上无法通过：

> "No, it won't work. The methods your friend mentioned only work for simple applications. Any developer with a bit of brains can easily tell if the phone is rooted. No matter what you do, it's impossible to fully bypass this!"

因此，建议用户：
- 对于Strong Integrity要求极高的应用，使用未Root设备
- 对于Basic Integrity要求的应用，可以使用本文方案

---

## 八、参考来源

### 官方文档与项目
1. PlayIntegrityFix: https://github.com/chiteroman/PlayIntegrityFix
2. PlayIntegrityFork: https://github.com/osm0sis/PlayIntegrityFork
3. TrickyStore: https://github.com/5ec1cff/TrickyStore
4. Integrity-Box: https://github.com/Ksmn190795/integrity-box
5. Shamiko: https://github.com/LSPosed/LSPosed.github.io/releases
6. ZygiskNext: https://github.com/Dr-TSNG/ZygiskNext
7. HideMyApplist: https://github.com/Dr-TSNG/Hide-My-Applist
8. KernelSU: https://github.com/tiann/KernelSU
9. susfs4ksu-module: https://github.com/sidex15/susfs4ksu-module

### 技术教程
1. XDA论坛详细教程: https://xdaforums.com/t/hide-magisk-root-bank-apps-safetynet-play-integrity.4729480/
2. KernelSU避坑指南: https://blog.csdn.net/gitblog_00580/article/details/151459779
3. PlayIntegrityFix配置指南: https://blog.gitcode.com/19e59602536ad18d551e988a31c3c8c3.html
4. Android Root检测绕过: https://blog.tukangroot.com/kenapa-banking-app-masih-terdeteksi-root-padahal-sudah-strong-integrity-ini-solusinya/
5. Root隐藏终极方案: https://blog.csdn.net/gitblog_01122/article/details/155149238
6. Android Root检测原理: https://blog.csdn.net/sunminem/article/details/147150247

### 社区讨论
1. 银行App绕过讨论: https://xdaforums.com/t/hide-magisk-root-bank-apps-safetynet-play-integrity.4729480/
2. Root检测绕过: https://en.androidguias.com/Magiskhide-and-other-methods-to-hide-root-on-android/

---

*本文档仅供技术学习与研究使用。银行App的安全检测机制是为了保护用户资金安全，建议在正规设备上使用银行服务。*


---

## 常见误区

### 误区1：Strong Integrity必须通过才能使用银行App

**错误认知**：认为必须通过Strong Integrity验证才能正常使用银行App。

**实际情况**：Strong Integrity验证解锁Bootloader的设备，这是理论上的限制。绝大多数银行App只要求Basic Integrity和Device Integrity通过即可正常使用。只要这两项通过，即使Strong Integrity失败，也不影响银行App的核心功能。

### 误区2：一次配置完成后立即测试

**错误认知**：配置好所有模块后立即打开银行App进行测试。

**实际情况**：Google Play Services会缓存验证结果，配置更改后需要等待30分钟至72小时才能完全生效。频繁测试可能导致设备被服务器标记。建议配置完成后耐心等待，必要时清除Google Play Services数据后等待一段时间再测试。

### 误区3：只配置DenyList而忽略HideMyApplist

**错误认知**：认为只要把银行App加入DenyList就足够了。

**实际情况**：HideMyApplist提供更深层次的应用列表隐藏，能有效防止银行App通过PackageManager查询到Magisk/Xposed等Root相关包名。DenyList和HideMyApplist需要配合使用，前者隐藏Root进程对目标App的可见性，后者隐藏目标App在系统中的可见性。

### 误区4：忽视子进程的完整配置

**错误认知**：只将银行App主包名加入配置，忽略其子进程。

**实际情况**：银行App通常包含多个子进程，如推送服务、安全组件、支付模块等。这些子进程可能独立进行Root检测。必须在DenyList和HideMyApplist中展开所有子进程并完整配置。

### 误区5：使用Root设备进行敏感金融操作

**错误认知**：Root后的设备可以正常进行大额转账等敏感操作。

**实际情况**：银行的安全检测机制是为了保护用户资金安全。即使成功绕过Root检测，Root设备的整体安全性仍然低于普通设备。建议进行大额转账等敏感操作时使用未Root设备，日常查询和小额操作可在Root设备上完成。

---

## 延伸阅读

### 核心模块资源
- [PlayIntegrityFix - Play Integrity修复工具](https://github.com/chiteroman/PlayIntegrityFix)
- [PlayIntegrityFork - osm0sis维护版本](https://github.com/osm0sis/PlayIntegrityFork)
- [TrickyStore - Keybox与Bootloader伪装](https://github.com/5ec1cff/TrickyStore)
- [Integrity-Box - 一站式配置工具](https://github.com/Ksmn190795/integrity-box)
- [Shamiko - Root进程隐藏模块](https://github.com/LSPosed/LSPosed.github.io/releases)
- [ZygiskNext - 增强Zygisk框架](https://github.com/Dr-TSNG/ZygiskNext)
- [HideMyApplist - 应用列表隐藏](https://github.com/Dr-TSNG/Hide-My-Applist)
- RootCloak - Root检测绕过（GitHub仓库待核实）

### 银行App技术分析
- [KernelSU避坑指南 - CSDN](https://blog.csdn.net/gitblog_00580/article/details/151459779)
- [PlayIntegrityFix配置指南 - GitCode](https://blog.gitcode.com/19e59602536ad18d551e988a31c3c8c3.html)
- [Android Root检测绕过 - 技术博客](https://blog.tukangroot.com/kenapa-banking-app-masih-terdeteksi-root-padahal-sudah-strong-integrity-ini-solusinya/)
- [Root隐藏终极方案 - CSDN](https://blog.csdn.net/gitblog_01122/article/details/155149238)

### 社区与论坛
- [XDA论坛Magisk隐藏指南](https://xdaforums.com/t/hide-magisk-root-bank-apps-safetynet-play-integrity.4729480/)
- [KernelSU官方仓库](https://github.com/tiann/KernelSU)
- [susfs4ksu-module - 内核级隐藏](https://github.com/sidex15/susfs4ksu-module)

### 检测验证工具
- [Momo - 综合Root检测](https://github.com/vvb2060/Mahoshojo)
- [ApplistDetector - 检测项列表](https://github.com/Dr-TSNG/ApplistDetector)
- [Play Integrity Checker - Google Play](https://play.google.com/store/apps/details?id=jsper.cesium.playintegrity)
- [YASNAC - 设备认证验证](https://play.google.com/store/apps/details?id=rikka.asnac)

---

*本文档仅供技术学习与研究使用。银行App的安全检测机制是为了保护用户资金安全，建议在正规设备上使用银行服务。*