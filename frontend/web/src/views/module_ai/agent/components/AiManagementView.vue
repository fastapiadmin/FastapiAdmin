<template>
  <FaNoPermission
    v-if="!canView || !canQuery"
    :title="pageNoPermissionTitle"
    :description="pageNoPermissionDescription"
  />
  <FaTablePage
    v-else
    v-model:show-search-bar="showSearchBar"
    v-model:columns="columnChecks"
    :loading="loading"
    @refresh="refreshData"
  >
    <template #search>
      <FaSearchBar
        v-show="showSearchBar"
        ref="searchBarRef"
        v-model="searchForm"
        :items="searchItems"
        :show-expand="false"
        :show-reset="canSearch"
        :show-search="canSearch"
        :disabled-search="!canSearch"
        :default-expanded="false"
        @search="handleSearch"
        @reset="handleReset"
      />
    </template>

    <template #header-left>
      <FaTableHeaderLeft
        :remove-ids="selectedIds"
        :perm-create="[`${permPrefix}:create`]"
        :perm-delete="[`${permPrefix}:delete`]"
        :delete-loading="batchDeleting"
        :create-loading="createLoading"
        @add="openCreate"
        @delete="handleBatchDelete"
      />
      <ElButton
        v-if="mode === 'mcp'"
        v-hasPerm="[`${permPrefix}:query`]"
        class="ai-header-action"
        @click="openMcpStats"
      >
        调用统计
      </ElButton>
    </template>

    <FaTable
      mobile-cards
      ref="faTableRef"
      :loading="loading"
      :data="data"
      :columns="columns"
      :pagination="pagination"
      :error="error"
      @selection-change="onTableSelectionChange"
      @pagination:size-change="handleSizeChange"
      @pagination:current-change="handleCurrentChange"
      @retry="getData"
    >
      <template #empty>
        <FaEmptyState :icon="pageIcon" :title="`暂无${pageLabel}`" description="点击右上角新增" />
      </template>
      <template #mobile-card="{ row, selected, toggle }">
        <div class="flex items-start justify-between gap-2">
          <ElCheckbox class="mt-0.5 shrink-0" :model-value="selected" @change="toggle" />
          <div class="min-w-0 flex-1">
            <div class="text-sm font-medium truncate">{{ row.name }}</div>
            <div class="mt-0.5 text-xs text-g-600">{{ row.code }}</div>
          </div>
          <FaStatusTag
            :type="row.status === 0 ? 'success' : 'danger'"
            :label="row.status === 0 ? $t('common.enabled') : $t('common.disabled')"
          />
        </div>
        <div class="mt-3 flex gap-2">
          <ElButton link type="primary" size="small" @click="openEdit(row)">编辑</ElButton>
          <ElButton link type="danger" size="small" @click="deleteRow(row)">删除</ElButton>
        </div>
      </template>
    </FaTable>

    <template #dialogs>
      <FaDialog
        v-model="dialog.visible"
        :title="dialog.title"
        dialog-class="crud-embed-dialog"
        modal-class="crud-embed-dialog"
        :form-mode="dialog.type"
        :confirm-loading="submitLoading"
        @cancel="dialog.visible = false"
        @close="dialog.visible = false"
        @confirm="submit"
        size="lg"
      >
        <FaForm
          ref="dataFormRef"
          v-model="formData"
          :items="formItems"
          :rules="rules"
          label-suffix=":"
          :label-width="96"
          label-position="right"
          :span="24"
          :gutter="16"
          :show-reset="false"
          :show-submit="false"
          scrollbar
          max-height="70vh"
        >
          <template #tool_keys>
            <ElSelect
              v-model="formData.tool_keys"
              class="w-full"
              multiple
              filterable
              collapse-tags
              collapse-tags-tooltip
              :max-collapse-tags="2"
              placeholder="不选则无工具"
            >
              <ElOption
                v-for="tool in options.tools"
                :key="tool.name"
                :label="tool.name"
                :value="tool.name"
              >
                <div class="ai-tool-option">
                  <span class="ai-tool-option__name">{{ tool.name }}</span>
                  <span class="ai-tool-option__desc">{{ tool.description }}</span>
                </div>
              </ElOption>
            </ElSelect>
          </template>
          <template #steps>
            <div class="workflow-steps">
              <div v-if="!formData.steps?.length" class="workflow-steps__empty">
                <FaSvgIcon icon="ri:flow-chart" />
                <span>还没有步骤，添加一个执行团队开始编排</span>
              </div>
              <div v-for="(step, index) in formData.steps" :key="index" class="workflow-steps__row">
                <span class="workflow-steps__index">{{ Number(index) + 1 }}</span>
                <ElSelect
                  v-model="step.team_code"
                  class="workflow-steps__team"
                  filterable
                  placeholder="选择执行团队"
                >
                  <ElOption
                    v-for="team in options.teams"
                    :key="team.code"
                    :label="team.name"
                    :value="team.code"
                  >
                    <span class="workflow-steps__team-option">
                      <span>{{ team.name }}</span>
                      <span class="workflow-steps__team-code">{{ team.code }}</span>
                    </span>
                  </ElOption>
                </ElSelect>
                <ElInput
                  v-model="step.message"
                  class="workflow-steps__message"
                  maxlength="2000"
                  clearable
                  placeholder="该步骤的执行说明（可选）"
                />
                <FaIconButton
                  icon="ri:delete-bin-line"
                  :aria-label="`删除第 ${Number(index) + 1} 个步骤`"
                  class="workflow-steps__remove"
                  @click="removeWorkflowStep(Number(index))"
                />
              </div>
              <div class="workflow-steps__footer">
                <ElButton type="primary" plain size="small" @click="addWorkflowStep">
                  <ElIcon><FaSvgIcon icon="ri:add-line" /></ElIcon>
                  <span>添加步骤</span>
                </ElButton>
                <span class="workflow-steps__hint">步骤按从上到下顺序执行，每步需选择执行团队</span>
              </div>
            </div>
          </template>
        </FaForm>
      </FaDialog>

      <FaDialog
        v-model="runDialog.visible"
        :title="`运行：${runDialog.team?.name || ''}`"
        size="lg"
      >
        <ElInput
          v-model="runDialog.message"
          type="textarea"
          :rows="3"
          :placeholder="
            props.mode === 'workflow' ? '输入给 Workflow 的初始任务' : '输入给智能团队的任务'
          "
        />
        <pre v-if="runDialog.result" class="ai-run-result">{{ runDialog.result }}</pre>
        <ElCollapse v-if="runDialog.steps.length" class="mt-3">
          <ElCollapseItem
            v-for="step in runDialog.steps"
            :key="step.step"
            :name="String(step.step)"
            :title="`步骤 ${step.step} · ${step.team_code} · ${step.status}`"
          >
            <div class="text-xs text-g-500">尝试 {{ step.attempts }} 次</div>
            <div v-if="step.error" class="text-xs text-(--el-color-danger)">{{ step.error }}</div>
            <pre v-if="step.content" class="ai-run-result">{{ step.content }}</pre>
          </ElCollapseItem>
        </ElCollapse>
        <ElAlert
          v-if="runDialog.paused"
          type="warning"
          :closable="false"
          show-icon
          title="Workflow 已暂停，等待人工确认"
          class="mt-3"
        />
        <template #footer>
          <ElButton @click="runDialog.visible = false">关闭</ElButton>
          <ElButton
            v-if="runDialog.paused"
            type="primary"
            :loading="runDialog.loading"
            @click="resumeRun"
          >
            确认并继续
          </ElButton>
          <ElButton v-else type="primary" :loading="runDialog.loading" @click="runTeam">
            运行
          </ElButton>
        </template>
      </FaDialog>

      <FaDialog v-model="mcpStatsVisible" title="MCP 调用统计" size="lg">
        <div class="ai-stats-filter">
          <span>统计周期</span>
          <ElSelect v-model="mcpStatsDays" class="ai-stats-days" @change="loadMcpStats">
            <ElOption label="近 7 天" :value="7" />
            <ElOption label="近 30 天" :value="30" />
          </ElSelect>
        </div>
        <ElTable :data="mcpStats?.items || []" size="small" stripe>
          <ElTableColumn
            prop="server_name"
            label="MCP 服务"
            min-width="140"
            show-overflow-tooltip
          />
          <ElTableColumn prop="tool" label="工具" min-width="150" show-overflow-tooltip />
          <ElTableColumn prop="calls" label="调用" width="80" />
          <ElTableColumn prop="errors" label="失败" width="80" />
          <ElTableColumn label="平均耗时" width="110">
            <template #default="{ row }">{{ row.avg_ms }}ms</template>
          </ElTableColumn>
        </ElTable>
        <ElDivider>按天趋势</ElDivider>
        <ElTable :data="mcpStats?.daily || []" size="small" stripe>
          <ElTableColumn prop="date" label="日期" min-width="140" />
          <ElTableColumn prop="calls" label="调用" width="90" />
          <ElTableColumn prop="errors" label="失败" width="90" />
        </ElTable>
      </FaDialog>
    </template>
  </FaTablePage>
