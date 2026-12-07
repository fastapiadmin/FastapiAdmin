<!-- 定时任务顶部：调度器状态与全局控制 -->
<template>
  <div class="scheduler-bar" :class="{ 'is-vertical': vertical }">
    <ElAlert
      v-if="loadError"
      class="scheduler-bar__error"
      title="调度器状态获取失败"
      description="请检查网络或权限后点击刷新重试"
      type="error"
      :closable="false"
      show-icon
    />
    <div class="scheduler-hero" :class="statusClass">
      <span class="scheduler-hero__icon"><FaSvgIcon :icon="statusIcon" /></span>
      <div class="scheduler-hero__copy">
        <ElText class="scheduler-hero__title">{{ statusLabel }}</ElText>
        <ElText class="scheduler-hero__desc" type="info" size="small">
          {{ statusDescription }}
        </ElText>
      </div>
    </div>

    <div class="scheduler-metrics">
      <div class="scheduler-bar__metric">
        <span class="scheduler-bar__metric-head">
          <FaSvgIcon icon="ri:play-circle-line" />
          <span class="scheduler-bar__caption">执行</span>
        </span>
        <FaStatusTag
          :type="status.is_running ? 'success' : 'info'"
          size="small"
          effect="dark"
          :label="status.is_running ? '是' : '否'"
        />
      </div>
      <div class="scheduler-bar__metric">
        <span class="scheduler-bar__metric-head">
          <FaSvgIcon icon="ri:list-check-2" />
          <span class="scheduler-bar__caption">任务</span>
        </span>
        <span class="scheduler-bar__count">{{ status.job_count }}</span>
      </div>
      <div class="scheduler-bar__metric">
        <span class="scheduler-bar__metric-head">
          <FaSvgIcon icon="ri:error-warning-line" />
          <span class="scheduler-bar__caption">配置异常</span>
        </span>
        <ElTooltip
          content="已启用但当前不会执行，请在列表的「运行状态」列查看具体原因"
          placement="top"
        >
          <span
            class="scheduler-bar__count"
            :class="{ 'scheduler-bar__alert': (status.unschedulable_count ?? 0) > 0 }"
          >
            {{ status.unschedulable_count || 0 }}
          </span>
        </ElTooltip>
      </div>
      <div class="scheduler-bar__metric">
        <span class="scheduler-bar__metric-head">
          <FaSvgIcon icon="ri:calendar-schedule-line" />
          <span class="scheduler-bar__caption">下次执行</span>
        </span>
        <span class="scheduler-bar__value">{{ nextRunText }}</span>
      </div>
    </div>

    <ElDivider class="scheduler-bar__divider" />

    <div class="scheduler-bar__actions fa-button-flat">
      <ElButton
        v-hasPerm="['module_task:cronjob:job:scheduler']"
        :class="{ 'w-full': vertical }"
        class="max-sm:px-2 max-sm:py-1 max-sm:text-xs"
        type="primary"
        :icon="VideoPlay"
        :disabled="actionLoading || status.status !== '停止'"
        @click="handleStart"
      >
        启动
      </ElButton>
      <ElButton
        v-hasPerm="['module_task:cronjob:job:scheduler']"
        :class="{ 'w-full': vertical }"
        class="max-sm:px-2 max-sm:py-1 max-sm:text-xs"
        plain
        :icon="VideoPause"
        :disabled="actionLoading || status.status !== '运行中'"
        @click="handlePause"
      >
        暂停
      </ElButton>
      <ElButton
        v-hasPerm="['module_task:cronjob:job:scheduler']"
        :class="{ 'w-full': vertical }"
        class="max-sm:px-2 max-sm:py-1 max-sm:text-xs"
        type="primary"
        plain
        :icon="RefreshRight"
        :disabled="actionLoading || status.status !== '暂停'"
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
        :disabled="actionLoading || status.status === '停止'"
        @click="handleShutdown"
      >
        停止
      </ElButton>
      <ElButton
        class="scheduler-bar__refresh w-full max-sm:px-2 max-sm:py-1 max-sm:text-xs"
        :icon="Refresh"
        :loading="loading"
        :disabled="actionLoading"
        @click="handleRefresh"
      >
        刷新状态
      </ElButton>
    </div>

    <div class="scheduler-bar__footer">
      <ElText type="info" size="small"> 代码执行：{{ codeExecLabel }} </ElText>
      <ElText type="info" size="small"> 最近刷新 {{ lastRefreshText }} · 每 30 秒自动刷新 </ElText>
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
import JobAPI, { type SchedulerJob, type SchedulerStatus } from "@/api/module_task/cronjob/job";
import { confirmDelete } from "@/hooks/core/useConfirm";
import { formatToDate } from "@utils";

withDefaults(defineProps<{ vertical?: boolean }>(), { vertical: false });

const emit = defineEmits<{ refresh: [] }>();

const loading = ref(false);
const actionLoading = ref(false);
const loadError = ref(false);
const lastRefreshed = ref<Date | null>(null);
const schedulerJobs = ref<SchedulerJob[]>([]);
const status = ref<SchedulerStatus>({
  status: "停止",
  is_running: false,
  job_count: 0,
  unschedulable_count: 0,
});

