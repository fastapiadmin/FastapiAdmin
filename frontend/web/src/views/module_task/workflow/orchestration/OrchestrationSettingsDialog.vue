<template>
  <FaDialog v-model="visible" title="流程设置" size="md">
    <ElForm label-position="top" class="orch-settings__form">
      <ElFormItem label="编排名称" required>
        <ElInput v-model="name" :maxlength="64" placeholder="例如：每日日志巡检" />
      </ElFormItem>
      <ElFormItem label="编排说明">
        <ElInput
          v-model="description"
          type="textarea"
          :rows="3"
          :maxlength="500"
          placeholder="说明这条编排解决什么问题"
        />
      </ElFormItem>
    </ElForm>
    <div class="orch-stats">
      <div>
        <span>节点</span><strong>{{ nodeCount }}</strong>
      </div>
      <div>
        <span>连线</span><strong>{{ edgeCount }}</strong>
      </div>
      <div>
        <span>最近运行</span><strong>{{ lastRunLabel || "—" }}</strong>
      </div>
    </div>
    <div class="orch-tips">
      <strong>使用方式</strong>
      <ol>
        <li>从左侧拖入「内置任务」，用连线连接依赖。</li>
        <li>条件节点从「是/否」两个端点分别接线。</li>
        <li>保存后点运行，节点会按依赖执行并回显结果；选中连线按 Delete 可删除。</li>
      </ol>
    </div>
    <template #footer>
      <ElButton type="primary" @click="visible = false">完成</ElButton>
    </template>
  </FaDialog>
</template>

<script setup lang="ts">
import { computed } from "vue";

defineOptions({ name: "OrchestrationSettingsDialog" });

const props = defineProps<{
  modelValue: boolean;
  flowName: string;
  flowDescription: string;
  nodeCount: number;
  edgeCount: number;
  lastRunLabel: string;
}>();

const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  "update:flowName": [value: string];
  "update:flowDescription": [value: string];
}>();

const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit("update:modelValue", value),
});

const name = computed({
  get: () => props.flowName,
  set: (value: string) => emit("update:flowName", value),
});

const description = computed({
  get: () => props.flowDescription,
  set: (value: string) => emit("update:flowDescription", value),
});
</script>

<style scoped lang="scss">
.orch-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin: 14px 0;
}

.orch-stats > div {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 9px 10px;
  background: var(--fa-surface-2);
  border: 1px solid var(--fa-border);
  border-radius: 9px;
}

.orch-stats span {
  font-size: 10px;
  color: var(--fa-text-3);
}

.orch-stats strong {
  font-size: 14px;
  font-weight: 650;
  color: var(--fa-text-1);
}

.orch-tips {
  padding: 11px 12px;
  background: var(--fa-surface-2);
  border: 1px dashed var(--fa-border);
  border-radius: 10px;
}

.orch-tips > strong {
  font-size: 11.5px;
  color: var(--fa-text-2);
}

.orch-tips ol {
  padding-left: 16px;
  margin: 6px 0 0;
  font-size: 10.5px;
  line-height: 1.7;
  color: var(--fa-text-3);
}
</style>