</template>

<script setup lang="ts">
import { ElMessage } from "element-plus";
import ManagementAPI, {
  type AiMcpServer,
  type AiMcpStats,
  type AiTeam,
  type AiToolOption,
  type AiWorkflow,
} from "@/api/module_ai/management";
import type { ColumnOption } from "@/types/component";
import FaNoPermission from "@/components/feedback/fa-no-permission/index.vue";
import { checkPerm } from "@/utils/checkPerm";
import type FaSearchBar from "@/components/forms/fa-search-bar/index.vue";
import type { SearchFormItem } from "@/components/forms/fa-search-bar/index.vue";
import type FaForm from "@/components/forms/fa-form/index.vue";
import type { FormItem } from "@/components/forms/fa-form/index.vue";
import {
  cloneWorkflowSteps,
  getWorkflowStepsError,
  normalizeWorkflowSteps,
} from "../workflow-steps";
import {
  formatDateTime,
  renderTableOperationCell,
  resolveStatusColumns,
  type TableOperationAction,
} from "@utils";

const props = defineProps<{ mode: "agent" | "team" | "skill" | "mcp" | "workflow" }>();

const pageLabels = {
  agent: "智能体",
  team: "智能团队",
  skill: "技能",
  mcp: "MCP 服务",
  workflow: "AI工作流",
} as const;
const pageIcons = {
  agent: "ri:robot-2-line",
  team: "ri:team-line",
  skill: "ri:magic-line",
  mcp: "ri:plug-line",
  workflow: "ri:flow-chart",
} as const;
const pageLabel = computed(() => pageLabels[props.mode]);
const pageIcon = computed(() => pageIcons[props.mode]);
const permPrefix = computed(() => `module_task:ai:${props.mode}`);
const canView = computed(() => checkPerm(`${permPrefix.value}:view`));
const canQuery = computed(() => checkPerm(`${permPrefix.value}:query`));
const canSearch = computed(() => checkPerm(`${permPrefix.value}:search`));
const pageNoPermissionTitle = computed(() => (canView.value ? "暂无查询权限" : "暂无页面访问权限"));
const pageNoPermissionDescription = computed(() =>
  canView.value
    ? "当前账号可以进入页面，但没有查询该列表的权限，请联系管理员分配查询权限。"
    : `当前账号没有访问「${pageLabel.value}」页面的权限，请联系管理员分配查看权限。`
);

