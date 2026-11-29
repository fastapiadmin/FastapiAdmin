<template>
  <FaCardBanner
    height="300px"
    :title="title"
    :description="description"
    :button="{
      show: true,
      text: '打开定时任务',
      color: 'var(--theme-color)',
      textColor: '#fff',
    }"
    @click="goJobs"
  />
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import { useHomeData } from "../composables/useHomeData";

defineOptions({ name: "HomeSystemStatus" });

const router = useRouter();
const { state } = useHomeData();

const title = computed(() =>
  state.scheduler ? `调度器 · ${state.scheduler.is_running ? "运行中" : "已停止"}` : "调度器状态"
);
const description = computed(() =>
  state.scheduler
    ? `${state.scheduler.job_count ?? 0} 个已注册任务，最近执行记录会同步到日历。`
    : "正在读取调度器状态…"
);

function goJobs() {
  void router.push("/task/cronjob");
}
</script>
