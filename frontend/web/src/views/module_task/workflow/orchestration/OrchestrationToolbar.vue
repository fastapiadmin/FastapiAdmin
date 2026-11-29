<template>
  <header class="orch-top">
    <div class="orch-toolbar__state">
      <FaStatusTag
        v-if="dirty || !hasFlow"
        size="small"
        type="warning"
        effect="plain"
        label="未保存"
      />
      <FaStatusTag v-else size="small" type="success" effect="plain" label="已保存" />
    </div>
    <div class="orch-actions">
      <ElButton :icon="Setting" @click="emit('settings')">设置</ElButton>
      <ElButton :icon="MagicStick" :disabled="!hasNodes" @click="emit('auto-layout')">
        自动布局
      </ElButton>
      <ElButton v-if="canSave" :icon="Document" :loading="saving" @click="emit('save')">
        保存
      </ElButton>
      <ElButton
        v-if="canRun"
        type="primary"
        :icon="VideoPlay"
        :loading="running"
        @click="emit('run')"
      >
        运行
      </ElButton>
    </div>
  </header>
</template>

<script setup lang="ts">
import { Document, MagicStick, Setting, VideoPlay } from "@element-plus/icons-vue";

defineOptions({ name: "OrchestrationToolbar" });

defineProps<{
  dirty: boolean;
  hasFlow: boolean;
  canSave: boolean;
  canRun: boolean;
  saving: boolean;
  running: boolean;
  hasNodes: boolean;
}>();

const emit = defineEmits<{
  settings: [];
  "auto-layout": [];
  save: [];
  run: [];
}>();
</script>

<style scoped lang="scss">
.orch-top {
  display: flex;
  flex: none;
  flex-wrap: wrap;
  gap: 14px;
  align-items: center;
  padding: 10px 14px;
  background: var(--fa-surface);
  border-radius: 14px;
}

.orch-brand {
  display: flex;
  flex: none;
  gap: 10px;
  align-items: center;
}

.orch-brand__logo {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  font-size: 21px;
  color: #fff;
  background: linear-gradient(135deg, var(--el-color-primary), #8b5cf6);
  border-radius: 11px;
}

.orch-brand__text h1 {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  line-height: 1.2;
  color: var(--fa-text-1);
  letter-spacing: -0.01em;
}

.orch-brand__text p {
  margin: 3px 0 0;
  font-size: 11px;
  color: var(--fa-text-3);
}

.orch-flow {
  display: flex;
  flex: 1;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  min-width: 260px;
  padding-left: 10px;
  border-left: 1px solid var(--fa-border);
}

.orch-flow__select {
  width: 200px;
}

.orch-flow__name {
  max-width: 240px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  font-weight: 600;
  color: var(--fa-text-1);
  white-space: nowrap;
}

.orch-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  align-items: center;
  margin-left: auto;
}
</style>
