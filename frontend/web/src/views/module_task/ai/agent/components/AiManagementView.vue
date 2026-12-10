<template>
  <FaTablePage
    v-model:show-search-bar="showSearchBar"
    v-model:columns="columnChecks"
    :loading="loading.agents || loading.teams || loading.skills"
    layout="refresh"
    @refresh="refreshAll"
  >
    <template #subheader>
      <div class="ai-center__head">
        <div>
          <h2>{{ centerTitle }}</h2>
          <p>{{ centerHint }}</p>
        </div>
        <ElTag effect="plain" type="info">Agno Team</ElTag>
      </div>
    </template>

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
        :default-expanded="false"
        @search="() => {}"
        @reset="searchForm.keyword = ''"
      />
    </template>

    <template #header-left>
      <ElButton
        v-if="activeTab === 'agent'"
        v-hasPerm="['module_task:ai:agent:create']"
        type="primary"
        @click="openAgent()"
      >
        新增智能体
      </ElButton>
      <ElButton
        v-else-if="activeTab === 'team'"
        v-hasPerm="['module_task:ai:team:create']"
        type="primary"
        @click="openTeam()"
      >
        新增团队
      </ElButton>
      <ElButton
        v-else-if="activeTab === 'skill'"
        v-hasPerm="['module_task:ai:skill:create']"
        type="primary"
        @click="openSkill()"
      >
        新增技能
      </ElButton>
      <ElButton v-else v-hasPerm="['module_task:ai:mcp:create']" type="primary" @click="openMcp()">
        新增 MCP 服务
      </ElButton>
    </template>

    <div class="ai-center__body">
      <template v-if="activeTab === 'agent'">
        <FaTable v-loading="loading.agents" :data="filteredAgents" :columns="agentColumns">
          <template #agent-dept="{ row }">{{ deptName(row.dept_id) }}</template>
          <template #agent-tools="{ row }">
            <ElTag v-for="key in row.tool_keys || []" :key="key" size="small" effect="plain">{{
              key
            }}</ElTag>
            <span v-if="!(row.tool_keys || []).length" class="ai-muted">无</span>
          </template>
          <template #agent-skills="{ row }">
            <ElTag
              v-for="key in row.skill_codes || []"
              :key="key"
              size="small"
              type="success"
              effect="plain"
              >{{ key }}</ElTag
            >
            <span v-if="!(row.skill_codes || []).length" class="ai-muted">无</span>
          </template>
          <template #agent-actions="{ row }">
            <ElButton link type="primary" size="small" @click="openAgent(row)">编辑</ElButton>
            <ElButton link type="danger" size="small" @click="removeAgent(row)">删除</ElButton>
          </template>
        </FaTable>
      </template>

      <template v-else-if="activeTab === 'team'">
        <FaTable v-loading="loading.teams" :data="filteredTeams" :columns="teamColumns">
          <template #team-dept="{ row }">{{ deptName(row.dept_id) }}</template>
          <template #team-members="{ row }">
            <ElTag v-for="code in row.member_codes || []" :key="code" size="small" effect="plain">{{
              code
            }}</ElTag>
            <ElTag
              v-if="!(row.member_codes || []).length && row.dept_id"
              size="small"
              type="info"
              effect="plain"
              >部门及子部门自动</ElTag
            >
          </template>
          <template #team-plan="{ row }">
            <ElTag v-if="row.enable_planning" size="small" type="warning">规划</ElTag>
            <ElTag v-if="row.enable_reflection" size="small" type="info">反思</ElTag>
            <span v-if="!row.enable_planning && !row.enable_reflection" class="ai-muted">关闭</span>
          </template>
          <template #team-actions="{ row }">
            <ElButton
              v-hasPerm="['module_task:ai:team:run']"
              link
              type="success"
              size="small"
              @click="openRun(row)"
              >运行</ElButton
            >
            <ElButton link type="primary" size="small" @click="openTeam(row)">编辑</ElButton>
            <ElButton link type="danger" size="small" @click="removeTeam(row)">删除</ElButton>
          </template>
        </FaTable>
      </template>

      <template v-else-if="activeTab === 'skill'">
        <FaTable v-loading="loading.skills" :data="filteredSkills" :columns="skillColumns">
          <template #skill-actions="{ row }">
            <ElButton link type="primary" size="small" @click="openSkill(row)">编辑</ElButton>
            <ElButton link type="danger" size="small" @click="removeSkill(row)">删除</ElButton>
          </template>
        </FaTable>
      </template>

      <template v-else>
        <div class="ai-toolbar">
          <ElButton v-hasPerm="['module_task:ai:mcp:query']" @click="openMcpStats"
            >调用统计</ElButton
          >
        </div>
        <FaTable v-loading="loading.mcp" :data="filteredMcpServers" :columns="mcpColumns">
          <template #mcp-endpoint="{ row }">{{ row.url || row.command || "—" }}</template>
          <template #mcp-tools="{ row }">
            <ElTag
              v-for="tool in row.allowed_tools || []"
              :key="tool"
              size="small"
              effect="plain"
              >{{ tool }}</ElTag
            >
            <span v-if="!(row.allowed_tools || []).length" class="ai-muted">全部</span>
          </template>
          <template #mcp-actions="{ row }">
            <ElButton
              v-hasPerm="['module_task:ai:mcp:query']"
              link
              type="success"
              size="small"
              @click="testMcp(row)"
              >测试</ElButton
            >
            <ElButton link type="primary" size="small" @click="openMcp(row)">编辑</ElButton>
            <ElButton link type="danger" size="small" @click="removeMcp(row)">删除</ElButton>
          </template>
        </FaTable>
      </template>
    </div>

    <ElDialog
      v-model="dialog.visible"
      :title="dialog.title"
      width="min(760px, 94vw)"
      destroy-on-close
    >
      <ElForm label-position="top">
        <template v-if="dialog.type === 'agent'">
          <ElFormItem label="名称" required><ElInput v-model="agentForm.name" /></ElFormItem>
          <ElFormItem label="编码" required>
            <ElInput
              v-model="agentForm.code"
              placeholder="小写字母开头，如 ops_helper"
              :disabled="dialog.editingId !== null"
            />
          </ElFormItem>
          <ElFormItem label="所属部门">
            <ElSelect
              v-model="agentForm.dept_id"
              clearable
              class="ai-full"
              placeholder="全局，不限制部门"
            >
              <ElOption
                v-for="dept in deptOptions"
                :key="dept.value"
                :label="dept.label"
                :value="dept.value"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="说明"><ElInput v-model="agentForm.description" /></ElFormItem>
          <ElFormItem label="角色指令">
            <ElInput
              v-model="agentForm.instructions"
              type="textarea"
              :rows="4"
              placeholder="定义该智能体的职责、边界和输出要求"
            />
          </ElFormItem>
          <ElFormItem label="技能">
            <ElSelect
              v-model="agentForm.skill_codes"
              multiple
              class="ai-full"
              placeholder="选择可复用技能"
            >
              <ElOption
                v-for="skill in skills"
                :key="skill.code"
                :label="`${skill.name} (${skill.code})`"
                :value="skill.code"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="MCP 服务">
            <ElSelect
              v-model="agentForm.mcp_server_codes"
              multiple
              class="ai-full"
              placeholder="不选则不加载 MCP 工具"
            >
              <ElOption
                v-for="server in mcpServers"
                :key="server.code"
                :label="`${server.name} (${server.code})`"
                :value="server.code"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="只读工具">
            <ElSelect
              v-model="agentForm.tool_keys"
              multiple
              class="ai-full"
              placeholder="不选则不具备工具"
            >
              <ElOption
                v-for="tool in tools"
                :key="tool.name"
                :label="`${tool.name} · ${tool.description}`"
                :value="tool.name"
              />
            </ElSelect>
          </ElFormItem>
        </template>

        <template v-else-if="dialog.type === 'team'">
          <ElFormItem label="名称" required><ElInput v-model="teamForm.name" /></ElFormItem>
          <ElFormItem label="编码" required>
            <ElInput
              v-model="teamForm.code"
              placeholder="如 ops_team"
              :disabled="dialog.editingId !== null"
            />
          </ElFormItem>
          <ElFormItem label="所属部门">
            <ElSelect
              v-model="teamForm.dept_id"
              clearable
              class="ai-full"
              placeholder="全局，不限制部门"
            >
              <ElOption
                v-for="dept in deptOptions"
                :key="dept.value"
                :label="dept.label"
                :value="dept.value"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="说明"><ElInput v-model="teamForm.description" /></ElFormItem>
          <ElFormItem label="成员智能体">
            <ElSelect
              v-model="teamForm.member_codes"
              multiple
              class="ai-full"
              placeholder="留空则自动使用所设部门及子部门的启用智能体"
            >
              <ElOption
                v-for="agent in agents"
                :key="agent.code"
                :label="`${agent.name} (${agent.code})`"
                :value="agent.code"
              />
            </ElSelect>
            <span class="ai-field-hint"
              >显式成员优先；留空且选择部门时，自动使用该部门及子部门的启用智能体。</span
            >
          </ElFormItem>
          <ElFormItem label="协作模式">
            <ElSelect v-model="teamForm.mode" class="ai-full">
              <ElOption label="主管协调 coordinate" value="coordinate" />
              <ElOption label="路由 route" value="route" />
              <ElOption label="广播 broadcast" value="broadcast" />
              <ElOption label="任务规划 tasks" value="tasks" />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="团队指令">
            <ElInput v-model="teamForm.instructions" type="textarea" :rows="3" />
          </ElFormItem>
          <div class="ai-switches">
            <ElFormItem label="任务规划">
              <ElSwitch v-model="teamForm.enable_planning" />
            </ElFormItem>
            <ElFormItem label="回答反思">
              <ElSwitch v-model="teamForm.enable_reflection" />
            </ElFormItem>
            <ElFormItem label="最大迭代">
              <ElInputNumber v-model="teamForm.max_iterations" :min="1" :max="30" />
            </ElFormItem>
          </div>
        </template>

        <template v-else-if="dialog.type === 'skill'">
          <ElFormItem label="名称" required><ElInput v-model="skillForm.name" /></ElFormItem>
          <ElFormItem label="编码" required>
            <ElInput v-model="skillForm.code" :disabled="dialog.editingId !== null" />
          </ElFormItem>
          <ElFormItem label="说明"><ElInput v-model="skillForm.description" /></ElFormItem>
          <ElFormItem label="技能提示词" required>
            <ElInput v-model="skillForm.instructions" type="textarea" :rows="6" />
          </ElFormItem>
        </template>

        <template v-else>
          <ElFormItem label="名称" required><ElInput v-model="mcpForm.name" /></ElFormItem>
          <ElFormItem label="编码" required>
            <ElInput
              v-model="mcpForm.code"
              :disabled="dialog.editingId !== null"
              placeholder="如 docs_mcp"
            />
          </ElFormItem>
          <ElFormItem label="传输方式">
            <ElSelect v-model="mcpForm.transport" class="ai-full">
              <ElOption label="Streamable HTTP" value="streamable-http" />
              <ElOption label="SSE" value="sse" />
              <ElOption label="stdio" value="stdio" />
            </ElSelect>
          </ElFormItem>
          <ElFormItem v-if="mcpForm.transport === 'stdio'" label="启动命令" required>
            <ElInput
              v-model="mcpForm.command"
              placeholder="如 npx -y @modelcontextprotocol/server-filesystem /data"
            />
          </ElFormItem>
          <ElFormItem v-else label="服务地址" required>
            <ElInput v-model="mcpForm.url" placeholder="https://example.com/mcp" />
          </ElFormItem>
          <ElFormItem label="工具白名单">
            <ElInput
              v-model="mcpAllowedText"
              placeholder="逗号分隔；留空表示服务端全部工具（仍建议配置）"
            />
          </ElFormItem>
          <ElFormItem label="工具权限映射">
            <div class="ai-policy-list">
              <div v-for="(item, index) in mcpPermissionRows" :key="index" class="ai-policy-row">
                <ElInput v-model="item.tool" size="small" placeholder="工具名，如 echo" />
                <ElInput
                  v-model="item.permission"
                  size="small"
                  placeholder="权限，如 module_task:ai:mcp:query"
                />
                <ElButton
                  text
                  type="danger"
                  size="small"
                  @click="mcpPermissionRows.splice(index, 1)"
                >
                  删除
                </ElButton>
              </div>
              <ElButton
                text
                type="primary"
                size="small"
                @click="mcpPermissionRows.push({ tool: '', permission: '' })"
              >
                添加工具权限
              </ElButton>
            </div>
          </ElFormItem>
          <ElFormItem label="连接超时（秒）">
            <ElInputNumber v-model="mcpForm.timeout_seconds" :min="1" :max="120" />
          </ElFormItem>
        </template>
      </ElForm>
      <template #footer>
        <ElButton @click="dialog.visible = false">取消</ElButton>
        <ElButton type="primary" :loading="submitting" @click="submit">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="runDialog.visible"
      :title="`运行：${runDialog.team?.name || ''}`"
      width="min(720px, 94vw)"
    >
      <ElInput
        v-model="runDialog.message"
        type="textarea"
        :rows="3"
        placeholder="输入给智能团队的任务"
      />
      <pre v-if="runDialog.result" class="ai-run-result">{{ runDialog.result }}</pre>
      <template #footer>
        <ElButton @click="runDialog.visible = false">关闭</ElButton>
        <ElButton type="primary" :loading="runDialog.loading" @click="runTeam">运行</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="mcpStatsVisible" title="MCP 调用统计" width="min(720px, 94vw)">
      <div class="ai-toolbar">
        <span class="ai-muted">统计周期</span>
        <ElSelect v-model="mcpStatsDays" class="ai-stats-days" @change="loadMcpStats">
          <ElOption label="近 7 天" :value="7" />
          <ElOption label="近 30 天" :value="30" />
        </ElSelect>
      </div>
      <ElTable v-loading="mcpStatsLoading" :data="mcpStats?.items || []" stripe>
        <ElTableColumn prop="server_name" label="MCP 服务" min-width="140" show-overflow-tooltip />
        <ElTableColumn prop="tool" label="工具" min-width="160" show-overflow-tooltip />
        <ElTableColumn prop="calls" label="调用" width="80" />
        <ElTableColumn prop="success" label="成功" width="80" />
        <ElTableColumn prop="errors" label="失败" width="80" />
        <ElTableColumn label="平均耗时" width="110">
          <template #default="{ row }">{{ row.avg_ms }}ms</template>
        </ElTableColumn>
      </ElTable>
      <ElDivider class="knowledge-divider">按天趋势</ElDivider>
      <ElTable :data="mcpStats?.daily || []" size="small" stripe>
        <ElTableColumn prop="date" label="日期" min-width="140" />
        <ElTableColumn prop="calls" label="调用" width="90" />
        <ElTableColumn prop="errors" label="失败" width="90" />
      </ElTable>
      <FaEmptyState
        v-if="!mcpStatsLoading && !(mcpStats?.items || []).length"
        icon="ri:bar-chart-line"
        title="暂无 MCP 调用"
        compact
      />
    </ElDialog>
  </FaTablePage>