const searchForm = ref<{ name?: string; code?: string; status?: number }>({});
const showSearchBar = ref(true);
const searchBarRef = ref<InstanceType<typeof FaSearchBar> | null>(null);
const faTableRef = ref<{ elTableRef?: { clearSelection: () => void } } | null>(null);
const { selectedRows, selectedIds, batchDeleting, onTableSelectionChange } =
  useTableSelection<Record<string, any>>();
const createLoading = ref(false);
const submitLoading = ref(false);
const dataFormRef = ref<InstanceType<typeof FaForm> | null>(null);

const dialog = reactive<{ visible: boolean; type: "create" | "update"; title: string }>({
  visible: false,
  type: "create",
  title: "",
});
const formData = ref<Record<string, any>>({});
const options = reactive({
  depts: [] as Array<{ label: string; value: number }>,
  agents: [] as any[],
  skills: [] as any[],
  tools: [] as AiToolOption[],
  mcp: [] as AiMcpServer[],
  teams: [] as any[],
});
const runDialog = reactive<{
  visible: boolean;
  team: AiTeam | AiWorkflow | null;
  message: string;
  result: string;
  steps: any[];
  paused: boolean;
  runId: string;
  sessionId: string;
  stepId: string;
  loading: boolean;
}>({
  visible: false,
  team: null,
  message: "",
  result: "",
  steps: [],
  paused: false,
  runId: "",
  sessionId: "",
  stepId: "",
  loading: false,
});
const mcpStatsVisible = ref(false);
const mcpStatsDays = ref(7);
const mcpStats = ref<AiMcpStats | null>(null);

const searchItems = computed<SearchFormItem[]>(() => [
  {
    label: "名称",
    key: "name",
    type: "input",
    placeholder: `请输入${pageLabel.value}名称`,
    clearable: true,
    span: 8,
  },
  {
    label: "编码",
    key: "code",
    type: "input",
    placeholder: "请输入编码",
    clearable: true,
    span: 8,
  },
  {
    label: "状态",
    key: "status",
    type: "select",
    props: {
      options: [
        { label: "启用", value: 0 },
        { label: "停用", value: 1 },
      ],
      clearable: true,
      placeholder: "请选择状态",
    },
    span: 8,
  },
]);

