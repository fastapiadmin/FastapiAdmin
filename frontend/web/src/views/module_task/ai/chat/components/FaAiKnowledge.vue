<template>
  <div class="knowledge-entry" :class="{ 'is-embedded': embedded }">
    <ElButton v-if="!embedded" text :icon="Collection" @click="open">知识库</ElButton>

    <FaDrawer v-model="visible" :inline="embedded" title="知识库管理" size="min(620px, 94vw)">
      <ElForm label-position="top" class="knowledge-form" @submit.prevent>
        <ElFormItem label="文档标题">
          <ElInput v-model="form.title" maxlength="200" placeholder="例如：密码重置说明" />
        </ElFormItem>
        <ElFormItem label="文档内容">
          <ElInput
            v-model="form.content"
            type="textarea"
            :rows="4"
            maxlength="50000"
            show-word-limit
            placeholder="粘贴操作手册、故障处理方案或业务说明"
          />
        </ElFormItem>
        <div class="knowledge-form__footer">
          <ElInput v-model="form.source" class="knowledge-source" placeholder="来源，默认 manual" />
          <ElSelect v-model="form.visibility" class="knowledge-visibility">
            <ElOption label="公开" value="public" />
            <ElOption label="仅管理员" value="admin" />
            <ElOption label="指定角色" value="roles" />
          </ElSelect>
          <ElSelect
            v-if="form.visibility === 'roles'"
            v-model="form.roleIds"
            class="knowledge-roles"
            multiple
            collapse-tags
            placeholder="选择角色"
          >
            <ElOption
              v-for="role in roleOptions"
              :key="role.value"
              :label="role.label"
              :value="role.value"
            />
          </ElSelect>
          <input
            ref="fileInput"
            type="file"
            accept=".pdf,.docx,.txt,.md,.markdown"
            class="knowledge-file-input"
            @change="onFileSelected"
          />
          <ElButton v-if="!editing" :loading="uploading" :icon="Upload" @click="fileInput?.click()">
            上传文档
          </ElButton>
          <ElButton type="primary" :loading="submitting" @click="submit">
            {{ editing ? "保存修改" : "写入知识库" }}
          </ElButton>
          <ElButton v-if="editing" @click="cancelEdit">取消</ElButton>
        </div>
      </ElForm>

      <ElDivider class="knowledge-divider">已有文档</ElDivider>
      <ElDivider class="knowledge-divider">知识库问答</ElDivider>
      <div class="knowledge-ask">
        <ElInput
          v-model="askQuery"
          placeholder="基于知识库提问，例如：忘记密码怎么办？"
          @keydown.enter.prevent="ask"
        />
        <ElButton type="primary" :loading="asking" @click="ask">提问</ElButton>
      </div>
      <div v-if="answer" class="knowledge-answer">
        <p>{{ answer }}</p>
        <div v-if="citations.length" class="knowledge-citations">
          <span>引用：</span>
          <ElTag v-for="item in citations" :key="item.title" size="small" effect="plain">
            {{ item.title }}
          </ElTag>
        </div>
        <div class="knowledge-eval">
          <ElInput v-model="evalExpected" size="small" placeholder="参考答案（可选）" />
          <ElButton size="small" :loading="evaluating" @click="evaluate">质量评测</ElButton>
        </div>
        <div v-if="evalResult" class="knowledge-eval__result">
          <ElTag :type="evalResult.passed ? 'success' : 'danger'" size="small">
            {{ evalResult.score ?? "-" }}/10 · {{ evalResult.passed ? "通过" : "未通过" }}
          </ElTag>
          <span>{{ evalResult.reason }}</span>
        </div>
      </div>

      <ElDivider class="knowledge-divider">Agent 评测套件</ElDivider>
      <div class="knowledge-eval knowledge-eval--stack">
        <ElInput
          v-model="suiteTeamCode"
          size="small"
          placeholder="团队编码（留空使用默认 Agent）"
        />
        <ElInput
          v-model="suiteCasesText"
          type="textarea"
          :rows="3"
          size="small"
          placeholder='[{"input":"介绍系统能力","criteria":"回答应准确","expected_tool_calls":[]}]'
        />
        <ElButton size="small" :loading="suiteLoading" @click="runSuite">运行套件</ElButton>
      </div>
      <div v-if="suiteResult" class="knowledge-eval__result">
        <ElTag :type="suiteResult.gate_passed ? 'success' : 'danger'" size="small">
          {{ suiteResult.passed }} / {{ suiteResult.total }} 通过
        </ElTag>
        <span>
          门禁 {{ suiteResult.gate_passed ? "通过" : "未通过" }} · 阈值
          {{ Math.round((suiteResult.min_pass_rate || 0) * 100) }}%
        </span>
      </div>

      <ElDivider class="knowledge-divider">回答反馈评测</ElDivider>
      <div class="knowledge-feedback">
        <div class="knowledge-feedback__head">
          <span>勾选对话中 👎/👍 反馈作为 Agno Eval 用例</span>
          <ElButton text size="small" :loading="feedbackLoading" @click="loadFeedbackOptions">
            刷新反馈
          </ElButton>
        </div>
        <div v-if="!feedbackList.length" class="knowledge-history-empty">
          暂无反馈，请先在对话回答下方点赞或点踩
        </div>
        <div v-else class="knowledge-feedback__list">
          <ElCheckbox
            v-for="item in feedbackList"
            :key="item.id"
            v-model="item.checked"
            class="knowledge-feedback__item"
          >
            <span class="knowledge-feedback__content">
              <ElTag
                size="small"
                effect="plain"
                :type="item.rating === 'up' ? 'success' : 'danger'"
              >
                {{ item.rating === "up" ? "赞" : "踩" }}
              </ElTag>
              <span class="knowledge-feedback__question">{{ item.question }}</span>
            </span>
          </ElCheckbox>
        </div>
        <div class="knowledge-eval">
          <ElInputNumber
            v-model="feedbackMinPassRate"
            size="small"
            :min="0"
            :max="1"
            :step="0.1"
            :precision="2"
          />
          <ElButton
            size="small"
            type="primary"
            :loading="feedbackEvalLoading"
            :disabled="!checkedFeedbackIds.length"
            @click="runFeedbackEval"
          >
            评测选中反馈（{{ checkedFeedbackIds.length }}）
          </ElButton>
        </div>
        <div v-if="feedbackEvalResult" class="knowledge-eval__result">
          <ElTag :type="feedbackEvalResult.gate_passed ? 'success' : 'danger'" size="small">
            {{ feedbackEvalResult.passed }} / {{ feedbackEvalResult.total }} 通过
          </ElTag>
          <span>
            门禁 {{ feedbackEvalResult.gate_passed ? "通过" : "未通过" }} · 阈值
            {{ Math.round((feedbackEvalResult.min_pass_rate || 0) * 100) }}%
          </span>
        </div>
      </div>

      <ElDivider class="knowledge-divider">检索评测</ElDivider>
      <div class="knowledge-eval">
        <ElInput v-model="retrievalQuery" size="small" placeholder="问题" />
        <ElInput v-model="retrievalExpected" size="small" placeholder="期望命中的文档标题" />
        <ElButton size="small" :loading="retrievalLoading" @click="evaluateRetrieval">
          运行
        </ElButton>
      </div>
      <div v-if="retrievalResult" class="knowledge-eval__result">
        <ElTag :type="retrievalResult.hit_rate > 0 ? 'success' : 'danger'" size="small">
          hit@{{ retrievalResult.top_k }} {{ (retrievalResult.hit_rate * 100).toFixed(0) }}%
        </ElTag>
        <span>MRR {{ retrievalResult.mrr.toFixed(2) }}</span>
      </div>
      <div class="knowledge-eval">
        <ElInput v-model="caseSetName" size="small" placeholder="用例集名称" />
        <ElButton size="small" @click="saveCaseSet">保存用例集</ElButton>
      </div>
      <div v-if="caseSets.length" class="knowledge-history">
        <div v-for="set in caseSets" :key="set.id" class="knowledge-history-item">
          <div>
            <strong>{{ set.name }}</strong>
            <span>{{ set.cases?.length || 0 }} 条用例</span>
          </div>
          <div class="knowledge-history-actions">
            <ElButton text size="small" @click="loadCaseSet(set)">载入</ElButton>
            <ElButton text type="danger" size="small" @click="removeCaseSet(set)">删除</ElButton>
          </div>
        </div>
      </div>

      <div v-if="retrievalResult?.items.length" class="knowledge-retrieval-list">
        <div
          v-for="item in retrievalResult.items"
          :key="item.query"
          class="knowledge-retrieval-item"
        >
          <span>{{ item.hit ? "✓" : "✗" }} {{ item.query }}</span>
          <span>{{ item.rank ? `第 ${item.rank} 位` : "未命中" }}</span>
        </div>
      </div>

      <ElDivider class="knowledge-divider">评测历史</ElDivider>
      <div v-if="!evalRecords.length" class="knowledge-history-empty">暂无评测记录</div>
      <div v-else class="knowledge-history">
        <div v-for="record in evalRecords" :key="record.id" class="knowledge-history-item">
          <div>
            <strong>{{ record.name }}</strong>
            <span>
              {{ record.eval_type === "retrieval" ? "检索" : "回答" }} ·
              {{ record.created_time || "" }}
            </span>
          </div>
          <ElButton text type="danger" size="small" @click="removeEvalRecord(record)"
            >删除</ElButton
          >
        </div>
      </div>

      <div v-if="loading" class="knowledge-state">加载中…</div>
      <div v-else-if="error" class="knowledge-state">
        <ElText type="danger" size="small">{{ error }}</ElText>
        <ElButton text type="primary" @click="load">重试</ElButton>
      </div>
      <FaEmptyState
        v-else-if="!docs.length"
        icon="ri:book-open-line"
        title="暂无知识文档"
        compact
      />
      <div v-else class="knowledge-list">
        <div v-for="doc in docs" :key="doc.name" class="knowledge-item">
          <div class="knowledge-item__main">
            <strong>{{ doc.name }}</strong>
            <span>
              {{ doc.source }} · {{ doc.visibility === "admin" ? "仅管理员" : "公开" }} ·
              {{ doc.chunks }} 个分片
            </span>
          </div>
          <div class="knowledge-item__actions">
            <ElButton text type="primary" size="small" @click="startEdit(doc)">编辑</ElButton>
            <ElButton text size="small" @click="reindex(doc)">重新索引</ElButton>
            <ElButton text type="danger" size="small" @click="remove(doc)">删除</ElButton>
          </div>
        </div>
      </div>
    </FaDrawer>
  </div>
