<template>
  <div class="fa-full-height">
    <div class="chat-shell">
      <div
        v-if="isMobileViewport && !isSidebarCollapsed"
        class="sidebar-backdrop"
        aria-hidden="true"
        @click="isSidebarCollapsed = true"
      />
      <div
        class="sidebar-container h-full"
        :class="{ collapsed: isSidebarCollapsed, 'is-mobile': isMobileViewport }"
        :style="{ width: isSidebarCollapsed ? '64px' : `${sidebarWidth}px` }"
      >
        <FaSidebar
          ref="sidebarRef"
          :current-session-id="currentSessionId"
          :is-collapsed="isSidebarCollapsed"
          :show-brand="false"
          :active-panel="activePanel"
          :thinking-session-id="sendingSessionId"
          @select-session="handleSelectSession"
          @new-session="handleNewSession"
          @open-config="handleOpenConfig"
          @open-panel="handleOpenPanel"
        />
      </div>
      <div class="chat-container flex min-w-0 flex-1 flex-col overflow-hidden">
        <div class="chat-header">
          <FaChatNavbar
            :connection-status="connectionStatus"
            :is-connected="isConnected"
            :message-count="messages.length"
            :metrics="sessionMetrics"
            :is-sidebar-collapsed="isSidebarCollapsed"
            @clear-chat="handleClearChat"
            @toggle-connection="toggleConnection"
            @toggle-sidebar="toggleSidebar"
          />
        </div>
        <div v-if="activePanel" class="chat-panel">
          <div class="chat-panel__header">
            <ElButton text size="small" :icon="ArrowLeft" @click="handleBackToChat">
              返回对话
            </ElButton>
            <span class="chat-panel__title">
              <FaSvgIcon v-if="activePanelMeta" :icon="activePanelMeta.icon" />
              <span>{{ activePanelMeta?.label }}</span>
            </span>
          </div>
          <div class="chat-panel__body">
            <FaAiModelConfigPanel v-if="activePanel === 'config'" ref="configPanelRef" embedded />
            <FaAiKnowledge v-if="activePanel === 'knowledge'" embedded />
            <FaAiMemory v-if="activePanel === 'memory'" embedded />
            <FaAiTraces v-if="activePanel === 'traces'" embedded />
            <FaAiOpsDigest v-if="activePanel === 'ops'" embedded />
            <FaAiPendingActions v-if="activePanel === 'pending'" embedded />
            <FaAiWorkspaceDrawer
              v-if="activePanel === 'workspace'"
              :model-value="true"
              embedded
              @update:model-value="handlePanelVisibility"
            />
            <FaAiTaskCenterDrawer
              v-if="activePanel === 'task'"
              :model-value="true"
              embedded
              @open-session="handleOpenTaskSession"
              @update:model-value="handlePanelVisibility"
            />
            <FaAiTemplateDrawer
              v-if="activePanel === 'template'"
              :model-value="true"
              embedded
              :initial-mode="chatMode"
              @use-template="handleUseTemplate"
              @update:model-value="handlePanelVisibility"
            />
          </div>
        </div>
        <div v-show="!activePanel && messages.length" class="chat-main flex-1 overflow-hidden">
          <FaChatMessages
            ref="chatMessagesRef"
            :messages="messages"
            :error="error"
            @error-close="error = ''"
            @feedback="handleFeedback"
          />
        </div>
        <div v-show="!activePanel" class="chat-footer" :class="{ 'is-empty': !messages.length }">
          <div class="composer">
            <h2 v-if="!messages.length">今天想做什么？</h2>
            <ElAlert
              v-if="!messages.length && error"
              :title="error"
              type="error"
              @close="error = ''"
            />
            <div
              class="flex flex-wrap items-center gap-x-2 text-xs text-[var(--el-text-color-secondary)]"
            >
              <ElCheckbox
                v-if="!currentSessionId"
                v-model="disableMemory"
                :disabled="creating || loadingSession"
              >
                {{ $t("aiSessionMemory.choice") }}
              </ElCheckbox>
              <span v-else>{{
                $t(disableMemory ? "aiSessionMemory.disabled" : "aiSessionMemory.inherited")
              }}</span>
              <span v-if="disableMemory">{{ $t("aiSessionMemory.notice") }}</span>
            </div>
            <FaChatInput
              ref="chatInputRef"
              :empty="!messages.length"
              :skill-codes="skillCodes"
              @update:skill-codes="skillCodes = $event"
              @templates="handleOpenPanel('template')"
              :agent-code="agentCode"
              :mcp-server-codes="mcpServerCodes"
              :disabled="!isConnected || loadingSession || creating"
              :sending="sending"
              :is-connected="isConnected"
              :mode="chatMode"
              @send="handleSendMessage"
              @stop="handleStopMessage"
              @open-config="handleOpenConfig"
              @update:mode="chatMode = $event"
              @update:agent-code="handleAgentCodeChange"
              @update:mcp-server-codes="mcpServerCodes = $event"
            />
            <FaWelcomeScreen
              v-if="!messages.length"
              :mode="chatMode"
              @prompt-click="chatInputRef?.setInput($event)"
            />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
