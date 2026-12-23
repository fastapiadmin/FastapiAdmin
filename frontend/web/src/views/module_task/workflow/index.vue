<template>
  <FaTablePage
    v-model:show-search-bar="showSearchBar"
    v-model:columns="columnChecks"
    :loading="loading"
    layout="search,refresh"
    @refresh="load"
  >
    <template #search>
      <FaSearchBar
        v-show="showSearchBar"
        ref="searchBarRef"
        v-model="searchForm"
        :items="searchItems"
        :is-expand="false"
        :show-expand="true"
        :show-reset="true"
        :show-search="true"
        :disabled-search="false"
        :default-expanded="false"
        @search="handleSearch"
        @reset="handleReset"
      />
    </template>

    <template #header-left>
      <ElButton v-hasPerm="['module_task:workflow:create']" type="primary" @click="openCreate">
        <ElIcon><FaSvgIcon icon="ri:add-line" /></ElIcon>
        新增编排
      </ElButton>
      <ElButton v-hasPerm="['module_task:workflow:query']" @click="approvalsVisible = true">
        <ElIcon><FaSvgIcon icon="ri:checkbox-circle-line" /></ElIcon>
        待审批
      </ElButton>
      <ElButton v-hasPerm="['module_task:workflow:query']" @click="historyVisible = true">
        <ElIcon><FaSvgIcon icon="ri:history-line" /></ElIcon>
        审批记录
      </ElButton>
    </template>

    <FaCardGrid
      :items="cards"
      :pagination="{ current: page, size: pageSize, total }"
      :loading="loading"
      :xl="6"
      :lg="6"
      :md="8"
      :sm="12"
      :xs="24"
      skeleton-height="220px"
      empty-text="暂无编排"
      @pagination:size-change="onPageSizeChange"
      @pagination:current-change="onPageCurrentChange"
      @item-click="openEdit"
    >
      <template #empty>
        <FaEmptyState
          icon="ri:flow-chart"
          :title="keyword ? '没有匹配的编排' : '还没有编排'"
          :description="keyword ? '换个关键词试试。' : '创建第一条流程，把内置任务串成可执行流程。'"
        >
          <ElButton
            v-hasPerm="['module_task:workflow:create']"
            type="primary"
            size="small"
            @click="openCreate"
          >
            新增编排
          </ElButton>
        </FaEmptyState>
      </template>

      <template #header="{ item }">
        <div class="orch-card__head">
          <span class="orch-card__icon"><FaSvgIcon icon="ri:flow-chart" /></span>
          <span class="orch-card__name">{{ item.name }}</span>
          <div class="ol-card__more" @click.stop>
            <FaButtonMore
              :list="cardMoreItems"
              @click="(entry: ButtonMoreItem) => onCardMore(entry, item)"
            />
          </div>
        </div>
      </template>

      <template #default="{ item }">
        <p class="orch-card__desc" :title="item.description || '没有填写说明'">
          {{ item.description || "没有填写说明" }}
        </p>
        <div class="orch-card__preview">
          <template v-if="item.graph">
            <span class="orch-preview__dot is-start" />
            <template v-for="node in previewNodes(item)" :key="node.id">
              <span class="orch-preview__arrow">→</span>
              <span class="orch-preview__node" :class="`is-${node.type}`">
                <FaSvgIcon :icon="nodeIcon(node.data)" />
                <em>{{ node.data.label }}</em>
              </span>
            </template>
            <span v-if="previewRest(item) > 0" class="orch-preview__more">
              +{{ previewRest(item) }}
            </span>
            <span class="orch-preview__arrow">→</span>
            <span class="orch-preview__dot is-end" />
          </template>
          <span v-else class="orch-preview__placeholder">打开编辑查看流程</span>
        </div>
      </template>

      <template #footer="{ item }">
        <div class="orch-card__foot">
          <span>{{ item.node_count }} 节点 · {{ item.edge_count }} 连线</span>
          <FaStatusTag
            v-if="item.last_run_status"
            :type="lastRunMeta(item.last_run_status).type"
            :label="lastRunMeta(item.last_run_status).label"
            size="small"
            effect="plain"
          />
          <span v-else class="orch-card__muted">未运行</span>
          <span class="orch-card__date">{{ formatTime(item.updated_time) }}</span>
        </div>
      </template>
    </FaCardGrid>

    <template #dialogs>
      <OrchestrationEditorDrawer
        v-if="editorVisible"
        v-model="editorVisible"
        :flow-id="editingId"
        @saved="onSaved"
      />
      <OrchestrationApprovalDialog v-model="approvalsVisible" />
      <OrchestrationApprovalHistoryDialog v-model="historyVisible" />
      <OrchestrationRunHistoryDialog
        v-model="runHistoryVisible"
        :orchestration-id="runHistoryCard?.id ?? null"
        :orchestration-name="runHistoryCard?.name"
      />
    </template>
  </FaTablePage>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import dayjs from "dayjs";