</template>

<script setup lang="ts">
import { Collection, Upload } from "@element-plus/icons-vue";
import { ElMessage, ElMessageBox } from "element-plus";
import AiChatAPI, {
  type AiAnswerEval,
  type AiChatFeedback,
  type AiEvalCaseSet,
  type AiEvalRecord,
  type AiKnowledgeDoc,
  type AiRetrievalEval,
} from "@/api/module_task/ai/chat";
import RoleAPI from "@/api/module_system/role";
import FaDrawer from "@/components/modal/fa-drawer/index.vue";

defineOptions({ name: "FaAiKnowledge" });

const props = withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false });

onMounted(() => {
  if (props.embedded) open();
});

const visible = ref(false);
const docs = ref<AiKnowledgeDoc[]>([]);
const loading = ref(false);
const error = ref("");
const submitting = ref(false);
const uploading = ref(false);
const fileInput = ref<HTMLInputElement | null>(null);
const askQuery = ref("");
const asking = ref(false);
const answer = ref("");
const citations = ref<Array<{ title: string; source: string }>>([]);
const evalExpected = ref("");
const evaluating = ref(false);
const evalResult = ref<AiAnswerEval | null>(null);
const retrievalQuery = ref("");
const retrievalExpected = ref("");
const retrievalLoading = ref(false);
const retrievalResult = ref<AiRetrievalEval | null>(null);
const suiteTeamCode = ref("");
const suiteMinPassRate = ref(0.8);
const suiteCasesText = ref("[]");
const suiteLoading = ref(false);
const suiteResult = ref<Record<string, any> | null>(null);
const evalRecords = ref<AiEvalRecord[]>([]);
type FeedbackItem = AiChatFeedback & { checked: boolean };
const feedbackList = ref<FeedbackItem[]>([]);
const feedbackLoading = ref(false);
const feedbackEvalLoading = ref(false);
const feedbackMinPassRate = ref(0.8);
const feedbackEvalResult = ref<Record<string, any> | null>(null);
const checkedFeedbackIds = computed(() =>
  feedbackList.value.filter((item) => item.checked).map((item) => item.id)
);
const caseSetName = ref("");
const caseSets = ref<AiEvalCaseSet[]>([]);
const form = reactive({
  title: "",
  content: "",
  source: "manual",
  visibility: "public",
  roleIds: [] as number[],
});
const roleOptions = ref<Array<{ label: string; value: number }>>([]);
const editName = ref("");
const editing = computed(() => Boolean(editName.value));

