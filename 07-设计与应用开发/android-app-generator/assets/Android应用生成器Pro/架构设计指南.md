---
name: android-architecture-guide
version: "1.0"
description: Android架构设计指南 - MVVM架构最佳实践、ViewModel模式、Repository模式、单向数据流、数据层架构设计。
---

# Android架构设计指南

---

## 一、架构概览

### 推荐架构：MVVM + Repository

```
┌─────────────────────────────────────────────────────────┐
│                    UI Layer (Compose)                    │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐  │
│  │   Screen    │───▶│ ViewModel   │◀───│   State     │  │
│  │ (Composable)│    │             │    │  (UiState)  │  │
│  └─────────────┘    └──────┬──────┘    └─────────────┘  │
└────────────────────────────┼────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────┐
│                    Data Layer                             │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐  │
│  │ Repository  │───▶│   Local     │    │   Remote    │  │
│  │             │    │ (Room/      │    │ (Retrofit)  │  │
│  │             │    │  DataStore) │    │             │  │
│  └─────────────┘    └─────────────┘    └─────────────┘  │
└─────────────────────────────────────────────────────────┘
```

---

## 二、ViewModel 模式

### 基础 ViewModel

```kotlin
@HiltViewModel
class HomeViewModel @Inject constructor(
    private val userRepository: UserRepository
) : ViewModel() {

    // 私有可变状态
    private val _uiState = MutableStateFlow(HomeUiState())
    // 公开的不可变状态
    val uiState: StateFlow<HomeUiState> = _uiState.asStateFlow()

    init {
        loadData()
    }

    fun loadData() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            
            userRepository.getUsers()
                .onSuccess { users ->
                    _uiState.update { it.copy(isLoading = false, items = users) }
                }
                .onFailure { exception ->
                    _uiState.update { it.copy(isLoading = false, error = exception.message) }
                }
        }
    }

    fun retry() {
        loadData()
    }
}

// UI 状态数据类
data class HomeUiState(
    val isLoading: Boolean = false,
    val items: List<User> = emptyList(),
    val error: String? = null
)
```

### 复杂状态管理

```kotlin
// 使用密封类表示不同状态
sealed interface HomeUiState {
    object Loading : HomeUiState
    data class Success(val users: List<User>) : HomeUiState
    data class Error(val message: String) : HomeUiState
}

@HiltViewModel
class HomeViewModel @Inject constructor(
    private val userRepository: UserRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow<HomeUiState>(HomeUiState.Loading)
    val uiState: StateFlow<HomeUiState> = _uiState.asStateFlow()

    fun loadData() {
        viewModelScope.launch {
            _uiState.value = HomeUiState.Loading
            
            val result = userRepository.getUsers()
            _uiState.value = result.fold(
                onSuccess = { HomeUiState.Success(it) },
                onFailure = { HomeUiState.Error(it.message ?: "Unknown error") }
            )
        }
    }
}
```

---

## 三、Repository 模式

### Repository 接口定义

```kotlin
interface UserRepository {
    suspend fun getUsers(): Result<List<User>>
    suspend fun getUser(id: String): Result<User>
    suspend fun saveUser(user: User): Result<Unit>
    fun observeUsers(): Flow<List<User>>
}
```

### Repository 实现

```kotlin
class UserRepositoryImpl @Inject constructor(
    private val apiService: ApiService,
    private val userDao: UserDao,
    private val ioDispatcher: CoroutineDispatcher = Dispatchers.IO
) : UserRepository {

    // 网络优先策略
    override suspend fun getUsers(): Result<List<User>> = withContext(ioDispatcher) {
        try {
            val response = apiService.getUsers()
            if (response.isSuccessful) {
                val users = response.body() ?: emptyList()
                // 缓存到本地
                userDao.insertAll(users)
                Result.success(users)
            } else {
                // 网络失败，尝试本地缓存
                val cached = userDao.getAll().first()
                if (cached.isNotEmpty()) {
                    Result.success(cached)
                } else {
                    Result.failure(Exception("Network error: ${response.code()}"))
                }
            }
        } catch (e: Exception) {
            // 网络异常，尝试本地缓存
            val cached = userDao.getAll().first()
            if (cached.isNotEmpty()) {
                Result.success(cached)
            } else {
                Result.failure(e)
            }
        }
    }

    override fun observeUsers(): Flow<List<User>> = userDao.getAll()

    override suspend fun getUser(id: String): Result<User> = withContext(ioDispatcher) {
        try {
            val response = apiService.getUser(id)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception("User not found"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun saveUser(user: User): Result<Unit> = withContext(ioDispatcher) {
        try {
            userDao.insert(user)
            Result.success(Unit)
        } catch (e: Exception) {
            Result.failure(e)
        }
    }
}
```