</template>

<script setup lang="ts">
import { ElMessage, ElMessageBox } from "element-plus";
import type { ColumnOption } from "@/types/component";
import ManagementAPI, {
  type AiAgent,
  type AiMcpServer,
  type AiMcpStats,
  type AiSkill,
  type AiTeam,
  type AiToolOption,
} from "@/api/module_task/ai/management";

const props = defineProps<{ mode: "agent" | "team" | "skill" | "mcp" }>();

const centerTitle = computed(
  () =>
    ({
      agent: "智能体",
      team: "智能团队",
      skill: "技能",
      mcp: "MCP 服务",
    })[props.mode]
);
const centerHint = computed(
  () =>
    ({
      agent: "配置可复用的 AI 智能体、技能、工具和 MCP 服务。",
      team: "配置多智能体协作团队、任务规划和回答反思。",
      skill: "配置可被智能体渐进式加载的 Agno Skills。",
      mcp: "登记外部 MCP Server、工具白名单与工具级权限。",
    })[props.mode]
);

const activeTab = ref(props.mode);
const loading = reactive({ agents: false, teams: false, skills: false, mcp: false });
const submitting = ref(false);
const agents = ref<AiAgent[]>([]);
const teams = ref<AiTeam[]>([]);
const skills = ref<AiSkill[]>([]);
const mcpServers = ref<AiMcpServer[]>([]);
const tools = ref<AiToolOption[]>([]);
const showSearchBar = ref(false);
const deptOptions = ref<Array<{ label: string; value: number }>>([]);