async function runSuite() {
  let cases: Array<{ input: string; criteria?: string; expected_tool_calls?: string[] }>;
  try {
    cases = JSON.parse(suiteCasesText.value || "[]");
    if (!Array.isArray(cases) || !cases.length) throw new Error("empty");
  } catch {
    ElMessage.error("评测用例必须是 JSON 数组");
    return;
  }
  suiteLoading.value = true;
  suiteResult.value = null;
  try {
    const res = await AiChatAPI.runEvalSuite({
      name: "Agent 评测",
      team_code: suiteTeamCode.value.trim(),
      min_pass_rate: suiteMinPassRate.value,
      cases,
    });
    suiteResult.value = res.data.data || null;
    ElMessage.success("评测完成");
  } catch {
    ElMessage.error("评测失败，请检查模型和用例");
  } finally {
    suiteLoading.value = false;
  }
}

async function loadFeedbackOptions() {
  feedbackLoading.value = true;
  try {
    const res = await AiChatAPI.listFeedback({ limit: 50 });
    feedbackList.value = (res.data.data || []).map((item: AiChatFeedback) => ({
      ...item,
      checked: item.rating === "down",
    }));
  } catch {
    feedbackList.value = [];
  } finally {
    feedbackLoading.value = false;
  }
}

async function runFeedbackEval() {
  const ids = checkedFeedbackIds.value;
  if (!ids.length) {
    ElMessage.warning("请先勾选要评测的反馈");
    return;
  }
  feedbackEvalLoading.value = true;
  feedbackEvalResult.value = null;
  try {
    const res = await AiChatAPI.runFeedbackEval({
      feedback_ids: ids,
      min_pass_rate: feedbackMinPassRate.value,
    });
    feedbackEvalResult.value = res.data.data || null;
    ElMessage.success("反馈评测完成");
    await loadEvalRecords();
  } catch {
    ElMessage.error("反馈评测失败，请检查模型与反馈内容");
  } finally {
    feedbackEvalLoading.value = false;
  }
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const res = await AiChatAPI.listKnowledge();
    docs.value = res.data.data?.items || [];
  } catch {
    docs.value = [];
    error.value = "知识库加载失败，请检查 pgvector 配置";
  } finally {
    loading.value = false;
  }
}

