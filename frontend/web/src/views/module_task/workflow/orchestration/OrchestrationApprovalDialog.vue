<template>
  <FaDialog v-model="visible" title="待审批流程" size="lg">
    <div v-loading="loading" class="orch-approvals">
      <FaEmptyState
        v-if="!items.length"
        icon="ri:checkbox-circle-line"
        title="暂无待审批流程"
        description="包含人工审批节点的运行会出现在这里。"
        compact
      />
      <div v-for="item in items" :key="item.run_id" class="orch-approval">
        <div class="orch-approval__head">
          <strong>{{ item.orchestration_name }}</strong>
          <FaStatusTag type="warning" label="待审批" size="small" effect="light" />
          <span>{{ formatTime(item.started_at) }}</span>
        </div>
        <div class="orch-approval__node">
          <FaSvgIcon icon="ri:user-follow-line" />
          <span>{{ item.label || "人工审批" }}</span>
        </div>
        <p>{{ item.description || "该节点正在等待审批，通过后流程继续执行。" }}</p>
        <div class="orch-approval__meta">
          <span>运行 #{{ item.run_id }}</span>
          <ElTooltip :content="item.dbos_workflow_id" placement="top">
            <span>workflow {{ item.dbos_workflow_id.slice(0, 8) }}</span>
          </ElTooltip>
          <span>超时 {{ item.timeout_seconds || 3600 }}s</span>
        </div>
        <ElInput
          v-model="comments[item.run_id]"
          size="small"
          maxlength="500"
          placeholder="审批意见（可选）"
          class="orch-approval__comment"
        />
        <div class="orch-approval__actions">
          <ElButton
            v-hasPerm="['module_task:workflow:execute']"
            type="primary"
            size="small"
            :loading="acting === item.run_id"
            @click="decide(item, true)"
          >
            通过
          </ElButton>
          <ElButton
            v-hasPerm="['module_task:workflow:execute']"
            type="danger"
            plain
            size="small"
            :loading="acting === item.run_id"
            @click="decide(item, false)"
          >
            拒绝
          </ElButton>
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
import { computed, reactive, ref, watch } from "vue";
import dayjs from "dayjs";
import { ElMessage } from "element-plus";
import OrchestrationAPI, { type PendingApproval } from "@/api/module_task/orchestration";

defineOptions({ name: "OrchestrationApprovalDialog" });

const props = defineProps<{ modelValue: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: boolean] }>();

const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit("update:modelValue", value),
});
const loading = ref(false);
const acting = ref<number | null>(null);
const items = ref<PendingApproval[]>([]);
const comments = reactive<Record<number, string>>({});

function formatTime(value?: string | null) {
  if (!value) return "";
  const parsed = dayjs(value);
  return parsed.isValid() ? parsed.format("MM-DD HH:mm") : "";
}

async function load() {
  loading.value = true;
  try {
    const res = await OrchestrationAPI.pendingApprovals();
    items.value = res.data.data;
  } finally {
    loading.value = false;
  }
}

async function decide(item: PendingApproval, approved: boolean) {
  if (acting.value) return;
  acting.value = item.run_id;
  try {
    await OrchestrationAPI.approve(item.dbos_workflow_id, {
      node_id: item.node_id,
      approved,
      comment: comments[item.run_id]?.trim() || null,
    });
    ElMessage.success(approved ? "已提交通过" : "已提交拒绝");
    await load();
  } finally {
    acting.value = null;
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
.orch-approvals {
  min-height: 180px;
}

.orch-approval {
  padding: 12px 14px;
  margin-bottom: 10px;
  background: var(--fa-surface-2);
  border: 1px solid var(--fa-border);
  border-radius: 10px;
}

.orch-approval__head {
  display: flex;
  gap: 8px;
  align-items: center;
}

.orch-approval__head strong {
  font-size: 13px;
  color: var(--fa-text-1);
}

.orch-approval__head span {
  margin-left: auto;
  font-size: 11px;
  color: var(--fa-text-3);
}

.orch-approval__node {
  display: flex;
  gap: 6px;
  align-items: center;
  margin-top: 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--el-color-warning);
}

.orch-approval p {
  margin: 6px 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--fa-text-2);
}

.orch-approval__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.orch-approval__comment {
  margin-top: 8px;
}

.orch-approval__actions {
  display: flex;
  gap: 6px;
  justify-content: flex-end;
  margin-top: 8px;
}
</style>