const rules = computed(() => ({
  name: [{ required: true, message: "请输入名称", trigger: "blur" }],
  code: [{ required: true, message: "请输入编码", trigger: "blur" }],
}));

const formItems = computed<FormItem[]>(() => {
  const base: FormItem[] = [
    {
      label: "名称",
      key: "name",
      type: "input",
      span: 12,
      props: { placeholder: "请输入名称", maxlength: 64 },
    },
    {
      label: "编码",
      key: "code",
      type: "input",
      span: 12,
      props: {
        placeholder: "小写字母开头，如 ops_helper",
        maxlength: 64,
        disabled: dialog.type === "update",
      },
    },
    {
      label: "所属部门",
      key: "dept_id",
      type: "select",
      span: 12,
      props: { options: options.depts, clearable: true, placeholder: "全局，不限制部门" },
    },
    {
      label: "说明",
      key: "description",
      type: "input",
      span: 12,
      props: { placeholder: "请输入说明", maxlength: 2000 },
    },
    {
      label: "状态",
      key: "status",
      type: "radiogroup",
      span: 12,
      props: {
        options: [
          { label: "启用", value: 0 },
          { label: "停用", value: 1 },
        ],
      },
    },
  ];
  if (props.mode === "agent") {
    base.push(
      {
        label: "技能",
        key: "skill_codes",
        type: "select",
        span: 12,
        props: {
          options: options.skills.map((s) => ({ label: `${s.name} (${s.code})`, value: s.code })),
          multiple: true,
          collapseTags: true,
          placeholder: "选择技能",
        },
      },
      {
        label: "只读工具",
        key: "tool_keys",
        type: "select",
        span: 12,
        props: {
          options: options.tools.map((t) => ({
            label: `${t.name} · ${t.description}`,
            value: t.name,
          })),
          multiple: true,
          collapseTags: true,
          placeholder: "不选则无工具",
        },
      },
      {
        label: "MCP 服务",
        key: "mcp_server_codes",
        type: "select",
        span: 12,
        props: {
          options: options.mcp.map((m) => ({ label: `${m.name} (${m.code})`, value: m.code })),
          multiple: true,
          collapseTags: true,
          placeholder: "选择 MCP 服务",
        },
      },
      {
        label: "角色指令",
        key: "instructions",
        type: "input",
        span: 24,
        props: {
          type: "textarea",
          rows: 4,
          maxlength: 20000,
          placeholder: "定义职责、边界和输出要求",
        },
      }
    );
  } else if (props.mode === "team") {
    base.push(
      {
        label: "成员智能体",
        key: "member_codes",
        type: "select",
        span: 12,
        props: {
          options: options.agents.map((a) => ({ label: `${a.name} (${a.code})`, value: a.code })),
          multiple: true,
          collapseTags: true,
          placeholder: "留空则按部门自动选择",
        },
      },
      {
        label: "协作模式",
        key: "mode",
        type: "select",
        span: 12,
        props: {
          options: [
            { label: "主管协调 coordinate", value: "coordinate" },
            { label: "路由 route", value: "route" },
            { label: "广播 broadcast", value: "broadcast" },
            { label: "任务规划 tasks", value: "tasks" },
          ],
        },
      },
      { label: "任务规划", key: "enable_planning", type: "switch", span: 8 },
      { label: "回答反思", key: "enable_reflection", type: "switch", span: 8 },
      {
        label: "最大迭代",
        key: "max_iterations",
        type: "number",
        span: 8,
        props: { min: 1, max: 30 },
      },
      {
        label: "团队指令",
        key: "instructions",
        type: "input",
        span: 24,
        props: { type: "textarea", rows: 3, maxlength: 20000 },
      }
    );
  } else if (props.mode === "skill") {
    base.push({
      label: "技能提示词",
      key: "instructions",
      type: "input",
      span: 24,
      props: { type: "textarea", rows: 6, maxlength: 20000 },
    });
  } else if (props.mode === "workflow") {
    return [
      ...base.filter((item) => item.key !== "dept_id"),
      {
        label: "执行步骤",
        key: "steps",
        span: 24,
      },
    ];
  } else {
    base.push(
      {
        label: "传输方式",
        key: "transport",
        type: "select",
        span: 12,
        props: {
          options: [
            { label: "Streamable HTTP", value: "streamable-http" },
            { label: "SSE", value: "sse" },
            { label: "stdio", value: "stdio" },
          ],
        },
      },
      {
        label: "启动命令",
        key: "command",
        type: "input",
        span: 12,
        props: { placeholder: "stdio 必填，如 npx -y ..." },
      },
      {
        label: "服务地址",
        key: "url",
        type: "input",
        span: 12,
        props: { placeholder: "SSE/HTTP 地址" },
      },
      {
        label: "工具白名单",
        key: "allowed_tools_text",
        type: "input",
        span: 12,
        props: { placeholder: "逗号分隔" },
      },
      {
        label: "需确认工具",
        key: "confirm_tools_text",
        type: "input",
        span: 12,
        props: { placeholder: "命中这些工具时先暂停等确认，逗号分隔；须在工具白名单内" },
      },
      {
        label: "连接超时",
        key: "timeout_seconds",
        type: "number",
        span: 12,
        props: { min: 1, max: 120 },
      }
    );
  }
  return base;
});

