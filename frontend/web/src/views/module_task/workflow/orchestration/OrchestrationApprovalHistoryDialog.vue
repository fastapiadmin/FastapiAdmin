<template>
  <FaDialog v-model="visible" title="审批记录" size="lg">
    <div v-loading="loading" class="orch-history">
      <FaEmptyState
        v-if="!items.length"
        icon="ri:history-line"
        title="暂无审批记录"
        description="审批通过或拒绝后会在此留下记录。"
        compact
      />
      <div v-for="item in items" :key="item.id" class="orch-history__item">
        <div class="orch-history__head">
          <strong>{{ item.orchestration_name || "未命名编排" }} · {{ item.node_label || item.node_id }}</strong>
          <FaStatusTag
            :type="item.approved ? 'success' : 'danger'"
            :label="item.approved ? '通过' : '拒绝'"
            size="small"
            effect="light"
          />
          <span>{{ formatTime(item.decided_at) }}</span>
        </div>
        <p v-if="item.comment">{{ item.comment }}</p>
        <div class="orch-history__meta">
          <span>审批人：{{ item.operator_name || "—" }}</span>
          <span v-if="item.run_id">运行 #{{ item.run_id }}</span>
          <ElTooltip :content="item.dbos_workflow_id" placement="top">
            <span>workflow {{ item.dbos_workflow_id.slice(0, 8) }}</span>
          </ElTooltip>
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
import OrchestrationAPI, { type ApprovalRecord } from "@/api/module_task/orchestration";

defineOptions({ name: "OrchestrationApprovalHistoryDialog" });

const props = defineProps<{ modelValue: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: boolean] }>();

const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit("update:modelValue", value),
});
const loading = ref(false);
const items = ref<ApprovalRecord[]>([]);

function formatTime(value?: string | null) {
  if (!value) return "";
  const parsed = dayjs(value);
  return parsed.isValid() ? parsed.format("MM-DD HH:mm") : "";
}

async function load() {
  loading.value = true;
  try {
    const res = await OrchestrationAPI.approvalHistory({ page_no: 1, page_size: 30 });
    items.value = res.data.data.items;
  } finally {
    loading.value = false;
  }
}

watch(
  () => props.modelValue,
  (value) => {
    if (value) void load();
  }
);
</script>

<style scoped lang="scss">
.orch-history {
  min-height: 180px;
}

.orch-history__item {
  padding: 11px 13px;
  margin-bottom: 8px;
  background: var(--fa-surface-2);
  border: 1px solid var(--fa-border);
  border-radius: 9px;
}

.orch-history__head {
  display: flex;
  gap: 8px;
  align-items: center;
}

.orch-history__head strong {
  font-size: 12.5px;
  color: var(--fa-text-1);
}

.orch-history__head span {
  margin-left: auto;
  font-size: 11px;
  color: var(--fa-text-3);
}

.orch-history__item p {
  margin: 6px 0;
  font-size: 12px;
  color: var(--fa-text-2);
}

.orch-history__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 10.5px;
  color: var(--fa-text-3);
}
</style>
