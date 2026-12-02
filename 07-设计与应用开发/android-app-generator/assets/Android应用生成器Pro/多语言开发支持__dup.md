---
name: android-multi-language
version: "1.0"
description: Android多语言开发支持 - Kotlin、Java、XML布局、C++ NDK开发模板，根据用户需求自动选择技术栈。
---

# Android多语言开发支持

---

## 一、语言选择指南

| 语言 | 适用场景 | 推荐度 |
|-----|---------|-------|
| **Kotlin** | 新项目、Jetpack Compose、现代架构 | ⭐⭐⭐⭐⭐ 首选 |
| **Java** | 维护老项目、企业级稳定性要求、团队熟悉Java | ⭐⭐⭐⭐ 备选 |
| **XML布局** | 维护老项目、需要精细控制视图、传统UI | ⭐⭐⭐ 维护使用 |
| **C++ (NDK)** | 性能敏感模块、跨平台库、游戏引擎、音视频处理 | ⭐⭐⭐ 特定场景 |

---

## 二、Java 开发模板

### 项目结构 (Java)

```
app/
├── src/main/java/com/example/app/
│   ├── App.java                    # Application类
│   ├── MainActivity.java           # 主Activity
│   ├── ui/
│   │   ├── HomeActivity.java
│   │   ├── HomeViewModel.java
│   │   └── adapter/
│   │       └── UserAdapter.java
│   ├── data/
│   │   ├── model/
│   │   │   └── User.java
│   │   ├── local/
│   │   │   ├── AppDatabase.java
│   │   │   └── UserDao.java
│   │   ├── remote/
│   │   │   ├── ApiClient.java
│   │   │   └── ApiService.java
│   │   └── repository/
│   │       └── UserRepository.java
│   └── util/
│       └── Constants.java
├── src/main/res/
│   ├── layout/
│   │   ├── activity_main.xml
│   │   ├── activity_home.xml
│   │   └── item_user.xml
│   └── values/
│       ├── strings.xml
│       └── colors.xml
└── build.gradle
```

### build.gradle (Java)

```groovy
plugins {
    id 'com.android.application'
}

android {
    namespace 'com.example.app'
    compileSdk 34

    defaultConfig {
        applicationId "com.example.app"
        minSdk 26
        targetSdk 34
        versionCode 1
        versionName "1.0.0"

        testInstrumentationRunner "androidx.test.runner.AndroidJUnitRunner"
    }

    buildTypes {
        release {
            minifyEnabled true
            shrinkResources true
            proguardFiles getDefaultProguardFile('proguard-android-optimize.txt'), 'proguard-rules.pro'
        }
    }

    compileOptions {
        sourceCompatibility JavaVersion.VERSION_17
        targetCompatibility JavaVersion.VERSION_17
    }
}

dependencies {
    // AndroidX
    implementation 'androidx.appcompat:appcompat:1.6.1'
    implementation 'androidx.core:core:1.12.0'
    implementation 'androidx.constraintlayout:constraintlayout:2.1.4'
    
    // Material Design
    implementation 'com.google.android.material:material:1.11.0'
    
    // Lifecycle
    implementation 'androidx.lifecycle:lifecycle-viewmodel:2.7.0'
    implementation 'androidx.lifecycle:lifecycle-livedata:2.7.0'
    
    // Room
    implementation 'androidx.room:room-runtime:2.6.0'
    annotationProcessor 'androidx.room:room-compiler:2.6.0'
    
    // Retrofit
    implementation 'com.squareup.retrofit2:retrofit:2.9.0'
    implementation 'com.squareup.retrofit2:converter-gson:2.9.0'
    
    // Glide
    implementation 'com.github.bumptech.glide:glide:4.16.0'
    
    // Testing
    testImplementation 'junit:junit:4.13.2'
    androidTestImplementation 'androidx.test.ext:junit:1.1.5'
    androidTestImplementation 'androidx.test.espresso:espresso-core:3.5.1'
}
```

### Application.java

```java
package com.example.app;

import android.app.Application;

public class App extends Application {
    private static App instance;
    
    @Override
    public void onCreate() {
        super.onCreate();
        instance = this;
    }
    
    public static App getInstance() {
        return instance;
    }
}
```

