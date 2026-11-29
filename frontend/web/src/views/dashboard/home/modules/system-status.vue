<template>
  <div class="fa-card home-scheduler-card h-[340px] p-5 flex flex-col overflow-hidden">
    <div class="home-panel-head">
      <h4>
        <span class="home-panel-head__icon"><FaSvgIcon icon="ri:time-line" /></span>
        定时任务
      </h4>
      <FaStatusTag
        :type="running ? 'success' : 'warning'"
        size="small"
        effect="plain"
        :label="running ? '运行中' : '已暂停'"
      />
    </div>

    <div class="home-scheduler-hero">
      <strong>{{ jobCount }}</strong>
      <div>
        <span>个注册任务</span>
        <small>最近执行与登录动态已同步到日历</small>
      </div>
    </div>

    <div class="home-scheduler-rows">
      <div>
        <span>最近执行</span>
        <strong>{{ lastExecution }}</strong>
      </div>
      <div>
        <span>下次执行</span>
        <strong>{{ nextExecution }}</strong>
      </div>
      <div>
        <span>调度器状态</span>
        <strong class="is-status">
          <i :class="{ 'is-paused': !running }"></i>
          {{ running ? "运行中" : "已暂停" }}
        </strong>
      </div>
    </div>

    <ElButton class="home-scheduler-action" type="primary" @click="goJobs">
      打开定时任务
      <FaSvgIcon icon="ri:arrow-right-s-line" class="ml-1" />
    </ElButton>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import { formatDateTime } from "@utils";
import { useHomeData } from "../composables/useHomeData";

defineOptions({ name: "HomeSystemStatus" });

const router = useRouter();
const { state } = useHomeData();

const running = computed(() => Boolean(state.scheduler?.is_running));
const jobCount = computed(() => state.scheduler?.job_count ?? 0);
const lastJob = computed(() => state.jobLogs[0]);
const lastExecution = computed(() =>
  lastJob.value?.created_time ? formatDateTime(lastJob.value.created_time).slice(5, 16) : "暂无记录"
);
const nextExecution = computed(() =>
  lastJob.value?.next_run_time ? formatDateTime(lastJob.value.next_run_time).slice(5, 16) : "待调度"
);

function goJobs() {
  void router.push("/task/cronjob");
}
</script>

<style scoped lang="scss">
.home-panel-head {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.home-panel-head h4 {
  display: flex;
  gap: 8px;
  align-items: center;
  margin: 0;
  font-size: 13px;
  font-weight: 650;
  color: var(--el-text-color-primary);
}

.home-panel-head__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 7px;
}

.home-scheduler-hero {
  display: flex;
  gap: 12px;
  align-items: baseline;
  padding: 12px 14px;
  background:
    radial-gradient(
      circle at 100% 0%,
      color-mix(in srgb, var(--el-color-primary) 16%, transparent),
      transparent 55%
    ),
    color-mix(in srgb, var(--el-color-primary) 7%, var(--el-bg-color));
  border: 1px solid color-mix(in srgb, var(--el-color-primary) 13%, var(--el-border-color-lighter));
  border-radius: 12px;
}

.home-scheduler-hero strong {
  font-size: 36px;
  font-weight: 680;
  line-height: 1;
  color: var(--el-color-primary);
  letter-spacing: -0.05em;
}

.home-scheduler-hero div {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.home-scheduler-hero span {
  font-size: 11px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.home-scheduler-hero small {
  font-size: 9px;
  line-height: 1.4;
  color: var(--el-text-color-placeholder);
}

.home-scheduler-rows {
  display: flex;
  flex: 1;
  flex-direction: column;
  justify-content: center;
  margin-top: 8px;
}

.home-scheduler-rows > div {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 2px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.home-scheduler-rows > div:last-child {
  border-bottom: 0;
}

.home-scheduler-rows span {
  font-size: 10px;
  color: var(--el-text-color-secondary);
}

.home-scheduler-rows strong {
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 10px;
  font-weight: 500;
  color: var(--el-text-color-regular);
}

.home-scheduler-rows .is-status {
  display: flex;
  gap: 5px;
  align-items: center;
}

.home-scheduler-rows .is-status i {
  width: 5px;
  height: 5px;
  background: var(--el-color-success);
  border-radius: 50%;
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--el-color-success) 14%, transparent);
}

.home-scheduler-rows .is-status i.is-paused {
  background: var(--el-color-warning);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--el-color-warning) 14%, transparent);
}

.home-scheduler-action {
  flex: 0 0 auto;
  width: 100%;
  margin-top: 6px;
}
</style>
