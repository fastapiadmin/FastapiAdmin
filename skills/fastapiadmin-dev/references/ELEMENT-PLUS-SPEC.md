# Element Plus 组件封装与使用规范

适用范围：`frontend/web` 所有 `El*` 组件、`Fa*` 公共封装、全局 EP 覆写。

官方组件总览：<https://element-plus.org/zh-CN/component/overview>

配套台账：[`ELEMENT-PLUS-AUDIT.md`](./ELEMENT-PLUS-AUDIT.md)（111 个公开组件、使用次数、文件、审查状态）。

可执行检查规则：[`COMPONENT-CHECK-RULE.md`](./COMPONENT-CHECK-RULE.md)（API/属性/门禁/检查点）。

逐项验收记录：[`COMPONENT-VERIFICATION.md`](./COMPONENT-VERIFICATION.md)。

目标：优先使用 Element Plus 公开的 props / events / slots / CSS 变量；封装只补业务语义，不用 CSS 重做组件。

## 1. 优先级

```text
El 组件 props / events / slots
  → 布局 class（宽度交给父容器）
  → 全局主题变量 / ConfigProvider
  → Fa 公共组件封装
  → 组件内 scoped :deep（必须注释）
  → !important（仅第三方无 API 的例外）
```

- 页面层（`src/views/**`）继续执行零 `:deep`、零 `!important`、零静态固定内联尺寸。
- 组件层允许为第三方 DOM 结构做适配，但必须：
  1. 先确认没有公开 prop / slot / CSS 变量可用；
  2. 把选择器限定在组件根类下；
  3. 在样式上方注释原因；
  4. 不把单个组件的补丁提升为全局 `!important`。

## 2. 常用组件选择

| 需求 | 优先用法 | 不应这样做 |
| --- | --- | --- |
| 按钮 | `ElButton` 的 `type/plain/text/link/round/circle/disabled/loading/size` | `div @click`、自己写 hover/圆角 |
| 输入 | `ElInput` 的 `size/clearable/show-word-limit/autosize/input-style/formatter` | `:deep(.el-input__inner)` 改 padding/圆角 |
| 选择 | `ElSelect` 的 `multiple/filterable/clearable/collapse-tags/max-collapse-tags/teleported` | 页面写 `.el-select` 宽度/下拉样式 |
| 开关/单选/复选 | `ElSwitch/ElRadioGroup/ElCheckboxGroup` 的 `size/disabled` | 改变内部尺寸 |
| 表单 | `ElForm/ElFormItem` 的 `label-width/label-position/require-asterisk-position/scroll-to-error/rules` | 页面修 `.el-form-item__label` |
| 表格 | `ElTable` 的 `height/max-height/show-overflow-tooltip/row-class-name/cell-class-name/header-cell-style` | 页面写 `.el-table` 内部尺寸/边框 |
| 分页 | `ElPagination` 的 `layout/page-sizes/background/small/pager-count/hide-on-single-page` | 自己重写页码按钮 hover/边框 |
| 弹窗 | `ElDialog` 的 `width/fullscreen/draggable/destroy-on-close/close-on-click-modal/before-close` | 页面写 `.el-dialog { width: ... !important }` |
| 抽屉 | `ElDrawer` 的 `size/direction/with-header/destroy-on-close` | 页面覆盖 `.el-drawer` |
| 描述列表 | `ElDescriptions` 的 `column/border/size/label-width/direction` | 页面覆盖 label/content 样式 |
| 空状态 | `ElEmpty` 的 `image-size/description` + slot | 覆盖 `.el-empty__image` 尺寸 |
| 标签/状态 | `ElTag` 的 `type/effect/size/round` | 自己画状态颜色 |
| 提示/浮层 | `ElTooltip/ElPopover/ElDropdown` 的 `content/placement/trigger/width/popper-class` | 自建浮层 |
| 滚动条 | `ElScrollbar` 的 `max-height/native/wrap-style/view-style` | 为普通分页/内容额外套滚动容器 |

## 3. 公共组件封装规则

