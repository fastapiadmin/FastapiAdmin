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

defineOptions({ name: "FaWelcomeScreen" });

const props = withDefaults(defineProps<{ mode: ChatMode }>(), { mode: "project" });

interface Emits {
  (e: "prompt-click", prompt: string): void;
  (e: "update:mode", value: ChatMode): void;
}

const emit = defineEmits<Emits>();

const modeOptions: Array<{ value: ChatMode; label: string }> = [
  { value: "project", label: "项目开发" },
  { value: "ops", label: "系统运维" },
  { value: "automation", label: "流程自动化" },
];

const MODE_CONTENT: Record<
  ChatMode,
  {
    categories: Array<{ label: string; icon: string; prompt: string }>;
    cards: Array<{ title: string; body: string; prompt: string; icon: string }>;
  }
> = {
  project: {
    categories: [
      { label: "模块开发", icon: "ri:code-box-line", prompt: "帮我按项目约定设计并实现一个后台模块" },
      { label: "流程排障", icon: "ri:bug-line", prompt: "帮我排查最近一次流程编排失败的原因" },
      { label: "数据库迁移", icon: "ri:database-2-line", prompt: "帮我检查当前模型变更并设计数据库迁移" },
      { label: "权限菜单", icon: "ri:shield-user-line", prompt: "这个功能需要哪些菜单、按钮权限和数据权限？" },
    ],
    cards: [
      {
        title: "新增 CRUD 模块",
        body: "按 FastapiAdmin 约定生成后端和 Web 页面",
        prompt: "如何在 FastapiAdmin 中新增一个完整的 CRUD 模块？请按项目约定给出步骤和文件位置。",
        icon: "ri:add-box-line",
      },
      {
        title: "流程编排排查",
        body: "检查 DBOS workflow、节点日志和失败状态",
        prompt: "帮我排查流程编排运行失败的问题，先说明应该检查哪些证据，再给出定位步骤。",
        icon: "ri:flow-chart",
      },
      {
        title: "数据库迁移",
        body: "对照模型变更生成并验证 Alembic 迁移",
        prompt: "请检查当前项目的数据库模型变更，说明如何生成、验证和回滚 Alembic 迁移。",
        icon: "ri:database-2-line",
      },
      {
        title: "权限设计",
        body: "补齐菜单、按钮权限和数据范围",
        prompt: "新增一个后台功能时，FastapiAdmin 的菜单、按钮权限和数据权限应该如何设计？",
        icon: "ri:shield-check-line",
      },
    ],
  },
  ops: {
    categories: [
      { label: "DBOS 状态", icon: "ri:flow-chart", prompt: "检查当前 DBOS 队列、定时任务和运行状态" },
      { label: "日志分析", icon: "ri:file-search-line", prompt: "分析最近的操作日志和错误日志" },
      { label: "服务器健康", icon: "ri:server-line", prompt: "检查服务器、PostgreSQL、Redis 当前健康状态" },
      { label: "部署巡检", icon: "ri:rocket-line", prompt: "生成上线前和上线后的检查清单" },
    ],
    cards: [
      {
        title: "DBOS 运行状况",
        body: "队列、调度、待审批和运行记录",
        prompt: "请检查 FastapiAdmin 当前的 DBOS 队列、定时任务、待审批和运行记录情况，并指出异常。",
        icon: "ri:flow-chart",
      },
      {
        title: "生产巡检",
        body: "服务、数据库、Redis 和调度器",
        prompt: "请给出 FastapiAdmin 生产环境巡检步骤和必须核对的指标。",
        icon: "ri:server-line",
      },
      {
        title: "错误日志定位",
        body: "从日志中找异常并给出最小修复建议",
        prompt: "帮我分析最近的后端错误日志，先提出需要查看的证据，再给出排查结论。",
        icon: "ri:error-warning-line",
      },
      {
        title: "发布回滚",
        body: "评估改动影响并准备回滚方案",
        prompt: "准备一次 FastapiAdmin 发布时，如何设计发布前检查、灰度验证和回滚步骤？",
        icon: "ri:rewind-line",
      },
    ],
  },
  automation: {
    categories: [
      { label: "人工审批", icon: "ri:user-follow-line", prompt: "帮我设计一个带人工审批的流程" },
      { label: "定时任务", icon: "ri:calendar-check-line", prompt: "帮我设计一个 DBOS 定时任务" },
      { label: "AI 工作流", icon: "ri:magic-line", prompt: "帮我设计一个多步骤 AI 工作流" },
      { label: "技能/MCP", icon: "ri:puzzle-line", prompt: "什么时候应该使用技能和 MCP？" },
    ],
    cards: [
      {
        title: "审批流程",
        body: "人工审批节点、通过/拒绝、超时和审批记录",
        prompt: "请帮我在 FastapiAdmin 中设计一个需要人工审批的任务流程，说明节点、超时和失败处理。",
        icon: "ri:user-follow-line",
      },
      {
        title: "定时调度",
        body: "Cron、DBOS schedule 和失败重试",
        prompt: "如何在 FastapiAdmin 中创建一个可靠的 DBOS 定时任务？请说明 Cron、重试和日志要求。",
        icon: "ri:calendar-check-line",
      },
      {
        title: "AI 工作流",
        body: "把多步 AI 任务串成可复用流程",
        prompt: "帮我设计一个 AI 工作流，包含输入、多个步骤、失败重试和结果输出。",
        icon: "ri:magic-line",
      },
      {
        title: "技能与连接器",
        body: "判断该用技能还是 MCP",
        prompt: "FastapiAdmin 中的技能、MCP 和外置工具应该如何选择？请结合项目场景说明。",
        icon: "ri:puzzle-line",
      },
    ],
  },
};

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
