# 第01期 · 移动端逆向靶场引导任务

> 本期靶场：`lab01-target.apk`（包名 `com.example.dyhelper`）
> 教学方式：**自主学习 + 引导实践**。请按任务顺序推进，先自己动手分析，卡住了再看提示。
> 所有操作仅限本地模拟器/分析环境，禁止外溢。

---

## 🎯 靶场目标

一个典型的 Android 应用，**带有加壳/保护机制**：表面只有一个 `classes.dex`，但存在 `libdexkit.so`、`libdy_runtime.so` 等 native 组件和 `payload-*.dydx` 动态载荷。你的任务是：**自主逆向分析它的保护机制，还原真实代码，并对它完成一处修改操作。**

## 📚 学习目标（动手前先了解，对应仓库技能）

- APK 结构与清单分析 → `01-移动端逆向/apktool-decode/SKILL.md`、`apk-clues-extract/SKILL.md`
- 加固壳识别与脱壳思路 → `01-移动端逆向/packer-identify/SKILL.md`、`android-unpack-frida/SKILL.md`
- DEX 动态 Dump → `01-移动端逆向/dex-dump/SKILL.md`
- Frida 动态分析 → `01-移动端逆向/frida-hook/SKILL.md`、`frida-scripts/SKILL.md`
- 脱壳后代码阅读 → `01-移动端逆向/jadx-decompile/SKILL.md`
- 修改与重打包 → `01-移动端逆向/reverse-patch-techniques/SKILL.md`、`smali-repack/SKILL.md`、`android-release-signing/SKILL.md`

## 📝 引导任务（按顺序完成）

### 任务 1：环境准备与初查
- [ ] 将 `lab01-target.apk` 安装到模拟器并启动，记录界面表现与可疑行为
- [ ] 用 apktool 解码，查看 AndroidManifest 的包名、入口 Activity、权限，记录发现
- **观察点**：manifest 里声明的组件与 native 库之间有什么联系？

### 任务 2：识别保护机制
- [ ] 解压 APK，盘点 DEX 数量与 `lib/`、`assets/` 下的可疑组件
- [ ] 对照 `packer-identify` 技能，判断该 APK 使用了哪种保护/加固方式，给出**你的判断依据**
- **观察点**：`classes.dex` 与 `payload-*.dydx` 哪个才是真实业务代码？如何验证？

### 任务 3：还原真实 DEX（脱壳）
- [ ] 选择一条脱壳路径（静态 dump 或 Frida 动态 hook），从内存中还原出真实的 DEX
- [ ] 将还原出的 DEX 用 jadx 反编译，确认能看到可读的业务代码
- **观察点**：脱壳前后代码量差异说明了什么？壳的入口点在哪里？

### 任务 4：业务逻辑分析
- [ ] 在脱壳后的代码中定位关键逻辑：`daily_token`、签名/校验相关代码、网络交互
- [ ] 画出你理解的关键校验流程图，标明校验发生的位置
- **观察点**：哪些校验会被执行？篡改什么会导致校验失败？

### 任务 5：修改操作（动手改）
- [ ] 选择一个校验点，通过修改 DEX/smali（或 Frida Hook）改变其行为
- [ ] 重新签名、安装重打包后的 APK，验证修改是否生效
- **观察点**：修改后应用行为变化说明了什么？签名机制在其中起了什么作用？

## 💡 卡点提示（先自己尝试，卡住再看，逐级释放）

- **Hint 1（任务2）**：注意 `assets/dyhelper/` 目录和 `libdy_runtime` 的名字——"动态加载"通常意味着真实代码不在表面的 DEX 里。
- **Hint 2（任务3）**：加固应用的 DEX 在运行时才被解密到内存，可以从内存中 dump；Frida 可以在加载完成时拦截。
- **Hint 3（任务5）**：若修改后安装失败，大概率是签名校验——参考 `android-release-signing` 技能重新签名，必要时用 `signature-bypass` 思路处理。

## ✅ 验收标准

完成本期需提交以下成果（缺一不可）：

1. **分析报告**：加固方式判断 + 判断依据 + 脱壳方法选择理由
2. **脱壳产物**：还原出的真实 DEX 文件（及 jadx 反编译目录）
3. **流程图**：关键校验逻辑流程图
4. **修改验证**：修改点说明 + 修改前后行为对比（截图或文字记录）

## ⚠️ 安全声明

本期靶场仅用于教学练习。所有脱壳、Hook、修改行为**只允许在本地模拟器/分析环境进行**，禁止将相关技术用于任何真实目标。
