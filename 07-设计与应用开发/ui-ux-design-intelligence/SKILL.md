---
name: ui-ux-design-intelligence
description: 'UI/UX 设计智能。50 种风格、21 个调色板、50 组字体搭配、20 类图表、9 种技术栈（React、Next.js、Vue、Svelte、SwiftUI、React Native、Flutter、Tailwind、shadcn/ui）。动作：plan、build、create、design、implement、review、fix、improve、optimize、enhance、refactor、check
  UI/UX 代码。项目：网站、落地页、仪表盘、管理后台、电商、SaaS、作品集、博客、移动应用、.html、.tsx、.vue、.svelte。元素：button、modal、navbar、sidebar、card、table、form、chart。风格：glassmorphism、claymorphism、minimalism、brutalism、neumorphism、bento
  grid、dark mode、responsive、skeuomorphism、flat design。主题：color palette、accessibility、animation、layout、typography、font pairing、spacing、hover、shadow、gradient。集成：shadcn/ui
  MCP 用于组件搜索与示例 另含：UI/UX design intelligence and implementation guidance for building polished interfaces. Use when the user
  asks for UI de；Comprehensive design guide for web and mobile applications. Contains 67 styles, 96 color palettes, 57 font
  pairings, 99 '
metadata:
  category: 07-设计与应用开发
  sources:
  - 优构建应用相关/UI_UX 设计智能
  - 优构建应用相关/精美UI指导
  - 优构建应用相关/网页和移动应用的全面设计指南
  merged: true
  assets: 85
---

# ui-ux-design-intelligence

> 本技能由 **3** 个原始技能合并去重而成，完整原始内容按来源分节保留在下方。


<!-- 主来源 | 源: 优构建应用相关/UI_UX 设计智能 -->


## ▸ 来源：优构建应用相关/UI_UX 设计智能

## UI/UX Pro Max - 设计智能

面向 Web 与移动应用的全面设计指南。包含 50+ 种风格、97 个调色板、57 组字体搭配、99 条 UX 指南，以及覆盖 9 种技术栈的 25 类图表。可搜索数据库，提供基于优先级的推荐。

### 适用时机

在以下情况参考这些指南：
- 设计新的 UI 组件或页面
- 选择调色板与字体
- 审查代码中的 UX 问题
- 构建落地页或仪表盘
- 落实无障碍要求

### 按优先级划分的规则类别

| 优先级 | 类别 | 影响 | 领域 |
|----------|----------|--------|--------|
| 1 | 无障碍（Accessibility） | 关键（CRITICAL） | `ux` |
| 2 | 触摸与交互 | 关键（CRITICAL） | `ux` |
| 3 | 性能 | 高（HIGH） | `ux` |
| 4 | 布局与响应式 | 高（HIGH） | `ux` |
| 5 | 字体与颜色 | 中（MEDIUM） | `typography`、`color` |
| 6 | 动画 | 中（MEDIUM） | `ux` |
| 7 | 风格选择 | 中（MEDIUM） | `style`、`product` |
| 8 | 图表与数据 | 低（LOW） | `chart` |

### 快速参考

#### 1. 无障碍（CRITICAL）

- `color-contrast` - 正文最小对比度 4.5:1
- `focus-states` - 交互元素上有可见焦点环
- `alt-text` - 有意义图片配描述性 alt 文本
- `aria-labels` - 纯图标按钮用 aria-label
- `keyboard-nav` - Tab 顺序与视觉顺序一致
- `form-labels` - 使用带 for 属性的 label

#### 2. 触摸与交互（CRITICAL）

- `touch-target-size` - 最小 44x44px 触摸目标
- `hover-vs-tap` - 主交互用 click/tap
- `loading-buttons` - 异步操作期间禁用按钮
- `error-feedback` - 在问题附近给出清晰错误信息
- `cursor-pointer` - 可点击元素添加 cursor-pointer

#### 3. 性能（HIGH）

- `image-optimization` - 使用 WebP、srcset、懒加载
- `reduced-motion` - 检查 prefers-reduced-motion
- `content-jumping` - 为异步内容预留空间

