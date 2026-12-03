import { computed, reactive } from "vue";
import dayjs from "dayjs";
import DashboardAPI, { type DashboardStats } from "@/api/module_monitor/dashboard";
import UserAPI, { type UserInfo } from "@/api/module_system/user";
import TicketAPI, { type TicketTable } from "@/api/module_system/ticket";
import NoticeAPI, { type NoticeTable } from "@/api/module_system/notice";
import OperationLogAPI, {
  type OperationLogTable,
  LoginLogAPI,
  type LoginLogTable,
} from "@/api/module_system/log";
import JobAPI, { type JobLogTable, type SchedulerStatus } from "@/api/module_task/cronjob/job";
import { checkPerm } from "@/utils/checkPerm";

interface HomeState {
  loading: boolean;
  stats: DashboardStats | null;
  users: UserInfo[];
  tickets: TicketTable[];
  notices: NoticeTable[];
  recentLogins: LoginLogTable[];
  recentOperations: OperationLogTable[];
  jobLogs: JobLogTable[];
  scheduler: SchedulerStatus | null;
}

const state = reactive<HomeState>({
  loading: true,
  stats: null,
  users: [],
  tickets: [],
  notices: [],
  recentLogins: [],
  recentOperations: [],
  jobLogs: [],
  scheduler: null,
});

let started = false;
let inflight: Promise<void> | null = null;

function sortByCreated<T extends { created_time?: string }>(items: T[]): T[] {
  return [...items].sort((a, b) =>
    String(b.created_time ?? "").localeCompare(String(a.created_time ?? ""))
  );
}

async function loadHomeData(force = false): Promise<void> {
  if (inflight) return inflight;
  if (started && !force) return;
  started = true;
  inflight = (async () => {
    state.loading = true;

    // 首页对全部登录用户开放：只请求当前用户有权查看的数据，避免 403 和越权。
    const entries: Array<{ key: string; task: Promise<any> }> = [];
    const add = (key: string, task: Promise<any>) => entries.push({ key, task });

    if (checkPerm("module_monitor:online:query")) add("stats", DashboardAPI.getStats());
    if (checkPerm("module_system:user:query")) {
      add("users", UserAPI.listUser({ page_no: 1, page_size: 50 }));
    }
    if (checkPerm("module_system:ticket:query")) {
      add("tickets", TicketAPI.listTicket({ page_no: 1, page_size: 20 }));
    }
    // /notice/available 只要求登录，所有用户都可以看到已启用公告
    add("notices", NoticeAPI.listNoticeAvailable());
    if (checkPerm("module_system:login_log:query")) {
      add("recentLogins", LoginLogAPI.list({ page_no: 1, page_size: 100 }));
    }
    if (checkPerm("module_system:log:query")) {
      add("recentOperations", OperationLogAPI.list({ page_no: 1, page_size: 100 }));
    }
    if (checkPerm("module_task:cronjob:job:query")) {
      add("jobLogs", JobAPI.getJobLogList({ page_no: 1, page_size: 100 }));
      add("scheduler", JobAPI.getSchedulerStatus());
    }

    const results = await Promise.allSettled(entries.map((entry) => entry.task));

    for (let index = 0; index < entries.length; index += 1) {
      const { key } = entries[index]!;
      const result = results[index]!;
      if (result.status !== "fulfilled") continue;
      const data = result.value?.data?.data;

      if (key === "stats") state.stats = data ?? null;
      else if (key === "users") state.users = sortByCreated(data?.items ?? []);
      else if (key === "tickets") state.tickets = sortByCreated(data?.items ?? []);
      else if (key === "notices") state.notices = data ?? [];
      else if (key === "recentLogins") {
        let items = data?.items ?? [];
        const total = Number(data?.total ?? 0);
        if (total > 100) {
          const lastPage = Math.ceil(total / 100);
          const latest = await LoginLogAPI.list({ page_no: lastPage, page_size: 100 });
          items = latest.data.data?.items ?? items;
        }
        state.recentLogins = sortByCreated(items);
      } else if (key === "recentOperations") {
        let items = data?.items ?? [];
        const total = Number(data?.total ?? 0);
        if (total > 100) {
          const lastPage = Math.ceil(total / 100);
          const latest = await OperationLogAPI.list({ page_no: lastPage, page_size: 100 });
          items = latest.data.data?.items ?? items;
        }
        state.recentOperations = sortByCreated(items);
      } else if (key === "jobLogs") state.jobLogs = sortByCreated(data?.items ?? []);
      else if (key === "scheduler") state.scheduler = data ?? null;
    }

    state.loading = false;
    inflight = null;
  })();
  return inflight;
}

