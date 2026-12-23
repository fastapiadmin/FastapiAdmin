<template>
  <div :class="['message-group', message.type]">
    <div class="message-avatar">
      <div v-if="message.type === 'user'" class="user-avatar">
        <ElIcon><FaSvgIcon icon="ri:user-3-line" /></ElIcon>
      </div>
      <div v-else class="ai-avatar">
        <ElIcon><ChatDotRound /></ElIcon>
      </div>
    </div>
    <div class="message-content">
      <div class="message-header">
        <strong class="sender-name">
          {{ message.type === "user" ? userName : "FA助手" }}
        </strong>
      </div>
      <div class="message-body">
        <div v-if="message.files && message.files.length > 0" class="message-files">
          <div v-for="file in message.files" :key="file.id" class="attached-file">
            <ElIcon class="file-icon"><FaSvgIcon icon="ri:file-text-line" /></ElIcon>
            <span class="file-name">{{ file.name }}</span>
            <span class="file-size">{{ formatFileSize(file.size) }}</span>
          </div>
        </div>
        <ElButton
          v-if="message.content.length > 200"
          text
          size="small"
          :icon="message.collapsed ? ArrowDown : ArrowUp"
          class="fold-button"
          @click="handleToggleFold"
        >
          {{ message.collapsed ? "展开" : "收起" }}
        </ElButton>
        <div class="message-text" :class="{ collapsed: message.collapsed }">
          <FaMarkdownRenderer
            :content="message.content"
            :max-length="message.collapsed ? 200 : undefined"
          />
        </div>
        <div v-if="message.type === 'assistant' && message.loading" class="tool-status">
          <span class="tool-status__dot"></span>
          {{ message.toolStatus ? `正在查询：${message.toolStatus}` : "正在思考…" }}
        </div>
        <div
          v-if="message.type === 'assistant' && message.loading && !message.content"
          class="typing-indicator"
        >
          <div class="typing-dots">
            <span></span>
            <span></span>
            <span></span>
          </div>
        </div>
      </div>
      <div v-if="message.content" class="message-footer" :class="message.type">
        <template v-if="message.type === 'user'">
          <span class="message-time">{{ messageTime }}</span>
          <ElButton
            text
            size="small"
            :icon="CopyDocument"
            class="copy-button"
            aria-label="复制消息"
            title="复制消息"
            @click="handleCopy"
          />
        </template>
        <template v-else>
          <ElButton
            text
            size="small"
            :icon="CopyDocument"
            class="copy-button"
            aria-label="复制消息"
            title="复制消息"
            @click="handleCopy"
          />
          <div v-if="canRate" class="message-feedback">
            <ElButton
              text
              size="small"
              class="feedback-button"
              :class="{ 'is-active': message.feedback === 'up' }"
              :disabled="message.feedbackPending"
              aria-label="回答有帮助"
              title="回答有帮助"
              @click="handleFeedback('up')"
            >
              <FaSvgIcon icon="ri:thumb-up-line" />
            </ElButton>
            <ElButton
              text
              size="small"
              class="feedback-button"
              :class="{ 'is-active': message.feedback === 'down' }"
              :disabled="message.feedbackPending"
              aria-label="回答没帮助"
              title="回答没帮助"
              @click="handleFeedback('down')"
            >
              <FaSvgIcon icon="ri:thumb-down-line" />
            </ElButton>
            <span v-if="message.feedbackPending" class="feedback-hint">提交中…</span>
            <span v-else-if="message.feedback" class="feedback-hint">
              {{ message.feedback === "up" ? "已赞" : "已踩" }}
            </span>
          </div>
          <span class="message-time">{{ messageTime }}</span>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ElMessage } from "element-plus";
import { ChatDotRound, CopyDocument, ArrowDown, ArrowUp } from "@element-plus/icons-vue";
import { useUserStoreHook } from "@stores";
import { formatToDateTime } from "@utils";
import type { ChatMessage } from "../types";

interface Props {
  message: ChatMessage;
}

interface Emits {
  (e: "toggle-fold"): void;
  (e: "feedback", rating: "up" | "down"): void;
}

const props = defineProps<Props>();
const emit = defineEmits<Emits>();

const userStore = useUserStoreHook();

const userName = computed(() => userStore.basicInfo.name || "用户");

const messageTime = computed(() =>
  props.message.timestamp ? formatToDateTime(props.message.timestamp, "YYYY-MM-DD HH:mm") : ""
);

const canRate = computed(
  () =>
    props.message.type === "assistant" &&
    !props.message.loading &&
    Boolean(props.message.serverId) &&
    Boolean(props.message.content)
);

const handleToggleFold = () => {
  emit("toggle-fold");
};

const handleFeedback = (rating: "up" | "down") => {
  emit("feedback", rating);
};

const handleCopy = async () => {
  try {
    await navigator.clipboard.writeText(props.message.content);
    ElMessage.success("已复制到剪贴板");
  } catch {
    const textArea = document.createElement("textarea");
    textArea.value = props.message.content;
    document.body.appendChild(textArea);
    textArea.select();
    document.execCommand("copy");
    document.body.removeChild(textArea);
    ElMessage.success("已复制到剪贴板");
  }
};

const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return "0 B";
  const k = 1024;
  const sizes = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return Math.round((bytes / Math.pow(k, i)) * 100) / 100 + " " + sizes[i];
};
</script>

