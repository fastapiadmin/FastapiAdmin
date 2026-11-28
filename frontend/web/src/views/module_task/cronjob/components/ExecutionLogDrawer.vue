<!-- 执行记录：可按节点查看，也可查看全部任务 -->
<template>
  <FaDrawer
    :model-value="visible"
    :title="title"
    size="min(760px, 100vw)"
    @update:model-value="emit('update:visible', $event)"
  >
    <div class="log-drawer">
      <div class="log-drawer__toolbar">
        <div class="log-drawer__filters">
          <ElSelect
            v-if="!nodeId"
            v-model="statusFilter"
            clearable
            placeholder="执行状态"
            size="small"
            class="log-drawer__status"
            @change="handleFilterChange"
          >
            <ElOption
              v-for="item in statusOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
          <ElInput
            v-if="!nodeId"
            v-model="keyword"
            clearable
            placeholder="按任务名称筛选"
            size="small"
            class="log-drawer__keyword"
            @keyup.enter="handleFilterChange"
            @clear="handleFilterChange"
          />
          <span class="log-drawer__total">共 {{ total }} 条</span>
        </div>
        <ElButton :icon="Refresh" size="small" :loading="loading" @click="load">刷新</ElButton>
      </div>

      <FaTable
        v-loading="loading"
        :data="logs"
        :columns="logColumns"
        size="small"
        height="100%"
        row-key="id"
        class="log-drawer__table"
      >
        <template #empty>
          <FaEmptyState icon="ri:file-list-3-line" title="暂无执行记录" compact />
        </template>
        <template #trigger_type="{ row }">
          <FaStatusTag
            size="small"
            type="info"
            effect="plain"
            :label="triggerLabel(row.trigger_type)"
          />
        </template>
        <template #status="{ row }">
          <FaStatusTag
            :type="statusType(row.status)"
            size="small"
            effect="light"
            :label="statusLabel(row.status)"
          />
        </template>
      </FaTable>

      <div v-if="total > pageSize" class="log-drawer__pager">
        <FaPagination
          v-model:page="pageNo"
          :limit="pageSize"
          :total="total"
          layout="prev, pager, next"
          size="small"
          @pagination="onPageChange"
        />
      </div>
    </div>
  </FaDrawer>
</template>

<script setup lang="ts">
import { h } from "vue";
import { Refresh } from "@element-plus/icons-vue";
import JobAPI, { type JobLogPageQuery, type JobLogTable } from "@/api/module_task/cronjob/job";
import type { ColumnOption } from "@/types/component";
import ExecutionLogDetail from "./ExecutionLogDetail.vue";

const props = defineProps<{
  visible: boolean;
  /** 传节点 ID 时只看该节点；不传则看全部任务 */
  nodeId?: number;
  jobName?: string;
}>();

const emit = defineEmits<{
  "update:visible": [value: boolean];
}>();

const loading = ref(false);
const logs = ref<JobLogTable[]>([]);
const total = ref(0);
const pageNo = ref(1);
const pageSize = 10;
const statusFilter = ref<number | undefined>(undefined);
const keyword = ref("");

const title = computed(() => `执行记录 · ${props.jobName || "全部任务"}`);

const logColumns = computed<ColumnOption<JobLogTable>[]>(() => {
  const columns: ColumnOption<JobLogTable>[] = [
    {
      type: "expand",
      width: 36,
      formatter: (row) => h(ExecutionLogDetail, { row }),
    },
    { prop: "created_time", label: "执行时间", width: 156 },
  ];
  if (!props.nodeId) {
    columns.push({
      prop: "job_name",
      label: "任务",
      minWidth: 140,
      showOverflowTooltip: true,
      formatter: (row) => row.job_name || row.job_id || "-",
    });
  }
  columns.push(
    { prop: "trigger_type", label: "触发", width: 76, useSlot: true },
    { prop: "status", label: "状态", width: 82, useSlot: true },
    {
      prop: "result",
      label: "结果 / 错误",
      minWidth: 190,
      showOverflowTooltip: true,
      formatter: (row) =>
        h(
          "span",
          { class: row.error ? "text-(--el-color-danger)" : "" },
          row.error || row.result || "-"
        ),
    }
  );
  return columns;
});

const statusOptions = [
  { label: "成功", value: 2 },
  { label: "失败", value: 3 },
  { label: "超时", value: 4 },
  { label: "执行中", value: 1 },
];

const LOG_STATUS: Record<
  number,
  { label: string; type: "info" | "success" | "warning" | "danger" }
> = {
  0: { label: "待执行", type: "info" },
  1: { label: "执行中", type: "warning" },
  2: { label: "成功", type: "success" },
  3: { label: "失败", type: "danger" },
  4: { label: "超时", type: "danger" },
  5: { label: "已取消", type: "info" },
};

const TRIGGER_LABELS: Record<string, string> = {
  cron: "Cron",
  interval: "间隔",
  date: "单次",
  manual: "手动",
};

function statusLabel(status?: number) {
  return LOG_STATUS[status ?? -1]?.label ?? "未知";
}

function statusType(status?: number) {
  return LOG_STATUS[status ?? -1]?.type ?? "info";
}

function triggerLabel(trigger?: string) {
  return TRIGGER_LABELS[trigger ?? ""] ?? "手动";
}

function handleFilterChange() {
  pageNo.value = 1;
  void load();
}

function onPageChange(payload: { page: number; limit: number }) {
  pageNo.value = payload.page;
  void load();
}

async function load() {
  loading.value = true;
  try {
    const query: JobLogPageQuery = {
      page_no: pageNo.value,
      page_size: pageSize,
    };
    if (props.nodeId != null) {
      // 按节点 ID 精确归属：节点改名后历史记录不会丢，也不会和同名前缀节点混在一起
      query.job_id = String(props.nodeId);
    } else {
      // ElSelect 清空时会写回空字符串，不能直接当作状态值发给后端
      if (typeof statusFilter.value === "number") query.status = statusFilter.value;
      if (keyword.value.trim()) query.job_name = keyword.value.trim();
    }
    const res = await JobAPI.getJobLogList(query);
    logs.value = res.data.data?.items ?? [];
    total.value = res.data.data?.total ?? 0;
  } catch {
    // 全局请求层已提示错误，这里保留上一次结果
  } finally {
    loading.value = false;
  }
}

watch(
  () => props.visible,
  (visible) => {
    if (!visible) return;
    pageNo.value = 1;
    void load();
  }
);
</script>

<style scoped lang="scss">
.log-drawer {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.log-drawer__toolbar {
  display: flex;
  flex-shrink: 0;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.log-drawer__filters {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.log-drawer__status {
  width: 118px;
}

.log-drawer__keyword {
  width: 180px;
}

.log-drawer__total {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.log-drawer__table {
  flex: 1;
  min-height: 0;
}

.log-drawer__pager {
  display: flex;
  flex-shrink: 0;
  justify-content: flex-end;
  padding-top: 12px;
}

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
  .log-drawer__status,
  .log-drawer__keyword {
    width: calc(50% - 4px);
  }

  .log-detail {
    padding-left: 12px;
  }
}
</style>
