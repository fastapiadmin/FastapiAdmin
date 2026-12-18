<template>
  <div class="chat-input" :class="{ 'chat-input--disabled': disabled }">
    <div class="input-wrapper">
      <div v-if="uploadedFiles.length > 0" class="uploaded-files">
        <div v-for="file in uploadedFiles" :key="file.id" class="file-item">
          <ElIcon class="file-icon"><FaSvgIcon icon="ri:file-text-line" /></ElIcon>
          <span class="file-name">{{ file.name }}</span>
          <ElIcon class="file-remove" @click="removeFile(file.id)"
            ><FaSvgIcon icon="ri:close-line"
          /></ElIcon>
        </div>
      </div>
      <div class="input-container">
        <div v-if="count" class="choices">
          <ElTag v-if="agentCode" closable @close="handleAgentChange('')"
            >专家 ·
            {{ agentItems.find((item) => item.code === agentCode)?.name || agentCode }}</ElTag
          >
          <ElTag
            v-for="code in skillCodes"
            :key="'skill:' + code"
            closable
            @close="
              emit(
                'update:skill-codes',
                skillCodes.filter((item) => item !== code)
              )
            "
            >技能 · {{ skillItems.find((item) => item.code === code)?.name || code }}</ElTag
          >
          <ElTag
            v-for="code in mcpServerCodes"
            :key="'mcp:' + code"
            closable
            @close="handleMcpChange(mcpServerCodes.filter((item) => item !== code))"
            >MCP · {{ mcpItems.find((item) => item.code === code)?.name || code }}</ElTag
          >
        </div>
        <ElForm>
          <ElInput
            ref="editor"
            v-model="inputMessage"
            type="textarea"
            :placeholder="placeholder"
            :disabled="sending || (disabled && isConnected)"
            :autosize="{ minRows: empty ? 3 : 1, maxRows: 6 }"
            resize="none"
            class="message-input p-0"
            :input-style="chatInputStyle"
            @keydown.enter.exact="onEnter"
          />
        </ElForm>
        <div class="input-footer">
          <div class="input-footer-left">
            <ElDropdown
              trigger="click"
              placement="top-start"
              @command="(mode: ChatMode) => emit('update:mode', mode)"
            >
              <button class="tool" type="button" aria-label="切换工作模式">
                <FaSvgIcon icon="ri:compass-3-line" />{{
                  AI_MODE_OPTIONS.find((item) => item.value === mode)?.label
                }}<ElIcon><ArrowDown /></ElIcon>
              </button>
              <template #dropdown
                ><ElDropdownMenu
                  ><ElDropdownItem
                    v-for="item in AI_MODE_OPTIONS"
                    :key="item.value"
                    :command="item.value"
                    :disabled="item.value === mode"
                    >{{ item.label }}</ElDropdownItem
                  ></ElDropdownMenu
                ></template
              >
            </ElDropdown>
            <ElPopover
              trigger="click"
              placement="top-start"
              width="min(340px, 90vw)"
              :persistent="false"
            >
              <template #reference
                ><button class="tool" type="button">
                  <FaSvgIcon icon="ri:equalizer-line" />能力{{ count ? ` · ${count}` : "" }}
                </button></template
              >
              <div class="abilities">
                <strong>对话能力</strong>
                <label>专家</label>
                <ElSelect
                  :model-value="agentCode || ''"
                  aria-label="专家"
                  filterable
                  placeholder="默认助手"
                  @update:model-value="handleAgentChange"
                >
                  <ElOption label="默认助手" value="" />
                  <ElOption
                    v-for="agent in agentItems"
                    :key="agent.code"
                    :label="agent.name"
                    :value="agent.code"
                  />
                </ElSelect>
                <label>技能</label>
                <ElSelect
                  :model-value="skillCodes"
                  aria-label="技能"
                  multiple
                  filterable
                  clearable
                  :disabled="!canUseSkills"
                  :placeholder="canUseSkills ? '添加技能' : '无选择权限'"
                  @update:model-value="emit('update:skill-codes', $event)"
                >
                  <ElOption
                    v-for="skill in skillItems"
                    :key="skill.code"
                    :label="skill.name"
                    :value="skill.code"
                  />
                </ElSelect>
                <label>MCP 连接器</label>
                <ElSelect
                  :model-value="mcpServerCodes"
                  aria-label="MCP 连接器"
                  multiple
                  filterable
                  clearable
                  :disabled="!canUseMcp"
                  :placeholder="canUseMcp ? '添加服务' : '无选择权限'"
                  @update:model-value="handleMcpChange"
                >
                  <ElOption
                    v-for="server in mcpItems"
                    :key="server.code"
                    :label="server.name"
                    :value="server.code"
                  />
                </ElSelect>
                <small>所选能力会随消息保存到本对话。专家自带的技能和连接器会一同使用。</small>
              </div>
            </ElPopover>
            <button type="button" class="tool" @click="emit('templates')">
              <FaSvgIcon icon="ri:file-list-3-line" />模板
            </button>
          </div>
          <div class="input-actions">
            <ElDropdown
              trigger="click"
              placement="top-start"
              popper-class="ai-chat-model-dropdown"
              @command="handleSelectModel"
              @visible-change="handleDropdownVisible"
            >
              <div class="model-switcher" :class="{ 'is-active': dropdownVisible }">
                <ElIcon class="model-icon"><Cpu /></ElIcon>
                <ElTooltip :content="activeModelName" placement="top">
                  <span class="model-name">
                    {{ activeModelName }}
                  </span>
                </ElTooltip>
                <ElIcon class="model-arrow" :class="{ expanded: dropdownVisible }">
                  <ArrowDown />
                </ElIcon>
              </div>
              <template #dropdown>
                <ElDropdownMenu>
                  <ElDropdownItem command="__default__" :class="{ 'is-active': !activeId }">
                    <ElIcon class="dropdown-icon"><MagicStick /></ElIcon>
                    <div class="dropdown-content">
                      <div class="dropdown-label">系统默认</div>
                      <div class="dropdown-meta">使用系统默认模型</div>
                    </div>
                    <FaStatusTag
                      v-if="!activeId"
                      type="success"
                      size="small"
                      effect="plain"
                      label="使用中"
                    />
                  </ElDropdownItem>
                  <template v-if="items.length > 0">
                    <ElDropdownItem
                      v-for="item in items"
                      :key="item.id"
                      :command="item.id"
                      :class="{ 'is-active': item.id === activeId }"
                      :disabled="switching"
                    >
                      <ElIcon class="dropdown-icon"><ChatLineSquare /></ElIcon>
                      <div class="dropdown-content">
                        <div class="dropdown-label">{{ item.name }}</div>
                        <div class="dropdown-meta">{{ item.model_id }}</div>
                      </div>
                      <FaStatusTag
                        v-if="item.id === activeId"
                        type="success"
                        size="small"
                        effect="plain"
                        label="使用中"
                      />
                    </ElDropdownItem>
                  </template>
                  <ElDropdownItem v-if="items.length === 0" disabled>
                    <span class="dropdown-empty">暂未配置模型，请到"设置 → 配置中心"添加</span>
                  </ElDropdownItem>
                  <ElDropdownItem command="__custom__" divided>
                    <ElIcon class="dropdown-icon"><Setting /></ElIcon>
                    <span class="dropdown-label">自定义</span>
                  </ElDropdownItem>
                </ElDropdownMenu>
              </template>
            </ElDropdown>
            <FaUploadBase
              :auto-upload="false"
              :show-file-list="false"
              :on-change="handleFileChange"
              :accept="acceptTypes"
              :multiple="true"
            >
              <ElButton :icon="Paperclip" class="upload-btn" circle aria-label="上传附件" />
            </FaUploadBase>
            <ElButton
              v-if="sending"
              class="send-button"
              type="danger"
              circle
              title="停止生成"
              aria-label="停止生成"
              @click="handleStop"
            >
              <ElIcon><VideoPause /></ElIcon>
            </ElButton>
            <ElButton
              v-else
              :disabled="(!inputMessage.trim() && uploadedFiles.length === 0) || disabled"
              class="send-button"
              type="primary"
              circle
              aria-label="发送消息"
              @click="handleSend"
            >
              <ElIcon><Promotion /></ElIcon>
            </ElButton>
          </div>
        </div>
      </div>
      <div class="input-hint">
        <span>按 Enter 发送消息，Shift + Enter 换行</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { CSSProperties } from "vue";
