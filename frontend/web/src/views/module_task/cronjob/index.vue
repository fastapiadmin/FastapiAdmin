<!-- 定时任务：调度器状态 + 任务节点，单页管理 -->
<template>
  <div class="cronjob-page fa-full-height">
    <FaWorkbench :side-width="300">
      <template #side>
        <FaSidePanel title="调度器" class="cronjob-scheduler-side">
          <SchedulerBar vertical @refresh="nodePanelRef?.refreshData()" />
        </FaSidePanel>
      </template>
      <NodePanel ref="nodePanelRef" class="cronjob-node" />
    </FaWorkbench>
  </div>
</template>

<script setup lang="ts">
import SchedulerBar from "./components/SchedulerBar.vue";
import NodePanel from "./node/index.vue";

defineOptions({ name: "Cronjob" });

const nodePanelRef = ref<{ refreshData: () => Promise<void> }>();
</script>

<style scoped lang="scss">
.cronjob-page {
  min-height: 0;
  overflow: hidden;
}

.cronjob-node {
  flex: 1;
  min-height: 0;
}

/* FaWorkbench 默认把右侧表格卡片设为透明，这里恢复为与左侧调度器一致的卡片表面 */
.cronjob-page :deep(.fa-workbench__main .el-card.fa-table-card) {
  background: var(--default-box-color);
  border: 1px solid var(--fa-card-border) !important;
  box-shadow: none;
}

@media (width <= 768px) {
  .cronjob-page :deep(.fa-table__mobile-cards) {
    font-size: 13px;
  }

  .cronjob-page :deep(.fa-table__mobile-cards .text-sm) {
    font-size: 13px;
  }

  .cronjob-page :deep(.fa-table__mobile-cards .text-xs) {
    font-size: 11px;
  }

  .cronjob-page :deep(.el-pagination) {
    font-size: 12px;
  }
}
</style>
