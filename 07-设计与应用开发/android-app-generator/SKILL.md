---
name: android-app-generator
description: 一句话生成完美Android应用 - 融合SkillHub 17项Android开发技能、UI/UX设计系统、Jetpack Compose组件库、MVVM架构、Room数据库、Retrofit网络、Hilt依赖注入、完整测试套件、安全审计、发布流水线。用户只需一句话，AI交付可编译运行的APK工程。
metadata:
  category: 07-设计与应用开发
  sources:
  - 优构建应用相关/Android应用生成器Pro
  - Android应用生成Pro/Android应用生成器Pro
  merged: true
  assets: 10
---

# android-app-generator

> 本技能由 **2** 个原始技能合并去重而成，完整原始内容按来源分节保留在下方。


<!-- 主来源 | 源: 优构建应用相关/Android应用生成器Pro -->


## ▸ 来源：优构建应用相关/Android应用生成器Pro

## Android应用生成器 Pro v6.0

**核心理念**：用户只需一句话，AI 交付完整可编译运行的 Android 原生应用工程。

---

### 技能索引

本技能集融合 SkillHub 精选技能，覆盖 Android 开发全流程：

| 类别 | 技能模块 | 来源 |
|-----|---------|------|
| **UI开发** | Compose导航、Compose UI、Coil图片加载、无障碍访问 | awesome-android-agent-skills |
| **并发与网络** | Kotlin协程、Retrofit网络请求、Kotlin并发专家 | awesome-android-agent-skills |
| **构建工具** | Gradle构建逻辑、Product Flavors、Build Variants | android-native-dev |
| **架构设计** | 数据层架构、Android架构模式、ViewModel、Repository | awesome-android-agent-skills |
| **测试与自动化** | Android测试、模拟器自动化、单元测试、UI测试 | awesome-android-agent-skills |
| **性能优化** | Compose性能审计、Gradle构建性能、内存优化 | awesome-android-agent-skills |
| **代码迁移** | XML转Compose迁移、RxJava转协程迁移 | awesome-android-agent-skills |
| **学习路线** | Android开发者路线图、面试通关教练 | android-developer, android-interview-questions |

---

### 快速开始

#### 输入示例
> "帮我做一个番茄钟Android应用"

#### 输出内容
1. 完整项目结构
2. Jetpack Compose UI代码
3. ViewModel + Repository架构
4. Room数据库配置
5. Gradle构建文件
6. AndroidManifest.xml
7. 测试代码
8. APK构建命令

---

### 语言选择指南

| 语言 | 适用场景 | 推荐度 |
|-----|---------|-------|
| **Kotlin** | 新项目、Jetpack Compose、现代架构 | ⭐⭐⭐⭐⭐ 首选 |
| **Java** | 维护老项目、企业级稳定性要求 | ⭐⭐⭐⭐ 备选 |
| **XML布局** | 维护老项目、传统UI | ⭐⭐⭐ 维护使用 |
| **C++ (NDK)** | 性能敏感模块、音视频处理、游戏引擎 | ⭐⭐⭐ 特定场景 |

> **详细模板请参阅**: `多语言开发支持.md`

---

### Kotlin 技术栈 (默认)

| 技术领域 | 推荐方案 | 版本 |
|---------|---------|------|
| **UI框架** | Jetpack Compose (声明式UI) | BOM 2024.02.00 |
| **架构模式** | MVVM + Repository | - |
| **依赖注入** | Hilt | 2.48 |
| **数据库** | Room | 2.6.0 |
| **网络请求** | Retrofit + OkHttp | 2.9.0 / 4.12.0 |
| **图片加载** | Coil | 2.5.0 |
| **本地存储** | DataStore Preferences | 1.0.0 |
| **导航** | Navigation Compose | 2.7.5 |
| **异步处理** | Kotlin Coroutines + Flow | 1.7.3 |

---

### Java 技术栈 (备选)

| 技术领域 | 推荐方案 | 版本 |
|---------|---------|------|
| **UI框架** | XML布局 + ViewBinding | - |
| **架构模式** | MVVM + LiveData | - |
| **数据库** | Room | 2.6.0 |
| **网络请求** | Retrofit + OkHttp | 2.9.0 |
| **图片加载** | Glide | 4.16.0 |
| **异步处理** | ExecutorService | - |

---

### C++ NDK 技术栈 (特定场景)

