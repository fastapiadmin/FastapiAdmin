<template>
  <div class="knowledge-entry">
    <ElButton text :icon="Collection" @click="open">知识库</ElButton>

    <FaDrawer v-model="visible" title="知识库管理" size="min(620px, 94vw)">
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
          <ElButton :loading="uploading" :icon="Upload" @click="fileInput?.click()">
            上传文档
          </ElButton>
          <ElButton type="primary" :loading="submitting" @click="submit">写入知识库</ElButton>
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
          <ElButton text type="danger" size="small" @click="remove(doc)">删除</ElButton>
        </div>
      </div>
    </FaDrawer>
  </div>
</template>

<script setup lang="ts">
import { Collection, Upload } from "@element-plus/icons-vue";
import { ElMessage, ElMessageBox } from "element-plus";
import AiChatAPI, { type AiKnowledgeDoc } from "@/api/module_task/ai/chat";
import RoleAPI from "@/api/module_system/role";
import FaDrawer from "@/components/modal/fa-drawer/index.vue";

defineOptions({ name: "FaAiKnowledge" });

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
const form = reactive({
  title: "",
  content: "",
  source: "manual",
  visibility: "public",
  roleIds: [] as number[],
});
const roleOptions = ref<Array<{ label: string; value: number }>>([]);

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
}

async function submit() {
  if (!form.title.trim() || !form.content.trim()) {
    ElMessage.warning("请填写标题和内容");
    return;
  }
  submitting.value = true;
  try {
    await AiChatAPI.ingestKnowledge({
      title: form.title.trim(),
      content: form.content.trim(),
      source: form.source.trim() || "manual",
      visibility: form.visibility,
      role_ids: form.visibility === "roles" ? form.roleIds : [],
    });
    ElMessage.success("已写入知识库");
    form.title = "";
    form.content = "";
    await load();
  } catch {
    ElMessage.error("写入失败，请检查模型或向量库");
  } finally {
    submitting.value = false;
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
    // 文件上传当前只支持 public/admin，角色级请先用文本写入后调整。
    await AiChatAPI.uploadKnowledge(file, form.visibility === "roles" ? "admin" : form.visibility);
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
  } catch {
    ElMessage.error("知识库问答失败");
  } finally {
    asking.value = false;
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

.knowledge-item__main span {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}
</style>
