<template>
  <ElDrawer
    v-model="drawerOpen"
    direction="rtl"
    :with-header="false"
    :size="drawerSize"
    class="ai-assistant-drawer"
    append-to-body
    @open="handleOpen"
  >
    <div class="ai-assistant-resizer" title="拖动调整宽度" @pointerdown="onResizeStart" />
    <div class="ai-assistant-panel">
      <header class="ai-assistant-panel__header">
        <div class="ai-assistant-panel__title">
          <span class="ai-assistant-panel__mark">
            <FaSvgIcon :icon="assistantIcon" />
          </span>
          <span>AI 智能助手</span>
        </div>
        <button
          type="button"
          class="ai-assistant-panel__close"
          aria-label="关闭 AI 助手"
          @click="handleClose"
        >
          <FaSvgIcon icon="ri:close-line" />
        </button>
      </header>

      <div class="ai-assistant-panel__body">
        <div class="ai-command-intro">
          <span class="ai-command-intro__eyebrow">QUICK ACTION</span>
          <h3>需要我做什么？</h3>
          <p>用一句话描述想打开的页面，AI 会帮你跳转。</p>
        </div>

        <ElInput
          v-model="command"
          type="textarea"
          :autosize="{ minRows: 2, maxRows: 4 }"
          resize="none"
          placeholder="例如：打开用户管理，或进入系统日志"
          :disabled="loading"
          @keydown.ctrl.enter="handleExecute"
        />

        <div class="ai-command-examples">
          <div class="ai-command-examples__head">
            <span>快捷命令</span>
            <span>点击填入</span>
          </div>
          <button
            v-for="example in examples"
            :key="example"
            type="button"
            class="ai-command-example"
            @click="command = example"
          >
            <span>{{ example }}</span>
            <FaSvgIcon icon="ri:arrow-right-up-line" />
          </button>
        </div>

        <div v-if="response" class="ai-command-response">
          <ElAlert :title="response.explanation" type="success" :closable="false" show-icon />
          <div v-if="response.action" class="ai-command-action">
            <div class="ai-command-action__head">导航建议</div>
            <div class="ai-command-action__body">
              <ElIcon><Position /></ElIcon>
              跳转到 <strong>{{ response.action.pageName }}</strong>
            </div>
          </div>
        </div>
      </div>

      <footer class="ai-assistant-panel__footer">
        <span class="ai-command-hint">Ctrl + Enter 发送</span>
        <div class="ai-command-actions">
          <ElButton text @click="openWorkspace">打开完整助手</ElButton>
          <ElButton type="primary" :loading="loading" @click="handleExecute">
            <ElIcon><MagicStick /></ElIcon>
            开始导航
          </ElButton>
        </div>
      </footer>
    </div>
  </ElDrawer>
</template>

<script setup lang="ts">
defineOptions({ name: "FaAiAssistant" });

import { onBeforeUnmount, ref, computed } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { MagicStick, Position } from "@element-plus/icons-vue";
import { useSettingsStore } from "@stores";
import { AiChatAPI, ChatSession, ChatSessionDetail } from "@/api/module_ai/chat";
import {
  isDirectNavigationCommand,
  resolveAssistantNavigation,
  type AssistantNavigationAction,
} from "@/utils/ai-assistant-navigation";

type AiAction = AssistantNavigationAction;

type AiResponse = {
  explanation: string;
  action: AiAction | null;
};

const router = useRouter();
const settingsStore = useSettingsStore();

// 悬浮助手图标：比默认 ai 图标更有机器人形态
const assistantIcon = "ri:sparkling-line";

// 状态管理
const drawerOpen = computed({
  get: () => settingsStore.aiAssistantOpen,
  set: (value: boolean) => {
    settingsStore.aiAssistantOpen = value;
  },
});

const drawerWidth = useStorage<number>("vea:ui:ai_assistant_width", 460);
const drawerSize = computed(() => `${drawerWidth.value}px`);
let resizing = false;
let resizeStartX = 0;
let resizeStartWidth = 0;