| 技术领域 | 推荐方案 |
|---------|---------|
| **构建系统** | CMake 3.22.1 |
| **C++标准** | C++17 |
| **STL** | c++_shared |
| **适用场景** | 音视频处理、图像处理、游戏引擎、加密算法 |

---

### 知识地图（按依赖顺序）

```
层一 语言地基(2周) ─── Kotlin 语法/空安全/扩展/协程基础
 验收: 能用 Kotlin 写独立完成小逻辑
 ↓
层二 UI 与生命周期(3周) ─── Activity/Fragment/Compose/重组/状态提升
 验收: 用 Compose 写出可交互界面，懂重组时机
 ↓
层三 架构(2周) ─── MVVM/ViewModel/StateFlow/单向数据流/导航
 验收: 列表+详情页用 ViewModel 管理状态
 ↓
层四 数据与系统(2周) ─── Room/DataStore/网络(Retrofit)/权限/后台
 验收: 能离线缓存并联网刷新
 ↓
层五 发布与质量(1.5周) ─── 构建变体/签名/上架/测试/性能
 验收: 打出 release 包并跑通基础测试
```

---

### 核心模板文件

详细代码模板请参阅同目录下的：
- `Android开发模块.md` - Kotlin/Compose 完整项目结构和代码模板
- `多语言开发支持.md` - Java、XML布局、C++ NDK 开发模板
- `Gradle构建配置.md` - Gradle配置详解
- `架构设计指南.md` - MVVM架构最佳实践
- `测试自动化指南.md` - 单元测试和UI测试模板

---

### Kotlin 开发规范

#### 命名约定

| 类型 | 规范 | 示例 |
|-----|-----|------|
| 类/接口 | PascalCase | `UserRepository`, `MainActivity` |
| 函数/变量 | camelCase | `getUserName()`, `isLoading` |
| 常量 | SCREAMING_SNAKE | `MAX_RETRY_COUNT` |
| 包名 | lowercase | `com.example.myapp` |
| Composable | PascalCase | `@Composable fun UserCard()` |

#### 空安全

```kotlin
// ❌ 避免：非空断言 !! (可能崩溃)
val name = user!!.name

// ✅ 推荐：安全调用 + 默认值
val name = user?.name ?: "Unknown"

// ✅ 推荐：let 处理
user?.let { processUser(it) }
```

#### 协程线程选择

| 操作类型 | 线程 | 说明 |
|---------|------|------|
| UI更新 | `Dispatchers.Main` | 更新View、State、LiveData |
| 网络请求 | `Dispatchers.IO` | HTTP调用、API请求 |
| 文件IO | `Dispatchers.IO` | 本地存储、数据库操作 |
| 计算密集 | `Dispatchers.Default` | JSON解析、排序、加密 |

---

### Jetpack Compose 规范

#### @Composable 上下文规则

```kotlin
// ❌ 错误：从非Composable函数调用Composable
fun showError(message: String) {
    Text(message) // 编译错误！
}

// ✅ 正确：标记为@Composable
@Composable
fun ErrorMessage(message: String) {
    Text(message)
}
```

#### 状态管理

```kotlin
// 基础状态
var count by remember { mutableStateOf(0) }

// 派生状态（避免重复计算）
val isEven by remember { derivedStateOf { count % 2 == 0 } }

// ViewModel中的状态
class MyViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(UiState())
    val uiState: StateFlow<UiState> = _uiState.asStateFlow()
}
```

---

### UI风格库

| 风格 | 适用场景 | 特点 |
|-----|---------|------|
| Material 3 Dynamic Color | 通用Android应用 | 跟随系统主题色 |
| Glassmorphism | 系统工具、音乐播放器 | 半透明毛玻璃效果 |
| Minimal | 效率工具、笔记类 | 极简设计、留白充足 |
| Dark Pro | 开发工具、编辑器 | 深色主题、护眼 |
| Gradient | 社交、电商类 | 渐变色、活力动感 |

---

### 常见问题速查表

| 问题信号 | 对应方法/知识点 |
|---------|----------------|
| 界面状态丢失（旋转后） | 状态未提升/未入ViewModel → 状态提升 + 持久化 |
| 协程内存泄漏 | 作用域选错 → 用 viewModelScope/lifecycleScope |
| Compose 无限重组 | 在Composable内创建可变对象/副作用未 `remember` |
| 网络数据不刷新 | 缺热流(StateFlow)/缺拉取触发，或缓存策略不清 |
| 列表卡顿 | 用 Lazy系列 + key + 稳定数据类型 |
| 权限被拒崩溃 | 运行时权限未判授权状态/未处理拒绝分支 |
| 上架被拒 | 缺隐私政策/未处理后台限制/图标违规 |

