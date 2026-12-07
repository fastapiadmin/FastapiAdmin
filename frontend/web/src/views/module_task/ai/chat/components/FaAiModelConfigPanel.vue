<template>
  <FaDialog
    v-model="drawerVisible"
    :title="$t('common.aiConfig.title')"
    width="min(1120px, 94vw)"
    body-class="ai-config-dialog-body"
    :before-close="handleBeforeClose"
    destroy-on-close
  >
    <div class="ai-model-config">
      <div v-if="loading" class="loading-tip">
        <ElIcon class="is-loading"><Loading /></ElIcon>
        <span>{{ $t("common.aiConfig.loading") }}</span>
      </div>
      <template v-else>
        <!-- 顶部状态栏 -->
        <div class="status-bar">
          <div class="status-info">
            <span class="status-icon"><FaSvgIcon icon="ri:sparkling-line" /></span>
            <div class="status-copy">
              <span class="status-title">{{ $t("common.aiConfig.current") }}</span>
              <strong class="status-model">{{ activeModelName }}</strong>
            </div>
            <FaStatusTag
              v-if="activeId"
              type="success"
              effect="light"
              size="small"
              :label="$t('common.aiConfig.inUse')"
            />
          </div>
          <ElButton
            v-if="items.length > 0"
            :disabled="!activeId"
            size="small"
            plain
            @click="handleUseDefault"
          >
            <ElIcon><RefreshLeft /></ElIcon>
            <span>{{ $t("common.aiConfig.restore") }}</span>
          </ElButton>
        </div>

        <div class="config-workspace" :class="{ 'with-form': formVisible }">
          <div class="config-list-panel">
            <!-- 配置列表 -->
            <div class="config-section">
              <div class="section-header">
                <div class="header-left">
                  <span class="section-title">{{ $t("common.aiConfig.configuredModels") }}</span>
                  <FaStatusTag
                    v-if="items.length > 0"
                    size="small"
                    effect="plain"
                    type="info"
                    :label="`${items.length} ${$t('common.aiConfig.countUnit')}`"
                  />
                </div>
                <ElButton
                  v-if="items.length > 0 && !formVisible"
                  text
                  type="primary"
                  :icon="Plus"
                  @click="openCreate"
                >
                  新增
                </ElButton>
              </div>

              <!-- 空状态 -->
              <div v-if="items.length === 0" class="empty-models">
                <span class="empty-models__icon"><FaSvgIcon icon="ri:cpu-line" /></span>
                <h4>{{ $t("common.aiConfig.emptyTitle") }}</h4>
                <p>{{ $t("common.aiConfig.emptyDesc") }}</p>
                <ElButton v-if="!formVisible" type="primary" :icon="Plus" @click="openCreate">
                  {{ $t("common.aiConfig.addNow") }}
                </ElButton>
              </div>

              <!-- 列表 -->
              <div v-else class="config-list">
                <TransitionGroup name="list" tag="div" class="list-inner">
                  <div
                    v-for="item in items"
                    :key="item.id"
                    class="config-item"
                    :class="{
                      active: item.id === activeId,
                      expanded: expandedId === item.id,
                      flash: flashId === item.id,
                    }"
                    @click="handleItemClick(item)"
                  >
                    <div class="config-item-main">
                      <div class="item-icon-wrap">
                        <ElIcon class="item-icon" :size="18">
                          <FaSvgIcon v-if="item.id === activeId" icon="ri:checkbox-circle-line" />
                          <ChatLineSquare v-else />
                        </ElIcon>
                      </div>
                      <div class="item-content">
                        <div class="item-row1">
                          <span class="item-name">{{ item.name }}</span>
                          <FaStatusTag
                            v-if="item.id === activeId"
                            type="success"
                            size="small"
                            effect="light"
                            :label="$t('common.aiConfig.inUse')"
                          />
                        </div>
                        <div class="item-model">{{ item.model_id }}</div>
                        <div class="item-base">{{ item.base_url }}</div>
                      </div>
                      <div class="item-actions" @click.stop>
                        <ElTooltip
                          :content="$t('common.aiConfig.expand')"
                          placement="top"
                          :show-after="200"
                        >
                          <ElButton text circle size="small" @click="toggleExpand(item.id)">
                            <ElIcon :class="{ rotated: expandedId === item.id }">
                              <ArrowDown />
                            </ElIcon>
                          </ElButton>
                        </ElTooltip>
                        <ElTooltip
                          :content="$t('common.aiConfig.hintEdit')"
                          placement="top"
                          :show-after="200"
                        >
                          <ElButton text circle size="small" :icon="Edit" @click="openEdit(item)" />
                        </ElTooltip>
                        <ElTooltip
                          :content="$t('common.aiConfig.hintDelete')"
                          placement="top"
                          :show-after="200"
                        >
                          <ElButton
                            text
                            circle
                            size="small"
                            :icon="Delete"
                            @click="handleDelete(item)"
                          />
                        </ElTooltip>
                      </div>
                    </div>
                    <!-- 展开详情 -->
                    <div v-show="expandedId === item.id" class="item-detail">
                      <div class="detail-row">
                        <span class="detail-label">Base URL</span>
                        <span class="detail-value">{{ item.base_url }}</span>
                      </div>
                      <div class="detail-row">
                        <span class="detail-label">API Key</span>
                        <div class="api-key-wrap">
                          <span class="detail-value api-key">
                            {{
                              showKeyId === item.id ? item.api_key : `****${maskKey(item.api_key)}`
                            }}
                          </span>
                          <ElButton
                            text
                            size="small"
                            @click="showKeyId = showKeyId === item.id ? null : item.id"
                          >
                            <ElIcon
                              ><FaSvgIcon v-if="showKeyId !== item.id" icon="ri:eye-line" /><Hide
                                v-else
                            /></ElIcon>
                          </ElButton>
                          <ElButton
                            text
                            size="small"
                            :disabled="!item.api_key"
                            @click="copyKey(item.api_key)"
                          >
                            <ElIcon><FaSvgIcon icon="ri:file-copy-line" /></ElIcon>
                          </ElButton>
                        </div>
                      </div>
                      <div class="detail-row">
                        <span class="detail-label">Temperature</span>
                        <span class="detail-value">{{ item.temperature.toFixed(1) }}</span>
                      </div>
                      <div v-if="item.created_time" class="detail-row">
                        <span class="detail-label">{{ $t("common.aiConfig.addedAt") }}</span>
                        <span class="detail-value">{{ item.created_time }}</span>
                      </div>
                    </div>
                  </div>
                </TransitionGroup>
              </div>
            </div>
          </div>

          <aside v-if="formVisible" class="config-form-panel">
            <div class="form-panel-header">
              <span class="form-panel-icon"><FaSvgIcon icon="ri:settings-3-line" /></span>
              <div class="form-panel-copy">
                <h4>
                  {{ form.id ? $t("common.aiConfig.editModel") : $t("common.aiConfig.newModel") }}
                </h4>
                <p>填写服务地址和密钥后保存，新增的配置会自动启用。</p>
              </div>
              <ElButton text circle aria-label="关闭表单" @click="closeForm">
                <ElIcon><FaSvgIcon icon="ri:close-line" /></ElIcon>
              </ElButton>
            </div>
            <ElForm
              ref="formRef"
              :model="form"
              :rules="rules"
              label-position="top"
              @submit.prevent="handleSave"
            >
              <div class="form-section-title">{{ $t("common.aiConfig.provider") }}</div>
              <div class="provider-presets">
                <button
                  v-for="preset in baseUrlPresets"
                  :key="preset.label"
                  type="button"
                  class="provider-chip"
                  :class="{ active: form.base_url === preset.url }"
                  @click="applyProviderPreset(preset)"
                >
                  <span class="provider-chip__dot" />
                  {{ preset.label }}
                </button>
              </div>

              <div class="form-section-title">连接信息</div>
              <ElFormItem :label="$t('common.aiConfig.configName')" prop="name">
                <ElInput
                  v-model="form.name"
                  :placeholder="$t('common.aiConfig.namePlaceholder')"
                  maxlength="50"
                  show-word-limit
                  clearable
                  autofocus
                />
              </ElFormItem>
              <ElFormItem label="Base URL" prop="base_url">
                <ElInput v-model="form.base_url" placeholder="https://api.openai.com/v1" clearable>
                  <template #prefix><FaSvgIcon icon="ri:link" /></template>
                </ElInput>
              </ElFormItem>
              <ElFormItem label="API Key" prop="api_key">
                <ElInput
                  v-model="form.api_key"
                  type="password"
                  placeholder="sk-..."
                  show-password
                  clearable
                >
                  <template #prefix><FaSvgIcon icon="ri:key-2-line" /></template>
                </ElInput>
              </ElFormItem>
              <div class="form-section-title">模型参数</div>
              <ElFormItem :label="$t('common.aiConfig.modelId')" prop="model_id">
                <div class="w-full">
                  <ElInput
                    v-model="form.model_id"
                    :placeholder="$t('common.aiConfig.modelPlaceholder')"
                    clearable
                    class="w-full"
                  >
                    <template #prefix><FaSvgIcon icon="ri:cpu-line" /></template>
                  </ElInput>
                  <div class="mt-1.5 flex gap-2">
                    <ElButton :loading="probingModels" @click="fetchAvailableModels">{{
                      $t("common.aiConfig.fetchModels")
                    }}</ElButton>
                    <ElButton :loading="testingConnection" @click="testConnection">{{
                      $t("common.aiConfig.testConnection")
                    }}</ElButton>
                  </div>
                  <div v-if="availableModels.length" class="mt-1.5 flex flex-wrap gap-1">
                    <FaStatusTag
                      v-for="m in availableModels"
                      :key="m.id"
                      size="small"
                      class="cursor-pointer"
                      :label="m.id"
                      @click="form.model_id = m.id"
                    />
                  </div>
                </div>
              </ElFormItem>
              <ElFormItem label="Temperature" prop="temperature">
                <ElSlider
                  v-model="form.temperature"
                  :min="0"
                  :max="2"
                  :step="0.1"
                  show-input
                  :show-input-controls="false"
                />
                <div class="form-tip">{{ $t("common.aiConfig.creativityTip") }}</div>
              </ElFormItem>
            </ElForm>
            <div class="form-actions">
              <ElButton @click="closeForm">{{ $t("common.aiConfig.cancel") }}</ElButton>
              <ElButton type="primary" :loading="saving" @click="handleSave">
                <ElIcon><FaSvgIcon icon="ri:check-line" /></ElIcon>
                <span>{{
                  form.id ? $t("common.aiConfig.save") : $t("common.aiConfig.addAndUse")
                }}</span>
              </ElButton>
            </div>
          </aside>
        </div>
      </template>
    </div>
  </FaDialog>
