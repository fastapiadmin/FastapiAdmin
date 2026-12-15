<template>
  <FaDrawer v-model="visible" title="AI 任务" size="min(960px, 96vw)">
    <div class="task-center">
      <div class="task-center__tabs">
        <button
          type="button"
          class="task-tab"
          :class="{ 'is-active': tab === 'chat' }"
          @click="switchTab('chat')"
        >
          对话任务
          <span>{{ sessions.length }}</span>
        </button>
        <button
          v-if="canViewWorkflow"
          type="button"
          class="task-tab"
          :class="{ 'is-active': tab === 'workflow' }"
          @click="switchTab('workflow')"
        >
          AI 工作流任务
          <span>{{ workflowRuns.length }}</span>
        </button>
      </div>

      <div class="task-center__body">
        <div v-loading="loading" class="task-center__list">
          <template v-if="tab === 'chat'">
            <FaEmptyState
              v-if="!sessions.length"
              icon="ri:chat-3-line"
              title="暂无对话任务"
              description="在 AI 工作台发起一次对话后，任务会出现在这里。"
              compact
            />
            <button
              v-for="item in sessions"
              :key="item.id"
              type="button"
              class="task-item"
              :class="{ 'is-active': selectedSessionId === item.id }"
              @click="selectSession(item.id)"
            >
              <strong>{{ item.title || "未命名任务" }}</strong>
              <span>{{ item.agent_name || "项目内部助手" }} · {{ item.message_count || 0 }} 条消息</span>
              <em>{{ formatTime(item.updated_time) }}</em>
            </button>
          </template>
          <template v-else>
            <FaEmptyState
              v-if="!workflowRuns.length"
              icon="ri:flow-chart"
              title="暂无 AI 工作流任务"
              description="运行 AI 工作流后，执行结果会出现在这里。"
              compact
            />
            <button
              v-for="item in workflowRuns"
              :key="item.id"
              type="button"
              class="task-item"
              :class="{ 'is-active': selectedWorkflow?.id === item.id }"
              @click="selectedWorkflow = item"
            >
              <strong>{{ item.workflow_name }}</strong>
              <span>{{ item.input_message || "未填写任务输入" }}</span>
              <em>{{ formatTime(item.created_time) }} · {{ item.duration_ms }}ms</em>
            </button>
          </template>
        </div>

        <div v-loading="detailLoading" class="task-center__detail">
          <template v-if="tab === 'chat' && selectedSession">
            <div class="task-detail__head">
              <div>
                <strong>{{ selectedSession.title || "未命名任务" }}</strong>
                <span>{{ selectedSession.message_count }} 条消息</span>
              </div>
              <div class="task-detail__actions">
                <ElButton size="small" @click="copyChatResult">复制</ElButton>
                <ElButton size="small" @click="downloadChatMarkdown">下载 MD</ElButton>
                <ElButton size="small" @click="downloadChatJson">JSON</ElButton>
                <ElButton type="primary" size="small" @click="continueSession">
                  继续对话
                </ElButton>
              </div>
            </div>
            <div class="task-detail__meta">
              <span>当前专家：{{ selectedSession.agent_name || "项目内部助手" }}</span>
              <span>更新时间：{{ formatTime(selectedSession.updated_time) }}</span>
              <span v-if="selectedSession.metrics?.total_tokens">
                {{ selectedSession.metrics.total_tokens }} tokens
              </span>
            </div>
            <pre class="task-detail__content">{{ lastReply || "该任务暂无助手回复" }}</pre>
          </template>
          <template v-else-if="tab === 'workflow' && selectedWorkflow">
            <div class="task-detail__head">
              <div>
                <strong>{{ selectedWorkflow.workflow_name }}</strong>
                <span>{{ selectedWorkflow.workflow_code }}</span>
              </div>
              <div class="task-detail__actions">
                <ElButton size="small" @click="copyWorkflowResult">复制</ElButton>
                <ElButton size="small" @click="downloadWorkflowMarkdown">下载 MD</ElButton>
                <ElButton size="small" @click="downloadWorkflowJson">JSON</ElButton>
                <FaStatusTag
                  :type="workflowStatusType(selectedWorkflow.status)"
                  :label="workflowStatusLabel(selectedWorkflow.status)"
                  size="small"
                  effect="light"
                />
              </div>
            </div>
            <div class="task-detail__meta">
              <span>输入：{{ selectedWorkflow.input_message || "—" }}</span>
              <span>{{ selectedWorkflow.duration_ms }} ms</span>
            </div>
            <pre class="task-detail__content">{{ selectedWorkflow.content || selectedWorkflow.error || "暂无结果" }}</pre>
            <div v-if="selectedWorkflow.steps?.length" class="task-detail__steps">
              <div v-for="step in selectedWorkflow.steps" :key="String(step.step)" class="task-step">
                <FaStatusTag
                  :type="step.status === 'success' ? 'success' : 'warning'"
                  :label="String(step.status || 'step')"
                  size="small"
                  effect="plain"
                />
                <span>步骤 {{ step.step }}</span>
                <em>{{ step.team_code || "" }}</em>
              </div>
            </div>
          </template>
          <div v-else class="task-detail__empty">选择左侧任务查看结果</div>
        </div>
      </div>
    </div>
  </FaDrawer>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ElMessage } from "element-plus";