function buildTrend<T extends { created_time?: string }>(items: T[]) {
  const days = Array.from({ length: 7 }, (_, index) =>
    dayjs()
      .subtract(6 - index, "day")
      .format("YYYY-MM-DD")
  );
  const counts = new Map<string, number>(days.map((day) => [day, 0]));
  for (const item of items) {
    const day = item.created_time ? dayjs(item.created_time).format("YYYY-MM-DD") : "";
    if (counts.has(day)) counts.set(day, (counts.get(day) ?? 0) + 1);
  }
  return days.map((day) => ({ day, count: counts.get(day) ?? 0 }));
}

const loginTrend = computed(() => buildTrend(state.recentLogins));
const newUserTrend = computed(() => buildTrend(state.users));

const onlineRate = computed(() => {
  const total = Number(state.stats?.total_users ?? 0);
  return total > 0
    ? Math.min(100, Math.round((Number(state.stats?.online_users ?? 0) / total) * 100))
    : 0;
});

const todayLoginRate = computed(() => {
  const total = Number(state.stats?.total_users ?? 0);
  return total > 0
    ? Math.min(100, Math.round((Number(state.stats?.today_unique_users ?? 0) / total) * 100))
    : 0;
});

const ticketDoneRate = computed(() => {
  if (!state.tickets.length) return 0;
  const done = state.tickets.filter((item) => item.status === 2).length;
  return Math.round((done / state.tickets.length) * 100);
});

const calendarEvents = computed<
  Array<{
    date: string;
    content: string;
    shortContent: string;
    type: "primary" | "success" | "danger";
  }>
>(() => {
  const jobEvents = state.jobLogs
    .filter((item) => item.created_time)
    .slice(0, 30)
    .map((item) => ({
      date: dayjs(item.created_time).format("YYYY-MM-DD"),
      content: `${item.job_name || "定时任务"} · ${jobStatusText(item.status)}`,
      shortContent: jobStatusText(item.status),
      type:
        item.status === 2
          ? ("success" as const)
          : item.status === 3 || item.status === 4
            ? ("danger" as const)
            : ("primary" as const),
    }));
  const loginEvents = state.recentLogins
    .filter((item) => item.created_time)
    .slice(0, 20)
    .map((item) => ({
      date: dayjs(item.created_time).format("YYYY-MM-DD"),
      content: `${item.username || "用户"} 登录`,
      shortContent: "登录",
      type: item.status === 1 ? ("success" as const) : ("danger" as const),
    }));
  const unique = new Map<
    string,
    { date: string; content: string; shortContent: string; type: "primary" | "success" | "danger" }
  >();
  for (const event of [...jobEvents, ...loginEvents]) {
    unique.set(`${event.date}-${event.content}`, event);
  }
  return [...unique.values()].sort((a, b) => b.date.localeCompare(a.date)).slice(0, 18);
});

function jobStatusText(status?: number): string {
  return (
    (
      { 0: "待执行", 1: "执行中", 2: "成功", 3: "失败", 4: "超时", 5: "取消" } as Record<
        number,
        string
      >
    )[Number(status)] ?? "未知"
  );
}

export function useHomeData() {
  void loadHomeData();
  return {
    state,
    loginTrend,
    newUserTrend,
    onlineRate,
    todayLoginRate,
    ticketDoneRate,
    calendarEvents,
    refresh: () => loadHomeData(true),
  };
}

export { jobStatusText };