### MainActivity.java

```java
package com.example.app;

import android.os.Bundle;
import androidx.appcompat.app.AppCompatActivity;
import androidx.lifecycle.ViewModelProvider;

import com.example.app.databinding.ActivityMainBinding;
import com.example.app.ui.HomeViewModel;

public class MainActivity extends AppCompatActivity {
    
    private ActivityMainBinding binding;
    private HomeViewModel viewModel;
    
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        binding = ActivityMainBinding.inflate(getLayoutInflater());
        setContentView(binding.getRoot());
        
        viewModel = new ViewModelProvider(this).get(HomeViewModel.class);
        
        setupObservers();
        setupListeners();
        
        viewModel.loadData();
    }
    
    private void setupObservers() {
        viewModel.getUsers().observe(this, users -> {
            // 更新UI
            if (users != null && !users.isEmpty()) {
                binding.textViewWelcome.setText("欢迎，" + users.get(0).getName());
            }
        });
        
        viewModel.getLoading().observe(this, isLoading -> {
            binding.progressBar.setVisibility(isLoading ? 
                android.view.View.VISIBLE : android.view.View.GONE);
        });
        
        viewModel.getError().observe(this, error -> {
            if (error != null) {
                binding.textViewError.setText(error);
                binding.textViewError.setVisibility(android.view.View.VISIBLE);
            }
        });
    }
    
    private void setupListeners() {
        binding.buttonRetry.setOnClickListener(v -> {
            viewModel.loadData();
        });
    }
}
```

### ViewModel.java

```java
package com.example.app.ui;

import androidx.lifecycle.LiveData;
import androidx.lifecycle.MutableLiveData;
import androidx.lifecycle.ViewModel;

import com.example.app.data.model.User;
import com.example.app.data.repository.UserRepository;

import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class HomeViewModel extends ViewModel {
    
    private final UserRepository repository;
    private final ExecutorService executor;
    
    private final MutableLiveData<List<User>> users = new MutableLiveData<>();
    private final MutableLiveData<Boolean> loading = new MutableLiveData<>(false);
    private final MutableLiveData<String> error = new MutableLiveData<>();
    
    public HomeViewModel() {
        this.repository = UserRepository.getInstance();
        this.executor = Executors.newFixedThreadPool(4);
    }
    
    public LiveData<List<User>> getUsers() { return users; }
    public LiveData<Boolean> getLoading() { return loading; }
    public LiveData<String> getError() { return error; }
    
    public void loadData() {
        loading.setValue(true);
        error.setValue(null);
        
        executor.execute(() -> {
            try {
                List<User> result = repository.getUsers();
                users.postValue(result);
                loading.postValue(false);
            } catch (Exception e) {
                error.postValue(e.getMessage());
                loading.postValue(false);
            }
        });
    }
    
    @Override
    protected void onCleared() {
        super.onCleared();
        executor.shutdown();
    }
}
```

### Repository.java

```java
package com.example.app.data.repository;

import com.example.app.data.local.UserDao;
import com.example.app.data.model.User;
import com.example.app.data.remote.ApiService;

import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class UserRepository {
    
    private static UserRepository instance;
    private final ApiService apiService;
    private final UserDao userDao;
    private final ExecutorService executor;
    
    private UserRepository() {
        this.apiService = ApiService.getInstance();
        this.userDao = UserDao.getInstance();
        this.executor = Executors.newFixedThreadPool(4);
    }
    
    public static synchronized UserRepository getInstance() {
        if (instance == null) {
            instance = new UserRepository();
        }
        return instance;
    }
    
    public List<User> getUsers() throws Exception {
        // 先尝试网络
        try {
            List<User> users = apiService.getUsers();
            if (users != null && !users.isEmpty()) {
                userDao.insertAll(users);
                return users;
            }
        } catch (Exception e) {
            // 网络失败，使用缓存
        }
        
        // 使用本地缓存
        List<User> cached = userDao.getAll();
        if (cached != null && !cached.isEmpty()) {
            return cached;
        }
        
        throw new Exception("无法获取数据");
    }
    
    public User getUser(String id) throws Exception {
        return apiService.getUser(id);
    }
}
```

