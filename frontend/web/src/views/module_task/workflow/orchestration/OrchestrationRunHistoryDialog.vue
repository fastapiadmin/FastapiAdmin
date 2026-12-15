<template>
  <FaDialog v-model="visible" :title="`运行记录 · ${orchestrationName || ''}`" size="xl">
    <div v-loading="loading" class="orch-runs">
      <FaEmptyState
        v-if="!items.length"
        icon="ri:history-line"
        title="暂无运行记录"
        description="运行一次流程后，记录会出现在这里。"
        compact
      />
      <div v-else class="orch-runs__body">
        <div class="orch-runs__list">
          <button
            v-for="item in items"
            :key="item.id"
            type="button"
            class="orch-run-item"
            :class="{ 'is-active': selected?.run_id === item.id }"
            @click="selectRun(item)"
          >
            <div class="orch-run-item__head">
              <strong>运行 #{{ item.id }}</strong>
              <FaStatusTag :type="statusMeta(item.status).type" :label="statusMeta(item.status).label" size="small" effect="light" />
            </div>
            <div class="orch-run-item__meta">
              <span>{{ formatTime(item.started_at) }}</span>
              <span>{{ item.duration_ms ?? 0 }} ms</span>
            </div>
            <div v-if="item.error" class="orch-run-item__error">{{ item.error }}</div>
          </button>
        </div>
        <div class="orch-runs__detail">
          <template v-if="selected">
            <div class="orch-runs__detail-head">
              <strong>运行 #{{ selected.run_id }}</strong>
              <FaStatusTag :type="statusMeta(selected.status).type" :label="statusMeta(selected.status).label" size="small" effect="light" />
              <span>{{ selected.duration_ms || 0 }} ms</span>
            </div>
            <div class="orch-runs__nodes">
              <span v-for="node in selected.nodes" :key="node.id" :class="`is-${node.status}`">
                {{ node.label }} · {{ node.status }}
              </span>
            </div>
            <pre class="orch-runs__logs">{{ selected.logs.join("\n") || selected.error || "暂无日志" }}</pre>
          </template>
          <div v-else class="orch-runs__placeholder">选择左侧运行记录查看详情</div>
        </div>
      </div>
    </div>
    <template #footer>
      <ElButton @click="load">刷新</ElButton>
      <ElButton type="primary" @click="visible = false">关闭</ElButton>
    </template>
  </FaDialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import dayjs from "dayjs";
import OrchestrationAPI, { type RunRecord, type RunStatus } from "@/api/module_task/orchestration";

defineOptions({ name: "OrchestrationRunHistoryDialog" });

const props = defineProps<{
  modelValue: boolean;
  orchestrationId: number | null;
  orchestrationName?: string | null;
}>();
const emit = defineEmits<{ "update:modelValue": [value: boolean] }>();

const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit("update:modelValue", value),
});
const loading = ref(false);
const items = ref<RunRecord[]>([]);
const selected = ref<RunStatus | null>(null);

function formatTime(value?: string | null) {
  if (!value) return "";
  const parsed = dayjs(value);
  return parsed.isValid() ? parsed.format("MM-DD HH:mm") : "";
}

function statusMeta(status: string) {
  if (status === "success") return { label: "成功", type: "success" as const };
  if (status === "failed") return { label: "失败", type: "danger" as const };
  if (status === "cancelled") return { label: "已取消", type: "info" as const };
  if (status === "running") return { label: "运行中", type: "warning" as const };
  return { label: "已运行", type: "info" as const };
}

async function load() {
  if (!props.orchestrationId) return;
  loading.value = true;
  selected.value = null;
  try {
    const res = await OrchestrationAPI.runs(props.orchestrationId, {
      page_no: 1,
      page_size: 20,
    });
    items.value = res.data.data.items;
  } finally {
    loading.value = false;
  }
}

async function selectRun(item: RunRecord) {
  try {
    const res = await OrchestrationAPI.runStatus(item.id);
    selected.value = res.data.data;
  } catch {
    selected.value = null;
  }
}

watch(
  () => props.modelValue,
  (value) => {
    if (value) void load();
  }
);
watch(
  () => props.orchestrationId,
  () => {
    if (props.modelValue) void load();
  }
);
</script>

<style scoped lang="scss">
.orch-runs {
  min-height: 280px;
}

.orch-runs__body {
  display: grid;
  grid-template-columns: minmax(220px, 0.8fr) minmax(0, 1.4fr);
  gap: 12px;
  min-height: 280px;
}

.orch-runs__list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 420px;
  overflow: auto;
}

.orch-run-item {
  display: block;
  width: 100%;
  padding: 9px 10px;
  text-align: left;
  cursor: pointer;
  background: var(--fa-surface-2);
  border: 1px solid var(--fa-border);
  border-radius: 9px;
}

.orch-run-item.is-active {
  background: color-mix(in srgb, var(--el-color-primary) 8%, transparent);
  border-color: color-mix(in srgb, var(--el-color-primary) 36%, transparent);
}

.orch-run-item__head,
.orch-runs__detail-head {
  display: flex;
  gap: 6px;
  align-items: center;
}

.orch-run-item__head strong,
.orch-runs__detail-head strong {
  font-size: 12px;
  color: var(--fa-text-1);
}

.orch-run-item__meta {
  display: flex;
  gap: 10px;
  margin-top: 5px;
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.orch-run-item__error {
  margin-top: 4px;
  overflow: hidden;
  font-size: 10.5px;
  color: var(--el-color-danger);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.orch-runs__detail {
  min-width: 0;
  padding: 10px 12px;
  background: var(--fa-surface-2);
  border: 1px solid var(--fa-border);
  border-radius: 9px;
}

.orch-runs__detail-head span {
  margin-left: auto;
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.orch-runs__nodes {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 10px 0;
}

.orch-runs__nodes span {
  padding: 3px 7px;
  font-size: 10.5px;
  color: var(--fa-text-2);
  background: var(--fa-surface);
  border: 1px solid var(--fa-border);
  border-radius: 999px;
}

.orch-runs__nodes span.is-success {
  color: var(--el-color-success);
}

.orch-runs__nodes span.is-failed {
  color: var(--el-color-danger);
}

.orch-runs__logs {
  min-height: 210px;
  padding: 9px 11px;
  margin: 0;
  overflow: auto;
  font-family: var(--fa-font-mono);
  font-size: 11px;
  line-height: 1.65;
  color: var(--fa-terminal-fg);
  white-space: pre-wrap;
  background: var(--fa-terminal-bg);
  border-radius: 8px;
}

.orch-runs__placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  font-size: 12px;
  color: var(--fa-text-3);
}
</style>
