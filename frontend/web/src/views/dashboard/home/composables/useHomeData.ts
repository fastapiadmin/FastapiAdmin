import { computed, reactive } from "vue";
import dayjs from "dayjs";
import DashboardAPI, { type DashboardStats } from "@/api/module_monitor/dashboard";
import NoticeAPI, { type NoticeTable } from "@/api/module_system/notice";
import { LoginLogAPI, type LoginLogTable } from "@/api/module_system/log";
import { checkPerm } from "@/utils/checkPerm";

interface HomeState {
  loading: boolean;
  stats: DashboardStats | null;
  notices: NoticeTable[];
  recentLogins: LoginLogTable[];
}

const state = reactive<HomeState>({
  loading: true,
  stats: null,
  notices: [],
  recentLogins: [],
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
    // /notice/available 只要求登录，所有用户都可以看到已启用公告
    add("notices", NoticeAPI.listNoticeAvailable());
    if (checkPerm("module_system:login_log:query")) {
      add("recentLogins", LoginLogAPI.list({ page_no: 1, page_size: 100 }));
    }

    const results = await Promise.allSettled(entries.map((entry) => entry.task));

    for (let index = 0; index < entries.length; index += 1) {
      const { key } = entries[index]!;
      const result = results[index]!;
      if (result.status !== "fulfilled") continue;
      const data = result.value?.data?.data;

      if (key === "stats") state.stats = data ?? null;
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
      }
    }

    state.loading = false;
    inflight = null;
  })();
  return inflight;
}

const calendarEvents = computed<
  Array<{
    date: string;
    content: string;
    shortContent: string;
    type: "primary" | "success" | "danger";
  }>
>(() => {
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
  for (const event of loginEvents) {
    unique.set(`${event.date}-${event.content}`, event);
  }
  return [...unique.values()].sort((a, b) => b.date.localeCompare(a.date)).slice(0, 18);
});

export function useHomeData() {
  void loadHomeData();
  return {
    state,
    calendarEvents,
    refresh: () => loadHomeData(true),
  };
}
