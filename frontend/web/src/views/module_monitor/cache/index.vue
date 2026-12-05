<template>
  <div class="fa-full-height">
    <div class="cache-monitor">
      <section class="monitor-head">
        <div class="monitor-head__status">
          <span class="monitor-dot" :class="redisOnline ? 'is-success' : 'is-danger'" />
          <div class="min-w-0">
            <div class="monitor-head__title">
              <span>Redis 运行状态</span>
              <FaStatusTag
                :label="redisOnline ? '运行中' : '不可用'"
                :type="redisOnline ? 'success' : 'danger'"
              />
            </div>
            <p class="monitor-head__desc">
              {{ cache.info?.redis_mode === "standalone" ? "单机模式" : "集群模式" }}
              · 端口 {{ cache.info?.tcp_port || "-" }} ·
              {{ cache.info?.redis_version || "版本未知" }}
            </p>
            <p class="monitor-head__node">
              已连接 {{ cache.info?.connected_clients || 0 }} 个客户端
              <span class="monitor-sep">/</span>
              网络 {{ cache.info?.instantaneous_input_kbps || 0 }} /
              {{ cache.info?.instantaneous_output_kbps || 0 }} kbps
            </p>
          </div>
        </div>
        <div class="monitor-head__actions">
          <span class="monitor-updated">更新于 {{ updatedAt }}</span>
          <label class="monitor-auto">
            <ElSwitch v-model="autoRefresh" size="small" />
            <span>30 秒自动刷新</span>
          </label>
          <ElButton
            v-if="canBrowseRedis"
            v-hasPerm="['module_monitor:cache:query']"
            :icon="Setting"
            @click="manageVisible = true"
          >
            键空间管理
          </ElButton>
          <ElButton :icon="Refresh" :loading="refreshing" @click="getInfo()">刷新</ElButton>
        </div>
      </section>

      <div class="cache-monitor__body">
        <section class="monitor-kpis">
          <FaKpiCard
            v-for="kpi in cacheKpis"
            :key="kpi.key"
            :label="kpi.label"
            :value="kpi.value"
            :suffix="kpi.suffix"
            :icon="kpi.icon"
            :detail="kpi.detail"
            :note="kpi.note"
          />
        </section>

        <div class="cache-grid">
          <ElCard
            shadow="never"
            class="monitor-panel cache-chart-card"
            header-class="py-3.5 px-5"
            body-class="relative h-[340px] px-3 pt-2 pb-3 max-sm:h-[320px]"
          >
            <template #header>
              <div class="monitor-panel__head">
                <div class="monitor-panel__title">
                  <FaSvgIcon icon="ri:bar-chart-2-line" />
                  <span>命令统计</span>
                </div>
                <span class="monitor-panel__hint">Top 8 + 其他</span>
              </div>
            </template>
            <div ref="commandstats" class="cache-chart" />
            <FaEmptyState
              v-if="!cache.command_stats?.length"
              class="cache-chart__empty"
              icon="ri:bar-chart-2-line"
              title="暂无命令统计"
              compact
            />
          </ElCard>

          <ElCard
            shadow="never"
            class="monitor-panel cache-memory-card"
            header-class="py-3.5 px-5"
            body-class="h-[340px] p-[18px_20px] max-sm:h-[320px]"
          >
            <template #header>
              <div class="monitor-panel__head">
                <div class="monitor-panel__title">
                  <FaSvgIcon icon="ri:pie-chart-2-line" />
                  <span>内存与连接</span>
                </div>
                <FaStatusTag
                  v-if="maxMemoryBytes > 0"
                  :label="memoryLevelText"
                  :type="memoryLevel"
                  size="small"
                />
              </div>
            </template>
            <div class="cache-memory">
              <div class="cache-memory__main">
                <span>已用内存</span>
                <strong>{{ cache.info?.used_memory_human || "-" }}</strong>
                <small>上限 {{ maxmemoryLabel }}</small>
              </div>
              <ElProgress
                v-if="maxMemoryBytes > 0"
                :percentage="memoryPercent"
                :status="memoryProgressStatus"
                :stroke-width="8"
                :show-text="false"
              />
              <p v-else class="cache-memory__hint">
                未设置 maxmemory，Redis 会按需使用内存；可结合宿主机内存关注增长趋势。
              </p>
              <div class="cache-memory__facts">
                <div>
                  <span>客户端</span><strong>{{ cache.info?.connected_clients || 0 }}</strong>
                </div>
                <div>
                  <span>Key 总数</span><strong>{{ cache.db_size || 0 }}</strong>
                </div>
                <div>
                  <span>网络入</span
                  ><strong>{{ cache.info?.instantaneous_input_kbps || 0 }} kbps</strong>
                </div>
                <div>
                  <span>网络出</span
                  ><strong>{{ cache.info?.instantaneous_output_kbps || 0 }} kbps</strong>
                </div>
              </div>
            </div>
          </ElCard>
        </div>

        <ElCard shadow="never" class="monitor-panel cache-instance-card" header-class="py-3.5 px-5">
          <template #header>
            <div class="monitor-panel__head">
              <div class="monitor-panel__title">
                <FaSvgIcon icon="ri:database-2-line" />
                <span>实例概览</span>
              </div>
              <div class="cache-health">
                <span :class="aofEnabled ? 'is-ok' : 'is-off'">
                  <i />AOF {{ aofEnabled ? "开启" : "关闭" }}
                </span>
                <span :class="rdbHealthy ? 'is-ok' : 'is-danger'">
                  <i />RDB
                  {{ rdbHealthy ? "正常" : cache.info?.rdb_last_bgsave_status || "未知" }}
                </span>
              </div>
            </div>
          </template>
          <div class="cache-instance">
            <div v-for="item in instanceItems" :key="item.label" class="cache-instance__item">
              <span>{{ item.label }}</span>
              <strong :title="item.value">{{ item.value }}</strong>
            </div>
          </div>
        </ElCard>
      </div>
    </div>

    <FaDialog
      v-model="manageVisible"
      title="键空间管理"
      width="min(1280px, 94vw)"
      top="4vh"
      dialog-class="cache-manage-dialog"
      body-class="max-h-[76vh] overflow-auto"
    >
      <CacheKeyspaceManager />
    </FaDialog>
  </div>