</template>

<script setup lang="ts">
import { ElMessage, ElMessageBox } from "element-plus";
import type { FormInstance, FormRules } from "element-plus";
import {
  Plus,
  Edit,
  Delete,
  ChatLineSquare,
  ArrowDown,
  RefreshLeft,
  Loading,
  Hide,
} from "@element-plus/icons-vue";
import AiChatAPI, {
  type AiModelConfigInput,
  type AiModelConfigItem,
  type AiModelConfigList,
  type AiModelOption,
} from "@/api/module_task/ai/chat";
import FaDialog from "@/components/modal/fa-dialog/index.vue";
import { useI18n } from "vue-i18n";

const { t } = useI18n();

const emit = defineEmits<{
  (e: "changed"): void;
  (e: "update:modelValue", value: boolean): void;
}>();

interface Props {
  modelValue?: boolean;
}

const props = withDefaults(defineProps<Props>(), { modelValue: false });
const drawerVisible = computed({
  get: () => props.modelValue,
  set: (val: boolean) => emit("update:modelValue", val),
});

const loading = ref(false);
const saving = ref(false);
const items = ref<AiModelConfigItem[]>([]);
const activeId = ref<string | null>(null);
const expandedId = ref<string | null>(null);
const showKeyId = ref<string | null>(null);
const flashId = ref<string | null>(null);
const formVisible = ref(false);
const formSnapshot = ref("");

