<!-- 定时任务顶部：调度器状态与全局控制 -->
<template>
  <div class="scheduler-bar" :class="{ 'is-vertical': vertical }">
    <div class="scheduler-bar__status">
      <div class="scheduler-bar__metric">
        <span class="scheduler-bar__caption">调度器</span>
        <FaStatusTag :type="statusType" size="small" effect="dark" :label="statusLabel" />
      </div>
      <div v-if="status.status === '暂停'" class="scheduler-bar__paused">
        暂停期间所有任务不会执行
      </div>
      <div class="scheduler-bar__metric">
        <span class="scheduler-bar__caption">运行中</span>
        <FaStatusTag
          :type="status.is_running ? 'success' : 'info'"
          size="small"
          effect="dark"
          :label="status.is_running ? '是' : '否'"
        />
      </div>
      <div class="scheduler-bar__metric">
        <span class="scheduler-bar__caption">任务</span>
        <span class="scheduler-bar__count">{{ status.job_count }}</span>
      </div>
      <div v-if="status.unschedulable_count" class="scheduler-bar__metric">
        <span class="scheduler-bar__caption">配置异常</span>
        <ElTooltip
          content="已启用但当前不会执行，请在列表的「运行状态」列查看具体原因"
          placement="top"
        >
          <span class="scheduler-bar__alert">{{ status.unschedulable_count }}</span>
        </ElTooltip>
      </div>
    </div>

    <div class="scheduler-bar__actions fa-button-flat">
      <ElButton
        v-hasPerm="['module_task:cronjob:job:scheduler']"
        :class="{ 'w-full': vertical }"
        class="max-sm:px-2 max-sm:py-1 max-sm:text-xs"
        type="primary"
        :icon="VideoPlay"
        :disabled="status.status !== '停止'"
        @click="handleStart"
      >
        启动
      </ElButton>
      <ElButton
        v-hasPerm="['module_task:cronjob:job:scheduler']"
        :class="{ 'w-full': vertical }"
        class="max-sm:px-2 max-sm:py-1 max-sm:text-xs"
        :icon="VideoPause"
        :disabled="status.status !== '运行中'"
        @click="handlePause"
      >
        暂停
      </ElButton>
      <ElButton
        v-hasPerm="['module_task:cronjob:job:scheduler']"
        :class="{ 'w-full': vertical }"
        class="max-sm:px-2 max-sm:py-1 max-sm:text-xs"
        :icon="RefreshRight"
        :disabled="status.status !== '暂停'"
        @click="handleResume"
      >
        恢复
      </ElButton>
      <ElButton
        v-hasPerm="['module_task:cronjob:job:scheduler']"
        :class="{ 'w-full': vertical }"
        class="max-sm:px-2 max-sm:py-1 max-sm:text-xs"
        type="danger"
        plain
        :icon="SwitchButton"
        :disabled="status.status === '停止'"
        @click="handleShutdown"
      >
        停止
      </ElButton>
      <ElButton
        :icon="Refresh"
        :loading="loading"
        :class="{ 'w-full': vertical }"
        class="max-sm:px-2 max-sm:py-1 max-sm:text-xs"
        @click="handleRefresh"
      >
        刷新
      </ElButton>
    </div>
  </div>
</template>

<script setup lang="ts">
import {
  Refresh,
  RefreshRight,
  SwitchButton,
  VideoPause,
  VideoPlay,
} from "@element-plus/icons-vue";
import JobAPI, { type SchedulerStatus } from "@/api/module_task/cronjob/job";
import { confirmDelete } from "@/hooks/core/useConfirm";

withDefaults(defineProps<{ vertical?: boolean }>(), { vertical: false });

const emit = defineEmits<{ refresh: [] }>();

const loading = ref(false);
const status = ref<SchedulerStatus>({
  status: "停止",
  is_running: false,
  job_count: 0,
  unschedulable_count: 0,
});

const statusLabel = computed(() => status.value.status || "未知");
const statusType = computed(() => {
  if (status.value.status === "运行中") return "success";
  if (status.value.status === "暂停") return "warning";
  return "info";
});

async function loadStatus() {
  loading.value = true;
  try {
    const res = await JobAPI.getSchedulerStatus();
    if (res.data.data) status.value = res.data.data;
  } finally {
    loading.value = false;
  }
}

async function runAction(action: () => Promise<unknown>) {
  try {
    await action();
    await loadStatus();
    emit("refresh");
  } catch {
    // 全局请求层已提示错误
  }
}

const handleStart = () => runAction(() => JobAPI.startScheduler());
const handlePause = () => runAction(() => JobAPI.pauseScheduler());
const handleResume = () => runAction(() => JobAPI.resumeScheduler());
const handleShutdown = async () => {
  try {
    await confirmDelete("确定要停止调度器吗？停止后所有定时任务将不再执行，可再次启动恢复。");
    await runAction(() => JobAPI.shutdownScheduler());
  } catch {
    // 用户取消
  }
};

async function handleRefresh() {
  await loadStatus();
  emit("refresh");
}

let statusTimer: number | undefined;

onMounted(() => {
  void loadStatus();
  statusTimer = window.setInterval(loadStatus, 30000);
});

onUnmounted(() => {
  if (statusTimer) window.clearInterval(statusTimer);
});
</script>

<style scoped lang="scss">
.scheduler-bar {
  display: flex;
  flex: 1;
  flex-wrap: wrap;
  gap: 10px 16px;
  align-items: center;
  justify-content: space-between;
  min-width: 0;
}

.scheduler-bar__status {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  min-width: 0;
}

.scheduler-bar__metric {
  display: inline-flex;
  gap: 8px;
  align-items: center;
  min-width: 0;
}

.scheduler-bar__caption {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.scheduler-bar__count {
  font-size: 14px;
  font-weight: 650;
  line-height: 1;
  color: var(--el-color-warning);
}

.scheduler-bar__alert {
  font-size: 14px;
  font-weight: 650;
  line-height: 1;
  color: var(--el-color-danger);
}

.scheduler-bar__paused {
  font-size: 13px;
  color: var(--el-color-warning);
}

.scheduler-bar__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.scheduler-bar.is-vertical {
  flex: 1;
  gap: 18px;
  place-content: flex-start flex-start;
  align-items: stretch;
}

.scheduler-bar.is-vertical .scheduler-bar__status {
  flex-direction: column;
  gap: 9px;
  align-items: stretch;
}

.scheduler-bar.is-vertical .scheduler-bar__metric {
  justify-content: space-between;
  width: 100%;
  padding-bottom: 9px;
  border-bottom: 1px solid var(--el-border-color-extra-light);
}

.scheduler-bar.is-vertical .scheduler-bar__paused {
  width: 100%;
}

.scheduler-bar.is-vertical .scheduler-bar__actions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  width: 100%;
}

@media (width <= 640px) {
  .scheduler-bar {
    gap: 8px;
    padding: 10px 12px;
  }

  .scheduler-bar__caption {
    font-size: 11px;
  }

  .scheduler-bar__count {
    font-size: 16px;
  }
}
</style>