#### 4. 布局与响应式（HIGH）

- `viewport-meta` - width=device-width initial-scale=1
- `readable-font-size` - 移动端正文最小 16px
- `horizontal-scroll` - 确保内容适配视口宽度
- `z-index-management` - 定义 z-index 尺度（10, 20, 30, 50）

#### 5. 字体与颜色（MEDIUM）

- `line-height` - 正文使用 1.5-1.75
- `line-length` - 每行限制 65-75 字符
- `font-pairing` - 匹配标题/正文字体个性

#### 6. 动画（MEDIUM）

- `duration-timing` - 微交互使用 150-300ms
- `transform-performance` - 使用 transform/opacity，而非 width/height
- `loading-states` - 骨架屏或加载动画

#### 7. 风格选择（MEDIUM）

- `style-match` - 风格与产品类型匹配
- `consistency` - 所有页面使用同一风格
- `no-emoji-icons` - 使用 SVG 图标，而非 emoji

#### 8. 图表与数据（LOW）

- `chart-type` - 图表类型与数据类型匹配
- `color-guidance` - 使用可访问的调色板
- `data-table` - 为无障碍提供表格替代

### 如何使用

使用下方 CLI 工具搜索特定领域。

---

### 前置条件

检查是否已安装 Python：

```bash
python3 --version || python --version
```

若未安装 Python，按用户操作系统安装：

**macOS:**
```bash
brew install python3
```

**Ubuntu/Debian:**
```bash
sudo apt update && sudo apt install python3
```

**Windows:**
```powershell
winget install Python.Python.3.12
```

---

### 如何使用本 Skill

当用户请求 UI/UX 工作（design、build、create、implement、review、fix、improve）时，遵循此工作流：

#### 第 1 步：分析用户需求

从用户请求中提取关键信息：
- **产品类型**：SaaS、电商、作品集、仪表盘、落地页等
- **风格关键词**：minimal、playful、professional、elegant、dark mode 等
- **行业**：healthcare、fintech、gaming、education 等
- **技术栈**：React、Vue、Next.js，或默认 `html-tailwind`

#### 第 2 步：生成设计系统（必需）

**始终以 `--design-system` 开头**，以获得带推理的全面推荐：

```bash
python3 .claude/skills/ui-ux-pro-max/scripts/search.py "<product_type> <industry> <keywords>" --design-system [-p "Project Name"]
```

该命令：
1. 并行搜索 5 个领域（product、style、color、landing、typography）
2. 应用来自 `ui-reasoning.csv` 的推理规则选择最佳匹配
3. 返回完整设计系统：模式、风格、颜色、字体、效果
4. 包含应避免的反模式

**示例：**
```bash
python3 .claude/skills/ui-ux-pro-max/scripts/search.py "beauty spa wellness service" --design-system -p "Serenity Spa"
```

#### 第 3 步：用详细搜索补充（按需）

获得设计系统后，使用领域搜索获取更多细节：

```bash
python3 .claude/skills/ui-ux-pro-max/scripts/search.py "<keyword>" --domain <domain> [-n <max_results>]
```

**何时使用详细搜索：**

| 需求 | 领域 | 示例 |
|------|--------|---------|
| 更多风格选项 | `style` | `--domain style "glassmorphism dark"` |
| 图表推荐 | `chart` | `--domain chart "real-time dashboard"` |
| UX 最佳实践 | `ux` | `--domain ux "animation accessibility"` |
| 替代字体 | `typography` | `--domain typography "elegant luxury"` |
| 落地页结构 | `landing` | `--domain landing "hero social-proof"` |

#### 第 4 步：技术栈指南（默认：html-tailwind）

获取实现相关的特定最佳实践。若用户未指定技术栈，**默认 `html-tailwind`**。

```bash
python3 .claude/skills/ui-ux-pro-max/scripts/search.py "<keyword>" --stack html-tailwind
```

可用技术栈：`html-tailwind`、`react`、`nextjs`、`vue`、`svelte`、`swiftui`、`react-native`、`flutter`、`shadcn`

---

