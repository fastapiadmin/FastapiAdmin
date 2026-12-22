<!-- 任务编排：Vue Flow 拖拽式画布 + 内置定时任务处理器 + 运行回显 -->
<template>
  <FaDrawer
    v-model="visible"
    :title="drawerTitle"
    size="92%"
    drawer-class="orch-editor-drawer"
    append-to-body
    :before-close="handleBeforeClose"
    destroy-on-close
  >
    <div class="orch fa-full-height" v-loading="loading">
      <OrchestrationToolbar
        :dirty="dirty"
        :has-flow="!!flowId"
        :can-save="canUpdate || canCreate"
        :can-run="canExecute"
        :saving="saving"
        :running="running"
        :has-nodes="nodes.length > 0"
        :can-undo="canUndo"
        :can-redo="canRedo"
        :show-minimap="showMinimap"
        @undo="undo"
        @redo="redo"
        @toggle-minimap="toggleMinimap"
        @settings="settingsVisible = true"
        @auto-layout="autoLayout"
        @save="save"
        @run="run"
      />

      <div class="orch-body">
        <OrchestrationPalette
          v-model:search="paletteSearch"
          :groups="paletteGroups"
          @dragstart="onPaletteDragStart"
          @add="addPaletteItem"
        />

        <OrchestrationCanvas
          v-model:nodes="nodes"
          v-model:edges="edges"
          :store-id="flowStoreId"
          :last-run-tag="lastRunTag"
          :show-minimap="showMinimap"
          :connection-hint="connectionHint"
          :is-valid-connection="isValidConnection"
          @node-click="onNodeClick"
          @pane-click="onPaneClick"
          @connect="onConnect"
          @connect-start="clearConnectionHint"
          @node-drag-start="onNodeDragStart"
          @node-drag-stop="onNodeDragStop"
          @nodes-initialized="onNodesInitialized"
          @drag-over="onCanvasDragOver"
          @drop="onCanvasDrop"
        />

        <OrchestrationNodeConfig
          v-if="selectedNode"
          :node="selectedNode"
          :spec="selectedSpec"
          @remove="removeSelected"
          @close="selectedId = ''"
        />
      </div>

      <OrchestrationRunPanel
        v-if="runOpen"
        :running="running"
        :result="runResult"
        :focus="runFocus"
        :logs="runLogs"
        :error="runError"
        :output="runOutput"
        :status-meta="runStatusMeta"
        :pending-approval="pendingApproval"
        :approving="approving"
        :cancelling="cancelling"
        @close="runOpen = false"
        @focus="focusRunNode"
        @show-logs="showRunLogs"
        @approve="handleApprove"
        @cancel="cancelRun"
      />

      <OrchestrationSettingsDialog
        v-model="settingsVisible"
        v-model:flow-name="flowName"
        v-model:flow-description="flowDescription"
        :node-count="nodes.length"
        :edge-count="edges.length"
        :last-run-label="lastRunTag?.label || '—'"
      />
    </div>
  </FaDrawer>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { ElMessage } from "element-plus";
import { useI18n } from "vue-i18n";
import { useMediaQuery } from "@vueuse/core";
import { confirmAction } from "@/hooks/core/useConfirm";
import { MarkerType, useVueFlow } from "@vue-flow/core";
import type { Connection, NodeMouseEvent } from "@vue-flow/core";
import OrchestrationAPI, {
  type ConditionConfig,
  type ConditionOperator,
  type GraphNode,
  type HandlerSpec,
  type OrchestrationDetail,
  type OrchestrationGraph,
  type RunResult,
} from "@/api/module_task/orchestration";
import { useAuth } from "@/hooks/core/useAuth";
import OrchestrationToolbar from "./OrchestrationToolbar.vue";
import OrchestrationPalette from "./OrchestrationPalette.vue";
import OrchestrationRunPanel from "./OrchestrationRunPanel.vue";
import OrchestrationSettingsDialog from "./OrchestrationSettingsDialog.vue";
import OrchestrationNodeConfig from "./OrchestrationNodeConfig.vue";
import OrchestrationCanvas from "./OrchestrationCanvas.vue";
import { FIT_VIEW_OPTIONS, isEditableTarget, isNodeFullyVisible, nodeTypeLabel } from "./helpers";
import { createHistory, pushHistory, redoHistory, undoHistory } from "./history";
import type { HistoryState } from "./history";
import { getConnectionIssue } from "./validation";
import type { ConnectionIssue } from "./validation";
import { handlerIcon } from "./icons";
import type { OrchEdge, OrchNode, PaletteItem } from "./types";

defineOptions({ name: "OrchestrationEditorDrawer" });

const props = defineProps<{
  modelValue: boolean;
  flowId: number | null;
}>();
const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  saved: [id: number];
}>();

const { t } = useI18n();

const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit("update:modelValue", value),
});

const { hasAuth } = useAuth();
const canCreate = computed(() => hasAuth("module_task:workflow:create"));
const canUpdate = computed(() => hasAuth("module_task:workflow:update"));
const canExecute = computed(() => hasAuth("module_task:workflow:execute"));

const flowStoreId = `orchestration-flow-${Math.random().toString(36).slice(2, 8)}`;
const flow = useVueFlow(flowStoreId);
const loading = ref(true);
const saving = ref(false);
const running = ref(false);
const dirty = ref(false);
const desktopViewport = useMediaQuery("(min-width: 1025px)");
const showMinimap = ref(desktopViewport.value);
const connectionIssue = ref<ConnectionIssue | null>(null);
const isDraggingNode = ref(false);

watch(desktopViewport, (isDesktop) => {
  showMinimap.value = isDesktop;
});
const nodes = ref<OrchNode[]>([]);
const edges = ref<OrchEdge[]>([]);
const selectedId = ref("");
const flowId = ref<number | null>(props.flowId);
const flowName = ref("");
const flowDescription = ref("");
const drawerTitle = computed(
  () => `${flowId.value ? "编排" : "新增编排"} · ${flowName.value || "未命名编排"}`
);
const rev = ref(0);
const handlers = ref<HandlerSpec[]>([]);
const paletteSearch = ref("");
const settingsVisible = ref(false);
const lastSavedSignature = ref("");
const lastRunStatus = ref<string | null>(null);
const runOpen = ref(false);
const runResult = ref<RunResult | null>(null);
const runError = ref("");
const runFocus = ref("");
const runLogs = ref(false);
const pendingApproval = ref<import("@/api/module_task/orchestration").ApprovalRequest | null>(null);
const approving = ref(false);
const runWorkflowId = ref<string | null>(null);
const runId = ref<number | null>(null);
const cancelling = ref(false);
let runPollTimer: number | undefined;

interface EditorSnapshot {
  name: string;
  description: string;
  graph: OrchestrationGraph;
}

