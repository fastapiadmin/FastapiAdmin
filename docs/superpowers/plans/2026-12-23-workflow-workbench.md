# 流程编排工作台增强 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在现有 92% 流程编排抽屉内补齐 Vue Flow 的视野、撤销/重做、连线预校验与节点状态可读性，并修正消息中心顶部与公告滚动条之间的多余间距。

**Architecture:** 保留现有 `EditorDrawer.vue` 的业务与数据契约；把连线校验、历史栈、视口判定抽成无业务依赖的纯模块，Editor 只做状态协调；Canvas 接收缩略图、校验回调和提示，Toolbar 只收发 undo/redo/minimap 事件；节点只调整语义 token、可读文案与可访问性。不改后端、不改保存格式、不新增依赖。

**Tech Stack:** Vue 3 `<script setup>`, TypeScript, Vue Flow core / Controls / MiniMap, Vitest, Element Plus, @vueuse/core, SCSS。

**Spec:** [2026-12-23-workflow-workbench-design.md](../specs/2026-12-23-workflow-workbench-design.md)

> 执行记录（2026-12-23）：实现与验证已完成。真实“保存/运行流程”的写入场景未执行（避免产生业务数据）；Ctrl+S 保存、隐藏/显示轮播条后的二次量测、四类非法连线的完整浏览器回归未单独走 UI，其中非法连线规则由单测覆盖，重复连线、合法连线、快捷键、撤销/重做、小地图、自动居中和选中配置已用 Playwright 验证。390 宽度下保留现有布局（节点库占满屏幕、画布需滚动），本次未新增移动端重构。

## Global Constraints

- 仅改 Web 前端；不修改 API / DB / 权限 / 菜单 / 运行与审批流程 / 既有流程保存格式，不新增 npm 依赖。
- 页面不写 `:deep` / `!important` / `.el-*` 选择器；图标统一 `FaSvgIcon`；颜色用 `--fa-*` 或 `--el-color-*` 语义 token。
- 新增用户可见文案同步 `src/locales/langs/zh.json`、`en.json`；统一放到新的顶层 `workflowWorkbench` 命名空间。节点标签/是/否等既有硬编码文案不在本轮全量迁移，只迁移本轮新增或改到的状态/提示。
- 历史快照只包含名称、描述与 `serializeGraph()` 的编辑结构，不包含 `node.data.status / output / error / durationMs` 等运行态；上限 30 步；新编辑截断 redo 分支；加载新流程、新建流程、运行结果应用到画布后重置历史。
- 画布内校验不 toast 刷屏；拖线过程中调用 `isValidConnection`，`onConnect` 只作兜底并共用同一纯函数。
- 新增行为先写失败测试再实现；命令退出码为准。Web 校验：`pnpm ts:check`、`pnpm test`、`pnpm run lint:style-boundary`、相关文件 ESLint/Prettier/stylelint、`node skills/fastapiadmin-dev/scripts/check-component-usage.mjs`、`node skills/fastapiadmin-dev/scripts/audit-element-plus.mjs`、`pnpm build:prod`。

## Review Focus

- Undo 时如果节点配置面板仍打开，选中 id 可能指向不存在节点：还原快照后清空选中/运行态；`dirty` 必须按当前签名重新计算，撤销到“已保存”状态时不误报未保存。
- 撤销/重做不能把旧 `status` 染回节点；自动布局、节点拖拽（连续移动只算一条）与输入框打字不能生成几十条碎片历史；在 input/textarea/select/contenteditable 内 `Ctrl/Cmd+Z` 不拦截。
- 关闭配置栏或缩窄窗口后 focus 计算不能把视口缩放重置；只在选中节点不完整可见时居中，保持当前 zoom。
- 无效连线必须“放手前就不可落下”，原因在画布内提示并可访问；原有规则（自连、重复、条件出口、成环）逐条保持。
- 深色/浅色下状态不只靠颜色可辨；窄屏缩略图默认隐藏、不遮挡 Controls。

---

### Task 1: 修正消息中心顶部多余间距

**Files:** Modify `frontend/web/src/views/module_system/message/index.vue`; Modify `docs/superpowers/specs/2026-12-23-workflow-workbench-design.md` status to 已确认.

**Interfaces:** `.message-center__surface` 保留 `flex:1` / `overflow:hidden` / padding 等布局；只删除默认与 ≤640px 两处 `margin-top`。