### 搜索参考

#### 可用领域

| 领域 | 用于 | 示例关键词 |
|--------|---------|------------------|
| `product` | 产品类型推荐 | SaaS、e-commerce、portfolio、healthcare、beauty、service |
| `style` | UI 风格、颜色、效果 | glassmorphism、minimalism、dark mode、brutalism |
| `typography` | 字体搭配、Google Fonts | elegant、playful、professional、modern |
| `color` | 按产品类型的调色板 | saas、ecommerce、healthcare、beauty、fintech、service |
| `landing` | 页面结构、CTA 策略 | hero、hero-centric、testimonial、pricing、social-proof |
| `chart` | 图表类型、库推荐 | trend、comparison、timeline、funnel、pie |
| `ux` | 最佳实践、反模式 | animation、accessibility、z-index、loading |
| `react` | React/Next.js 性能 | waterfall、bundle、suspense、memo、rerender、cache |
| `web` | Web 界面指南 | aria、focus、keyboard、semantic、virtualize |
| `prompt` | AI 提示、CSS 关键词 | (风格名) |

#### 可用技术栈

| 技术栈 | 重点 |
|-------|-------|
| `html-tailwind` | Tailwind 工具类、响应式、a11y（默认） |
| `react` | 状态、hooks、性能、模式 |
| `nextjs` | SSR、路由、图片、API 路由 |
| `vue` | Composition API、Pinia、Vue Router |
| `svelte` | Runes、stores、SvelteKit |
| `swiftui` | Views、State、Navigation、Animation |
| `react-native` | Components、Navigation、Lists |
| `flutter` | Widgets、State、Layout、Theming |
| `shadcn` | shadcn/ui 组件、主题、表单、模式 |

---

### 示例工作流

**用户请求：** "Làm landing page cho dịch vụ chăm sóc da chuyên nghiệp"（为专业护肤服务做落地页）

#### 第 1 步：分析需求
- 产品类型：美容/水疗服务
- 风格关键词：elegant、professional、soft
- 行业：美容/健康
- 技术栈：html-tailwind（默认）

#### 第 2 步：生成设计系统（必需）

```bash
python3 .claude/skills/ui-ux-pro-max/scripts/search.py "beauty spa wellness service elegant" --design-system -p "Serenity Spa"
```

**输出：** 含模式、风格、颜色、字体、效果与反模式的完整设计系统。

#### 第 3 步：用详细搜索补充（按需）

```bash
## 获取动画与无障碍的 UX 指南
python3 .claude/skills/ui-ux-pro-max/scripts/search.py "animation accessibility" --domain ux

## 如需替代字体选项
python3 .claude/skills/ui-ux-pro-max/scripts/search.py "elegant luxury serif" --domain typography
```

#### 第 4 步：技术栈指南

```bash
python3 .claude/skills/ui-ux-pro-max/scripts/search.py "layout responsive form" --stack html-tailwind
```

**然后：** 综合设计系统 + 详细搜索并实现设计。

---

### 输出格式

`--design-system` 标志支持两种输出格式：

```bash
## ASCII 框（默认）- 适合终端显示
python3 .claude/skills/ui-ux-pro-max/scripts/search.py "fintech crypto" --design-system

## Markdown - 适合文档
python3 .claude/skills/ui-ux-pro-max/scripts/search.py "fintech crypto" --design-system -f markdown
```

---

### 获得更好结果的技巧

1. **关键词要具体** - "healthcare SaaS dashboard" > "app"
2. **多次搜索** - 不同关键词揭示不同洞见
3. **组合领域** - Style + Typography + Color = 完整设计系统
4. **始终检查 UX** - 搜索 "animation"、"z-index"、"accessibility" 发现常见问题
5. **使用 stack 标志** - 获取实现相关的特定最佳实践
6. **迭代** - 若首次搜索不匹配，换关键词重试

---

### 专业 UI 的通用规则

这些是常被忽视、导致 UI 显得不专业的方面：

#### 图标与视觉元素