const dialog = reactive<{
  visible: boolean;
  type: "agent" | "team" | "skill" | "mcp";
  title: string;
  editingId: number | null;
}>({
  visible: false,
  type: "agent",
  title: "",
  editingId: null,
});

const agentForm = reactive<AiAgent>({
  name: "",
  code: "",
  description: "",
  instructions: "",
  tool_keys: [],
  skill_codes: [],
  mcp_server_codes: [],
  dept_id: null,
  status: 0,
});
const teamForm = reactive<AiTeam>({
  name: "",
  code: "",
  description: "",
  mode: "coordinate",
  member_codes: [],
  instructions: "",
  max_iterations: 10,
  enable_planning: false,
  enable_reflection: false,
  max_reflections: 2,
  dept_id: null,
  status: 0,
});
const skillForm = reactive<AiSkill>({
  name: "",
  code: "",
  description: "",
  instructions: "",
  status: 0,
});
const mcpForm = reactive<AiMcpServer>({
  name: "",
  code: "",
  description: "",
  transport: "streamable-http",
  command: "",
  url: "",
  allowed_tools: [],
  tool_permissions: {},
  timeout_seconds: 10,
  status: 0,
});
const mcpAllowedText = ref("");
const mcpPermissionRows = ref<Array<{ tool: string; permission: string }>>([]);
const mcpStatsVisible = ref(false);
const mcpStatsLoading = ref(false);
const mcpStats = ref<AiMcpStats | null>(null);
const mcpStatsDays = ref(7);

