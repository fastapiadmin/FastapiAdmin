<template>
  <section class="fa-card home-activity">
    <div class="home-activity__head">
      <div class="home-activity__title">
        <h4>最近动态</h4>
        <p>真实任务、登录与操作记录</p>
      </div>
      <ElSegmented v-model="activeTab" :options="tabs" size="small" />
    </div>

    <div class="home-activity__body">
      <FaSkeleton v-if="loading" animated :rows="5" />
      <div v-else-if="!items.length" class="home-activity__empty">
        <FaSvgIcon icon="ri:radar-line" />
        <span>当前没有可展示的动态</span>
      </div>
      <div v-else class="home-activity__list">
        <button
          v-for="item in items"
          :key="item.id"
          type="button"
          class="home-activity__row"
          @click="go(item.path)"
        >
          <span class="home-activity__icon" :class="`is-${item.tone}`">
            <FaSvgIcon :icon="item.icon" />
          </span>
          <span class="home-activity__copy">
            <strong>{{ item.title }}</strong>
            <small>{{ item.meta }}</small>
          </span>
          <span class="home-activity__right">
            <span class="home-activity__badge" :class="`is-${item.tone}`">{{ item.badge }}</span>
            <time>{{ item.time }}</time>
          </span>
        </button>
      </div>
    </div>

    <div class="home-activity__foot">
      <span>数据来自实时接口</span>
      <button type="button" @click="go(activeTabPath)">
        查看全部
        <FaSvgIcon icon="ri:arrow-right-line" />
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { formatDateTime } from "@utils";
import JobAPI, { type JobLogTable } from "@/api/module_task/cronjob/job";
import OperationLogAPI, {
  type OperationLogTable,
  LoginLogAPI,
  type LoginLogTable,
} from "@/api/module_system/log";

defineOptions({ name: "HomeActivity" });

const router = useRouter();

const tabs = [
  { label: "登录", value: "logins" },
  { label: "任务", value: "jobs" },
  { label: "操作", value: "operations" },
];

type TabValue = "jobs" | "logins" | "operations";

interface ActivityItem {
  id: string;
  title: string;
  meta: string;
  time: string;
  badge: string;
  tone: "success" | "danger" | "info" | "warning";
  icon: string;
  path: string;
}

const activeTab = ref<TabValue>("logins");
const loading = ref(true);
const jobs = ref<JobLogTable[]>([]);
const logins = ref<LoginLogTable[]>([]);
const operations = ref<OperationLogTable[]>([]);

const activeTabPath = computed(() => {
  if (activeTab.value === "jobs") return "/task/cronjob";
  return "/system/log";
});

function jobTone(status?: number): ActivityItem["tone"] {
  if (status === 2) return "success";
  if (status === 3 || status === 4) return "danger";
  if (status === 1) return "warning";
  return "info";
}

function jobBadge(status?: number): string {
  return (
    (
      { 0: "待执行", 1: "执行中", 2: "成功", 3: "失败", 4: "超时", 5: "取消" } as Record<
        number,
        string
      >
    )[Number(status)] ?? "未知"
  );
}

function loginTone(status: number): ActivityItem["tone"] {
  return status === 1 ? "success" : "danger";
}

function operationTone(status?: number): ActivityItem["tone"] {
  const code = Number(status ?? 0);
  if (code >= 200 && code < 300) return "success";
  if (code >= 400 && code < 500) return "warning";
  if (code >= 500) return "danger";
  return "info";
}

const items = computed<ActivityItem[]>(() => {
  if (activeTab.value === "jobs") {
    return jobs.value.slice(0, 6).map((item) => ({
      id: `job-${item.id}`,
      title: item.job_name || `任务 ${item.job_id}`,
      meta: `${item.trigger_type || "定时任务"} · ${item.description || "执行记录"}`,
      time: formatDateTime(item.created_time),
      badge: jobBadge(item.status),
      tone: jobTone(item.status),
      icon: "ri:time-line",
      path: "/task/cronjob",
    }));
  }
  if (activeTab.value === "logins") {
    return logins.value.slice(0, 6).map((item) => ({
      id: `login-${item.id}`,
      title: item.username || "未知用户",
      meta: `${item.login_ip || item.login_location || "未知位置"} · ${item.request_os || "未知终端"}`,
      time: formatDateTime(item.created_time),
      badge: item.status === 1 ? "成功" : "失败",
      tone: loginTone(item.status),
      icon: "ri:login-box-line",
      path: "/system/log",
    }));
  }
  return operations.value.slice(0, 6).map((item) => ({
    id: `op-${item.id}`,
    title: item.username || "未知用户",
    meta: `${item.request_method || "请求"} ${item.description || item.request_path || ""}`,
    time: formatDateTime(item.created_time),
    badge: String(item.response_code ?? "—"),
    tone: operationTone(item.response_code),
    icon: "ri:file-list-3-line",
    path: "/system/log",
  }));
});

