# 组件使用检查规则（API 优先）

检查点：`EP-COMPONENT-AUDIT-2026-12-05`

目标不是“把 `:deep` 数量刷低”，而是确认组件已有能力是否被正确使用：

```text
组件自带 prop / slot / event / v-model / CSS 变量
  → 现有 Fa 封装能力
  → 页面布局 class
  → 才允许组件层 :deep / !important
```

## 1. 每个组件先问四个问题

1. **有没有公开 prop？**
   如 `size`、`type`、`plain`、`round`、`disabled`、`loading`、`width`、`height`、`background`、`trigger`、`placement`、`destroy-on-close`、`show-overflow-tooltip`。
2. **有没有 slot？**
   如 `#header`、`#footer`、`#icon`、`#empty`、`#default`、`#tip`。
3. **有没有事件 / v-model？**
   如 `@update:model-value`、`@select`、`@change`、`v-model:visible`。
4. **有没有 CSS 变量 / 主题 token？**
   如 `--el-calendar-*`、`--el-table-*`、`--el-menu-*`、`--el-timeline-*`。

四个都没有，才进入封装或例外讨论。

## 2. 红色信号

| 看到 | 正确处理 |
| --- | --- |
| `icon="Search"` / `prefix-icon="Search"` | 绑定组件：`:icon="Search"` / `:prefix-icon="Search"`，或 `#icon` 插槽 |
| `<el-button>` / `<el-icon>` | 统一 PascalCase：`<ElButton>` / `<ElIcon>` |
| `:underline="false"` | `underline="never"` |
| `style="width: 100%"` | 布局 class / 父容器宽度 |
| `div @click` 冒充按钮 | `ElButton`，或至少 `role=button` + 键盘处理 |
| 手写 `popoverVisible` 触发器 | `ElPopover trigger="click"` + `v-model:visible` |
| 手写 loading/disabled 状态 | 组件 `loading` / `disabled` prop |
| 为改 padding/圆角/颜色写 `:deep` | 先找 `size` / CSS 变量 / 主题 token |
| 为弹窗宽度写 `.el-dialog` | `FaDialog` 的 `width` / `size` |
| 为表格高度写 `.el-table` | `FaTable` / `ElTable` 的 `height` |
| 为分页按钮写 `.el-pagination` | `background/layout/size/pager-count` |
| 给分页/普通内容套 `ElScrollbar` | 只有真实滚动容器才用，设 `max-height` |

## 3. 封装判断

新增 `Fa*` 封装必须至少增加一种价值：

- 领域 schema / 表单协议
- 统一状态（loading / empty / error）
- 权限 / 路由 / 业务规则
- 第三方组件的 API 适配
- 多页面一致的布局组合

以下情况不要封装：

- 只是给 `El*` 套一层 `div`
- 只是改 class / 固定宽度
- 只是复制 Element Plus 已有按钮、分页、空态、弹窗能力

## 4. 单组件检查流程

```text
1. 查官方文档和 props/slots
2. 查项目内所有使用点
3. 检查是否存在字符串 icon、错误 v-model、无效 size/type
4. 检查是否用 CSS 重做组件已有能力
5. 检查是否只是 1:1 套壳
6. 选择：props / slot / 现有 Fa 封装 / 组件级例外
7. 更新 ELEMENT-PLUS-AUDIT.md 状态
8. 跑门禁
```

## 4.1 Tailwind `!` 也是 `!important`

`class="w-full!"` 等价于 `!important`，不能因为不是 CSS 文件就放过。

检查：

```bash
cd frontend/web
grep -RIn 'class="[^"]*!' src/views src/components src/layouts
```

判断：

- 设计系统级按钮高度/圆角、第三方编辑器、Cron 紧凑输入框：允许，但必须注释/登记。
- 页面为了局部尺寸、颜色、间距加 `!`：改为组件 prop、语义 class 或页面布局 class。
- 组件内部为了覆盖 Element Plus 默认值加 `!`：先找 CSS 变量或全局主题；找不到才保留例外。

本轮已去掉的安全项：

- `FaTimeline` 的 `pl-0.5!`
- `AccessListEditor` 的 `w-full!`
- 表格尺寸下拉项的间距 `!`
- 教程页 `ElDivider` 的 `my-3!`
- 工单评论框和表格列设置的 `[&_.el-*]` 任意选择器
- 个人中心按钮的 `[&_.el-button]` 任意选择器

仍保留的强制类：登录按钮的全局圆角覆盖、FastEnter 标签、Cron 紧凑输入框、设置面板按钮、水平菜单 `p-0!`、`FaProgressCard` 的轨道色。它们属于设计系统/第三方/无 API 例外。

## 5. 门禁命令

```bash
cd /Users/tao/workspace/FastapiAdmin

# API/属性误用
node skills/fastapiadmin-dev/scripts/check-component-usage.mjs

# 组件台账
node skills/fastapiadmin-dev/scripts/audit-element-plus.mjs

cd frontend/web
pnpm run lint:style-boundary
pnpm exec stylelint "src/**/*.vue"
pnpm ts:check
pnpm test
pnpm build:prod
```

`check-component-usage.mjs` 当前检查：

- EP 组件的 `icon` / `prefix-icon` / `suffix-icon` 字符串值
- 小写 `<el-*>` 标签
- 旧布尔 `underline`
- EP 标签上的静态 `style="width: 100%"`

## 6. 检查点状态

```text
公开组件：111
已使用：78
未使用：33
待审查：0

组件层 :deep：41
组件层 !important：20
页面层 :deep / !important：0 / 0
```

检查点结论：

- 已使用组件全部有台账状态。
- 页面层样式边界为 0。
- 组件字符串 icon / 小写标签 / 旧 underline / 静态 width 为 0。
- 剩余 `:deep` 均为有注释的复杂例外，不继续做无目标的数量优化。

## 7. 冻结规则

到本检查点后：

- 不再为了降低 `:deep` 数量而改无问题的组件。
- 只有出现具体 bug、新增用法、组件升级或明确视觉问题时，才开启下一个组件任务。
- 每次变更仍必须更新台账和本检查点指标。