const runDialog = reactive<{
  visible: boolean;
  team: AiTeam | null;
  message: string;
  result: string;
  loading: boolean;
}>({
  visible: false,
  team: null,
  message: "",
  result: "",
  loading: false,
});

const searchForm = reactive({ keyword: "" });
const searchItems = [
  {
    label: "关键词",
    key: "keyword",
    type: "input",
    placeholder: "名称 / 编码",
    clearable: true,
    span: 8,
  },
];
const columnChecks = ref<any[]>([]);

const filteredAgents = computed(() => filterRows(agents.value));
const filteredTeams = computed(() => filterRows(teams.value));
const filteredSkills = computed(() => filterRows(skills.value));
const filteredMcpServers = computed(() => filterRows(mcpServers.value));

function filterRows<T extends { name?: string; code?: string }>(rows: T[]) {
  const keyword = searchForm.keyword.trim().toLowerCase();
  if (!keyword) return rows;
  return rows.filter((row) =>
    `${row.name || ""} ${row.code || ""}`.toLowerCase().includes(keyword)
  );
}

const agentColumns: ColumnOption[] = [
  { prop: "name", label: "名称", minWidth: 140 },
  { prop: "code", label: "编码", minWidth: 140 },
  { label: "部门", width: 140, useSlot: true, slotName: "agent-dept" },
  { prop: "description", label: "说明", minWidth: 180, showOverflowTooltip: true },
  { label: "工具", minWidth: 180, useSlot: true, slotName: "agent-tools" },
  { label: "技能", minWidth: 140, useSlot: true, slotName: "agent-skills" },
  {
    prop: "status",
    label: "状态",
    width: 90,
    status: { 0: { type: "success", text: "启用" }, 1: { type: "info", text: "停用" } },
  },
  { label: "操作", width: 160, fixed: "right", useSlot: true, slotName: "agent-actions" },
];
const teamColumns: ColumnOption[] = [
  { prop: "name", label: "名称", minWidth: 140 },
  { prop: "code", label: "编码", minWidth: 130 },
  { label: "部门", width: 140, useSlot: true, slotName: "team-dept" },
  { prop: "mode", label: "模式", width: 120 },
  { label: "成员", minWidth: 200, useSlot: true, slotName: "team-members" },
  { label: "规划/反思", width: 130, useSlot: true, slotName: "team-plan" },
  { label: "操作", width: 230, fixed: "right", useSlot: true, slotName: "team-actions" },
];
const skillColumns: ColumnOption[] = [
  { prop: "name", label: "名称", minWidth: 140 },
  { prop: "code", label: "编码", minWidth: 140 },
  { prop: "description", label: "说明", minWidth: 240, showOverflowTooltip: true },
  {
    prop: "status",
    label: "状态",
    width: 90,
    status: { 0: { type: "success", text: "启用" }, 1: { type: "info", text: "停用" } },
  },
  { label: "操作", width: 160, fixed: "right", useSlot: true, slotName: "skill-actions" },
];
const mcpColumns: ColumnOption[] = [
  { prop: "name", label: "名称", minWidth: 140 },
  { prop: "code", label: "编码", minWidth: 130 },
  { prop: "transport", label: "传输", width: 130 },
  { label: "地址/命令", minWidth: 220, useSlot: true, slotName: "mcp-endpoint" },
  { label: "工具白名单", minWidth: 180, useSlot: true, slotName: "mcp-tools" },
  { label: "操作", width: 230, fixed: "right", useSlot: true, slotName: "mcp-actions" },
];