import dayjs from "dayjs";
import AiChatAPI, { type ChatSession, type ChatSessionDetail } from "@/api/module_task/ai/chat";
import ManagementAPI, { type AiWorkflowRun } from "@/api/module_task/ai/management";
import { useAuth } from "@/hooks/core/useAuth";

defineOptions({ name: "FaAiTaskCenterDrawer" });

const props = defineProps<{ modelValue: boolean }>();
const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  "open-session": [sessionId: string];
}>();

const { hasAuth } = useAuth();
const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit("update:modelValue", value),
});
const canViewWorkflow = computed(() => hasAuth("module_task:ai:workflow:query"));

const tab = ref<"chat" | "workflow">("chat");
const loading = ref(false);
const detailLoading = ref(false);
const sessions = ref<ChatSession[]>([]);
const workflowRuns = ref<AiWorkflowRun[]>([]);
const selectedSessionId = ref<string | null>(null);
const selectedSession = ref<ChatSessionDetail | null>(null);
const selectedWorkflow = ref<AiWorkflowRun | null>(null);

function formatTime(value?: string | null) {
  if (!value) return "";
  const parsed = dayjs(value);
  return parsed.isValid() ? parsed.format("MM-DD HH:mm") : "";
}

function workflowStatusType(status: string) {
  if (status === "success") return "success";
  if (status === "failed") return "danger";
  if (status === "partial") return "warning";
  return "info";
}

function workflowStatusLabel(status: string) {
  if (status === "success") return "成功";
  if (status === "failed") return "失败";
  if (status === "partial") return "部分完成";
  if (status === "running") return "运行中";
  return status || "已结束";
}

const lastReply = computed(() => {
  const messages = selectedSession.value?.messages || [];
  return [...messages].reverse().find((item) => item.role === "assistant")?.content || "";
});