defineOptions({
  name: "Chat",
  inheritAttrs: false,
});

import { ElMessage, ElMessageBox } from "element-plus";
import { ArrowLeft } from "@element-plus/icons-vue";
import { useI18n } from "vue-i18n";
import AiChatAPI, { type ChatSession } from "@/api/module_task/ai/chat";
import type { SessionMetrics } from "./types";
import { Auth } from "@utils/auth";
import type { ChatMessage, ChatMode, UploadedFile } from "./types";
import FaSidebar from "./components/FaSidebar.vue";
import FaChatNavbar from "./components/FaChatNavbar.vue";
import FaAiPendingActions from "./components/FaAiPendingActions.vue";
import FaAiOpsDigest from "./components/FaAiOpsDigest.vue";
import FaAiKnowledge from "./components/FaAiKnowledge.vue";
import FaAiMemory from "./components/FaAiMemory.vue";
import FaAiTraces from "./components/FaAiTraces.vue";
import FaWelcomeScreen from "./components/FaWelcomeScreen.vue";
import FaChatMessages from "./components/FaChatMessages.vue";
import FaChatInput from "./components/FaChatInput.vue";
import FaAiModelConfigPanel from "./components/FaAiModelConfigPanel.vue";
import FaAiWorkspaceDrawer from "./components/FaAiWorkspaceDrawer.vue";
import FaAiTaskCenterDrawer from "./components/FaAiTaskCenterDrawer.vue";
import FaAiTemplateDrawer from "./components/FaAiTemplateDrawer.vue";
import type { AiTemplate } from "./templates";
import { CHAT_PANEL_ALL, type ChatPanelKey } from "./panels";

const props = withDefaults(defineProps<{ standalone?: boolean }>(), { standalone: false });
const sidebarWidth = computed(() => (props.standalone ? 280 : 220));

// 状态
const messages = ref<ChatMessage[]>([]);
const chatMode = ref<ChatMode>("project");
const activePanel = ref<ChatPanelKey | null>(null);
const agentCode = ref<string | null>(null);
const skillCodes = ref<string[]>([]);
const loadingSession = ref(false);
const creating = ref(false);
const mcpServerCodes = ref<string[]>([]);
const sending = ref(false);
const sendingSessionId = ref<string | null>(null);
// 是否启用 AI 只读工具（默认关闭：不改变原有对话行为）
const isConnected = ref(false);
const connectionStatus = ref<"connected" | "connecting" | "disconnected">("disconnected");
const error = ref("");
const sessionMetrics = ref<SessionMetrics | null>(null);
const currentSessionId = ref<string | null>(null);
const disableMemory = ref(false);
const { t } = useI18n();
const MOBILE_BREAKPOINT = 800;
const isSidebarCollapsed = ref(false);
const isMobileViewport = ref(window.innerWidth <= MOBILE_BREAKPOINT);
let sessionRequestSeq = 0;

/** 窄屏默认收起会话侧栏；从窄屏回到桌面时恢复展开 */
function syncSidebarForViewport() {
  const mobile = window.innerWidth <= MOBILE_BREAKPOINT;
  if (mobile) {
    isSidebarCollapsed.value = true;
  } else if (isMobileViewport.value) {
    isSidebarCollapsed.value = false;
  }
  isMobileViewport.value = mobile;
}
const activePanelMeta = computed(
  () => CHAT_PANEL_ALL.find((item) => item.key === activePanel.value) ?? null
);

