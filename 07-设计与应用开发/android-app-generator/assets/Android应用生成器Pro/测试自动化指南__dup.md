---
name: android-testing-guide
version: "1.0"
description: Android测试自动化指南 - 单元测试、集成测试、UI测试、模拟器自动化、测试最佳实践。
---

# Android测试自动化指南

---

## 一、测试金字塔

```
        ┌─────────────┐
        │   UI Tests  │  (少量，执行慢)
        │  Espresso   │
        ├─────────────┤
        │ Integration │  (中等数量)
        │    Tests    │
        ├─────────────┤
        │   Unit      │  (大量，执行快)
        │   Tests     │
        └─────────────┘
```

---

## 二、单元测试

### 测试依赖配置

```kotlin
dependencies {
    // JUnit
    testImplementation("junit:junit:4.13.2")
    
    // Mockito
    testImplementation("org.mockito.kotlin:mockito-kotlin:5.1.0")
    
    // Kotlin Coroutines Test
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.7.3")
    
    // AndroidX Test
    testImplementation("androidx.arch.core:core-testing:2.2.0")
    
    // Turbine (Flow 测试)
    testImplementation("app.cash.turbine:turbine:1.0.0")
}
```

### Repository 测试

```kotlin
class UserRepositoryTest {

    private lateinit var apiService: ApiService
    private lateinit var userDao: UserDao
    private lateinit var repository: UserRepository

    @Before
    fun setup() {
        apiService = mock()
        userDao = mock()
        repository = UserRepositoryImpl(apiService, userDao)
    }

    @Test
    fun `getUsers returns success when api call succeeds`() = runTest {
        // Given
        val expectedUsers = listOf(
            UserEntity("1", "Test", "test@test.com", null)
        )
        val response = Response.success(expectedUsers.map { it.toModel() })
        whenever(apiService.getUsers()).thenReturn(response)

        // When
        val result = repository.getUsers()

        // Then
        assertTrue(result.isSuccess)
        assertEquals(expectedUsers.size, result.getOrNull()?.size)
    }

    @Test
    fun `getUsers returns cached data when network fails`() = runTest {
        // Given
        val cachedUsers = listOf(
            UserEntity("1", "Cached", "cached@test.com", null)
        )
        whenever(apiService.getUsers()).thenReturn(Response.error(500, mock()))
        whenever(userDao.getAll()).thenReturn(flowOf(cachedUsers))

        // When
        val result = repository.getUsers()

        // Then
        assertTrue(result.isSuccess)
        assertEquals(cachedUsers.size, result.getOrNull()?.size)
    }

    @Test
    fun `getUsers returns failure when both network and cache fail`() = runTest {
        // Given
        whenever(apiService.getUsers()).thenReturn(Response.error(500, mock()))
        whenever(userDao.getAll()).thenReturn(flowOf(emptyList()))

        // When
        val result = repository.getUsers()

        // Then
        assertTrue(result.isFailure)
    }
}
```

### ViewModel 测试

```kotlin
@OptIn(ExperimentalCoroutinesApi::class)
class HomeViewModelTest {

    @get:Rule
    val dispatcherRule = StandardTestDispatcher()

    @get:Rule
    val instantTaskExecutorRule = InstantTaskExecutorRule()

    private lateinit var repository: UserRepository
    private lateinit var viewModel: HomeViewModel

    @Before
    fun setup() {
        repository = mock()
        viewModel = HomeViewModel(repository)
    }

    @Test
    fun `initial state is loading`() = runTest {
        // Given
        whenever(repository.getUsers()).thenReturn(Result.success(emptyList()))

        // When
        val initialState = viewModel.uiState.value

        // Then
        assertTrue(initialState.isLoading)
    }

    @Test
    fun `loadData updates state with users on success`() = runTest {
        // Given
        val users = listOf(User("1", "Test", "test@test.com"))
        whenever(repository.getUsers()).thenReturn(Result.success(users))

        // When
        viewModel.loadData()
        advanceUntilIdle()

        // Then
        val state = viewModel.uiState.value
        assertFalse(state.isLoading)
        assertEquals(users, state.items)
        assertNull(state.error)
    }

    @Test
    fun `loadData updates state with error on failure`() = runTest {
        // Given
        val error = "Network error"
        whenever(repository.getUsers()).thenReturn(Result.failure(Exception(error)))

        // When
        viewModel.loadData()
        advanceUntilIdle()

        // Then
        val state = viewModel.uiState.value
        assertFalse(state.isLoading)
        assertEquals(error, state.error)
    }
}
```

### Flow 测试 (Turbine)

```kotlin
@Test
fun `observeUsers emits cached users`() = runTest {
    // Given
    val users = listOf(UserEntity("1", "Test", "test@test.com", null))
    whenever(userDao.getAll()).thenReturn(flowOf(users))

    // When & Then
    repository.observeUsers().test {
        assertEquals(users, awaitItem())
        cancelAndIgnoreRemainingEvents()
    }
}
```

---

## 三、UI测试 (Compose)

### 测试依赖配置

```kotlin
dependencies {
    androidTestImplementation("androidx.test.ext:junit:1.1.5")
    androidTestImplementation("androidx.test.espresso:espresso-core:3.5.1")
    androidTestImplementation(platform("androidx.compose:compose-bom:2024.02.00"))
    androidTestImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
}
```

### Compose UI 测试