const editHistory = ref<HistoryState<EditorSnapshot> | null>(null);
const canUndo = computed(
  () => !loading.value && !saving.value && !running.value && (editHistory.value?.index ?? 0) > 0
);
const canRedo = computed(() => {
  const state = editHistory.value;
  return (
    !loading.value &&
    !saving.value &&
    !running.value &&
    !!state &&
    state.index < state.entries.length - 1
  );
});

const selectedNode = computed(() => nodes.value.find((node) => node.id === selectedId.value));
const selectedSpec = computed(() =>
  selectedNode.value?.data.handler ? handlerMap.value[selectedNode.value.data.handler] : undefined
);
const handlerMap = computed<Record<string, HandlerSpec>>(() =>
  Object.fromEntries(handlers.value.map((item) => [item.key, item]))
);

const paletteGroups = computed(() => {
  const keyword = paletteSearch.value.trim().toLowerCase();
  const match = (item: PaletteItem) =>
    !keyword ||
    item.label.toLowerCase().includes(keyword) ||
    item.description.toLowerCase().includes(keyword);
  const groups: Array<{ key: string; label: string; items: PaletteItem[] }> = [
    {
      key: "trigger",
      label: "触发器",
      items: [
        {
          kind: "start",
          label: "开始",
          description: "手动触发入口",
          icon: "ri:play-circle-line",
          disabled: nodes.value.some((node) => node.data.kind === "start"),
        },
      ],
    },
    {
      key: "tasks",
      label: "内置任务",
      items: handlers.value.map((spec) => ({
        kind: "handler",
        label: spec.label,
        description: spec.description,
        icon: handlerIcon(spec.key),
        handler: spec.key,
        params: defaultParams(spec),
      })),
    },
    {
      key: "control",
      label: "流程控制",
      items: [
        {
          kind: "condition",
          label: "条件判断",
          description: "按上一节点结果走是/否",
          icon: "ri:git-branch-line",
          condition: { field: "status", operator: "eq" as ConditionOperator, value: "200" },
        },
        {
          kind: "approval",
          label: "人工审批",
          description: "暂停等待审批后继续",
          icon: "ri:user-follow-line",
          params: { timeout_seconds: 3600 },
        },
        {
          kind: "end",
          label: "结束",
          description: "流程终点",
          icon: "ri:stop-circle-line",
          disabled: nodes.value.some((node) => node.data.kind === "end"),
        },
      ],
    },
  ];
  return groups
    .map((group) => ({ ...group, items: group.items.filter(match) }))
    .filter((group) => group.items.length);
});

const lastRunTag = computed<{ label: string; type: "success" | "danger" | "info" } | null>(() => {
  const status = runResult.value?.status || lastRunStatus.value;
  if (!status) return null;
  if (status === "success") return { label: "上次运行成功", type: "success" };
  if (status === "failed") return { label: "上次运行失败", type: "danger" };
  return { label: "已运行", type: "info" };
});

const runStatusMeta = computed(() => {
  if (pendingApproval.value) return { label: "待审批", type: "warning" as const };
  if (running.value) return { label: "运行中", type: "warning" as const };
  if (runResult.value?.status === "success") return { label: "成功", type: "success" as const };
  if (runResult.value?.status === "failed") return { label: "失败", type: "danger" as const };
  if (runResult.value?.status === "cancelled") return { label: "已取消", type: "info" as const };
  return { label: "未运行", type: "info" as const };
});

const runOutput = computed(() => {
  const item = runResult.value?.nodes.find((node) => node.id === runFocus.value);
  if (!item) return "点击上方节点查看输出";
  if (item.error) return `错误：${item.error}\n\n${pretty(item.output)}`;
  return pretty(item.output);
});

const connectionHint = computed(() =>
  connectionIssue.value ? connectionIssueText(connectionIssue.value) : ""
);

function connectionIssueText(issue: ConnectionIssue): string {
  switch (issue) {
    case "self":
      return t("workflowWorkbench.connection.self");
    case "condition-handle":
      return t("workflowWorkbench.connection.conditionHandle");
    case "duplicate":
      return t("workflowWorkbench.connection.duplicate");
    case "cycle":
      return t("workflowWorkbench.connection.cycle");
  }
}

function clearConnectionHint() {
  connectionIssue.value = null;
}

function isValidConnection(connection: Connection & { id?: string }) {
  // Vue Flow 也会用这个回调校验已存在的边，此时需要先排除边自身再做重复/成环判断
  const existing = connection.id
    ? edges.value.filter((edge) => edge.id !== connection.id)
    : edges.value;
  const issue = getConnectionIssue(connection, nodes.value, existing);
  connectionIssue.value = issue;
  return !issue;
}

function toggleMinimap() {
  showMinimap.value = !showMinimap.value;
}

// ── 序列化 / 脏状态 ───────────────────────────────────────────────────────
function serializeGraph(): OrchestrationGraph {
  return {
    nodes: nodes.value.map((node) => ({
      id: node.id,
      type: node.data.kind,
      position: {
        x: Math.round(node.position.x),
        y: Math.round(node.position.y),
      },
      data: {
        kind: node.data.kind,
        label: node.data.label,
        handler: node.data.handler,
        params: node.data.params || {},
        condition: node.data.condition || null,
        description: node.data.description || null,
        handlerLabel: node.data.handlerLabel,
        icon: node.data.icon,
      },
    })),
    edges: edges.value.map((edge) => ({
      id: edge.id,
      source: edge.source,
      target: edge.target,
      sourceHandle: edge.sourceHandle ?? null,
      label: edge.label ? String(edge.label) : null,
    })),
  };
}

function signature() {
  return JSON.stringify({
    name: flowName.value.trim(),
    description: flowDescription.value.trim(),
    graph: serializeGraph(),
  });
}

function refreshDirty() {
  dirty.value = signature() !== lastSavedSignature.value;
}

// ── 历史 / 快捷键 ────────────────────────────────────────────────────────
const HISTORY_DEBOUNCE = 250;
let historyTimer: number | undefined;
let revealFrame: number | undefined;
let revealTimer: number | undefined;
let initialSyncPending = false;

function cloneSnapshot(snapshot: EditorSnapshot): EditorSnapshot {
  return JSON.parse(JSON.stringify(snapshot)) as EditorSnapshot;
}

function takeSnapshot(): EditorSnapshot {
  return cloneSnapshot({
    name: flowName.value,
    description: flowDescription.value,
    graph: serializeGraph(),
  });
}

function snapshotKey(snapshot: EditorSnapshot) {
  return JSON.stringify({
    name: snapshot.name.trim(),
    description: snapshot.description.trim(),
    graph: snapshot.graph,
  });
}

function resetHistory() {
  if (historyTimer) {
    window.clearTimeout(historyTimer);
    historyTimer = undefined;
  }
  const snapshot = takeSnapshot();
  editHistory.value = createHistory({ key: snapshotKey(snapshot), snapshot });
}

