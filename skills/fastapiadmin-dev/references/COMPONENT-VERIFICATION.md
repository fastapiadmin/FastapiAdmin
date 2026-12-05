# Element Plus 组件逐项验收

检查点：`EP-COMPONENT-AUDIT-2026-12-05`

> “代码验收通过”表示已检查使用点、props/slots/events、封装和样式越权；不自动等于逐页浏览器视觉验收。

## 状态定义

| 状态 | 含义 |
|---|---|
| 代码通过 | 使用点已审查，未发现需立即修的问题 |
| 代码通过 + 例外 | 功能正常，但存在组件层第三方/无 API 适配 |
| 待验 | 已登记，尚未逐项审查 |
| 未使用 | 项目无调用点，不进入业务验收 |

## P0 核心组件

| 组件 | 使用点 | 检查结论 | 证据 |
|---|---:|---|---|
| `ElButton` | 258 | 代码通过 + 例外 | 字符串 icon 已清零；伪按钮仅剩拼图遮罩、菜单折叠热区、锁屏整屏点击；按钮 props 使用正常 |
| `ElInput` | 123 | 代码通过 | `:prefix-icon` 均为组件绑定；无静态 width；`autosize/clearable/show-password` 等 props 正常 |
| `ElForm` | 23 | 代码通过 | 统一使用 `label-width/label-position/rules/validate`；无页面级内部覆盖 |
| `ElFormItem` | 84 | 代码通过 | 随 ElForm 使用；表单内容宽度由布局控制 |
| `ElSelect` | 26 | 代码通过 | `options/clearable/filterable/multiple` 正常；无页面级 `.el-select` 覆盖 |
| `ElOption` | 75 | 代码通过 | label/value 绑定正常；随 Select 使用 |
| `ElTable` | 3 | 代码通过 + 例外 | ElTable 只在 FaTable/FaTableSelect/参数页使用；FaTable 的边框/空态/筛选图标为组件例外 |
| `ElTableColumn` | 18 | 代码通过 | 作为 FaTable 子列或普通 ElTable 列使用；宽度/fixed 走 column props |
| `ElDialog` | 3 | 代码通过 | 统一经 FaDialog；页面无 `.el-dialog` 宽度/内边距覆盖 |
| `ElDrawer` | 1 | 代码通过 | 统一经 FaDrawer；`size/direction/destroy-on-close` 正常 |
| `ElPagination` | 3 | 代码通过 | 走 FaPagination 的 `background/layout/page-sizes/pager-count/size`；无 deep |
| `ElPopover` | 8 | 代码通过 | 使用 `trigger="click"` / `v-model:visible`；无手写 outside click |
| `ElTooltip` | 44 | 代码通过 | `content/placement/effect` 正常；未发现页面级覆盖 |
| `ElScrollbar` | 39 | 代码通过 | 仅用于真实滚动容器；分页多余包装已移除；`view-style` 用于卡片网格 |
| `ElCard` | 25 | 代码通过 | FaCardGrid 用 header/body/footer class；无页面级 ElCard 内部覆盖 |
| `ElEmpty` | 1 | 代码通过 | 统一 FaEmptyState；使用 `image-size` 和 slot |
| `ElTag` | 18 | 代码通过 | 使用 `type/effect/size/round`；无自绘状态标签 |
| `ElAlert` | 16 | 代码通过 | 使用 `type/closable/show-icon`；无页面级覆盖 |

## 验收记录模板

每个组件后续按此记录：

```md
### ElXxx

- 官方文档：
- 使用文件：
- 使用次数：
- props / slots / events：
- 发现的问题：
- 处理：改用 props / slot / 封装 / 例外
- 验证：ts:check / test / build / 视觉
- 结论：代码通过 / 例外 / 待验
```

## P1 表单与反馈组件

