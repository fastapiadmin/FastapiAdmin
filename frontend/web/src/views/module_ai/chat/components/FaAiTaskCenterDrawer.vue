<template>
  <FaDrawer v-model="visible" :inline="embedded" title="AI 任务" size="min(960px, 96vw)">
    <div class="task-center">
      <div class="task-center__tabs">
        <button
          type="button"
          class="task-tab"
          :class="{ 'is-active': tab === 'chat' }"
          @click="switchTab('chat')"
        >
          对话任务
          <span>{{ tab === "chat" ? filteredSessions.length : sessions.length }}</span>
        </button>
        <button
          v-if="canViewWorkflow"
          type="button"
          class="task-tab"
          :class="{ 'is-active': tab === 'workflow' }"
          @click="switchTab('workflow')"
        >
          AI 工作流任务
          <span>{{ tab === "workflow" ? filteredWorkflowRuns.length : workflowRuns.length }}</span>
        </button>
      </div>

      <div class="task-center__filters">
        <ElInput
          v-model="keyword"
          class="task-center__filter-search"
          placeholder="搜索任务标题、专家或输入内容"
          clearable
        />
        <ElSelect
          v-if="tab === 'chat' && agentOptions.length > 0"
          v-model="agentFilter"
          class="task-center__filter-select"
          placeholder="全部专家"
          clearable
        >
          <ElOption
            v-for="item in agentOptions"
            :key="item.code"
            :label="item.name"
            :value="item.code"
          />
        </ElSelect>
        <ElSelect
          v-if="tab === 'workflow'"
          v-model="workflowStatusFilter"
          class="task-center__filter-select"
          placeholder="全部状态"
          clearable
        >
          <ElOption label="成功" value="success" />
          <ElOption label="部分完成" value="partial" />
          <ElOption label="失败" value="failed" />
          <ElOption label="运行中" value="running" />
          <ElOption label="等待确认" value="paused" />
        </ElSelect>
      </div>

      <div class="task-center__body">
        <div v-loading="loading" class="task-center__list">
          <template v-if="tab === 'chat'">
            <FaEmptyState
              v-if="!filteredSessions.length"
              icon="ri:chat-3-line"
              :title="hasChatFilter ? '没有匹配的任务' : '暂无对话任务'"
              :description="
                hasChatFilter
                  ? '调整关键词或专家筛选后重试。'
                  : '在 AI 工作台发起一次对话后，任务会出现在这里。'
              "
              compact
              show-detail
            />
            <button
              v-for="item in filteredSessions"
              :key="item.id"
              type="button"
              class="task-item"
              :class="{ 'is-active': selectedSessionId === item.id }"
              @click="selectSession(item.id)"
            >
              <strong>{{ item.title || "未命名任务" }}</strong>
              <span
                >{{ item.agent_name || "项目内部助手" }} ·
                {{ item.message_count || 0 }} 条消息</span
              >
              <em>{{ formatTime(item.updated_time) }}</em>
            </button>
          </template>
          <template v-else>
            <FaEmptyState
              v-if="!filteredWorkflowRuns.length"
              icon="ri:flow-chart"
              :title="hasWorkflowFilter ? '没有匹配的工作流任务' : '暂无 AI 工作流任务'"
              :description="
                hasWorkflowFilter
                  ? '调整关键词或状态筛选后重试。'
                  : '运行 AI 工作流后，执行结果会出现在这里。'
              "
              compact
              show-detail
            />
            <button
              v-for="item in filteredWorkflowRuns"
              :key="item.id"
              type="button"
              class="task-item"
              :class="{ 'is-active': selectedWorkflow?.id === item.id }"
              @click="selectWorkflow(item)"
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
              <div class="task-detail__title">
                <strong>{{ selectedSession.title || "未命名任务" }}</strong>
                <span>{{ selectedSession.message_count }} 条消息</span>
              </div>
              <div class="task-detail__actions">
                <ElTooltip content="复制" placement="top">
                  <ElButton
                    class="task-action-btn"
                    text
                    circle
                    size="small"
                    :icon="CopyDocument"
                    aria-label="复制"
                    @click="copyChatResult"
                  />
                </ElTooltip>
                <ElTooltip content="下载 Markdown" placement="top">
                  <ElButton
                    class="task-action-btn"
                    text
                    circle
                    size="small"
                    :icon="Document"
                    aria-label="下载 Markdown"
                    @click="downloadChatMarkdown"
                  />
                </ElTooltip>
                <ElTooltip content="下载 JSON" placement="top">
                  <ElButton
                    class="task-action-btn"
                    text
                    circle
                    size="small"
                    :icon="Files"
                    aria-label="下载 JSON"
                    @click="downloadChatJson"
                  />
                </ElTooltip>
                <template v-if="canManageArtifacts">
                  <ElTooltip content="保存结果" placement="top">
                    <ElButton
                      class="task-action-btn"
                      text
                      circle
                      size="small"
                      :icon="FolderChecked"
                      :loading="savingResult"
                      aria-label="保存结果"
                      @click="saveCurrentResult"
                    />
                  </ElTooltip>
                  <ElTooltip content="上传附件" placement="top">
                    <FaUploadBase
                      :auto-upload="false"
                      :show-file-list="false"
                      :disabled="uploadingAttachment"
                      :on-change="handleArtifactUpload"
                    >
                      <ElButton
                        class="task-action-btn"
                        text
                        circle
                        size="small"
                        :icon="Upload"
                        :loading="uploadingAttachment"
                        aria-label="上传附件"
                      />
                    </FaUploadBase>
                  </ElTooltip>
                </template>
                <ElTooltip content="继续对话" placement="top">
                  <ElButton
                    class="task-action-btn"
                    type="primary"
                    text
                    circle
                    size="small"
                    :icon="ChatDotRound"
                    aria-label="继续对话"
                    @click="continueSession"
                  />
                </ElTooltip>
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
              <div class="task-detail__title">
                <strong>{{ selectedWorkflow.workflow_name }}</strong>
                <span>{{ selectedWorkflow.workflow_code }}</span>
              </div>
              <div class="task-detail__actions">
                <ElTooltip content="复制" placement="top">
                  <ElButton
                    class="task-action-btn"
                    text
                    circle
                    size="small"
                    :icon="CopyDocument"
                    aria-label="复制"
                    @click="copyWorkflowResult"
                  />
                </ElTooltip>
                <ElTooltip content="下载 Markdown" placement="top">
                  <ElButton
                    class="task-action-btn"
                    text
                    circle
                    size="small"
                    :icon="Document"
                    aria-label="下载 Markdown"
                    @click="downloadWorkflowMarkdown"
                  />
                </ElTooltip>
                <ElTooltip content="下载 JSON" placement="top">
                  <ElButton
                    class="task-action-btn"
                    text
                    circle
                    size="small"
                    :icon="Files"
                    aria-label="下载 JSON"
                    @click="downloadWorkflowJson"
                  />
                </ElTooltip>
                <template v-if="canManageArtifacts">
                  <ElTooltip content="保存结果" placement="top">
                    <ElButton
                      class="task-action-btn"
                      text
                      circle
                      size="small"
                      :icon="FolderChecked"
                      :loading="savingResult"
                      aria-label="保存结果"
                      @click="saveCurrentResult"
                    />
                  </ElTooltip>
                  <ElTooltip content="上传附件" placement="top">
                    <FaUploadBase
                      :auto-upload="false"
                      :show-file-list="false"
                      :disabled="uploadingAttachment"
                      :on-change="handleArtifactUpload"
                    >
                      <ElButton
                        class="task-action-btn"
                        text
                        circle
                        size="small"
                        :icon="Upload"
                        :loading="uploadingAttachment"
                        aria-label="上传附件"
                      />
                    </FaUploadBase>
                  </ElTooltip>
                </template>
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
            <pre class="task-detail__content">{{
              selectedWorkflow.content || selectedWorkflow.error || "暂无结果"
            }}</pre>
            <div v-if="selectedWorkflow.steps?.length" class="task-detail__steps">
              <div
                v-for="step in selectedWorkflow.steps"
                :key="String(step.step)"
                class="task-step"
              >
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
          <div
            v-if="hasSelection && (artifactsLoading || artifacts.length)"
            v-loading="artifactsLoading"
            class="task-artifacts"
          >
            <div class="task-artifacts__title">任务产物</div>
            <div v-for="artifact in artifacts" :key="artifact.id" class="task-artifact">
              <FaSvgIcon
                :icon="artifact.kind === 'attachment' ? 'ri:attachment-line' : 'ri:file-text-line'"
                class="task-artifact__icon"
              />
              <div class="task-artifact__copy">
                <strong>{{ artifact.name }}</strong>
                <small>
                  {{ artifact.kind === "attachment" ? "附件" : "结果" }} ·
                  {{ formatTime(artifact.created_time) }}
                </small>
              </div>
              <ElTooltip content="打开产物" placement="top">
                <ElButton
                  class="task-action-btn"
                  text
                  circle
                  size="small"
                  :icon="FolderOpened"
                  aria-label="打开产物"
                  @click="openArtifact(artifact)"
                />
              </ElTooltip>
            </div>
          </div>
        </div>
      </div>
    </div>
  </FaDrawer>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ElMessage, type UploadFile } from "element-plus";