function pushCurrentSnapshot() {
  if (!editHistory.value) return;
  const snapshot = takeSnapshot();
  pushHistory(editHistory.value, { key: snapshotKey(snapshot), snapshot });
}

function flushHistory() {
  if (historyTimer) {
    window.clearTimeout(historyTimer);
    historyTimer = undefined;
  }
  pushCurrentSnapshot();
}

function scheduleHistory() {
  if (!editHistory.value) return;
  if (historyTimer) window.clearTimeout(historyTimer);
  historyTimer = window.setTimeout(() => {
    historyTimer = undefined;
    pushCurrentSnapshot();
  }, HISTORY_DEBOUNCE);
}

function applyEditorSnapshot(snapshot: EditorSnapshot) {
  const next = cloneSnapshot(snapshot);
  flowName.value = next.name;
  flowDescription.value = next.description;
  nodes.value = next.graph.nodes.map(normalizeNode);
  edges.value = next.graph.edges.map(normalizeEdge);
  if (selectedId.value && !nodes.value.some((node) => node.id === selectedId.value)) {
    selectedId.value = "";
  }
  connectionIssue.value = null;
  runResult.value = null;
  runOpen.value = false;
  runError.value = "";
  runFocus.value = "";
  pendingApproval.value = null;
  refreshDirty();
  scheduleFit();
}

function undo() {
  if (!canUndo.value) return;
  const state = editHistory.value;
  if (!state) return;
  flushHistory();
  const snapshot = undoHistory(state);
  if (snapshot) applyEditorSnapshot(snapshot);
}

function redo() {
  if (!canRedo.value) return;
  const state = editHistory.value;
  if (!state) return;
  flushHistory();
  const snapshot = redoHistory(state);
  if (snapshot) applyEditorSnapshot(snapshot);
}

function onEditorKeydown(event: KeyboardEvent) {
  if (!props.modelValue || settingsVisible.value) return;
  if (event.isComposing || isEditableTarget(event.target)) return;
  if (!(event.metaKey || event.ctrlKey) || event.altKey) return;

  const key = event.key.toLowerCase();
  if (key === "z") {
    if (event.shiftKey) {
      if (!canRedo.value) return;
      event.preventDefault();
      redo();
      return;
    }
    if (!canUndo.value) return;
    event.preventDefault();
    undo();
    return;
  }
  if (key === "y") {
    if (!canRedo.value) return;
    event.preventDefault();
    redo();
    return;
  }
  if (key === "s" && !saving.value && !running.value && (canUpdate.value || canCreate.value)) {
    event.preventDefault();
    void save();
  }
}

// ── 加载 ──────────────────────────────────────────────────────────────────
async function loadHandlers() {
  const res = await OrchestrationAPI.handlers();
  handlers.value = res.data.data.items;
}

async function boot() {
  loading.value = true;
  try {
    await loadHandlers();
    if (props.flowId) await loadFlow(props.flowId);
    else await newFlow();
  } finally {
    loading.value = false;
  }
}

async function loadFlow(id: number) {
  const res = await OrchestrationAPI.detail(id);
  applyDetail(res.data.data);
}

function applyDetail(detail: OrchestrationDetail) {
  flowId.value = detail.id;
  flowName.value = detail.name;
  flowDescription.value = detail.description || "";
  rev.value = detail.rev;
  lastRunStatus.value = detail.last_run_status || null;
  nodes.value = (detail.graph.nodes || []).map(normalizeNode);
  edges.value = (detail.graph.edges || []).map(normalizeEdge);
  selectedId.value = "";
  runResult.value = null;
  runOpen.value = false;
  lastSavedSignature.value = signature();
  refreshDirty();
  connectionIssue.value = null;
  editHistory.value = null;
  initialSyncPending = true;
  resetHistory();
  scheduleFit();
}

function normalizeNode(raw: GraphNode): OrchNode {
  const kind = raw.type;
  const spec = raw.data.handler ? handlerMap.value[raw.data.handler] : undefined;
  const params = spec
    ? { ...defaultParams(spec), ...(raw.data.params || {}) }
    : { ...(raw.data.params || {}) };
  return {
    id: raw.id,
    type: kind,
    position: { x: raw.position?.x ?? 0, y: raw.position?.y ?? 0 },
    data: {
      kind,
      label: raw.data.label || nodeTypeLabel(kind),
      handler: raw.data.handler,
      params,
      condition:
        raw.data.condition ||
        (kind === "condition" ? { field: "status", operator: "eq", value: "200" } : null),
      description: raw.data.description || null,
      handlerLabel: spec?.label,
      icon: handlerIcon(raw.data.handler, kind),
    },
  };
}

function normalizeEdge(raw: {
  id: string;
  source: string;
  target: string;
  sourceHandle?: string | null;
  label?: string | null;
}): OrchEdge {
  return {
    id: raw.id,
    source: raw.source,
    target: raw.target,
    sourceHandle: raw.sourceHandle,
    label: raw.label || undefined,
    type: "smoothstep",
    markerEnd: MarkerType.ArrowClosed,
    animated: false,
    style: edgeStyle(raw.sourceHandle),
  };
}

// ── 节点构造 ─────────────────────────────────────────────────────────────
let nodeSeed = 0;
function uid(prefix: string) {
  nodeSeed += 1;
  return `${prefix}_${Date.now().toString(36)}_${nodeSeed}`;
}

function makeStart(position: { x: number; y: number }): OrchNode {
  return {
    id: uid("start"),
    type: "start",
    position,
    data: {
      kind: "start",
      label: "开始",
      params: {},
      description: null,
      icon: "ri:play-circle-line",
    },
  };
}

function makeEnd(position: { x: number; y: number }): OrchNode {
  return {
    id: uid("end"),
    type: "end",
    position,
    data: {
      kind: "end",
      label: "结束",
      params: {},
      description: null,
      icon: "ri:stop-circle-line",
    },
  };
}

function defaultParams(spec: HandlerSpec): Record<string, unknown> {
  const params: Record<string, unknown> = {};
  for (const param of spec.params) {
    if (param.default !== null && param.default !== undefined) params[param.name] = param.default;
  }
  return params;
}

function makeHandlerNode(
  spec: HandlerSpec,
  position: { x: number; y: number },
  label?: string,
  overrides?: Record<string, unknown>
): OrchNode {
  return {
    id: uid("handler"),
    type: "handler",
    position,
    data: {
      kind: "handler",
      label: label || spec.label,
      handler: spec.key,
      params: { ...defaultParams(spec), ...(overrides || {}) },
      description: spec.description,
      handlerLabel: spec.label,
      icon: handlerIcon(spec.key),
    },
  };
}

function makeConditionNode(
  position: { x: number; y: number },
  conditionValue?: ConditionConfig
): OrchNode {
  return {
    id: uid("condition"),
    type: "condition",
    position,
    data: {
      kind: "condition",
      label: "条件判断",
      params: {},
      condition: conditionValue || { field: "status", operator: "eq", value: "200" },
      description: "按上一节点输出选择分支",
      icon: "ri:git-branch-line",
    },
  };
}

