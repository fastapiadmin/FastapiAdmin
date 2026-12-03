<template>
  <article
    class="param-field-card"
    :class="{
      'is-modified': modified,
      'is-multiline': multiline,
    }"
  >
    <div class="param-field-card__label">
      <span>{{ label }}</span>
      <FaStatusTag v-if="modified" size="small" type="warning" class="ml-0.5" label="已修改" />
    </div>

    <div class="param-field-card__control">
      <slot />
    </div>

    <div class="param-field-card__action">
      <ElButton v-if="modified" text size="small" @click="$emit('save')">
        <FaSvgIcon icon="ri:save-line" class="mr-0.5" />
        保存
      </ElButton>
    </div>
  </article>
</template>

<script setup lang="ts">
defineOptions({ name: "ParamFieldCard" });

interface Props {
  label: string;
  modified: boolean;
  /** 表格/多行编辑器使用顶部对齐 */
  multiline?: boolean;
}

withDefaults(defineProps<Props>(), {
  multiline: false,
});

interface Emits {
  (e: "save"): void;
}

defineEmits<Emits>();
</script>

<style scoped>
.param-field-card {
  display: grid;
  grid-template-columns: 112px minmax(0, 1fr) 64px;
  gap: 16px;
  align-items: center;
  padding: 14px 16px;
  background: var(--el-fill-color-blank);
  border: 1px solid var(--el-border-color-light);
  border-radius: 10px;
  transition:
    border-color 0.2s,
    box-shadow 0.2s;
}

.param-field-card:hover {
  box-shadow: 0 2px 8px rgb(0 0 0 / 6%);
}

.param-field-card.is-modified {
  border-color: var(--el-color-primary);
}

.param-field-card.is-multiline {
  align-items: start;
}

.param-field-card__label {
  display: flex;
  gap: 4px;
  align-items: center;
  min-width: 0;
  font-size: 13px;
  font-weight: 500;
  line-height: 20px;
  color: var(--el-text-color-regular);
}

.param-field-card__control {
  min-width: 0;
}

.param-field-card__action {
  display: flex;
  justify-content: flex-end;
  min-height: 32px;
}

@media (width <= 720px) {
  .param-field-card {
    grid-template-columns: 1fr;
    gap: 8px;
  }

  .param-field-card__action {
    justify-content: flex-start;
    min-height: 0;
  }
}
</style>