function onResizeStart(event: PointerEvent): void {
  if (event.button !== 0) return;
  event.preventDefault();
  resizing = true;
  resizeStartX = event.clientX;
  resizeStartWidth = drawerWidth.value;
  window.addEventListener("pointermove", onResizeMove);
  window.addEventListener("pointerup", onResizeEnd, { once: true });
  document.body.style.cursor = "col-resize";
  document.body.style.userSelect = "none";
}

function onResizeMove(event: PointerEvent): void {
  if (!resizing) return;
  const maxWidth = Math.max(360, Math.min(900, window.innerWidth - 48));
  const next = resizeStartWidth + (resizeStartX - event.clientX);
  drawerWidth.value = Math.min(Math.max(next, 360), maxWidth);
}

function onResizeEnd(): void {
  resizing = false;
  window.removeEventListener("pointermove", onResizeMove);
  document.body.style.cursor = "";
  document.body.style.userSelect = "";
}

const command = ref("");
const loading = ref(false);
const response = ref<AiResponse | null>(null);

// 会话管理
const sessions = ref<ChatSession[]>([]);
const currentSessionId = ref<string | null>(null);
const currentSession = ref<ChatSessionDetail | null>(null);
const sessionLoading = ref(false);

// 快捷命令示例
const examples = ["打开用户管理", "进入角色管理页面", "前往菜单管理", "查看系统日志"];

// 加载会话列表
const loadSessions = async () => {
  try {
    sessionLoading.value = true;
    const response = await AiChatAPI.getSessionList({ page_no: 1, page_size: 100 });
    if (response.data?.success) {
      sessions.value = response.data.data?.items || [];
    }
  } catch (error) {
    console.error("加载会话列表失败:", error);
  } finally {
    sessionLoading.value = false;
  }
};

// 加载会话详情
const loadSessionDetail = async (sessionId: string) => {
  try {
    sessionLoading.value = true;
    const response = await AiChatAPI.getSessionDetail(sessionId);
    if (response.data?.success) {
      currentSessionId.value = sessionId;
      currentSession.value = response.data.data;
    } else {
      ElMessage.error("获取会话详情失败");
    }
  } catch (error) {
    console.error("获取会话详情失败:", error);
    ElMessage.error("获取会话详情失败");
  } finally {
    sessionLoading.value = false;
  }
};

function openWorkspace(): void {
  drawerOpen.value = false;
  const resolved = router.resolve("/ai/chat");
  window.open(resolved.href, "_blank", "noopener,noreferrer");
}

// 打开抽屉
const handleOpen = () => {
  command.value = "";
  response.value = null;
  loadSessions();
};

// 关闭抽屉
const handleClose = () => {
  drawerOpen.value = false;
  command.value = "";
  response.value = null;
};

// 执行命令
const handleExecute = async () => {
  const rawCommand = command.value.trim();
  if (!rawCommand) {
    ElMessage.warning("请输入命令");
    return;
  }

  // 明确的纯跳转命令直接执行，不调用模型
  if (isDirectNavigationCommand(rawCommand)) {
    const action = resolveAssistantNavigation(rawCommand);
    if (action) {
      response.value = {
        explanation: `正在前往${action.pageName}`,
        action,
      };
      await executeAction(action);
    }
    return;
  }

  loading.value = true;

  try {
    // 调用 AI API 解析命令
    const result = await AiChatAPI.chat({
      message: rawCommand,
      session_id: currentSessionId.value || undefined,
      use_tools: false,
    });

    if (!result.data.success) {
      ElMessage.error(result.data.msg || "命令解析失败");
      return;
    }

    // 更新会话ID
    if (result.data.data?.session_id) {
      currentSessionId.value = result.data.data.session_id;
      // 重新加载会话列表和详情
      await loadSessions();
      await loadSessionDetail(result.data.data.session_id);
    }

    const action = resolveAssistantNavigation(rawCommand);
    response.value = {
      explanation: result.data.data?.response ?? "已为你找到相关页面",
      action,
    };

    if (action) {
      await executeAction(action);
    }
  } catch (error: any) {
    console.error("AI 命令执行失败:", error);
    ElMessage.error(error.message || "命令执行失败");
  } finally {
    loading.value = false;
  }
};