| 组件 | 使用点 | 检查结论 | 证据 |
|---|---:|---|---|
| `ElInputNumber` | 5 | 代码通过 | `controls-position/min/max/precision/controls` 正常；静态 width 已改布局 class |
| `ElCascader` | 0 | 代码通过 | 仅搜索栏 componentMap 使用，无直接页面覆盖 |
| `ElTimePicker` | 0 | 代码通过 | 仅搜索栏 componentMap 使用 |
| `ElTimeSelect` | 0 | 代码通过 | 仅搜索栏 componentMap 使用 |
| `ElTreeSelect` | 4 | 代码通过 | `filterable/check-strictly/render-after-expand/clearable` 正常 |
| `ElCheckbox` | 37 | 代码通过 | 使用 `model-value/indeterminate/value`；FaCron 的 label+value 为显示/值组合 |
| `ElCheckboxGroup` | 8 | 代码通过 + 例外 | 业务页正常；FaCron 的紧凑内部布局为第三方样式例外 |
| `ElCheckboxButton` | 1 | 代码通过 | 使用 `value`，无内部覆盖 |
| `ElRadio` | 54 | 代码通过 | 使用 `model-value/value/disabled`；无页面级内部覆盖 |
| `ElRadioGroup` | 16 | 代码通过 + 例外 | 业务页正常；FaCron 例外 |
| `ElRadioButton` | 5 | 代码通过 | 使用 `value/disabled` |
| `ElRate` | 0 | 代码通过 | 搜索栏 componentMap 使用 |
| `ElSlider` | 1 | 代码通过 | `min/max/step/show-input` props |
| `ElInputTag` | 0 | 代码通过 | 搜索栏 componentMap 使用 |
| `ElInputOtp` | 1 | 代码通过 | `length/size/inputmode/@finish` 正常 |
| `ElSegmented` | 1 | 代码通过 | `v-model/options/size/aria-label` 正常 |
| `ElSwitch` | 9 | 代码通过 | `model-value/active-value/inactive-value/loading` 等 props |
| `ElDatePicker` | 7 | 代码通过 | `type/format/value-format/min-date` 正常；无内联 width |
| `ElDescriptions` / `ElDescriptionsItem` | 1 / 动态 | 代码通过 + 例外 | 根 class 已去 deep；长文本换行保留 |
| `ElProgress` | 6 | 代码通过 + 例外 | `percentage/status/stroke-width/color`；FaProgressCard 的 track 背景 class 为例外 |
| `ElSkeleton` / `ElSkeletonItem` | 4 / 24 | 代码通过 | `animated/variant` 正常 |
| `ElSteps` / `ElStep` | 1 / 3 | 代码通过 | `active/finish-status/simple/title` |
| `ElTour` / `ElTourStep` | 1 / 3 | 代码通过 | `v-model/mask/target/placement/按钮 props` |
| `ElWatermark` | 1 | 代码通过 | 统一 FaWatermark，props 透传 |
| `ElTimeline` / `ElTimelineItem` | 2 / 2 | 已修复 | `ElTimelineItem icon` 字符串改为 `User/ChatDotRound` 组件绑定；timeline 使用 CSS 变量 |
| `ElAvatar` | 10 | 代码通过 | `size/src/icon` 正常；UserFilled 已绑定组件 |
| `ElBadge` / `ElCarousel` / `ElImage` | 2 / 1 / 2 | 代码通过 | 使用组件 props；无页面级内部覆盖 |
| `ElCollapse` / `ElCollapseItem` | 2 / 7 | 代码通过 | `v-model/accordion/title/name` |

P1 发现并修复：

- `ElTimelineItem :icon` 不能传字符串；已改为 `:icon="... ? User : ChatDotRound"` 并补 import。

## P2 导航、展示与布局组件

| 组件 | 使用点 | 检查结论 | 证据 |
|---|---:|---|---|
| `ElAside/ElContainer/ElMain` | 1 / 1 / 1 | 代码通过 | 权限抽屉布局结构；无内部覆盖 |
| `ElBacktop` | 1 | 代码通过 | 使用 `target/right/bottom`；窄屏 target 置空 |
| `ElCalendar` | 1 | 代码通过 + 例外 | 选中态/header 用 CSS 变量；剩余 header/body/day 为无 API 例外 |
| `ElCarousel/ElCarouselItem` | 1 / 2 | 代码通过 | 首页 Banner 使用；无页面覆盖 |
| `ElConfigProvider` | 1 | 代码通过 | App 根级 `size/locale/z-index/card` 配置，`card` 是官方 prop |
| `ElDivider` | 20 | 代码通过 | `content-position/direction`；教程页 `my-3!` 已改 `.fa-divider-tight` |
| `ElDropdown/ElDropdownMenu/ElDropdownItem` | 18 / 18 / 34 | 代码通过 | menu/item 随 dropdown；AI 模型下拉用 `popper-class` 限定作用域 |
| `ElIcon` | 97 | 代码通过 | 无页面级内部覆盖；尺寸/颜色由父级 class 控制 |
| `ElLink` | 69 | 代码通过 | 使用 `href/type/underline`；文件上传旧小写/布尔已修 |
| `ElMenu/ElMenuItem/ElSubMenu` | 2 / 2 / 2 | 代码通过 + 例外 | 侧栏/水平菜单为布局主题，内部 hover/选中样式保留在布局组件 |
| `ElRow/ElCol` | 30 / 60 | 代码通过 | 页面栅格布局；dashboard 最后一行改 `home-page__last-col` |
| `ElSpace` | 7 | 代码通过 | 使用 `wrap/size` props |
| `ElTabPane` | 20 | 代码通过 + 例外 | tutorial 的 `.el-tab-pane` 根节点布局为例外 |
| `ElTree` | 6 | 代码通过 + 例外 | FaTree 透传；菜单树展开图标为无公开 API 例外 |
| `ElTabs` | 7 | 代码通过 + 例外 | 使用 `v-model/type`；tutorial 的 TabPane 布局例外 |
| `ElText` | 8 | 代码通过 | 使用 `type/size/truncated`；无内部覆盖 |
| `ElUpload` | 3 | 代码通过 + 例外 | 统一经 FaUploadBase/导入弹窗；picture-card/dragger 为内部结构例外 |

P2 发现并修复：

- 教程页 15 处 `ElDivider class="my-3!"` 改为全局 `.fa-divider-tight`，用 `.el-divider.fa-divider-tight` 权重覆盖，不使用 `!important`。

## 覆盖结论

已使用 78 个组件全部进入 P0/P1/P2 验收记录；未使用的 33 个组件没有业务调用点，登记在台账中，不强行引入。

## 未完成

- 逐页视觉验收（按具体页面改动进行，不冒充全覆盖）