</template>

<script lang="ts" setup>
import { Refresh, Setting } from "@element-plus/icons-vue";
import CacheAPI, { type CacheMonitor, type RedisInfo } from "@/api/module_monitor/cache";
import { echarts } from "@/plugins/echarts";
import "vue-json-pretty/lib/styles.css";
import { useUserStore } from "@/store/modules/user.store";

// 与菜单 route_name 一致：KeepAlive 的 include/exclude 按组件 name 匹配
defineOptions({ name: "MonitorCache" });

const userStore = useUserStore();
const canBrowseRedis = computed(() => userStore.basicInfo.is_superuser === true);
const manageVisible = ref(false);
const commandstats = ref<HTMLElement | null>(null);
let commandstatsInstance: echarts.ECharts | null = null;
const cache = ref<CacheMonitor>({
  info: {} as RedisInfo,
  command_stats: [],
  db_size: 0,
});
const updatedAt = ref("--:--:--");
const refreshing = ref(true);
const autoRefresh = ref(true);
let refreshTimer: number | undefined;
const REFRESH_INTERVAL = 30_000;

type Level = "success" | "warning" | "danger";
type ProgressStatus = "success" | "warning" | "exception";

const redisOnline = computed(() => Boolean(cache.value.info?.redis_version));
const aofEnabled = computed(() => String(cache.value.info?.aof_enabled ?? "1") !== "0");
const rdbHealthy = computed(
  () => String(cache.value.info?.rdb_last_bgsave_status ?? "").toLowerCase() === "ok"
);

const MEMORY_UNITS: Record<string, number> = {
  "": 1,
  k: 1024,
  m: 1024 ** 2,
  g: 1024 ** 3,
  t: 1024 ** 4,
  p: 1024 ** 5,
};