async function load() {
  loading.value = true;
  const [jobResult, loginResult, operationResult] = await Promise.allSettled([
    JobAPI.getJobLogList({ page_no: 1, page_size: 6 }),
    LoginLogAPI.list({ page_no: 1, page_size: 6 }),
    OperationLogAPI.list({ page_no: 1, page_size: 6 }),
  ]);
  if (jobResult.status === "fulfilled") jobs.value = jobResult.value.data.data?.items ?? [];
  if (loginResult.status === "fulfilled") logins.value = loginResult.value.data.data?.items ?? [];
  if (operationResult.status === "fulfilled")
    operations.value = operationResult.value.data.data?.items ?? [];
  loading.value = false;
}

function go(path: string) {
  void router.push(path);
}

onMounted(load);
</script>

<style scoped lang="scss">
.home-activity {
  display: flex;
  flex-direction: column;
  height: 440px;
  padding: 0;
  overflow: hidden;
}

.home-activity__head {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px 12px;
  border-bottom: 1px solid var(--fa-border-subtle);
}

.home-activity__title {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.home-activity__title h4 {
  margin: 0;
  font-size: 13px;
  font-weight: 650;
  color: var(--el-text-color-primary);
}

.home-activity__title p {
  margin: 0;
  font-size: 10px;
  color: var(--el-text-color-placeholder);
}

.home-activity__head :deep(.el-segmented) {
  --el-segmented-item-selected-bg-color: var(--el-color-primary);
  --el-segmented-item-selected-color: #fff;
  --el-segmented-bg-color: var(--fa-surface-2);
  padding: 2px;
}

.home-activity__head :deep(.el-segmented__item) {
  min-width: 40px;
  padding: 0 8px;
  font-size: 10.5px;
}

.home-activity__body {
  flex: 1;
  min-height: 0;
  padding: 4px 8px;
  overflow: auto;
}

.home-activity__body :deep(.el-skeleton) {
  padding: 14px 8px;
}

.home-activity__empty {
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
  justify-content: center;
  height: 100%;
  font-size: 11px;
  color: var(--el-text-color-placeholder);
}

.home-activity__empty svg {
  font-size: 26px;
  opacity: 0.5;
}

.home-activity__list {
  display: flex;
  flex-direction: column;
}

.home-activity__row {
  display: flex;
  gap: 9px;
  align-items: center;
  width: 100%;
  padding: 9px 8px;
  color: inherit;
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: 0;
  border-radius: 8px;
}

.home-activity__row:hover {
  background: var(--fa-surface-2);
}

.home-activity__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 25px;
  height: 25px;
  font-size: 13px;
  color: var(--el-color-info);
  background: var(--el-color-info-light-9);
  border-radius: 7px;
}

.home-activity__icon.is-success {
  color: var(--el-color-success);
  background: var(--el-color-success-light-9);
}

.home-activity__icon.is-warning {
  color: var(--el-color-warning);
  background: var(--el-color-warning-light-9);
}

.home-activity__icon.is-danger {
  color: var(--el-color-danger);
  background: var(--el-color-danger-light-9);
}

.home-activity__copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  gap: 1px;
}

.home-activity__copy strong,
.home-activity__copy small {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.home-activity__copy strong {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.home-activity__copy small {
  font-size: 9.5px;
  color: var(--el-text-color-placeholder);
}

.home-activity__right {
  display: flex;
  flex: none;
  flex-direction: column;
  gap: 2px;
  align-items: flex-end;
}

.home-activity__badge {
  padding: 1px 5px;
  font-size: 8.5px;
  line-height: 1.45;
  color: var(--el-color-info);
  background: var(--el-color-info-light-9);
  border-radius: 4px;
}

.home-activity__badge.is-success {
  color: var(--el-color-success);
  background: var(--el-color-success-light-9);
}

.home-activity__badge.is-warning {
  color: var(--el-color-warning);
  background: var(--el-color-warning-light-9);
}

.home-activity__badge.is-danger {
  color: var(--el-color-danger);
  background: var(--el-color-danger-light-9);
}

.home-activity__right time {
  font-size: 8.5px;
  color: var(--el-text-color-placeholder);
}

.home-activity__foot {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  padding: 9px 16px;
  font-size: 9.5px;
  color: var(--el-text-color-placeholder);
  border-top: 1px solid var(--fa-border-subtle);
}

.home-activity__foot button {
  display: inline-flex;
  gap: 3px;
  align-items: center;
  padding: 0;
  font-size: 10px;
  color: var(--el-color-primary);
  cursor: pointer;
  background: transparent;
  border: 0;
}

@media (width <= 768px) {
  .home-activity {
    height: 420px;
  }
}
</style>
