<template>
  <FaDialog
    v-model="visible"
    title="创建数据表"
    size="lg"
    append-to-body
    dialog-class="create-table-dialog"
    @opened="onDialogOpened"
  >
    <div class="sql-pane">
      <div class="mb-2 flex items-center justify-between gap-3">
        <ElDropdown trigger="click" @command="onSqlPresetCommand">
          <ElButton type="primary" size="small">
            插入示例模板
            <ElIcon class="el-icon--right"><ArrowDown /></ElIcon>
          </ElButton>
          <template #dropdown>
            <ElDropdownMenu>
              <ElDropdownItem command="single-mysql">单表 · MySQL</ElDropdownItem>
              <ElDropdownItem command="single-postgres">单表 · PostgreSQL</ElDropdownItem>
              <ElDropdownItem command="master-mysql" divided>主子表 · MySQL</ElDropdownItem>
              <ElDropdownItem command="master-postgres">主子表 · PostgreSQL</ElDropdownItem>
            </ElDropdownMenu>
          </template>
        </ElDropdown>
        <ElLink type="primary" :disabled="!sqlText" @click="copySql">
          <ElIcon><FaSvgIcon icon="ri:file-copy-line" /></ElIcon>
          复制
        </ElLink>
      </div>

      <ElScrollbar max-height="min(42vh, 360px)" class="sql-editor-scroll">
        <Codemirror
          ref="sqlRef"
          v-model:value="sqlText"
          :options="sqlOptions"
          border
          height="300px"
          width="100%"
          placeholder="在此输入 CREATE TABLE 语句…"
          @ready="onEditorReady"
        />
      </ElScrollbar>
    </div>

    <template #footer>
      <div class="fa-dialog-footer">
        <ElButton @click="handleCancel">取消</ElButton>
        <ElButton type="primary" :loading="loading" @click="handleConfirm">创建表</ElButton>
      </div>
    </template>
  </FaDialog>
</template>

<script setup lang="ts">
import "codemirror/mode/sql/sql.js";
import "codemirror/addon/display/placeholder.js";
import "codemirror/addon/edit/matchbrackets.js";
import "codemirror/addon/edit/closebrackets.js";
import Codemirror from "codemirror-editor-vue3";
import type { Editor, EditorConfiguration } from "codemirror";
import type { CmComponentRef } from "codemirror-editor-vue3";
import { ElMessage } from "element-plus";
import { ArrowDown } from "@element-plus/icons-vue";
import { useClipboard } from "@vueuse/core";
import { useSettingsStore } from "@stores";
import { ThemeMode } from "@/enums/settings/theme.enum";
import {
  getExampleFromPresetMasterSub,
  getExampleFromPresetSingle,
} from "../utils/createTableSqlExamples";
import FaDialog from "@/components/modal/fa-dialog/index.vue";

defineOptions({ name: "CreateTableDialog" });

const visible = defineModel<boolean>({ default: false });

defineProps<{
  loading?: boolean;
}>();

interface Emits {
  submit: [sql: string];
}

const emit = defineEmits<Emits>();

const { copy } = useClipboard();
const settingsStore = useSettingsStore();

const sqlText = ref("");
const sqlRef = ref<CmComponentRef>();

const codeTheme = ref(settingsStore.theme === ThemeMode.DARK ? "vs-code-dark" : "vs-code-light");

type SqlEditorOptions = EditorConfiguration & {
  foldGutter?: boolean;
  styleActiveLine?: boolean;
  matchBrackets?: boolean;
  autoCloseBrackets?: boolean;
};

const sqlOptions: SqlEditorOptions = {
  mode: "text/x-sql",
  lineNumbers: true,
  foldGutter: false,
  styleActiveLine: true,
  matchBrackets: true,
  autoCloseBrackets: true,
  smartIndent: true,
  indentUnit: 2,
  tabSize: 2,
  readOnly: false,
  theme: codeTheme.value,
  lineWrapping: true,
  autofocus: false,
};

watch(
  () => settingsStore.theme,
  (t) => {
    const newTheme = t === ThemeMode.DARK ? "vs-code-dark" : "vs-code-light";
    codeTheme.value = newTheme;
    sqlOptions.theme = newTheme;
    if (sqlRef.value?.cminstance) {
      sqlRef.value.cminstance.setOption("theme", newTheme);
    }
  }
);

function onEditorReady(cm: Editor) {
  // 组件库会强制追加折叠 gutter；通过实例 API 只保留行号 gutter。
  cm.setOption("gutters", ["CodeMirror-linenumbers"]);
  nextTick(() => cm.refresh());
}

function onDialogOpened() {
  sqlText.value = "";
  // CodeMirror 在隐藏弹窗中初始化时测不到真实行号宽度，打开后必须刷新布局。
  nextTick(() => {
    requestAnimationFrame(() => {
      sqlRef.value?.cminstance?.refresh();
      sqlRef.value?.cminstance?.focus();
    });
  });
}

function onSqlPresetCommand(cmd: string) {
  switch (cmd) {
    case "single-mysql":
      sqlText.value = getExampleFromPresetSingle("mysql");
      break;
    case "single-postgres":
      sqlText.value = getExampleFromPresetSingle("postgres");
      break;
    case "master-mysql":
      sqlText.value = getExampleFromPresetMasterSub("mysql");
      break;
    case "master-postgres":
      sqlText.value = getExampleFromPresetMasterSub("postgres");
      break;
  }
}

function copySql() {
  if (!sqlText.value) {
    ElMessage.warning("没有可复制的内容");
    return;
  }
  copy(sqlText.value);
  ElMessage.success("已复制");
}

function handleConfirm() {
  const sql = sqlText.value.trim();
  if (!sql) {
    ElMessage.error("请填写 SQL");
    return;
  }
  emit("submit", sql);
}

function handleCancel() {
  visible.value = false;
}
</script>