import {
  ChatDotRound,
  CopyDocument,
  Document,
  Files,
  FolderChecked,
  FolderOpened,
  Upload,
} from "@element-plus/icons-vue";
import dayjs from "dayjs";
import AiChatAPI, {
  type AiTaskArtifact,
  type ChatSession,
  type ChatSessionDetail,
} from "@/api/module_ai/chat";
import ManagementAPI, { type AiWorkflowRun } from "@/api/module_ai/management";
import { useAuth } from "@/hooks/core/useAuth";

defineOptions({ name: "FaAiTaskCenterDrawer" });

const props = withDefaults(defineProps<{ modelValue?: boolean; embedded?: boolean }>(), {
  modelValue: false,
  embedded: false,
});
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
const keyword = ref("");
const agentFilter = ref<string | null>(null);
const workflowStatusFilter = ref<string | null>(null);
const artifacts = ref<AiTaskArtifact[]>([]);
const artifactsLoading = ref(false);
const savingResult = ref(false);
const uploadingAttachment = ref(false);
const canManageArtifacts = computed(() => hasAuth("module_task:ai:chat:update"));

const normalizedKeyword = computed(() => keyword.value.trim().toLowerCase());
const hasChatFilter = computed(() =>
  Boolean(normalizedKeyword.value || agentFilter.value !== null)
);
const hasWorkflowFilter = computed(() =>
  Boolean(normalizedKeyword.value || workflowStatusFilter.value !== null)
);
const agentOptions = computed(() => {
  const names = new Map<string, string>();
  for (const item of sessions.value) {
    names.set(item.agent_code || "", item.agent_name || "项目内部助手");
  }
  return [...names.entries()].map(([code, name]) => ({ code, name }));
});
const filteredSessions = computed(() => {
  const keywordValue = normalizedKeyword.value;
  return sessions.value.filter((item) => {
    const code = item.agent_code || "";
    if (agentFilter.value !== null && code !== agentFilter.value) return false;
    if (!keywordValue) return true;
    return [item.title, item.agent_name, item.agent_code]
      .filter(Boolean)
      .some((value) => String(value).toLowerCase().includes(keywordValue));
  });
});
const hasSelection = computed(
  () =>
    (tab.value === "chat" && Boolean(selectedSession.value)) ||
    (tab.value === "workflow" && Boolean(selectedWorkflow.value))
);
const filteredWorkflowRuns = computed(() => {
  const keywordValue = normalizedKeyword.value;
  return workflowRuns.value.filter((item) => {
    if (workflowStatusFilter.value !== null && item.status !== workflowStatusFilter.value) {
      return false;
    }
    if (!keywordValue) return true;
    return [item.workflow_name, item.workflow_code, item.input_message, item.content, item.error]
      .filter(Boolean)
      .some((value) => String(value).toLowerCase().includes(keywordValue));
  });
});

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
  if (status === "paused") return "等待确认";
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
  downloadText(
    `${safeFilename(session.title || "对话任务")}.md`,
    chatMarkdown(),
    "text/markdown;charset=utf-8"
  );
}

