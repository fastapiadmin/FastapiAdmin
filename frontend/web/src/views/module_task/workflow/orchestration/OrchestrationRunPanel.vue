<template>
  <section class="orch-run">
    <header class="orch-run__head">
      <div>
        <strong>运行结果</strong>
        <FaStatusTag
          :type="statusMeta.type"
          :label="statusMeta.label"
          size="small"
          effect="light"
        />
        <span v-if="result">{{ result.duration_ms }} ms</span>
      </div>
      <ElButton link :icon="Close" @click="emit('close')">收起</ElButton>
    </header>

    <div v-if="running" class="orch-run__running">
      <ElIcon class="is-loading"><Loading /></ElIcon>
      正在执行编排…
    </div>
    <template v-else-if="result">
      <div class="orch-run__chips">
        <button
          v-for="item in result.nodes"
          :key="item.id"
          type="button"
          class="orch-run__chip"
          :class="[`is-${item.status}`, { 'is-active': focus === item.id && !logs }]"
          @click="emit('focus', item.id)"
        >
          <span />
          {{ item.label }}
          <em>{{ item.duration_ms }}ms</em>
        </button>
        <button
          type="button"
          class="orch-run__chip is-log"
          :class="{ 'is-active': logs }"
          @click="emit('show-logs')"
        >
          运行日志
        </button>
      </div>
      <pre class="orch-run__output">{{ logs ? result.logs.join("\n") : output }}</pre>
    </template>
    <div v-else class="orch-run__error">{{ error || "运行未产生结果" }}</div>
  </section>
</template>

<script setup lang="ts">
import { Close, Loading } from "@element-plus/icons-vue";
import type { RunResult } from "@/api/module_task/orchestration";
import type { RunStatusMeta } from "./types";

defineOptions({ name: "OrchestrationRunPanel" });

defineProps<{
  running: boolean;
  result: RunResult | null;
  focus: string;
  logs: boolean;
  error: string;
  output: string;
  statusMeta: RunStatusMeta;
}>();

const emit = defineEmits<{
  close: [];
  focus: [id: string];
  "show-logs": [];
}>();
</script>

<style scoped lang="scss">
.orch-run {
  display: flex;
  flex: none;
  flex-direction: column;
  gap: 8px;
  height: 228px;
  min-height: 0;
  padding: 10px 14px 12px;
  background: #fff;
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
  color: #0f172a;
}

.orch-run__head span {
  font-size: 10.5px;
  color: #94a3b8;
}

.orch-run__running {
  display: flex;
  flex: 1;
  gap: 8px;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  color: #6366f1;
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
  color: #475569;
  cursor: pointer;
  background: #f8fafc;
  border: 1px solid #e7ebf3;
  border-radius: 999px;
}

.orch-run__chip span {
  width: 6px;
  height: 6px;
  background: #cbd5e1;
  border-radius: 50%;
}

.orch-run__chip em {
  font-style: normal;
  color: #94a3b8;
}

.orch-run__chip.is-success span {
  background: #10b981;
}

.orch-run__chip.is-failed span {
  background: #ef4444;
}

.orch-run__chip.is-skipped span {
  background: #cbd5e1;
}

.orch-run__chip.is-active {
  color: #4f46e5;
  background: #eef2ff;
  border-color: #c7d2fe;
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
  color: #dbeafe;
  white-space: pre-wrap;
  background: #0f172a;
  border-radius: 9px;
}

.orch-run__error {
  display: flex;
  flex: 1;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  color: #dc2626;
}

.orch-flow__canvas :deep(.vue-flow__edge-path) {
  transition: stroke 0.2s ease;
}

.orch-flow__canvas :deep(.vue-flow__edge-text) {
  font-size: 10px;
  fill: #475569;
}

.orch-flow__canvas :deep(.vue-flow__edge-textbg) {
  fill: #fff;
}

.orch-flow__canvas :deep(.vue-flow__controls) {
  overflow: hidden;
  background: #fff;
  border: 1px solid #e7ebf3;
  border-radius: 10px;
}

.orch-flow__canvas :deep(.vue-flow__controls-button) {
  width: 28px;
  height: 28px;
  background: #fff;
  border-bottom: 1px solid #eef2f7;
}

.orch-flow__canvas :deep(.vue-flow__controls-button:hover) {
  background: #f8fafc;
}

.orch-flow__canvas :deep(.vue-flow__attribution) {
  display: none;
}

.orch-flow__canvas :deep(.vue-flow__panel) {
  margin: 10px;
}

.orch-flow__canvas :deep(.vue-flow__handle) {
  width: 9px;
  height: 9px;
  background: #fff;
  border: 2px solid #94a3b8;
}
</style>
