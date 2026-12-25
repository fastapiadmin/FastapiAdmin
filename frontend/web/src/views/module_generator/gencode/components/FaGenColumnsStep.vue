<template>
  <div>
    <ElAlert
      v-if="info.sub && !info.master_sub_hint && info.sub_table_name"
      class="mb-3"
      type="success"
      :closable="false"
      show-icon
      title="当前已启用主子表：以下为「主表」字段配置；子表字段来自数据库结构，保存后可在预览中查看子表生成代码。"
    />
    <ElAlert
      v-else-if="info.master_sub_hint"
      class="mb-3"
      type="warning"
      :closable="false"
      show-icon
      :title="info.master_sub_hint"
    />
    <ElAlert
      v-if="columnKeyword.trim() && displayColumns.length === 0 && (info.columns?.length ?? 0) > 0"
      class="mb-2"
      type="warning"
      :closable="false"
      show-icon
      title="无匹配列，请调整筛选词或清空筛选框"
    />
    <div class="mt-3 mb-2.5 flex flex-wrap items-center gap-2">
      <ElSegmented
        v-model="columnView"
        :options="columnViewOptions"
        size="small"
        aria-label="字段分类"
      />
      <template v-if="columnView === 'flags'">
        <span class="text-xs text-(--el-text-color-secondary) select-none">批量设置：</span>
        <ElSpace size="small">
          <ElDropdown>
            <ElButton size="small" type="primary" plain>查询</ElButton>
            <template #dropdown>
              <ElDropdownMenu>
                <ElDropdownItem @click="bulkSet('is_query', true)">全选</ElDropdownItem>
                <ElDropdownItem @click="bulkSet('is_query', false)">全不选</ElDropdownItem>
              </ElDropdownMenu>
            </template>
          </ElDropdown>
          <ElDropdown>
            <ElButton size="small" type="success" plain>列表</ElButton>
            <template #dropdown>
              <ElDropdownMenu>
                <ElDropdownItem @click="bulkSet('is_list', true)">全选</ElDropdownItem>
                <ElDropdownItem @click="bulkSet('is_list', false)">全不选</ElDropdownItem>
              </ElDropdownMenu>
            </template>
          </ElDropdown>
          <ElDropdown>
            <ElButton size="small" type="warning" plain>新增</ElButton>
            <template #dropdown>
              <ElDropdownMenu>
                <ElDropdownItem @click="bulkSet('is_insert', true)">全选</ElDropdownItem>
                <ElDropdownItem @click="bulkSet('is_insert', false)">全不选</ElDropdownItem>
              </ElDropdownMenu>
            </template>
          </ElDropdown>
          <ElDropdown>
            <ElButton size="small" type="danger" plain>编辑</ElButton>
            <template #dropdown>
              <ElDropdownMenu>
                <ElDropdownItem @click="bulkSet('is_edit', true)">全选</ElDropdownItem>
                <ElDropdownItem @click="bulkSet('is_edit', false)">全不选</ElDropdownItem>
              </ElDropdownMenu>
            </template>
          </ElDropdown>
        </ElSpace>
      </template>
      <ElInput
        v-model="columnKeyword"
        clearable
        placeholder="筛选列名或注释"
        class="w-60"
        :prefix-icon="Search"
      />
    </div>
    <div class="data-table__content">
      <FaTable
        ref="dragTable"
        v-loading="loading"
        :data="displayColumns"
        :columns="activeColumns"
        row-key="id"
        :height="tableHeight"
        size="small"
        highlight-current-row
        border
        stripe
      >
        <template #empty>
          <FaEmptyState icon="ri:inbox-line" :title="$t('common.noData')" compact />
        </template>
        <template #drag>
          <span
            class="gencode-drag-handle inline-flex items-center justify-center w-7 h-5.5 text-sm leading-none text-(--el-text-color-secondary) cursor-grab select-none"
            :class="{
              disabled: !!columnKeyword.trim(),
              'cursor-not-allowed opacity-35': !!columnKeyword.trim(),
            }"
            title="拖拽排序（筛选时禁用）"
          >
            <ElIcon><Rank /></ElIcon>
          </span>
        </template>
        <template #column_length="{ row }">
          <ElInput v-model="row.column_length" :disabled="!!row.is_pk" />
        </template>
        <template #column_comment="{ row }">
          <ElInput v-model="row.column_comment" />
        </template>
        <template #python_type="{ row }">
          <ElSelect v-model="row.python_type">
            <ElOption label="str" value="str" />
            <ElOption label="int" value="int" />
            <ElOption label="float" value="float" />
            <ElOption label="Decimal" value="Decimal" />
            <ElOption label="date" value="date" />
            <ElOption label="time" value="time" />
            <ElOption label="datetime" value="datetime" />
            <ElOption label="bytes" value="bytes" />
            <ElOption label="dict" value="dict" />
            <ElOption label="list" value="list" />
          </ElSelect>
        </template>
        <template #python_field="{ row }">
          <ElInput v-model="row.python_field" />
        </template>
        <template #is_insert="{ row }">
          <ElCheckbox v-model="row.is_insert" />
        </template>
        <template #is_edit="{ row }">
          <ElCheckbox v-model="row.is_edit" />
        </template>
        <template #is_list="{ row }">
          <ElCheckbox v-model="row.is_list" />
        </template>
        <template #is_query="{ row }">
          <ElCheckbox v-model="row.is_query" />
        </template>
        <template #query_type="{ row }">
          <ElSelect
            v-model="row.query_type"
            :disabled="!queryConfigEnabled(row)"
            :placeholder="queryConfigEnabled(row) ? '请选择' : '未启用查询'"
          >
            <ElOption label="=" value="EQ" />
            <ElOption label="!=" value="NE" />
            <ElOption label=">" value="GT" />
            <ElOption label=">=" value="GTE" />
            <ElOption label="<" value="LT" />
            <ElOption label="<=" value="LTE" />
            <ElOption label="LIKE" value="LIKE" />
            <ElOption label="BETWEEN" value="BETWEEN" />
          </ElSelect>
        </template>
        <template #column_default="{ row }">
          <ElInput v-model="row.column_default" :disabled="!!row.is_pk" />
        </template>
        <template #is_increment="{ row }">
          <ElCheckbox v-model="row.is_increment" />
        </template>
        <template #is_nullable="{ row }">
          <ElCheckbox v-model="row.is_nullable" />
        </template>
        <template #is_unique="{ row }">
          <ElCheckbox v-model="row.is_unique" />
        </template>
        <template #is_pk="{ row }">
          <ElCheckbox v-model="row.is_pk" />
        </template>
        <template #html_type="{ row }">
          <ElSelect v-if="formConfigEnabled(row)" v-model="row.html_type">
            <ElOption label="文本框" value="input" />
            <ElOption label="文本域" value="textarea" />
            <ElOption label="下拉框" value="select" />
            <ElOption label="单选框" value="radio" />
            <ElOption label="复选框" value="checkbox" />
            <ElOption label="日期控件" value="datetime" />
            <ElOption label="图片上传" value="imageUpload" />
            <ElOption label="文件上传" value="fileUpload" />
            <ElOption label="富文本控件" value="editor" />
          </ElSelect>
          <ElTooltip v-else content="开启「新增」或「编辑」后可配置表单" placement="top">
            <span
              class="inline-flex h-8 items-center text-(--el-text-color-placeholder) select-none"
              tabindex="0"
            >
              —
            </span>
          </ElTooltip>
        </template>
        <template #dict_type="{ row }">
          <ElSelect
            v-if="formConfigEnabled(row)"
            v-model="row.dict_type"
            clearable
            filterable
            placeholder="请选择"
          >
            <ElOption
              v-for="dict in dictOptions"
              :key="dict.dict_type"
              :label="dict.dict_name"
              :value="dict.dict_type || ''"
            >
              <span :style="'float: left'">{{ dict.dict_name }}</span>
              <span class="float-right text-[13px] text-(--el-text-color-secondary)">
                {{ dict.dict_type }}
              </span>
            </ElOption>
          </ElSelect>
          <ElTooltip v-else content="开启「新增」或「编辑」后可配置表单" placement="top">
            <span
              class="inline-flex h-8 items-center text-(--el-text-color-placeholder) select-none"
              tabindex="0"
            >
              —
            </span>
          </ElTooltip>
        </template>
      </FaTable>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Rank, Search } from "@element-plus/icons-vue";