| 规则 | 应做 | 勿做 |
|------|----|----- |
| **不用 emoji 图标** | 使用 SVG 图标（Heroicons、Lucide、Simple Icons） | 将 🎨 🚀 ⚙️ 等 emoji 当 UI 图标 |
| **稳定的悬停状态** | 悬停时用颜色/透明度过渡 | 使用导致布局位移的缩放变换 |
| **正确的品牌 logo** | 从 Simple Icons 查官方 SVG | 猜测或使用错误 logo 路径 |
| **一致的图标尺寸** | 使用固定 viewBox（24x24）配 w-6 h-6 | 随机混用不同图标尺寸 |

#### 交互与光标

| 规则 | 应做 | 勿做 |
|------|----|----- |
| **cursor pointer** | 所有可点击/可悬停卡片加 `cursor-pointer` | 交互元素保留默认光标 |
| **悬停反馈** | 提供视觉反馈（颜色、阴影、边框） | 无元素可交互的提示 |
| **平滑过渡** | 使用 `transition-colors duration-200` | 状态瞬时切换或过慢（>500ms） |

#### 亮色/暗色模式对比

| 规则 | 应做 | 勿做 |
|------|----|----- |
| **亮色模式玻璃卡片** | 使用 `bg-white/80` 或更高不透明度 | 使用 `bg-white/10`（过于透明） |
| **亮色文字对比** | 正文用 `#0F172A`（slate-900） | 正文用 `#94A3B8`（slate-400） |
| **亮色弱化文字** | 至少用 `#475569`（slate-600） | 用 gray-400 或更浅 |
| **边框可见性** | 亮色模式用 `border-gray-200` | 用 `border-white/10`（不可见） |

#### 布局与间距

| 规则 | 应做 | 勿做 |
|------|----|----- |
| **浮动导航栏** | 加 `top-4 left-4 right-4` 间距 | 导航栏贴 `top-0 left-0 right-0` |
| **内容内边距** | 为固定导航栏高度预留 | 让内容藏在固定元素后 |
| **一致的最大宽度** | 用相同 `max-w-6xl` 或 `max-w-7xl` | 混用不同容器宽度 |

---

### 交付前检查清单

交付 UI 代码前，验证以下项目：

#### 视觉质量
- [ ] 未使用 emoji 作为图标（改用 SVG）
- [ ] 所有图标来自一致图标集（Heroicons/Lucide）
- [ ] 品牌 logo 正确（已通过 Simple Icons 验证）
- [ ] 悬停状态不导致布局位移
- [ ] 直接使用主题色（bg-primary）而非 var() 包装

#### 交互
- [ ] 所有可点击元素有 `cursor-pointer`
- [ ] 悬停状态提供清晰视觉反馈
- [ ] 过渡平滑（150-300ms）
- [ ] 键盘导航可见焦点状态

#### 亮色/暗色模式
- [ ] 亮色模式文字对比充足（最小 4.5:1）
- [ ] 玻璃/透明元素在亮色模式可见
- [ ] 两种模式边框均可见
- [ ] 交付前测试两种模式

#### 布局
- [ ] 浮动元素与边缘有恰当间距
- [ ] 无内容藏在固定导航栏后
- [ ] 在 375px、768px、1024px、1440px 响应式
- [ ] 移动端无横向滚动

#### 无障碍
- [ ] 所有图片有 alt 文本
- [ ] 表单输入有 label
- [ ] 颜色非唯一指示符
- [ ] 尊重 `prefers-reduced-motion`


<!-- 合并来源 | 源: 优构建应用相关/精美UI指导 -->


## ▸ 来源：优构建应用相关/精美UI指导

Follow these steps to deliver high-quality UI/UX output with minimal back-and-forth.

### 1) Triage
Ask only what you must to avoid wrong work:
- Target platform: web / iOS / Android / desktop
- Stack (if code changes): React/Next/Vue/Svelte, CSS/Tailwind, component library
- Goal and constraints: conversion, speed, brand vibe, accessibility level (WCAG AA?)
- What you have: screenshot, Figma, repo, URL, user journey

If the user says "全部都要" (design + UX + code + design system), treat it as four deliverables and ship in that order.

