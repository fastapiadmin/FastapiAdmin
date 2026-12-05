<template>
  <div class="welcome-screen">
    <div class="welcome-content">
      <div class="ai-logo">
        <ElIcon size="56"><ChatDotRound /></ElIcon>
      </div>
      <p class="welcome-eyebrow">FA ASSISTANT</p>
      <h1>FA 助手，我帮你</h1>
      <p class="welcome-subtitle">
        今天帮你做些什么？可以对话、分析、写代码，也可以把重复工作交给任务流。
      </p>

      <div class="capability-tabs" aria-label="能力分类">
        <button
          v-for="category in categories"
          :key="category.label"
          type="button"
          class="capability-chip"
          @click="handlePromptClick(category.prompt)"
        >
          <FaSvgIcon :icon="category.icon" />
          {{ category.label }}
        </button>
      </div>

      <div class="suggestion-list">
        <button
          v-for="card in promptCards"
          :key="card.prompt"
          type="button"
          class="suggestion-item"
          @click="handlePromptClick(card.prompt)"
        >
          <span class="suggestion-icon">
            <FaSvgIcon :icon="card.icon" />
          </span>
          <span class="suggestion-copy">
            <strong>{{ card.title }}</strong>
            <small>{{ card.body }}</small>
          </span>
          <FaSvgIcon icon="ri:arrow-right-up-line" class="suggestion-arrow" />
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ChatDotRound } from "@element-plus/icons-vue";

defineOptions({ name: "FaWelcomeScreen" });

interface Emits {
  (e: "prompt-click", prompt: string): void;
}

const emit = defineEmits<Emits>();

const categories = [
  { label: "文档处理", icon: "ri:file-text-line", prompt: "帮我整理一份结构清晰的工作文档" },
  { label: "数据分析", icon: "ri:bar-chart-2-line", prompt: "帮我分析一组业务数据并给出结论" },
  { label: "代码开发", icon: "ri:code-s-slash-line", prompt: "帮我设计并实现一个功能模块" },
  { label: "流程自动化", icon: "ri:flow-chart", prompt: "帮我设计一个可以自动执行的业务流程" },
  { label: "任务协作", icon: "ri:task-line", prompt: "帮我拆解一个复杂任务并制定执行计划" },
];

const promptCards = [
  {
    title: "系统介绍",
    body: "快速了解 FastApiAdmin 能做什么",
    prompt: "请介绍一下FastApiAdmin系统",
    icon: "ri:book-open-line",
  },
  {
    title: "开发指导",
    body: "在系统中创建一个新的业务模块",
    prompt: "如何在系统中创建新的模块？",
    icon: "ri:code-box-line",
  },
  {
    title: "权限管理",
    body: "理解角色、菜单与数据权限的关系",
    prompt: "系统的权限管理是如何工作的？",
    icon: "ri:shield-user-line",
  },
  {
    title: "性能优化",
    body: "定位瓶颈并制定优化方案",
    prompt: "如何优化系统的性能？",
    icon: "ri:speed-up-line",
  },
];

function handlePromptClick(prompt: string) {
  emit("prompt-click", prompt);
}
</script>

<style scoped lang="scss">
.welcome-screen {
  display: flex;
  flex-direction: column;
  align-items: center;
  height: 100%;
  padding: 24px;
  overflow-y: auto;
  text-align: center;
}

.welcome-content {
  display: flex;
  flex-direction: column;
  justify-content: center;
  width: 100%;
  max-width: 960px;
  min-height: 100%;
  margin: 0 auto;
}

.ai-logo {
  margin-bottom: 18px;
  color: var(--el-color-primary);
}

.welcome-eyebrow {
  margin: 0 0 10px;
  font-size: 11px;
  font-weight: 700;
  color: var(--el-color-primary);
  letter-spacing: 0.18em;
}

.welcome-content h1 {
  margin: 0 0 14px;
  font-size: 36px;
  font-weight: 650;
  color: var(--el-text-color-primary);
  letter-spacing: -0.04em;
}

.welcome-subtitle {
  max-width: 580px;
  margin: 0 auto 26px;
  font-size: 15px;
  line-height: 1.7;
  color: var(--el-text-color-secondary);
}

.capability-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
  margin-bottom: 22px;
}

.capability-chip {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 7px 12px;
  font-size: 12px;
  color: var(--el-text-color-regular);
  cursor: pointer;
  background: var(--el-fill-color-light);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 999px;
  transition:
    color 0.16s ease,
    background-color 0.16s ease,
    border-color 0.16s ease;

  &:hover {
    color: var(--el-color-primary);
    background: color-mix(in srgb, var(--el-color-primary) 8%, var(--el-fill-color-light));
    border-color: color-mix(in srgb, var(--el-color-primary) 30%, var(--el-border-color-lighter));
  }
}

.suggestion-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  max-width: 760px;
  margin: 0 auto;
  text-align: left;
}

.suggestion-item {
  display: flex;
  gap: 12px;
  align-items: center;
  width: 100%;
  padding: 12px 14px;
  color: inherit;
  cursor: pointer;
  background: var(--el-bg-color-overlay);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 10px;
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease,
    transform 0.16s ease;

  &:hover {
    border-color: color-mix(in srgb, var(--el-color-primary) 32%, var(--el-border-color-lighter));
    box-shadow: var(--el-box-shadow-light);
    transform: translateY(-1px);
  }

  &:focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }
}

.suggestion-icon {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 9%, transparent);
  border-radius: 8px;
}

.suggestion-copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  min-width: 0;

  strong {
    font-size: 13px;
    font-weight: 600;
    color: var(--el-text-color-primary);
  }

  small {
    overflow: hidden;
    text-overflow: ellipsis;
    font-size: 12px;
    color: var(--el-text-color-secondary);
    white-space: nowrap;
  }
}

.suggestion-arrow {
  flex: 0 0 auto;
  color: var(--el-text-color-placeholder);
}

@media (height <= 800px) {
  .welcome-screen {
    padding: 16px;
  }

  .ai-logo {
    margin-bottom: 10px;
  }

  .welcome-content h1 {
    margin-bottom: 8px;
    font-size: 30px;
  }

  .welcome-subtitle {
    margin-bottom: 16px;
  }

  .capability-tabs {
    margin-bottom: 14px;
  }

  .suggestion-item {
    padding: 9px 12px;
  }
}

@media (width <= 640px) {
  .welcome-screen {
    padding: 10px 12px;
  }

  /* 移动端消息区高度有限：隐藏次要品牌信息，优先保留标题/分类/建议 */
  .ai-logo,
  .welcome-eyebrow {
    display: none;
  }

  .welcome-content {
    justify-content: flex-start;
  }

  .welcome-content h1 {
    margin-bottom: 6px;
    font-size: 26px;
  }

  .welcome-subtitle {
    margin-bottom: 12px;
    font-size: 13px;
  }

  .capability-tabs {
    gap: 6px;
    justify-content: flex-start;
    margin-bottom: 12px;
  }

  .suggestion-list {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 6px;
  }

  .suggestion-item {
    gap: 8px;
    padding: 8px 9px;
  }

  .suggestion-icon {
    width: 28px;
    height: 28px;
  }

  .suggestion-copy strong {
    font-size: 12px;
  }

  .suggestion-copy small {
    font-size: 11px;
    white-space: nowrap;
  }
}
</style>
