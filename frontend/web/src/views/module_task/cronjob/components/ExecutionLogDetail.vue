<template>
  <div class="log-detail">
    <div v-if="row.error" class="log-detail__block">
      <span class="log-detail__label">错误</span>
      <pre class="log-detail__pre">{{ row.error }}</pre>
    </div>
    <div v-if="row.result" class="log-detail__block">
      <span class="log-detail__label">结果</span>
      <pre class="log-detail__pre">{{ row.result }}</pre>
    </div>
    <div v-if="row.job_state" class="log-detail__block">
      <span class="log-detail__label">调度状态</span>
      <pre class="log-detail__pre">{{ row.job_state }}</pre>
    </div>
    <div v-if="!row.error && !row.result && !row.job_state" class="log-detail__empty">
      本次执行没有更多信息
    </div>
  </div>
</template>

<script setup lang="ts">
import type { JobLogTable } from "@/api/module_task/cronjob/job";

defineOptions({ name: "ExecutionLogDetail" });

defineProps<{ row: JobLogTable }>();
</script>

<style scoped lang="scss">
.log-detail {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 4px 12px 8px 48px;
}

.log-detail__label {
  font-size: 12px;
  font-weight: 600;
  color: var(--el-text-color-regular);
}

.log-detail__pre {
  max-height: 220px;
  padding: 8px 10px;
  margin: 4px 0 0;
  overflow: auto;
  font-family: var(--fa-font-mono);
  font-size: 12px;
  line-height: 1.6;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
  background: var(--el-fill-color-light);
  border-radius: 6px;
}

.log-detail__empty {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

@media (width <= 640px) {
  .log-detail {
    padding-left: 12px;
  }
}
</style>