import { useDraggable } from "vue-draggable-plus";
import type { GenTableSchema, GenTableColumnSchema } from "@/api/module_generator/gencode";
import type { DictTable } from "@/api/module_system/dict";
import type { ColumnOption } from "@/types/component";
import {
  GENCODE_COLUMN_VIEW_OPTIONS,
  formConfigEnabled,
  queryConfigEnabled,
  type GencodeColumnView,
} from "./gencode-column-view";

defineOptions({ name: "GenColumnsStep" });

const info = defineModel<GenTableSchema>("info", { required: true });

defineProps<{
  dictOptions: DictTable[];
  loading: boolean;
  bulkSet: (field: string | string[], value: unknown) => void;
}>();

const columnKeyword = ref("");
const columnView = ref<GencodeColumnView>("base");
const columnViewOptions = GENCODE_COLUMN_VIEW_OPTIONS;
const dragTable = ref<{ elTableRef?: { $el?: HTMLElement } } | null>(null);

const tableColumns: ColumnOption[] = [
  { prop: "drag", label: "排序", width: 56, fixed: true, align: "center", useSlot: true },
  { type: "index", label: "序号", width: 60, fixed: true },
  { prop: "column_name", label: "列名", minWidth: 180, showOverflowTooltip: true },
  { prop: "column_type", label: "类型", minWidth: 140, showOverflowTooltip: true },
  { prop: "column_length", label: "长度", minWidth: 100, useSlot: true },
  { prop: "column_comment", label: "注释", minWidth: 220, useSlot: true },
  { prop: "column_default", label: "默认值", minWidth: 220, useSlot: true },
  { prop: "python_type", label: "后端类型", minWidth: 170, useSlot: true },
  { prop: "python_field", label: "后端属性", minWidth: 240, useSlot: true },
  { prop: "is_insert", label: "新增", minWidth: 80, align: "center", useSlot: true },
  { prop: "is_edit", label: "编辑", minWidth: 80, align: "center", useSlot: true },
  { prop: "is_list", label: "列表", minWidth: 80, align: "center", useSlot: true },
  { prop: "is_query", label: "查询", minWidth: 80, align: "center", useSlot: true },
  { prop: "query_type", label: "查询方式", minWidth: 150, useSlot: true },
  { prop: "is_increment", label: "自增", minWidth: 80, align: "center", useSlot: true },
  { prop: "is_nullable", label: "可空", minWidth: 80, align: "center", useSlot: true },
  { prop: "is_unique", label: "唯一", minWidth: 80, align: "center", useSlot: true },
  { prop: "is_pk", label: "主键", minWidth: 80, align: "center", useSlot: true },
  { prop: "html_type", label: "表单类型", minWidth: 220, useSlot: true },
  { prop: "dict_type", label: "字典类型", minWidth: 240, useSlot: true },
];