function parseMemorySize(value?: string): number {
  const match = String(value ?? "")
    .trim()
    .match(/^([\d.]+)\s*([kmgtp]?)b?$/i);
  if (!match) return 0;
  return (Number(match[1]) || 0) * (MEMORY_UNITS[match[2]!.toLowerCase()] || 1);
}

const maxMemoryBytes = computed(() => parseMemorySize(cache.value.info?.maxmemory_human));
const usedMemoryBytes = computed(() => parseMemorySize(cache.value.info?.used_memory_human));
const maxmemoryLabel = computed(() =>
  maxMemoryBytes.value > 0 ? cache.value.info?.maxmemory_human || "-" : "未设置"
);
const memoryPercent = computed(() =>
  maxMemoryBytes.value > 0
    ? Math.min(100, Math.round((usedMemoryBytes.value / maxMemoryBytes.value) * 1000) / 10)
    : 0
);
const memoryLevel = computed<Level>(() => {
  if (memoryPercent.value >= 80) return "danger";
  if (memoryPercent.value >= 60) return "warning";
  return "success";
});
const memoryLevelText = computed(() =>
  memoryLevel.value === "danger" ? "过高" : memoryLevel.value === "warning" ? "偏高" : "正常"
);
const memoryProgressStatus = computed<ProgressStatus>(() =>
  memoryLevel.value === "danger" ? "exception" : memoryLevel.value
);

const cacheKpis = computed(() => [
  {
    key: "keys",
    icon: "ri:key-2-line",
    label: "Key 总数",
    value: cache.value.db_size || 0,
    suffix: "",
    detail: "当前实例",
    note: "含过期键",
  },
  {
    key: "memory",
    icon: "ri:database-2-line",
    label: "已用内存",
    value: cache.value.info?.used_memory_human || "-",
    suffix: "",
    detail: `上限 ${maxmemoryLabel.value}`,
    note: maxMemoryBytes.value > 0 ? `使用率 ${memoryPercent.value}%` : "未限制",
  },
  {
    key: "clients",
    icon: "ri:links-line",
    label: "客户端连接",
    value: cache.value.info?.connected_clients || 0,
    suffix: "个",
    detail: "当前连接数",
    note: `运行 ${cache.value.info?.uptime_in_days || 0} 天`,
  },
  {
    key: "network",
    icon: "ri:exchange-line",
    label: "实时网络 I/O",
    value: Number(cache.value.info?.instantaneous_input_kbps || 0).toFixed(2),
    suffix: "kbps",
    detail: `出 ${Number(cache.value.info?.instantaneous_output_kbps || 0).toFixed(2)} kbps`,
    note: "瞬时采样",
  },
]);

const instanceItems = computed(() => [
  { label: "Redis 版本", value: cache.value.info?.redis_version || "-" },
  {
    label: "运行模式",
    value: cache.value.info?.redis_mode === "standalone" ? "单机" : "集群",
  },
  { label: "监听端口", value: String(cache.value.info?.tcp_port || "-") },
  { label: "客户端连接", value: `${cache.value.info?.connected_clients || 0} 个` },
  { label: "运行天数", value: `${cache.value.info?.uptime_in_days || 0} 天` },
  {
    label: "内存上限",
    value: maxMemoryBytes.value > 0 ? cache.value.info?.maxmemory_human || "-" : "未设置",
  },
  { label: "AOF", value: aofEnabled.value ? "开启" : "关闭" },
  {
    label: "RDB 最近保存",
    value:
      cache.value.info?.rdb_last_bgsave_status?.toLowerCase() === "ok"
        ? "正常"
        : cache.value.info?.rdb_last_bgsave_status || "未知",
  },
]);
const getInfo = async (silent = false) => {
  if (!silent) refreshing.value = true;
  try {
    const response = await CacheAPI.getCacheInfo();
    cache.value = response.data.data || { info: {}, command_stats: [], db_size: 0 };
    updatedAt.value = new Date().toLocaleTimeString("zh-CN", { hour12: false });
    await nextTick();
    void initCharts();
  } catch (error: unknown) {
    if (import.meta.env.DEV) console.error("获取缓存监控数据失败:", error);
  } finally {
    refreshing.value = false;
  }
};