function downloadChatJson() {
  const session = selectedSession.value;
  if (!session) return;
  downloadText(
    `${safeFilename(session.title || "对话任务")}.json`,
    JSON.stringify(session, null, 2),
    "application/json;charset=utf-8"
  );
}

function downloadWorkflowMarkdown() {
  const run = selectedWorkflow.value;
  if (!run) return;
  downloadText(
    `${safeFilename(run.workflow_name || "AI工作流任务")}.md`,
    workflowMarkdown(),
    "text/markdown;charset=utf-8"
  );
}

function downloadWorkflowJson() {
  const run = selectedWorkflow.value;
  if (!run) return;
  downloadText(
    `${safeFilename(run.workflow_name || "AI工作流任务")}.json`,
    JSON.stringify(run, null, 2),
    "application/json;charset=utf-8"
  );
}

async function loadArtifacts(taskType: "chat" | "workflow", taskId: string) {
  artifactsLoading.value = true;
  try {
    const res = await AiChatAPI.listTaskArtifacts({ task_type: taskType, task_id: taskId });
    artifacts.value = res.data.data || [];
  } catch {
    artifacts.value = [];
  } finally {
    artifactsLoading.value = false;
  }
}

async function selectWorkflow(item: AiWorkflowRun) {
  selectedWorkflow.value = item;
  await loadArtifacts("workflow", String(item.id));
}