- [x] 先在真实浏览器量一次消息中心：`#app-content-header` 下沿 → `.message-center__surface` 上沿的间距，记录多余值（预期比为其它页多出 16px 左右）。
- [x] 删除 `index.vue` 约 415 行 `.message-center__surface { margin-top: var(--fa-space-4); }` 与约 747 行媒体查询中的 `margin-top: var(--fa-space-2)`；其它页/布局不动。
- [x] 复测消息中心桌面/≤640：轮播条在、`surface.marginTop === "0px"`、无横向溢出；轮播条与 surface 间只剩既有布局 padding；顺带确认隐藏/显示轮播条后没有额外空隙。
- [x] 相关 lint 通过；把 spec 状态改为已确认。

### Task 2: 抽取可单测的连线校验

**Files:** Create `frontend/web/src/views/module_task/workflow/orchestration/validation.ts`; Test `frontend/web/src/__tests__/orchestration-validation.spec.ts`.

**Interfaces:**

```ts
import type { Connection } from "@vue-flow/core";
import type { OrchEdge, OrchNode } from "./types";

export type ConnectionIssue = "self" | "condition-handle" | "duplicate" | "cycle";

export function createsCycle(
  source: string,
  target: string,
  edges: ReadonlyArray<Pick<OrchEdge, "source" | "target">>,
): boolean;

export function getConnectionIssue(
  connection: Pick<Connection, "source" | "target" | "sourceHandle">,
  nodes: ReadonlyArray<Pick<OrchNode, "id" | "data">>,
  edges: ReadonlyArray<Pick<OrchEdge, "source" | "target" | "sourceHandle">>,
): ConnectionIssue | null;
```

- [x] 写失败测试：合法普通节点连接 → null；`source === target` → "self"；重复条件用 `(source, target, sourceHandle ?? null)` 判定 → "duplicate"；条件节点 `sourceHandle` 为空或非 "true"/"false" → "condition-handle"；`true`/`false` 出口合法；已有 A→B→C 时新增 C→A → "cycle"；`createsCycle` 迭代实现，空图/无路径/多分支都覆盖。运行 `pnpm exec vitest run src/__tests__/orchestration-validation.spec.ts` 看到导入失败。
- [x] 实现 `validation.ts`：邻接表按现有 `edges` 建图，检查顺序与既有 `onConnect` 规则一致（self → condition-handle → duplicate → cycle），不修改传入数组；空 source/target 返回 null，由调用方判断不可连接。
- [x] 单测通过；不保留旧 `createsCycle` 重复实现（Task 4 删除）。

### Task 3: 历史快照纯模块（30 步）

**Files:** Create `frontend/web/src/views/module_task/workflow/orchestration/history.ts`; Test `frontend/web/src/__tests__/orchestration-history.spec.ts`.

**Interfaces:**

```ts
export const ORCHESTRATION_HISTORY_LIMIT = 30;

export interface HistoryEntry<T> {
  key: string; // 当前快照的签名，用于去重；同一状态拖动/状态变化不产生新条目
  snapshot: T; // 调用方负责在 capture/restore 时深拷贝，模块不解释 T
}

export interface HistoryState<T> {
  entries: HistoryEntry<T>[];
  index: number;
}

export function createHistory<T>(entry: HistoryEntry<T>, limit?: number): HistoryState<T>;
export function pushHistory<T>(state: HistoryState<T>, entry: HistoryEntry<T>, limit?: number): boolean;
export function undoHistory<T>(state: HistoryState<T>): T | null;
export function redoHistory<T>(state: HistoryState<T>): T | null;
```

- [x] 写失败测试：初始化 index=0、不能 undo/redo；同 key push 返回 false 且不增长；undo 返回上一 snapshot 并把 index 左移，且不删除未来条目；在 undo 后 push 新 key 时截掉 redo 分支；累计 >30 条只保留最新 30 条，undo 可回到保留的最早一条；边界 undo/redo 返回 null 不改 index。运行单测先失败。
- [x] 实现 history.ts 纯函数；默认 limit 用 30，`pushHistory` 清理 redo 分支、截断尾部并让 index 指向最后；输入空/limit 非法按最小 1 处理；不持全局状态。
- [x] 单测通过。

### Task 4: EditorDrawer 接历史、快捷键、预校验与拖拽合并