const opCtx = {
  onEdit: (row: any) => openEdit(row),
  onDelete: (row: any) => void deleteRow(row),
  onRun: (row: any) => openRun(row),
  onTest: (row: any) => void testMcp(row),
};

function buildColumns(): ColumnOption[] {
  return resolveStatusColumns<Record<string, any>>(() => [
    { type: "selection", width: 48, fixed: "left" },
    { type: "globalIndex", width: 56, label: "序号" },
    { prop: "name", label: "名称", minWidth: 120, showOverflowTooltip: true },
    { prop: "code", label: "编码", minWidth: 120, showOverflowTooltip: true },
    ...(props.mode === "agent" || props.mode === "team"
      ? [
          {
            prop: "dept_id",
            label: "部门",
            width: 120,
            formatter: (row: any) => deptName(row.dept_id),
          },
        ]
      : []),
    {
      prop: "status",
      label: "状态",
      width: 90,
      status: { 0: { type: "success", text: "启用" }, 1: { type: "danger", text: "停用" } },
    },
    {
      prop: "created_time",
      label: "创建时间",
      width: 180,
      formatter: (row: any) => formatDateTime(row.created_time),
    },
    {
      prop: "operation",
      label: "操作",
      width: props.mode === "team" ? 220 : 160,
      fixed: "right",
      align: "center",
      formatter: (row: any) => operationCell(row),
    },
  ])();
}

const {
  columns,
  columnChecks,
  data,
  error,
  loading,
  pagination,
  getData,
  replaceSearchParams,
  resetSearchParams,
  handleSizeChange,
  handleCurrentChange,
  refreshData,
  refreshCreate,
  refreshUpdate,
  refreshRemove,
} = useTable({
  core: {
    apiFn: (params: any) => {
      if (props.mode === "agent") return ManagementAPI.listAgents(params);
      if (props.mode === "team") return ManagementAPI.listTeams(params);
      if (props.mode === "skill") return ManagementAPI.listSkills(params);
      if (props.mode === "workflow") return ManagementAPI.listWorkflows(params);
      return ManagementAPI.listMcpServers(params);
    },
    apiParams: { page_no: 1, page_size: 10 },
    columnsFactory: buildColumns,
    immediate: false,
  },
});

function deptName(id?: number | null) {
  if (!id) return "全局";
  return options.depts.find((d) => d.value === id)?.label || `#${id}`;
}

function operationCell(row: any) {
  const actions: TableOperationAction[] = [
    {
      key: "edit",
      label: "编辑",
      artType: "edit",
      perm: `${permPrefix.value}:update`,
      run: () => opCtx.onEdit(row),
    },
    {
      key: "delete",
      label: "删除",
      artType: "delete",
      perm: `${permPrefix.value}:delete`,
      run: () => opCtx.onDelete(row),
    },
  ];
  if (props.mode === "team")
    actions.splice(1, 0, {
      key: "run",
      label: "运行",
      artType: "view",
      perm: `${permPrefix.value}:run`,
      run: () => opCtx.onRun(row),
    });
  if (props.mode === "workflow")
    actions.splice(1, 0, {
      key: "run",
      label: "试运行",
      artType: "view",
      perm: `${permPrefix.value}:run`,
      run: () => opCtx.onRun(row),
    });
  if (props.mode === "mcp")
    actions.splice(1, 0, {
      key: "test",
      label: "测试",
      artType: "view",
      perm: `${permPrefix.value}:update`,
      run: () => opCtx.onTest(row),
    });
  return renderTableOperationCell(actions, {
    wrapperClass: "inline-flex items-center gap-1 whitespace-nowrap",
  });
}