function stopRefreshTimer() {
  if (refreshTimer) {
    clearInterval(refreshTimer);
    refreshTimer = undefined;
  }
}

function startRefreshTimer() {
  stopRefreshTimer();
  if (!autoRefresh.value) return;
  refreshTimer = window.setInterval(() => {
    if (document.visibilityState === "visible") {
      void getInfo(true);
    }
  }, REFRESH_INTERVAL);
}

/** 等待容器完成布局（路由过渡/首次渲染时 clientWidth/Height 可能为 0），避免 ECharts "Can't get DOM width or height" 警告 */
const waitForSize = (el: HTMLElement): Promise<void> =>
  new Promise((resolve) => {
    const check = () => {
      if (commandstats.value !== el || (el.clientWidth > 0 && el.clientHeight > 0)) {
        resolve();
        return;
      }
      requestAnimationFrame(check);
    };
    check();
  });

const initCharts = async () => {
  if (!commandstats.value) return;
  await waitForSize(commandstats.value);
  if (!commandstats.value) return; // 等待期间组件被卸载

  commandstatsInstance?.dispose();
  commandstatsInstance = echarts.init(commandstats.value, "macarons");

  // 命令种类多时只展示 Top 8 + 其他，避免标签重叠成一团
  const rawStats = cache.value.command_stats || [];
  const sortedStats = [...rawStats].sort((a, b) => Number(b.value) - Number(a.value));
  const topStats: Array<{ name: string; value: number }> = sortedStats
    .slice(0, 8)
    .map((item) => ({ name: item.name, value: Number(item.value) || 0 }));
  const restStats = sortedStats.slice(8);
  if (restStats.length > 0) {
    topStats.push({
      name: "其他",
      value: restStats.reduce((sum, item) => sum + Number(item.value || 0), 0),
    });
  }
  const labelColor =
    getComputedStyle(document.documentElement).getPropertyValue("--fa-text-2").trim() || "#64748b";
  commandstatsInstance.setOption({
    tooltip: { trigger: "item", formatter: "{a} <br/>{b} : {c} ({d}%)" },
    series: [
      {
        name: "命令",
        type: "pie",
        radius: ["32%", "60%"],
        center: ["50%", "43%"],
        minAngle: 2,
        data: topStats,
        animationEasing: "cubicInOut",
        animationDuration: 800,
        avoidLabelOverlap: true,
        minShowLabelAngle: 3,
        label: {
          show: true,
          formatter: "{b}\n{d}%",
          fontSize: 10,
          lineHeight: 13,
          color: labelColor,
        },
        labelLine: {
          show: true,
          length: 8,
          length2: 7,
          lineStyle: { color: labelColor, opacity: 0.55 },
        },
        labelLayout: { hideOverlap: true },
        emphasis: {
          label: { show: true, fontWeight: 600 },
        },
      },
    ],
  });
};

const handleChartResize = () => {
  commandstatsInstance?.resize();
};

onMounted(() => {
  getInfo();
  startRefreshTimer();
  window.addEventListener("resize", handleChartResize);
});

watch(autoRefresh, startRefreshTimer);

onActivated(() => {
  startRefreshTimer();
  nextTick(() => void initCharts());
});

onDeactivated(stopRefreshTimer);

onUnmounted(() => {
  stopRefreshTimer();
  window.removeEventListener("resize", handleChartResize);
  commandstatsInstance?.dispose();
});
</script>

<style scoped lang="scss">
.cache-manage {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
  height: 100%;
  min-height: 0;
  padding-right: 2px;
}

.cache-manage__bar {
  display: flex;
  flex: none;
  flex-wrap: wrap;
  gap: 16px;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  background: var(--default-box-color);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 12px;
}

.cache-manage__intro {
  min-width: 0;
}

.cache-manage__title {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 16px;
  font-weight: 600;
  color: var(--fa-text-1);
}

.cache-manage__desc {
  margin: 4px 0 0;
  font-size: 13px;
  line-height: 1.5;
  color: var(--fa-text-3);
}

.cache-manage__body {
  flex: 1;
  min-width: 0;
  min-height: 0;
}

.cache-manage__body.grid {
  overflow-y: auto;
}