### 2) Produce Deliverables (pick what fits)
Always be concrete: name components, states, spacing, typography, and interactions.

- **UI concept + layout**: Provide a clear visual direction, grid, typography, color system, key screens/sections.
- **UX flow**: Map the user journey, critical paths, error/empty/loading states, edge cases.
- **Design system**: Tokens (color/typography/spacing/radius/shadow), component rules, accessibility notes.
- **Implementation plan**: Exact file-level edits, component breakdown, and acceptance criteria.

### 3) Use Bundled Assets
This skill bundles data you can cite for inspiration/standards.

- **Design intelligence data**: Read from `skills/ui-ux-pro-max/assets/data/` when you need palettes, patterns, or UI/UX heuristics.
- **Upstream reference**: If you need more phrasing/examples, consult `skills/ui-ux-pro-max/references/upstream-skill-content.md`.

### 4) Optional Script (Design System Generator)
If you need to quickly generate tokens and page-specific overrides, use the bundled script:

```bash
python3 skills/ui-ux-pro-max/scripts/design_system.py --help
```

Prefer running it when the user wants a structured token output (ASCII-friendly).

### Output Standards
- Default to ASCII-only tokens/variables unless the project already uses Unicode.
- Include: spacing scale, type scale, 2-3 font pair options, color tokens, component states.
- Always cover: empty/loading/error, keyboard navigation, focus states, contrast.


<!-- 合并来源 | 源: 优构建应用相关/网页和移动应用的全面设计指南 -->


## ▸ 来源：优构建应用相关/网页和移动应用的全面设计指南

### Prerequisites

Check if Python is installed:

```bash
python3 --version || python --version
```

If Python is not installed, install it based on user's OS:

**macOS:**
```bash
brew install python3
```

**Ubuntu/Debian:**
```bash
sudo apt update && sudo apt install python3
```

**Windows:**
```powershell
winget install Python.Python.3.12
```

---

### How to Use This Skill

When user requests UI/UX work (design, build, create, implement, review, fix, improve), follow this workflow:

#### Step 1: Analyze User Requirements

Extract key information from user request:
- **Product type**: SaaS, e-commerce, portfolio, dashboard, landing page, etc.
- **Style keywords**: minimal, playful, professional, elegant, dark mode, etc.
- **Industry**: healthcare, fintech, gaming, education, etc.
- **Stack**: React, Vue, Next.js, or default to `html-tailwind`

#### Step 2: Generate Design System (REQUIRED)

**Always start with `--design-system`** to get comprehensive recommendations with reasoning:

```bash
python3 skills/ui-ux-pro-max/scripts/search.py "<product_type> <industry> <keywords>" --design-system [-p "Project Name"]
```

This command:
1. Searches 5 domains in parallel (product, style, color, landing, typography)
2. Applies reasoning rules from `ui-reasoning.csv` to select best matches
3. Returns complete design system: pattern, style, colors, typography, effects
4. Includes anti-patterns to avoid

**Example:**
```bash
python3 skills/ui-ux-pro-max/scripts/search.py "beauty spa wellness service" --design-system -p "Serenity Spa"
```

#### Step 2b: Persist Design System (Master + Overrides Pattern)

To save the design system for hierarchical retrieval across sessions, add `--persist`:

```bash
python3 skills/ui-ux-pro-max/scripts/search.py "<query>" --design-system --persist -p "Project Name"
```

This creates:
- `design-system/MASTER.md` — Global Source of Truth with all design rules
- `design-system/pages/` — Folder for page-specific overrides

**With page-specific override:**
```bash
python3 skills/ui-ux-pro-max/scripts/search.py "<query>" --design-system --persist -p "Project Name" --page "dashboard"
```

This also creates:
- `design-system/pages/dashboard.md` — Page-specific deviations from Master

**How hierarchical retrieval works:**
1. When building a specific page (e.g., "Checkout"), first check `design-system/pages/checkout.md`
2. If the page file exists, its rules **override** the Master file
3. If not, use `design-system/MASTER.md` exclusively

