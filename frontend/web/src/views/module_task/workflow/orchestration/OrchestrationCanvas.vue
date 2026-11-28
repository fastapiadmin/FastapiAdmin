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
      @node-click="emit('node-click', $event)"
      @pane-click="emit('pane-click')"
      @connect="emit('connect', $event)"
      @nodes-initialized="emit('nodes-initialized')"
    >
      <Background pattern-color="var(--el-border-color-lighter)" :gap="24" />
      <Controls position="bottom-left" />
      <Panel position="top-left" class="orch-canvas__meta">
        <span
          ><strong>{{ nodes.length }}</strong> 节点</span
        >
        <i />
        <span
          ><strong>{{ edges.length }}</strong> 连线</span
        >
        <template v-if="lastRunTag">
          <i />
          <span :class="`is-${lastRunTag.type}`">{{ lastRunTag.label }}</span>
        </template>
      </Panel>
      <Panel position="top-right" class="orch-canvas__hint">
        <FaSvgIcon icon="ri:information-line" />
        拖动节点调整位置，拖端点连线
      </Panel>
    </VueFlow>

    <div v-if="!nodes.length" class="orch-canvas__empty">
      <span><FaSvgIcon icon="ri:node-tree" /></span>
      <strong>从左侧拖入第一个节点</strong>
      <p>建议从「开始」节点起步，把任务串成一条可执行的链路。</p>
    </div>
  </section>
</template>

<script setup lang="ts">
import { markRaw } from "vue";
import { Background } from "@vue-flow/background";
import { Controls } from "@vue-flow/controls";
import { MarkerType, Panel, VueFlow } from "@vue-flow/core";
import type { Connection, NodeMouseEvent, NodeTypesObject } from "@vue-flow/core";
import "@vue-flow/core/dist/style.css";
import "@vue-flow/core/dist/theme-default.css";
import "@vue-flow/controls/dist/style.css";
import OrchestrationNode from "./OrchestrationNode.vue";
import type { OrchEdge, OrchNode } from "./types";

defineOptions({ name: "OrchestrationCanvas" });

defineProps<{
  storeId: string;
  lastRunTag: { label: string; type: string } | null;
}>();

const nodes = defineModel<OrchNode[]>("nodes", { required: true });
const edges = defineModel<OrchEdge[]>("edges", { required: true });

const emit = defineEmits<{
  "node-click": [event: NodeMouseEvent];
  "pane-click": [];
  connect: [connection: Connection];
  "nodes-initialized": [];
  "drag-over": [event: DragEvent];
  drop: [event: DragEvent];
}>();

const nodeTypes = markRaw({
  start: OrchestrationNode,
  handler: OrchestrationNode,
  condition: OrchestrationNode,
  end: OrchestrationNode,
}) as unknown as NodeTypesObject;

const defaultEdgeOptions = {
  type: "smoothstep",
  markerEnd: MarkerType.ArrowClosed,
  style: { stroke: "#94a3b8", strokeWidth: 2 },
};
</script>

<style scoped lang="scss">
.orch-canvas {
  position: relative;
  flex: 1;
  min-width: 0;
  overflow: hidden;
  background: #fbfcff;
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
  color: #64748b;
  background: #fff;
  border: 1px solid #e7ebf3;
  border-radius: 999px;
}

.orch-canvas__meta strong {
  font-size: 11.5px;
  color: #0f172a;
}

.orch-canvas__meta i {
  width: 1px;
  height: 10px;
  background: #e2e8f0;
}

.orch-canvas__meta .is-success {
  color: #059669;
}

.orch-canvas__meta .is-danger {
  color: #dc2626;
}

.orch-canvas__hint {
  display: flex;
  gap: 5px;
  align-items: center;
  padding: 4px 9px;
  font-size: 10px;
  color: #6366f1;
  background: #eef2ff;
  border: 1px solid #e0e7ff;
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
  color: #94a3b8;
  pointer-events: none;
}

.orch-canvas__empty > span {
  display: grid;
  place-items: center;
  width: 54px;
  height: 54px;
  margin-bottom: 3px;
  font-size: 26px;
  color: #6366f1;
  background: #eef2ff;
  border-radius: 16px;
}

.orch-canvas__empty strong {
  font-size: 14px;
  color: #475569;
}

.orch-canvas__empty p {
  margin: 0;
  font-size: 11.5px;
}
</style>