// Refs
const chatMessagesRef = ref<{ scrollToBottom: () => void }>();
const chatInputRef = ref<{
  setInput: (value: string) => void;
  reset: () => void;
  refresh: () => void;
}>();
const sidebarRef = ref<{ loadSessions: () => void }>();
const configPanelRef = ref<InstanceType<typeof FaAiModelConfigPanel>>();

/** 配置中心改成内页后没有抽屉的 before-close：离开前先让它确认未保存的修改。 */
async function confirmLeaveConfig(): Promise<boolean> {
  if (activePanel.value !== "config") return true;
  return (await configPanelRef.value?.confirmDiscard?.()) ?? true;
}

async function handleOpenPanel(panel: ChatPanelKey) {
  if (panel !== activePanel.value && !(await confirmLeaveConfig())) return;
  activePanel.value = panel;
  if (isMobileViewport.value) isSidebarCollapsed.value = true;
}

function handleOpenConfig() {
  void handleOpenPanel("config");
}

async function handleBackToChat() {
  if (!(await confirmLeaveConfig())) return;
  activePanel.value = null;
}

function handlePanelVisibility(visible: boolean) {
  if (!visible) activePanel.value = null;
}

// 离开配置中心回到对话区后刷新模型下拉（原先抽屉关闭时触发）
watch(activePanel, (panel, previous) => {
  if (previous === "config" && panel !== "config") chatInputRef.value?.refresh();
});

// WebSocket
let ws: WebSocket | null = null;
// 未配置时自动使用当前访问域名，避免构建期写死单一地址
const WS_URL = import.meta.env.VITE_APP_WS_ENDPOINT?.trim() || undefined;

const TOOL_START = "\x1eTOOL_START:";
const TOOL_END = "\x1eTOOL_END\x1e";
// 回答结束时后端回传的服务端消息 ID（用于 👍/👎 反馈与评测回溯）
const MESSAGE_ID_START = "\x1eMESSAGE_ID:";
const MESSAGE_ID_END = "\x1e";
const TOOL_LABELS: Record<string, string> = {
  server_status: "服务器状态",
  cron_jobs: "定时任务",
  list_users: "用户",
  list_roles: "角色",
  list_tickets: "工单",
  list_workflows: "流程编排",
  list_notices: "公告",
  list_departments: "部门",
  list_menus: "菜单",
  list_dict_types: "字典",
  list_job_logs: "任务日志",
  list_online_users: "在线用户",
  redis_keys: "Redis 键",
};

// ============ WebSocket 操作 ============
const connectWebSocket = () => {
  // CONNECTING / OPEN / CLOSING 期间一律拒绝重入：
  // 仅挡 OPEN 会在连接握手期间被重复调用，旧连接引用被覆盖后泄漏（后台照样连上并弹「连接成功」）
  if (ws && ws.readyState !== WebSocket.CLOSED) return;

  connectionStatus.value = "connecting";
  error.value = "";

  try {
    const url = WS_URL
      ? new URL("/api/v1/task/ai/chat/ws", WS_URL)
      : new URL(
          "/api/v1/task/ai/chat/ws",
          `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}`
        );
    const token = Auth.getAccessToken();
    // 令牌经 Sec-WebSocket-Protocol 传递，避免出现在 URL 与服务端 access log 中
    ws = token
      ? new WebSocket(url.toString(), ["access_token", `access_token.${token}`])
      : new WebSocket(url.toString());

    ws.onopen = () => {
      isConnected.value = true;
      connectionStatus.value = "connected";
    };

    ws.onmessage = (event) => handleWebSocketMessage(event.data);

    ws.onclose = () => {
      isConnected.value = false;
      connectionStatus.value = "disconnected";
      sending.value = false;
      sendingSessionId.value = null;
      finishLoadingMessages();
    };

    ws.onerror = () => {
      isConnected.value = false;
      connectionStatus.value = "disconnected";
      sending.value = false;
      sendingSessionId.value = null;
      ElMessage.error("连接失败，请检查服务器状态");
      finishLoadingMessages();
    };
  } catch {
    connectionStatus.value = "disconnected";
    error.value = "无法创建连接";
  }
};

