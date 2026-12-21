<template>
  <FaDrawer
    v-model="drawerVisible"
    :title="$t('common.aiConfig.title')"
    size="min(660px, 96vw)"
    :before-close="handleBeforeClose"
    :inline="embedded"
  >
    <div v-if="$slots.actions" class="ai-settings-actions">
      <div class="ai-settings-actions__title">功能入口</div>
      <div class="ai-settings-actions__list">
        <slot name="actions" />
      </div>
    </div>

    <ElText v-if="!canRead">{{ $t("common.aiConfig.noAccess") }}</ElText>
    <div v-else-if="loading" class="ai-settings-loading">
      <ElIcon class="is-loading"><Loading /></ElIcon>
      <span>{{ $t("common.aiConfig.loading") }}</span>
    </div>

    <div v-else class="ai-settings ai-drawer-settings" :class="{ 'with-form': view === 'form' }">
      <div class="ai-list-view">
        <ElCard shadow="never" class="ai-current-card" :body-style="{ padding: '12px' }">
          <ElRow align="middle" justify="space-between">
            <ElCol :span="12">
              <ElSpace :size="6" align="center">
                <ElText type="info" size="small">{{ $t("common.aiConfig.current") }}</ElText>
                <ElText strong>{{ activeModelName }}</ElText>
              </ElSpace>
            </ElCol>
            <ElCol v-if="canEdit" :span="12" class="text-right">
              <ElButton type="primary" :icon="Plus" @click="startCreate">添加模型</ElButton>
            </ElCol>
          </ElRow>
          <ElSpace wrap>
            <ElText v-for="key in capabilities" :key="key" size="small">
              {{ $t(`common.aiConfig.${key}`) }}:
              {{ $t(`common.aiConfig.${readiness?.[key] ?? "unknown"}`) }}
            </ElText>
          </ElSpace>
          <div v-if="canEdit">
            <ElText type="info" size="small">{{ $t("common.aiConfig.guide") }}</ElText>
          </div>
        </ElCard>

        <ElScrollbar v-if="items.length" class="ai-list-scroll w-full">
          <ElSpace direction="vertical" :size="8" fill class="w-full">
            <ElCard
              v-for="item in items"
              :key="item.id"
              shadow="never"
              class="ai-model-card"
              :body-style="{ padding: '10px 12px' }"
              :class="{ active: item.id === activeId }"
              @click="handleActivate(item)"
            >
              <ElRow align="middle" justify="start" :gutter="8" class="ai-model-card__line">
                <ElCol :span="8" class="min-w-0 ai-model-col">
                  <ElSpace :size="6" align="center" :wrap="false">
                    <ElIcon
                      class="ai-model-card__dot"
                      :style="{
                        color:
                          item.id === activeId
                            ? 'var(--el-color-success)'
                            : 'var(--el-text-color-placeholder)',
                      }"
                    >
                      <FaSvgIcon icon="ri:circle-fill" />
                    </ElIcon>
                    <ElText strong class="ai-model-card__name">{{ item.name }}</ElText>
                  </ElSpace>
                </ElCol>
                <ElCol :span="11" class="min-w-0 ai-model-col">
                  <ElText type="info" size="small" class="ai-model-card__meta">
                    {{ providerLabel(item) }} · {{ item.model_id }}
                  </ElText>
                </ElCol>
                <ElCol v-if="canEdit" :span="4" class="ai-model-col">
                  <ElSpace :size="2" :wrap="false">
                    <ElButton
                      class="ai-model-action ai-model-action--edit"
                      text
                      size="small"
                      type="primary"
                      :icon="Edit"
                      @click.stop="startEdit(item)"
                    >
                      编辑
                    </ElButton>
                    <ElButton
                      class="ai-model-action ai-model-action--delete"
                      text
                      size="small"
                      type="danger"
                      :icon="Delete"
                      @click.stop="handleDelete(item)"
                    >
                      删除
                    </ElButton>
                  </ElSpace>
                </ElCol>
                <ElCol :span="1" />
              </ElRow>
              <div :ref="(el) => setRowSlot(item.id, el)" class="ai-form-slot w-full" />
            </ElCard>
          </ElSpace>
        </ElScrollbar>

        <ElEmpty v-else class="ai-list-empty-state w-full" description="还没有模型配置">
          <ElButton v-if="canEdit" type="primary" :icon="Plus" @click="startCreate"
            >添加模型</ElButton
          >
        </ElEmpty>

        <div ref="addFormSlot" class="ai-form-slot w-full" />

        <ElRow v-if="activeId && canEdit" justify="end">
          <ElButton text @click="handleUseDefault">恢复系统默认</ElButton>
        </ElRow>
      </div>

      <Teleport v-if="canEdit && formTarget" :to="formTarget">
        <ElCard
          shadow="never"
          class="ai-inline-form-card"
          :body-style="{ padding: '14px' }"
          @click.stop
        >
          <div class="ai-form-view">
            <ElForm
              ref="formRef"
              :model="form"
              :rules="rules"
              label-position="top"
              @submit.prevent="handleSave"
            >
              <ElRow :gutter="12">
                <ElCol :xs="24" :sm="12">
                  <ElFormItem label="服务商">
                    <ElSelect
                      v-model="providerKey"
                      class="w-full"
                      placeholder="选择服务商"
                      @change="handleProviderChange"
                    >
                      <ElOption
                        v-for="provider in PROVIDERS"
                        :key="provider.key"
                        :label="provider.label"
                        :value="provider.key"
                      />
                    </ElSelect>
                  </ElFormItem>
                </ElCol>
                <ElCol :xs="24" :sm="12">
                  <ElFormItem label="模型" prop="model_id">
                    <div class="ai-form-model">
                      <ElSelect
                        v-model="form.model_id"
                        class="flex-1"
                        filterable
                        allow-create
                        default-first-option
                        placeholder="选择或输入模型"
                        @change="syncDefaultName"
                      >
                        <ElOption
                          v-for="model in modelOptions"
                          :key="model"
                          :label="model"
                          :value="model"
                        />
                      </ElSelect>
                      <ElButton size="small" :loading="probingModels" @click="fetchAvailableModels">
                        拉取
                      </ElButton>
                    </div>
                  </ElFormItem>
                </ElCol>
              </ElRow>

              <ElRow :gutter="12">
                <ElCol :xs="24" :sm="12">
                  <ElFormItem :label="$t('common.aiConfig.configName')" prop="name">
                    <ElInput
                      v-model="form.name"
                      :placeholder="form.model_id || $t('common.aiConfig.namePlaceholder')"
                      maxlength="50"
                      show-word-limit
                      clearable
                      @input="nameTouched = true"
                    />
                  </ElFormItem>
                </ElCol>
                <ElCol :xs="24" :sm="12">
                  <ElFormItem label="接口密钥" prop="api_key">
                    <ElInput
                      v-model="form.api_key"
                      type="password"
                      :placeholder="
                        form.id && form.has_api_key
                          ? $t('common.aiConfig.keySavedPlaceholder')
                          : 'sk-...'
                      "
                      show-password
                      clearable
                    />
                    <ElText v-if="form.id && form.has_api_key" type="info" size="small">
                      {{ $t("common.aiConfig.keySavedHint") }}
                    </ElText>
                  </ElFormItem>
                </ElCol>
              </ElRow>

              <ElFormItem label="接口地址" prop="base_url">
                <ElInput
                  v-model="form.base_url"
                  placeholder="https://api.openai.com/v1"
                  clearable
                />
              </ElFormItem>

              <ElRow :gutter="8">
                <ElCol :xs="24" :sm="8">
                  <ElFormItem label="温度">
                    <ElInputNumber
                      v-model="form.temperature"
                      :min="0"
                      :max="2"
                      :step="0.1"
                      controls-position="right"
                      class="w-full"
                    />
                  </ElFormItem>
                </ElCol>
                <ElCol :xs="24" :sm="8">
                  <ElFormItem label="核采样（Top P）">
                    <ElInputNumber
                      v-model="form.top_p"
                      :min="0"
                      :max="1"
                      :step="0.05"
                      controls-position="right"
                      class="w-full"
                      placeholder="服务商默认"
                    />
                  </ElFormItem>
                </ElCol>
                <ElCol :xs="24" :sm="8">
                  <ElFormItem label="最大生成长度">
                    <ElInputNumber
                      v-model="form.max_tokens"
                      :min="1"
                      :step="256"
                      controls-position="right"
                      class="w-full"
                      placeholder="服务商默认"
                    />
                  </ElFormItem>
                </ElCol>
              </ElRow>
            </ElForm>

            <ElRow justify="end" :gutter="8" class="ai-form-actions">
              <ElText role="status" size="small">{{
                testResult || $t("common.aiConfig.untested")
              }}</ElText>
              <ElButton :loading="testing" @click="testConnection">{{
                $t("common.aiConfig.testConnection")
              }}</ElButton>
              <ElButton @click="backToList">取消</ElButton>
              <ElButton type="primary" :loading="saving" @click="handleSave">
                <FaSvgIcon icon="ri:check-line" class="mr-1" />
                {{ form.id ? $t("common.aiConfig.save") : $t("common.aiConfig.addAndUse") }}
              </ElButton>
            </ElRow>
          </div>
        </ElCard>
      </Teleport>
    </div>
  </FaDrawer>