const formRef = ref<FormInstance>();
const form = reactive<AiModelConfigItem>({
  id: "",
  name: "",
  base_url: "",
  api_key: "",
  model_id: "",
  temperature: 0.7,
  created_time: null,
});

// 模型探测：拉取可用模型 / 连通性测试（按表单中填写、尚未保存的参数）
const probingModels = ref(false);
const testingConnection = ref(false);
const availableModels = ref<AiModelOption[]>([]);

async function fetchAvailableModels() {
  if (!form.base_url || !form.api_key) {
    ElMessage.warning(t("common.aiConfig.needBase"));
    return;
  }
  probingModels.value = true;
  try {
    const res = await AiChatAPI.listAvailableModels({
      base_url: form.base_url,
      api_key: form.api_key,
    });
    availableModels.value = res.data.data || [];
    if (availableModels.value.length) {
      ElMessage.success(t("common.aiConfig.fetched", { n: availableModels.value.length }));
    } else {
      ElMessage.warning(t("common.aiConfig.noModels"));
    }
  } catch {
    // 统一错误提示已由 http 层处理
  } finally {
    probingModels.value = false;
  }
}

async function testConnection() {
  if (!form.base_url || !form.api_key || !form.model_id) {
    ElMessage.warning(t("common.aiConfig.needAll"));
    return;
  }
  testingConnection.value = true;
  try {
    const res = await AiChatAPI.testModelConnection({
      base_url: form.base_url,
      api_key: form.api_key,
      model_id: form.model_id,
    });
    ElMessage.success(t("common.aiConfig.connected", { ms: res.data.data?.latency_ms ?? "-" }));
  } catch {
    // 统一错误提示已由 http 层处理
  } finally {
    testingConnection.value = false;
  }
}