function makeApprovalNode(position: { x: number; y: number }): OrchNode {
  return {
    id: uid("approval"),
    type: "approval",
    position,
    data: {
      kind: "approval",
      label: "人工审批",
      params: { timeout_seconds: 3600 },
      description: "流程在这里暂停，等待审批人提交通过或拒绝。",
      icon: "ri:user-follow-line",
    },
  };
}

function makeEdge(source: string, target: string, sourceHandle?: string | null): OrchEdge {
  return {
    id: uid("edge"),
    source,
    target,
    sourceHandle: sourceHandle || undefined,
    label: sourceHandle === "true" ? "是" : sourceHandle === "false" ? "否" : undefined,
    type: "smoothstep",
    markerEnd: MarkerType.ArrowClosed,
    animated: false,
    style: edgeStyle(sourceHandle),
  };
}

function edgeStyle(sourceHandle?: string | null) {
  if (sourceHandle === "true") return { stroke: "#10b981", strokeWidth: 2.2 };
  if (sourceHandle === "false") return { stroke: "#f43f5e", strokeWidth: 2.2 };
  return { stroke: "#94a3b8", strokeWidth: 2 };
}

// ── 拖拽 / 连线 ──────────────────────────────────────────────────────────
function onPaletteDragStart(event: DragEvent, item: PaletteItem) {
  if (item.disabled) {
    event.preventDefault();
    return;
  }
  event.dataTransfer?.setData("application/x-orchestration", JSON.stringify(item));
  event.dataTransfer?.setData("text/plain", item.label);
  if (event.dataTransfer) event.dataTransfer.effectAllowed = "copy";
}

function onCanvasDragOver(event: DragEvent) {
  if (event.dataTransfer) event.dataTransfer.dropEffect = "copy";
}

function onCanvasDrop(event: DragEvent) {
  const raw = event.dataTransfer?.getData("application/x-orchestration");
  if (!raw) return;
  try {
    const item = JSON.parse(raw) as PaletteItem;
    const point = flow.screenToFlowCoordinate({ x: event.clientX, y: event.clientY });
    addPaletteItem(item, point);
  } catch {
    // 非法拖拽数据忽略
  }
}

function addPaletteItem(item: PaletteItem, position?: { x: number; y: number }) {
  if (item.disabled) {
    ElMessage.info(`${item.label}节点已存在，只能有一个`);
    return;
  }
  const point =
    position ||
    flow.screenToFlowCoordinate({
      x: window.innerWidth / 2 - 160,
      y: window.innerHeight / 2 - 120,
    });
  const node = createNodeFromPalette(item, { x: Math.round(point.x), y: Math.round(point.y) });
  if (!node) return;
  nodes.value.push(node);
  selectedId.value = node.id;
}

function createNodeFromPalette(
  item: PaletteItem,
  position: { x: number; y: number }
): OrchNode | null {
  if (item.kind === "start") {
    if (nodes.value.some((node) => node.data.kind === "start")) return null;
    return makeStart(position);
  }
  if (item.kind === "end") {
    if (nodes.value.some((node) => node.data.kind === "end")) return null;
    return makeEnd(position);
  }
  if (item.kind === "condition") return makeConditionNode(position, item.condition);
  if (item.kind === "approval") {
    const node = makeApprovalNode(position);
    node.data.params = { ...node.data.params, ...(item.params || {}) };
    return node;
  }
  const spec = handlers.value.find((entry) => entry.key === item.handler);
  if (!spec) return null;
  return makeHandlerNode(spec, position, undefined, item.params);
}

function onNodeClick(event: NodeMouseEvent) {
  selectedId.value = event.node.id;
  const node = nodes.value.find((item) => item.id === event.node.id);
  if (node?.data.kind === "condition" && !node.data.condition) {
    node.data.condition = { field: "status", operator: "eq", value: "200" };
  }
}

function onConnect(connection: Connection) {
  const { source, target, sourceHandle } = connection;
  if (!source || !target) return;
  const issue = getConnectionIssue(connection, nodes.value, edges.value);
  if (issue) {
    connectionIssue.value = issue;
    return;
  }
  connectionIssue.value = null;
  edges.value.push(makeEdge(source, target, sourceHandle));
}

function onPaneClick() {
  selectedId.value = "";
  clearConnectionHint();
}

function onNodeDragStart() {
  isDraggingNode.value = true;
  if (historyTimer) {
    window.clearTimeout(historyTimer);
    historyTimer = undefined;
  }
}

function onNodeDragStop() {
  isDraggingNode.value = false;
  void nextTick(() => scheduleHistory());
}

// ── 删除 / 自动布局 ──────────────────────────────────────────────────────
function removeSelected() {
  const node = selectedNode.value;
  if (!node) return;
  if (node.data.kind === "start" || node.data.kind === "end") {
    ElMessage.info("开始/结束节点不删除，可新建一条编排");
    return;
  }
  nodes.value = nodes.value.filter((item) => item.id !== node.id);
  edges.value = edges.value.filter((edge) => edge.source !== node.id && edge.target !== node.id);
  selectedId.value = "";
}

async function newFlow() {
  if (dirty.value) {
    try {
      await confirmAction("当前编排有未保存的修改，继续新建会丢失这些修改。", "新建编排");
    } catch {
      return;
    }
  }
  const start = makeStart({ x: 120, y: 260 });
  const end = makeEnd({ x: 760, y: 260 });
  nodes.value = [start, end];
  edges.value = [makeEdge(start.id, end.id)];
  flowId.value = null;
  flowName.value = "未命名编排";
  flowDescription.value = "";
  rev.value = 0;
  lastRunStatus.value = null;
  selectedId.value = "";
  runResult.value = null;
  runOpen.value = false;
  lastSavedSignature.value = signature();
  refreshDirty();
  connectionIssue.value = null;
  editHistory.value = null;
  initialSyncPending = true;
  resetHistory();
  scheduleFit();
}

function autoLayout() {
  if (!nodes.value.length) return;
  const incoming = new Map<string, number>();
  for (const node of nodes.value) incoming.set(node.id, 0);
  for (const edge of edges.value) incoming.set(edge.target, (incoming.get(edge.target) || 0) + 1);
  const start = nodes.value.find((node) => node.data.kind === "start");
  const roots = start ? [start] : nodes.value.filter((node) => (incoming.get(node.id) || 0) === 0);
  if (!roots.length) roots.push(nodes.value[0]!);
  const depth = new Map<string, number>();
  const queue = roots.map((node) => ({ id: node.id, level: 0 }));
  while (queue.length) {
    const current = queue.shift()!;
    if (depth.has(current.id)) continue;
    depth.set(current.id, current.level);
    for (const edge of edges.value.filter((item) => item.source === current.id)) {
      queue.push({ id: edge.target, level: current.level + 1 });
    }
  }
  const buckets = new Map<number, OrchNode[]>();
  for (const node of nodes.value) {
    const level = depth.get(node.id) ?? Math.max(...[...buckets.keys(), 0]) + 1;
    const list = buckets.get(level) || [];
    list.push(node);
    buckets.set(level, list);
  }
  for (const [level, list] of buckets) {
    list.forEach((node, index) => {
      node.position = { x: 80 + level * 280, y: 120 + index * 150 };
    });
  }
  scheduleFit();
}

