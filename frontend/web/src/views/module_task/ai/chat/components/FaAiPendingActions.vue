<template>
  <div class="ai-pending" :class="{ 'is-embedded': embedded }">
    <ElBadge
      v-if="!embedded"
      :value="pendingTools.length + pendingHitl.length + pendingWorkflows.length"
      :hidden="!pendingTools.length && !pendingHitl.length && !pendingWorkflows.length"
      :max="9"
    >
      <ElButton text :icon="List" @click="openDrawer"> AI 操作 </ElButton>
    </ElBadge>

    <FaDrawer
      v-model="drawerVisible"
      :inline="embedded"
      title="待确认的 AI 操作"
      size="min(520px, 94vw)"
    >
      <div v-if="loading" class="ai-pending__state">加载中…</div>
      <div v-else-if="loadError" class="ai-pending__state">
        <ElAlert title="待确认操作加载失败" type="error" :closable="false" show-icon />
        <ElButton text type="primary" @click="loadPending">重试</ElButton>
      </div>
      <FaEmptyState
        v-else-if="!pendingTools.length && !pendingHitl.length && !pendingWorkflows.length"
        icon="ri:robot-2-line"
        title="暂无待确认操作"
        description="AI 发起写操作或 HITL 暂停后会显示在这里"
        compact
      />
      <div v-else class="ai-pending__list">
        <template v-if="pendingHitl.length">
          <ElDivider content-position="left">HITL 跟进</ElDivider>
          <div v-for="item in pendingHitl" :key="item.run_id" class="ai-pending__item">
            <div class="ai-pending__content">
              <strong>{{ item.summary }}</strong>
              <span>风险：{{ item.risk }}</span>
            </div>
            <ElButton
              type="primary"
              size="small"
              :loading="confirmingHitl === item.run_id"
              @click="confirmHitl(item)"
            >
              确认执行
            </ElButton>
          </div>
        </template>
        <template v-if="pendingWorkflows.length">
          <ElDivider content-position="left">Workflow 暂停</ElDivider>
          <div
            v-for="item in pendingWorkflows"
            :key="item.run_id || item.workflow_code"
            class="ai-pending__item"
          >
            <div class="ai-pending__content">
              <strong>{{ item.workflow_name }}</strong>
              <span>{{ item.requirements?.[0]?.confirmation_message || "等待确认" }}</span>
            </div>
            <ElButton type="primary" size="small" @click="confirmWorkflow(item)">
              确认执行
            </ElButton>
          </div>
        </template>
        <template v-if="pendingTools.length">
          <ElDivider content-position="left">AI 写操作</ElDivider>
          <div v-for="item in pendingTools" :key="item.confirmation_id" class="ai-pending__item">
            <div class="ai-pending__content">
              <strong>{{ item.summary || item.tool_name }}</strong>
              <span>{{ item.tool_name }}</span>
            </div>
            <ElButton
              type="primary"
              size="small"
              :loading="confirmingId === item.confirmation_id"
              @click="confirm(item)"
            >
              确认执行
            </ElButton>
          </div>
        </template>
      </div>
      <ElDivider class="ai-pending__divider">最近执行记录</ElDivider>
      <div class="ai-pending__filter">
        <ElSelect v-model="auditTool" size="small" placeholder="全部工具" clearable>
          <ElOption label="全部工具" value="" />
          <ElOption label="创建工单" value="create_ticket" />
          <ElOption label="更新工单状态" value="update_ticket_status" />
          <ElOption label="添加工单评论" value="add_ticket_comment" />
          <ElOption label="暂停定时任务" value="pause_scheduled_job" />
          <ElOption label="恢复定时任务" value="resume_scheduled_job" />
        </ElSelect>
      </div>
      <div v-if="auditLoading" class="ai-pending__state">加载中…</div>
      <div v-else-if="auditError" class="ai-pending__state">
        <ElText type="danger" size="small">执行记录加载失败</ElText>
        <ElButton text type="primary" @click="loadAudits">重试</ElButton>
      </div>
      <FaEmptyState
        v-else-if="!audits.length"
        icon="ri:history-line"
        title="暂无执行记录"
        compact
      />
      <div v-else class="ai-pending__audits">
        <div v-for="audit in audits" :key="audit.id" class="ai-pending__audit">
          <strong>{{ audit.description || audit.request_path }}</strong>
          <span
            >{{ audit.username }} ·
            {{ audit.created_time ? formatToDate(audit.created_time, "MM-DD HH:mm") : "—" }}</span
          >
          <ElTag
            :type="audit.response_code < 400 ? 'success' : 'danger'"
            size="small"
            effect="plain"
          >
            {{ audit.response_code }}
          </ElTag>
        </div>
      </div>
      <template #footer>
        <div class="ai-pending__footer">
          <ElText type="info" size="small">确认后立即执行，操作不可撤销</ElText>
          <ElButton :loading="loading" @click="loadPending">刷新</ElButton>
        </div>
      </template>
    </FaDrawer>
  </div>