// 常用 Base URL 预设 - 提升用户输入效率
const baseUrlPresets = [
  {
    label: t("common.aiConfig.presetOpenai"),
    url: "https://api.openai.com/v1",
    model: "gpt-4o-mini",
  },
  { label: "DeepSeek", url: "https://api.deepseek.com/v1", model: "deepseek-chat" },
  {
    label: t("common.aiConfig.presetQwen"),
    url: "https://dashscope.aliyuncs.com/compatible-mode/v1",
    model: "qwen-plus",
  },
  {
    label: t("common.aiConfig.presetMoonshot"),
    url: "https://api.moonshot.cn/v1",
    model: "moonshot-v1-8k",
  },
  {
    label: t("common.aiConfig.presetZhipu"),
    url: "https://open.bigmodel.cn/api/paas/v4",
    model: "glm-4-flash",
  },
  {
    label: t("common.aiConfig.presetOllama"),
    url: "http://localhost:11434/v1",
    model: "llama3.1",
  },
];

function applyProviderPreset(preset: (typeof baseUrlPresets)[number]): void {
  form.base_url = preset.url;
  if (!form.model_id) form.model_id = preset.model;
  availableModels.value = [];
}

const rules: FormRules<AiModelConfigInput> = {
  name: [{ required: true, message: t("common.aiConfig.needName"), trigger: "blur" }],
  base_url: [
    { required: true, message: t("common.aiConfig.needBaseUrl"), trigger: "blur" },
    {
      validator: (_rule, value: string, callback) => {
        if (!value) return callback();
        if (!/^https?:\/\//.test(value)) {
          callback(new Error(t("common.aiConfig.needHttp")));
        } else {
          callback();
        }
      },
      trigger: "blur",
    },
  ],
  api_key: [{ required: true, message: t("common.aiConfig.needKey"), trigger: "blur" }],
  model_id: [{ required: true, message: t("common.aiConfig.needModel"), trigger: "blur" }],
  temperature: [{ required: true, message: t("common.aiConfig.needTemp"), trigger: "change" }],
};

const activeModelName = computed(() => {
  if (!activeId.value) return t("common.aiConfig.systemDefault");
  const item = items.value.find((i) => i.id === activeId.value);
  return item?.name || t("common.aiConfig.systemDefault");
});

const loadList = async () => {
  loading.value = true;
  try {
    const res = await AiChatAPI.getModelConfig();
    if (res.data?.code === 0 && res.data.data) {
      const data: AiModelConfigList = res.data.data;
      items.value = data.items || [];
      activeId.value = data.active_id;
      if (!items.value.length) openCreate();
    }
  } catch {
    ElMessage.error(t("common.aiConfig.loadFailed"));
  } finally {
    loading.value = false;
  }
};

const resetForm = () => {
  form.id = "";
  form.name = "";
  form.base_url = "";
  form.api_key = "";
  form.model_id = "";
  form.temperature = 0.7;
  form.created_time = null;
  formRef.value?.clearValidate();
};

function snapshotForm(): void {
  formSnapshot.value = JSON.stringify(form);
}

function isFormDirty(): boolean {
  return formVisible.value && JSON.stringify(form) !== formSnapshot.value;
}

