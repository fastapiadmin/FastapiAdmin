<template>
  <FaDrawer v-model="visible" :inline="embedded" title="AI 模板" size="min(620px, 94vw)">
    <div class="ai-templates">
      <p class="ai-templates__lead">
        选择一个项目内部模板，填入当前输入框后再按需修改；也可以开启下方开关，直接新建任务并执行。
      </p>
      <div class="ai-templates__auto">
        <ElSwitch v-model="autoExecute" size="small" />
        <span>点击模板后新建任务并立即执行</span>
      </div>
      <div class="ai-templates__modes">
        <button
          v-for="option in AI_MODE_OPTIONS"
          :key="option.value"
          type="button"
          class="ai-templates__mode"
          :class="{ 'is-active': mode === option.value }"
          @click="mode = option.value"
        >
          {{ option.label }}
        </button>
      </div>
      <div class="ai-templates__list">
        <button
          v-for="item in cards"
          :key="item.prompt"
          type="button"
          class="ai-template-card"
          @click="useTemplate(item)"
        >
          <span class="ai-template-card__icon"><FaSvgIcon :icon="item.icon" /></span>
          <span class="ai-template-card__copy">
            <strong>{{ item.title }}</strong>
            <small>{{ item.body }}</small>
          </span>
          <FaSvgIcon icon="ri:arrow-right-up-line" class="ai-template-card__arrow" />
        </button>
      </div>
    </div>
  </FaDrawer>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { ChatMode } from "../types";
import { AI_MODE_OPTIONS, AI_MODE_TEMPLATES, type AiTemplate } from "../templates";

defineOptions({ name: "FaAiTemplateDrawer" });

const props = withDefaults(
  defineProps<{ modelValue?: boolean; initialMode?: ChatMode; embedded?: boolean }>(),
  { modelValue: false, embedded: false }
);
const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  "use-template": [template: AiTemplate, mode: ChatMode, execute: boolean];
}>();

const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit("update:modelValue", value),
});
const mode = ref<ChatMode>(props.initialMode || "project");
const autoExecute = ref(false);
const cards = computed(() => AI_MODE_TEMPLATES[mode.value].cards);

function useTemplate(item: AiTemplate) {
  emit("use-template", item, mode.value, autoExecute.value);
  visible.value = false;
}

watch(
  () => props.modelValue,
  (value) => {
    if (value) {
      mode.value = props.initialMode || "project";
      autoExecute.value = false;
    }
  },
  { immediate: true }
);
</script>

<style scoped lang="scss">
.ai-templates__lead {
  margin: 0 0 14px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--fa-text-2);
}

.ai-templates__auto {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 12px;
  font-size: 11px;
  color: var(--fa-text-2);
}

.ai-templates__modes {
  display: inline-flex;
  gap: 4px;
  padding: 4px;
  margin-bottom: 14px;
  background: var(--fa-surface-2);
  border: 1px solid var(--fa-border);
  border-radius: 999px;
}

.ai-templates__mode {
  padding: 6px 12px;
  font-size: 11px;
  color: var(--fa-text-2);
  cursor: pointer;
  background: transparent;
  border: 0;
  border-radius: 999px;
}

.ai-templates__mode.is-active {
  font-weight: 600;
  color: var(--el-color-primary);
  background: var(--fa-surface);
}

.ai-templates__list {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.ai-template-card {
  display: flex;
  gap: 10px;
  align-items: center;
  width: 100%;
  padding: 11px 12px;
  text-align: left;
  cursor: pointer;
  background: var(--fa-surface-2);
  border: 1px solid var(--fa-border);
  border-radius: 10px;
  transition: border-color 0.16s ease;
}

.ai-template-card:hover {
  border-color: color-mix(in srgb, var(--el-color-primary) 36%, transparent);
}

.ai-template-card__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 30px;
  height: 30px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 8px;
}

.ai-template-card__copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.ai-template-card__copy strong {
  font-size: 12px;
  color: var(--fa-text-1);
}

.ai-template-card__copy small {
  margin-top: 3px;
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.ai-template-card__arrow {
  color: var(--fa-text-3);
}
</style>