const statusLabel = computed(() => status.value.status || "未知");
const nextRunText = computed(() => {
  const next = schedulerJobs.value
    .map((job) => job.next_run_time)
    .filter((time): time is string => Boolean(time))
    .sort()[0];
  return next ? formatToDate(next, "MM-DD HH:mm") : "—";
});
const codeExecEnabled = computed(() => status.value.code_exec_enabled);
const codeExecLabel = computed(() =>
  codeExecEnabled.value === undefined ? "未知" : codeExecEnabled.value ? "允许" : "禁止"
);
const statusClass = computed(() => {
  if (status.value.status === "运行中") return "is-running";
  if (status.value.status === "暂停") return "is-paused";
  return "is-stopped";
});
const statusIcon = computed(() => {
  if (status.value.status === "运行中") return "ri:play-circle-line";
  if (status.value.status === "暂停") return "ri:pause-circle-line";
  return "ri:stop-circle-line";
});
const statusDescription = computed(() => {
  if (status.value.status === "运行中") return "调度器正在运行，任务会按计划执行";
  if (status.value.status === "暂停") return "调度器已暂停，所有任务不会执行";
  return "调度器未启动，定时任务不会执行";
});
const lastRefreshText = computed(() => {
  if (!lastRefreshed.value) return "—";
  return lastRefreshed.value.toLocaleTimeString("zh-CN", { hour12: false });
});

async function loadStatus() {
  loading.value = true;
  try {
    const res = await JobAPI.getSchedulerStatus();
    if (res.data.data) status.value = res.data.data;
    loadError.value = false;
    try {
      const jobs = await JobAPI.getSchedulerJobs();
      schedulerJobs.value = jobs.data.data || [];
    } catch {
      schedulerJobs.value = [];
    }
    lastRefreshed.value = new Date();
  } catch {
    loadError.value = true;
    schedulerJobs.value = [];
  } finally {
    loading.value = false;
  }
}

async function runAction(action: () => Promise<unknown>) {
  if (actionLoading.value) return;
  actionLoading.value = true;
  try {
    await action();
    await loadStatus();
    emit("refresh");
  } catch {
    // 全局请求层已提示错误
  } finally {
    actionLoading.value = false;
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

.scheduler-bar.is-vertical {
  flex-flow: column nowrap;
  gap: 14px;
}

.scheduler-bar.is-vertical .scheduler-bar__status {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  align-items: stretch;
}

.scheduler-bar.is-vertical .scheduler-bar__metric {
  display: flex;
  flex-direction: column;
  gap: 7px;
  align-items: flex-start;
  justify-content: center;
  min-height: 64px;
  padding: 10px 12px;
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-extra-light);
  border-radius: 9px;
}

.scheduler-bar.is-vertical .scheduler-bar__caption {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.scheduler-bar.is-vertical .scheduler-bar__count,
.scheduler-bar.is-vertical .scheduler-bar__alert {
  font-size: 20px;
  font-weight: 650;
}

.scheduler-bar.is-vertical .scheduler-bar__paused {
  grid-column: 1 / -1;
  width: 100%;
}

.scheduler-bar.is-vertical .scheduler-bar__actions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  width: 100%;
  padding-top: 2px;
}

.scheduler-bar.is-vertical .scheduler-bar__actions .el-button {
  width: 100%;
  margin: 0;
}

.scheduler-bar.is-vertical .scheduler-bar__refresh {
  grid-column: 1 / -1;
}

.scheduler-bar.is-vertical .scheduler-bar__footer {
  padding-top: 8px;
  margin-top: auto;
  text-align: center;
}

.scheduler-bar__metric-head {
  display: inline-flex;
  gap: 4px;
  align-items: center;
  color: var(--el-text-color-placeholder);
}

.scheduler-bar__metric-head .fa-svg-icon {
  font-size: 12px;
}

.scheduler-bar.is-vertical .scheduler-bar__metric-head {
  width: 100%;
}

.scheduler-bar__divider {
  margin: 0;
}

.scheduler-bar.is-vertical .scheduler-bar__divider {
  width: 100%;
  margin: 0;
}

.scheduler-hero {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 12px;
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-extra-light);
  border-radius: 10px;
}

.scheduler-hero__icon {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  font-size: 20px;
  color: var(--el-text-color-secondary);
  background: var(--el-bg-color);
  border-radius: 9px;
}

.scheduler-hero.is-running .scheduler-hero__icon {
  color: var(--el-color-success);
}

.scheduler-hero.is-paused .scheduler-hero__icon {
  color: var(--el-color-warning);
}

.scheduler-hero.is-stopped .scheduler-hero__icon {
  color: var(--el-text-color-placeholder);
}

.scheduler-hero__copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.scheduler-hero__title {
  font-size: 15px;
  font-weight: 650;
  color: var(--el-text-color-primary);
}

.scheduler-hero__desc {
  line-height: 1.45;
}

.scheduler-metrics {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  width: 100%;
}

.scheduler-bar__value {
  font-size: 13px;
  font-weight: 600;
  color: var(--el-text-color-regular);
}

.scheduler-bar.is-vertical .scheduler-bar__footer {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding-top: 8px;
  margin-top: auto;
}

.scheduler-bar.is-vertical .scheduler-metrics {
  width: 100%;
}

.scheduler-bar__error {
  width: 100%;
}
</style>