async function loadRoles() {
  try {
    const res = await RoleAPI.getRoleOptions();
    roleOptions.value = (res.data.data || []).map((item) => ({
      label: item.label,
      value: Number(item.value),
    }));
  } catch {
    roleOptions.value = [];
  }
}

function open() {
  visible.value = true;
  void load();
  void loadRoles();
  void loadEvalRecords();
  void loadCaseSets();
  void loadFeedbackOptions();
}

async function submit() {
  if (!form.title.trim() || !form.content.trim()) {
    ElMessage.warning("请填写标题和内容");
    return;
  }
  submitting.value = true;
  try {
    const payload = {
      title: form.title.trim(),
      content: form.content.trim(),
      source: form.source.trim() || "manual",
      visibility: form.visibility,
      role_ids: form.visibility === "roles" ? form.roleIds : [],
    };
    if (editing.value) {
      await AiChatAPI.updateKnowledge({ ...payload, old_name: editName.value });
      ElMessage.success("知识文档已更新");
    } else {
      await AiChatAPI.ingestKnowledge(payload);
      ElMessage.success("已写入知识库");
    }
    resetForm();
    await load();
  } catch {
    ElMessage.error(
      editing.value ? "更新失败，请检查模型或向量库" : "写入失败，请检查模型或向量库"
    );
  } finally {
    submitting.value = false;
  }
}

