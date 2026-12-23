<template>
  <section
    class="orch-canvas"
    @dragover.prevent="emit('drag-over', $event)"
    @drop.prevent="emit('drop', $event)"
  >
    <VueFlow
      :id="storeId"
      v-model:nodes="nodes"
      v-model:edges="edges"
      class="orch-flow__canvas"
      :node-types="nodeTypes"
      :default-edge-options="defaultEdgeOptions"
      :default-viewport="{ x: 0, y: 0, zoom: 0.9 }"
      :min-zoom="0.25"
      :max-zoom="1.8"
      :fit-view-on-init="false"
      :delete-key-code="['Delete', 'Backspace']"
      :snap-to-grid="true"
      :snap-grid="[12, 12]"
      :is-valid-connection="isValidConnection"
      @node-click="emit('node-click', $event)"
      @pane-click="emit('pane-click')"
      @connect="emit('connect', $event)"
      @connect-start="emit('connect-start')"
      @connect-end="emit('connect-end')"
      @node-drag-start="emit('node-drag-start')"
      @node-drag-stop="emit('node-drag-stop')"
      @nodes-initialized="emit('nodes-initialized')"
    >
      <Background pattern-color="var(--el-border-color-lighter)" :gap="24" />
      <MiniMap
        v-if="showMinimap"
        class="orch-canvas__minimap"
        position="bottom-right"
        :width="168"
        :height="104"
        :pannable="true"
        :zoomable="true"
        :node-color="minimapNodeColor"
        node-stroke-color="var(--el-bg-color)"
        :node-stroke-width="2"
        :node-border-radius="4"
        mask-color="color-mix(in srgb, var(--el-color-primary) 6%, transparent)"
        mask-stroke-color="var(--el-color-primary)"
        :mask-stroke-width="1"
        :aria-label="t('workflowWorkbench.minimapAria')"
      />
      <Controls
        class="orch-canvas__controls"
        position="bottom-left"
        :fit-view-params="FIT_VIEW_OPTIONS"
      >
        <template #control-zoom-in>
          <ControlButton
            class="vue-flow__controls-zoomin orch-canvas__control"
            :disabled="!canZoomIn"
            :aria-label="t('workflowWorkbench.zoomIn')"
            :title="t('workflowWorkbench.zoomIn')"
            @click="zoomIn"
          >
            <FaSvgIcon icon="ri:zoom-in-line" />
          </ControlButton>
        </template>
        <template #control-zoom-out>
          <ControlButton
            class="vue-flow__controls-zoomout orch-canvas__control"
            :disabled="!canZoomOut"
            :aria-label="t('workflowWorkbench.zoomOut')"
            :title="t('workflowWorkbench.zoomOut')"
            @click="zoomOut"
          >
            <FaSvgIcon icon="ri:zoom-out-line" />
          </ControlButton>
        </template>
        <template #control-fit-view>
          <ControlButton
            class="vue-flow__controls-fitview orch-canvas__control"
            :aria-label="t('workflowWorkbench.fitView')"
            :title="t('workflowWorkbench.fitView')"
            @click="fitCanvas"
          >
            <FaSvgIcon icon="ri:fullscreen-line" />
          </ControlButton>
        </template>
        <template #control-interactive>
          <ControlButton
            class="vue-flow__controls-interactive orch-canvas__control"
            :aria-label="
              isInteractive
                ? t('workflowWorkbench.lockCanvas')
                : t('workflowWorkbench.unlockCanvas')
            "
            :title="
              isInteractive
                ? t('workflowWorkbench.lockCanvas')
                : t('workflowWorkbench.unlockCanvas')
            "
            @click="toggleInteraction"
          >
            <FaSvgIcon :icon="isInteractive ? 'ri:lock-unlock-line' : 'ri:lock-line'" />
          </ControlButton>
        </template>
      </Controls>
      <Panel position="top-left" class="orch-canvas__meta">
        <span
          ><strong>{{ nodes.length }}</strong> {{ t("workflowWorkbench.nodesLabel") }}</span
        >
        <i />
        <span
          ><strong>{{ edges.length }}</strong> {{ t("workflowWorkbench.edgesLabel") }}</span
        >
        <template v-if="lastRunTag">
          <i />
          <span :class="`is-${lastRunTag.type}`">{{ lastRunTag.label }}</span>
        </template>
      </Panel>
      <Panel
        position="top-right"
        class="orch-canvas__hint"
        :class="{ 'is-error': connectionHint }"
        role="status"
        aria-live="polite"
      >
        <FaSvgIcon :icon="connectionHint ? 'ri:error-warning-line' : 'ri:information-line'" />
        {{ connectionHint || t("workflowWorkbench.connectionHint") }}
      </Panel>
    </VueFlow>

    <div v-if="!nodes.length" class="orch-canvas__empty">
      <span><FaSvgIcon icon="ri:node-tree" /></span>
      <strong>{{ t("workflowWorkbench.emptyTitle") }}</strong>
      <p>{{ t("workflowWorkbench.emptyHint") }}</p>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, markRaw } from "vue";