async function closeForm(): Promise<void> {
  if (isFormDirty()) {
    try {
      await ElMessageBox.confirm("当前配置尚未保存，确定关闭吗？", "放弃修改", {
        confirmButtonText: "放弃修改",
        cancelButtonText: "继续编辑",
        type: "warning",
      });
    } catch {
      return;
    }
  }
  formVisible.value = false;
  resetForm();
}

function handleBeforeClose(done: () => void): void {
  if (!isFormDirty()) {
    formVisible.value = false;
    resetForm();
    done();
    return;
  }
  ElMessageBox.confirm("当前配置尚未保存，确定关闭配置中心吗？", "放弃修改", {
    confirmButtonText: "放弃修改",
    cancelButtonText: "继续编辑",
    type: "warning",
  })
    .then(() => {
      formVisible.value = false;
      resetForm();
      done();
    })
    .catch(() => undefined);
}

const openCreate = () => {
  resetForm();
  formVisible.value = true;
  snapshotForm();
};

const openEdit = (item: AiModelConfigItem) => {
  form.id = item.id;
  form.name = item.name;
  form.base_url = item.base_url;
  form.api_key = item.api_key;
  form.model_id = item.model_id;
  form.temperature = item.temperature;
  form.created_time = item.created_time;
  formRef.value?.clearValidate();
  formVisible.value = true;
  snapshotForm();
};

const handleSave = async () => {
  if (!formRef.value || saving.value) return;
  try {
    await formRef.value.validate();
  } catch {
    return;
  }
  saving.value = true;
  try {
    const payload: AiModelConfigInput = {
      name: form.name,
      base_url: form.base_url,
      api_key: form.api_key,
      model_id: form.model_id,
      temperature: form.temperature,
    };
    let res;
    if (form.id) {
      res = await AiChatAPI.updateModelConfig(form.id, payload);
    } else {
      res = await AiChatAPI.createModelConfig(payload);
    }
    if (res.data?.code === 0) {
      const wasEditing = Boolean(form.id);
      const newId = form.id || res.data.data?.id;
      formVisible.value = false;
      if (!wasEditing && newId) {
        await AiChatAPI.activateModelConfig(newId);
      }
      resetForm();
      emit("changed");
      await loadList();
      if (newId) flashHighlight(newId);
      ElMessage.success(wasEditing ? t("common.aiConfig.saved") : t("common.aiConfig.added"));
    } else {
      ElMessage.error(res.data?.msg || t("common.aiConfig.saveFailed"));
    }
  } catch {
    ElMessage.error(t("common.aiConfig.saveFailed"));
  } finally {
    saving.value = false;
  }
};

const flashHighlight = (id: string) => {
  flashId.value = id;
  setTimeout(() => {
    flashId.value = null;
  }, 1500);
};

const handleItemClick = async (item: AiModelConfigItem) => {
  if (item.id === activeId.value) {
    toggleExpand(item.id);
    return;
  }
  try {
    const res = await AiChatAPI.activateModelConfig(item.id);
    if (res.data?.code === 0) {
      activeId.value = item.id;
      emit("changed");
    } else {
      ElMessage.error(res.data?.msg || t("common.aiConfig.switchFailed"));
    }
  } catch {
    ElMessage.error(t("common.aiConfig.switchFailed"));
  }
};

const handleUseDefault = async () => {
  try {
    const res = await AiChatAPI.activateModelConfig("");
    if (res.data?.code === 0) {
      activeId.value = null;
      emit("changed");
    } else {
      ElMessage.error(res.data?.msg || t("common.aiConfig.opFailed"));
    }
  } catch {
    ElMessage.error(t("common.aiConfig.opFailed"));
  }
};

const handleDelete = async (item: AiModelConfigItem) => {
  try {
    await confirmDelete(t("common.aiConfig.deleteConfirm", { name: item.name }));
  } catch {
    return;
  }
  try {
    const res = await AiChatAPI.deleteModelConfig(item.id);
    if (res.data?.code === 0) {
      ElMessage.success(t("common.aiConfig.deleted"));
      if (form.id === item.id) formVisible.value = false;
      if (expandedId.value === item.id) expandedId.value = null;
      emit("changed");
      await loadList();
    } else {
      ElMessage.error(res.data?.msg || t("common.aiConfig.deleteFailed"));
    }
  } catch {
    ElMessage.error(t("common.aiConfig.deleteFailed"));
  }
};

