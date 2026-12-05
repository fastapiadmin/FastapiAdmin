<template>
  <FaDialog ref="dialogRef" v-model="open" title="导入表" width="min(860px, 94vw)" append-to-body>
    <ElForm ref="importQueryRef" :model="query" :inline="true">
      <ElFormItem label="表名称" prop="table_name">
        <ElInput
          v-model="query.table_name"
          placeholder="请输入表名称"
          clearable
          class="w-45"
          @keyup.enter="emit('query')"
        />
      </ElFormItem>
      <ElFormItem label="表描述" prop="table_comment">
        <ElInput
          v-model="query.table_comment"
          placeholder="请输入表描述"
          clearable
          class="w-45"
          @keyup.enter="emit('query')"
        />
      </ElFormItem>
      <ElFormItem>
        <ElButton
          v-hasPerm="['module_generator:dblist:query']"
          type="primary"
          :icon="Search"
          @click="emit('query')"
        >
          搜索
        </ElButton>
        <ElButton
          v-hasPerm="['module_generator:dblist:query']"
          :icon="Refresh"
          @click="emit('reset')"
        >
          重置
        </ElButton>
      </ElFormItem>
    </ElForm>
    <FaTable
      ref="tableRef"
      :data="data"
      :columns="tableColumns"
      height="calc(100vh - 560px)"
      class="mb-5"
      @row-click="onRowClick"
      @selection-change="onSelectionChange"
    >
      <template #empty>
        <FaEmptyState icon="ri:inbox-line" :title="$t('common.noData')" compact />
      </template>
      <template #__index="{ $index }">
        {{ ((query.page_no ?? 1) - 1) * (query.page_size ?? 10) + $index + 1 }}
      </template>
    </FaTable>
    <FaPagination
      v-model:page="query.page_no"
      v-model:limit="query.page_size"
      :total="total"
      @pagination="emit('fetch')"
    />
    <template #footer>
      <div class="dialog-footer">
        <ElButton type="primary" :loading="confirmLoading" @click="emit('confirm')">确 定</ElButton>
        <ElButton @click="open = false">取 消</ElButton>
      </div>
    </template>
  </FaDialog>
</template>

<script setup lang="ts">
import type { FormInstance, TableInstance } from "element-plus";
import { Search, Refresh } from "@element-plus/icons-vue";
import type { DBTableSchema, GenTablePageQuery } from "@/api/module_generator/gencode";
import FaDialog from "@/components/modal/fa-dialog/index.vue";
import type { ColumnOption } from "@/types/component";

defineOptions({ name: "ImportDbTableDialog" });

defineProps<{
  data: DBTableSchema[];
  total: number;
  confirmLoading: boolean;
}>();

const open = defineModel<boolean>({ required: true });
const query = defineModel<GenTablePageQuery>("query", { required: true });

interface Emits {
  query: [];
  reset: [];
  confirm: [];
  fetch: [];
  "selection-change": [rows: { table_name: string; table_comment: string }[]];
}

const emit = defineEmits<Emits>();

const importQueryRef = ref<FormInstance>();
const tableRef = ref<{ elTableRef?: TableInstance }>();

const tableColumns: ColumnOption[] = [
  { type: "selection", width: 55 },
  { prop: "__index", label: "序号", width: 60, align: "center", fixed: true, useSlot: true },
  { prop: "database_name", label: "数据库名称", showOverflowTooltip: true },
  { prop: "table_name", label: "表名称", showOverflowTooltip: true },
  { prop: "table_comment", label: "表描述", showOverflowTooltip: true },
  { prop: "table_type", label: "表类型" },
];

function onRowClick(row: DBTableSchema) {
  tableRef.value?.elTableRef?.toggleRowSelection(row);
}

function onSelectionChange(selection: DBTableSchema[]) {
  emit(
    "selection-change",
    selection.map((item) => ({
      table_name: item.table_name || "",
      table_comment: item.table_comment || "",
    }))
  );
}

defineExpose({
  resetQueryForm: () => importQueryRef.value?.resetFields(),
});
</script>