.cache-scope-tag {
  max-width: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cache-list {
  padding: 2px 0;
}

.cache-list__item {
  display: flex;
  gap: 8px;
  align-items: center;
  min-width: 0;
  padding: 10px 14px;
  cursor: pointer;
  outline: none;
  border-bottom: 1px solid var(--fa-border-subtle);
  transition:
    background-color 0.16s ease,
    box-shadow 0.16s ease;
}

.cache-list__item:last-child {
  border-bottom: none;
}

.cache-list__item:hover,
.cache-list__item:focus-visible {
  background: var(--el-fill-color-light);
}

.cache-list__item:focus-visible {
  box-shadow: inset 0 0 0 1px var(--el-color-primary);
}

.cache-list__item.is-active {
  background: var(--el-color-primary-light-9);
  box-shadow: inset 2px 0 0 var(--el-color-primary);
}

.cache-list__main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

/* 键名列表没有名称+备注容器，让名称占满剩余宽度，删除图标自然落到行尾 */
.cache-list__item > .cache-list__name {
  flex: 1;
  min-width: 0;
}

.cache-list__name {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 13px;
  font-weight: 500;
  line-height: 1.4;
  color: var(--fa-text-1);
  white-space: nowrap;
}

.cache-list__item.is-active .cache-list__name {
  color: var(--el-color-primary);
}

.cache-list__remark {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  line-height: 1.4;
  color: var(--fa-text-3);
  white-space: nowrap;
}

.cache-list__delete {
  flex: none;
  opacity: 0.45;
  transition: opacity 0.16s ease;
}

.cache-list__item:hover .cache-list__delete,
.cache-list__item:focus-within .cache-list__delete {
  opacity: 1;
}

.cache-list-empty {
  display: flex;
  flex: 1;
  align-items: center;
  justify-content: center;
  min-height: 0;
}

.cache-value-panel {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 10px;
  min-height: 0;
}

.cache-value-context {
  display: flex;
  gap: 6px;
  align-items: center;
  min-width: 0;
  padding: 8px 10px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color-lighter);
  border-radius: 8px;
}

.cache-value-context__label,
.cache-value-context__sep {
  flex: none;
  color: var(--el-text-color-placeholder);
}

.cache-value-context__value,
.cache-value-context__key {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  font-family: var(--fa-font-mono);
  color: var(--el-text-color-regular);
  white-space: nowrap;
}

.cache-value-context__value {
  max-width: 45%;
}

.cache-value-context__key {
  flex: 1;
}

.cache-value-toolbar {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.cache-format-tag {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 6px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
  border-radius: 4px;
}

.cache-format-tag.is-json {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}

.cache-format-tag.is-text,
.cache-format-tag.is-empty {
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color-light);
}

.cache-value-size {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.cache-value-body {
  flex: 1;
  min-height: 0;
  padding: 12px 14px;
  overflow: auto;
  background: var(--el-fill-color-blank);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}

.cache-value-body pre {
  margin: 0;
  font-family: var(--fa-font-mono);
  font-size: 12px;
  line-height: 1.65;
  color: var(--el-text-color-regular);
  white-space: pre;
}

.cache-value-body.is-wrapped pre {
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

@media (width >= 1280px) {
  .cache-manage__body.grid {
    overflow: hidden;
  }
}

.cache-monitor {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
  height: 100%;
  min-height: 0;
  overflow: hidden;
}

.cache-monitor > * {
  flex-shrink: 0;
}

.cache-monitor__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 16px;
  min-height: 0;
  padding-right: 2px;
  overflow: clip auto;
  scrollbar-gutter: stable;
  overscroll-behavior: contain;
}

.cache-monitor__body > * {
  flex-shrink: 0;
}

.monitor-head {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  align-items: center;
  justify-content: space-between;
  padding: 18px 20px;
  background: var(--default-box-color);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 12px;
}

.monitor-head__status {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  min-width: 0;
}

.monitor-dot {
  flex: none;
  width: 10px;
  height: 10px;
  margin-top: 8px;
  border-radius: 50%;
  box-shadow: 0 0 0 4px color-mix(in srgb, currentcolor 14%, transparent);
}

.monitor-dot.is-success {
  color: var(--el-color-success);
  background: var(--el-color-success);
}

.monitor-dot.is-danger {
  color: var(--el-color-danger);
  background: var(--el-color-danger);
}

.monitor-head__title {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  font-size: 18px;
  font-weight: 600;
  color: var(--fa-text-1);
}

.monitor-head__desc {
  margin-top: 6px;
  font-size: 13px;
  color: var(--fa-text-2);
}

.monitor-head__node {
  margin-top: 4px;
  font-size: 12px;
  color: var(--fa-text-3);
}

.monitor-sep {
  padding: 0 4px;
  opacity: 0.5;
}

.monitor-head__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  align-items: center;
}