import { ElMessage } from "element-plus";
import {
  Promotion,
  Paperclip,
  VideoPause,
  Cpu,
  ArrowDown,
  ChatLineSquare,
  MagicStick,
  Setting,
} from "@element-plus/icons-vue";
import type { UploadFile } from "element-plus";
import type { ChatMode, UploadedFile } from "../types";
import AiChatAPI, {
  type AiModelConfigItem,
  type AiModelConfigList,
} from "@/api/module_task/ai/chat";
import { AI_MODE_OPTIONS } from "../templates";
import ManagementAPI, {
  type AiSkill,
  type AiAgent,
  type AiMcpServer,
} from "@/api/module_task/ai/management";
import { useAuth } from "@/hooks/core/useAuth";

interface Props {
  disabled?: boolean;
  sending?: boolean;
  isConnected?: boolean;
  empty?: boolean;
  skillCodes: string[];
  mode: ChatMode;
  agentCode?: string | null;
  mcpServerCodes?: string[];
}

interface Emits {
  (e: "templates"): void;
  (e: "update:skill-codes", value: string[]): void;
  (e: "send", message: string, files?: UploadedFile[]): void;
  (e: "stop"): void;
  (e: "model-changed"): void;
  (e: "open-config"): void;
  (e: "update:mode", value: ChatMode): void;
  (e: "update:agent-code", value: string | null): void;
  (e: "update:mcp-server-codes", value: string[]): void;
}