const columnGroups: Record<GencodeColumnView, string[]> = {
  base: [
    "drag",
    "index",
    "column_name",
    "column_type",
    "column_length",
    "column_comment",
    "column_default",
    "is_increment",
    "is_nullable",
    "is_unique",
    "is_pk",
  ],
  backend: ["drag", "index", "column_name", "python_type", "python_field"],
  page: ["drag", "index", "column_name", "html_type", "dict_type"],
  flags: [
    "drag",
    "index",
    "column_name",
    "is_insert",
    "is_edit",
    "is_list",
    "is_query",
    "query_type",
  ],
};

const activeColumns = computed(() =>
  tableColumns.filter((column) =>
    columnGroups[columnView.value].includes(String(column.prop ?? column.type ?? ""))
  )
);
const dragContainer = ref<HTMLElement | null>(null);
let draggableApi: { destroy?: () => void; pause?: () => void; start?: () => void } | null = null;

// 计算表格高度：视口高度 - 顶部导航栏 - 步骤条 - 提示文字 - 筛选栏 - 底部按钮 - 边距
// 大约：60(顶部) + 60(步骤) + 30(提示) + 50(筛选) + 80(底部按钮) + 100(边距) = 380px
const tableHeight = computed(() => {
  return "calc(100vh - 270px)"; // -80 底部按钮
});

const columnsModel = computed({
  get: () => info.value.columns || [],
  set: (v) => {
    info.value.columns = v as GenTableColumnSchema[];
  },
});

const displayColumns = computed(() => {
  const cols = info.value.columns || [];
  const q = columnKeyword.value.trim().toLowerCase();
  if (!q) return cols;
  return cols.filter((c) => {
    const name = String(c.column_name ?? "").toLowerCase();
    const comment = String(c.column_comment ?? "").toLowerCase();
    return name.includes(q) || comment.includes(q);
  });
});

function syncSortNumbers() {
  const cols = columnsModel.value || [];
  cols.forEach((c, idx) => {
    c.sort = idx + 1;
  });
}

async function setupRowDraggable() {
  // 筛选状态下禁用拖拽：displayColumns 是子集，直接拖拽会导致索引映射混乱
  if (columnKeyword.value.trim()) {
    draggableApi?.destroy?.();
    draggableApi = null;
    dragContainer.value = null;
    return;
  }

  await nextTick();
  const el = dragTable.value?.elTableRef?.$el as HTMLElement | undefined;
  const tbody = el?.querySelector?.(".el-table__body-wrapper tbody") as HTMLElement | null;
  if (!tbody) return;
  dragContainer.value = tbody;

  // 重新绑定
  draggableApi?.destroy?.();
  draggableApi = useDraggable(dragContainer, columnsModel, {
    animation: 150,
    draggable: "tr",
    handle: ".gencode-drag-handle:not(.disabled)",
    onEnd() {
      syncSortNumbers();
    },
  });
}

onMounted(() => {
  void setupRowDraggable();
});

watch(
  () => [columnKeyword.value, columnView.value, (info.value.columns || []).length],
  async () => {
    await setupRowDraggable();
  }
);

onBeforeUnmount(() => {
  draggableApi?.destroy?.();
  draggableApi = null;
});
</script>