// ── 保存 / 运行 ──────────────────────────────────────────────────────────
function localValidate(graph: OrchestrationGraph, strict: boolean): string[] {
  const errors: string[] = [];
  const ids = graph.nodes.map((node) => node.id);
  if (new Set(ids).size !== ids.length) errors.push("节点 ID 重复");
  const nodeMap = new Map(graph.nodes.map((node) => [node.id, node]));
  for (const edge of graph.edges) {
    if (!nodeMap.has(edge.source) || !nodeMap.has(edge.target))
      errors.push("连线指向了不存在的节点");
    if (edge.source === edge.target) errors.push("节点不能连接自身");
  }
  const starts = graph.nodes.filter((node) => node.type === "start");
  const ends = graph.nodes.filter((node) => node.type === "end");
  const handlers = graph.nodes.filter((node) => node.type === "handler");
  if (starts.length > 1) errors.push("只能有一个开始节点");
  if (ends.length > 1) errors.push("只能有一个结束节点");
  if (strict) {
    if (starts.length !== 1) errors.push("运行前必须有一个开始节点");
    if (!ends.length) errors.push("运行前必须有结束节点");
    if (!handlers.length && !graph.nodes.some((node) => node.type === "approval"))
      errors.push("至少需要一个内置任务节点或人工审批节点");
    for (const node of graph.nodes) {
      if (node.type === "handler" && !node.data.handler)
        errors.push(`「${node.data.label}」未选择内置任务`);
      if (node.type === "condition" && !node.data.condition?.field) {
        errors.push(`「${node.data.label}」未配置判断字段`);
      }
    }
  }
  return errors;
}

async function save(): Promise<boolean> {
  if (saving.value) return false;
  if (!flowName.value.trim()) {
    ElMessage.warning("请填写编排名称");
    return false;
  }
  const graph = serializeGraph();
  const errors = localValidate(graph, false);
  if (errors.length) {
    ElMessage.warning(errors[0]);
    return false;
  }
  if (!graph.nodes.length) {
    ElMessage.warning("画布为空，先拖入节点");
    return false;
  }
  saving.value = true;
  try {
    const payload = {
      name: flowName.value.trim(),
      description: flowDescription.value.trim() || null,
      graph,
      status: 0,
    };
    const res = flowId.value
      ? await OrchestrationAPI.update(flowId.value, { ...payload, rev: rev.value })
      : await OrchestrationAPI.create(payload);
    const detail = res.data.data;
    flowId.value = detail.id;
    rev.value = detail.rev;
    lastRunStatus.value = detail.last_run_status || lastRunStatus.value;
    lastSavedSignature.value = signature();
    refreshDirty();
    emit("saved", detail.id);
    ElMessage.success("编排已保存");
    return true;
  } finally {
    saving.value = false;
  }
}

async function run() {
  if (!canExecute.value) return;
  if (!flowId.value || dirty.value) {
    const saved = await save();
    if (!saved || !flowId.value) return;
  }
  const strictErrors = localValidate(serializeGraph(), true);
  if (strictErrors.length) {
    ElMessage.warning(strictErrors[0]);
    return;
  }
  runOpen.value = true;
  running.value = true;
  runResult.value = null;
  runError.value = "";
  runFocus.value = "";
  runLogs.value = false;
  pendingApproval.value = null;
  approving.value = false;
  runWorkflowId.value = null;
  runId.value = null;
  cancelling.value = false;
  for (const node of nodes.value) {
    node.data.status = "pending";
    node.data.output = undefined;
    node.data.error = null;
    node.data.durationMs = undefined;
  }
  for (const edge of edges.value) edge.animated = true;
  try {
    await runAsync();
  } catch (error) {
    runError.value = error instanceof Error ? error.message : "运行失败";
  } finally {
    running.value = false;
    pendingApproval.value = null;
    for (const edge of edges.value) edge.animated = false;
    stopRunPolling();
  }
}

async function runAsync() {
  const res = await OrchestrationAPI.startRun(flowId.value!);
  runWorkflowId.value = res.data.data.dbos_workflow_id;
  runId.value = res.data.data.run_id;
  await pollRunStatus(res.data.data.run_id);
}

async function pollRunStatus(runId: number) {
  while (running.value) {
    const res = await OrchestrationAPI.runStatus(runId);
    const data = res.data.data;
    pendingApproval.value = data.pending_approval || null;
    if (data.status !== "running") {
      const result: RunResult = {
        run_id: data.run_id,
        orchestration_id: data.orchestration_id,
        status:
          data.status === "success"
            ? "success"
            : data.status === "cancelled"
              ? "cancelled"
              : "failed",
        duration_ms: data.duration_ms || 0,
        dbos_workflow_id: data.dbos_workflow_id,
        nodes: data.nodes,
        logs: data.logs,
        error: data.error,
        started_at: data.started_at,
        ended_at: data.ended_at,
      };
      acceptRunResult(result);
      if (result.status === "success") ElMessage.success("编排运行成功");
      else if (result.status === "cancelled") ElMessage.info("运行已取消");
      else ElMessage.error("编排运行失败");
      return;
    }
    await new Promise<void>((resolve) => {
      runPollTimer = window.setTimeout(resolve, 1000);
    });
  }
}

function acceptRunResult(result: RunResult) {
  runResult.value = result;
  lastRunStatus.value = result.status;
  applyRunResult(result);
  const failed = result.nodes.find((node) => node.status === "failed");
  const withOutput = result.nodes.find((node) => node.output !== null && node.output !== undefined);
  runFocus.value = failed?.id || withOutput?.id || result.nodes[0]?.id || "";
  resetHistory();
}

async function cancelRun() {
  if (!runId.value || !running.value || cancelling.value) return;
  cancelling.value = true;
  try {
    await OrchestrationAPI.cancelRun(runId.value);
    pendingApproval.value = null;
    ElMessage.info("已提交取消");
  } catch (error) {
    runError.value = error instanceof Error ? error.message : "取消失败";
  } finally {
    cancelling.value = false;
  }
}

async function handleApprove(approved: boolean) {
  const item = pendingApproval.value;
  if (!item || !runWorkflowId.value || approving.value) return;
  approving.value = true;
  try {
    await OrchestrationAPI.approve(runWorkflowId.value, {
      node_id: item.node_id,
      approved,
    });
    pendingApproval.value = null;
    ElMessage.success(approved ? "已提交通过" : "已提交拒绝");
  } catch (error) {
    runError.value = error instanceof Error ? error.message : "提交审批失败";
  } finally {
    approving.value = false;
  }
}