const props = withDefaults(defineProps<Props>(), {
  disabled: false,
  sending: false,
  isConnected: true,
  agentCode: null,
  mcpServerCodes: () => [],
});

const emit = defineEmits<Emits>();

// ============ 模型选择器 ============ //
const dropdownVisible = ref(false);
const items = ref<AiModelConfigItem[]>([]);
const activeId = ref<string | null>(null);
const switching = ref(false);

const activeModelName = computed(() => {
  if (!activeId.value) return "系统默认";
  const item = items.value.find((i) => i.id === activeId.value);
  return item?.name || "系统默认";
});

const loadModels = async () => {
  try {
    const res = await AiChatAPI.getModelConfig();
    if (res.data?.code === 0 && res.data.data) {
      const data: AiModelConfigList = res.data.data;
      items.value = data.items || [];
      activeId.value = data.active_id;
    }
  } catch {
    /* 静默失败 */
  }
};

const handleDropdownVisible = (visible: boolean) => {
  dropdownVisible.value = visible;
  if (visible) loadModels();
};

const handleSelectModel = async (command: string) => {
  dropdownVisible.value = false;
  if (command === "__custom__") {
    emit("open-config");
    return;
  }
  if (command === activeId.value) return;
  switching.value = true;
  try {
    const res = await AiChatAPI.activateModelConfig(command === "__default__" ? "" : command);
    if (res.data?.code === 0) {
      activeId.value = command === "__default__" ? null : command;
      const newName =
        command === "__default__" ? "系统默认" : items.value.find((i) => i.id === command)?.name;
      ElMessage.success(`已切换到：${newName}`);
      emit("model-changed");
    } else {
      ElMessage.error(res.data?.msg || "切换失败");
    }
  } catch {
    ElMessage.error("切换模型失败");
  } finally {
    switching.value = false;
  }
};

const { hasAuth } = useAuth();
const agentItems = ref<AiAgent[]>([]);
const canUseAgents = computed(() => hasAuth("module_task:ai:agent:query"));

const loadAgents = async () => {
  if (!canUseAgents.value) return;
  try {
    const res = await ManagementAPI.listAgents({ page_no: 1, page_size: 50, status: 0 });
    agentItems.value = (res.data.data?.items || []).filter(
      (item) => item.status === 0 && (!item.visibility || item.visibility === "public")
    );
  } catch {
    agentItems.value = [];
  }
};

function handleAgentChange(value: string) {
  emit("update:agent-code", value || null);
}

const editor = ref<{ focus: () => void }>();
const count = computed(
  () => Number(Boolean(props.agentCode)) + props.skillCodes.length + props.mcpServerCodes.length
);
const skillItems = ref<AiSkill[]>([]);
const canUseSkills = computed(() => hasAuth("module_task:ai:skill:query"));
async function loadSkills() {
  if (!canUseSkills.value) return;
  try {
    const res = await ManagementAPI.listSkills({ page_no: 1, page_size: 100, status: 0 });
    skillItems.value = (res.data.data?.items || []).filter((item) => item.status === 0);
  } catch {
    skillItems.value = [];
  }
}
const mcpItems = ref<AiMcpServer[]>([]);
const canUseMcp = computed(() => hasAuth("module_task:ai:mcp:query"));

const loadMcpServers = async () => {
  if (!canUseMcp.value) return;
  try {
    const res = await ManagementAPI.listMcpServers({ page_no: 1, page_size: 100, status: 0 });
    mcpItems.value = (res.data.data?.items || []).filter((item) => item.status === 0);
  } catch {
    mcpItems.value = [];
  }
};