function resetForm() {
  form.title = "";
  form.content = "";
  form.source = "manual";
  form.visibility = "public";
  form.roleIds = [];
  editName.value = "";
}

function cancelEdit() {
  resetForm();
}

async function startEdit(doc: AiKnowledgeDoc) {
  try {
    const res = await AiChatAPI.detailKnowledge(doc.name);
    const detail = res.data.data;
    if (!detail) throw new Error("empty");
    editName.value = detail.name;
    form.title = detail.name;
    form.content = detail.content;
    form.source = detail.source || "manual";
    form.visibility = detail.visibility || "public";
    form.roleIds = detail.role_ids || [];
  } catch {
    ElMessage.error("加载文档详情失败");
  }
}

async function reindex(doc: AiKnowledgeDoc) {
  try {
    await ElMessageBox.confirm(`重新解析并向量化「${doc.name}」？`, "重新索引", {
      type: "warning",
    });
    await AiChatAPI.reindexKnowledge(doc.name);
    ElMessage.success("已重新索引");
    await load();
  } catch {
    /* 用户取消或请求失败 */
  }
}

async function onFileSelected(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = "";
  if (!file) return;
  if (file.size > 20 * 1024 * 1024) {
    ElMessage.warning("文件不能超过 20MB");
    return;
  }
  uploading.value = true;
  try {
    await AiChatAPI.uploadKnowledge(
      file,
      form.visibility,
      form.visibility === "roles" ? form.roleIds : []
    );
    ElMessage.success("文档已写入知识库");
    await load();
  } catch {
    ElMessage.error("文档解析或写入失败");
  } finally {
    uploading.value = false;
  }
}

async function ask() {
  if (!askQuery.value.trim()) return;
  asking.value = true;
  answer.value = "";
  citations.value = [];
  try {
    const res = await AiChatAPI.askKnowledge({ query: askQuery.value.trim() });
    answer.value = res.data.data?.answer || "";
    citations.value = res.data.data?.citations || [];
    evalResult.value = null;
  } catch {
    ElMessage.error("知识库问答失败");
  } finally {
    asking.value = false;
  }
}

async function evaluate() {
  if (!answer.value) return;
  evaluating.value = true;
  try {
    const res = await AiChatAPI.evaluateAnswer({
      query: askQuery.value.trim(),
      answer: answer.value,
      expected_answer: evalExpected.value.trim(),
    });
    evalResult.value = res.data.data || null;
    await loadEvalRecords();
  } catch {
    ElMessage.error("回答评测失败");
  } finally {
    evaluating.value = false;
  }
}

async function loadCaseSets() {
  try {
    const res = await AiChatAPI.listEvalCaseSets();
    caseSets.value = res.data.data || [];
  } catch {
    caseSets.value = [];
  }
}

async function saveCaseSet() {
  if (!caseSetName.value.trim()) {
    ElMessage.warning("请填写用例集名称");
    return;
  }
  if (!retrievalQuery.value.trim() || !retrievalExpected.value.trim()) {
    ElMessage.warning("请先填写问题和期望文档标题");
    return;
  }
  try {
    await AiChatAPI.saveEvalCaseSet(caseSetName.value.trim(), [
      {
        query: retrievalQuery.value.trim(),
        expected_title: retrievalExpected.value.trim(),
      },
    ]);
    ElMessage.success("用例集已保存");
    caseSetName.value = "";
    await loadCaseSets();
  } catch {
    ElMessage.error("保存用例集失败");
  }
}

function loadCaseSet(set: AiEvalCaseSet) {
  const first = set.cases?.[0];
  if (!first) return;
  retrievalQuery.value = first.query;
  retrievalExpected.value = first.expected_title;
  ElMessage.success(`已载入：${set.name}`);
}

async function removeCaseSet(set: AiEvalCaseSet) {
  try {
    await AiChatAPI.deleteEvalCaseSet(set.id);
    ElMessage.success("用例集已删除");
    await loadCaseSets();
  } catch {
    ElMessage.error("删除用例集失败");
  }
}

