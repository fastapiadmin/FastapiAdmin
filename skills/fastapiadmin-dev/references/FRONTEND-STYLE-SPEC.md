# 前端样式与组件使用规范

适用范围：`frontend/web` 的 Vue 3、Element Plus、SCSS。

目标：样式只有一个来源，页面不靠补丁凑效果，组件能力优先于 CSS 覆盖。

Element Plus 组件级取舍、封装审计与例外清单见 [`ELEMENT-PLUS-SPEC.md`](./ELEMENT-PLUS-SPEC.md)。

## 0. 核心原则：按归属分层

不是“全局优先”，也不是“所有东西都做成组件属性”。先判断问题属于哪一层。

| 问题归属 | 放在哪里 | 典型内容 |
|---|---|---|
| 设计系统 | 全局 token / 全局基础样式 | 颜色、圆角、间距、字号、控件高度 |
| 组件语义 | 组件 props / 组件内部样式 | size、variant、state、density、内部结构 |
| 页面排版 | 页面 scoped style | 栅格、区域间距、响应式排列、页面专属组合 |
| 第三方适配 | 例外补丁，注释说明 | 组件无公开 API 时改内部结构 |

判断树：

```text
这是设计系统语义吗？
  → 是：全局 token / 全局基础样式

这是组件可复用的语义或状态吗？
  → 是：组件 props / 组件变体样式

这是当前页面自己的排版吗？
  → 是：页面 scoped style（合法，不是补丁）

以上都不是，且第三方没有 API？
  → 例外补丁，必须注释原因
```

### 0.1 全局化的准入条件

只有满足以下条件才全局化：

- 跨页面稳定复用
- 有明确语义，不是某个页面的偶然数值
- 需要主题、暗色模式或响应式统一
- 修改它应该同时影响多个页面

不满足这些条件的页面布局，不应该为了“统一”硬抽到全局。

### 0.2 组件属性的边界

组件 prop 适合：

- `size` / `variant` / `state` / `density`
- 可复用的布局模式
- 组件语义的一部分

组件 prop 不适合：

- 某个页面专用的 margin/padding
- 某个页面临时宽度
- 一次性排版位置

把所有页面布局都做成组件 prop，会造成 prop 爆炸，组件也会承担页面职责。

### 0.3 页面局部样式的合法场景

页面 scoped style 可以用于：

- 页面容器布局
- 栅格和区域间距
- 响应式排列
- 页面专属的装饰性组合

页面 scoped style 不应用于：

- 修改 `.el-*` 组件内部结构
- 覆盖组件尺寸、颜色、圆角
- 用 `!important` 强行覆盖

局部样式不是坏东西；重复和越权覆盖才是问题。

### 0.4 例外

只有第三方组件没有公开 API、且无法在组件层封装时，才允许：

- 页面 `:deep(...)`
- `!important`

必须在代码和评审中说明原因，且只作用于具体组件，不扩大到其他页面。

## 1. CSS 层级与职责

### 1.1 CSS 加载顺序

```text
reset
  → design tokens
  → Element Plus 基础主题
  → 全局 Element Plus 覆写
  → Fa 组件默认样式
  → Fa 组件变体 / scoped 样式
  → 页面布局样式
```

加载顺序只说明职责顺序，不代表页面样式可以覆盖组件内部。页面选择器只能作用于页面容器。

### 1.2 各层职责

| 层级 | 位置 | 负责 | 不负责 |
|---|---|---|---|
| Token | `src/styles/core/_tokens.scss` | 主题色、圆角、间距、字号 | 单页特例 |
| 全局基础 | `src/styles/element-plus/` | Element Plus 默认表现 | 业务页面结构 |
| 组件 API | 组件 props | 尺寸、状态、变体、插槽 | 页面排版 |
| 组件层 | `src/components/**` | 组件内部结构和变体 | 页面布局 |
| 页面层 | `src/views/**` | 容器、栅格、区域间距 | 组件内部样式 |
| 例外层 | 页面 `:deep/!important` | 第三方无 API 的适配 | 常规样式 |

### 1.3 常见判断

| 需求 | 正确做法 | 错误做法 |
|---|---|---|
| 弹窗宽一点 | `size` / `width` prop | 页面写 `.el-dialog { width: ... !important }` |
| 空状态小一点 | `size="sm"` | 覆盖 `.el-empty__image` |
| 输入框固定宽度 | 统一 class / token | 每个页面写 `:style="'width: 180px'"` |
| 表格高度 | `height` prop | 页面覆盖 `.el-table` |
| 主题色 | 全局 token | 页面写死 `#3f5ce8` |
| 页面两栏间距 | 页面布局 class/token | 修改卡片内部 padding |
| 页面专属区域布局 | 页面 scoped style | 抽成全局组件或全局选择器 |