import { ElMessage } from "element-plus";
import type { SearchFormItem } from "@/components/forms/fa-search-bar/index.vue";
import type FaSearchBar from "@/components/forms/fa-search-bar/index.vue";
import type { ButtonMoreItem } from "@/components/forms/fa-button-more/types";
import type { ColumnOption } from "@/types/component";
import { confirmDelete } from "@/hooks/core/useConfirm";
import OrchestrationAPI, {
  type OrchestrationGraph,
  type OrchestrationItem,
  type OrchestrationNodeData,
  type OrchestrationNodeKind,
} from "@/api/module_task/orchestration";
import OrchestrationEditorDrawer from "./orchestration/EditorDrawer.vue";
import OrchestrationApprovalDialog from "./orchestration/OrchestrationApprovalDialog.vue";
import OrchestrationApprovalHistoryDialog from "./orchestration/OrchestrationApprovalHistoryDialog.vue";
import OrchestrationRunHistoryDialog from "./orchestration/OrchestrationRunHistoryDialog.vue";
import { nodeIcon } from "./orchestration/icons";

defineOptions({ name: "TaskOrchestrationLibrary" });

interface CardItem extends OrchestrationItem {
  graph?: OrchestrationGraph | null;
}

interface GraphNodeLike {
  id: string;
  type: OrchestrationNodeKind;
  data: OrchestrationNodeData;
}

type SearchForm = { name: string };

const showSearchBar = ref(true);
const searchBarRef = ref<InstanceType<typeof FaSearchBar> | null>(null);
const searchForm = ref<SearchForm>({ name: "" });
const keyword = ref("");
const searchItems = computed<SearchFormItem[]>(() => [
  {
    label: "流程名称",
    key: "name",
    type: "input",
    placeholder: "请输入流程名称",
    clearable: true,
    span: 8,
  },
]);
const columnChecks = ref<ColumnOption[]>([]);

const loading = ref(false);
const page = ref(1);
const pageSize = ref(12);
const total = ref(0);
const cards = ref<CardItem[]>([]);
const editorVisible = ref(false);
const editingId = ref<number | null>(null);
const approvalsVisible = ref(false);
const historyVisible = ref(false);
const runHistoryVisible = ref(false);
const runHistoryCard = ref<CardItem | null>(null);

const cardMoreItems: ButtonMoreItem[] = [
  {
    key: "edit",
    label: "编辑",
    icon: "ri:edit-2-line",
    color: "var(--el-color-primary)",
    auth: "module_task:workflow:update",
  },
  {
    key: "runs",
    label: "运行记录",
    icon: "ri:history-line",
    auth: "module_task:workflow:query",
  },
  {
    key: "delete",
    label: "删除",
    icon: "ri:delete-bin-6-line",
    color: "var(--el-color-danger)",
    auth: "module_task:workflow:delete",
  },
];

const LAST_RUN: Record<string, { label: string; type: "success" | "danger" | "info" }> = {
  success: { label: "运行成功", type: "success" },
  failed: { label: "运行失败", type: "danger" },
  cancelled: { label: "运行已取消", type: "info" },
};

function lastRunMeta(status: string) {
  return LAST_RUN[status] || { label: "已运行", type: "info" as const };
}

function formatTime(value?: string | null) {
  if (!value) return "";
  const parsed = dayjs(value);
  return parsed.isValid() ? parsed.format("MM-DD HH:mm") : "";
}

function previewNodes(card: CardItem): GraphNodeLike[] {
  return (card.graph?.nodes || [])
    .filter((node) => node.type !== "start" && node.type !== "end")
    .slice(0, 2) as GraphNodeLike[];
}

function previewRest(card: CardItem) {
  const count = (card.graph?.nodes || []).filter(
    (node) => node.type !== "start" && node.type !== "end"
  ).length;
  return Math.max(0, count - 2);
}