1. **一个封装至少增加一种价值**：领域 schema、统一状态、权限、布局、表单协议、第三方适配。
2. 不新增 1:1 包装；如果只是换 class 或套一层 `div`，直接在页面用 `El*`。
3. 透传优先：
   - `$attrs` / `v-bind` 给内部 `El*`；
   - 必要事件用 `defineEmits` 显式转发；
   - 插槽原样转发，不限制页面组合能力。
4. 不复制 EP 已有能力：分页、空状态、按钮状态、表单校验、弹窗 footer。
5. 不在封装里写死宽度/高度/颜色；需要时暴露 `size/width/height/variant` 或交给父容器。
6. 组件只处理自己的 DOM；不要用全局选择器影响页面其他区域。
7. 新能力优先加到现有 `Fa*` 组件，不建页面级副本。

## 4. 现有组件审计结论

扫描范围：`src/**/*.vue`、`src/**/*.ts`；页面层 `:deep` / `!important` / 静态固定内联尺寸均为 0。

### 已修复

| 文件 | 问题 | 修复 |
| --- | --- | --- |
| `components/others/fa-ai-assistant/index.vue` | `:deep(.el-textarea__inner)` 改输入框 padding/圆角 | 删除覆盖，使用 `ElInput` 的 `autosize/resize`；样式交给主题 |
| `components/tables/fa-pagination/index.vue` | 外层 `ElScrollbar` 无必要，`autoScroll` prop 未使用 | 改为普通布局容器 + `overflow-x`；删除无效 prop |
| `components/display/fa-calendar/index.vue` | `ElDatePicker` 内联 width；嵌套 Dialog 的 `:deep` 作用不到 teleport 内容 | 改 `class="w-full"`；删除死样式；保留的日历适配加注释 |
| `components/banners/fa-card-banner/index.vue` | 用 `div @click` 冒充按钮，默认色值写死 | 改用 `ElButton`；颜色改 EP 语义变量 |

### 保留但需按例外管理

| 文件 | 覆盖量 | 定性 | 处理 |
| --- | --- | --- | --- |
| `components/tables/fa-table/index.vue` | `:deep` 17、`!important` 5、`.el-*` 20 | 复杂表格统一容器，承载骨架/空/错/移动卡片/拖拽/列渲染 | 保留；新增能力优先加 EP table props，不再扩大选择器 |
| `components/media/fa-cutter-img/index.vue` | `:deep` 11、`!important` 9 | `vue-img-cutter` 第三方 DOM 无公开 API | 保留；只允许在本组件内 |
| `components/display/fa-calendar/index.vue` | `:deep` 8 | ElCalendar 无 header/body/单元格高度公开 API | 保留；组件注释说明 |
| `components/display/fa-descriptions/index.vue` | `:deep` 3 | 长 URL/JSON 的单元格换行是业务展示语义 | 保留；注明原因 |
| `components/others/fa-cron/index.vue` | `:deep` 3 | Cron 表达式控件内部结构 | 保留；不外溢 |
| `components/modal/fa-import-dialog/index.vue` | `:deep` 4 | 上传/步骤内部对齐 | 优先评估 `ElUpload` props；保留时加注释 |
| `components/forms/fa-wang-editor/index.vue` | `!important` 6 | 富文本编辑器第三方皮肤 | 保留；不扩散 |
| `components/cards/fa-card-grid/index.vue` | `:deep` 4 | 骨架屏网格与卡片布局 | 能用布局 class 的继续收敛 |

### 待评估（不阻塞本轮）

| 文件 | 问题 | 建议 |
| --- | --- | --- |
| `components/actions/fa-icon-button/index.vue` | 原生 `<button>` 自绘，原先缺少 disabled/loading | 已补 `disabled/loading`、`aria-busy`、禁用态与 spinner；保留尺寸控制 |
| `components/actions/fa-copy-button/index.vue` | `style` prop 是 `Record<string, any>`，可任意覆盖 | 收敛为语义 class/尺寸 prop |
| `components/banners/fa-card-banner/index.vue` | 已改 ElButton，但按钮颜色仍接受任意字符串 | 后续改为 `type/variant` 语义 |
| `components/display/fa-calendar/index.vue` | 组件内置示例事件与 CRUD 弹窗，职责偏重 | 公共组件只保留日历展示；事件示例移到业务页 |
| `components/tables/fa-pagination/index.vue` | 已移除全部 `:deep` 和多余 `ElScrollbar` | 使用 EP 的 `background/layout/pager-count/size`；如后续需要统一边框，进全局 EP 主题而不是组件补丁 |