function handleMcpChange(value: string[]) {
  emit("update:mcp-server-codes", value || []);
}

onMounted(() => {
  void loadModels();
  void loadAgents();
  void loadMcpServers();
  void loadSkills();
});

const inputMessage = ref("");
const uploadedFiles = ref<UploadedFile[]>([]);

const acceptTypes = computed(() => {
  return ".pdf,.doc,.docx,.txt,.jpg,.jpeg,.png,.gif,.mp3,.wav,.mp4,.avi,.mov";
});

const placeholder = computed(() => {
  return props.isConnected ? "描述你的问题或任务…" : "正在离线，可先写下问题…";
});

const handleFileChange = (uploadFile: UploadFile) => {
  const file = uploadFile.raw;
  if (!file) return;

  const maxSize = 10 * 1024 * 1024;
  if (file.size > maxSize) {
    alert("文件大小不能超过10MB");
    return;
  }

  const uploadedFile: UploadedFile = {
    id: Date.now().toString() + Math.random().toString(36).substr(2),
    name: file.name,
    size: file.size,
    type: file.type,
    file,
  };

  uploadedFiles.value.push(uploadedFile);
};

const removeFile = (id: string) => {
  const index = uploadedFiles.value.findIndex((f) => f.id === id);
  if (index > -1) {
    uploadedFiles.value.splice(index, 1);
  }
};

const handleSend = () => {
  const message = inputMessage.value.trim();
  if ((!message && uploadedFiles.value.length === 0) || props.disabled || props.sending) {
    return;
  }
  emit("send", message, uploadedFiles.value.length > 0 ? [...uploadedFiles.value] : undefined);
};

const handleStop = () => {
  if (!props.sending) return;
  emit("stop");
};

function onEnter(event: Event) {
  if (!(event instanceof KeyboardEvent)) return;
  if (event.isComposing || event.keyCode === 229) return;
  event.preventDefault();
  handleSend();
}

defineExpose({
  refresh: loadModels,
  reset() {
    inputMessage.value = "";
    uploadedFiles.value = [];
  },
  setInput(value: string) {
    inputMessage.value = inputMessage.value.trim() ? `${inputMessage.value}\n${value}` : value;
    nextTick(() => editor.value?.focus());
  },
});
const chatInputStyle: CSSProperties = {
  padding: "0",
  lineHeight: "1.6",
  color: "var(--el-text-color-primary)",
  resize: "none",
  background: "transparent",
  border: "none",
  boxShadow: "none",
  scrollbarWidth: "none",
};
</script>