function stopRunPolling() {
  if (runPollTimer) {
    window.clearTimeout(runPollTimer);
    runPollTimer = undefined;
  }
}

function applyRunResult(result: RunResult) {
  const byId = new Map(result.nodes.map((node) => [node.id, node]));
  for (const node of nodes.value) {
    const item = byId.get(node.id);
    if (!item) continue;
    node.data.status = item.status;
    node.data.output = item.output;
    node.data.error = item.error;
    node.data.durationMs = item.duration_ms;
  }
  for (const edge of edges.value) {
    const source = byId.get(edge.source);
    if (!source) continue;
    if (source.status === "failed") edge.style = { stroke: "#ef4444", strokeWidth: 2.4 };
    else if (source.status === "skipped") edge.style = { stroke: "#cbd5e1", strokeWidth: 2 };
    else if (edge.sourceHandle === "false") edge.style = { stroke: "#f43f5e", strokeWidth: 2.4 };
    else edge.style = { stroke: "#10b981", strokeWidth: 2.4 };
  }
}

// ── 配置辅助 ─────────────────────────────────────────────────────────────

function pretty(value: unknown) {
  if (value === undefined || value === null) return "—";
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
}

function focusRunNode(id: string) {
  runFocus.value = id;
  runLogs.value = false;
  if (selectedId.value === id) scheduleRevealSelected(id);
  selectedId.value = id;
}

function showRunLogs() {
  runLogs.value = true;
}

const fitPending = ref(false);
let fitTimer: number | undefined;

function scheduleFit() {
  fitPending.value = true;
  if (fitTimer) window.clearTimeout(fitTimer);
  fitTimer = window.setTimeout(() => {
    if (!fitPending.value) return;
    flow.fitView(FIT_VIEW_OPTIONS);
    fitPending.value = false;
  }, 350);
}

function onNodesInitialized() {
  if (initialSyncPending) {
    // Vue Flow 首次渲染会对节点位置做网格吸附；把吸附后的位置当作初始基线，避免刚打开就出现“未保存/可撤销”。
    initialSyncPending = false;
    lastSavedSignature.value = signature();
    refreshDirty();
    editHistory.value = null;
    resetHistory();
  }
  if (!fitPending.value) return;
  fitPending.value = false;
  if (fitTimer) window.clearTimeout(fitTimer);
  flow.fitView(FIT_VIEW_OPTIONS);
}

function cancelReveal() {
  if (revealFrame) {
    window.cancelAnimationFrame(revealFrame);
    revealFrame = undefined;
  }
  if (revealTimer) {
    window.clearTimeout(revealTimer);
    revealTimer = undefined;
  }
}

function revealSelectedNode(id: string) {
  if (selectedId.value !== id) return;
  const node = flow.findNode(id);
  if (!node) return;
  const viewport = flow.getViewport();
  const canvas = {
    width: flow.dimensions.value.width,
    height: flow.dimensions.value.height,
  };
  const position = node.computedPosition || node.position;
  const width = node.dimensions?.width ?? 0;
  const height = node.dimensions?.height ?? 0;
  if (!width || !height) return;
  const box = { x: position.x, y: position.y, width, height };
  if (isNodeFullyVisible(viewport, canvas, box, 24)) return;
  void flow.setCenter(box.x + width / 2, box.y + height / 2, {
    zoom: viewport.zoom,
    duration: 180,
  });
}

/** 选中的节点被右侧配置栏挡出视口时，平移到完整可见的位置。 */
function scheduleRevealSelected(id: string) {
  cancelReveal();
  revealFrame = window.requestAnimationFrame(() => {
    revealFrame = undefined;
    revealSelectedNode(id);
  });
  // 节点配置栏显隐会触发画布尺寸变化，再等一帧兜底
  revealTimer = window.setTimeout(() => {
    revealTimer = undefined;
    revealSelectedNode(id);
  }, 120);
}

watch(selectedId, (id) => {
  if (!id || !props.modelValue) {
    cancelReveal();
    return;
  }
  void nextTick(() => scheduleRevealSelected(id));
});

watch(
  () => [flow.dimensions.value.width, flow.dimensions.value.height],
  () => {
    if (selectedId.value && props.modelValue) scheduleRevealSelected(selectedId.value);
  }
);

watch(
  [nodes, edges, flowName, flowDescription],
  () => {
    refreshDirty();
    if (!isDraggingNode.value) scheduleHistory();
  },
  { deep: true }
);

async function handleBeforeClose(done: () => void) {
  // 新建草稿没有历史内容可丢失，点空白/关闭直接走；已保存流程有真实修改才拦截
  if (!dirty.value || !flowId.value) {
    done();
    return;
  }
  try {
    await confirmAction("当前编排有未保存的修改，确定关闭？", "关闭编排");
    done();
  } catch {
    // 继续编辑
  }
}

onBeforeUnmount(() => {
  stopRunPolling();
  cancelReveal();
  if (historyTimer) window.clearTimeout(historyTimer);
  window.removeEventListener("keydown", onEditorKeydown);
});

onMounted(() => {
  window.addEventListener("keydown", onEditorKeydown);
  void boot();
});
</script>

<style scoped lang="scss">
.orch {
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 10px;
  height: 100%;
  min-height: 0;
  padding: 12px;
  overflow: hidden;
  background: var(--fa-surface-2);
}

.orch-top {
  display: flex;
  flex: none;
  flex-wrap: wrap;
  gap: 14px;
  align-items: center;
  padding: 10px 14px;
  background: var(--fa-surface);
  border-radius: 14px;
}

.orch-brand {
  display: flex;
  flex: none;
  gap: 10px;
  align-items: center;
}

.orch-brand__logo {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  font-size: 21px;
  color: #fff;
  background: linear-gradient(135deg, var(--el-color-primary), #8b5cf6);
  border-radius: 11px;
}

.orch-brand__text h1 {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  line-height: 1.2;
  color: var(--fa-text-1);
  letter-spacing: -0.01em;
}

.orch-brand__text p {
  margin: 3px 0 0;
  font-size: 11px;
  color: var(--fa-text-3);
}

.orch-flow {
  display: flex;
  flex: 1;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  min-width: 260px;
  padding-left: 10px;
  border-left: 1px solid var(--fa-border);
}

.orch-flow__select {
  width: 200px;
}

.orch-flow__name {
  max-width: 240px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  font-weight: 600;
  color: var(--fa-text-1);
  white-space: nowrap;
}

.orch-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  align-items: center;
  margin-left: auto;
}

.orch-body {
  display: flex;
  flex: 1;
  gap: 10px;
  min-height: 0;
}

.orch-palette,
.orch-config {
  display: flex;
  flex: none;
  flex-direction: column;
  min-height: 0;
  padding: 12px;
  background: var(--fa-surface);
  border-radius: 14px;
}

