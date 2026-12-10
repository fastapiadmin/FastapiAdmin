<template>
  <FaTablePage
    v-model:show-search-bar="showSearchBar"
    v-model:columns="columns"
    :loading="loading.agents || loading.teams || loading.skills"
    layout="refresh"
    @refresh="refreshAll"
  >
    <template #subheader>
      <div class="ai-center__head">
        <div>
          <h2>AI 智能体中心</h2>
          <p>配置智能体、协作团队和可复用技能；运行时仍受当前用户权限与工具白名单约束。</p>
        </div>
        <ElTag effect="plain" type="info">Agno Team</ElTag>
      </div>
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
        v-else
        v-hasPerm="['module_task:ai:skill:create']"
        type="primary"
        @click="openSkill()"
      >
        新增技能
      </ElButton>
    </template>

    <ElTabs v-model="activeTab" class="ai-center__tabs">
      <ElTabPane label="智能体" name="agent">
        <ElTable v-loading="loading.agents" :data="agents" stripe>
          <ElTableColumn prop="name" label="名称" min-width="140" />
          <ElTableColumn prop="code" label="编码" min-width="140" />
          <ElTableColumn label="部门" width="120">
            <template #default="{ row }">{{ deptName(row.dept_id) }}</template>
          </ElTableColumn>
          <ElTableColumn prop="description" label="说明" min-width="180" show-overflow-tooltip />
          <ElTableColumn label="工具" min-width="180">
            <template #default="{ row }">
              <ElTag v-for="key in row.tool_keys || []" :key="key" size="small" effect="plain">{{
                key
              }}</ElTag>
              <span v-if="!(row.tool_keys || []).length" class="ai-muted">无</span>
            </template>
          </ElTableColumn>
          <ElTableColumn label="技能" min-width="140">
            <template #default="{ row }">
              <ElTag
                v-for="key in row.skill_codes || []"
                :key="key"
                size="small"
                type="success"
                effect="plain"
              >
                {{ key }}
              </ElTag>
              <span v-if="!(row.skill_codes || []).length" class="ai-muted">无</span>
            </template>
          </ElTableColumn>
          <ElTableColumn label="状态" width="90">
            <template #default="{ row }">
              <ElTag :type="row.status === 0 ? 'success' : 'info'" size="small">
                {{ row.status === 0 ? "启用" : "停用" }}
              </ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn label="操作" width="160" fixed="right">
            <template #default="{ row }">
              <ElButton link type="primary" size="small" @click="openAgent(row)">编辑</ElButton>
              <ElButton link type="danger" size="small" @click="removeAgent(row)">删除</ElButton>
            </template>
          </ElTableColumn>
        </ElTable>
      </ElTabPane>

      <ElTabPane label="智能团队" name="team">
        <ElTable v-loading="loading.teams" :data="teams" stripe>
          <ElTableColumn prop="name" label="名称" min-width="140" />
          <ElTableColumn prop="code" label="编码" min-width="130" />
          <ElTableColumn label="部门" width="120">
            <template #default="{ row }">{{ deptName(row.dept_id) }}</template>
          </ElTableColumn>
          <ElTableColumn prop="mode" label="模式" width="120" />
          <ElTableColumn label="成员" min-width="180">
            <template #default="{ row }">
              <ElTag
                v-for="code in row.member_codes || []"
                :key="code"
                size="small"
                effect="plain"
                >{{ code }}</ElTag
              >
            </template>
          </ElTableColumn>
          <ElTableColumn label="规划/反思" width="120">
            <template #default="{ row }">
              <ElTag v-if="row.enable_planning" size="small" type="warning">规划</ElTag>
              <ElTag v-if="row.enable_reflection" size="small" type="info">反思</ElTag>
              <span v-if="!row.enable_planning && !row.enable_reflection" class="ai-muted"
                >关闭</span
              >
            </template>
          </ElTableColumn>
          <ElTableColumn label="操作" width="230" fixed="right">
            <template #default="{ row }">
              <ElButton
                v-hasPerm="['module_task:ai:team:run']"
                link
                type="success"
                size="small"
                @click="openRun(row)"
              >
                运行
              </ElButton>
              <ElButton link type="primary" size="small" @click="openTeam(row)">编辑</ElButton>
              <ElButton link type="danger" size="small" @click="removeTeam(row)">删除</ElButton>
            </template>
          </ElTableColumn>
        </ElTable>
      </ElTabPane>

      <ElTabPane label="技能" name="skill">
        <ElTable v-loading="loading.skills" :data="skills" stripe>
          <ElTableColumn prop="name" label="名称" min-width="140" />
          <ElTableColumn prop="code" label="编码" min-width="140" />
          <ElTableColumn prop="description" label="说明" min-width="220" show-overflow-tooltip />
          <ElTableColumn label="状态" width="90">
            <template #default="{ row }">
              <ElTag :type="row.status === 0 ? 'success' : 'info'" size="small">
                {{ row.status === 0 ? "启用" : "停用" }}
              </ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn label="操作" width="160" fixed="right">
            <template #default="{ row }">
              <ElButton link type="primary" size="small" @click="openSkill(row)">编辑</ElButton>
              <ElButton link type="danger" size="small" @click="removeSkill(row)">删除</ElButton>
            </template>
          </ElTableColumn>
        </ElTable>
      </ElTabPane>
    </ElTabs>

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
          <ElFormItem label="成员智能体" required>
            <ElSelect v-model="teamForm.member_codes" multiple class="ai-full">
              <ElOption
                v-for="agent in agents"
                :key="agent.code"
                :label="`${agent.name} (${agent.code})`"
                :value="agent.code"
              />
            </ElSelect>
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

        <template v-else>
          <ElFormItem label="名称" required><ElInput v-model="skillForm.name" /></ElFormItem>
          <ElFormItem label="编码" required>
            <ElInput v-model="skillForm.code" :disabled="dialog.editingId !== null" />
          </ElFormItem>
          <ElFormItem label="说明"><ElInput v-model="skillForm.description" /></ElFormItem>
          <ElFormItem label="技能提示词" required>
            <ElInput v-model="skillForm.instructions" type="textarea" :rows="6" />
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
  </FaTablePage>