## 5. 每个组件一个任务

不要凭印象全量重构。按台账一次处理一个组件：

```text
1. 读该组件官方文档（https://element-plus.org/zh-CN/component/<name>.html）
2. 在台账中找到使用文件
3. 检查 props / events / slots 是否已用满
4. 检查是否只靠 CSS 改内部结构
5. 检查封装是否只是 1:1 套壳
6. 选择：改用 props / 收敛封装 / 登记例外 / 无问题通过
7. 改完跑 pnpm ts:check + pnpm test + pnpm lint:style-boundary
8. 在台账更新状态；有复用结论再回写本文件
```

任务记录模板：

```md
### ElXxx

- 官方文档：
- 使用位置：
- 当前写法：
- 可用 props/slots：
- 发现的非标准用法：
- 处理：改用 props / 收敛封装 / 例外保留
- 验证：
```

本轮已处理：

| 组件 | 处理 |
| --- | --- |
| `ElPopover` | `FaTableSelect` / `FaIconSelect` 改用 `v-model:visible` + `trigger="click"`，删除手写 `div @click` |
| `ElButton` | `FaCardBanner` 伪按钮改 `ElButton`；搜索栏展开改 `ElButton link`；混合菜单箭头改 `ElButton text` |
| `FaIconButton` | 补 `disabled/loading/aria-busy` 和 spinner；保留图标按钮尺寸 |
| `FaImageCard` | 点击卡片补 `role=button`、`tabindex=0`、Enter/Space 与 focus-visible |
| `FaSearchBar` | 审计字段换行/排序去掉 `:deep`，直接使用 scoped 组件 class |
| `ElInput` | AI 助手删除 `:deep(.el-textarea__inner)`；使用 `autosize/resize` |
| `ElPagination` | 去掉无必要 `ElScrollbar`、未使用 `autoScroll` 和全部 `:deep`，回归 EP 的 `background/layout` |
| `ElDatePicker` | 日历内联 width 改布局 class |
| `ElEmpty` | 统一 `FaEmptyState`，使用 `image-size` 与 slot |
| `ElTable` | 保留复杂容器例外；新增能力先走 table props |

## 6. 当前任务队列

按使用频次、跨页面影响和样式风险排序；一次只处理一个组件，处理完更新台账。

### P0：高频、影响所有页面

1. `ElButton`：清理剩余 `div @click` / 原生 button 伪按钮，确认 loading/disabled 语义。
2. `ElInput` / `ElSelect` / `ElForm` / `ElFormItem`：确认尺寸、清空、校验全部走 props。
3. `ElDialog` / `ElDrawer`：统一走 `FaDialog` / `FaDrawer`，页面不覆盖宽度/内边距。
4. `ElTable` / `ElTableColumn`：继续使用 `FaTable` 契约，不新增页面级 `.el-table`。
5. `ElPagination`：已移除 `FaPagination` 内部 `:deep`；后续如需统一边框，进全局 EP 主题。
6. `ElPopover` / `ElTooltip`：统一 `trigger`/`placement`/`popper-class`，不手写 visible 触发器。
7. `ElScrollbar`：只为真实滚动容器使用，不为分页/普通内容额外套壳。

### P1：中频、局部影响

`ElDropdown`、`ElTabs`、`ElSteps`、`ElUpload`、`ElTree`、`ElDatePicker`、`ElCheckbox`、`ElRadio`、`ElTag`、`ElCard`、`ElEmpty`。

本轮 P1 结果：