</template>

<script setup lang="ts">
import { List } from "@element-plus/icons-vue";
import { ElMessage } from "element-plus";
import AiChatAPI, {
  type AiOpsFollowupPending,
  type AiToolAudit,
  type AiToolPending,
  type AiWorkflowPending,
} from "@/api/module_task/ai/chat";
import ManagementAPI from "@/api/module_task/ai/management";
import { formatToDate } from "@utils";
import FaDrawer from "@/components/modal/fa-drawer/index.vue";

defineOptions({ name: "FaAiPendingActions" });

const props = withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false });

const pendingTools = ref<AiToolPending[]>([]);
const pendingHitl = ref<AiOpsFollowupPending[]>([]);
const pendingWorkflows = ref<AiWorkflowPending[]>([]);
const loading = ref(false);
const loadError = ref(false);
const drawerVisible = ref(false);
const confirmingId = ref("");
const confirmingHitl = ref("");
const audits = ref<AiToolAudit[]>([]);
const auditLoading = ref(false);
const auditError = ref(false);
const auditTool = ref("");
let timer: ReturnType<typeof setInterval> | undefined;

async function loadPending() {
  if (loading.value) return;
  loading.value = true;
  loadError.value = false;
  try {
    const res = await AiChatAPI.getPendingApprovals();
    pendingTools.value = res.data.data?.tools || [];
    pendingHitl.value = res.data.data?.hitl || [];
    pendingWorkflows.value = res.data.data?.workflows || [];
  } catch {
    pendingTools.value = [];
    pendingHitl.value = [];
    pendingWorkflows.value = [];
    loadError.value = true;
  } finally {
    loading.value = false;
  }
}

function openDrawer() {
  drawerVisible.value = true;
  void loadPending();
  void loadAudits();
}

watch(auditTool, () => {
  void loadAudits();
});

async function loadAudits() {
  if (auditLoading.value) return;
  auditLoading.value = true;
  auditError.value = false;
  try {
    const res = await AiChatAPI.getToolAudits({
      page_no: 1,
      page_size: 10,
      tool_name: auditTool.value || undefined,
    });
    audits.value = res.data.data?.items || [];
  } catch {
    audits.value = [];
    auditError.value = true;
  } finally {
    auditLoading.value = false;
  }
}

async function confirmWorkflow(item: AiWorkflowPending) {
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
  } catch {
    await loadPending();
  }
}

async function confirmHitl(item: AiOpsFollowupPending) {
  confirmingHitl.value = item.run_id;
  try {
    await AiChatAPI.confirmOpsFollowup(item.run_id);
    ElMessage.success("已确认执行");
    await loadPending();
  } catch {
    await loadPending();
  } finally {
    confirmingHitl.value = "";
  }
}

async function confirm(item: AiToolPending) {
  confirmingId.value = item.confirmation_id;
  try {
    await AiChatAPI.confirmTool(item.confirmation_id);
    ElMessage.success("操作已执行");
    await Promise.all([loadPending(), loadAudits()]);
  } catch {
    // 请求层已提示错误；刷新列表避免展示过期令牌
    await loadPending();
  } finally {
    confirmingId.value = "";
  }
}

function startPendingPolling() {
  if (timer) return;
  void loadPending();
  timer = setInterval(loadPending, 30000);
}

function stopPendingPolling() {
  if (!timer) return;
  clearInterval(timer);
  timer = undefined;
}

onMounted(() => {
  if (props.embedded) {
    openDrawer();
  } else {
    void loadPending();
  }
  timer = setInterval(loadPending, 30000);
});

// 多标签页用 KeepAlive 缓存，切走后暂停轮询，切回时立即刷新一次。
onActivated(startPendingPolling);
onDeactivated(stopPendingPolling);
onUnmounted(stopPendingPolling);
</script>

<style lang="scss" scoped>
.ai-pending {
  display: inline-flex;
  align-items: center;

  &.is-embedded {
    display: block;
    width: 100%;
  }
}

.ai-pending__state {
  display: flex;
  flex-direction: column;
  gap: 10px;
  align-items: center;
  justify-content: center;
  min-height: 180px;
}

.ai-pending__list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ai-pending__item {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  padding: 12px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}

.ai-pending__content {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.ai-pending__content strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 13px;
  color: var(--el-text-color-primary);
  white-space: nowrap;
}

.ai-pending__content span {
  font-family: var(--fa-font-mono);
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.ai-pending__divider {
  margin: 18px 0 12px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.ai-pending__filter {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 10px;
}

.ai-pending__filter .el-select {
  width: 160px;
}

.ai-pending__audits {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ai-pending__audit {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 2px 10px;
  align-items: center;
  padding: 10px 12px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}

.ai-pending__audit strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  color: var(--el-text-color-primary);
  white-space: nowrap;
}

.ai-pending__audit span {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 11px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.ai-pending__audit .el-tag {
  grid-row: 1 / span 2;
  grid-column: 2;
}

.ai-pending__footer {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}
</style>