async function load() {
  loading.value = true;
  try {
    const res = await OrchestrationAPI.page({
      page_no: page.value,
      page_size: pageSize.value,
      name: keyword.value.trim() || undefined,
    });
    const items = res.data.data.items;
    total.value = res.data.data.total;
    const graphs = await Promise.all(
      items.map(async (item) => {
        try {
          const detail = await OrchestrationAPI.detail(item.id);
          return detail.data.data.graph;
        } catch {
          return null;
        }
      })
    );
    cards.value = items.map((item, index) => ({ ...item, graph: graphs[index] || null }));
  } finally {
    loading.value = false;
  }
}

async function handleSearch(params: Record<string, unknown>) {
  await searchBarRef.value?.validate?.();
  const form = params as unknown as SearchForm;
  keyword.value = (form.name || "").trim();
  page.value = 1;
  await load();
}

function handleReset() {
  searchForm.value = { name: "" };
  keyword.value = "";
  page.value = 1;
  void load();
}

function onPageSizeChange(size: number) {
  pageSize.value = size;
  page.value = 1;
  void load();
}

function onPageCurrentChange(current: number) {
  page.value = current;
  void load();
}

function openCreate() {
  editingId.value = null;
  editorVisible.value = true;
}

function openEdit(card: CardItem) {
  editingId.value = card.id;
  editorVisible.value = true;
}

async function remove(card: CardItem) {
  try {
    await confirmDelete(`确认删除编排「${card.name}」？`);
    await OrchestrationAPI.remove([card.id]);
    ElMessage.success("已删除");
    if (cards.value.length === 1 && page.value > 1) page.value -= 1;
    await load();
  } catch {
    // 取消或失败
  }
}

async function onCardMore(entry: ButtonMoreItem, card: CardItem) {
  if (entry.key === "edit") openEdit(card);
  else if (entry.key === "runs") {
    runHistoryCard.value = card;
    runHistoryVisible.value = true;
  } else if (entry.key === "delete") await remove(card);
}

function onSaved() {
  void load();
}

watch(editorVisible, (open) => {
  if (!open) void load();
});

onMounted(() => {
  void load();
});
</script>

<style scoped lang="scss">
.orch-card__head {
  display: flex;
  gap: 8px;
  align-items: center;
  min-width: 0;
}

.orch-card__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 26px;
  height: 26px;
  font-size: 14px;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border-radius: 8px;
}

.orch-card__name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  white-space: nowrap;
}

.orch-card__desc {
  margin: 0 0 8px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 11.5px;
  line-height: 1.5;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.orch-card__preview {
  display: flex;
  flex-wrap: nowrap;
  gap: 5px;
  align-items: center;
  min-height: 42px;
  padding: 7px 9px;
  overflow: hidden;
  background: var(--el-fill-color-lighter);
  border-radius: 8px;
}

.orch-preview__dot {
  flex: none;
  width: 6px;
  height: 6px;
  border-radius: 50%;
}

.orch-preview__dot.is-start {
  background: var(--el-color-success);
}

.orch-preview__dot.is-end {
  background: var(--el-text-color-placeholder);
}

.orch-preview__arrow {
  flex: none;
  font-size: 9px;
  color: var(--el-text-color-placeholder);
}

.orch-preview__node {
  display: inline-flex;
  flex: 0 1 auto;
  gap: 3px;
  align-items: center;
  max-width: 92px;
  padding: 2px 5px;
  font-size: 9.5px;
  color: var(--el-text-color-regular);
  white-space: nowrap;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 5px;
}

.orch-preview__node svg {
  flex: none;
  font-size: 10px;
  color: var(--el-color-primary);
}

.orch-preview__node em {
  overflow: hidden;
  text-overflow: ellipsis;
  font-style: normal;
}

.orch-preview__node.is-condition svg,
.orch-preview__node.is-condition {
  color: var(--el-color-warning);
}

.orch-preview__more {
  flex: none;
  font-size: 9.5px;
  color: var(--el-text-color-secondary);
}

.orch-preview__placeholder {
  font-size: 10.5px;
  color: var(--el-text-color-placeholder);
}

.orch-card__foot {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  font-size: 10px;
  color: var(--el-text-color-secondary);
}

.orch-card__date {
  margin-left: auto;
  color: var(--el-text-color-placeholder);
}

.orch-card__muted {
  color: var(--el-text-color-placeholder);
}

.orch-card {
  cursor: pointer;
}
</style>
