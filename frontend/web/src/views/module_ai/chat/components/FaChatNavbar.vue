<template>
  <div class="chat-navbar">
    <div class="navbar-left">
      <button
        class="collapse-btn"
        :aria-label="props.isSidebarCollapsed ? '展开侧栏' : '折叠侧栏'"
        @click="toggleSidebar"
      >
        <FaSvgIcon
          v-if="!props.isSidebarCollapsed"
          icon="ri:sidebar-fold-line"
          class="collapse-icon size-6"
        />
        <FaSvgIcon v-else icon="ri:sidebar-unfold-line" class="collapse-icon size-6" />
      </button>
    </div>

    <div class="navbar-right fa-button-flat">
      <span v-if="metrics && metrics.total_tokens" class="navbar-usage">
        {{ metrics.total_tokens }} tokens · {{ formatDuration(metrics.duration) }}
      </span>
      <slot name="actions" />
      <ElButton
        text
        :loading="connectionStatus === 'connecting'"
        :title="isConnected ? '点击断开连接' : connectionStatusText"
        @click="handleToggleConnection"
      >
        <span v-if="isConnected" class="status-dot" />
        {{ connectionStatus === "disconnected" ? "重新连接" : connectionStatusText }}
      </ElButton>
      <ElButton v-if="hasMessages" text :icon="Plus" @click="handleClearChat"> 新对话 </ElButton>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Plus } from "@element-plus/icons-vue";
import type { SessionMetrics } from "../types";

interface Props {
  connectionStatus: "connected" | "connecting" | "disconnected";
  isConnected: boolean;
  messageCount: number;
  metrics?: SessionMetrics | null;
  isSidebarCollapsed?: boolean;
}

interface Emits {
  (e: "clear-chat"): void;
  (e: "toggle-connection"): void;
  (e: "toggle-sidebar"): void;
}

const props = withDefaults(defineProps<Props>(), {
  isSidebarCollapsed: false,
});
const emit = defineEmits<Emits>();

const connectionStatusText = computed(() => {
  switch (props.connectionStatus) {
    case "connected":
      return "已连接";
    case "connecting":
      return "连接中...";
    case "disconnected":
      return "未连接";
    default:
      return "未知状态";
  }
});

const hasMessages = computed(() => props.messageCount > 0);

function formatDuration(seconds = 0) {
  if (seconds < 1) return `${Math.round(seconds * 1000)}ms`;
  return `${seconds.toFixed(1)}s`;
}

const handleClearChat = () => emit("clear-chat");
const handleToggleConnection = () => emit("toggle-connection");
const toggleSidebar = () => emit("toggle-sidebar");
</script>

<style lang="scss" scoped>
.chat-navbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;

  .navbar-left {
    display: flex;
    gap: 12px;
    align-items: center;
  }

  .navbar-usage {
    font-size: 12px;
    color: var(--el-text-color-secondary);
    white-space: nowrap;
  }

  .navbar-title {
    font-size: 16px;
    font-weight: 600;
    color: var(--el-text-color-primary);
  }

  .navbar-right {
    display: flex;
    flex-wrap: nowrap;
    gap: 12px;
    align-items: center;
  }
}

.collapse-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  padding: 0;
  color: var(--el-text-color-regular);
  cursor: pointer;
  background: transparent;
  border: none;
  border-radius: 4px;
  transition:
    background-color 0.2s,
    color 0.2s;

  &:hover {
    color: var(--el-color-primary);
    background: var(--el-color-primary-light-9);
  }

  &:focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  .collapse-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }

  & > div {
    color: inherit;
  }
}

.status-dot {
  width: 7px;
  height: 7px;
  margin-right: 6px;
  background: var(--el-color-success);
  border-radius: 50%;
}
@media (width <= 640px) {
  .chat-navbar .navbar-usage {
    display: none;
  }
  .chat-navbar .navbar-right {
    gap: 0;
  }
}
</style>