// 定时器引用（用于清理）
let navigationTimer: ReturnType<typeof setTimeout> | null = null;

// 跳转到助手建议的页面
const executeAction = async (action: AiAction) => {
  if (router.currentRoute.value.path === action.path) {
    ElMessage.info(`您已经在 ${action.pageName} 页面了`);
    handleClose();
    return;
  }

  ElMessage.success(`正在跳转到 ${action.pageName}...`);
  if (navigationTimer) {
    clearTimeout(navigationTimer);
  }
  navigationTimer = setTimeout(() => {
    navigationTimer = null;
    router.push(action.path);
    handleClose();
  }, 800);
};

onBeforeUnmount(() => {
  onResizeEnd();
  if (navigationTimer) {
    clearTimeout(navigationTimer);
    navigationTimer = null;
  }
});
</script>

<style scoped lang="scss">
:global(.ai-assistant-popover) {
  max-width: calc(100vw - 24px);
  overflow: hidden;
}

/* 无外圈悬浮入口：直接放大 AI 图标，点击后从右侧推出 */
.ai-assistant-fab {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  padding: 0;
  color: var(--el-color-primary);
  touch-action: none;
  cursor: grab;
  user-select: none;
  background: transparent;
  border: 0;
  border-radius: 0;
  transition:
    transform 0.2s ease,
    filter 0.2s ease;

  .fa-svg-icon {
    display: block;
    width: 48px;
    height: 48px;
    font-size: 48px;
    line-height: 1;
    filter: drop-shadow(0 4px 10px rgb(15 23 42 / 18%));
    transform-origin: 50% 72%;
    animation: ai-robot-idle 5.2s ease-in-out infinite;
  }

  &:hover .fa-svg-icon {
    animation: ai-robot-react 0.75s ease-in-out;
  }

  &.is-open .fa-svg-icon {
    animation: ai-robot-happy 1.8s ease-in-out infinite;
  }

  &.is-busy .fa-svg-icon {
    animation: ai-robot-working 0.55s ease-in-out infinite;
  }

  &:hover {
    filter: drop-shadow(0 8px 18px rgb(15 23 42 / 24%));
    transform: translateY(-2px) scale(1.04);
  }

  &:focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 4px;
  }
}

.ai-assistant-collapsed {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  padding: 0;
  color: var(--el-color-primary);
  cursor: pointer;
  background: transparent;
  border: 0;
  border-radius: 0;

  .fa-svg-icon {
    width: 30px;
    height: 30px;
  }
}

.ai-assistant-panel {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: min(680px, 78vh);
  background: var(--default-box-color);
}

.ai-assistant-panel__header {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.ai-assistant-panel__title {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 14px;
  font-weight: 650;
  color: var(--el-text-color-primary);
}

.ai-assistant-panel__mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  font-size: 18px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 7px;
}

.ai-assistant-panel__close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  padding: 0;
  color: var(--el-text-color-secondary);
  cursor: pointer;
  background: transparent;
  border: 0;
  border-radius: 6px;

  &:hover {
    color: var(--el-color-primary);
    background: var(--el-fill-color-light);
  }
}

.ai-assistant-panel__body {
  flex: 1;
  min-height: 0;
  padding: 18px;
  overflow-y: auto;
}

.ai-command-intro {
  margin-bottom: 14px;

  h3 {
    margin: 0 0 5px;
    font-size: 18px;
    font-weight: 650;
    color: var(--el-text-color-primary);
    letter-spacing: -0.02em;
  }

  p {
    margin: 0;
    font-size: 12px;
    line-height: 1.6;
    color: var(--el-text-color-secondary);
  }
}

.ai-command-intro__eyebrow {
  display: block;
  margin-bottom: 6px;
  font-size: 10px;
  font-weight: 700;
  color: var(--el-color-primary);
  letter-spacing: 0.16em;
}

.ai-command-examples {
  margin-top: 14px;
}