</template>

<script setup lang="ts">
import { ElMessage, ElMessageBox } from "element-plus";
import type { FormInstance, FormRules } from "element-plus";
import { Plus, Edit, Delete, Loading } from "@element-plus/icons-vue";
import AiChatAPI, {
  type AiModelConfigItem,
  type AiModelConfigList,
  type AiModelConfigUpdateInput,
  type AiModelOption,
  type AiReadiness,
} from "@/api/module_ai/chat";
import { useAuth } from "@/hooks/core/useAuth";
import FaDrawer from "@/components/modal/fa-drawer/index.vue";
import { useI18n } from "vue-i18n";

const { t } = useI18n();
const { hasAuth } = useAuth();
const canRead = computed(() => hasAuth(["module_task:ai:chat:query", "module_task:ai:run:query"]));
const canEdit = computed(() => canRead.value && hasAuth("module_task:ai:chat:update"));
const capabilities = ["chat", "knowledge", "mcp"] as const;
const readiness = ref<AiReadiness>();
const testing = ref(false);
const testResult = ref("");
let revision = 0;
let listRevision = 0;
let readinessRevision = 0;

const emit = defineEmits<{
  (e: "changed"): void;
  (e: "update:modelValue", value: boolean): void;
}>();

const props = withDefaults(defineProps<{ modelValue?: boolean; embedded?: boolean }>(), {
  modelValue: false,
  embedded: false,
});
const drawerVisible = computed({
  get: () => props.modelValue,
  set: (val: boolean) => emit("update:modelValue", val),
});