**Files:** Modify `frontend/web/src/views/module_task/workflow/orchestration/EditorDrawer.vue`、`OrchestrationToolbar.vue`、`helpers.ts`；Test extend `orchestration-validation`/新增 `workflow-editor-utils.spec.ts`（若新增纯 helper）。

**Interfaces:**
- 历史快照（local type）：`type EditorSnapshot = { name: string; description: string; graph: OrchestrationGraph }`；`createEditorSnapshot(): HistoryEntry<EditorSnapshot>` 使用 `signature()` + `structuredClone`。
- `canUndo` / `canRedo` 由 history index 计算；`undo` / `redo` 前先把未落盘的 debounce 变更提交，还原时深拷贝并 `normalizeNode`/`normalizeEdge`，`selectedId=''`、清 `runResult/runOpen/runFocus/runError`，`refreshDirty()`。
- 快捷键 helper 可放 `helpers.ts`：`isEditableTarget(target: EventTarget | null): boolean` 识别 `input, textarea, select, [contenteditable]:not([contenteditable='false'])` 及其内部子节点。
- Toolbar 新 props `canUndo`, `canRedo`, `showMinimap`；新 emits `undo: []`, `redo: []`, `toggle-minimap: []`；按钮文字/aria/title 来自 `workflowWorkbench.toolbar.*`。

- [x] 写失败测试：`isEditableTarget` 对 input/textarea/select/嵌套 contenteditable 返回 true，对 button/div 返回 false；如有 viewport helper 对“边缘刚好完整可见/部分越界/缩放后可见”各断言。
- [x] 给 Editor 增加 `history = ref(createHistory(initial))`、响应式 `canUndo/canRedo`（`!loading && !saving && !running` 时可用）、`historyTimer`、`isRestoringHistory`、`isDraggingNode`。watch `[nodes, edges, flowName, flowDescription]` 深监听：原 `refreshDirty()` 保留，同时 250ms debounce 调 `commitHistory()`；同签名由 `pushHistory` 去重。选中/尺寸/运行 status 的变更不会进入快照签名。
- [x] 把加载 `applyDetail`、`newFlow`、`acceptRunResult`（结果写入画布）后的历史重置成当前状态；保存（save）不重置历史；undo 到保存点后 `refreshDirty` 自动恢复为 false。开始运行时禁用/忽略 undo/redo，避免和轮询结果互相覆盖。
- [x] 在 `addPaletteItem` 成功后、删除节点/边后、连线成功后、自动布局后调用 `commitHistory()`（无变化不去重增加）；节点拖拽：Canvas 增发 `node-drag-start` / `node-drag-stop`，start 置 `isDraggingNode=true`（暂停 watcher 提交），stop 置回并在下一 tick 提交一次；连续配置输入由 debounce 合并。
- [x] `undo` / `redo` 接 Toolbar 事件与 window keydown：仅在抽屉可见、且设置弹窗 `settingsVisible===false` 时处理；有修饰键（meta||ctrl，非 alt）、`isEditableTarget(e.target)===false`、`e.isComposing===false`；Z/Shift+Z、Ctrl/Meta+Y、Ctrl/Meta+S（`canSave && !saving` 才处理 save，成功才 preventDefault）；组件卸载移除监听、清 timer。运行中/保存中/加载中/无栈可回时忽略，不阻止默认行为。
- [x] Editor 把 `isValidConnection` 传给 Canvas：调用 `getConnectionIssue(...)` 并记录 `connectionIssueCode`（合法时 null）返回 boolean；`onConnect` 兜底也用它，不再 `ElMessage.warning` 刷提示，只更新画布 hint；`@connect-start` 清旧 hint、`@node-drag-start` 等事件透明转发。新增 `@connect-end` 后保留最近问题提示（短暂）直到用户开始新连线或 pane click 清掉。
- [x] 删除 Editor 内旧 `createsCycle` 与内联校验分支；保留一条成功路径调用 `makeEdge`。运行 `pnpm exec vitest run src/__tests__/orchestration-{validation,history,editor-utils}.spec.ts`、`pnpm ts:check`。

### Task 5: 画布视野、MiniMap、连线提示与可访问 Controls

**Files:** Modify `OrchestrationCanvas.vue`、`EditorDrawer.vue`；maybe `helpers.ts` for `FIT_VIEW_OPTIONS` / `isNodeFullyVisible`; Test `orchestration-viewport.spec.ts`（若抽 helper）.