---

## 四、数据层架构

### Room 数据库

```kotlin
// Entity
@Entity(tableName = "users")
data class UserEntity(
    @PrimaryKey val id: String,
    val name: String,
    val email: String,
    val avatar: String?,
    val createdAt: Long = System.currentTimeMillis()
)

// DAO
@Dao
interface UserDao {
    @Query("SELECT * FROM users ORDER BY createdAt DESC")
    fun getAll(): Flow<List<UserEntity>>

    @Query("SELECT * FROM users WHERE id = :id")
    fun getById(id: String): Flow<UserEntity?>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(user: UserEntity)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertAll(users: List<UserEntity>)

    @Delete
    suspend fun delete(user: UserEntity)

    @Query("DELETE FROM users")
    suspend fun deleteAll()
}

// Database
@Database(
    entities = [UserEntity::class],
    version = 1,
    exportSchema = false
)
abstract class AppDatabase : RoomDatabase() {
    abstract fun userDao(): UserDao
}
```

### Retrofit API

```kotlin
// API Service
interface ApiService {
    @GET("users")
    suspend fun getUsers(): Response<List<UserResponse>>

    @GET("users/{id}")
    suspend fun getUser(@Path("id") id: String): Response<UserResponse>

    @POST("users")
    suspend fun createUser(@Body user: UserRequest): Response<UserResponse>

    @PUT("users/{id}")
    suspend fun updateUser(
        @Path("id") id: String,
        @Body user: UserRequest
    ): Response<UserResponse>
}

// API Client
object ApiClient {
    private const val BASE_URL = "https://api.example.com/v1/"

    fun create(): ApiService {
        val loggingInterceptor = HttpLoggingInterceptor().apply {
            level = if (BuildConfig.DEBUG) {
                HttpLoggingInterceptor.Level.BODY
            } else {
                HttpLoggingInterceptor.Level.NONE
            }
        }

        val authInterceptor = Interceptor { chain ->
            val request = chain.request().newBuilder()
                .addHeader("Authorization", "Bearer ${getToken()}")
                .build()
            chain.proceed(request)
        }

        val client = OkHttpClient.Builder()
            .addInterceptor(authInterceptor)
            .addInterceptor(loggingInterceptor)
            .connectTimeout(30, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .build()

        return Retrofit.Builder()
            .baseUrl(BASE_URL)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(ApiService::class.java)
    }
}
```

---

## 五、依赖注入 (Hilt)

### Application 类

```kotlin
@HiltAndroidApp
class App : Application()
```

### Module 定义

```kotlin
// 网络模块
@Module
@InstallIn(SingletonComponent::class)
object NetworkModule {

    @Provides
    @Singleton
    fun provideOkHttpClient(): OkHttpClient {
        return OkHttpClient.Builder()
            .addInterceptor(HttpLoggingInterceptor().apply {
                level = HttpLoggingInterceptor.Level.BODY
            })
            .connectTimeout(30, TimeUnit.SECONDS)
            .build()
    }

    @Provides
    @Singleton
    fun provideRetrofit(client: OkHttpClient): ApiService {
        return Retrofit.Builder()
            .baseUrl("https://api.example.com/v1/")
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(ApiService::class.java)
    }
}

// 数据库模块
@Module
@InstallIn(SingletonComponent::class)
object DatabaseModule {

    @Provides
    @Singleton
    fun provideDatabase(
        @ApplicationContext context: Context
    ): AppDatabase {
        return Room.databaseBuilder(
            context,
            AppDatabase::class.java,
            "app_database"
        )
            .addCallback(object : RoomDatabase.Callback() {
                override fun onCreate(db: SupportSQLiteDatabase) {
                    // 初始化数据
                }
            })
            .build()
    }

    @Provides
    fun provideUserDao(database: AppDatabase): UserDao = database.userDao()
}

// Repository 模块
@Module
@InstallIn(SingletonComponent::class)
object RepositoryModule {

    @Provides
    @Singleton
    fun provideUserRepository(
        apiService: ApiService,
        userDao: UserDao
    ): UserRepository = UserRepositoryImpl(apiService, userDao)
}
```

