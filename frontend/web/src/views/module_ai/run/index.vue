<template>
  <FaTablePage v-model:show-search-bar="showSearchBar" :loading="loading" @refresh="load">
    <template #header-left>
      <ElButton
        v-hasPerm="['module_task:ai:workflow:query']"
        :loading="workflowRunsLoading"
        @click="openWorkflowRuns"
      >
        Workflow 运行
      </ElButton>
      <ElButton
        v-hasPerm="['module_task:ai:chat:create']"
        type="primary"
        :loading="pendingLoading"
        @click="openPending"
      >
        待确认
        <ElTag
          v-if="pending.length + pendingTools.length + pendingWorkflows.length"
          size="small"
          type="danger"
          effect="dark"
          class="ml-1"
        >
          {{ pending.length + pendingTools.length + pendingWorkflows.length }}
        </ElTag>
      </ElButton>
    </template>

    <template #search>
      <FaSearchBar
        v-show="showSearchBar"
        v-model="searchForm"
        :items="searchItems"
        :is-expand="false"
        :show-expand="false"
        :show-reset="true"
        :show-search="true"
        :disabled-search="false"
        @search="handleSearch"
        @reset="handleReset"
      />
    </template>

    <FaTable
      :loading="loading"
      :data="items"
      :columns="columns"
      :pagination="pagination"
      @pagination:size-change="onSizeChange"
      @pagination:current-change="onPageChange"
    >
      <template #empty>
        <FaEmptyState
          icon="ri:route-line"
          title="暂无 AI 运行记录"
          description="完成一次 AI 对话或团队运行后，这里会出现 trace。"
        />
      </template>
      <template #actions="{ row }">
        <ElTooltip content="查看轨迹" placement="top">
          <FaButtonTable type="view" aria-label="查看轨迹" @click="openDetail(row)" />
        </ElTooltip>
      </template>
    </FaTable>

    <template #dialogs>
      <FaDialog v-model="pendingVisible" title="AI 待确认操作" size="lg">
        <div v-loading="pendingLoading">
          <FaEmptyState
            v-if="!pending.length"
            icon="ri:checkbox-circle-line"
            title="暂无待确认操作"
            compact
          />
          <template v-if="pending.length">
            <ElDivider content-position="left">HITL 跟进</ElDivider>
            <div v-for="item in pending" :key="item.run_id" class="pending-item">
              <div class="pending-item__head">
                <strong>{{ item.summary }}</strong>
                <ElTag size="small" type="warning">{{ item.risk }}</ElTag>
              </div>
              <div v-if="item.anomalies?.length" class="pending-item__list">
                异常：{{ item.anomalies.join("；") }}
              </div>
              <div v-if="item.actions?.length" class="pending-item__list">
                建议：{{ item.actions.join("；") }}
              </div>
              <div class="pending-item__foot">
                <span>{{ item.confirmation_message || "是否继续执行？" }}</span>
                <ElButton type="primary" size="small" @click="confirmPending(item.run_id)">
                  确认执行
                </ElButton>
              </div>
            </div>
          </template>
          <template v-if="pendingWorkflows.length">
            <ElDivider content-position="left">Workflow 暂停</ElDivider>
            <div
              v-for="item in pendingWorkflows"
              :key="item.run_id || item.workflow_code"
              class="pending-item"
            >
              <div class="pending-item__head">
                <strong>{{ item.workflow_name }}</strong>
                <ElTag size="small" type="warning">暂停</ElTag>
              </div>
              <div class="pending-item__list">{{ item.workflow_code }}</div>
              <div class="pending-item__foot">
                <span>{{ item.requirements?.[0]?.confirmation_message || "是否继续执行？" }}</span>
                <ElButton type="primary" size="small" @click="confirmWorkflowPending(item)">
                  确认执行
                </ElButton>
              </div>
            </div>
          </template>
          <template v-if="pendingTools.length">
            <ElDivider content-position="left">AI 写操作</ElDivider>
            <div v-for="item in pendingTools" :key="item.confirmation_id" class="pending-item">
              <div class="pending-item__head">
                <strong>{{ item.summary || item.tool_name }}</strong>
                <ElTag size="small" type="info">写操作</ElTag>
              </div>
              <div class="pending-item__list">{{ item.tool_name }}</div>
              <div class="pending-item__foot">
                <span>确认后才会真正执行</span>
                <ElButton
                  type="primary"
                  size="small"
                  @click="confirmToolPending(item.confirmation_id)"
                >
                  确认执行
                </ElButton>
              </div>
            </div>
          </template>
        </div>
        <template #footer>
          <ElButton @click="pendingVisible = false">关闭</ElButton>
        </template>
      </FaDialog>

      <FaDialog v-model="workflowRunVisible" title="Workflow 运行记录" size="xl">
        <ElTable v-loading="workflowRunsLoading" :data="workflowRuns" size="small" stripe>
          <ElTableColumn type="expand">
            <template #default="{ row }">
              <div class="workflow-steps">
                <div v-for="step in row.steps || []" :key="step.step" class="workflow-step">
                  <ElTag size="small" effect="plain">{{ step.status }}</ElTag>
                  <strong>步骤 {{ step.step }} · {{ step.team_code }}</strong>
                  <span>尝试 {{ step.attempts }} 次</span>
                  <div v-if="step.error" class="text-(--el-color-danger)">{{ step.error }}</div>
                  <pre v-if="step.content">{{ step.content }}</pre>
                </div>
              </div>
            </template>
          </ElTableColumn>
          <ElTableColumn prop="workflow_name" label="Workflow" min-width="150" />
          <ElTableColumn prop="workflow_code" label="编码" min-width="130" />
          <ElTableColumn label="状态" width="90">
            <template #default="{ row }">
              <ElTag size="small" :type="runStatusType(row.status)">{{ row.status }}</ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn label="耗时" width="100">
            <template #default="{ row }">{{ row.duration_ms }}ms</template>
          </ElTableColumn>
          <ElTableColumn prop="created_time" label="时间" min-width="170" />
        </ElTable>
        <template #footer>
          <ElButton @click="workflowRunVisible = false">关闭</ElButton>
        </template>
      </FaDialog>

      <FaDialog v-model="detailVisible" title="AI 运行轨迹" size="xl">
        <div v-loading="detailLoading">
          <FaDescriptions
            v-if="detail?.trace"
            :column="2"
            :span="1"
            :data="detail.trace"
            :items="traceItems"
          />
          <ElDivider content-position="left">Span 调用链</ElDivider>
          <ElScrollbar max-height="52vh">
            <div v-for="span in detail?.spans || []" :key="span.span_id" class="run-span">
              <div class="run-span__head">
                <ElTag size="small" effect="plain">{{ span.span_kind || "SPAN" }}</ElTag>
                <strong>{{ span.name }}</strong>
                <span>{{ span.duration_ms }}ms</span>
              </div>
              <pre v-if="span.attributes?.['output.value']">{{
                shortValue(span.attributes["output.value"])
              }}</pre>
            </div>
          </ElScrollbar>
        </div>
        <template #footer>
          <ElButton @click="detailVisible = false">关闭</ElButton>
        </template>
      </FaDialog>
    </template>
  </FaTablePage>