.monitor-updated,
.monitor-auto {
  font-size: 12px;
  color: var(--fa-text-3);
}

.monitor-auto {
  display: inline-flex;
  gap: 8px;
  align-items: center;
  cursor: pointer;
}

.monitor-kpis {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.cache-grid {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
  gap: 16px;
  align-items: stretch;
}

.monitor-panel {
  background: var(--default-box-color);
  border-color: var(--fa-border-subtle);
  border-radius: 12px;
}

.monitor-panel__head {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.monitor-panel__title {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 15px;
  font-weight: 600;
  color: var(--fa-text-1);
}

.monitor-panel__title .fa-svg-icon {
  color: var(--el-color-primary);
}

.monitor-panel__hint {
  font-size: 12px;
  font-weight: 400;
  color: var(--fa-text-3);
}

.cache-chart {
  width: 100%;
  height: 100%;
}

.cache-chart__empty {
  position: absolute;
  inset: 8px 12px 12px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.cache-memory {
  display: flex;
  flex-direction: column;
  gap: 16px;
  height: 100%;
}

.cache-memory__main {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.cache-memory__main span {
  font-size: 12px;
  color: var(--fa-text-3);
}

.cache-memory__main strong {
  font-size: 34px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  line-height: 1.1;
  color: var(--fa-text-1);
}

.cache-memory__main small {
  font-size: 12px;
  color: var(--fa-text-3);
}

.cache-memory__hint {
  padding: 10px 12px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--fa-text-3);
  background: var(--default-box-color);
  border-radius: 8px;
}

.cache-memory__facts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  margin-top: auto;
}

.cache-memory__facts > div {
  min-width: 0;
  padding: 10px 12px;
  background: var(--default-box-color);
  border-radius: 8px;
}

.cache-memory__facts span {
  display: block;
  font-size: 12px;
  color: var(--fa-text-3);
}

.cache-memory__facts strong {
  display: block;
  margin-top: 4px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
  color: var(--fa-text-1);
  white-space: nowrap;
}

.cache-health {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.cache-health span {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 3px 9px;
  font-size: 12px;
  color: var(--fa-text-2);
  background: var(--default-box-color);
  border-radius: 999px;
}

.cache-health i {
  width: 6px;
  height: 6px;
  background: var(--el-color-success);
  border-radius: 50%;
}

.cache-health .is-off {
  color: var(--fa-text-3);
}

.cache-health .is-off i {
  background: var(--fa-text-3);
}

.cache-health .is-danger {
  color: var(--el-color-danger);
}

.cache-health .is-danger i {
  background: var(--el-color-danger);
}

.cache-instance {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.cache-instance__item {
  min-width: 0;
  padding: 12px 14px;
  background: var(--default-box-color);
  border-radius: 8px;
}

.cache-instance__item span {
  display: block;
  font-size: 12px;
  color: var(--fa-text-3);
}

.cache-instance__item strong {
  display: block;
  margin-top: 5px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 14px;
  font-weight: 600;
  color: var(--fa-text-1);
  white-space: nowrap;
}

@media (width <= 1200px) {
  .cache-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (width <= 1100px) {
  .monitor-kpis {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .cache-instance {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (width <= 640px) {
  .monitor-kpis,
  .cache-instance {
    grid-template-columns: minmax(0, 1fr);
  }

  .monitor-head {
    padding: 16px;
  }
}
</style>