const toggleExpand = (id: string) => {
  expandedId.value = expandedId.value === id ? null : id;
  if (expandedId.value !== id) showKeyId.value = null;
};

const copyKey = async (key: string) => {
  if (!key) return;
  try {
    await navigator.clipboard.writeText(key);
    ElMessage.success(t("common.aiConfig.copied"));
  } catch {
    ElMessage.error(t("common.aiConfig.copyFailed"));
  }
};

const maskKey = (key: string): string => {
  if (!key) return "";
  return key.length <= 4 ? key : key.slice(-4);
};

defineExpose({ refresh: loadList });
watch(drawerVisible, (visible) => {
  if (!visible) {
    formVisible.value = false;
    resetForm();
  } else if (!items.value.length && !loading.value) {
    openCreate();
  }
});
onMounted(loadList);
</script>

<style lang="scss" scoped>
.ai-model-config {
  display: flex;
  flex-direction: column;
  gap: 16px;
  height: 100%;
  min-height: 0;
  overflow: hidden;
}

:global(.ai-config-dialog-body) {
  height: min(660px, calc(100vh - 180px));
  overflow: hidden;
}

.config-workspace {
  display: grid;
  flex: 1;
  grid-template-columns: minmax(0, 1fr);
  gap: 20px;
  align-items: start;
  min-height: 0;
  overflow-y: auto;
}

.config-workspace.with-form {
  grid-template-columns: minmax(0, 1.2fr) minmax(420px, 0.8fr);
}

.config-form-panel {
  position: sticky;
  top: 0;
  padding-left: 20px;
  border-left: 1px solid var(--el-border-color-lighter);
}

.form-panel-header {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 16px;
}

.form-panel-header h4 {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.form-panel-header p {
  margin: 3px 0 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--el-text-color-secondary);
}

.form-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
  padding-top: 4px;
}

@media (width <= 900px) {
  .config-workspace.with-form {
    grid-template-columns: 1fr;
  }

  .config-form-panel {
    padding-top: 16px;
    padding-left: 0;
    border-top: 1px solid var(--el-border-color-lighter);
    border-left: 0;
  }
}

.loading-tip {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: center;
  padding: 60px 0;
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

/* 顶部状态栏 */
.status-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  background: var(--el-fill-color-blank);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}

.status-info {
  display: flex;
  gap: 8px;
  align-items: center;
}