---

## 三、XML布局模板

### activity_main.xml

```xml
<?xml version="1.0" encoding="utf-8"?>
<androidx.constraintlayout.widget.ConstraintLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    xmlns:tools="http://schemas.android.com/tools"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:padding="16dp"
    tools:context=".MainActivity">

    <!-- 顶部标题栏 -->
    <com.google.android.material.appbar.AppBarLayout
        android:id="@+id/appBarLayout"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        app:layout_constraintTop_toTopOf="parent">

        <com.google.android.material.appbar.MaterialToolbar
            android:id="@+id/toolbar"
            android:layout_width="match_parent"
            android:layout_height="?attr/actionBarSize"
            android:background="?attr/colorSurface"
            app:title="@string/app_name"
            app:titleTextColor="?attr/colorOnSurface" />

    </com.google.android.material.appbar.AppBarLayout>

    <!-- 欢迎文本 -->
    <TextView
        android:id="@+id/textViewWelcome"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="@string/welcome"
        android:textAppearance="@style/TextAppearance.Material3.HeadlineMedium"
        app:layout_constraintEnd_toEndOf="parent"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintTop_toBottomOf="@id/appBarLayout"
        android:layout_marginTop="32dp" />

    <!-- 列表 -->
    <androidx.recyclerview.widget.RecyclerView
        android:id="@+id/recyclerView"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_marginTop="16dp"
        app:layout_constraintBottom_toTopOf="@id/buttonRetry"
        app:layout_constraintTop_toBottomOf="@id/textViewWelcome"
        tools:listitem="@layout/item_user" />

    <!-- 加载进度 -->
    <ProgressBar
        android:id="@+id/progressBar"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:visibility="gone"
        app:layout_constraintBottom_toBottomOf="parent"
        app:layout_constraintEnd_toEndOf="parent"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintTop_toTopOf="parent" />

    <!-- 错误提示 -->
    <TextView
        android:id="@+id/textViewError"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:textColor="@color/design_default_color_error"
        android:textAppearance="@style/TextAppearance.Material3.BodyMedium"
        android:visibility="gone"
        app:layout_constraintBottom_toTopOf="@id/buttonRetry"
        app:layout_constraintEnd_toEndOf="parent"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintTop_toBottomOf="@id/recyclerView" />

    <!-- 重试按钮 -->
    <com.google.android.material.button.MaterialButton
        android:id="@+id/buttonRetry"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="@string/retry"
        android:visibility="gone"
        app:layout_constraintBottom_toBottomOf="parent"
        app:layout_constraintEnd_toEndOf="parent"
        app:layout_constraintStart_toStartOf="parent"
        android:layout_marginBottom="32dp" />

</androidx.constraintlayout.widget.ConstraintLayout>
```

### item_user.xml (列表项)

```xml
<?xml version="1.0" encoding="utf-8"?>
<com.google.android.material.card.MaterialCardView
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    xmlns:tools="http://schemas.android.com/tools"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:layout_margin="8dp"
    app:cardCornerRadius="12dp"
    app:cardElevation="2dp">

    <androidx.constraintlayout.widget.ConstraintLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:padding="16dp">

        <!-- 头像 -->
        <ImageView
            android:id="@+id/imageViewAvatar"
            android:layout_width="48dp"
            android:layout_height="48dp"
            android:contentDescription="@string/avatar"
            android:scaleType="centerCrop"
            app:layout_constraintStart_toStartOf="parent"
            app:layout_constraintTop_toTopOf="parent"
            tools:src="@mipmap/ic_launcher_round" />

        <!-- 姓名 -->
        <TextView
            android:id="@+id/textViewName"
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_marginStart="16dp"
            android:textAppearance="@style/TextAppearance.Material3.TitleMedium"
            app:layout_constraintEnd_toEndOf="parent"
            app:layout_constraintStart_toEndOf="@id/imageViewAvatar"
            app:layout_constraintTop_toTopOf="parent"
            tools:text="用户名称" />

        <!-- 邮箱 -->
        <TextView
            android:id="@+id/textViewEmail"
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_marginStart="16dp"
            android:textAppearance="@style/TextAppearance.Material3.BodyMedium"
            android:textColor="@android:color/darker_gray"
            app:layout_constraintEnd_toEndOf="parent"
            app:layout_constraintStart_toEndOf="@id/imageViewAvatar"
            app:layout_constraintTop_toBottomOf="@id/textViewName"
            tools:text="user@example.com" />

    </androidx.constraintlayout.widget.ConstraintLayout>

</com.google.android.material.card.MaterialCardView>
```