**Interfaces:**
- Canvas props 增加 `showMinimap: boolean`, `connectionHint: string`, `isValidConnection?: (c: Connection) => boolean`；emits 增加 `connect-start`, `connect-end`, `node-drag-start`, `node-drag-stop`。
- `FIT_VIEW_OPTIONS = { padding: 0.2, minZoom: 0.65, maxZoom: 1 }`（导出以便 Editor 共用）；`isNodeFullyVisible(viewport: {x,y,zoom}, canvas: {width,height}, node: {x,y,width,height}, margin=16): boolean`：`left = node.x*zoom + x` 等四边均在 `[margin, size-margin]`。
- `showMinimap` 在 Editor：桌面初始 true，`useMediaQuery("(min-width: 1025px)")`；窄屏默认 false，媒体变窄时关闭，可由 Toolbar 手动切换；工具栏缩略图按钮带 `aria-pressed`、图标和文案。
- `MiniMap`：`@vue-flow/minimap` + `@vue-flow/minimap/dist/style.css`，`v-if="showMinimap"`，`position="bottom-right"`，`pannable`/`zoomable`（桌面），`aria-label` 用 i18n；颜色函数按 status→success/danger/primary，否则 kind→success/warning/text-3，`mask-color` 与背景用 `var(--fa-*)`/`var(--el-*)`，必要时根内联 style 覆盖默认白底。
- 左侧 Controls 用官方 slot + `ControlButton` 自定义，保留原 zoom in/out/fit/interactive 行为与状态，按钮补 `aria-label`/`title`（i18n）。
- 画布内提示 `<Panel position="top-center">`：`ConnectionIssue` 映射 `workflowWorkbench.connection.<issue>`，`role="status" aria-live="polite"`，图标 `ri:error-warning-line`；无提示时不占位。空状态/顶部节点计数文案用 i18n。

- [x] 先写失败测试（如 viewport helper）：节点在 canvas 四边 padding 内才 true，贴边/左侧越界/放大后越界 false。
- [x] Editor 的 `scheduleFit` 与 `onNodesInitialized` 的 `fitView` 统一用 `FIT_VIEW_OPTIONS`；首次/自动布局后不再把节点缩到看不清。
- [x] Editor `watch(selectedId)`：选中节点或 `focusRunNode` 更新选中后，`nextTick` + 两次 `requestAnimationFrame` 等 Canvas resize；用 `flow.findNode(id)?.computedPosition/dimensions` + `flow.viewportRef` 的 client 尺寸 + `isNodeFullyVisible` 判断，只有不完整可见才 `flow.setCenter(centerX, centerY, { zoom: flow.getViewport().zoom, duration: 180 })`；不清空已有 zoom，不在打开前/关闭后无条件居中；防抖旧回调（用 id 比对）。
- [x] Canvas 加 `<MiniMap v-if="showMinimap">`（保持 `<Controls>`），把 `:is-valid-connection` 绑定和 `connect-start/connect-end/node-drag-start/node-drag-stop` emit 到 VueFlow 事件；保留已有 `@node-click/pane-click/connect/nodes-initialized` 外发。
- [x] 用 Controls 官方 slot + `ControlButton` 补 4 个按钮的 aria-label/title，保留 zoom 边界 disabled 逻辑；不引入 `:deep`。
- [x] 接入 hint Panel 与 i18n；`connectionIssueCode` → 本地化 hint；`connect-start` 清旧提示、pane-click 清。
- [x] `pnpm ts:check` + 相关单测通过；如有 viewport helper 测试通过。

### Task 6: 节点状态与视觉语义化

**Files:** Modify `OrchestrationNode.vue`、`OrchestrationCanvas.vue`、`src/locales/langs/{zh,en}.json`.