.orch-palette {
  width: 264px;
}

.orch-config {
  width: 330px;
}

.orch-panel-head {
  display: flex;
  flex: none;
  gap: 8px;
  align-items: flex-start;
  justify-content: space-between;
  padding-bottom: 10px;
  margin-bottom: 10px;
  border-bottom: 1px solid var(--fa-border);
}

.orch-panel-head strong {
  display: block;
  font-size: 13px;
  font-weight: 650;
  color: var(--fa-text-1);
}

.orch-panel-head span {
  display: block;
  margin-top: 2px;
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.orch-palette__search {
  width: 106px;
}

.orch-config__head-actions {
  display: flex;
  flex: none;
  gap: 2px;
  align-items: center;
}

.orch-palette__scroll,
.orch-config__scroll {
  flex: 1;
  min-height: 0;
}

.orch-palette__group {
  margin-bottom: 12px;
}

.orch-palette__title {
  margin: 2px 2px 6px;
  font-size: 10px;
  font-weight: 650;
  color: var(--fa-text-3);
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

.orch-palette__item {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 8px 9px;
  margin-bottom: 6px;
  cursor: grab;
  background: var(--fa-surface);
  border: 1px solid var(--fa-border);
  border-radius: 9px;
  transition: border-color 0.16s ease;
}

.orch-palette__item:hover {
  border-color: color-mix(in srgb, var(--el-color-primary) 32%, transparent);
}

.orch-palette__item:active {
  cursor: grabbing;
}

.orch-palette__item.is-disabled {
  cursor: not-allowed;
  opacity: 0.42;
  transform: none;
}

.orch-palette__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 28px;
  height: 28px;
  font-size: 14px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 8px;
}

.orch-palette__item.is-start .orch-palette__icon {
  color: var(--el-color-success);
  background: color-mix(in srgb, var(--el-color-success) 10%, transparent);
}

.orch-palette__item.is-condition .orch-palette__icon {
  color: var(--el-color-warning);
  background: color-mix(in srgb, var(--el-color-warning) 10%, transparent);
}

.orch-palette__item.is-end .orch-palette__icon {
  color: var(--fa-text-2);
  background: var(--fa-surface-2);
}

.orch-palette__copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.orch-palette__copy strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  font-weight: 600;
  color: var(--fa-text-1);
  white-space: nowrap;
}

.orch-palette__copy em {
  margin-top: 1px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 10px;
  font-style: normal;
  color: var(--fa-text-3);
  white-space: nowrap;
}

.orch-palette__grip {
  flex: none;
  font-size: 13px;
  color: var(--fa-text-3);
  opacity: 0;
  transition: opacity 0.16s ease;
}

.orch-palette__item:hover .orch-palette__grip {
  opacity: 1;
}

.orch-palette__tip {
  padding: 9px 10px;
  margin: 10px 0 0;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--fa-text-3);
  background: var(--fa-surface-2);
  border: 1px dashed var(--fa-border);
  border-radius: 8px;
}

.orch-canvas {
  position: relative;
  flex: 1;
  min-width: 0;
  overflow: hidden;
  background: var(--fa-surface-2);
  border-radius: 14px;
}

.orch-flow__canvas {
  width: 100%;
  height: 100%;
}

.orch-canvas__meta {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 5px 10px;
  font-size: 10.5px;
  color: var(--fa-text-2);
  background: var(--fa-surface);
  border: 1px solid var(--fa-border);
  border-radius: 999px;
}

.orch-canvas__meta strong {
  font-size: 11.5px;
  color: var(--fa-text-1);
}

.orch-canvas__meta i {
  width: 1px;
  height: 10px;
  background: var(--fa-border);
}

.orch-canvas__meta .is-success {
  color: var(--el-color-success);
}

.orch-canvas__meta .is-danger {
  color: var(--el-color-danger);
}

.orch-canvas__hint {
  display: flex;
  gap: 5px;
  align-items: center;
  padding: 4px 9px;
  font-size: 10px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border: 1px solid color-mix(in srgb, var(--el-color-primary) 22%, transparent);
  border-radius: 999px;
}

.orch-canvas__empty {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  gap: 7px;
  align-items: center;
  justify-content: center;
  color: var(--fa-text-3);
  pointer-events: none;
}

.orch-canvas__empty > span {
  display: grid;
  place-items: center;
  width: 54px;
  height: 54px;
  margin-bottom: 3px;
  font-size: 26px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 16px;
}

.orch-canvas__empty strong {
  font-size: 14px;
  color: var(--fa-text-2);
}

.orch-canvas__empty p {
  margin: 0;
  font-size: 11.5px;
}

.orch-config__node {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 10px;
  margin-bottom: 12px;
  background: var(--fa-surface-2);
  border: 1px solid var(--fa-border);
  border-radius: 10px;
}

.orch-config__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 34px;
  height: 34px;
  font-size: 17px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 9px;
}

.orch-config__icon.is-start {
  color: var(--el-color-success);
  background: color-mix(in srgb, var(--el-color-success) 10%, transparent);
}

.orch-config__icon.is-condition {
  color: var(--el-color-warning);
  background: color-mix(in srgb, var(--el-color-warning) 10%, transparent);
}

.orch-config__icon.is-end {
  color: var(--fa-text-2);
  background: var(--fa-surface-2);
}

.orch-config__node > div {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.orch-config__node strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 13px;
  font-weight: 650;
  color: var(--fa-text-1);
  white-space: nowrap;
}

