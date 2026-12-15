<template>
  <div class="welcome-screen">
    <div class="welcome-content">
      <div class="ai-logo">
        <ElIcon size="56"><ChatDotRound /></ElIcon>
      </div>
      <p class="welcome-eyebrow">FASTAPIADMIN INTERNAL WORKBENCH</p>
      <h1>项目 AI 工作台</h1>
      <p class="welcome-subtitle">
        面向 FastapiAdmin 内部团队：一句话交代任务，AI 结合项目工具、知识库和流程能力完成开发、运维与自动化。
      </p>

      <div class="mode-tabs" aria-label="工作模式">
        <button
          v-for="option in modeOptions"
          :key="option.value"
          type="button"
          class="mode-tab"
          :class="{ 'is-active': mode === option.value }"
          @click="emit('update:mode', option.value)"
        >
          {{ option.label }}
        </button>
      </div>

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
import type { ChatMode } from "../types";
import { AI_MODE_OPTIONS, AI_MODE_TEMPLATES } from "../templates";

defineOptions({ name: "FaWelcomeScreen" });

const props = withDefaults(defineProps<{ mode: ChatMode }>(), { mode: "project" });

interface Emits {
  (e: "prompt-click", prompt: string): void;
  (e: "update:mode", value: ChatMode): void;
}

const emit = defineEmits<Emits>();

const modeOptions = AI_MODE_OPTIONS;
const MODE_CONTENT = AI_MODE_TEMPLATES;

const categories = computed(() => MODE_CONTENT[props.mode].categories);
const promptCards = computed(() => MODE_CONTENT[props.mode].cards);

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

.mode-tabs {
  display: inline-flex;
  gap: 4px;
  padding: 4px;
  margin-bottom: 18px;
  background: var(--el-fill-color-light);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 999px;
}

.mode-tab {
  padding: 7px 16px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  cursor: pointer;
  background: transparent;
  border: 0;
  border-radius: 999px;
}

.mode-tab.is-active {
  font-weight: 600;
  color: var(--el-color-primary);
  background: var(--el-bg-color);
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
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

  .mode-tabs {
  display: inline-flex;
  gap: 4px;
  padding: 4px;
  margin-bottom: 18px;
  background: var(--el-fill-color-light);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 999px;
}

.mode-tab {
  padding: 7px 16px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  cursor: pointer;
  background: transparent;
  border: 0;
  border-radius: 999px;
}

.mode-tab.is-active {
  font-weight: 600;
  color: var(--el-color-primary);
  background: var(--el-bg-color);
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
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