.status-title {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.tag-icon {
  margin-right: 2px;
}

.config-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.header-left {
  display: flex;
  gap: 8px;
  align-items: center;
}

.section-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.empty-illust {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 80px;
  height: 80px;
}

.empty-icon-bg {
  position: absolute;
  color: var(--el-color-primary-light-7);
  opacity: 0.4;
}

.empty-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.empty-desc {
  font-size: 13px;
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

/* 列表 */
.config-list {
  width: 100%;
}

.list-inner {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.config-item {
  padding: 10px 12px;
  cursor: pointer;
  background: var(--el-fill-color-blank);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  transition:
    background-color 0.2s,
    border-color 0.2s,
    color 0.2s,
    box-shadow 0.2s,
    transform 0.2s;

  &.active {
    background: var(--el-color-primary-light-9);
    border-color: var(--el-color-primary);

    .item-icon {
      color: var(--el-color-primary);
    }

    .item-icon-wrap {
      background: var(--el-color-primary-light-7);
    }
  }

  &.expanded {
    background: var(--el-color-primary-light-9);
  }

  &:hover {
    border-color: var(--el-color-primary-light-5);

    .item-actions {
      opacity: 1;
    }
  }

  &.flash {
    animation: flash 1.5s ease;
  }
}

@keyframes flash {
  0% {
    box-shadow: 0 0 0 0 var(--el-color-primary-light-5);
  }

  30% {
    box-shadow: 0 0 0 6px var(--el-color-primary-light-7);
  }

  100% {
    box-shadow: 0 0 0 0 transparent;
  }
}

.config-item-main {
  display: flex;
  gap: 12px;
  align-items: center;
}

.item-icon-wrap {
  display: flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  background: var(--el-fill-color-light);
  border-radius: 8px;
  transition: background 0.2s;
}

.item-icon {
  color: var(--el-text-color-secondary);
  transition: color 0.2s;
}

.item-content {
  flex: 1;
  min-width: 0;
}

.item-row1 {
  display: flex;
  gap: 8px;
  align-items: center;
}

.item-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.item-model {
  margin-top: 2px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.item-actions {
  display: flex;
  flex-shrink: 0;
  gap: 2px;
  opacity: 0;
  transition: opacity 0.2s;
}

.config-item.expanded .item-actions {
  opacity: 1;
}

.item-detail {
  padding: 12px 0 0 44px;
  margin-top: 10px;
  border-top: 1px dashed var(--el-border-color-light);
}

.detail-row {
  display: flex;
  gap: 12px;
  align-items: center;
  padding: 4px 0;
  font-size: 12px;
}

.detail-label {
  flex-shrink: 0;
  width: 80px;
  color: var(--el-text-color-secondary);
}

.detail-value {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  color: var(--el-text-color-regular);
  white-space: nowrap;

  &.api-key {
    font-family: var(--el-font-family-monospace, monospace);
  }
}

.api-key-wrap {
  display: flex;
  flex: 1;
  gap: 4px;
  align-items: center;
}

/* 底部添加 */
.footer-add {
  display: flex;
  justify-content: center;
  padding: 8px 0 0;
}

.add-btn {
  width: 100%;
  border-style: dashed;
}

/* 表单提示 */
.form-tip {
  margin-top: 4px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

/* 预设选项 */
.preset-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 2px 0;
}

.preset-label {
  font-size: 13px;
  font-weight: 500;
}

.preset-url {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

/* 列表过渡 */
.list-enter-active,
.list-leave-active {
  transition:
    background-color 0.3s ease,
    border-color 0.3s ease,
    color 0.3s ease,
    box-shadow 0.3s ease,
    transform 0.3s ease;
}

.list-enter-from {
  opacity: 0;
  transform: translateY(-10px);
}

.list-leave-to {
  opacity: 0;
  transform: translateX(20px);
}

.list-move {
  transition: transform 0.3s ease;
}

/* ── 配置中心视觉层级 ── */
.status-bar {
  padding: 12px 16px;
  background:
    radial-gradient(
      circle at 90% 0%,
      color-mix(in srgb, var(--el-color-primary) 14%, transparent),
      transparent 55%
    ),
    linear-gradient(
      135deg,
      color-mix(in srgb, var(--el-color-primary) 7%, var(--el-bg-color)),
      var(--el-bg-color)
    );
  border: 1px solid color-mix(in srgb, var(--el-color-primary) 18%, var(--el-border-color-lighter));
  border-radius: 12px;
}

.status-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 12%, var(--el-bg-color));
  border-radius: 9px;
}

.status-title {
  font-weight: 500;
}

.config-workspace {
  gap: 16px;
}

.config-list-panel {
  min-width: 0;
  padding: 16px;
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 12px;
}

.config-form-panel {
  position: static;
  padding: 18px;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 12px;
  box-shadow: 0 8px 24px color-mix(in srgb, var(--el-text-color-primary) 5%, transparent);
}

.config-form-panel .form-panel-header {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  justify-content: flex-start;
  padding-bottom: 14px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.form-panel-icon {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, var(--el-bg-color));
  border-radius: 9px;
}

.form-panel-copy {
  flex: 1;
  min-width: 0;
}

.form-panel-header h4 {
  font-size: 14px;
}

.form-panel-header p {
  margin-top: 2px;
  font-size: 11px;
}

.form-section-title {
  display: flex;
  gap: 8px;
  align-items: center;
  margin: 6px 0 10px;
  font-size: 11px;
  font-weight: 600;
  color: var(--el-text-color-secondary);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.form-section-title::after {
  flex: 1;
  height: 1px;
  content: "";
  background: var(--el-border-color-lighter);
}

.form-actions {
  padding-top: 12px;
  margin-top: 8px;
  border-top: 1px solid var(--el-border-color-lighter);
}

.empty-models {
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
  justify-content: center;
  min-height: 300px;
  padding: 24px;
  text-align: center;
}

.empty-models__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  margin-bottom: 6px;
  font-size: 28px;
  color: var(--el-color-primary);
  background:
    radial-gradient(
      circle at 30% 20%,
      color-mix(in srgb, var(--el-color-primary) 22%, transparent),
      transparent 60%
    ),
    color-mix(in srgb, var(--el-color-primary) 8%, var(--el-bg-color));
  border: 1px solid color-mix(in srgb, var(--el-color-primary) 16%, transparent);
  border-radius: 20px;
}

.empty-models h4 {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.empty-models p {
  max-width: 300px;
  margin: 0 0 8px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

.config-list .config-item {
  padding: 12px;
  background: var(--el-bg-color);
  border-color: transparent;
  border-radius: 10px;
  box-shadow: 0 1px 2px color-mix(in srgb, var(--el-text-color-primary) 4%, transparent);
}

.config-list .config-item:hover {
  border-color: color-mix(in srgb, var(--el-color-primary) 28%, transparent);
  transform: none;
}

.config-list .config-item.active {
  background: color-mix(in srgb, var(--el-color-primary) 7%, var(--el-bg-color));
  border-color: var(--el-color-primary);
}

.item-icon-wrap {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  background: var(--el-fill-color-light);
  border-radius: 9px;
}

.config-item.active .item-icon-wrap {
  background: color-mix(in srgb, var(--el-color-primary) 14%, var(--el-bg-color));
}

.item-name {
  font-size: 13px;
  font-weight: 600;
}

.item-model {
  margin-top: 2px;
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.item-base {
  margin-top: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 10px;
  color: var(--el-text-color-placeholder);
  white-space: nowrap;
}

.item-actions {
  opacity: 0.55;
  transition: opacity 0.16s ease;
}

.config-item:hover .item-actions,
.config-item.active .item-actions {
  opacity: 1;
}

.config-list-panel .section-header {
  padding: 0 2px 12px;
}

.config-list-panel .section-title {
  font-size: 13px;
}

/* 固定工作区：左右独立滚动，表单操作始终可见 */
.config-workspace {
  align-items: stretch;
  overflow: hidden;
}

.config-list-panel,
.config-form-panel {
  box-sizing: border-box;
  height: 100%;
  min-height: 0;
  overflow-y: auto;
}

.config-form-panel {
  display: flex;
  flex-direction: column;
}

.config-form-panel > .el-form {
  flex: 1;
  min-height: 0;
}

.config-form-panel .form-actions {
  position: sticky;
  bottom: -18px;
  z-index: 2;
  padding: 12px 0;
  margin-top: auto;
  background: var(--el-bg-color);
}

@media (width <= 900px) {
  .config-workspace {
    overflow-y: auto;
  }

  .config-list-panel,
  .config-form-panel {
    height: auto;
    overflow: visible;
  }
}

/* 设置弹窗信息层级 */
.status-copy {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.status-title {
  font-size: 10px;
  color: var(--el-text-color-secondary);
  letter-spacing: 0.04em;
}

.status-model {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 14px;
  font-weight: 650;
  color: var(--el-text-color-primary);
  white-space: nowrap;
}

.provider-presets {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 14px;
}

.provider-chip {
  display: inline-flex;
  gap: 5px;
  align-items: center;
  padding: 5px 9px;
  font-size: 11px;
  color: var(--el-text-color-secondary);
  cursor: pointer;
  background: var(--el-fill-color-lighter);
  border: 1px solid transparent;
  border-radius: 999px;
  transition:
    color 0.16s ease,
    background-color 0.16s ease,
    border-color 0.16s ease;
}

.provider-chip:hover {
  color: var(--el-color-primary);
  border-color: color-mix(in srgb, var(--el-color-primary) 24%, transparent);
}

.provider-chip.active {
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 9%, var(--el-bg-color));
  border-color: color-mix(in srgb, var(--el-color-primary) 34%, transparent);
}

.provider-chip__dot {
  width: 5px;
  height: 5px;
  background: currentcolor;
  border-radius: 50%;
  opacity: 0.7;
}

.config-form-panel .el-form-item {
  margin-bottom: 14px;
}

.config-form-panel .el-form-item__label {
  padding-bottom: 5px;
  font-size: 12px;
  font-weight: 500;
  color: var(--el-text-color-regular);
}

.config-form-panel .el-input__prefix {
  color: var(--el-text-color-placeholder);
}

.item-base {
  max-width: 100%;
  margin-top: 1px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 10px;
  color: var(--el-text-color-placeholder);
  white-space: nowrap;
}
</style>