function initialForm(): Record<string, any> {
  if (props.mode === "agent")
    return {
      name: "",
      code: "",
      description: "",
      instructions: "",
      skill_codes: [],
      tool_keys: [],
      mcp_server_codes: [],
      dept_id: null,
      status: 0,
    };
  if (props.mode === "team")
    return {
      name: "",
      code: "",
      description: "",
      mode: "coordinate",
      member_codes: [],
      instructions: "",
      dept_id: null,
      max_iterations: 10,
      enable_planning: false,
      enable_reflection: false,
      status: 0,
    };
  if (props.mode === "skill")
    return { name: "", code: "", description: "", instructions: "", status: 0 };
  if (props.mode === "workflow")
    return { name: "", code: "", description: "", steps: [], status: 0 };
  return {
    name: "",
    code: "",
    description: "",
    transport: "streamable-http",
    command: "",
    url: "",
    allowed_tools_text: "",
    confirm_tools_text: "",
    timeout_seconds: 10,
    status: 0,
  };
}

function openCreate() {
  formData.value = initialForm();
  dialog.type = "create";
  dialog.title = `新增${pageLabel.value}`;
  dialog.visible = true;
}

function addWorkflowStep() {
  if (!Array.isArray(formData.value.steps)) formData.value.steps = [];
  formData.value.steps.push({ team_code: "", message: "" });
}

function removeWorkflowStep(index: number) {
  if (Array.isArray(formData.value.steps)) formData.value.steps.splice(index, 1);
}

function openEdit(row: any) {
  formData.value = { ...initialForm(), ...row };
  if (props.mode === "mcp") {
    formData.value.allowed_tools_text = (row.allowed_tools || []).join(", ");
    formData.value.confirm_tools_text = (row.confirm_tools || []).join(", ");
  }
  if (props.mode === "workflow") {
    formData.value.steps = cloneWorkflowSteps(row.steps);
  }
  dialog.type = "update";
  dialog.title = `编辑${pageLabel.value}`;
  dialog.visible = true;
}

function pickPayload(source: Record<string, any>): Record<string, any> {
  const fields: Record<string, string[]> = {
    agent: [
      "name",
      "code",
      "description",
      "instructions",
      "llm_config",
      "tool_keys",
      "skill_codes",
      "mcp_server_codes",
      "visibility",
      "role_ids",
      "dept_id",
      "status",
    ],
    team: [
      "name",
      "code",
      "description",
      "mode",
      "member_codes",
      "instructions",
      "dept_id",
      "max_iterations",
      "enable_planning",
      "enable_reflection",
      "max_reflections",
      "status",
    ],
    skill: ["name", "code", "description", "instructions", "status"],
    workflow: ["name", "code", "description", "status"],
    mcp: [
      "name",
      "code",
      "description",
      "transport",
      "command",
      "url",
      "allowed_tools",
      "tool_permissions",
      "confirm_tools",
      "timeout_seconds",
      "status",
    ],
  };
  return Object.fromEntries(
    (fields[props.mode] || []).filter((key) => key in source).map((key) => [key, source[key]])
  );
}

async function submit() {
  await dataFormRef.value?.clearValidate?.();
  const valid = await dataFormRef.value?.validate?.();
  if (valid === false) return;
  submitLoading.value = true;
  try {
    const payload: any = pickPayload(formData.value);
    if (props.mode === "workflow") {
      const steps = normalizeWorkflowSteps(formData.value.steps || []);
      const stepsError = getWorkflowStepsError(steps);
      if (stepsError) {
        ElMessage.error(stepsError);
        return;
      }
      payload.steps = steps;
    }
    if (props.mode === "mcp") {
      payload.allowed_tools = String(payload.allowed_tools_text || "")
        .split(",")
        .map((x: string) => x.trim())
        .filter(Boolean);
      delete payload.allowed_tools_text;
      payload.confirm_tools = String(payload.confirm_tools_text || "")
        .split(",")
        .map((x: string) => x.trim())
        .filter(Boolean);
      delete payload.confirm_tools_text;
    }
    if (dialog.type === "create") {
      if (props.mode === "agent") await ManagementAPI.createAgent(payload);
      else if (props.mode === "team") await ManagementAPI.createTeam(payload);
      else if (props.mode === "skill") await ManagementAPI.createSkill(payload);
      else if (props.mode === "mcp") await ManagementAPI.createMcpServer(payload);
      else await ManagementAPI.createWorkflow(payload);
      await refreshCreate();
    } else {
      if (props.mode === "agent") await ManagementAPI.updateAgent(formData.value.id, payload);
      else if (props.mode === "team") await ManagementAPI.updateTeam(formData.value.id, payload);
      else if (props.mode === "skill") await ManagementAPI.updateSkill(formData.value.id, payload);
      else if (props.mode === "mcp")
        await ManagementAPI.updateMcpServer(formData.value.id, payload);
      else await ManagementAPI.updateWorkflow(formData.value.id, payload);
      await refreshUpdate();
    }
    ElMessage.success("保存成功");
    dialog.visible = false;
  } catch {
    ElMessage.error("保存失败，请检查字段或编码是否重复");
  } finally {
    submitLoading.value = false;
  }
}