async function saveCurrentResult() {
  if (tab.value === "chat" && selectedSession.value) {
    savingResult.value = true;
    try {
      await AiChatAPI.createTaskArtifact({
        task_type: "chat",
        task_id: selectedSession.value.id,
        task_title: selectedSession.value.title || "未命名任务",
        name: `${selectedSession.value.title || "对话任务"}-结果.md`,
        format: "markdown",
        content: chatMarkdown(),
      });
      ElMessage.success("任务结果已保存");
      await loadArtifacts("chat", selectedSession.value.id);
    } catch {
      ElMessage.error("保存任务结果失败");
    } finally {
      savingResult.value = false;
    }
    return;
  }
  if (tab.value === "workflow" && selectedWorkflow.value) {
    savingResult.value = true;
    const run = selectedWorkflow.value;
    try {
      await AiChatAPI.createTaskArtifact({
        task_type: "workflow",
        task_id: String(run.id),
        task_title: run.workflow_name,
        name: `${run.workflow_name}-结果.md`,
        format: "markdown",
        content: workflowMarkdown(),
      });
      ElMessage.success("任务结果已保存");
      await loadArtifacts("workflow", String(run.id));
    } catch {
      ElMessage.error("保存任务结果失败");
    } finally {
      savingResult.value = false;
    }
  }
}

async function handleArtifactUpload(uploadFile: UploadFile) {
  const raw = uploadFile.raw;
  if (!raw) return;
  const task =
    tab.value === "chat"
      ? selectedSession.value
      : selectedWorkflow.value
        ? {
            id: selectedWorkflow.value.id,
            title: selectedWorkflow.value.workflow_name,
          }
        : null;
  if (!task) return;
  const taskType = tab.value as "chat" | "workflow";
  uploadingAttachment.value = true;
  try {
    await AiChatAPI.uploadTaskArtifact({
      task_type: taskType,
      task_id: String(task.id),
      task_title: "title" in task ? task.title : undefined,
      file: raw,
    });
    ElMessage.success("附件已上传");
    await loadArtifacts(taskType, String(task.id));
  } catch {
    ElMessage.error("附件上传失败");
  } finally {
    uploadingAttachment.value = false;
  }
}

function openArtifact(artifact: AiTaskArtifact) {
  if (artifact.kind === "attachment") {
    if (artifact.file_url) {
      window.open(artifact.file_url, "_blank", "noopener");
      return;
    }
    ElMessage.info("附件地址不存在");
    return;
  }
  if (!artifact.content) {
    ElMessage.info("结果内容为空");
    return;
  }
  const ext = artifact.format === "json" ? "json" : artifact.format === "text" ? "txt" : "md";
  const filename = /\.(md|json|txt)$/i.test(artifact.name)
    ? artifact.name
    : `${artifact.name}.${ext}`;
  downloadText(filename, artifact.content, ext === "json" ? "application/json" : "text/markdown");
}

async function loadSessions() {
  const res = await AiChatAPI.getSessionList({ page_no: 1, page_size: 100 });
  sessions.value = res.data.data?.items || [];
}

async function loadWorkflowRuns() {
  if (!canViewWorkflow.value) return;
  const res = await ManagementAPI.listWorkflowRuns({ page_no: 1, page_size: 50 });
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
    if (selectedSession.value) await loadArtifacts("chat", sessionId);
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
      keyword.value = "";
      agentFilter.value = null;
      workflowStatusFilter.value = null;
      artifacts.value = [];
      void load();
    }
  },
  { immediate: true }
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

.task-center__filters {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.task-center__filter-search {
  flex: 1;
  min-width: 0;
}

.task-center__filter-select {
  flex: none;
  width: 140px;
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
  text-overflow: ellipsis;
  font-size: 12px;
  color: var(--fa-text-1);
  white-space: nowrap;
}

.task-item span {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 10.5px;
  color: var(--fa-text-3);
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
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.task-detail__actions {
  display: flex;
  flex: none;
  flex-wrap: nowrap;
  gap: 2px;
  align-items: center;
}

.task-detail__title {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.task-action-btn {
  width: 28px;
  height: 28px;
  margin-left: 0;
}

.task-detail__head strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 13px;
  color: var(--fa-text-1);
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

@media (width <= 1024px) {
  .task-center__body {
    grid-template-columns: minmax(0, 1fr);
  }

  .task-center__list {
    max-height: 240px;
  }
}

.task-artifacts {
  padding-top: 10px;
  margin-top: 12px;
  border-top: 1px solid var(--fa-border);
}

.task-artifacts__title {
  margin-bottom: 6px;
  font-size: 11px;
  font-weight: 650;
  color: var(--fa-text-2);
}

.task-artifact {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 6px 0;
}

.task-artifact__icon {
  flex: none;
  color: var(--el-color-primary);
}

.task-artifact__copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.task-artifact__copy strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 11px;
  color: var(--fa-text-1);
  white-space: nowrap;
}

.task-artifact__copy small {
  margin-top: 2px;
  font-size: 10px;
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
