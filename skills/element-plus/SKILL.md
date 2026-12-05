---
name: "element-plus"
description: "Use when working with Element Plus in the FastapiAdmin web app: choosing components, writing Fa wrappers, using props/slots/CSS variables, reviewing dialogs/tables/forms, or checking for string icons, lower-case tags, page-level :deep/!important, and other non-standard component usage."
---

# Element Plus 使用与封装技能

适用：`frontend/web` 的 Vue 3 + Element Plus 2.14+ 页面、公共组件、全局主题。

完整项目规范：

- `../fastapiadmin-dev/references/ELEMENT-PLUS-SPEC.md`
- `../fastapiadmin-dev/references/ELEMENT-PLUS-AUDIT.md`
- `../fastapiadmin-dev/references/COMPONENT-CHECK-RULE.md`
- `../fastapiadmin-dev/references/COMPONENT-VERIFICATION.md`

## 1. 优先级

```text
组件 prop / slot / event / v-model / CSS 变量
  → 现有 Fa 封装
  → 页面布局 class
  → 组件层 :deep / !important（必须有注释、登记例外）
```

不要为了“统一”先写 CSS；先确认 Element Plus 是否已经有对应能力。

## 2. 必须检查的误用

- `icon="Search"` / `prefix-icon="Search"`：必须是组件绑定或 `#icon` 插槽。
- `<el-button>` / `<el-icon>`：统一 PascalCase。
- `:underline="false"`：使用 `underline="never"`。
- `style="width: 100%"`：使用布局 class 或父容器。
- `div @click` 伪按钮：使用 `ElButton`；整卡点击需 `role/tabindex/keydown`。
- 手写 `popoverVisible`、loading、disabled：优先 `trigger/v-model/loading/disabled`。
- 页面层 `.el-*`、`:deep`、`!important`：禁止，布局用语义 class。

## 3. 常见组件首选

| 场景 | 首选 |
|---|---|
| 弹窗 | `FaDialog`（`size/width/formMode/before-close`） |
| 抽屉 | `FaDrawer`（`size/direction/formMode`） |
| 表格 | `FaTable`（`columns/loading/error/pagination/mobile-cards`） |
| 分页 | `FaPagination` / `ElPagination` 的 `background/layout/page-sizes/pager-count` |
| 搜索 | `FaSearchBar`（三列、固定操作栏、展开第二行） |
| 表单 | `FaForm` / `ElForm` 的 `label-width/label-position/rules` |
| 空态 | `FaEmptyState` / `ElEmpty` 的 `image-size` 和 slot |
| 浮层 | `ElTooltip/ElPopover` 的 `content/placement/trigger/popper-class` |

## 4. 门禁

```bash
cd /Users/tao/workspace/FastapiAdmin

node skills/fastapiadmin-dev/scripts/check-component-usage.mjs
node skills/fastapiadmin-dev/scripts/audit-element-plus.mjs

cd frontend/web
pnpm ts:check
pnpm test
pnpm run lint:style-boundary
pnpm build:prod
```

## 5. 检查点

`EP-COMPONENT-AUDIT-2026-12-05`

快照：

```text
公开组件 111 / 已使用 78 / 未使用 33
待审查 0
组件层 :deep 41 / !important 20
页面层 :deep 0 / !important 0
```

剩余 `:deep` 是 FaTable、FaCutterImg、FaCalendar、FaCron、FaDescriptions、FaMenuTreeTable、FaImportDialog、FaThemeSvg、FaUpload 的明确例外。

规则：不为降低数量改无问题组件；只有具体 bug、新用法、组件升级或明确视觉问题才开启下一项。