---

## 六、导航设计

### Navigation Compose

```kotlin
// 导航路由定义
sealed class Screen(val route: String) {
    object Home : Screen("home")
    object Detail : Screen("detail/{id}") {
        fun createRoute(id: String) = "detail/$id"
    }
    object Settings : Screen("settings")
}

// 导航图
@Composable
fun AppNavigation() {
    val navController = rememberNavController()
    
    NavHost(
        navController = navController,
        startDestination = Screen.Home.route
    ) {
        composable(Screen.Home.route) {
            HomeScreen(
                onNavigateToDetail = { id ->
                    navController.navigate(Screen.Detail.createRoute(id))
                },
                onNavigateToSettings = {
                    navController.navigate(Screen.Settings.route)
                }
            )
        }
        
        composable(
            route = Screen.Detail.route,
            arguments = listOf(navArgument("id") { type = NavType.StringType })
        ) { backStackEntry ->
            val id = backStackEntry.arguments?.getString("id") ?: ""
            DetailScreen(
                id = id,
                onNavigateBack = { navController.popBackStack() }
            )
        }
        
        composable(Screen.Settings.route) {
            SettingsScreen(
                onNavigateBack = { navController.popBackStack() }
            )
        }
    }
}
```

---

## 七、单向数据流

```
┌──────────┐    Event    ┌───────────┐
│    UI    │ ──────────▶ │ ViewModel │
│(Compose) │             │           │
└──────────┘             └─────┬─────┘
     ▲                         │
     │                         ▼
     │                   ┌───────────┐
     │     State         │ Repository│
     └───────────────────│           │
                         └─────┬─────┘
                               │
                               ▼
                         ┌───────────┐
                         │ Data Source│
                         └───────────┘
```

**原则**：
1. 状态从 ViewModel 单向流向 UI
2. 事件从 UI 单向流向 ViewModel
3. ViewModel 处理事件并更新状态
4. UI 观察状态并响应变化

---

## 八、错误处理策略

```kotlin
// Repository 层返回 Result
suspend fun getUsers(): Result<List<User>>

// ViewModel 层处理错误
fun loadData() {
    viewModelScope.launch {
        _uiState.update { it.copy(isLoading = true) }
        
        runCatching { repository.getUsers() }
            .onSuccess { result ->
                result.onSuccess { users ->
                    _uiState.update { it.copy(isLoading = false, items = users) }
                }.onFailure { error ->
                    handleError(error)
                }
            }
            .onFailure { error ->
                handleError(error)
            }
    }
}

private fun handleError(error: Throwable) {
    val message = when (error) {
        is java.net.UnknownHostException -> "网络不可用"
        is java.net.SocketTimeoutException -> "请求超时"
        is HttpException -> "服务器错误: ${error.code()}"
        else -> error.message ?: "未知错误"
    }
    _uiState.update { it.copy(isLoading = false, error = message) }
}
```

---

## 九、架构检查清单

- [ ] ViewModel 正确使用 StateFlow/State
- [ ] Repository 接口抽象数据源
- [ ] 使用 Result 类型处理错误
- [ ] 协程绑定正确的作用域
- [ ] Hilt 依赖注入配置完成
- [ ] 导航使用 Navigation Compose
- [ ] 数据流单向流动
- [ ] 错误处理统一策略