function safeFilename(value: string) {
  return (value || "任务结果").replace(/[\\/:*?"<>|]/g, "_").slice(0, 60);
}

function downloadText(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

async function copyText(content: string) {
  if (!content) {
    ElMessage.info("暂无可复制的任务结果");
    return;
  }
  try {
    await navigator.clipboard.writeText(content);
    ElMessage.success("任务结果已复制");
  } catch {
    ElMessage.error("复制失败，请手动选择结果文本");
  }
}

function chatMarkdown() {
  const session = selectedSession.value;
  if (!session) return "";
  const lines = [
    `# ${session.title || "未命名任务"}`,
    "",
    `- 当前专家：${session.agent_name || "项目内部助手"}`,
    "",
  ];
  for (const message of session.messages || []) {
    if (message.role !== "user" && message.role !== "assistant") continue;
    lines.push(`## ${message.role === "user" ? "用户" : "助手"}`, "", message.content, "");
  }
  return lines.join("\n");
}

function workflowMarkdown() {
  const run = selectedWorkflow.value;
  if (!run) return "";
  return [
    `# ${run.workflow_name}`,
    "",
    `- 编码：${run.workflow_code}`,
    `- 状态：${workflowStatusLabel(run.status)}`,
    `- 输入：${run.input_message || "—"}`,
    `- 耗时：${run.duration_ms} ms`,
    "",
    "## 结果",
    "",
    run.content || "暂无结果",
    "",
    ...(run.error ? ["## 错误", "", run.error, ""] : []),
    "## 步骤",
    "",
    "```json",
    JSON.stringify(run.steps || [], null, 2),
    "```",
  ].join("\n");
}

function copyChatResult() {
  void copyText(lastReply.value || chatMarkdown());
}

function copyWorkflowResult() {
  void copyText(selectedWorkflow.value?.content || workflowMarkdown());
}

function downloadChatMarkdown() {
  const session = selectedSession.value;
  if (!session) return;
  downloadText(`${safeFilename(session.title || "对话任务")}.md`, chatMarkdown(), "text/markdown;charset=utf-8");
}

function downloadChatJson() {
  const session = selectedSession.value;
  if (!session) return;
  downloadText(`${safeFilename(session.title || "对话任务")}.json`, JSON.stringify(session, null, 2), "application/json;charset=utf-8");
}

function downloadWorkflowMarkdown() {
  const run = selectedWorkflow.value;
  if (!run) return;
  downloadText(`${safeFilename(run.workflow_name || "AI工作流任务")}.md`, workflowMarkdown(), "text/markdown;charset=utf-8");
}

function downloadWorkflowJson() {
  const run = selectedWorkflow.value;
  if (!run) return;
  downloadText(`${safeFilename(run.workflow_name || "AI工作流任务")}.json`, JSON.stringify(run, null, 2), "application/json;charset=utf-8");
}

async function loadSessions() {
  const res = await AiChatAPI.getSessionList({ page_no: 1, page_size: 30 });
  sessions.value = res.data.data?.items || [];
}

async function loadWorkflowRuns() {
  if (!canViewWorkflow.value) return;
  const res = await ManagementAPI.listWorkflowRuns({ page_no: 1, page_size: 20 });
  workflowRuns.value = res.data.data?.items || [];
}

async function load() {
  loading.value = true;
  try {
    await Promise.all([loadSessions(), loadWorkflowRuns()]);
  } finally {
    loading.value = false;
  }
}

async function switchTab(next: "chat" | "workflow") {
  tab.value = next;
  if (next === "workflow") {
    selectedSession.value = null;
    await loadWorkflowRuns();
  }
}

async function selectSession(sessionId: string) {
  selectedSessionId.value = sessionId;
  detailLoading.value = true;
  try {
    const res = await AiChatAPI.getSessionDetail(sessionId);
    selectedSession.value = res.data.data || null;
  } catch {
    selectedSession.value = null;
  } finally {
    detailLoading.value = false;
  }
}

function continueSession() {
  if (!selectedSessionId.value) return;
  emit("open-session", selectedSessionId.value);
  visible.value = false;
}

watch(
  () => props.modelValue,
  (value) => {
    if (value) {
      tab.value = "chat";
      selectedSession.value = null;
      selectedSessionId.value = null;
      selectedWorkflow.value = null;
      void load();
    }
  }
);
</script>

<style scoped lang="scss">
.task-center {
  min-height: 420px;
}

.task-center__tabs {
  display: flex;
  gap: 22px;
  padding-bottom: 10px;
  margin-bottom: 12px;
  border-bottom: 1px solid var(--fa-border);
}

.task-tab {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 0;
  font-size: 13px;
  color: var(--fa-text-2);
  cursor: pointer;
  background: transparent;
  border: 0;
}

.task-tab span {
  display: inline-grid;
  place-items: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  font-size: 10px;
  color: var(--fa-text-3);
  background: var(--fa-surface-2);
  border-radius: 999px;
}

.task-tab.is-active {
  font-weight: 650;
  color: var(--el-color-primary);
}

.task-center__body {
  display: grid;
  grid-template-columns: minmax(220px, 0.75fr) minmax(0, 1.4fr);
  gap: 12px;
  min-height: 400px;
}

.task-center__list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 62vh;
  overflow: auto;
}

.task-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
  padding: 9px 10px;
  text-align: left;
  cursor: pointer;
  background: var(--fa-surface-2);
  border: 1px solid var(--fa-border);
  border-radius: 9px;
}

.task-item.is-active {
  background: color-mix(in srgb, var(--el-color-primary) 8%, transparent);
  border-color: color-mix(in srgb, var(--el-color-primary) 36%, transparent);
}

.task-item strong {
  overflow: hidden;
  font-size: 12px;
  color: var(--fa-text-1);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.task-item span {
  overflow: hidden;
  font-size: 10.5px;
  color: var(--fa-text-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.task-item em {
  font-size: 10px;
  font-style: normal;
  color: var(--fa-text-3);
}

.task-center__detail {
  min-width: 0;
  padding: 12px;
  background: var(--fa-surface-2);
  border: 1px solid var(--fa-border);
  border-radius: 9px;
}

.task-detail__head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.task-detail__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  align-items: center;
}

.task-detail__head > div {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.task-detail__head strong {
  overflow: hidden;
  font-size: 13px;
  color: var(--fa-text-1);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.task-detail__head span {
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.task-detail__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin: 10px 0;
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.task-detail__content {
  min-height: 220px;
  max-height: 42vh;
  padding: 10px 11px;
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

.task-detail__steps {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 10px;
}

.task-step {
  display: flex;
  gap: 7px;
  align-items: center;
  font-size: 10.5px;
  color: var(--fa-text-2);
}

.task-step em {
  margin-left: auto;
  font-style: normal;
  color: var(--fa-text-3);
}

.task-detail__empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  min-height: 320px;
  font-size: 12px;
  color: var(--fa-text-3);
}
</style>