- `ElDropdown`：AI 模型下拉改用 `popper-class="ai-chat-model-dropdown"`，删除全局 `.el-dropdown-menu` 污染。
- `ElTabs`：tutorial 的 `.el-tab-pane` 仅做 TabPane 根节点布局，已注明例外。
- `ElSteps`：仅使用 `active/finish-status/simple`，无覆盖。
- `ElUpload`：上传结构由 `FaUploadBase` / 导入弹窗承担；`FaUpload` 的 picture-card 适配保留为第三方例外。
- `ElTree`：`FaTree` 透传；菜单树 expand-icon 适配保留为组件例外。
- `ElDatePicker`：统一经 `FaDatePicker` / 搜索栏，使用 `type/format/value-format`。
- `ElCheckbox` / `ElRadio` / `ElTag` / `ElCard` / `ElEmpty`：未发现新的页面级内部覆盖；保留组件层布局例外。

### P1 表单控件结果

- `ElInputNumber`：移除任务节点/流程配置里的静态 `style="width: 100%"`，改用布局 class；`controls-position/step/min/max` 走 props。
- `ElCascader` / `ElTimePicker` / `ElTimeSelect`：只在搜索栏 componentMap 中使用，无页面级内部覆盖。
- `ElTreeSelect`：使用 `filterable/render-after-expand/check-strictly` 等 props。
- `ElCheckboxGroup` / `ElRadioGroup`：业务页无内部覆盖；`FaCron` 的紧凑布局为组件例外。
- `ElLink`：使用 `href/type/underline` props。
- `ElInputTag` / `ElInputOtp` / `ElRate` / `ElSlider` / `ElSegmented`：无页面级内部覆盖。

### P2：低风险或未使用

`ElCalendar`、`ElDescriptions`、`ElCron` 相关组件按例外管理；33 个未使用组件只登记，不为了“用上”而引入。

## 7. Prop 类型检查（高频误用）

这类问题静态样式扫描发现不了，必须单独查：

```bash
cd frontend/web

# ElButton/ElInput/ElAvatar 等组件不能把图标名写成字符串
grep -RIn '<El[A-Za-z]*[^>]*\bicon="[^"]*"' src/views src/components src/layouts
grep -RIn '\(prefix-icon\|suffix-icon\)="[^"]*"' src/views src/components src/layouts

# 不写小写 Element Plus 标签，统一 PascalCase
grep -RIn '<el-[a-z]' src/views src/components src/layouts

# ElLink 使用 underline 枚举，不写 :underline="false"
grep -RIn 'underline="false"\|:underline="false"' src/views src/components src/layouts
```

规则：

- `icon` / `prefix-icon` / `suffix-icon` 需要组件引用（`:icon="Search"`），不能写 `icon="Search"`。
- 单文件组件统一 `<ElButton>`、`<ElIcon>`，不混用 `<el-button>`。
- `ElLink` 下划线使用 `underline="never" | "hover" | "always"`，不写旧布尔值。
- 字符串图标应改为 `#icon` 插槽或显式绑定图标组件。

本轮修复：

- `FaTableSelect`：`icon="search"` / `icon="refresh"` 改为 `#icon` + `FaSvgIcon`。
- 用户详情：`ElAvatar icon="UserFilled"` 改为 `:icon="UserFilled"`。
- fachat 搜索：`prefix-icon="Search"` 改为 `:prefix-icon="Search"` 并补 import。
- `FaFileUpload`：小写 `<el-link>/<el-icon>/<el-button>` 统一 PascalCase，`:underline="false"` 改 `underline="never"`。

## 8. 命令式服务

`ElMessage` / `ElMessageBox` / `ElNotification` / `ElLoading` 不在 `GlobalComponents` 里，单独按 API 审计：

- 统一从 `element-plus` 导入，不手写 toast/modal 容器。
- `ElMessageBox.confirm` 用于危险操作确认；表单型确认传 `inputValidator`。
- `ElNotification` 只用于跨页面/全局通知，不替代局部 `ElAlert`。
- `v-loading` / `ElLoading.service` 只用于异步区域，必须有结束路径，不在页面自绘 loading 遮罩。
- 服务调用不接收任意 `style`/`class` 覆盖，需要主题时走全局配置。

## 8. P2 收口