async function loadAgents() {
  loading.agents = true;
  try {
    const res = await ManagementAPI.listAgents({ page_no: 1, page_size: 100 });
    agents.value = res.data.data?.items || [];
  } finally {
    loading.agents = false;
  }
}

async function loadTeams() {
  loading.teams = true;
  try {
    const res = await ManagementAPI.listTeams({ page_no: 1, page_size: 100 });
    teams.value = res.data.data?.items || [];
  } finally {
    loading.teams = false;
  }
}

async function loadSkills() {
  loading.skills = true;
  try {
    const res = await ManagementAPI.listSkills({ page_no: 1, page_size: 100 });
    skills.value = res.data.data?.items || [];
  } finally {
    loading.skills = false;
  }
}

async function loadDepts() {
  try {
    const res = await ManagementAPI.listDepartments();
    deptOptions.value = res.data.data || [];
  } catch {
    deptOptions.value = [];
  }
}

function deptName(id?: number | null) {
  if (!id) return "全局";
  return deptOptions.value.find((item) => item.value === id)?.label || `#${id}`;
}

async function refreshAll() {
  await Promise.all([loadAgents(), loadTeams(), loadSkills(), loadMcpServers()]);
}

async function loadMcpServers() {
  loading.mcp = true;
  try {
    const res = await ManagementAPI.listMcpServers({ page_no: 1, page_size: 100 });
    mcpServers.value = res.data.data?.items || [];
  } catch {
    mcpServers.value = [];
  } finally {
    loading.mcp = false;
  }
}