const loading = ref(false);
const saving = ref(false);
const items = ref<AiModelConfigItem[]>([]);
const activeId = ref<string | null>(null);
const view = ref<"list" | "form">("list");
const providerKey = ref("");
const formSnapshot = ref("");
const nameTouched = ref(false);
const formRef = ref<FormInstance>();
const rowSlots = new Map<string, HTMLElement>();
const addFormSlot = ref<HTMLElement | null>(null);
const formTarget = ref<HTMLElement | null>(null);

function setRowSlot(id: string, el: unknown): void {
  if (el) rowSlots.set(id, el as HTMLElement);
}

async function updateFormTarget(): Promise<void> {
  await nextTick();
  formTarget.value =
    view.value === "form"
      ? form.id
        ? rowSlots.get(form.id) || addFormSlot.value
        : addFormSlot.value
      : null;
}

interface ModelConfigForm {
  id: string;
  name: string;
  base_url: string;
  api_key: string;
  model_id: string;
  temperature: number;
  max_tokens: number | null;
  top_p: number | null;
  created_time: string | null;
  has_api_key: boolean;
}

const form = reactive<ModelConfigForm>({
  id: "",
  name: "",
  base_url: "",
  api_key: "",
  model_id: "",
  temperature: 0.7,
  max_tokens: null,
  top_p: null,
  created_time: null,
  has_api_key: false,
});