---

### 质量检查清单

#### 架构
- [ ] MVVM架构正确实现
- [ ] Repository模式规范
- [ ] Hilt依赖注入配置完成
- [ ] Kotlin协程正确使用

#### UI
- [ ] Compose代码规范
- [ ] Material 3主题配置
- [ ] 深色模式支持
- [ ] 响应式布局

#### 数据
- [ ] Room数据库配置
- [ ] Retrofit API定义
- [ ] 数据流正确绑定

#### 安全
- [ ] ProGuard配置
- [ ] 网络安全配置
- [ ] 敏感数据加密存储

#### 测试
- [ ] 单元测试覆盖
- [ ] UI测试编写
- [ ] 集成测试

#### 发布
- [ ] 签名配置
- [ ] 版本号正确
- [ ] 权限声明完整

---

### 避坑指南

#### 避免Android保留字

| 类别 | 禁用名称 |
|-----|---------|
| 颜色 | `background`, `foreground`, `transparent`, `white`, `black` |
| 图标 | `icon`, `logo`, `image`, `drawable` |
| 视图 | `view`, `text`, `button`, `layout`, `container` |
| 属性 | `id`, `name`, `type`, `style`, `theme`, `color` |

#### 服务器响应字段必须可空

```kotlin
// ❌ 错误：字段声明为非空（服务器可能不返回）
data class UserResponse(
    val id: String = "",
    val name: String = ""
)

// ✅ 正确：所有字段声明为可空
data class UserResponse(
    @SerializedName("id")
    val id: String? = null,
    @SerializedName("name")
    val name: String? = null
)
```

---

### 构建命令速查

```bash
## 列出所有构建变体
./gradlew tasks --group="build"

## 构建特定变体
./gradlew assembleDevDebug
./gradlew assembleProdRelease

## 安装到设备
./gradlew installDevDebug

## 构建并安装
./gradlew installDevDebug && adb shell am start -n com.example.myapp.dev/.MainActivity

## 运行测试
./gradlew test
./gradlew connectedAndroidTest
```

---

### 技能来源

本技能集整合自 SkillHub 精选技能：
- awesome-android-agent-skills (17项Android开发技能)
- android-native-dev-development-guide
- android-ui-resource-guide
- android-developer
- android-interview-questions

感谢 SkillHub 社区贡献。


<!-- 重复副本 | 源: Android应用生成Pro/Android应用生成器Pro -->


## ▸ 来源：Android应用生成Pro/Android应用生成器Pro

## Android应用生成器 Pro v6.0

**核心理念**：用户只需一句话，AI 交付完整可编译运行的 Android 原生应用工程。

---

### 技能索引

本技能集融合 SkillHub 精选技能，覆盖 Android 开发全流程：

| 类别 | 技能模块 | 来源 |
|-----|---------|------|
| **UI开发** | Compose导航、Compose UI、Coil图片加载、无障碍访问 | awesome-android-agent-skills |
| **并发与网络** | Kotlin协程、Retrofit网络请求、Kotlin并发专家 | awesome-android-agent-skills |
| **构建工具** | Gradle构建逻辑、Product Flavors、Build Variants | android-native-dev |
| **架构设计** | 数据层架构、Android架构模式、ViewModel、Repository | awesome-android-agent-skills |
| **测试与自动化** | Android测试、模拟器自动化、单元测试、UI测试 | awesome-android-agent-skills |
| **性能优化** | Compose性能审计、Gradle构建性能、内存优化 | awesome-android-agent-skills |
| **代码迁移** | XML转Compose迁移、RxJava转协程迁移 | awesome-android-agent-skills |
| **学习路线** | Android开发者路线图、面试通关教练 | android-developer, android-interview-questions |

---

### 快速开始

#### 输入示例
> "帮我做一个番茄钟Android应用"

#### 输出内容
1. 完整项目结构
2. Jetpack Compose UI代码
3. ViewModel + Repository架构
4. Room数据库配置
5. Gradle构建文件
6. AndroidManifest.xml
7. 测试代码
8. APK构建命令

---

### 语言选择指南