</template>

<script setup lang="ts">
import { ElMessage } from "element-plus";
import AiChatAPI, {
  type AiOpsFollowupPending,
  type AiSpan,
  type AiToolPending,
  type AiTrace,
  type AiWorkflowPending,
} from "@/api/module_ai/chat";
import ManagementAPI, { type AiWorkflowRun } from "@/api/module_ai/management";
import type { ColumnOption } from "@/types/component";
import type { SearchFormItem } from "@/components/forms/fa-search-bar/index.vue";

defineOptions({ name: "AiRunLogPage" });

const showSearchBar = ref(true);
const loading = ref(false);
const detailLoading = ref(false);
const detailVisible = ref(false);
const items = ref<AiTrace[]>([]);
const detail = ref<{ trace: AiTrace; spans: AiSpan[] } | null>(null);
const pending = ref<AiOpsFollowupPending[]>([]);
const pendingTools = ref<AiToolPending[]>([]);
const pendingWorkflows = ref<AiWorkflowPending[]>([]);
const pendingVisible = ref(false);
const pendingLoading = ref(false);
const workflowRuns = ref<AiWorkflowRun[]>([]);
const workflowRunsLoading = ref(false);
const workflowRunVisible = ref(false);
const searchForm = ref<{ session_id?: string }>({});
const pageNo = ref(1);
const pageSize = ref(20);
const total = ref(0);

const searchItems: SearchFormItem[] = [
  {
    label: "会话 ID",
    key: "session_id",
    type: "input",
    placeholder: "按会话 ID 筛选",
    span: 8,
  },
];

const pagination = computed(() => ({
  current: pageNo.value,
  size: pageSize.value,
  total: total.value,
}));

const traceItems = [
  { label: "Trace", prop: "trace_id" },
  { label: "状态", prop: "status" },
  { label: "耗时", prop: "duration_ms" },
  { label: "Span 数", prop: "total_spans" },
  { label: "开始时间", prop: "start_time" },
  { label: "会话", prop: "session_id" },
];

const columns: ColumnOption[] = [
  { prop: "name", label: "运行名称", minWidth: 180, showOverflowTooltip: true },
  {
    prop: "status",
    label: "状态",
    width: 90,
    status: { OK: { type: "success", text: "成功" }, ERROR: { type: "danger", text: "失败" } },
  },
  { prop: "duration_ms", label: "耗时", width: 110, formatter: (row) => `${row.duration_ms}ms` },
  { prop: "total_spans", label: "Span 数", width: 100 },
  { prop: "start_time", label: "开始时间", minWidth: 180 },
  {
    prop: "actions",
    label: "操作",
    width: 84,
    useSlot: true,
    slotName: "actions",
    fixed: "right",
  },
];

