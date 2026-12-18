<template>
  <FaDrawer v-model="visible" :inline="embedded" title="AI 工作台" size="min(560px, 94vw)">
    <div class="ai-workbench">
      <p class="ai-workbench__lead">
        日常任务直接在这里对话；需要更复杂的角色、协作、工具或自动化时，再进入对应的能力配置。
      </p>

      <div v-for="section in sections" :key="section.key" class="ai-workbench__section">
        <div class="ai-workbench__section-title">{{ section.label }}</div>
        <div class="ai-workbench__grid">
          <button
            v-for="item in section.items"
            :key="item.path"
            type="button"
            class="ai-workbench__card"
            @click="go(item.path)"
          >
            <span class="ai-workbench__icon"><FaSvgIcon :icon="item.icon" /></span>
            <span class="ai-workbench__copy">
              <strong>{{ item.label }}</strong>
              <small>{{ item.description }}</small>
            </span>
            <FaSvgIcon icon="ri:arrow-right-s-line" class="ai-workbench__arrow" />
          </button>
        </div>
      </div>

      <div class="ai-workbench__tip">
        <strong>建议顺序</strong>
        <span
          >先配置模型 → 直接对话 → 需要复用角色再加智能体/团队 →
          需要自动化再加工作流、审批和定时任务。</span
        >
      </div>
    </div>
  </FaDrawer>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import { useAuth } from "@/hooks/core/useAuth";

defineOptions({ name: "FaAiWorkspaceDrawer" });

const props = withDefaults(defineProps<{ modelValue?: boolean; embedded?: boolean }>(), {
  modelValue: false,
  embedded: false,
});
const emit = defineEmits<{ "update:modelValue": [value: boolean] }>();
const router = useRouter();
const { hasAuth } = useAuth();

const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit("update:modelValue", value),
});

const sections = computed(() => {
  const items = [
    {
      section: "对话",
      key: "chat",
      label: "AI 助手",
      description: "用一句话发起项目任务、提问或排查",
      path: "/task/ai/chat",
      icon: "ri:chat-3-line",
      auth: "module_task:ai:chat:query",
    },
    {
      section: "能力配置",
      key: "capability",
      label: "智能体",
      description: "定义角色、指令、工具和知识范围",
      path: "/task/ai/agent",
      icon: "ri:robot-2-line",
      auth: "module_task:ai:agent:query",
    },
    {
      section: "能力配置",
      key: "capability",
      label: "智能团队",
      description: "多个智能体协作完成复杂任务",
      path: "/task/ai/team",
      icon: "ri:team-line",
      auth: "module_task:ai:team:query",
    },
    {
      section: "能力配置",
      key: "capability",
      label: "AI 工作流",
      description: "把多步骤 AI 任务串成可复用流程",
      path: "/task/ai/workflow",
      icon: "ri:flow-chart",
      auth: "module_task:ai:workflow:query",
    },
    {
      section: "能力配置",
      key: "capability",
      label: "技能",
      description: "沉淀可复用的提示词和任务方法",
      path: "/task/ai/skill",
      icon: "ri:sparkling-line",
      auth: "module_task:ai:skill:query",
    },
    {
      section: "连接器",
      key: "connector",
      label: "MCP 服务",
      description: "接入外部工具和服务",
      path: "/task/ai/mcp",
      icon: "ri:plug-line",
      auth: "module_task:ai:mcp:query",
    },
    {
      section: "运行与审计",
      key: "observe",
      label: "AI 运行记录",
      description: "查看执行轨迹、工具调用和结果",
      path: "/task/ai/run",
      icon: "ri:history-line",
      auth: "module_task:ai:run:query",
    },
    {
      section: "运行与审计",
      key: "observe",
      label: "AI 会话记录",
      description: "查看和清理历史会话",
      path: "/task/ai/memory",
      icon: "ri:message-3-line",
      auth: "module_task:ai:memory:query",
    },
    {
      section: "自动化",
      key: "automation",
      label: "任务编排",
      description: "把系统任务、审批和定时调度串起来",
      path: "/task/workflow",
      icon: "ri:route-line",
      auth: "module_task:workflow:query",
    },
  ].filter((item) => hasAuth(item.auth));

  const groupOrder = ["chat", "capability", "connector", "observe", "automation"];
  const labels: Record<string, string> = {
    chat: "日常入口",
    capability: "AI 能力配置",
    connector: "工具连接",
    observe: "运行与审计",
    automation: "自动化",
  };
  return groupOrder
    .map((key) => ({
      key,
      label: labels[key],
      items: items.filter((item) => item.key === key),
    }))
    .filter((section) => section.items.length);
});

function go(path: string) {
  visible.value = false;
  void router.push(path);
}
</script>

<style scoped lang="scss">
.ai-workbench__lead {
  margin: 0 0 18px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--fa-text-2);
}

.ai-workbench__section {
  margin-bottom: 18px;
}

.ai-workbench__section-title {
  margin-bottom: 8px;
  font-size: 11px;
  font-weight: 650;
  color: var(--fa-text-3);
  letter-spacing: 0.04em;
}

.ai-workbench__grid {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.ai-workbench__card {
  display: flex;
  gap: 10px;
  align-items: center;
  width: 100%;
  padding: 10px 11px;
  text-align: left;
  cursor: pointer;
  background: var(--fa-surface-2);
  border: 1px solid var(--fa-border);
  border-radius: 10px;
  transition: border-color 0.16s ease;
}

.ai-workbench__card:hover {
  border-color: color-mix(in srgb, var(--el-color-primary) 36%, transparent);
}

.ai-workbench__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 30px;
  height: 30px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 8px;
}

.ai-workbench__copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.ai-workbench__copy strong {
  font-size: 12px;
  color: var(--fa-text-1);
}

.ai-workbench__copy small {
  margin-top: 3px;
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.ai-workbench__arrow {
  color: var(--fa-text-3);
}

.ai-workbench__tip {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 12px;
  font-size: 11px;
  line-height: 1.6;
  color: var(--fa-text-2);
  background: color-mix(in srgb, var(--el-color-primary) 6%, transparent);
  border-radius: 9px;
}

.ai-workbench__tip strong {
  color: var(--fa-text-1);
}
</style>