| 语言 | 适用场景 | 推荐度 |
|-----|---------|-------|
| **Kotlin** | 新项目、Jetpack Compose、现代架构 | ⭐⭐⭐⭐⭐ 首选 |
| **Java** | 维护老项目、企业级稳定性要求 | ⭐⭐⭐⭐ 备选 |
| **XML布局** | 维护老项目、传统UI | ⭐⭐⭐ 维护使用 |
| **C++ (NDK)** | 性能敏感模块、音视频处理、游戏引擎 | ⭐⭐⭐ 特定场景 |

> **详细模板请参阅**: `多语言开发支持.md`

---

### Kotlin 技术栈 (默认)

| 技术领域 | 推荐方案 | 版本 |
|---------|---------|------|
| **UI框架** | Jetpack Compose (声明式UI) | BOM 2024.02.00 |
| **架构模式** | MVVM + Repository | - |
| **依赖注入** | Hilt | 2.48 |
| **数据库** | Room | 2.6.0 |
| **网络请求** | Retrofit + OkHttp | 2.9.0 / 4.12.0 |
| **图片加载** | Coil | 2.5.0 |
| **本地存储** | DataStore Preferences | 1.0.0 |
| **导航** | Navigation Compose | 2.7.5 |
| **异步处理** | Kotlin Coroutines + Flow | 1.7.3 |

---

### Java 技术栈 (备选)

| 技术领域 | 推荐方案 | 版本 |
|---------|---------|------|
| **UI框架** | XML布局 + ViewBinding | - |
| **架构模式** | MVVM + LiveData | - |
| **数据库** | Room | 2.6.0 |
| **网络请求** | Retrofit + OkHttp | 2.9.0 |
| **图片加载** | Glide | 4.16.0 |
| **异步处理** | ExecutorService | - |

---

### C++ NDK 技术栈 (特定场景)

| 技术领域 | 推荐方案 |
|---------|---------|
| **构建系统** | CMake 3.22.1 |
| **C++标准** | C++17 |
| **STL** | c++_shared |
| **适用场景** | 音视频处理、图像处理、游戏引擎、加密算法 |

---

### 知识地图（按依赖顺序）

```
层一 语言地基(2周) ─── Kotlin 语法/空安全/扩展/协程基础
 验收: 能用 Kotlin 写独立完成小逻辑
 ↓
层二 UI 与生命周期(3周) ─── Activity/Fragment/Compose/重组/状态提升
 验收: 用 Compose 写出可交互界面，懂重组时机
 ↓
层三 架构(2周) ─── MVVM/ViewModel/StateFlow/单向数据流/导航
 验收: 列表+详情页用 ViewModel 管理状态
 ↓
层四 数据与系统(2周) ─── Room/DataStore/网络(Retrofit)/权限/后台
 验收: 能离线缓存并联网刷新
 ↓
层五 发布与质量(1.5周) ─── 构建变体/签名/上架/测试/性能
 验收: 打出 release 包并跑通基础测试
```

---

### 核心模板文件

详细代码模板请参阅同目录下的：
- `Android开发模块.md` - Kotlin/Compose 完整项目结构和代码模板
- `多语言开发支持.md` - Java、XML布局、C++ NDK 开发模板
- `Gradle构建配置.md` - Gradle配置详解
- `架构设计指南.md` - MVVM架构最佳实践
- `测试自动化指南.md` - 单元测试和UI测试模板

---

### Kotlin 开发规范

#### 命名约定

| 类型 | 规范 | 示例 |
|-----|-----|------|
| 类/接口 | PascalCase | `UserRepository`, `MainActivity` |
| 函数/变量 | camelCase | `getUserName()`, `isLoading` |
| 常量 | SCREAMING_SNAKE | `MAX_RETRY_COUNT` |
| 包名 | lowercase | `com.example.myapp` |
| Composable | PascalCase | `@Composable fun UserCard()` |

#### 空安全

```kotlin
// ❌ 避免：非空断言 !! (可能崩溃)
val name = user!!.name

// ✅ 推荐：安全调用 + 默认值
val name = user?.name ?: "Unknown"

// ✅ 推荐：let 处理
user?.let { processUser(it) }
```

#### 协程线程选择

| 操作类型 | 线程 | 说明 |
|---------|------|------|
| UI更新 | `Dispatchers.Main` | 更新View、State、LiveData |
| 网络请求 | `Dispatchers.IO` | HTTP调用、API请求 |
| 文件IO | `Dispatchers.IO` | 本地存储、数据库操作 |
| 计算密集 | `Dispatchers.Default` | JSON解析、排序、加密 |