async function loadPending() {
  pendingLoading.value = true;
  try {
    const res = await AiChatAPI.getPendingApprovals();
    pending.value = res.data.data?.hitl || [];
    pendingTools.value = res.data.data?.tools || [];
    pendingWorkflows.value = res.data.data?.workflows || [];
  } catch {
    pending.value = [];
    pendingTools.value = [];
    pendingWorkflows.value = [];
  } finally {
    pendingLoading.value = false;
  }
}

async function openWorkflowRuns() {
  workflowRunVisible.value = true;
  workflowRunsLoading.value = true;
  try {
    const res = await ManagementAPI.listWorkflowRuns({ page_no: 1, page_size: 20 });
    workflowRuns.value = res.data.data?.items || [];
  } catch {
    workflowRuns.value = [];
  } finally {
    workflowRunsLoading.value = false;
  }
}

function runStatusType(status: string) {
  return status === "success"
    ? "success"
    : status === "partial"
      ? "warning"
      : status === "failed"
        ? "danger"
        : "info";
}

function openPending() {
  pendingVisible.value = true;
  void loadPending();
}

async function confirmPending(runId: string) {
  try {
    await AiChatAPI.confirmOpsFollowup(runId);
    ElMessage.success("已确认执行");
    await loadPending();
    await load();
  } catch {
    ElMessage.error("确认失败，可能已过期或不属于当前用户");
  }
}

async function confirmWorkflowPending(item: AiWorkflowPending) {
  const stepId = item.requirements?.[0]?.step_id;
  if (!item.workflow_id || !item.run_id || !item.session_id || !stepId) {
    ElMessage.error("暂停状态不完整，无法恢复");
    return;
  }
  try {
    await ManagementAPI.resumeWorkflow(item.workflow_id, {
      run_id: item.run_id,
      session_id: item.session_id,
      step_id: stepId,
      confirmed: true,
    });
    ElMessage.success("Workflow 已恢复");
    await loadPending();
    await load();
  } catch {
    ElMessage.error("恢复失败，可能已过期");
  }
}

async function confirmToolPending(confirmationId: string) {
  try {
    await AiChatAPI.confirmTool(confirmationId);
    ElMessage.success("写操作已执行");
    await loadPending();
    await load();
  } catch {
    ElMessage.error("确认失败，可能已过期或不属于当前用户");
  }
}

async function load() {
  loading.value = true;
  try {
    const res = await AiChatAPI.listTraces({
      session_id: searchForm.value.session_id,
      page: pageNo.value,
      page_size: pageSize.value,
    });
    items.value = res.data.data?.items || [];
    total.value = res.data.data?.total || 0;
  } catch {
    items.value = [];
    total.value = 0;
  } finally {
    loading.value = false;
  }
}

function handleSearch() {
  pageNo.value = 1;
  void load();
}

function handleReset() {
  searchForm.value = {};
  pageNo.value = 1;
  void load();
}

function onPageChange(page: number) {
  pageNo.value = page;
  void load();
}

function onSizeChange(size: number) {
  pageSize.value = size;
  pageNo.value = 1;
  void load();
}

async function openDetail(row: AiTrace) {
  detailVisible.value = true;
  detailLoading.value = true;
  detail.value = null;
  try {
    const res = await AiChatAPI.getTraceDetail(row.trace_id);
    detail.value = res.data.data || null;
  } finally {
    detailLoading.value = false;
  }
}

function shortValue(value: unknown) {
  return String(value || "").slice(0, 2000);
}

onMounted(() => {
  void load();
  void loadPending();
});
</script>

<style lang="scss" scoped>
.workflow-steps {
  padding: 8px 16px;
}

.workflow-step {
  padding: 8px;
  margin-bottom: 6px;
  font-size: 12px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
}

.workflow-step strong {
  margin: 0 8px;
}

.workflow-step pre {
  max-height: 160px;
  padding: 8px;
  margin: 6px 0 0;
  overflow: auto;
  white-space: pre-wrap;
  background: var(--el-fill-color-lighter);
  border-radius: 4px;
}

.pending-item {
  padding: 12px;
  margin-bottom: 10px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}

.pending-item__head,
.pending-item__foot {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.pending-item__head strong {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
}

.pending-item__list {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

.pending-item__foot {
  margin-top: 10px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.run-span {
  padding: 9px 12px;
  margin-bottom: 8px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}

.run-span__head {
  display: flex;
  gap: 10px;
  align-items: center;
  font-size: 12px;
}

.run-span__head strong {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.run-span__head span {
  color: var(--el-text-color-secondary);
}

.run-span pre {
  max-height: 180px;
  padding: 8px;
  margin: 8px 0 0;
  overflow: auto;
  font-size: 11px;
  line-height: 1.6;
  white-space: pre-wrap;
  background: var(--el-fill-color-lighter);
  border-radius: 6px;
}
</style>