<style lang="scss" scoped>
.message-group {
  display: flex;
  gap: 16px;
  margin-bottom: 16px;

  .message-avatar {
    flex-shrink: 0;

    .user-avatar {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 32px;
      height: 32px;
      font-size: 14px;
      color: white;
      background: var(--el-color-primary);
      border-radius: 6px;
    }

    .ai-avatar {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 32px;
      height: 32px;
      font-size: 14px;
      color: white;
      background: var(--el-color-success);
      border-radius: 6px;
    }
  }

  .message-content {
    flex: 1;
    min-width: 0;

    .message-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 8px;

      .sender-name {
        font-size: 14px;
        font-weight: 600;
        color: var(--el-text-color-primary);
      }
    }

    .message-footer {
      display: flex;
      gap: 4px;
      align-items: center;
      margin-top: 6px;
      color: var(--el-text-color-secondary);

      .copy-button {
        padding: 4px;
        font-size: 12px;
        color: inherit;

        &:hover {
          color: var(--el-color-primary);
        }
      }

      .message-time {
        padding: 0 2px;
        font-size: 12px;
        font-variant-numeric: tabular-nums;
        line-height: 24px;
        color: inherit;
        white-space: nowrap;
      }

      .message-feedback {
        display: flex;
        gap: 4px;
        align-items: center;

        .feedback-button {
          height: 24px;
          padding: 0 6px;
          margin-left: 0;
          font-size: 14px;
          color: var(--el-text-color-secondary);

          &:hover,
          &.is-active {
            color: var(--el-color-primary);
          }

          &.is-active {
            background: var(--el-color-primary-light-9);
          }
        }

        .feedback-hint {
          font-size: 12px;
          color: var(--el-text-color-secondary);
        }
      }
    }

    .message-body {
      .message-files {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 12px;

        .attached-file {
          display: flex;
          gap: 6px;
          align-items: center;
          padding: 8px 12px;
          font-size: 12px;
          background: var(--el-fill-color-light);
          border-radius: 6px;

          .file-icon {
            font-size: 16px;
            color: var(--el-color-primary);
          }

          .file-name {
            max-width: 120px;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
          }

          .file-size {
            color: var(--el-text-color-secondary);
          }
        }
      }

      .fold-button {
        padding: 0;
        margin-bottom: 8px;
        font-size: 12px;
        color: var(--el-text-color-secondary);

        &:hover {
          color: var(--el-color-primary);
        }
      }

      .message-text {
        font-size: 16px;
        line-height: 1.6;
        color: var(--el-text-color-primary);
        transition:
          max-height 0.25s ease,
          opacity 0.2s ease;

        &.collapsed {
          position: relative;
          max-height: 120px;
          overflow: hidden;

          &::after {
            position: absolute;
            right: 0;
            bottom: 0;
            left: 0;
            height: 60px;
            content: "";
            background: linear-gradient(
              transparent,
              var(--chat-area-bg, var(--el-bg-color-overlay))
            );
          }
        }
      }

      .tool-status {
        display: inline-flex;
        gap: 7px;
        align-items: center;
        margin-top: 8px;
        font-size: 12px;
        color: var(--el-text-color-secondary);
      }

      .tool-status__dot {
        width: 6px;
        height: 6px;
        background: var(--el-color-primary);
        border-radius: 50%;
        animation: tool-pulse 1.2s ease-in-out infinite;
      }

      @keyframes tool-pulse {
        0%,
        100% {
          opacity: 0.35;
          transform: scale(0.9);
        }

        50% {
          opacity: 1;
          transform: scale(1.1);
        }
      }

      .typing-indicator {
        display: flex;
        align-items: center;
        padding: 8px 0;

        .typing-dots {
          display: flex;
          gap: 4px;

          span {
            width: 8px;
            height: 8px;
            background: var(--el-text-color-secondary);
            border-radius: 50%;
            animation: typing 1.4s infinite ease-in-out;

            &:nth-child(1) {
              animation-delay: 0s;
            }

            &:nth-child(2) {
              animation-delay: 0.2s;
            }

            &:nth-child(3) {
              animation-delay: 0.4s;
            }
          }
        }
      }
    }
  }

  &.user {
    flex-direction: row-reverse;

    .message-content {
      display: flex;
      flex-direction: column;
      align-items: flex-end;

      .message-header {
        .sender-name {
          text-align: right;
        }
      }

      .message-body .message-text {
        padding: 10px 14px;
        background: var(--el-color-primary-light-9);
        border: 1px solid var(--el-border-color-light);
        border-radius: 12px;

        &.collapsed::after {
          background: linear-gradient(transparent, var(--el-color-primary-light-9));
        }
      }
    }
  }

  &.assistant {
    .message-content {
      display: flex;
      flex-direction: column;
      align-items: flex-start;
    }
  }
}

@keyframes typing {
  0%,
  60%,
  100% {
    transform: translateY(0);
  }

  30% {
    transform: translateY(-4px);
  }
}
</style>

<!-- 暗色下覆盖 highlight.js 亮色主题，避免代码块发白底 -->
<style lang="scss">
html.dark .chat-messages .message-text .markdown-content {
  pre.hljs,
  code.hljs {
    color: var(--el-text-color-regular);
    background: var(--el-fill-color);
  }

  .hljs-comment,
  .hljs-quote {
    color: var(--el-text-color-secondary);
  }

  .hljs-keyword,
  .hljs-selector-tag,
  .hljs-built_in {
    color: var(--el-color-primary);
  }

  .hljs-string,
  .hljs-title,
  .hljs-attr {
    color: var(--el-color-success);
  }

  .hljs-number,
  .hljs-literal {
    color: var(--el-color-warning);
  }
}
</style>
