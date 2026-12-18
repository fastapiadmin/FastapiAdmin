<template>
  <div class="suggestions" aria-label="点击填入示例，编辑后发送">
    <button
      v-for="item in AI_MODE_TEMPLATES[mode].categories"
      :key="item.label"
      type="button"
      :title="item.prompt"
      @click="emit('prompt-click', item.prompt)"
    >
      <FaSvgIcon :icon="item.icon" />{{ item.label }}
    </button>
  </div>
</template>

<script setup lang="ts">
import type { ChatMode } from "../types";
import { AI_MODE_TEMPLATES } from "../templates";
defineProps<{ mode: ChatMode }>();
const emit = defineEmits<{ "prompt-click": [prompt: string] }>();
</script>

<style scoped lang="scss">
.suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
  padding: 0 16px;
  button {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    padding: 8px 12px;
    font-size: 13px;
    color: var(--el-text-color-regular);
    cursor: pointer;
    background: var(--el-fill-color-blank);
    border: 1px solid var(--el-border-color-light);
    border-radius: 20px;
    &:hover,
    &:focus-visible {
      color: var(--el-color-primary);
      border-color: currentColor;
    }
  }
}
</style>