import { useI18n } from "vue-i18n";
import { Background } from "@vue-flow/background";
import { ControlButton, Controls } from "@vue-flow/controls";
import { MarkerType, Panel, useVueFlow, VueFlow } from "@vue-flow/core";
import type { Connection, NodeMouseEvent, NodeTypesObject } from "@vue-flow/core";
import { MiniMap } from "@vue-flow/minimap";
import "@vue-flow/core/dist/style.css";
import "@vue-flow/core/dist/theme-default.css";
import "@vue-flow/controls/dist/style.css";
import "@vue-flow/minimap/dist/style.css";
import OrchestrationNode from "./OrchestrationNode.vue";
import { FIT_VIEW_OPTIONS } from "./helpers";
import type { OrchEdge, OrchNode } from "./types";

defineOptions({ name: "OrchestrationCanvas" });

const props = withDefaults(
  defineProps<{
    storeId: string;
    lastRunTag: { label: string; type: string } | null;
    showMinimap?: boolean;
    connectionHint?: string;
    isValidConnection?: (connection: Connection) => boolean;
  }>(),
  {
    showMinimap: false,
    connectionHint: "",
    isValidConnection: () => true,
  }
);

const nodes = defineModel<OrchNode[]>("nodes", { required: true });
const edges = defineModel<OrchEdge[]>("edges", { required: true });

const emit = defineEmits<{
  "node-click": [event: NodeMouseEvent];
  "pane-click": [];
  connect: [connection: Connection];
  "connect-start": [];
  "connect-end": [];
  "node-drag-start": [];
  "node-drag-stop": [];
  "nodes-initialized": [];
  "drag-over": [event: DragEvent];
  drop: [event: DragEvent];
}>();

const { t } = useI18n();
const flow = useVueFlow(props.storeId);
const canZoomIn = computed(() => flow.viewport.value.zoom < flow.maxZoom.value);
const canZoomOut = computed(() => flow.viewport.value.zoom > flow.minZoom.value);
const isInteractive = computed(
  () => flow.nodesDraggable.value || flow.nodesConnectable.value || flow.elementsSelectable.value
);

const nodeTypes = markRaw({
  start: OrchestrationNode,
  handler: OrchestrationNode,
  condition: OrchestrationNode,
  approval: OrchestrationNode,
  end: OrchestrationNode,
}) as unknown as NodeTypesObject;

const defaultEdgeOptions = {
  type: "smoothstep",
  markerEnd: MarkerType.ArrowClosed,
  style: { stroke: "var(--el-text-color-placeholder)", strokeWidth: 2 },
};

function minimapNodeColor(node: { type?: string; data?: { status?: string } }) {
  if (node.data?.status === "success") return "var(--el-color-success)";
  if (node.data?.status === "failed") return "var(--el-color-danger)";
  if (node.data?.status === "running") return "var(--el-color-primary)";
  if (node.type === "condition" || node.type === "approval") return "var(--el-color-warning)";
  if (node.type === "start" || node.type === "handler") return "var(--el-color-success)";
  return "var(--el-color-primary)";
}

function zoomIn() {
  void flow.zoomIn();
}

function zoomOut() {
  void flow.zoomOut();
}

function fitCanvas() {
  void flow.fitView(FIT_VIEW_OPTIONS);
}

function toggleInteraction() {
  flow.setInteractive(!isInteractive.value);
}
</script>

<style scoped lang="scss">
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

.orch-canvas__controls {
  overflow: hidden;
  border-radius: 10px;
}

.orch-canvas__control {
  color: var(--fa-text-2);
  background: var(--fa-surface);
  border-bottom-color: var(--fa-border);
}

.orch-canvas__control:hover:not(:disabled) {
  color: var(--el-color-primary);
  background: var(--fa-surface-2);
}

.orch-canvas__minimap {
  overflow: hidden;
  background-color: var(--fa-surface);
  border: 1px solid var(--fa-border);
  border-radius: 10px;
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
  max-width: min(310px, calc(100vw - 48px));
  padding: 4px 9px;
  font-size: 10px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border: 1px solid color-mix(in srgb, var(--el-color-primary) 22%, transparent);
  border-radius: 999px;
}

.orch-canvas__hint.is-error {
  color: var(--el-color-danger);
  background: color-mix(in srgb, var(--el-color-danger) 10%, transparent);
  border-color: color-mix(in srgb, var(--el-color-danger) 24%, transparent);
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
</style>