## 2. 页面级禁令

`src/views/**` 中禁止：

- `!important`
- `:deep(...)` 直接改 Element Plus 内部结构
- 用 CSS 修改组件的宽、高、内边距、圆角、颜色
- 用内联 `style` 固定组件尺寸
- 为单个页面复制一套弹窗、表格、空状态、分页样式

页面只负责布局组合和业务状态，不负责改组件内部。

## 3. 内联 style

只有以下情况允许：

- 运行时计算的坐标、尺寸、动画进度
- 图表容器高度等必须由数据驱动的值
- 第三方组件要求的动态值

以下写法不允许：

```vue
<ElInput style="width: 180px" />
<ElDialog style="width: 800px" />
```

```css
.el-table {
  height: calc(100vh - 400px) !important;
}
```

应改为：

- 组件 `size` / `width` / `height` prop
- 统一 class
- 全局 token
- 组件封装

## 4. 尺寸标准

### 弹窗

```text
sm   480px
md   640px
lg   720px
xl   900px
```

业务页面优先使用 `size`，不要逐个写 `width`。

### 空状态

```text
sm   44px   侧栏、紧凑卡片
md   60px   默认，表格/卡片列表/普通页面
lg   80px   大空态
```

业务页面不覆盖 `.el-empty__image`，需要尺寸就传 `size`。

### 表格

- 高度使用 `height` / `empty-height` prop
- 空状态使用 `size` prop
- 不在页面写 `.el-table` 内部尺寸

### 表单控件

- 宽度由布局容器决定
- 需要固定宽度时使用统一 class 或全局 token
- 不在每个页面写 `width: 180px`

## 5. 组件层职责

公共组件负责提供可复用能力，而不是让页面覆盖：

- 尺寸：`size` / `width` / `height`
- 密度：`compact` / `density`
- 对齐：`align`
- 状态：`loading` / `empty` / `error`
- 插槽：只暴露必要的 header/footer/actions

新增能力优先加到现有公共组件，不新建页面级私有副本。

## 6. scoped style 规则

组件内部样式允许使用 scoped style。

`src/components/**`、`src/layouts/**` 中确需修改 Element Plus 内部结构时：

- 必须写在组件自己的 scoped style
- 必须加注释说明原因
- 选择器尽量贴近组件根类
- 不允许使用全局 `!important` 扩大影响

`src/views/**` 中的 scoped style 只允许布局组合，不允许组件内部覆写。

## 7. Element Plus 覆写

所有全局 Element Plus 覆写集中在：

```text
src/styles/element-plus/_overrides.scss
```

规则：

- 使用 CSS 变量优先
- 必须覆盖内部结构时才用 `:deep`
- 每段覆写写明目标组件
- 不在业务页面重复全局覆写

## 8. 颜色、圆角、间距

必须使用 token：

```text
--theme-color
--fa-gray-*
--fa-border*
--fa-radius-*
--fa-shadow-*
--fa-space-*
```

禁止在业务页面写：

```css
color: #3f5ce8;
border-radius: 12px;
padding: 16px;
```

确需新增 token，先加到 `src/styles/core/_tokens.scss`，再全项目使用。

## 9. 响应式

- 优先使用现有栅格和断点
- 不在页面写重复媒体查询处理组件尺寸
- 移动端差异由组件自身负责
- 页面只处理模块排列顺序

## 10. 提交前检查

```bash
# 页面层边界：禁止 :deep / !important / 静态固定内联尺寸
pnpm run lint:style-boundary

# 空状态不要绕过组件尺寸
rg 'el-empty__image|fa-empty-size' src/views
```

`src/views` 下不允许新增 `:deep(...)`、`!important` 或静态固定内联宽高；运行时动态尺寸（侧栏宽度、弹层坐标）除外。

组件层/布局层对第三方内部结构的受控 `:deep`/`!important` 不受此脚本拦截，但新增时必须写注释说明原因。

## 11. 例外

以下场景可以例外，但必须在代码注释和评审中说明：

- 第三方组件没有公开 prop
- 组件内部结构必须适配
- 运行时动态尺寸
- 打印、导出、全屏等特殊布局

例外只针对具体组件，不扩大到业务页面。

## 12. 当前基线

```text
页面层 :deep                    0
页面层 !important               0
页面层静态固定内联尺寸          0
```

页面层已清零，并由 `lint:style-boundary` 持续约束。

组件层/布局层仍有少量第三方内部结构适配（裁剪器、富文本编辑器、Element Plus 菜单/标签栏），这些属于受控例外，不纳入页面层检查。