const disconnectWebSocket = () => {
  if (ws) {
    const socket = ws;
    ws = null;
    // 先摘除回调再关闭：握手期中止 / 关闭竞态期间不应再触发任何提示或状态回调
    socket.onopen = null;
    socket.onmessage = null;
    socket.onerror = null;
    socket.onclose = null;
    socket.close(1000, "用户主动断开");
  }
  isConnected.value = false;
  connectionStatus.value = "disconnected";
  sending.value = false;
  sendingSessionId.value = null;
  finishLoadingMessages();
};

const toggleConnection = () => {
  if (isConnected.value) {
    disconnectWebSocket();
    ElMessage.info("已断开连接");
  } else {
    connectWebSocket();
  }
};

// ============ 消息处理 ============
const handleWebSocketMessage = (data: string) => {
  const text = data || "";
  const lastMessage = messages.value[messages.value.length - 1];

  // 服务端消息 ID：只记录到消息上，不写入正文
  if (text.startsWith(MESSAGE_ID_START)) {
    if (lastMessage?.type === "assistant") {
      lastMessage.serverId = text.slice(MESSAGE_ID_START.length).replace(MESSAGE_ID_END, "");
    }
    return;
  }

  // 工具调用进度标记：只更新状态，不写入正文
  if (text.startsWith(TOOL_START)) {
    if (lastMessage?.type === "assistant") {
      const name = text.slice(TOOL_START.length).replace(TOOL_END, "");
      lastMessage.toolStatus = TOOL_LABELS[name] || name;
      chatMessagesRef.value?.scrollToBottom();
    }
    return;
  }
  if (text === TOOL_END) {
    if (lastMessage?.type === "assistant") lastMessage.toolStatus = undefined;
    return;
  }

  // 服务端结束标记
  if (text === "[DONE]") {
    finishLoadingMessages();
    sending.value = false;
    sendingSessionId.value = null;
    sidebarRef.value?.loadSessions();
    return;
  }

  // 服务端停止确认标记
  if (text === "[STOPPED]") {
    finishLoadingMessages();
    sending.value = false;
    sendingSessionId.value = null;
    sidebarRef.value?.loadSessions();
    ElMessage.info("已停止生成");
    return;
  }

  if (lastMessage?.type === "assistant" && lastMessage.loading) {
    lastMessage.content += text;
  } else {
    addMessage("assistant", text);
  }

  chatMessagesRef.value?.scrollToBottom();
};

const addMessage = (type: "user" | "assistant", content: string, files?: UploadedFile[]) => {
  messages.value.push({
    id: generateId(),
    type,
    content,
    timestamp: Date.now(),
    collapsed: false,
    files,
    loading: type === "assistant" ? true : false,
  });
};

const finishLoadingMessages = () => {
  messages.value.forEach((msg) => {
    if (msg.type === "assistant" && msg.loading) {
      msg.loading = false;
      msg.collapsed = false;
      msg.toolStatus = undefined;
    }
  });
};

const generateId = () => {
  return Date.now().toString(36) + Math.random().toString(36).slice(2);
};