async function loadTools() {
  try {
    const res = await ManagementAPI.listTools();
    tools.value = res.data.data || [];
  } catch {
    tools.value = [];
  }
}

function resetAgent() {
  Object.assign(agentForm, {
    name: "",
    code: "",
    description: "",
    instructions: "",
    tool_keys: [],
    skill_codes: [],
    status: 0,
  });
}

function openMcp(row?: any) {
  Object.assign(mcpForm, {
    name: "",
    code: "",
    description: "",
    transport: "streamable-http",
    command: "",
    url: "",
    allowed_tools: [],
    tool_permissions: {},
    timeout_seconds: 10,
    status: 0,
  });
  mcpAllowedText.value = "";
  mcpPermissionRows.value = [];
  dialog.type = "mcp";
  dialog.editingId = row?.id ?? null;
  dialog.title = row ? "编辑 MCP 服务" : "新增 MCP 服务";
  if (row) {
    Object.assign(mcpForm, row);
    mcpAllowedText.value = (row.allowed_tools || []).join(", ");
    mcpPermissionRows.value = Object.entries(row.tool_permissions || {}).map(
      ([tool, permission]) => ({
        tool,
        permission: String(permission),
      })
    );
  }
  dialog.visible = true;
}

function openAgent(row?: any) {
  resetAgent();
  dialog.type = "agent";
  dialog.editingId = row?.id ?? null;
  dialog.title = row ? "编辑智能体" : "新增智能体";
  if (row) Object.assign(agentForm, row);
  dialog.visible = true;
}