const probingModels = ref(false);
const availableModels = ref<AiModelOption[]>([]);

function invalidateTest() {
  revision++;
  testing.value = false;
  probingModels.value = false;
  testResult.value = "";
}
watch([form, providerKey, activeId, canEdit], invalidateTest, { flush: "sync" });

async function testConnection() {
  if (!canEdit.value || testing.value) return;
  const { base_url, api_key, model_id } = form;
  const canUseSavedKey = Boolean(form.id && form.has_api_key);
  if (!base_url.trim() || (!api_key.trim() && !canUseSavedKey) || !model_id.trim()) {
    ElMessage.warning(t("common.aiConfig.needAll"));
    return;
  }
  const current = revision;
  testing.value = true;
  testResult.value = "";
  try {
    const { data } = await AiChatAPI.testModelConnection({
      base_url,
      api_key,
      model_id,
      ...(form.id ? { config_id: form.id } : {}),
    });
    if (current !== revision) return;
    testResult.value =
      data.code === 0 && data.data?.ok
        ? t("common.aiConfig.connected", { ms: data.data.latency_ms })
        : t("common.aiConfig.testFailed");
  } catch {
    if (current === revision) testResult.value = t("common.aiConfig.testFailed");
  } finally {
    if (current === revision) testing.value = false;
  }
}

async function refreshReadiness() {
  const current = ++readinessRevision;
  readiness.value = undefined;
  try {
    const { data } = await AiChatAPI.getReadiness();
    if (current === readinessRevision && data.code === 0) readiness.value = data.data;
  } catch {
    // 状态不可读时保持未知，不阻断模型配置。
  }
}

const PROVIDERS = [
  {
    key: "openai",
    label: "OpenAI",
    baseUrl: "https://api.openai.com/v1",
    models: ["gpt-4o", "gpt-4o-mini", "gpt-4.1", "gpt-4.1-mini", "o3-mini"],
  },
  {
    key: "deepseek",
    label: "DeepSeek",
    baseUrl: "https://api.deepseek.com/v1",
    models: ["deepseek-chat", "deepseek-reasoner"],
  },
  {
    key: "qwen",
    label: "通义千问",
    baseUrl: "https://dashscope.aliyuncs.com/compatible-mode/v1",
    models: ["qwen-max", "qwen-plus", "qwen-turbo", "qwen-long"],
  },
  {
    key: "moonshot",
    label: "Moonshot",
    baseUrl: "https://api.moonshot.cn/v1",
    models: ["moonshot-v1-8k", "moonshot-v1-32k", "moonshot-v1-128k"],
  },
  {
    key: "zhipu",
    label: "智谱",
    baseUrl: "https://open.bigmodel.cn/api/paas/v4",
    models: ["glm-4-plus", "glm-4-flash", "glm-4-air"],
  },
  {
    key: "ollama",
    label: "Ollama",
    baseUrl: "http://localhost:11434/v1",
    models: ["llama3.1", "llama3.2", "qwen2.5", "deepseek-r1", "mistral"],
  },
  { key: "custom", label: "自定义服务", baseUrl: "", models: [] },
] as const;