---

### Jetpack Compose 规范

#### @Composable 上下文规则

```kotlin
// ❌ 错误：从非Composable函数调用Composable
fun showError(message: String) {
    Text(message) // 编译错误！
}

// ✅ 正确：标记为@Composable
@Composable
fun ErrorMessage(message: String) {
    Text(message)
}
```

#### 状态管理

```kotlin
// 基础状态
var count by remember { mutableStateOf(0) }

// 派生状态（避免重复计算）
val isEven by remember { derivedStateOf { count % 2 == 0 } }

// ViewModel中的状态
class MyViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(UiState())
    val uiState: StateFlow<UiState> = _uiState.asStateFlow()
}
```

---

### UI风格库

| 风格 | 适用场景 | 特点 |
|-----|---------|------|
| Material 3 Dynamic Color | 通用Android应用 | 跟随系统主题色 |
| Glassmorphism | 系统工具、音乐播放器 | 半透明毛玻璃效果 |
| Minimal | 效率工具、笔记类 | 极简设计、留白充足 |
| Dark Pro | 开发工具、编辑器 | 深色主题、护眼 |
| Gradient | 社交、电商类 | 渐变色、活力动感 |

---

### 常见问题速查表

| 问题信号 | 对应方法/知识点 |
|---------|----------------|
| 界面状态丢失（旋转后） | 状态未提升/未入ViewModel → 状态提升 + 持久化 |
| 协程内存泄漏 | 作用域选错 → 用 viewModelScope/lifecycleScope |
| Compose 无限重组 | 在Composable内创建可变对象/副作用未 `remember` |
| 网络数据不刷新 | 缺热流(StateFlow)/缺拉取触发，或缓存策略不清 |
| 列表卡顿 | 用 Lazy系列 + key + 稳定数据类型 |
| 权限被拒崩溃 | 运行时权限未判授权状态/未处理拒绝分支 |
| 上架被拒 | 缺隐私政策/未处理后台限制/图标违规 |

---

### 质量检查清单

#### 架构
- [ ] MVVM架构正确实现
- [ ] Repository模式规范
- [ ] Hilt依赖注入配置完成
- [ ] Kotlin协程正确使用

#### UI
- [ ] Compose代码规范
- [ ] Material 3主题配置
- [ ] 深色模式支持
- [ ] 响应式布局

#### 数据
- [ ] Room数据库配置
- [ ] Retrofit API定义
- [ ] 数据流正确绑定

#### 安全
- [ ] ProGuard配置
- [ ] 网络安全配置
- [ ] 敏感数据加密存储

#### 测试
- [ ] 单元测试覆盖
- [ ] UI测试编写
- [ ] 集成测试

#### 发布
- [ ] 签名配置
- [ ] 版本号正确
- [ ] 权限声明完整

---

### 避坑指南

#### 避免Android保留字

| 类别 | 禁用名称 |
|-----|---------|
| 颜色 | `background`, `foreground`, `transparent`, `white`, `black` |
| 图标 | `icon`, `logo`, `image`, `drawable` |
| 视图 | `view`, `text`, `button`, `layout`, `container` |
| 属性 | `id`, `name`, `type`, `style`, `theme`, `color` |

#### 服务器响应字段必须可空

```kotlin
// ❌ 错误：字段声明为非空（服务器可能不返回）
data class UserResponse(
    val id: String = "",
    val name: String = ""
)

// ✅ 正确：所有字段声明为可空
data class UserResponse(
    @SerializedName("id")
    val id: String? = null,
    @SerializedName("name")
    val name: String? = null
)
```

---

### 构建命令速查

```bash
## 列出所有构建变体
./gradlew tasks --group="build"

## 构建特定变体
./gradlew assembleDevDebug
./gradlew assembleProdRelease

## 安装到设备
./gradlew installDevDebug

## 构建并安装
./gradlew installDevDebug && adb shell am start -n com.example.myapp.dev/.MainActivity

## 运行测试
./gradlew test
./gradlew connectedAndroidTest
```

---

### 技能来源

本技能集整合自 SkillHub 精选技能：
- awesome-android-agent-skills (17项Android开发技能)
- android-native-dev-development-guide
- android-ui-resource-guide
- android-developer
- android-interview-questions

感谢 SkillHub 社区贡献。