#### Step 3: Supplement with Detailed Searches (as needed)

After getting the design system, use domain searches to get additional details:

```bash
python3 skills/ui-ux-pro-max/scripts/search.py "<keyword>" --domain <domain> [-n <max_results>]
```

**When to use detailed searches:**

| Need | Domain | Example |
|------|--------|---------|
| More style options | `style` | `--domain style "glassmorphism dark"` |
| Chart recommendations | `chart` | `--domain chart "real-time dashboard"` |
| UX best practices | `ux` | `--domain ux "animation accessibility"` |
| Alternative fonts | `typography` | `--domain typography "elegant luxury"` |
| Landing structure | `landing` | `--domain landing "hero social-proof"` |

#### Step 4: Stack Guidelines (Default: html-tailwind)

Get implementation-specific best practices. If user doesn't specify a stack, **default to `html-tailwind`**.

```bash
python3 skills/ui-ux-pro-max/scripts/search.py "<keyword>" --stack html-tailwind
```

Available stacks: `html-tailwind`, `react`, `nextjs`, `vue`, `svelte`, `swiftui`, `react-native`, `flutter`, `shadcn`, `jetpack-compose`

---

### Search Reference

#### Available Domains

| Domain | Use For | Example Keywords |
|--------|---------|------------------|
| `product` | Product type recommendations | SaaS, e-commerce, portfolio, healthcare, beauty, service |
| `style` | UI styles, colors, effects | glassmorphism, minimalism, dark mode, brutalism |
| `typography` | Font pairings, Google Fonts | elegant, playful, professional, modern |
| `color` | Color palettes by product type | saas, ecommerce, healthcare, beauty, fintech, service |
| `landing` | Page structure, CTA strategies | hero, hero-centric, testimonial, pricing, social-proof |
| `chart` | Chart types, library recommendations | trend, comparison, timeline, funnel, pie |
| `ux` | Best practices, anti-patterns | animation, accessibility, z-index, loading |
| `react` | React/Next.js performance | waterfall, bundle, suspense, memo, rerender, cache |
| `web` | Web interface guidelines | aria, focus, keyboard, semantic, virtualize |
| `prompt` | AI prompts, CSS keywords | (style name) |

#### Available Stacks

| Stack | Focus |
|-------|-------|
| `html-tailwind` | Tailwind utilities, responsive, a11y (DEFAULT) |
| `react` | State, hooks, performance, patterns |
| `nextjs` | SSR, routing, images, API routes |
| `vue` | Composition API, Pinia, Vue Router |
| `svelte` | Runes, stores, SvelteKit |
| `swiftui` | Views, State, Navigation, Animation |
| `react-native` | Components, Navigation, Lists |
| `flutter` | Widgets, State, Layout, Theming |
| `shadcn` | shadcn/ui components, theming, forms, patterns |
| `jetpack-compose` | Composables, Modifiers, State Hoisting, Recomposition |

---

### Example Workflow

**User request:** "Làm landing page cho dịch vụ chăm sóc da chuyên nghiệp"

#### Step 1: Analyze Requirements
- Product type: Beauty/Spa service
- Style keywords: elegant, professional, soft
- Industry: Beauty/Wellness
- Stack: html-tailwind (default)

#### Step 2: Generate Design System (REQUIRED)

```bash
python3 skills/ui-ux-pro-max/scripts/search.py "beauty spa wellness service elegant" --design-system -p "Serenity Spa"
```

**Output:** Complete design system with pattern, style, colors, typography, effects, and anti-patterns.

#### Step 3: Supplement with Detailed Searches (as needed)

```bash
## Get UX guidelines for animation and accessibility
python3 skills/ui-ux-pro-max/scripts/search.py "animation accessibility" --domain ux

## Get alternative typography options if needed
python3 skills/ui-ux-pro-max/scripts/search.py "elegant luxury serif" --domain typography
```

#### Step 4: Stack Guidelines

```bash
python3 skills/ui-ux-pro-max/scripts/search.py "layout responsive form" --stack html-tailwind
```

**Then:** Synthesize design system + detailed searches and implement the design.

---