.orch-config__node span {
  margin-top: 2px;
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.orch-config__form {
  padding: 0 2px;
}

.orch-handler-card {
  display: flex;
  gap: 9px;
  align-items: center;
  width: 100%;
  padding: 9px 10px;
  background: var(--fa-surface);
  border: 1px solid var(--fa-border);
  border-radius: 9px;
}

.orch-handler-card > svg {
  flex: none;
  font-size: 18px;
  color: var(--el-color-primary);
}

.orch-handler-card > div {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.orch-handler-card strong {
  font-size: 12px;
  color: var(--fa-text-1);
}

.orch-handler-card span {
  margin-top: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.orch-field-tip {
  margin-top: 4px;
  font-size: 10.5px;
  line-height: 1.5;
  color: var(--fa-text-3);
}

.orch-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin: 14px 0;
}

.orch-stats > div {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 9px 10px;
  background: var(--fa-surface-2);
  border: 1px solid var(--fa-border);
  border-radius: 9px;
}

.orch-stats span {
  font-size: 10px;
  color: var(--fa-text-3);
}

.orch-stats strong {
  font-size: 14px;
  font-weight: 650;
  color: var(--fa-text-1);
}

.orch-tips {
  padding: 11px 12px;
  background: var(--fa-surface-2);
  border: 1px dashed var(--fa-border);
  border-radius: 10px;
}

.orch-tips > strong {
  font-size: 11.5px;
  color: var(--fa-text-2);
}

.orch-tips ol {
  padding-left: 16px;
  margin: 6px 0 0;
  font-size: 10.5px;
  line-height: 1.7;
  color: var(--fa-text-3);
}

.orch-run {
  display: flex;
  flex: none;
  flex-direction: column;
  gap: 8px;
  height: 228px;
  min-height: 0;
  padding: 10px 14px 12px;
  background: var(--fa-surface);
  border-radius: 14px;
}

.orch-run__head {
  display: flex;
  flex: none;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.orch-run__head > div {
  display: flex;
  gap: 8px;
  align-items: center;
}

.orch-run__head strong {
  font-size: 12.5px;
  color: var(--fa-text-1);
}

.orch-run__head span {
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.orch-run__running {
  display: flex;
  flex: 1;
  gap: 8px;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  color: var(--el-color-primary);
}

.orch-run__chips {
  display: flex;
  flex: none;
  flex-wrap: wrap;
  gap: 5px;
}

.orch-run__chip {
  display: inline-flex;
  gap: 5px;
  align-items: center;
  padding: 3px 8px;
  font-size: 10.5px;
  color: var(--fa-text-2);
  cursor: pointer;
  background: var(--fa-surface-2);
  border: 1px solid var(--fa-border);
  border-radius: 999px;
}

.orch-run__chip span {
  width: 6px;
  height: 6px;
  background: var(--fa-border);
  border-radius: 50%;
}

.orch-run__chip em {
  font-style: normal;
  color: var(--fa-text-3);
}

.orch-run__chip.is-success span {
  background: var(--el-color-success);
}

.orch-run__chip.is-failed span {
  background: var(--el-color-danger);
}

.orch-run__chip.is-skipped span {
  background: var(--fa-border);
}

.orch-run__chip.is-active {
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-color: color-mix(in srgb, var(--el-color-primary) 32%, transparent);
}

.orch-run__chip.is-log {
  margin-left: auto;
}

.orch-run__output {
  flex: 1;
  min-height: 0;
  padding: 9px 11px;
  margin: 0;
  overflow: auto;
  font-family: var(--fa-font-mono);
  font-size: 11px;
  line-height: 1.65;
  color: var(--fa-terminal-fg);
  white-space: pre-wrap;
  background: var(--fa-terminal-bg);
  border-radius: 9px;
}

.orch-run__error {
  display: flex;
  flex: 1;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  color: var(--el-color-danger);
}

@media (width <= 1200px) {
  .orch-palette {
    width: 236px;
  }

  .orch-config {
    width: 304px;
  }

  .orch-flow__select {
    width: 170px;
  }
}

@media (width <= 900px) {
  .orch {
    height: auto;
    overflow: visible;
  }

  .orch-body {
    flex-direction: column;
    overflow: visible;
  }

  .orch-palette,
  .orch-config {
    width: auto;
  }

  .orch-canvas {
    min-height: 460px;
  }

  .orch-run {
    height: 260px;
  }
}
</style>

<!-- 暗色主题：编排页所有面板/文字跟随 Element 变量，避免白页面在暗色应用里形成暗灰边距 -->
<style lang="scss">
html.dark {
  .orch {
    color: var(--el-text-color-primary);
    background: var(--el-bg-color-page);
  }

  .orch-top,
  .orch-palette,
  .orch-config,
  .orch-run {
    background: var(--el-bg-color);
  }

  .orch-canvas {
    background: var(--el-bg-color-page);
  }

  .orch-brand__text h1,
  .orch-flow__name,
  .orch-panel-head strong,
  .orch-config__node strong,
  .orch-palette__copy strong,
  .orch-stats strong,
  .orch-tips > strong,
  .orch-handler-card strong,
  .orch-run__head strong {
    color: var(--el-text-color-primary);
  }

  .orch-brand__text p,
  .orch-flow__version,
  .orch-panel-head span,
  .orch-palette__title,
  .orch-palette__copy em,
  .orch-palette__tip,
  .orch-canvas__empty,
  .orch-config__node span,
  .orch-field-tip,
  .orch-stats span,
  .orch-tips ol,
  .orch-handler-card span,
  .orch-run__head span,
  .orch-run__chip em {
    color: var(--el-text-color-secondary);
  }

  .orch-palette__item,
  .orch-handler-card,
  .orch-canvas__meta {
    background: var(--el-bg-color);
    border-color: var(--el-border-color-lighter);
  }

  .orch-palette__item:hover {
    border-color: var(--el-color-primary-light-5);
  }

  .orch-palette__icon,
  .orch-config__icon,
  .orch-handler-card > svg {
    color: var(--el-color-primary);
    background: var(--el-color-primary-light-9);
  }

  .orch-palette__item.is-start .orch-palette__icon,
  .orch-config__icon.is-start {
    color: var(--el-color-success);
    background: var(--el-color-success-light-9);
  }

  .orch-palette__item.is-condition .orch-palette__icon,
  .orch-config__icon.is-condition {
    color: var(--el-color-warning);
    background: var(--el-color-warning-light-9);
  }

  .orch-palette__item.is-end .orch-palette__icon,
  .orch-config__icon.is-end {
    color: var(--el-text-color-secondary);
    background: var(--el-fill-color);
  }

  .orch-palette__tip,
  .orch-stats > div,
  .orch-tips {
    background: var(--el-fill-color-lighter);
    border-color: var(--el-border-color-lighter);
  }

  .orch-canvas__hint {
    color: var(--el-color-primary);
    background: var(--el-color-primary-light-9);
    border-color: var(--el-color-primary-light-8);
  }

  .orch-canvas__meta {
    color: var(--el-text-color-secondary);
    border-color: var(--el-border-color-lighter);
  }

  .orch-canvas__meta strong {
    color: var(--el-text-color-primary);
  }

  .orch-canvas__meta i {
    background: var(--el-border-color);
  }

  .orch-run__chip {
    color: var(--el-text-color-regular);
    background: var(--el-fill-color-lighter);
    border-color: var(--el-border-color-lighter);
  }

  .orch-run__chip.is-active {
    color: var(--el-color-primary);
    background: var(--el-color-primary-light-9);
    border-color: var(--el-color-primary-light-7);
  }

  .onode__icon {
    color: var(--el-color-primary);
    background: var(--el-color-primary-light-9);
  }

  .onode.is-start .onode__icon {
    color: var(--el-color-success);
    background: var(--el-color-success-light-9);
  }

  .onode.is-condition .onode__icon {
    color: var(--el-color-warning);
    background: var(--el-color-warning-light-9);
  }

  .onode.is-end .onode__icon {
    color: var(--el-text-color-secondary);
    background: var(--el-fill-color);
  }

  .onode.is-condition .onode__detail {
    color: var(--el-color-warning);
    background: var(--el-color-warning-light-9);
  }

  .onode.status-failed {
    background: var(--el-color-danger-light-9);
  }
}
</style>
