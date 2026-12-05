# Element Plus 组件审计台账

> 由 `skills/fastapiadmin-dev/scripts/audit-element-plus.mjs` 生成；组件清单来自 Element Plus `GlobalComponents`。每次优化一个组件，就在 `ELEMENT-PLUS-SPEC.md` 的“组件任务模板”下记录结论，并更新本文件。

公开组件 111；已使用 78；未使用 33。

## 使用中组件

| 组件 | 模板 | 代码引用 | 涉及文件 | 审查状态 |
| --- | ---: | ---: | --- | --- |
| ElAlert | 16 | 16 | src/components/others/fa-ai-assistant/index.vue<br>src/views/assistant/components/AssistantLoginPanel.vue<br>src/views/module_generator/gencode/components/FaGenBasicStep.vue<br>… | 扫描通过：使用 type/closable/show-icon props |
| ElAside | 1 | 2 | src/views/module_system/role/components/FaPermissonDrawer.vue | 扫描通过：布局容器，使用 ElContainer/ElAside/ElMain 结构 |
| ElAvatar | 10 | 16 | src/views/dashboard/home/modules/banner.vue<br>src/views/dashboard/home/modules/new-user.vue<br>src/views/fastlink/fachat/index.vue<br>… | 扫描通过：使用 size/src props；UserFilled 已改为组件绑定 |
| ElBacktop | 1 | 2 | src/layouts/fa-page-content/index.vue | 扫描通过：使用 target/visibility-height props |
| ElBadge | 2 | 4 | src/layouts/fa-header-bar/index.vue<br>src/views/fastlink/fachat/index.vue | 扫描通过：使用 value/is-dot 等 props |
| ElButton | 259 | 510 | src/components/actions/fa-copy-button/index.vue<br>src/components/banners/fa-card-banner/index.vue<br>src/components/display/fa-calendar/index.vue<br>… | 部分修复：伪按钮改 ElButton；字符串 icon 改 #icon 插槽；其余原生按钮继续登记 |
| ElCalendar | 1 | 3 | src/components/display/fa-calendar/index.vue | 例外：ElCalendar 无 header/body/单元格高度公开 API；保留 scoped 适配 |
| ElCard | 25 | 55 | src/components/cards/fa-card-grid/index.vue<br>src/components/tables/fa-table-page/index.vue<br>src/views/assistant/components/AssistantLoginPanel.vue<br>… | 扫描通过：FaCardGrid 改用 header/body/footer class |
| ElCarousel | 1 | 3 | src/components/display/fa-carousel/index.vue | 扫描通过：使用 autoplay/height 等 props |
| ElCarouselItem | 2 | 4 | src/views/dashboard/home/modules/banner.vue | 扫描通过：随 ElCarousel 使用 |
| ElCascader | 0 | 4 | src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue | 扫描通过：搜索栏 componentMap 使用，无页面级覆盖 |
| ElCheckbox | 37 | 51 | src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>src/components/modal/fa-export-dialog/index.vue<br>… | 扫描通过：使用 v-model/indeterminate/disabled props |
| ElCheckboxButton | 1 | 2 | src/views/module_generator/gencode/components/FaGenPreviewStep.vue | 扫描通过：使用 ElCheckboxGroup + value props |
| ElCheckboxGroup | 8 | 20 | src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>src/components/modal/fa-export-dialog/index.vue<br>… | 扫描通过：业务页无内部覆盖；FaCron 为组件例外 |
| ElCol | 59 | 122 | src/components/cards/fa-card-grid/index.vue<br>src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>… | 扫描通过：页面栅格布局；dashboard 最后一行已改用 home-page__last-col class |
| ElCollapse | 2 | 4 | src/views/fastlink/tutorial/index.vue<br>src/views/module_generator/gencode/components/FaGencodeHelpPanel.vue | 扫描通过：使用 v-model/accordion；展开样式在全局主题 |
| ElCollapseItem | 7 | 14 | src/views/fastlink/tutorial/index.vue<br>src/views/module_generator/gencode/components/FaGencodeHelpPanel.vue | 扫描通过：随 ElCollapse 使用 title/name props |
| ElConfigProvider | 1 | 2 | src/App.vue | 扫描通过：App 根级 locale/size 配置 |
| ElContainer | 1 | 2 | src/views/module_system/role/components/FaPermissonDrawer.vue | 扫描通过：权限抽屉布局使用 Container/Aside/Main |
| ElDatePicker | 7 | 8 | src/components/display/fa-calendar/index.vue<br>src/components/forms/fa-search-bar/FaDatePicker.vue<br>src/components/tables/fa-table-select/index.vue<br>… | 扫描通过：统一经 FaDatePicker/搜索栏，使用 type/format/value-format |
| ElDescriptions | 0 | 2 | src/components/display/fa-descriptions/index.vue | 例外：长 URL/JSON 单元格换行；保留并注释 |
| ElDescriptionsItem | 0 | 2 | src/components/display/fa-descriptions/index.vue | 扫描通过：由 FaDescriptions 动态 h() 渲染 |
| ElDialog | 3 | 10 | src/App.vue<br>src/components/modal/fa-dialog/index.vue<br>src/layouts/fa-fast-enter/index.vue<br>… | 扫描通过：统一经 FaDialog 使用，页面无 .el-dialog 覆盖 |
| ElDivider | 20 | 38 | src/components/others/fa-ai-assistant/index.vue<br>src/layouts/fa-fast-enter/index.vue<br>src/views/fastlink/tutorial/index.vue<br>… | 扫描通过：使用 content-position/direction props；docs 页布局 class 为例外 |
| ElDrawer | 1 | 3 | src/App.vue<br>src/components/modal/fa-drawer/index.vue | 扫描通过：统一经 FaDrawer 使用 |
| ElDropdown | 18 | 36 | src/components/actions/fa-size-select/index.vue<br>src/components/forms/fa-button-more/index.vue<br>src/components/tables/fa-table-header/index.vue<br>… | 扫描通过：AI 模型下拉改用 popper-class，删除全局 .el-dropdown-menu |
| ElDropdownItem | 34 | 68 | src/components/actions/fa-size-select/index.vue<br>src/components/forms/fa-button-more/index.vue<br>src/components/tables/fa-table-header/index.vue<br>… | 扫描通过：随 ElDropdown/ElDropdownMenu 使用 |
| ElDropdownMenu | 18 | 36 | src/components/actions/fa-size-select/index.vue<br>src/components/forms/fa-button-more/index.vue<br>src/components/tables/fa-table-header/index.vue<br>… | 扫描通过：AI 模型下拉已限定 popper-class |
| ElEmpty | 1 | 4 | src/components/display/fa-empty-state/index.vue | 扫描通过：统一 FaEmptyState，使用 image-size/slot |
| ElForm | 23 | 53 | src/components/display/fa-calendar/index.vue<br>src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>… | 扫描通过：使用 label-width/rules/validate 等 props |
| ElFormItem | 84 | 170 | src/components/display/fa-calendar/index.vue<br>src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>… | 扫描通过：随 ElForm 使用 |
| ElIcon | 98 | 196 | src/components/actions/fa-copy-button/index.vue<br>src/components/actions/fa-icon-button/index.vue<br>src/components/actions/fa-upload/index.vue<br>… | 扫描通过：图标尺寸/颜色由父级 class 控制 |
| ElImage | 2 | 4 | src/components/actions/fa-upload/index.vue<br>src/components/cards/fa-image-card/index.vue | 扫描通过：使用 fit/preview 等 props |
| ElInput | 123 | 148 | src/components/display/fa-calendar/index.vue<br>src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/FaUserTableSelect.vue<br>… | 扫描通过：未发现页面级 :deep/固定宽度；使用 autosize/clearable 等 props |
| ElInputNumber | 5 | 9 | src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>src/layouts/fa-settings-panel/widgets/FaSettingItem.vue<br>… | 扫描通过：controls-position/step/min/max props；移除静态 width |
| ElInputOtp | 1 | 1 | src/views/module_system/auth/login/components/panels/FaLoginMobilePanel.vue | 扫描通过：无页面级内部覆盖 |
| ElInputTag | 0 | 4 | src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue | 扫描通过：无页面级内部覆盖 |
| ElLink | 70 | 140 | src/components/forms/fa-search-bar/index.vue<br>src/components/modal/fa-import-dialog/index.vue<br>src/views/fastlink/tutorial/index.vue<br>… | 扫描通过：href/type/underline 枚举；移除小写 el-link/旧 underline 布尔值 |
| ElMain | 1 | 2 | src/views/module_system/role/components/FaPermissonDrawer.vue | 扫描通过：权限抽屉布局使用 Container/Aside/Main |
| ElMenu | 2 | 4 | src/layouts/fa-menus/fa-horizontal-menu/index.vue<br>src/layouts/fa-menus/fa-sidebar-menu/index.vue | 例外：侧栏/水平菜单是布局主题，菜单内部样式保留在布局组件 |
| ElMenuItem | 2 | 4 | src/layouts/fa-menus/fa-horizontal-menu/widgets/FaHorizontalSubmenu.vue<br>src/layouts/fa-menus/fa-sidebar-menu/widgets/FaSidebarSubmenu.vue | 例外：随布局菜单使用；选中/hover 由菜单主题控制 |
| ElOption | 75 | 89 | src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>src/components/modal/fa-export-dialog/index.vue<br>… | 扫描通过：随 ElSelect 使用 |
| ElPagination | 3 | 6 | src/components/tables/fa-pagination/index.vue<br>src/components/tables/fa-table/index.vue<br>src/views/module_monitor/online/components/OnlineLoginList.vue<br>… | 已修复：移除多余 ElScrollbar、未使用 autoScroll 和全部 :deep |
| ElPopover | 8 | 17 | src/components/others/fa-ai-assistant/index.vue<br>src/components/others/fa-icon-select/index.vue<br>src/components/tables/fa-table-header/index.vue<br>… | 已修复：改用 trigger="click"，移除手写 visible 触发器 |
| ElProgress | 6 | 8 | src/components/cards/fa-kpi-card/index.vue<br>src/components/cards/fa-progress-card/index.vue<br>src/views/module_monitor/cache/index.vue<br>… | 扫描通过：使用 percentage/status/stroke-width props |
| ElRadio | 54 | 106 | src/components/display/fa-calendar/index.vue<br>src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>… | 扫描通过：使用 v-model/value props |
| ElRadioButton | 5 | 10 | src/views/module_generator/gencode/components/FaGenPreviewStep.vue<br>src/views/module_task/cronjob/node/index.vue | 扫描通过：使用 ElRadioGroup + value props |
| ElRadioGroup | 16 | 37 | src/components/display/fa-calendar/index.vue<br>src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>… | 扫描通过：业务页无内部覆盖；FaCron 为组件例外 |
| ElRate | 0 | 4 | src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue | 扫描通过：搜索栏 componentMap 使用 |
| ElRow | 30 | 63 | src/components/cards/fa-card-grid/index.vue<br>src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>… | 扫描通过：页面栅格布局；dashboard 最后一行已改用 home-page__last-col class |
| ElScrollbar | 39 | 84 | src/components/cards/fa-card-grid/index.vue<br>src/components/cards/fa-timeline-list-card/index.vue<br>src/components/containers/fa-side-panel/index.vue<br>… | 扫描通过：真实滚动容器使用 max-height/view-style；分页多余包装已移除 |
| ElSegmented | 1 | 1 | src/views/module_generator/gencode/components/FaGenColumnsStep.vue | 扫描通过：使用 v-model/options props |
| ElSelect | 26 | 58 | src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>src/components/modal/fa-export-dialog/index.vue<br>… | 扫描通过：使用 options/clearable/filterable 等 props；未发现页面级样式覆盖 |
| ElSkeleton | 4 | 10 | src/components/cards/fa-card-grid/index.vue<br>src/components/display/fa-skeleton/index.vue<br>src/components/skeleton/fa-dashboard-skeleton/index.vue<br>… | 扫描通过：表格骨架使用 ElSkeletonItem |
| ElSkeletonItem | 24 | 25 | src/components/cards/fa-card-grid/index.vue<br>src/components/skeleton/fa-dashboard-skeleton/index.vue<br>src/components/tables/fa-table/index.vue | 扫描通过：表格骨架使用 variant/rect |
| ElSlider | 1 | 5 | src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>src/views/module_task/ai/chat/components/FaAiModelConfigPanel.vue | 扫描通过：搜索栏 componentMap 使用 |
| ElSpace | 7 | 14 | src/components/tables/fa-table-header-left/index.vue<br>src/views/fastlink/tutorial/index.vue<br>src/views/module_generator/gencode/components/FaGenColumnsStep.vue<br>… | 扫描通过：使用 wrap/size props |
| ElStep | 3 | 3 | src/views/module_generator/gencode/components/FaGenCodeDrawer.vue | 扫描通过：使用 active/finish-status/simple |
| ElSteps | 1 | 2 | src/views/module_generator/gencode/components/FaGenCodeDrawer.vue | 扫描通过：仅使用 active/finish-status/simple props |
| ElSubMenu | 2 | 4 | src/layouts/fa-menus/fa-horizontal-menu/widgets/FaHorizontalSubmenu.vue<br>src/layouts/fa-menus/fa-sidebar-menu/widgets/FaSidebarSubmenu.vue | 例外：随布局菜单使用；层级/箭头由菜单主题控制 |
| ElSwitch | 9 | 15 | src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>src/layouts/fa-settings-panel/widgets/FaSettingItem.vue<br>… | 扫描通过：使用 v-model/active-text/inactive-text props |
| ElTable | 3 | 13 | src/components/tables/fa-table/index.vue<br>src/components/tables/fa-table-select/index.vue<br>src/views/module_system/params/components/AccessListEditor.vue | 例外：复杂表格容器，保留统一 :deep；不再扩大 |
| ElTableColumn | 18 | 35 | src/components/forms/fa-excel-export/index.vue<br>src/components/forms/fa-excel-import/index.vue<br>src/components/tables/fa-table/index.vue<br>… | 扫描通过：作为 FaTable/ElTable 子列使用；列宽等走 column props |
| ElTabPane | 20 | 41 | src/components/others/fa-cron/index.vue<br>src/components/others/fa-icon-select/index.vue<br>src/views/fastlink/tutorial/index.vue<br>… | 例外：tutorial 仅做 TabPane 根节点布局，已注明 |
| ElTabs | 7 | 15 | src/components/others/fa-cron/index.vue<br>src/components/others/fa-icon-select/index.vue<br>src/views/fastlink/tutorial/index.vue<br>… | 扫描通过：tutorial 的 .el-tab-pane 仅做布局并注明例外 |
| ElTag | 18 | 43 | src/components/display/fa-descriptions/index.vue<br>src/components/display/fa-status-tag/index.vue<br>src/components/forms/fa-search-bar/FaUserTableSelect.vue<br>… | 扫描通过：使用 type/effect/size props |
| ElText | 8 | 16 | src/components/modal/fa-import-dialog/index.vue<br>src/views/fastlink/tutorial/index.vue<br>src/views/module_system/menu/index.vue | 扫描通过：使用 type/size/truncated props |
| ElTimeline | 2 | 4 | src/components/cards/fa-timeline-list-card/index.vue<br>src/views/module_task/ai/memory/index.vue | 已修复：icon 改组件绑定；使用 color 与 --el-timeline-node-color |
| ElTimelineItem | 2 | 4 | src/components/cards/fa-timeline-list-card/index.vue<br>src/views/module_task/ai/memory/index.vue | 已修复：icon 改组件绑定；使用 color 与 --el-timeline-node-color |
| ElTimePicker | 0 | 4 | src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue | 扫描通过：搜索栏 componentMap 使用，无页面级覆盖 |
| ElTimeSelect | 0 | 4 | src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue | 扫描通过：搜索栏 componentMap 使用，无页面级覆盖 |
| ElTooltip | 44 | 91 | src/components/actions/fa-size-select/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>src/components/modal/fa-dialog/index.vue<br>… | 扫描通过：使用 content/placement/effect props |
| ElTour | 1 | 2 | src/components/navigation/fa-guide/index.vue | 扫描通过：使用 v-model/steps 插槽 |
| ElTourStep | 3 | 3 | src/components/navigation/fa-guide/index.vue | 扫描通过：随 ElTour 使用 |
| ElTree | 2 | 7 | src/components/navigation/fa-menu-tree-table/index.vue<br>src/components/others/fa-tree/index.vue<br>src/views/fastlink/tutorial/index.vue | 扫描通过：FaTree 透传；菜单树 expand-icon 为组件例外 |
| ElTreeSelect | 4 | 9 | src/components/forms/fa-form/index.vue<br>src/components/forms/fa-search-bar/index.vue<br>src/components/tables/fa-table-select/index.vue<br>… | 扫描通过：filterable/render-after-expand/check-strictly props |
| ElUpload | 3 | 12 | src/components/forms/fa-excel-import/index.vue<br>src/components/forms/fa-upload-base/index.vue<br>src/components/modal/fa-import-dialog/index.vue<br>… | 扫描通过：导入弹窗仅保留 dragger padding 例外 |
| ElWatermark | 1 | 3 | src/components/others/fa-watermark/index.vue<br>src/layouts/index.vue | 扫描通过：统一 FaWatermark 使用 |

## 未使用组件

ElAffix、ElAnchor、ElAnchorLink、ElAutocomplete、ElAutoResizer、ElAvatarGroup、ElBreadcrumb、ElBreadcrumbItem、ElButtonGroup、ElCascaderPanel、ElCheckTag、ElCollapseTransition、ElColorPicker、ElColorPickerPanel、ElCountdown、ElDatePickerPanel、ElFooter、ElHeader、ElImageViewer、ElMention、ElMenuItemGroup、ElOptionGroup、ElPageHeader、ElPopconfirm、ElPopper、ElResult、ElSelectV2、ElSplitter、ElSplitterPanel、ElStatistic、ElTableV2、ElTransfer、ElTreeV2

## 任务状态说明

- **扫描通过**：静态扫描未发现页面级 `:deep`/`!important` 或明显内联尺寸；不等于完成视觉验收。
- **已修复 / 部分修复**：本轮已改；未完成部分保留在对应组件任务。
- **例外**：第三方 DOM 或 EP 无公开 API，允许组件层 `:deep`，需注释。
- **待审查**：已登记，下一轮按使用频次和风险处理。
- **未使用**：保留为未来能力，不要求强行使用。