### RecyclerView Adapter

```java
package com.example.app.ui.adapter;

import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.TextView;

import androidx.annotation.NonNull;
import androidx.recyclerview.widget.DiffUtil;
import androidx.recyclerview.widget.ListAdapter;
import androidx.recyclerview.widget.RecyclerView;

import com.bumptech.glide.Glide;
import com.example.app.R;
import com.example.app.data.model.User;

public class UserAdapter extends ListAdapter<User, UserAdapter.UserViewHolder> {

    private OnItemClickListener listener;

    public UserAdapter() {
        super(DIFF_CALLBACK);
    }

    private static final DiffUtil.ItemCallback<User> DIFF_CALLBACK = 
        new DiffUtil.ItemCallback<User>() {
            @Override
            public boolean areItemsTheSame(@NonNull User oldItem, @NonNull User newItem) {
                return oldItem.getId().equals(newItem.getId());
            }

            @Override
            public boolean areContentsTheSame(@NonNull User oldItem, @NonNull User newItem) {
                return oldItem.equals(newItem);
            }
        };

    @NonNull
    @Override
    public UserViewHolder onCreateViewHolder(@NonNull ViewGroup parent, int viewType) {
        View view = LayoutInflater.from(parent.getContext())
                .inflate(R.layout.item_user, parent, false);
        return new UserViewHolder(view);
    }

    @Override
    public void onBindViewHolder(@NonNull UserViewHolder holder, int position) {
        User user = getItem(position);
        holder.bind(user);
    }

    public void setOnItemClickListener(OnItemClickListener listener) {
        this.listener = listener;
    }

    public interface OnItemClickListener {
        void onItemClick(User user);
    }

    class UserViewHolder extends RecyclerView.ViewHolder {
        
        private final ImageView imageViewAvatar;
        private final TextView textViewName;
        private final TextView textViewEmail;

        public UserViewHolder(@NonNull View itemView) {
            super(itemView);
            imageViewAvatar = itemView.findViewById(R.id.imageViewAvatar);
            textViewName = itemView.findViewById(R.id.textViewName);
            textViewEmail = itemView.findViewById(R.id.textViewEmail);
            
            itemView.setOnClickListener(v -> {
                int position = getAdapterPosition();
                if (position != RecyclerView.NO_POSITION && listener != null) {
                    listener.onItemClick(getItem(position));
                }
            });
        }

        public void bind(User user) {
            textViewName.setText(user.getName());
            textViewEmail.setText(user.getEmail());
            
            if (user.getAvatar() != null && !user.getAvatar().isEmpty()) {
                Glide.with(itemView.getContext())
                        .load(user.getAvatar())
                        .placeholder(R.mipmap.ic_launcher_round)
                        .circleCrop()
                        .into(imageViewAvatar);
            } else {
                imageViewAvatar.setImageResource(R.mipmap.ic_launcher_round);
            }
        }
    }
}
```

---

## 四、C++ NDK 开发模板

### 项目结构 (NDK)

```
app/
├── src/main/
│   ├── java/com/example/app/
│   │   └── NativeLib.java      # JNI 接口
│   ├── cpp/
│   │   ├── native-lib.cpp      # C++ 实现
│   │   ├── CMakeLists.txt      # CMake 配置
│   │   └── include/
│   │       └── native.h
│   └── jniLibs/
│       ├── arm64-v8a/
│       ├── armeabi-v7a/
│       └── x86_64/
└── build.gradle
```