// ============ 发送消息 ============
const handleSendMessage = async (message: string, files?: UploadedFile[]) => {
  if (
    (!message && !files) ||
    !isConnected.value ||
    sending.value ||
    creating.value ||
    loadingSession.value
  )
    return;

  // 结束上一个加载中的消息
  finishLoadingMessages();

  // 创建新会话（如果没有）
  if (!currentSessionId.value) {
    creating.value = true;
    const success = await createNewSession(message);
    creating.value = false;
    if (!success) return;
  }

  // 添加用户消息
  addMessage("user", message, files);

  // 添加加载中的助手消息
  messages.value.push({
    id: generateId(),
    type: "assistant",
    content: "",
    timestamp: Date.now(),
    loading: true,
  });

  sending.value = true;
  sendingSessionId.value = currentSessionId.value;
  chatMessagesRef.value?.scrollToBottom();

  try {
    if (ws?.readyState === WebSocket.OPEN) {
      ws.send(
        JSON.stringify({
          message,
          session_id: currentSessionId.value,
          files: files?.map((f) => ({ name: f.name, type: f.type, size: f.size })),
          // 工具由后端按权限逐项过滤；这里只打开开关
          use_tools: true,
          mode: chatMode.value,
          // 空字符串表示明确切换回默认助手；未传才兼容旧客户端/沿用任务已绑定专家
          agent_code: agentCode.value ?? "",
          skill_codes: skillCodes.value,
          mcp_server_codes: mcpServerCodes.value,
        })
      );
      chatInputRef.value?.reset();
      // 注意：sending 状态保持为 true，等待 [DONE] / [STOPPED] 标记清除
    } else {
      throw new Error("WebSocket 连接未建立");
    }
  } catch {
    messages.value.splice(-2);
    error.value = "发送消息失败，请检查连接状态";
    sending.value = false;
    sendingSessionId.value = null;
  }
};

// 停止当前生成
const handleStopMessage = () => {
  if (ws?.readyState !== WebSocket.OPEN) return;
  try {
    ws.send(
      JSON.stringify({
        action: "stop",
        session_id: currentSessionId.value,
      })
    );
  } catch {
    ElMessage.error("停止指令发送失败");
  }
};

const createNewSession = async (firstMessage: string): Promise<boolean> => {
  try {
    const title = firstMessage.slice(0, 20) + (firstMessage.length > 20 ? "..." : "");
    const res = await AiChatAPI.createSession({ title, disable_memory: disableMemory.value });

    if (res.data?.code === 0 || res.data?.success) {
      if (!res.data.data?.id) throw new Error("未返回会话 ID");
      if (disableMemory.value && res.data.data.disable_memory !== true) {
        ElMessage.error(t("aiSessionMemory.unconfirmed"));
        return false;
      }
      disableMemory.value = res.data.data.disable_memory === true;
      currentSessionId.value = res.data.data.id;
      sidebarRef.value?.loadSessions();
      return true;
    }
    throw new Error("创建会话失败");
  } catch {
    ElMessage.error("创建会话失败，请稍后重试");
    return false;
  }
};

// ============ 会话操作 ============
async function loadSessionById(sessionId: string, successMessage?: string) {
  if (busy()) return;
  loadingSession.value = true;
  const requestSeq = ++sessionRequestSeq;
  try {
    const response = await AiChatAPI.getSessionDetail(sessionId);
    if (requestSeq !== sessionRequestSeq) return;
    if (response.data?.code !== 0) return;

    const sessionData = response.data.data || {};
    const runs = sessionData.runs || [];
    const loaded: ChatMessage[] = [];
    runs.forEach((run: { messages?: { id?: string; role: string; content: string }[] }) => {
      const runMessages = run.messages || [];
      runMessages.forEach((msg: { id?: string; role: string; content: string }) => {
        if (msg.role === "user" || msg.role === "assistant") {
          loaded.push({
            id: generateId(),
            type: msg.role,
            content: msg.content,
            timestamp: Date.now(),
            collapsed: false,
            loading: false,
            // 加载的历史消息带服务端消息 ID，可继续 👍/👎 反馈
            serverId: msg.id || undefined,
          });
        }
      });
    });

    if (currentSessionId.value !== sessionId) chatInputRef.value?.reset();
    currentSessionId.value = sessionId;
    disableMemory.value = sessionData.disable_memory === true;
    chatMode.value = sessionData.mode ?? "project";
    skillCodes.value = sessionData.skill_codes ?? [];
    mcpServerCodes.value = sessionData.mcp_server_codes ?? [];
    agentCode.value = sessionData.agent_code || null;
    messages.value = loaded;
    sessionMetrics.value = sessionData.metrics || null;
    error.value = "";
    if (isMobileViewport.value) isSidebarCollapsed.value = true;
    if (successMessage) ElMessage.success(successMessage);
    void loadSessionFeedback(sessionId);
  } catch {
    if (requestSeq === sessionRequestSeq) ElMessage.error("获取会话详情失败");
  } finally {
    if (requestSeq === sessionRequestSeq) loadingSession.value = false;
  }
}