function openTeam(row?: any) {
  Object.assign(teamForm, {
    name: "",
    code: "",
    description: "",
    mode: "coordinate",
    member_codes: [],
    instructions: "",
    max_iterations: 10,
    enable_planning: false,
    enable_reflection: false,
    max_reflections: 2,
    dept_id: null,
    status: 0,
  });
  dialog.type = "team";
  dialog.editingId = row?.id ?? null;
  dialog.title = row ? "编辑智能团队" : "新增智能团队";
  if (row) Object.assign(teamForm, row);
  dialog.visible = true;
}

function openSkill(row?: any) {
  Object.assign(skillForm, { name: "", code: "", description: "", instructions: "", status: 0 });
  dialog.type = "skill";
  dialog.editingId = row?.id ?? null;
  dialog.title = row ? "编辑技能" : "新增技能";
  if (row) Object.assign(skillForm, row);
  dialog.visible = true;
}

async function submit() {
  submitting.value = true;
  try {
    if (dialog.type === "agent") {
      if (dialog.editingId) await ManagementAPI.updateAgent(dialog.editingId, agentForm);
      else await ManagementAPI.createAgent(agentForm);
      await loadAgents();
    } else if (dialog.type === "team") {
      if (!teamForm.member_codes.length && !teamForm.dept_id) {
        return ElMessage.warning("请选择成员智能体，或指定所属部门使用自动成员");
      }
      if (dialog.editingId) await ManagementAPI.updateTeam(dialog.editingId, teamForm);
      else await ManagementAPI.createTeam(teamForm);
      await loadTeams();
    } else if (dialog.type === "skill") {
      if (dialog.editingId) await ManagementAPI.updateSkill(dialog.editingId, skillForm);
      else await ManagementAPI.createSkill(skillForm);
      await loadSkills();
    } else {
      mcpForm.allowed_tools = mcpAllowedText.value
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean);
      mcpForm.tool_permissions = Object.fromEntries(
        mcpPermissionRows.value
          .filter((item) => item.tool.trim())
          .map((item) => [item.tool.trim(), item.permission.trim()])
          .filter(([, permission]) => Boolean(permission))
      );
      if (dialog.editingId) await ManagementAPI.updateMcpServer(dialog.editingId, mcpForm);
      else await ManagementAPI.createMcpServer(mcpForm);
      await loadMcpServers();
    }
    ElMessage.success("保存成功");
    dialog.visible = false;
  } catch {
    ElMessage.error("保存失败，请检查编码是否重复或字段是否合法");
  } finally {
    submitting.value = false;
  }
}