### build.gradle (NDK)

```groovy
plugins {
    id 'com.android.application'
}

android {
    namespace 'com.example.app'
    compileSdk 34

    defaultConfig {
        applicationId "com.example.app"
        minSdk 26
        targetSdk 34
        
        externalNativeBuild {
            cmake {
                cppFlags "-std=c++17"
                arguments "-DANDROID_STL=c++_shared"
            }
        }
        
        ndk {
            abiFilters 'armeabi-v7a', 'arm64-v8a', 'x86', 'x86_64'
        }
    }

    externalNativeBuild {
        cmake {
            path "src/main/cpp/CMakeLists.txt"
            version "3.22.1"
        }
    }

    buildTypes {
        release {
            minifyEnabled false
            proguardFiles getDefaultProguardFile('proguard-android-optimize.txt'), 'proguard-rules.pro'
        }
    }
    
    compileOptions {
        sourceCompatibility JavaVersion.VERSION_17
        targetCompatibility JavaVersion.VERSION_17
    }
}

dependencies {
    implementation 'androidx.appcompat:appcompat:1.6.1'
    implementation 'com.google.android.material:material:1.11.0'
}
```

### CMakeLists.txt

```cmake
cmake_minimum_required(VERSION 3.22.1)

project("native-lib")

# 设置 C++ 标准
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# 添加库
add_library(
    native-lib
    SHARED
    native-lib.cpp
)

# 查找系统库
find_library(
    log-lib
    log
)

# 链接库
target_link_libraries(
    native-lib
    ${log-lib}
)

# 如果需要使用 STL
target_link_libraries(native-lib
    ${log-lib}
    android
    c++_shared
)
```

### NativeLib.java (JNI接口)

```java
package com.example.app;

public class NativeLib {
    
    static {
        System.loadLibrary("native-lib");
    }
    
    /**
     * 原生方法声明
     */
    public native String stringFromJNI();
    
    /**
     * 加密方法
     */
    public native byte[] encrypt(byte[] data, byte[] key);
    
    /**
     * 解密方法
     */
    public native byte[] decrypt(byte[] data, byte[] key);
    
    /**
     * 图像处理
     */
    public native byte[] processImage(byte[] imageData, int width, int height);
    
    /**
     * 计算密集型任务
     */
    public native long calculateHeavyTask(int iterations);
}
```

### native-lib.cpp

