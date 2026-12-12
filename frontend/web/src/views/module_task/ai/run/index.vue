<template>
  <FaTablePage v-model:show-search-bar="showSearchBar" :loading="loading" @refresh="load">
    <template #search>
      <FaSearchBar
        v-show="showSearchBar"
        v-model="searchForm"
        :items="searchItems"
        :is-expand="false"
        :show-expand="false"
        :show-reset="true"
        :show-search="true"
        :disabled-search="false"
        @search="handleSearch"
        @reset="handleReset"
      />
    </template>

    <FaTable
      :loading="loading"
      :data="items"
      :columns="columns"
      :pagination="pagination"
      @pagination:size-change="onSizeChange"
      @pagination:current-change="onPageChange"
    >
      <template #empty>
        <FaEmptyState
          icon="ri:route-line"
          title="暂无 AI 运行记录"
          description="完成一次 AI 对话或团队运行后，这里会出现 trace。"
        />
      </template>
      <template #actions="{ row }">
        <ElButton link type="primary" size="small" @click="openDetail(row)">查看轨迹</ElButton>
      </template>
    </FaTable>

    <template #dialogs>
      <FaDialog v-model="detailVisible" title="AI 运行轨迹" size="xl">
        <div v-loading="detailLoading">
          <FaDescriptions
            v-if="detail?.trace"
            :column="2"
            :data="detail.trace"
            :items="traceItems"
          />
          <ElDivider content-position="left">Span 调用链</ElDivider>
          <ElScrollbar max-height="52vh">
            <div v-for="span in detail?.spans || []" :key="span.span_id" class="run-span">
              <div class="run-span__head">
                <ElTag size="small" effect="plain">{{ span.span_kind || "SPAN" }}</ElTag>
                <strong>{{ span.name }}</strong>
                <span>{{ span.duration_ms }}ms</span>
              </div>
              <pre v-if="span.attributes?.['output.value']">{{
                shortValue(span.attributes["output.value"])
              }}</pre>
            </div>
          </ElScrollbar>
        </div>
        <template #footer>
          <ElButton @click="detailVisible = false">关闭</ElButton>
        </template>
      </FaDialog>
    </template>
  </FaTablePage>
</template>

<script setup lang="ts">
import AiChatAPI, { type AiSpan, type AiTrace } from "@/api/module_task/ai/chat";
import type { ColumnOption } from "@/types/component";
import type { SearchFormItem } from "@/components/forms/fa-search-bar/index.vue";

defineOptions({ name: "AiRunLogPage" });

const showSearchBar = ref(true);
const loading = ref(false);
const detailLoading = ref(false);
const detailVisible = ref(false);
const items = ref<AiTrace[]>([]);
const detail = ref<{ trace: AiTrace; spans: AiSpan[] } | null>(null);
const searchForm = ref<{ session_id?: string }>({});
const pageNo = ref(1);
const pageSize = ref(20);
const total = ref(0);

const searchItems: SearchFormItem[] = [
  {
    label: "会话 ID",
    key: "session_id",
    type: "input",
    placeholder: "按会话 ID 筛选",
    span: 8,
  },
];

const pagination = computed(() => ({
  current: pageNo.value,
  size: pageSize.value,
  total: total.value,
}));

const traceItems = [
  { label: "Trace", prop: "trace_id" },
  { label: "状态", prop: "status" },
  { label: "耗时", prop: "duration_ms" },
  { label: "Span 数", prop: "total_spans" },
  { label: "开始时间", prop: "start_time" },
  { label: "会话", prop: "session_id" },
];

const columns: ColumnOption[] = [
  { prop: "name", label: "运行名称", minWidth: 180, showOverflowTooltip: true },
  {
    prop: "status",
    label: "状态",
    width: 90,
    status: { OK: { type: "success", text: "成功" }, ERROR: { type: "danger", text: "失败" } },
  },
  { prop: "duration_ms", label: "耗时", width: 110, formatter: (row) => `${row.duration_ms}ms` },
  { prop: "total_spans", label: "Span 数", width: 100 },
  { prop: "start_time", label: "开始时间", minWidth: 180 },
  { label: "操作", width: 120, useSlot: true, slotName: "actions", fixed: "right" },
];

async function load() {
  loading.value = true;
  try {
    const res = await AiChatAPI.listTraces({
      session_id: searchForm.value.session_id,
      page: pageNo.value,
      page_size: pageSize.value,
    });
    items.value = res.data.data?.items || [];
    total.value = res.data.data?.total || 0;
  } catch {
    items.value = [];
    total.value = 0;
  } finally {
    loading.value = false;
  }
}

function handleSearch() {
  pageNo.value = 1;
  void load();
}

function handleReset() {
  searchForm.value = {};
  pageNo.value = 1;
  void load();
}

function onPageChange(page: number) {
  pageNo.value = page;
  void load();
}

function onSizeChange(size: number) {
  pageSize.value = size;
  pageNo.value = 1;
  void load();
}

async function openDetail(row: AiTrace) {
  detailVisible.value = true;
  detailLoading.value = true;
  detail.value = null;
  try {
    const res = await AiChatAPI.getTraceDetail(row.trace_id);
    detail.value = res.data.data || null;
  } finally {
    detailLoading.value = false;
  }
}

function shortValue(value: unknown) {
  return String(value || "").slice(0, 2000);
}

onMounted(load);
</script>

<style lang="scss" scoped>
.run-span {
  padding: 9px 12px;
  margin-bottom: 8px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}

.run-span__head {
  display: flex;
  gap: 10px;
  align-items: center;
  font-size: 12px;
}

.run-span__head strong {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.run-span__head span {
  color: var(--el-text-color-secondary);
}

.run-span pre {
  max-height: 180px;
  padding: 8px;
  margin: 8px 0 0;
  overflow: auto;
  font-size: 11px;
  line-height: 1.6;
  white-space: pre-wrap;
  background: var(--el-fill-color-lighter);
  border-radius: 6px;
}
</style>