async function deleteRow(row: any) {
  try {
    await confirmDelete(`确定删除「${row.name}」吗？`);
    if (props.mode === "agent") await ManagementAPI.deleteAgent([row.id]);
    else if (props.mode === "team") await ManagementAPI.deleteTeam([row.id]);
    else if (props.mode === "skill") await ManagementAPI.deleteSkill([row.id]);
    else if (props.mode === "mcp") await ManagementAPI.deleteMcpServer([row.id]);
    else await ManagementAPI.deleteWorkflow([row.id]);
    faTableRef.value?.elTableRef?.clearSelection();
    await refreshRemove();
  } catch {
    /* cancelled */
  }
}

async function handleBatchDelete() {
  if (!selectedIds.value.length) return;
  try {
    await confirmBatchDelete(
      selectedIds.value.length,
      selectedRows.value.map((r) => String(r.name ?? r.id))
    );
    if (props.mode === "agent") await ManagementAPI.deleteAgent(selectedIds.value);
    else if (props.mode === "team") await ManagementAPI.deleteTeam(selectedIds.value);
    else if (props.mode === "skill") await ManagementAPI.deleteSkill(selectedIds.value);
    else if (props.mode === "mcp") await ManagementAPI.deleteMcpServer(selectedIds.value);
    else await ManagementAPI.deleteWorkflow(selectedIds.value);
    faTableRef.value?.elTableRef?.clearSelection();
    await refreshRemove();
  } catch {
    /* cancelled */
  }
}

async function handleSearch(params: any) {
  if (!canSearch.value) return;
  replaceSearchParams({ name: params.name, code: params.code, status: params.status });
  await getData();
}

async function handleReset() {
  if (!canSearch.value) return;
  searchForm.value = {};
  await resetSearchParams();
  await getData();
}

function openRun(row: AiTeam | AiWorkflow) {
  runDialog.team = row;
  runDialog.message = "";
  runDialog.result = "";
  runDialog.steps = [];
  runDialog.paused = false;
  runDialog.runId = "";
  runDialog.sessionId = "";
  runDialog.stepId = "";
  runDialog.visible = true;
}

async function runTeam() {
  if (!runDialog.team?.id || !runDialog.message.trim()) return;
  runDialog.loading = true;
  try {
    const payload = { message: runDialog.message.trim() };
    const res =
      props.mode === "workflow"
        ? await ManagementAPI.runWorkflow(runDialog.team.id, payload)
        : await ManagementAPI.runTeam(runDialog.team.id, payload);
    const data = res.data.data as any;
    runDialog.result = data?.content || "";
    runDialog.steps = data?.steps || [];
    runDialog.paused = data?.status === "paused";
    runDialog.runId = data?.run_id || "";
    runDialog.sessionId = data?.session_id || "";
    runDialog.stepId = data?.requirements?.[0]?.step_id || "";
    if (runDialog.paused) {
      runDialog.result = data?.requirements?.[0]?.confirmation_message || "等待人工确认";
    }
  } catch {
    runDialog.result = "运行失败，请检查团队配置、模型或工具权限。";
  } finally {
    runDialog.loading = false;
  }
}

async function resumeRun() {
  if (!runDialog.team?.id || !runDialog.runId || !runDialog.sessionId || !runDialog.stepId) return;
  runDialog.loading = true;
  try {
    const res = await ManagementAPI.resumeWorkflow(runDialog.team.id, {
      run_id: runDialog.runId,
      session_id: runDialog.sessionId,
      step_id: runDialog.stepId,
      confirmed: true,
    });
    const data = res.data.data as any;
    runDialog.result = data?.content || "";
    runDialog.steps = data?.steps || [];
    runDialog.paused = data?.status === "paused";
    runDialog.runId = data?.run_id || runDialog.runId;
    runDialog.stepId = data?.requirements?.[0]?.step_id || "";
  } catch {
    runDialog.result = "恢复失败，可能已过期或状态不匹配。";
  } finally {
    runDialog.loading = false;
  }
}