<style lang="scss" scoped>
.chat-input {
  .input-wrapper {
    max-width: 920px;
    padding: 20px;
    margin: 0 auto;

    @media (width <= 640px) {
      padding: 12px 16px;
    }

    .uploaded-files {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 12px;

      .file-item {
        display: flex;
        gap: 6px;
        align-items: center;
        padding: 8px 14px;
        font-size: 13px;
        background: var(--el-fill-color-light);
        border: 1px solid var(--el-border-color-light);
        border-radius: 8px;
        transition:
          background-color 0.2s ease,
          border-color 0.2s ease,
          color 0.2s ease,
          box-shadow 0.2s ease,
          transform 0.2s ease;

        &:hover {
          background: var(--el-color-primary-light-9);
          border-color: var(--el-color-primary-light-7);
        }

        .file-icon {
          font-size: 16px;
          color: var(--el-color-primary);
        }

        .file-name {
          max-width: 180px;
          overflow: hidden;
          text-overflow: ellipsis;
          font-size: 13px;
          white-space: nowrap;

          @media (width <= 640px) {
            max-width: 120px;
            font-size: 12px;
          }
        }

        .file-remove {
          font-size: 14px;
          color: var(--el-text-color-secondary);
          cursor: pointer;
          transition: color 0.2s ease;

          &:hover {
            color: var(--el-color-danger);
          }
        }
      }
    }

    .input-container {
      display: flex;
      flex-direction: column;
      gap: 12px;
      padding: 16px;
      background: var(--el-bg-color-overlay);
      border: 1px solid var(--el-border-color-light);
      border-radius: 20px;
      box-shadow: var(--el-box-shadow-light);
      transition:
        border-color 0.2s ease,
        box-shadow 0.2s ease,
        transform 0.2s ease;

      &:hover {
        border-color: var(--el-color-primary);
        box-shadow: var(--el-box-shadow);
      }

      &:focus-within {
        border-color: var(--el-color-primary);
        box-shadow: 0 0 0 1px var(--el-color-primary);
      }

      .message-input {
        flex: 1;
        min-width: 0;
      }

      .input-footer {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding-top: 8px;

        flex-wrap: wrap;
        gap: 8px;
        .input-footer-left {
          display: flex;
          flex-wrap: wrap;
          gap: 8px;
          align-items: center;
        }

        .model-switcher {
          display: flex;
          gap: 6px;
          align-items: center;
          height: 30px;
          padding: 0 10px;
          font-size: 13px;
          color: var(--el-text-color-regular);
          cursor: pointer;
          background: var(--el-fill-color-blank);
          border: 1px solid var(--el-border-color-light);
          border-radius: 6px;
          transition:
            background-color 0.2s,
            border-color 0.2s,
            color 0.2s,
            box-shadow 0.2s,
            transform 0.2s;

          &:hover {
            color: var(--el-color-primary);
            background: var(--el-color-primary-light-9);
            border-color: var(--el-color-primary-light-5);
          }

          &.is-active {
            color: var(--el-color-primary);
            background: var(--el-color-primary-light-9);
            border-color: var(--el-color-primary);
          }

          .model-icon {
            font-size: 14px;
          }

          .model-name {
            max-width: 120px;
            overflow: hidden;
            text-overflow: ellipsis;
            font-weight: 500;
            white-space: nowrap;

            @media (width <= 640px) {
              max-width: 80px;
            }
          }

          .model-arrow {
            font-size: 12px;
            transition: transform 0.2s;

            &.expanded {
              transform: rotate(180deg);
            }
          }
        }

        .input-actions {
          margin-left: auto;
          display: flex;
          gap: 10px;
          align-items: center;

          .upload-btn {
            font-size: 18px;
            color: var(--el-text-color-secondary);
            transition:
              background-color 0.2s ease,
              border-color 0.2s ease,
              color 0.2s ease,
              box-shadow 0.2s ease,
              transform 0.2s ease;

            &:hover {
              color: var(--el-color-primary);
              transform: scale(1.05);
            }
          }

          .send-button {
            flex-shrink: 0;
            border-radius: 50%;
            box-shadow: var(--el-box-shadow-light);
            transition:
              background-color 0.2s ease,
              border-color 0.2s ease,
              color 0.2s ease,
              box-shadow 0.2s ease,
              transform 0.2s ease;

            &:hover {
              box-shadow: var(--el-box-shadow);
              transform: translateY(-1px);
            }

            &:active {
              transform: translateY(0);
            }
          }
        }
      }
    }

    .input-hint {
      margin-top: 12px;
      font-size: 12px;
      font-weight: 400;
      color: var(--el-text-color-secondary);
      text-align: center;
      letter-spacing: 0.5px;
    }
  }
}
.abilities {
  display: grid;
  gap: 8px;
  max-height: 55vh;
  overflow: auto;
  padding: 4px;
  grid-template-columns: minmax(0, 1fr);
  small {
    color: var(--el-text-color-secondary);
    line-height: 1.6;
  }
}
.choices {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  max-height: 90px;
  overflow: auto;
}
.tool {
  display: inline-flex;
  gap: 5px;
  align-items: center;
  font-size: 13px;
  padding: 6px;
  color: var(--el-text-color-regular);
  background: transparent;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  &:hover {
    color: var(--el-color-primary);
    background: var(--el-fill-color-light);
  }
}
</style>

<style lang="scss">
/* 例外：popper 被 teleport，必须通过 popper-class 限定作用域 */
.ai-chat-model-dropdown {
  min-width: 240px;
  max-width: calc(100vw - 20px);

  @media (width <= 640px) {
    width: 90vw;
    min-width: 200px;
  }

  .el-dropdown-menu__item {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 8px 12px;

    &.is-active {
      color: var(--el-color-primary);
      background: var(--el-color-primary-light-9);
    }

    .dropdown-icon {
      flex-shrink: 0;
      font-size: 14px;
    }

    .dropdown-content {
      flex: 1;
      min-width: 0;
    }

    .dropdown-label {
      font-size: 14px;
      font-weight: 500;
    }

    .dropdown-meta {
      max-width: 160px;
      overflow: hidden;
      text-overflow: ellipsis;
      font-size: 12px;
      color: var(--el-text-color-secondary);
      white-space: nowrap;
    }

    .dropdown-empty {
      font-size: 13px;
      color: var(--el-text-color-secondary);
    }

    .el-tag {
      flex-shrink: 0;
      margin-left: auto;
    }
  }
}
</style>
