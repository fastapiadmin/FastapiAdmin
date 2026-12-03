<template>
  <section class="param-pane">
    <header class="param-pane__head">
      <div class="param-pane__heading">
        <h3>{{ title }}</h3>
        <p v-if="description">{{ description }}</p>
      </div>
      <ElButton v-if="modified" type="primary" size="small" @click="$emit('saveGroup')">
        {{ saveText || `保存${title}` }}
      </ElButton>
    </header>

    <div class="param-pane__fields">
      <slot />
    </div>
  </section>
</template>

<script setup lang="ts">
defineOptions({ name: "ParamTabPane" });

interface Props {
  title: string;
  description?: string;
  modified: boolean;
  saveText?: string;
}

withDefaults(defineProps<Props>(), {
  description: "",
  saveText: "",
});

interface Emits {
  (e: "saveGroup"): void;
}

defineEmits<Emits>();
</script>

<style scoped>
.param-pane {
  display: flex;
  flex-direction: column;
  gap: 12px;
  width: min(100%, 1080px);
}

.param-pane__head {
  display: flex;
  gap: 16px;
  align-items: center;
  justify-content: space-between;
  min-height: 36px;
}

.param-pane__heading {
  min-width: 0;
}

.param-pane__heading h3 {
  margin: 0;
  font-size: 15px;
  font-weight: 650;
  color: var(--el-text-color-primary);
}

.param-pane__heading p {
  margin: 3px 0 0;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.param-pane__fields {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