/** 回填当前会话已提交过的回答反馈（👍/👎 状态），失败不影响对话。 */
async function loadSessionFeedback(sessionId: string) {
  try {
    const res = await AiChatAPI.listFeedback({ session_id: sessionId, limit: 200 });
    if (res.data?.code !== 0) return;
    if (currentSessionId.value !== sessionId) return;
    const feedbackByMessageId = new Map<string, "up" | "down">();
    (res.data.data || []).forEach((item) => feedbackByMessageId.set(item.message_id, item.rating));
    messages.value.forEach((msg) => {
      if (msg.serverId) msg.feedback = feedbackByMessageId.get(msg.serverId);
    });
  } catch {
    // 反馈状态回填失败不影响聊天
  }
}

/** 提交对某条助手回答的反馈。👎 时让用户补充原因；同一消息重复提交会覆盖旧值。 */
async function handleFeedback(message: ChatMessage, rating: "up" | "down") {
  if (!currentSessionId.value || !message.serverId || message.feedbackPending) return;
  if (message.feedback === rating) return;

  const index = messages.value.indexOf(message);
  let question = "";
  for (let i = index - 1; i >= 0; i--) {
    const candidate = messages.value[i];
    if (candidate?.type === "user") {
      question = candidate.content;
      break;
    }
  }
  if (!question) {
    ElMessage.warning("未找到对应的提问，无法提交反馈");
    return;
  }

  let comment = "";
  if (rating === "down") {
    try {
      const { value } = await ElMessageBox.prompt(
        "可以补充说明哪里不满意，它会作为评测用例的判定标准（可留空）。",
        "回答不满意",
        {
          confirmButtonText: "提交反馈",
          cancelButtonText: "取消",
          inputType: "textarea",
          inputPlaceholder: "例如：结论正确但没有给出操作步骤",
        }
      );
      comment = (value || "").trim();
    } catch {
      // 用户取消了反馈
      return;
    }
  }

  message.feedbackPending = true;
  try {
    const res = await AiChatAPI.submitFeedback({
      session_id: currentSessionId.value,
      message_id: message.serverId,
      question,
      answer: message.content,
      rating,
      comment,
    });
    if (res.data?.code !== 0) {
      ElMessage.error(res.data?.msg || "反馈提交失败");
      return;
    }
    message.feedback = rating;
    ElMessage.success(rating === "up" ? "感谢反馈" : "已记录，这条回答可用于评测");
  } catch {
    ElMessage.error("反馈提交失败");
  } finally {
    message.feedbackPending = false;
  }
}

const handleSelectSession = async (session: ChatSession) => {
  if (!(await confirmLeaveConfig())) return;
  activePanel.value = null;
  await loadSessionById(session.id, `已切换到会话：${session.title}`);
};

async function handleOpenTaskSession(sessionId: string) {
  if (!(await confirmLeaveConfig())) return;
  activePanel.value = null;
  void loadSessionById(sessionId);
}

function handleAgentCodeChange(value: string | null) {
  agentCode.value = value;
}

async function handleUseTemplate(template: AiTemplate, mode: ChatMode, execute = false) {
  if (busy() || loadingSession.value) return;
  if (!(await confirmLeaveConfig())) return;
  activePanel.value = null;
  chatMode.value = mode;
  if (!execute) {
    chatInputRef.value?.setInput(template.prompt);
    ElMessage.success("模板已填入输入框");
    return;
  }
  if (!isConnected.value) {
    chatInputRef.value?.setInput(template.prompt);
    ElMessage.warning("AI 服务尚未连接，模板已填入输入框");
    return;
  }
  if (sending.value) {
    ElMessage.warning("当前任务仍在执行，请等待完成后再新建模板任务");
    return;
  }
  const draftDisableMemory = !currentSessionId.value && disableMemory.value;
  await handleNewSession();
  disableMemory.value = draftDisableMemory;
  chatMode.value = mode;
  void handleSendMessage(template.prompt);
}

function busy() {
  if (!sending.value && !creating.value) return false;
  ElMessage.info("请先停止生成或等待当前回复完成");
  return true;
}