async function testMcp(row: any) {
  try {
    const res = await ManagementAPI.testMcpServer(row.id);
    ElMessage.success(`MCP 已连接，发现 ${res.data.data?.tool_count || 0} 个工具`);
  } catch {
    ElMessage.error("MCP 连接失败，请检查命令、地址和网络");
  }
}

async function openMcpStats() {
  mcpStatsVisible.value = true;
  await loadMcpStats();
}

async function loadMcpStats() {
  try {
    const res = await ManagementAPI.getMcpStats(mcpStatsDays.value);
    mcpStats.value = res.data.data || null;
  } catch {
    mcpStats.value = null;
  }
}

async function loadOptions() {
  const jobs: Promise<unknown>[] = [
    ManagementAPI.listDepartments().then((res) => {
      options.depts = res.data.data || [];
    }),
  ];
  if (props.mode === "workflow") {
    jobs.push(
      ManagementAPI.listTeams({ page_no: 1, page_size: 100 }).then((res) => {
        options.teams = res.data.data?.items || [];
      })
    );
  }
  if (props.mode === "agent" || props.mode === "team") {
    jobs.push(
      ManagementAPI.listAgents({ page_no: 1, page_size: 100 }).then((res) => {
        options.agents = res.data.data?.items || [];
      })
    );
  }
  if (props.mode === "agent") {
    jobs.push(
      ManagementAPI.listSkills({ page_no: 1, page_size: 100 }).then((res) => {
        options.skills = res.data.data?.items || [];
      })
    );
    jobs.push(
      ManagementAPI.listTools().then((res) => {
        options.tools = res.data.data || [];
      })
    );
    jobs.push(
      ManagementAPI.listMcpServers({ page_no: 1, page_size: 100 }).then((res) => {
        options.mcp = res.data.data?.items || [];
      })
    );
  }
  await Promise.all(jobs);
}

onMounted(async () => {
  if (!canView.value || !canQuery.value) return;
  await Promise.all([loadOptions(), getData()]);
});
</script>

<style lang="scss" scoped>
.ai-header-action {
  margin-left: 8px;
}

.ai-run-result {
  max-height: 300px;
  padding: 12px;
  margin-top: 12px;
  overflow: auto;
  font-family: inherit;
  font-size: 12px;
  line-height: 1.7;
  white-space: pre-wrap;
  background: var(--el-fill-color-lighter);
  border-radius: 6px;
}

.ai-stats-filter {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 12px;
}

.ai-stats-days {
  width: 120px;
}

.ai-tool-option {
  display: flex;
  flex-direction: column;
  gap: 2px;
  width: min(320px, 72vw);
  padding: 2px 0;
  line-height: 1.4;
  white-space: normal;
}

.ai-tool-option__name {
  font-family: var(--fa-font-mono);
  font-size: 12px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.ai-tool-option__desc {
  font-size: 11px;
  color: var(--el-text-color-secondary);
  overflow-wrap: anywhere;
}

.workflow-steps {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}

.workflow-steps__empty {
  display: flex;
  gap: 8px;
  align-items: center;
  width: 100%;
  padding: 16px;
  font-size: 13px;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color-lighter);
  border: 1px dashed var(--el-border-color);
  border-radius: 8px;
}

.workflow-steps__row {
  display: grid;
  grid-template-columns: 24px minmax(0, 0.85fr) minmax(0, 1.4fr) 32px;
  gap: 8px;
  align-items: center;
}

.workflow-steps__row > * {
  min-width: 0;
}

.workflow-steps__index {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  font-size: 12px;
  font-weight: 600;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border-radius: 50%;
}

.workflow-steps__remove {
  justify-self: center;
}

.workflow-steps__team-option {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.workflow-steps__team-code {
  font-family: var(--fa-font-mono);
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.workflow-steps__footer {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.workflow-steps__hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

@media (width <= 768px) {
  .workflow-steps__row {
    grid-template-columns: 24px minmax(0, 1fr) 32px;
  }

  .workflow-steps__message {
    grid-row: 2;
    grid-column: 2 / 4;
  }

  .workflow-steps__remove {
    grid-row: 1;
    grid-column: 3;
  }
}
</style>