```kotlin
@RunWith(AndroidJUnit4::class)
class HomeScreenTest {

    @get:Rule
    val composeTestRule = createComposeRule()

    @Test
    fun displaysLoadingIndicator_whenLoading() {
        // Given
        val uiState = HomeUiState(isLoading = true)

        // When
        composeTestRule.setContent {
            HomeScreenContent(uiState = uiState)
        }

        // Then
        composeTestRule.onNodeWithTag("loading")
            .assertIsDisplayed()
    }

    @Test
    fun displaysUserList_whenLoaded() {
        // Given
        val users = listOf(User("1", "Test User", "test@test.com"))
        val uiState = HomeUiState(items = users)

        // When
        composeTestRule.setContent {
            HomeScreenContent(uiState = uiState)
        }

        // Then
        composeTestRule.onNodeWithText("Test User")
            .assertIsDisplayed()
    }

    @Test
    fun displaysError_whenErrorOccurs() {
        // Given
        val uiState = HomeUiState(error = "Network error")

        // When
        composeTestRule.setContent {
            HomeScreenContent(uiState = uiState)
        }

        // Then
        composeTestRule.onNodeWithText("Network error")
            .assertIsDisplayed()
    }

    @Test
    fun clickRetry_callsRetryFunction() {
        // Given
        var retryCalled = false
        val uiState = HomeUiState(error = "Error")

        // When
        composeTestRule.setContent {
            HomeScreenContent(
                uiState = uiState,
                onRetry = { retryCalled = true }
            )
        }
        composeTestRule.onNodeWithText("Retry")
            .performClick()

        // Then
        assertTrue(retryCalled)
    }
}
```

---

## 四、集成测试

```kotlin
@RunWith(AndroidJUnit4::class)
@MediumTest
class UserRepositoryIntegrationTest {

    private lateinit var database: AppDatabase
    private lateinit var userDao: UserDao
    private lateinit var repository: UserRepository

    @Before
    fun setup() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        database = Room.inMemoryDatabaseBuilder(
            context,
            AppDatabase::class.java
        ).allowMainThreadQueries().build()
        
        userDao = database.userDao()
        // 使用真实 API 或 MockWebServer
        repository = UserRepositoryImpl(
            apiService = ApiClient.create(),
            userDao = userDao
        )
    }

    @After
    fun teardown() {
        database.close()
    }

    @Test
    fun saveAndRetrieveUser() = runTest {
        // Given
        val user = User("1", "Test", "test@test.com")

        // When
        repository.saveUser(user.toEntity())
        val result = repository.getUser("1")

        // Then
        assertTrue(result.isSuccess)
        assertEquals(user, result.getOrNull())
    }
}
```

---

## 五、测试命名规范

```kotlin
// Given-When-Then 格式
@Test
fun `methodName_inputCondition_expectedBehavior`() = runTest {
    // Given (准备数据)

    // When (执行操作)

    // Then (验证结果)
}

// 示例
@Test
fun `getUsers_returnsSuccess_whenApiCallSucceeds`() { }

@Test
fun `loadData_updatesState_withUsersOnSuccess`() { }

@Test
fun `clickRetry_callsRetryFunction`() { }
```

---

## 六、测试覆盖率配置

```kotlin
// build.gradle.kts
android {
    buildTypes {
        debug {
            enableUnitTestCoverage = true
            enableAndroidTestCoverage = true
        }
    }
}
```

运行覆盖率报告：
```bash
./gradlew createDebugCoverageReport
```

---

## 七、测试最佳实践

### 1. 测试原则

- **FIRST原则**：Fast, Independent, Repeatable, Self-validating, Timely
- 单元测试应该快速执行
- 测试之间相互独立
- 测试可以重复运行
- 测试自动验证结果
- 测试及时编写

### 2. 测试边界

| 测试类型 | 测试内容 | 速度 |
|---------|---------|------|
| 单元测试 | 业务逻辑、算法、数据处理 | 快 |
| 集成测试 | 组件协作、数据库交互 | 中 |
| UI测试 | 用户交互、界面显示 | 慢 |

### 3. Mock vs 真实实现

| 场景 | 推荐方案 |
|-----|---------|
| Repository 测试 | Mock API 和 DAO |
| ViewModel 测试 | Mock Repository |
| UI 测试 | Mock ViewModel |
| 集成测试 | 真实数据库 |

---

## 八、常见测试模式

### 参数化测试

```kotlin
@ParameterizedTest
@CsvSource(
    "1, Test1, test1@test.com",
    "2, Test2, test2@test.com"
)
fun `validate user data`(
    id: String,
    name: String,
    email: String
) {
    val user = User(id, name, email)
    assertTrue(user.isValid())
}
```

### 测试协程

```kotlin
@OptIn(ExperimentalCoroutinesApi::class)
class CoroutineTest {

    @get:Rule
    val dispatcherRule = StandardTestDispatcher()

    @Test
    fun testCoroutine() = runTest {
        // 测试代码
        advanceUntilIdle() // 等待所有协程完成
    }
}
```

---

## 九、测试命令速查

```bash
# 运行所有单元测试
./gradlew test

# 运行特定测试类
./gradlew test --tests "com.example.UserRepositoryTest"

# 运行特定测试方法
./gradlew test --tests "com.example.UserRepositoryTest.getUsers_success"

# 运行 UI 测试
./gradlew connectedAndroidTest

# 生成覆盖率报告
./gradlew createDebugCoverageReport

# 查看测试报告
open app/build/reports/tests/testDebugUnitTest/index.html
```