const handleNewSession = async () => {
  if (busy()) return;
  if (!(await confirmLeaveConfig())) return;
  activePanel.value = null;
  loadingSession.value = false;
  agentCode.value = null;
  skillCodes.value = [];
  mcpServerCodes.value = [];
  chatMode.value = "project";
  chatInputRef.value?.reset();
  sessionRequestSeq++;
  currentSessionId.value = null;
  disableMemory.value = false;
  messages.value = [];
  sessionMetrics.value = null;
  error.value = "";
  if (isMobileViewport.value) isSidebarCollapsed.value = true;
  ElMessage.success("已开启新对话");
};

const handleClearChat = async () => {
  try {
    await ElMessageBox.confirm("开启新对话？已有记录仍可从侧栏查看。", "新对话", {
      confirmButtonText: "开启新对话",
      cancelButtonText: "取消",
    });
    await handleNewSession();
  } catch {
    // 用户取消，保留当前上下文。
  }
};

const toggleSidebar = () => {
  isSidebarCollapsed.value = !isSidebarCollapsed.value;
};

// ============ 生命周期 ============
onMounted(() => {
  syncSidebarForViewport();
  window.addEventListener("resize", syncSidebarForViewport);
  connectWebSocket();
});

onBeforeUnmount(() => {
  window.removeEventListener("resize", syncSidebarForViewport);
});
onUnmounted(disconnectWebSocket);

// KeepAlive 缓存切换：离开视图即断开，回到视图按需重连。
// 缺失 deactivated 时被缓存实例会持续占用 WebSocket 连接（登出后旧实例的连接也不会释放）。
onActivated(() => {
  if (!isConnected.value) connectWebSocket();
});
onDeactivated(disconnectWebSocket);
</script>

<style lang="scss" scoped>
/* 固定双栏，无分割线、无拖拽 */
.chat-shell {
  position: relative;
  display: flex;
  gap: 16px;
  height: 100%;
  min-height: 0;
}

.sidebar-container {
  flex: 0 0 auto;
  height: 100%;
  overflow: hidden;
  background: var(--default-box-color);
  border: 1px solid var(--el-border-color-light);
  border-radius: var(--fa-radius-md, 12px);
  box-shadow: var(--fa-shadow-card, 0 1px 2px rgb(16 24 40 / 4%));
  transition: width 0.3s ease;
}

.chat-container {
  overflow: hidden;
  background: var(--default-box-color);
  border: 1px solid var(--el-border-color-light);
  border-radius: var(--fa-radius-md, 12px);
  box-shadow: var(--fa-shadow-card, 0 1px 2px rgb(16 24 40 / 4%));
}

.chat-header {
  height: auto;
  padding: 0;
}

.chat-main {
  flex: 1;
  overflow: hidden;
}

.chat-panel {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
}

.chat-panel__header {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 4px 16px 12px;
}

.chat-panel__title {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.chat-panel__body {
  flex: 1;
  min-height: 0;
  padding: 0 20px 20px;
  overflow: auto;
}

.sidebar-backdrop {
  display: none;
}

@media (width <= 800px) {
  .chat-shell {
    gap: 0;
  }

  .sidebar-container.is-mobile {
    position: absolute;
    top: 0;
    bottom: 0;
    left: 0;
    z-index: 30;
    width: 220px;
    max-width: 82%;
    box-shadow: 0 12px 32px rgb(15 23 42 / 18%);
  }

  .sidebar-container.is-mobile.collapsed {
    display: none;
  }

  .sidebar-backdrop {
    position: absolute;
    inset: 0;
    z-index: 20;
    display: block;
    background: rgb(15 23 42 / 32%);
    border-radius: var(--fa-radius-md, 12px);
  }
}

.chat-footer {
  flex: none;
  max-height: 65%;
  overflow: auto;
  &.is-empty {
    display: flex;
    flex: 1;
    min-height: 0;
    max-height: none;
  }
  .composer {
    width: min(100%, 840px);
    margin: auto;
    padding: 12px 0 20px;
  }
  h2 {
    margin: 0 0 16px;
    text-align: center;
    font-size: clamp(22px, 3vw, 30px);
    font-weight: 600;
    color: var(--el-text-color-primary);
  }
}
</style>