async function removeAgent(row: any) {
  try {
    await ElMessageBox.confirm(`删除智能体「${row.name}」？`, "确认删除", { type: "warning" });
    await ManagementAPI.deleteAgent([row.id!]);
    ElMessage.success("已删除");
    await loadAgents();
  } catch {
    /* cancelled */
  }
}

async function removeTeam(row: any) {
  try {
    await ElMessageBox.confirm(`删除团队「${row.name}」？`, "确认删除", { type: "warning" });
    await ManagementAPI.deleteTeam([row.id!]);
    ElMessage.success("已删除");
    await loadTeams();
  } catch {
    /* cancelled */
  }
}

async function removeMcp(row: any) {
  try {
    await ElMessageBox.confirm(`删除 MCP 服务「${row.name}」？`, "确认删除", { type: "warning" });
    await ManagementAPI.deleteMcpServer([row.id!]);
    ElMessage.success("已删除");
    await loadMcpServers();
  } catch {
    /* cancelled */
  }
}

async function loadMcpStats() {
  mcpStatsLoading.value = true;
  try {
    const res = await ManagementAPI.getMcpStats(mcpStatsDays.value);
    mcpStats.value = res.data.data || null;
  } catch {
    mcpStats.value = null;
  } finally {
    mcpStatsLoading.value = false;
  }
}

function openMcpStats() {
  mcpStatsVisible.value = true;
  void loadMcpStats();
}

async function testMcp(row: any) {
  try {
    const res = await ManagementAPI.testMcpServer(row.id!);
    const data = res.data.data;
    ElMessage.success(`MCP 已连接，发现 ${data?.tool_count || 0} 个工具`);
  } catch {
    ElMessage.error("MCP 连接失败，请检查命令、地址和网络");
  }
}

async function removeSkill(row: any) {
  try {
    await ElMessageBox.confirm(`删除技能「${row.name}」？`, "确认删除", { type: "warning" });
    await ManagementAPI.deleteSkill([row.id!]);
    ElMessage.success("已删除");
    await loadSkills();
  } catch {
    /* cancelled */
  }
}

function openRun(row: any) {
  runDialog.team = row;
  runDialog.message = "";
  runDialog.result = "";
  runDialog.visible = true;
}

async function runTeam() {
  if (!runDialog.team?.id || !runDialog.message.trim()) return;
  runDialog.loading = true;
  try {
    const res = await ManagementAPI.runTeam(runDialog.team.id, {
      message: runDialog.message.trim(),
    });
    runDialog.result = res.data.data?.content || "";
  } catch {
    runDialog.result = "运行失败，请检查团队配置、模型或工具权限。";
  } finally {
    runDialog.loading = false;
  }
}

onMounted(async () => {
  await Promise.all([
    loadAgents(),
    loadTeams(),
    loadSkills(),
    loadMcpServers(),
    loadTools(),
    loadDepts(),
  ]);
});
</script>

<style lang="scss" scoped>
.ai-center__body {
  min-height: 200px;
}

.ai-center__head {
  display: flex;
  gap: 16px;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 12px;
}

.ai-center__head h2 {
  margin: 0;
  font-size: 18px;
  color: var(--el-text-color-primary);
}

.ai-center__head p {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.ai-stats-days {
  width: 120px;
}

.ai-toolbar {
  display: flex;
  gap: 8px;
  margin-bottom: 10px;
}

.ai-policy-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 100%;
}

.ai-policy-row {
  display: flex;
  gap: 6px;
  align-items: center;
}

.ai-field-hint {
  font-size: 11px;
  line-height: 1.5;
  color: var(--el-text-color-secondary);
}

.ai-muted {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.ai-full {
  width: 100%;
}

.ai-switches {
  display: flex;
  gap: 24px;
  align-items: center;
}

.ai-run-result {
  max-height: 320px;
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
</style>