**Interfaces:** `workflowWorkbench.node.{fallbackKind,subtitle,startTrigger,end,conditionSubtitle,approvalSubtitle,defaultHandler,defaultLabel,status.{running,success,failed,skipped},footDuration}`；`workflowWorkbench.connection.*`；`workflowWorkbench.canvas.*`；`workflowWorkbench.toolbar.*`；`workflowWorkbench.controls.*`。
- 状态可读：`.onode__status` 从 8px 圆点改为带文字/图标的 pill（运行中 `ri:loader-4-line` spin，成功 `ri:check-line`，失败 `ri:error-warning-line`，跳过 `ri:skip-forward-line`）；文本随 status，附 `aria-label`/`title`；保留运行成功/失败底栏并显示 `耗时 N ms`。
- 颜色：node 内 `#f59e0b` → `--el-color-warning`，`#64748b` → `--fa-text-3`，`#94a3b8` → `--fa-border`，`#f43f5e` → `--el-color-danger`；hover/选中环用 color-mix token（不写死 hex）；分支文字/线端点颜色沿用语义 token。
- handle 用伪元素扩大命中区（约 24px）但不改 Handle 宽高/位置与连线逻辑；添加 `:focus-visible` 可见环和 `:title` 提示。
- 空画布：保留结构，文案走 `workflowWorkbench.canvas.emptyTitle/emptyHint`；顶栏提示 `hintDragNodes`/`hintConnect` i18n。控制按钮可通过键盘可见 focus ring。
- [x] 先加中英文词条（同一层级同 key）；在 zh 与 en 都要可解析（跑 `node -e` JSON.parse 校验）。
- [x] 修改 OrchestrationNode 模板/样式为可读状态与语义 token；确保已有节点宽度 224、文字不溢出，minimap 颜色按状态优先、kind 回退。
- [x] 修改 Canvas 提示与空态 i18n；确认浅色/深色状态 text 对比可读。
- [x] `pnpm exec eslint ...`、`pnpm ts:check` 通过。

### Task 7: 验证、截图与收尾

**Files:** Modify checklists only; report、勿自动 commit。

- [x] 单测：`pnpm exec vitest run src/__tests__/orchestration-validation.spec.ts src/__tests__/orchestration-history.spec.ts`（如有其它新增 helper 一并）；然后 `pnpm test` 全量。
- [x] 静态：`pnpm ts:check`、相关变更文件 ESLint + Prettier check、`pnpm run lint:style-boundary`、stylelint 相关文件、`node skills/fastapiadmin-dev/scripts/check-component-usage.mjs`、`node skills/fastapiadmin-dev/scripts/audit-element-plus.mjs`、`git diff --check`。Exit code 全为 0。
- [x] `pnpm build:prod` 成功。
- [x] Playwright 浏览器回归（隔离 headless + super/123456 或当前可登录账号，不保存数据除非可清理）：
  - 1440 打开流程编辑器：节点标题可读，fitView 不过度缩小；截图保存 `/tmp/fa-ui-audit/flow-editor-after-1440.png`。
  - 点击条件节点展开配置：选中节点完整可见、zoom 不被重置；关闭配置无异常缩放。量 node bounding box 是否在 canvas 内。
  - 工具栏撤销/重做按钮初始 disabled；移动节点/新增节点/编辑配置/自动布局后 enabled；撤销找回、重做、undo 后 dirty 文案正确；快捷键在输入框里不触发（焦点在节点 name 输入框按 Ctrl+Z 不改变节点状态）；Ctrl+S 只在画布焦点且可保存时触发（本次未单独验证 Ctrl+S）。
  - MiniMap 出现/隐藏、窄屏默认隐藏；Ctrl/缩放 controls 的 aria/title 可读。
  - 从源 handle 拖向非法目标（自连/重复/条件 bad handle/成环）时测试 isValidConnection 返回 false，画布内 hint 可见、没有新 edge 被落下、没有 toast 刷屏；合法连接仍成功。
  - 运行一个已有可运行流程（或保存后运行）验证 successful/failed/skipped 文案与颜色，运行后 history reset；不留下不可清理数据（优先用现有“未命名编排”副本并在结束后清理/撤回，或只做无写入的保存/运行回归）。（本次未执行真实运行，避免写入业务数据。）
  - 浅色+深色、1280+1440 截图：`/tmp/fa-ui-audit/flow-editor-after-dark-1280.png` 等；核对 minimap/hint/status 可读。
  - 消息中心（桌面与 390px 宽）截图/量 `.message-center__surface` margin-top=0px、公告条间距不再多余；不破坏轮播。
- [x] 最终 diff 自审（不得包含无关的既存脏改动；不改凭据，不改 API/后端）；汇报改动文件、验证结果与未覆盖边界；等待用户决定是否提交/部署。

## Execution

计划写完后先请用户确认按计划开工；批准后按任务顺序用 superpowers:executing-plans 在当前会话执行（每完成一步勾选 checkbox），不自动 commit/push。