const modelOptions = computed(() => {
  const provider = PROVIDERS.find((item) => item.key === providerKey.value);
  const values = [...(provider?.models || []), ...availableModels.value.map((item) => item.id)];
  if (form.model_id) values.unshift(form.model_id);
  return [...new Set(values)];
});

const activeModelName = computed(() => {
  if (!activeId.value) return t("common.aiConfig.systemDefault");
  return (
    items.value.find((item) => item.id === activeId.value)?.name ||
    t("common.aiConfig.systemDefault")
  );
});

function providerLabel(item: AiModelConfigItem): string {
  return PROVIDERS.find((provider) => provider.baseUrl === item.base_url)?.label || "自定义服务";
}

function syncDefaultName(): void {
  if (!nameTouched.value || !form.name) {
    form.name = form.model_id;
  }
}

const rules: FormRules<ModelConfigForm> = {
  name: [{ required: true, message: t("common.aiConfig.needName"), trigger: "blur" }],
  base_url: [
    { required: true, message: t("common.aiConfig.needBaseUrl"), trigger: "blur" },
    {
      validator: (_rule, value: string, callback) => {
        if (!value) return callback();
        if (!/^https?:\/\//.test(value)) callback(new Error(t("common.aiConfig.needHttp")));
        else callback();
      },
      trigger: "blur",
    },
  ],
  api_key: [
    {
      validator: (_rule, value: string, callback) => {
        if (!String(value || "").trim() && !(form.id && form.has_api_key)) {
          callback(new Error(t("common.aiConfig.needKey")));
          return;
        }
        callback();
      },
      trigger: "blur",
    },
  ],
  model_id: [{ required: true, message: t("common.aiConfig.needModel"), trigger: "blur" }],
};

function snapshotForm(): void {
  formSnapshot.value = JSON.stringify(form);
}

function isFormDirty(): boolean {
  return view.value === "form" && JSON.stringify(form) !== formSnapshot.value;
}

const loadList = async () => {
  if (!canRead.value) return;
  const current = ++listRevision;
  void refreshReadiness();
  loading.value = true;
  try {
    const res = await AiChatAPI.getModelConfig();
    if (current !== listRevision) return;
    if (res.data?.code === 0 && res.data.data) {
      const data: AiModelConfigList = res.data.data;
      items.value = data.items || [];
      activeId.value = data.active_id;
    }
  } catch {
    if (current === listRevision) ElMessage.error(t("common.aiConfig.loadFailed"));
  } finally {
    if (current === listRevision) loading.value = false;
  }
};

const resetForm = () => {
  form.id = "";
  form.name = "";
  form.base_url = "";
  form.api_key = "";
  form.model_id = "";
  form.temperature = 0.7;
  form.max_tokens = null;
  form.top_p = null;
  form.created_time = null;
  form.has_api_key = false;
  providerKey.value = "";
  nameTouched.value = false;
  availableModels.value = [];
  formRef.value?.clearValidate();
  snapshotForm();
};

const startCreate = () => {
  resetForm();
  view.value = "form";
  void updateFormTarget();
};

const startEdit = (item: AiModelConfigItem) => {
  if (view.value === "form" && form.id === item.id) {
    void backToList();
    return;
  }
  form.id = item.id;
  form.name = item.name;
  form.base_url = item.base_url;
  form.api_key = "";
  form.model_id = item.model_id;
  form.temperature = item.temperature;
  form.max_tokens = item.max_tokens ?? null;
  form.top_p = item.top_p ?? null;
  form.created_time = item.created_time;
  form.has_api_key = item.has_api_key;
  providerKey.value =
    PROVIDERS.find((provider) => provider.baseUrl === item.base_url)?.key || "custom";
  availableModels.value = [];
  formRef.value?.clearValidate();
  snapshotForm();
  view.value = "form";
  void updateFormTarget();
};

const backToList = async () => {
  if (isFormDirty()) {
    try {
      await ElMessageBox.confirm("当前配置尚未保存，确定返回吗？", "放弃修改", {
        confirmButtonText: "放弃修改",
        cancelButtonText: "继续编辑",
        type: "warning",
      });
    } catch {
      return;
    }
  }
  resetForm();
  formTarget.value = null;
  view.value = "list";
};

const handleProviderChange = (key: string): void => {
  const provider = PROVIDERS.find((item) => item.key === key);
  if (!provider) return;
  form.base_url = provider.baseUrl;
  const firstModel = provider.models[0];
  if (firstModel && !provider.models.some((model) => model === form.model_id)) {
    form.model_id = firstModel;
    syncDefaultName();
  }
  availableModels.value = [];
};

async function fetchAvailableModels() {
  if (!canEdit.value || probingModels.value) return;
  const current = revision;
  if (!form.base_url || (!form.api_key.trim() && !(form.id && form.has_api_key))) {
    ElMessage.warning(t("common.aiConfig.needBase"));
    return;
  }
  probingModels.value = true;
  try {
    const res = await AiChatAPI.listAvailableModels({
      base_url: form.base_url,
      api_key: form.api_key,
      ...(form.id ? { config_id: form.id } : {}),
    });
    if (current !== revision) return;
    availableModels.value = res.data.data || [];
    if (!form.model_id && availableModels.value.length) {
      form.model_id = availableModels.value[0]!.id;
      syncDefaultName();
    }
    if (availableModels.value.length) {
      ElMessage.success(t("common.aiConfig.fetched", { n: availableModels.value.length }));
    } else {
      ElMessage.warning(t("common.aiConfig.noModels"));
    }
  } catch {
    // 统一错误提示由 http 层处理
  } finally {
    if (current === revision) probingModels.value = false;
  }
}

const handleSave = async () => {
  if (!formRef.value || saving.value) return;
  if (!form.name.trim()) form.name = form.model_id.trim() || "自定义模型";
  try {
    await formRef.value.validate();
  } catch {
    return;
  }
  saving.value = true;
  try {
    const payload: AiModelConfigUpdateInput = {
      name: form.name,
      base_url: form.base_url,
      model_id: form.model_id,
      temperature: form.temperature,
      max_tokens: form.max_tokens,
      top_p: form.top_p,
    };
    if (form.api_key.trim()) payload.api_key = form.api_key;
    const wasEditing = Boolean(form.id);
    const res = wasEditing
      ? await AiChatAPI.updateModelConfig(form.id, payload)
      : await AiChatAPI.createModelConfig({ ...payload, api_key: form.api_key });
    if (res.data?.code === 0) {
      const newId = form.id || res.data.data?.id;
      if (newId) await AiChatAPI.activateModelConfig(newId);
      resetForm();
      formTarget.value = null;
      view.value = "list";
      emit("changed");
      await loadList();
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

const handleActivate = async (item: AiModelConfigItem) => {
  if (!canEdit.value || item.id === activeId.value) return;
  try {
    const res = await AiChatAPI.activateModelConfig(item.id);
    if (res.data?.code === 0) {
      activeId.value = item.id;
      void refreshReadiness();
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
      void refreshReadiness();
      emit("changed");
      ElMessage.success(t("common.aiConfig.restore"));
    } else {
      ElMessage.error(res.data?.msg || t("common.aiConfig.opFailed"));
    }
  } catch {
    ElMessage.error(t("common.aiConfig.opFailed"));
  }
};

const handleDelete = async (item: AiModelConfigItem) => {
  try {
    await ElMessageBox.confirm(
      t("common.aiConfig.deleteConfirm", { name: item.name }),
      "删除模型",
      {
        confirmButtonText: "删除",
        cancelButtonText: "取消",
        type: "warning",
      }
    );
  } catch {
    return;
  }
  try {
    const res = await AiChatAPI.deleteModelConfig(item.id);
    if (res.data?.code === 0) {
      ElMessage.success(t("common.aiConfig.deleted"));
      emit("changed");
      await loadList();
    } else {
      ElMessage.error(res.data?.msg || t("common.aiConfig.deleteFailed"));
    }
  } catch {
    ElMessage.error(t("common.aiConfig.deleteFailed"));
  }
};

/**
 * 未保存时请用户确认放弃修改。返回 true 表示可以离开（并已重置表单）。
 * 内页模式下由父组件在返回对话 / 切换内页 / 切换会话前调用。
 */
async function confirmDiscard(): Promise<boolean> {
  if (!isFormDirty()) return true;
  try {
    await ElMessageBox.confirm("当前配置尚未保存，确定关闭配置中心吗？", "放弃修改", {
      confirmButtonText: "放弃修改",
      cancelButtonText: "继续编辑",
      type: "warning",
    });
  } catch {
    return false;
  }
  resetForm();
  return true;
}

function handleBeforeClose(done: () => void): void {
  void confirmDiscard().then((close) => {
    if (close) done();
  });
}

defineExpose({ confirmDiscard });

watch(
  () => (props.embedded || drawerVisible.value) && canRead.value,
  async (visible, _, onCleanup) => {
    if (!visible) return;
    let closed = false;
    onCleanup(() => {
      closed = true;
      listRevision++;
      readinessRevision++;
      invalidateTest();
      resetForm();
      formTarget.value = null;
      view.value = "list";
      items.value = [];
    });
    await loadList();
    if (!closed && canEdit.value && !items.value.length) startCreate();
  },
  { immediate: true }
);
</script>

<style scoped lang="scss">
:global(.ai-settings-dialog-body) {
  height: min(570px, calc(100vh - 180px));
  overflow: hidden;
}

.ai-settings-loading {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: var(--el-text-color-secondary);
}

.ai-list-view,
.ai-form-view {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.ai-list-view {
  gap: 12px;
}

.ai-list-head {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.ai-list-head__current {
  display: flex;
  gap: 6px;
  align-items: baseline;
}

.ai-list-head__current span {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.ai-list-head__current strong {
  font-size: 13px;
  color: var(--el-text-color-primary);
}

.ai-model-list {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 6px;
  min-height: 0;
  overflow-y: auto;
}

.ai-model-card:hover {
  background: var(--el-fill-color-lighter);
}

.ai-model-card.active {
  background: color-mix(in srgb, var(--el-color-primary) 6%, var(--el-bg-color));
  border-color: color-mix(in srgb, var(--el-color-primary) 28%, transparent);
}

.ai-model-card__dot {
  flex: 0 0 auto;
  width: 7px;
  height: 7px;
  background: var(--el-text-color-placeholder);
  border-radius: 50%;
}

.ai-model-card.active .ai-model-card__dot {
  background: var(--el-color-primary);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--el-color-primary) 12%, transparent);
}

.ai-model-card__copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.ai-model-card__copy strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  color: var(--el-text-color-primary);
  white-space: nowrap;
}

.ai-model-card__copy small {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 10px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.ai-model-card__actions {
  display: flex;
  flex: 0 0 auto;
  gap: 0;
}

.ai-model-card__actions .el-button {
  padding: 2px 4px;
  font-size: 11px;
}

.ai-list-empty {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  align-items: center;
  justify-content: center;
  color: var(--el-text-color-secondary);
}

.ai-list-empty span {
  font-size: 13px;
  color: var(--el-text-color-primary);
}

.ai-list-empty small {
  font-size: 11px;
}

.ai-list-footer {
  display: flex;
  justify-content: flex-end;
}

.ai-form-view {
  gap: 8px;
  overflow: hidden auto;
}

.ai-form-head {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  padding-bottom: 4px;
}

.ai-form-head > div {
  min-width: 0;
}

.ai-form-head h4 {
  margin: 0;
  font-size: 13px;
  color: var(--el-text-color-primary);
}

.ai-form-head p {
  margin: 3px 0 0;
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.ai-form-model {
  display: flex;
  gap: 6px;
  align-items: center;
  width: 100%;
}

.ai-form-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
  padding-top: 8px;
  margin-top: auto;
}

.ai-current-card {
  border-color: var(--el-border-color-lighter);
  border-radius: 10px;
}

.ai-list-scroll {
  flex: 1;
  min-height: 0;
}

.ai-model-card {
  cursor: pointer;
  border-color: var(--el-border-color-lighter);
  border-radius: 10px;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease;
}

.ai-model-card:hover {
  background: var(--el-fill-color-lighter);
}

.ai-model-card.active {
  background: color-mix(in srgb, var(--el-color-primary) 6%, var(--el-bg-color));
  border-color: color-mix(in srgb, var(--el-color-primary) 30%, transparent);
}

.ai-list-empty-state {
  flex: 1;
}

.ai-form-head {
  padding-bottom: 4px;
}

.ai-form-actions {
  padding-top: 8px;
  margin-top: auto;
}

.ai-model-card {
  display: block;
  width: 100%;
}

.ai-model-card__line {
  display: flex;
  width: 100%;
}

.ai-form-head {
  justify-content: flex-start;
}

.ai-list-head__current,
.ai-current-card,
.ai-form-view {
  text-align: left;
}

.ai-model-card__line {
  flex-wrap: nowrap;
  width: 100%;
  min-width: 0;
}

.ai-model-card__name {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ai-model-card__meta {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ai-model-col {
  display: flex;
  align-items: center;
  min-width: 0;
}

.ai-model-col--dot {
  justify-content: flex-end;
}

.ai-model-card__line {
  align-items: center;
}

.ai-list-scroll {
  overflow-x: hidden;
}

.ai-model-card,
.ai-model-card__line {
  overflow: hidden;
}

.ai-model-card__dot {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  width: 8px;
  height: 8px;
  font-size: 8px;
  line-height: 1;
}

.ai-model-action:hover {
  background: var(--el-fill-color-light);
}

.ai-model-action--edit:hover {
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
}

.ai-model-action--delete:hover {
  color: var(--el-color-danger);
  background: color-mix(in srgb, var(--el-color-danger) 10%, transparent);
  transform: translateY(-1px);
}

.ai-model-action--delete:active {
  transform: translateY(0);
}

:global(.ai-form-dialog-body) {
  height: auto;
  max-height: calc(100vh - 140px);
  overflow: hidden auto;
}

.ai-form-view {
  height: auto;
  overflow: visible;
}

.ai-settings {
  display: flex;
  flex-direction: column;
  gap: 16px;
  height: 100%;
  min-height: 0;
}

.ai-settings.with-form {
  height: auto;
}

.ai-settings.with-form .ai-list-view {
  flex: 0 0 auto;
  height: auto;
}

.ai-settings.with-form .ai-list-scroll {
  flex: 0 0 auto;
  max-height: 170px;
}

.ai-drawer-settings {
  height: auto;
  min-height: 100%;
  padding: 4px 2px 16px;
}

.ai-drawer-settings .ai-list-view {
  height: auto;
}

.ai-drawer-settings .ai-list-scroll {
  max-height: 260px;
}

.ai-form-slot {
  min-width: 0;
}

.ai-inline-form-card {
  margin-top: 4px;
  border-color: color-mix(in srgb, var(--el-color-primary) 22%, var(--el-border-color-lighter));
  border-radius: 10px;
}

.ai-settings.with-form .ai-list-scroll {
  max-height: none;
}

.ai-settings.with-form .ai-list-view {
  height: auto;
}

.ai-settings-actions {
  padding: 0 2px 14px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.ai-settings-actions__title {
  margin-bottom: 6px;
  font-size: 11px;
  font-weight: 650;
  color: var(--el-text-color-secondary);
  letter-spacing: 0.04em;
}

.ai-settings-actions__list {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 6px;
  align-items: center;
}
</style>