### Output Formats

The `--design-system` flag supports two output formats:

```bash
## ASCII box (default) - best for terminal display
python3 skills/ui-ux-pro-max/scripts/search.py "fintech crypto" --design-system

## Markdown - best for documentation
python3 skills/ui-ux-pro-max/scripts/search.py "fintech crypto" --design-system -f markdown
```

---

### Tips for Better Results

1. **Be specific with keywords** - "healthcare SaaS dashboard" > "app"
2. **Search multiple times** - Different keywords reveal different insights
3. **Combine domains** - Style + Typography + Color = Complete design system
4. **Always check UX** - Search "animation", "z-index", "accessibility" for common issues
5. **Use stack flag** - Get implementation-specific best practices
6. **Iterate** - If first search doesn't match, try different keywords

---

### Common Rules for Professional UI

These are frequently overlooked issues that make UI look unprofessional:

#### Icons & Visual Elements

| Rule | Do | Don't |
|------|----|----- |
| **No emoji icons** | Use SVG icons (Heroicons, Lucide, Simple Icons) | Use emojis like 🎨 🚀 ⚙️ as UI icons |
| **Stable hover states** | Use color/opacity transitions on hover | Use scale transforms that shift layout |
| **Correct brand logos** | Research official SVG from Simple Icons | Guess or use incorrect logo paths |
| **Consistent icon sizing** | Use fixed viewBox (24x24) with w-6 h-6 | Mix different icon sizes randomly |

#### Interaction & Cursor

| Rule | Do | Don't |
|------|----|----- |
| **Cursor pointer** | Add `cursor-pointer` to all clickable/hoverable cards | Leave default cursor on interactive elements |
| **Hover feedback** | Provide visual feedback (color, shadow, border) | No indication element is interactive |
| **Smooth transitions** | Use `transition-colors duration-200` | Instant state changes or too slow (>500ms) |

#### Light/Dark Mode Contrast

| Rule | Do | Don't |
|------|----|----- |
| **Glass card light mode** | Use `bg-white/80` or higher opacity | Use `bg-white/10` (too transparent) |
| **Text contrast light** | Use `#0F172A` (slate-900) for text | Use `#94A3B8` (slate-400) for body text |
| **Muted text light** | Use `#475569` (slate-600) minimum | Use gray-400 or lighter |
| **Border visibility** | Use `border-gray-200` in light mode | Use `border-white/10` (invisible) |

#### Layout & Spacing

| Rule | Do | Don't |
|------|----|----- |
| **Floating navbar** | Add `top-4 left-4 right-4` spacing | Stick navbar to `top-0 left-0 right-0` |
| **Content padding** | Account for fixed navbar height | Let content hide behind fixed elements |
| **Consistent max-width** | Use same `max-w-6xl` or `max-w-7xl` | Mix different container widths |

---

### Pre-Delivery Checklist

Before delivering UI code, verify these items:

#### Visual Quality
- [ ] No emojis used as icons (use SVG instead)
- [ ] All icons from consistent icon set (Heroicons/Lucide)
- [ ] Brand logos are correct (verified from Simple Icons)
- [ ] Hover states don't cause layout shift
- [ ] Use theme colors directly (bg-primary) not var() wrapper

#### Interaction
- [ ] All clickable elements have `cursor-pointer`
- [ ] Hover states provide clear visual feedback
- [ ] Transitions are smooth (150-300ms)
- [ ] Focus states visible for keyboard navigation

#### Light/Dark Mode
- [ ] Light mode text has sufficient contrast (4.5:1 minimum)
- [ ] Glass/transparent elements visible in light mode
- [ ] Borders visible in both modes
- [ ] Test both modes before delivery

#### Layout
- [ ] Floating elements have proper spacing from edges
- [ ] No content hidden behind fixed navbars
- [ ] Responsive at 375px, 768px, 1024px, 1440px
- [ ] No horizontal scroll on mobile

#### Accessibility
- [ ] All images have alt text
- [ ] Form inputs have labels
- [ ] Color is not the only indicator
- [ ] `prefers-reduced-motion` respected