async function loadEvalRecords() {
  try {
    const res = await AiChatAPI.listEvalRecords();
    evalRecords.value = res.data.data || [];
  } catch {
    evalRecords.value = [];
  }
}

async function removeEvalRecord(record: AiEvalRecord) {
  try {
    await AiChatAPI.deleteEvalRecord(record.id);
    ElMessage.success("评测记录已删除");
    await loadEvalRecords();
  } catch {
    ElMessage.error("删除评测记录失败");
  }
}

async function evaluateRetrieval() {
  if (!retrievalQuery.value.trim() || !retrievalExpected.value.trim()) {
    ElMessage.warning("请填写问题和期望文档标题");
    return;
  }
  retrievalLoading.value = true;
  try {
    const res = await AiChatAPI.evaluateRetrieval({
      cases: [
        {
          query: retrievalQuery.value.trim(),
          expected_title: retrievalExpected.value.trim(),
        },
      ],
      top_k: 5,
    });
    retrievalResult.value = res.data.data || null;
    await loadEvalRecords();
  } catch {
    ElMessage.error("检索评测失败");
  } finally {
    retrievalLoading.value = false;
  }
}

async function remove(doc: AiKnowledgeDoc) {
  try {
    await ElMessageBox.confirm(`删除知识文档「${doc.name}」？`, "确认删除", {
      type: "warning",
    });
    await AiChatAPI.deleteKnowledge(doc.name);
    ElMessage.success("已删除");
    await load();
  } catch {
    /* 用户取消或请求失败 */
  }
}
</script>

<style lang="scss" scoped>
.knowledge-entry {
  display: inline-flex;
  align-items: center;

  &.is-embedded {
    display: block;
    width: 100%;
  }
}

.knowledge-form__footer {
  display: flex;
  gap: 10px;
  align-items: center;
}

.knowledge-source {
  flex: 1;
}

.knowledge-visibility {
  width: 110px;
}

.knowledge-roles {
  width: 180px;
}

.knowledge-file-input {
  display: none;
}

.knowledge-divider {
  margin: 18px 0 12px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.knowledge-state {
  display: flex;
  flex-direction: column;
  gap: 10px;
  align-items: center;
  justify-content: center;
  min-height: 140px;
}

.knowledge-ask {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
}

.knowledge-answer {
  padding: 12px;
  margin-bottom: 12px;
  font-size: 13px;
  line-height: 1.75;
  color: var(--el-text-color-regular);
  background: var(--el-fill-color-lighter);
  border-radius: 8px;
}

.knowledge-answer p {
  margin: 0;
  white-space: pre-wrap;
}

.knowledge-eval {
  display: flex;
  gap: 8px;
  margin-top: 10px;
}

.knowledge-feedback__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 4px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.knowledge-feedback__list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 180px;
  overflow-y: auto;
}

.knowledge-feedback__item {
  height: auto;
  min-height: 24px;
  margin-right: 0;
}

.knowledge-feedback__content {
  display: flex;
  gap: 6px;
  align-items: center;
  min-width: 0;
}

.knowledge-feedback__question {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  white-space: nowrap;
}

.knowledge-history-empty {
  padding: 8px 0;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.knowledge-history {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.knowledge-history-item {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  padding: 7px 10px;
  background: var(--el-fill-color-lighter);
  border-radius: 6px;
}

.knowledge-history-actions {
  display: flex;
  flex-shrink: 0;
  gap: 2px;
}

.knowledge-history-item div {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.knowledge-history-item strong {
  font-size: 12px;
  color: var(--el-text-color-primary);
}

.knowledge-history-item span {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.knowledge-retrieval-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: 8px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.knowledge-retrieval-item {
  display: flex;
  justify-content: space-between;
  padding: 4px 8px;
  background: var(--el-fill-color-lighter);
  border-radius: 4px;
}

.knowledge-eval__result {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  margin-top: 8px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

.knowledge-citations {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  margin-top: 10px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.knowledge-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.knowledge-item {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}

.knowledge-item__main {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.knowledge-item__main strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 13px;
  color: var(--el-text-color-primary);
  white-space: nowrap;
}

.knowledge-item__actions {
  display: flex;
  flex-shrink: 0;
  gap: 2px;
  align-items: center;
}

.knowledge-item__main span {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}
</style>