.ai-command-examples__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 7px;
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.ai-command-example {
  display: flex;
  gap: 10px;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding: 9px 10px;
  font-size: var(--fa-font-md);
  line-height: 1.5;
  color: var(--el-text-color-regular);
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: 0;
  border-bottom: 1px solid var(--el-border-color-lighter);
  transition:
    color 0.16s ease,
    background-color 0.16s ease;

  &:first-of-type {
    border-top: 1px solid var(--el-border-color-lighter);
  }

  &:hover {
    color: var(--el-color-primary);
    background: var(--el-fill-color-light);
  }

  .fa-svg-icon {
    flex: 0 0 auto;
    color: var(--el-text-color-placeholder);
  }
}

.ai-command-response {
  margin-top: 16px;
}

.ai-command-action {
  padding: 10px 12px;
  margin-top: 10px;
  background: var(--el-fill-color-light);
  border-radius: 8px;
}

.ai-command-action__head {
  margin-bottom: 6px;
  font-size: 11px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.ai-command-action__body {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  align-items: center;
  font-size: 12px;
  color: var(--el-text-color-regular);
}

.ai-assistant-panel__footer {
  display: flex;
  flex: 0 0 auto;
  gap: 10px;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  border-top: 1px solid var(--el-border-color-lighter);
}

.ai-command-hint {
  font-size: 10px;
  color: var(--el-text-color-placeholder);
}

.ai-command-actions {
  display: flex;
  gap: 4px;
  align-items: center;
}

/* 机器人待机：轻微悬浮 + 左右张望 */
@keyframes ai-robot-idle {
  0%,
  100% {
    transform: translate3d(0, 0, 0) rotate(0deg);
  }

  18% {
    transform: translate3d(-1px, -2px, 0) rotate(-2.5deg);
  }

  34% {
    transform: translate3d(0, -1px, 0) rotate(0deg);
  }

  52% {
    transform: translate3d(1px, -2px, 0) rotate(2.5deg);
  }

  70% {
    transform: translate3d(0, 0, 0) rotate(0deg);
  }
}

/* 鼠标靠近：抬头 + 小幅歪头 */
@keyframes ai-robot-react {
  0% {
    transform: translateY(0) rotate(0deg) scale(1);
  }

  35% {
    transform: translateY(-5px) rotate(-5deg) scale(1.06);
  }

  70% {
    transform: translateY(-2px) rotate(3deg) scale(1.03);
  }

  100% {
    transform: translateY(0) rotate(0deg) scale(1);
  }
}

/* 面板展开：轻轻点头 */
@keyframes ai-robot-happy {
  0%,
  100% {
    transform: translateY(0) rotate(0deg);
  }

  50% {
    transform: translateY(-3px) rotate(-3deg);
  }
}

/* 执行命令：机器人工作抖动 */
@keyframes ai-robot-working {
  0%,
  100% {
    transform: translate3d(0, 0, 0) rotate(-1deg);
  }

  25% {
    transform: translate3d(-2px, -2px, 0) rotate(2deg);
  }

  50% {
    transform: translate3d(2px, 0, 0) rotate(-2deg);
  }

  75% {
    transform: translate3d(-1px, 1px, 0) rotate(1deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .ai-assistant-fab .fa-svg-icon,
  .ai-assistant-fab:hover .fa-svg-icon,
  .ai-assistant-fab.is-open .fa-svg-icon,
  .ai-assistant-fab.is-busy .fa-svg-icon {
    animation: none;
  }
}

/* 抽屉形态：左侧可拖动调宽 */
:global(.ai-assistant-drawer .el-drawer__body) {
  position: relative;
  height: 100%;
  padding: 0;
  overflow: hidden;
}

.ai-assistant-drawer .ai-assistant-panel {
  height: 100%;
}

.ai-assistant-resizer {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  z-index: 3;
  width: 6px;
  cursor: col-resize;
  background: transparent;
  transition: background-color 0.16s ease;
}

.ai-assistant-resizer:hover,
.ai-assistant-resizer:active {
  background: color-mix(in srgb, var(--el-color-primary) 35%, transparent);
}
</style>