</template>

<script setup lang="ts">
import { ElMessage, ElMessageBox } from "element-plus";
import DeptAPI, { type DeptTable } from "@/api/module_system/dept";
import ManagementAPI, {
  type AiAgent,
  type AiSkill,
  type AiTeam,
  type AiToolOption,
} from "@/api/module_task/ai/management";

defineOptions({ name: "AiAgentCenter" });

const activeTab = ref("agent");
const loading = reactive({ agents: false, teams: false, skills: false });
const submitting = ref(false);
const agents = ref<AiAgent[]>([]);
const teams = ref<AiTeam[]>([]);
const skills = ref<AiSkill[]>([]);
const tools = ref<AiToolOption[]>([]);
const showSearchBar = ref(false);
const columns = ref<any[]>([]);
const deptOptions = ref<Array<{ label: string; value: number }>>([]);

const dialog = reactive<{
  visible: boolean;
  type: "agent" | "team" | "skill";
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
  status: 0,
});
const skillForm = reactive<AiSkill>({
  name: "",
  code: "",
  description: "",
  instructions: "",
  status: 0,
});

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
    const res = await DeptAPI.listDept({});
    const rows = res.data.data || [];
    const flat: Array<{ label: string; value: number }> = [];
    const walk = (nodes: DeptTable[], prefix = "") => {
      for (const node of nodes) {
        const label = prefix ? `${prefix} / ${node.name}` : String(node.name || "");
        if (node.id) flat.push({ label, value: node.id });
        if (node.children?.length) walk(node.children, label);
      }
    };
    walk(rows);
    deptOptions.value = flat;
  } catch {
    deptOptions.value = [];
  }
}

function deptName(id?: number | null) {
  if (!id) return "全局";
  return deptOptions.value.find((item) => item.value === id)?.label || `#${id}`;
}

async function refreshAll() {
  await Promise.all([loadAgents(), loadTeams(), loadSkills()]);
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
      if (!teamForm.member_codes.length) return ElMessage.warning("至少选择一个成员智能体");
      if (dialog.editingId) await ManagementAPI.updateTeam(dialog.editingId, teamForm);
      else await ManagementAPI.createTeam(teamForm);
      await loadTeams();
    } else {
      if (dialog.editingId) await ManagementAPI.updateSkill(dialog.editingId, skillForm);
      else await ManagementAPI.createSkill(skillForm);
      await loadSkills();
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
  await Promise.all([loadAgents(), loadTeams(), loadSkills(), loadTools(), loadDepts()]);
});
</script>

<style lang="scss" scoped>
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
