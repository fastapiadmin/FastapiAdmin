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
        <ElTooltip v-if="result?.dbos_workflow_id" :content="result.dbos_workflow_id" placement="top">
          <span class="orch-run__workflow">DBOS workflow</span>
        </ElTooltip>
      </div>
      <ElButton
        v-if="running"
        link
        type="danger"
        :loading="cancelling"
        @click="emit('cancel')"
      >
        取消运行
      </ElButton>
      <ElButton link :icon="Close" @click="emit('close')">收起</ElButton>
    </header>

    <div v-if="running && pendingApproval" class="orch-run__approval">
      <div>
        <strong>{{ pendingApproval.label || "人工审批" }}</strong>
        <p>{{ pendingApproval.description || "该节点正在等待审批，通过后流程会继续执行。" }}</p>
      </div>
      <div class="orch-run__approval-actions">
        <ElButton
          v-hasPerm="['module_task:workflow:approve']"
          type="primary"
          size="small"
          :loading="approving"
          @click="emit('approve', true)"
        >
          通过
        </ElButton>
        <ElButton
          v-hasPerm="['module_task:workflow:approve']"
          type="danger"
          plain
          size="small"
          :loading="approving"
          @click="emit('approve', false)"
        >
          拒绝
        </ElButton>
      </div>
    </div>
    <div v-else-if="running" class="orch-run__running">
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
import type { ApprovalRequest, RunResult } from "@/api/module_task/orchestration";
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
  pendingApproval?: ApprovalRequest | null;
  approving?: boolean;
  cancelling?: boolean;
}>();

const emit = defineEmits<{
  close: [];
  focus: [id: string];
  "show-logs": [];
  approve: [approved: boolean];
  cancel: [];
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

.orch-run__workflow {
  color: var(--el-color-primary);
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

.orch-run__approval {
  display: flex;
  flex: 1;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px;
  background: color-mix(in srgb, var(--el-color-warning) 8%, transparent);
  border: 1px solid color-mix(in srgb, var(--el-color-warning) 28%, transparent);
  border-radius: 10px;
}

.orch-run__approval strong {
  font-size: 12.5px;
  color: var(--fa-text-1);
}

.orch-run__approval p {
  margin: 4px 0 0;
  font-size: 11px;
  color: var(--fa-text-2);
}

.orch-run__approval-actions {
  display: flex;
  flex: none;
  gap: 6px;
}

.orch-run__error {
  display: flex;
  flex: 1;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  color: var(--el-color-danger);
}
</style>