- `FaCardGrid`：ElCard 使用 `header-class/body-class/footer-class` 注入 `fa-card__*`，头部/内容/底部样式迁到全局卡壳；删除 3 处 `:deep`。
- `FaTimelineListCard`：使用 Element Plus timeline 的 `--el-timeline-node-color` 变量，删除 2 处 `:deep`。
- `FaCardGrid`：ElScrollbar 使用 `view-style` 控制滚动内容布局，删除 scrollbar view 的 `:deep`。
- `FaWorkbench`：新增 `hideSide` prop，`FaSidebarTablePage` 通过 prop 控制移动端隐藏侧栏，删除跨组件 `:deep`；卡片表面改由全局 `.fa-workbench__main--card-surface` 控制。
- `FaMenuRight`：禁用图标颜色改由父级继承，删除 `.fa-svg-icon` 的 `:deep`。
- `FaTableSelect`：单选模式的表头改为 `ElTableColumn` 的 `header` 插槽渲染空表头，删除隐藏 `.el-checkbox` 的 `:deep`。
- `FaIconButton`：hover 只设置按钮 `color`，由 FaSvgIcon 的 `currentColor` 继承，删除对图标内部的选择器。
- `FaCalendar`：选中态和 header 下边框改用 `--el-calendar-selected-bg-color` / `--el-calendar-header-border-bottom` 变量，减少 1 处 `:deep`。
- `FaTable`：合并最后一行/伪元素重复 `:deep` 选择器，行为不变，减少 4 处条目。
- `FaDescriptions`：根 class `.fa-descriptions` 直接使用 scoped 样式，删除根节点 `:deep`。
- `FaAiAssistant`：popper 的 padding/圆角由 `popper-style` 内联控制，删除重复的 `!important`。
- `FaImportDialog`：删除 upload 宽度、form content、upload tip 覆盖（改布局 class），仅保留拖拽区 padding 1 处 `:deep`。
- `FaMenuTreeTable`：展开图标尺寸/叶子颜色保留 `:deep`，属于 ElTree 内部结构适配。
- `FaTable` / `FaCutterImg` / `FaCalendar`：继续作为复杂例外，不再扩大选择器。

## 9. 审计命令

```bash
# 生成组件台账（在仓库根目录）
node skills/fastapiadmin-dev/scripts/audit-element-plus.mjs

cd frontend/web
pnpm run lint:style-boundary
grep -RIn ':deep(' src/components | sort
grep -RIn '!important' src/components | sort
grep -RIn '^\s*\.el-\|&\.el-\|:deep(\.el-' src/components | sort
```

评审时按以下顺序判断：

1. 页面是否直接改 `.el-*`？
2. 是否能换成 EP prop 或 slot？
3. 封装是否只是 1:1 套壳？
4. `:deep` 是否有注释、是否限定根类？
5. `!important` 是否只用于第三方无 API 的适配？

## 10. 结论

- 页面层目前是干净的：`src/views` 无 `:deep`、无 `!important`、无静态固定尺寸。
- 组件层当前约为：`:deep 41`、`!important 20`、`.el-* 选择器 38`；覆盖集中在表格、日历、裁剪器三个复杂适配点，属于可解释例外，不应继续扩散。
- 本轮已去掉分页、AI 输入框、日历的无效/可替代覆盖；分页回归 `ElPagination` 的 `background/layout/size`。
- 新代码必须先查 Element Plus 文档，再查现有 `Fa*` 封装；能用 props 的不写 CSS，能用全局主题的不写组件补丁。
- 组件按 `ELEMENT-PLUS-AUDIT.md` 的台账逐项推进；本轮已不再有“待审查”项，剩余为明确例外或未使用组件。
- 当前台账：68 个扫描通过、3 个已修复/部分修复、7 个明确例外、33 个未使用。
- 例外集中在布局菜单（ElMenu/ElMenuItem/ElSubMenu）、复杂表格/日历/描述列表和 docs TabPane；这些是布局主题/无公开 API 的适配，不再扩散。
- `src/views` 与 `src/components` 的静态 `style="width: 100%"` 已清零；dashboard 最后一行也改为语义 class，不再用 `.el-row/.el-col` 结构选择器。
- 页面层剩余 `.el-*` 选择器仅 tutorial TabPane 和 AI popper 的自定义作用域，均为例外。