```cpp
#include <jni.h>
#include <string>
#include <android/log.h>
#include <vector>
#include <cstring>

#define LOG_TAG "NativeLib"
#define LOGI(...) __android_log_print(ANDROID_LOG_INFO, LOG_TAG, __VA_ARGS__)
#define LOGE(...) __android_log_print(ANDROID_LOG_ERROR, LOG_TAG, __VA_ARGS__)

extern "C" {

/**
 * 返回字符串
 */
JNIEXPORT jstring JNICALL
Java_com_example_app_NativeLib_stringFromJNI(JNIEnv* env, jobject) {
    std::string hello = "Hello from C++";
    return env->NewStringUTF(hello.c_str());
}

/**
 * 简单加密
 */
JNIEXPORT jbyteArray JNICALL
Java_com_example_app_NativeLib_encrypt(
    JNIEnv* env, 
    jobject, 
    jbyteArray data, 
    jbyteArray key
) {
    // 获取数据
    jsize dataLen = env->GetArrayLength(data);
    jsize keyLen = env->GetArrayLength(key);
    
    jbyte* dataPtr = env->GetByteArrayElements(data, nullptr);
    jbyte* keyPtr = env->GetByteArrayElements(key, nullptr);
    
    // 简单异或加密
    std::vector<jbyte> result(dataLen);
    for (jsize i = 0; i < dataLen; i++) {
        result[i] = dataPtr[i] ^ keyPtr[i % keyLen];
    }
    
    // 释放资源
    env->ReleaseByteArrayElements(data, dataPtr, 0);
    env->ReleaseByteArrayElements(key, keyPtr, 0);
    
    // 创建返回数组
    jbyteArray resultArray = env->NewByteArray(dataLen);
    env->SetByteArrayRegion(resultArray, 0, dataLen, result.data());
    
    return resultArray;
}

/**
 * 解密（与加密相同）
 */
JNIEXPORT jbyteArray JNICALL
Java_com_example_app_NativeLib_decrypt(
    JNIEnv* env, 
    jobject, 
    jbyteArray data, 
    jbyteArray key
) {
    return Java_com_example_app_NativeLib_encrypt(env, nullptr, data, key);
}

/**
 * 图像处理（灰度转换示例）
 */
JNIEXPORT jbyteArray JNICALL
Java_com_example_app_NativeLib_processImage(
    JNIEnv* env,
    jobject,
    jbyteArray imageData,
    jint width,
    jint height
) {
    jsize len = env->GetArrayLength(imageData);
    jbyte* pixels = env->GetByteArrayElements(imageData, nullptr);
    
    // 处理图像（灰度化）
    for (int i = 0; i < width * height; i++) {
        int idx = i * 4; // RGBA
        jbyte r = pixels[idx];
        jbyte g = pixels[idx + 1];
        jbyte b = pixels[idx + 2];
        
        // 计算灰度
        jbyte gray = (jbyte)(0.299 * r + 0.587 * g + 0.114 * b);
        
        pixels[idx] = gray;
        pixels[idx + 1] = gray;
        pixels[idx + 2] = gray;
        // Alpha 保持不变
    }
    
    // 创建返回数组
    jbyteArray result = env->NewByteArray(len);
    env->SetByteArrayRegion(result, 0, len, pixels);
    
    env->ReleaseByteArrayElements(imageData, pixels, 0);
    
    return result;
}

/**
 * 计算密集型任务
 */
JNIEXPORT jlong JNICALL
Java_com_example_app_NativeLib_calculateHeavyTask(
    JNIEnv* env,
    jobject,
    jint iterations
) {
    jlong result = 0;
    
    for (int i = 0; i < iterations; i++) {
        result += i * i;
    }
    
    LOGI("Calculated %d iterations, result: %ld", iterations, result);
    
    return result;
}

} // extern "C"
```

---

## 五、语言选择决策流程

```
用户需求
    │
    ├─ 新项目? ──────────────────────→ Kotlin + Jetpack Compose
    │
    ├─ 维护老项目? ─────────────────→ 判断原项目语言
    │       │
    │       ├─ Kotlin → 继续 Kotlin
    │       └─ Java → 继续 Java
    │
    ├─ 性能敏感模块? ───────────────→ C++ NDK
    │       │
    │       ├─ 音视频处理
    │       ├─ 游戏引擎
    │       └─ 大量数学计算
    │
    └─ 跨平台需求? ─────────────────→ 推荐 Flutter/React Native
                                        (不在本技能范围)
```

---

## 六、快速切换指南

### 从 Java 迁移到 Kotlin

```java
// Java
public class User {
    private String name;
    
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
```

```kotlin
// Kotlin
data class User(
    val name: String? = null
)
```

### 从 XML 迁移到 Compose

```xml
<!-- XML -->
<TextView
    android:id="@+id/title"
    android:layout_width="wrap_content"
    android:layout_height="wrap_content"
    android:text="Hello" />
```

```kotlin
// Compose
Text(
    text = "Hello",
    modifier = Modifier.wrapContentSize()
)
```

---

## 七、混合项目配置

### Kotlin + Java 混合

```groovy
android {
    // 同时支持 Java 和 Kotlin
    sourceSets {
        main {
            java.srcDirs += ['src/main/java', 'src/main/kotlin']
        }
    }
}
```

### Kotlin + NDK 混合

```groovy
android {
    externalNativeBuild {
        cmake {
            path "src/main/cpp/CMakeLists.txt"
        }
    }
}
```

---

## 八、技术栈对照表

| 功能 | Kotlin/Compose | Java/XML | C++ NDK |
|-----|---------------|----------|---------|
| UI开发 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ❌ |
| 业务逻辑 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐ |
| 性能计算 | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| 图像处理 | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| 音视频 | ⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐⭐ |
| 开发速度 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐ |
| 维护性 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐ |