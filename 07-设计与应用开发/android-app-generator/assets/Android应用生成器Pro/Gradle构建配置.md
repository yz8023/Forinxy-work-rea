---
name: gradle-build-config
version: "1.0"
description: Android Gradle构建配置详解 - 包含项目配置、模块配置、Product Flavors、Build Variants、签名配置、性能优化等完整构建系统指南。
---

# Gradle构建配置详解

---

## 一、项目文件清单

```
MyApp/
├── gradle.properties          # 配置AndroidX和其他设置
├── settings.gradle.kts        # 项目设置
├── build.gradle.kts           # 根级别配置
├── gradle/wrapper/
│   └── gradle-wrapper.properties
├── app/
│   ├── build.gradle.kts       # 模块级别配置
│   └── proguard-rules.pro
```

---

## 二、gradle.properties 配置

```properties
# 必需配置
android.useAndroidX=true
android.enableJetifier=true

# 构建优化
org.gradle.parallel=true
kotlin.code.style=official

# JVM内存设置（根据项目大小调整）
# 小项目: 2048m, 中等: 4096m, 大型: 8192m+
org.gradle.jvmargs=-Xmx4096m -Dfile.encoding=UTF-8

# 启用构建缓存
org.gradle.caching=true

# 启用配置缓存（实验性）
org.gradle.configuration-cache=true
```

---

## 三、build.gradle.kts (Project)

```kotlin
plugins {
    id("com.android.application") version "8.2.0" apply false
    id("org.jetbrains.kotlin.android") version "1.9.20" apply false
    id("com.google.dagger.hilt.android") version "2.48" apply false
}
```

---

## 四、build.gradle.kts (App Module)

### 基础配置

```kotlin
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.google.dagger.hilt.android")
    id("kotlin-kapt")
}

android {
    namespace = "com.example.app"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.example.app"
        minSdk = 26
        targetSdk = 34
        versionCode = 1
        versionName = "1.0.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        vectorDrawables {
            useSupportLibrary = true
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    composeOptions {
        kotlinCompilerExtensionVersion = "1.5.4"
    }

    packaging {
        resources {
            excludes += "/META-INF/{AL2.0,LGPL2.1}"
        }
    }
}
```

### Build Types 配置

```kotlin
android {
    buildTypes {
        debug {
            isDebuggable = true
            isMinifyEnabled = false
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-debug"
        }
        
        release {
            isDebuggable = false
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }
}
```

### Product Flavors 配置

```kotlin
android {
    // 定义 flavor 维度
    flavorDimensions += "environment"

    productFlavors {
        create("dev") {
            dimension = "environment"
            applicationIdSuffix = ".dev"
            versionNameSuffix = "-dev"

            // 不同环境的配置值
            buildConfigField("String", "API_BASE_URL", "\"https://dev-api.example.com\"")
            buildConfigField("Boolean", "ENABLE_LOGGING", "true")

            // 不同资源
            resValue("string", "app_name", "MyApp Dev")
        }

        create("staging") {
            dimension = "environment"
            applicationIdSuffix = ".staging"
            versionNameSuffix = "-staging"

            buildConfigField("String", "API_BASE_URL", "\"https://staging-api.example.com\"")
            buildConfigField("Boolean", "ENABLE_LOGGING", "true")
            resValue("string", "app_name", "MyApp Staging")
        }

        create("prod") {
            dimension = "environment"
            // 生产环境无后缀

            buildConfigField("String", "API_BASE_URL", "\"https://api.example.com\"")
            buildConfigField("Boolean", "ENABLE_LOGGING", "false")
            resValue("string", "app_name", "MyApp")
        }
    }
}
```

### 签名配置

```kotlin
android {
    signingConfigs {
        create("release") {
            storeFile = file("release-keystore.jks")
            storePassword = System.getenv("KEYSTORE_PASSWORD") ?: ""
            keyAlias = "release-key"
            keyPassword = System.getenv("KEY_PASSWORD") ?: ""
        }
    }

    buildTypes {
        release {
            signingConfig = signingConfigs.getByName("release")
        }
    }
}
```

---

## 五、依赖声明标准

```kotlin
dependencies {
    // 使用 BOM 管理 Compose 版本
    implementation(platform("androidx.compose:compose-bom:2024.02.00"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")

    // Activity & ViewModel
    implementation("androidx.activity:activity-compose:1.8.2")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.7.0")

    // Hilt
    implementation("com.google.dagger:hilt-android:2.48")
    kapt("com.google.dagger:hilt-android-compiler:2.48")

    // Room
    implementation("androidx.room:room-runtime:2.6.0")
    implementation("androidx.room:room-ktx:2.6.0")
    kapt("androidx.room:room-compiler:2.6.0")

    // Retrofit
    implementation("com.squareup.retrofit2:retrofit:2.9.0")
    implementation("com.squareup.retrofit2:converter-gson:2.9.0")

    // 测试
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.mockito.kotlin:mockito-kotlin:5.1.0")
    androidTestImplementation("androidx.test.ext:junit:1.1.5")
}

kapt {
    correctErrorTypes = true
}
```

---

## 六、Build Variant 命名规则

| 命令 | 说明 |
|-----|------|
| `devDebug` | Dev flavor + Debug build |
| `devRelease` | Dev flavor + Release build |
| `stagingDebug` | Staging flavor + Debug build |
| `prodRelease` | Prod flavor + Release build |

---

## 七、构建命令速查

```bash
# 列出所有构建变体
./gradlew tasks --group="build"

# 构建特定变体
./gradlew assembleDevDebug
./gradlew assembleStagingDebug
./gradlew assembleProdRelease

# 构建某个 flavor 的所有变体
./gradlew assembleDev
./gradlew assembleProd

# 构建某个 build type 的所有变体
./gradlew assembleDebug
./gradlew assembleRelease

# 安装特定变体到设备
./gradlew installDevDebug
./gradlew installProdRelease

# 构建并安装
./gradlew installDevDebug && adb shell am start -n com.example.myapp.dev/.MainActivity

# 清理构建
./gradlew clean

# 运行测试
./gradlew test
./gradlew connectedAndroidTest

# 依赖分析
./gradlew dependencies
./gradlew app:dependencies
```

---

## 八、使用 BuildConfig

> **注意**: 从 AGP 8.0 开始，`BuildConfig` 默认不再生成，需要在 `build.gradle.kts` 中显式启用：

```kotlin
android {
    buildFeatures {
        buildConfig = true
    }
}
```

```kotlin
// 在代码中使用
val apiUrl = BuildConfig.API_BASE_URL
val isLoggingEnabled = BuildConfig.ENABLE_LOGGING

if (BuildConfig.DEBUG) {
    // 仅 Debug 模式执行的代码
}
```

---

## 九、Flavor 特定源集

```
app/src/
├── main/           # 所有 flavor 共享的代码
├── dev/            # Dev 专属代码和资源
│   ├── java/
│   └── res/
├── staging/        # Staging 专属代码和资源
├── prod/           # Prod 专属代码和资源
├── debug/          # Debug build type 代码
└── release/        # Release build type 代码
```

---

## 十、多维度 Flavor

```kotlin
android {
    flavorDimensions += listOf("environment", "tier")

    productFlavors {
        create("dev") { dimension = "environment" }
        create("prod") { dimension = "environment" }

        create("free") { dimension = "tier" }
        create("paid") { dimension = "tier" }
    }
}
// 结果: devFreeDebug, devPaidDebug, prodFreeRelease, etc.
```

---

## 十一、性能优化配置

```kotlin
android {
    // 启用构建缓存
    buildFeatures {
        buildConfig = true
        compose = true
    }
    
    // 优化编译
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    
    kotlinOptions {
        jvmTarget = "17"
        freeCompilerArgs += listOf(
            "-Xopt-in=kotlin.RequiresOptIn",
            "-Xjvm-default=all"
        )
    }
}
```

---

## 十二、常见错误排查

| 错误关键词 | 原因 | 解决方案 |
|-----------|------|---------|
| `Unresolved reference` | 缺少导入或未定义 | 检查导入，验证依赖 |
| `Type mismatch` | 类型不兼容 | 检查参数类型，添加转换 |
| `Cannot access` | 可见性问题 | 检查 public/private/internal |
| `Duplicate class` | 依赖冲突 | 使用 `./gradlew dependencies` 排查 |
| `AAPT: error` | 资源文件错误 | 检查 XML 语法和资源引用 |
| `OutOfMemoryError` | JVM 内存不足 | 增加 `-Xmx` 值 |

---

## 十三、版本目录 (libs.versions.toml)

```toml
[versions]
compose-bom = "2024.02.00"
hilt = "2.48"
room = "2.6.0"
retrofit = "2.9.0"

[libraries]
compose-bom = { module = "androidx.compose:compose-bom", version.ref = "compose-bom" }
compose-ui = { module = "androidx.compose.ui:ui" }
hilt-android = { module = "com.google.dagger:hilt-android", version.ref = "hilt" }
room-runtime = { module = "androidx.room:room-runtime", version.ref = "room" }

[plugins]
android-application = { id = "com.android.application", version = "8.2.0" }
kotlin-android = { id = "org.jetbrains.kotlin.android", version = "1.9.20" }
```

```kotlin
// build.gradle.kts
dependencies {
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.hilt.android)
    implementation(libs.room.runtime)
}
```