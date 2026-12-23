<template>
  <aside class="orch-config">
    <div class="orch-panel-head">
      <div>
        <strong>节点配置</strong>
        <span>{{ nodeTypeLabel(nodeModel.data.kind) }}</span>
      </div>
      <div class="orch-config__head-actions">
        <ElButton
          v-if="nodeModel && !['start', 'end'].includes(nodeModel.data.kind)"
          link
          type="danger"
          :icon="Delete"
          @click="emit('remove')"
        >
          删除节点
        </ElButton>
        <ElButton link :icon="Close" title="收起配置" @click="emit('close')" />
      </div>
    </div>

    <ElScrollbar class="orch-config__scroll">
      <div class="orch-config__node">
        <span class="orch-config__icon" :class="`is-${nodeModel.data.kind}`">
          <FaSvgIcon :icon="nodeIcon(nodeModel.data)" />
        </span>
        <div>
          <strong>{{ nodeModel.data.label }}</strong>
          <span>{{ nodeModel.data.handlerLabel || nodeTypeLabel(nodeModel.data.kind) }}</span>
        </div>
      </div>

      <ElForm label-position="top" size="small" class="orch-config__form">
        <ElFormItem label="节点名称" required>
          <ElInput v-model="nodeModel.data.label" :maxlength="64" />
        </ElFormItem>

        <div v-if="configHint" class="orch-node-hint" :class="`is-${configHint.tone}`" role="note">
          <FaSvgIcon class="orch-node-hint__icon" icon="ri:information-line" />
          <div class="orch-node-hint__body">
            <strong>{{ configHint.title }}</strong>
            <p>{{ configHint.description }}</p>
          </div>
        </div>

        <template v-if="nodeModel.data.kind === 'handler'">
          <ElFormItem label="内置任务">
            <div class="orch-handler-card">
              <FaSvgIcon :icon="nodeIcon(nodeModel.data)" />
              <div>
                <strong>{{ nodeModel.data.handlerLabel || nodeModel.data.handler }}</strong>
                <span>{{ spec?.description || "内置处理器" }}</span>
              </div>
            </div>
          </ElFormItem>
          <template v-for="param in spec?.params || []" :key="param.name">
            <ElFormItem :label="param.label" :required="param.required">
              <ElInputNumber
                v-if="param.type === 'int' || param.type === 'float'"
                :model-value="paramNumber(param.name)"
                :min="param.minimum ?? undefined"
                :max="param.maximum ?? undefined"
                :precision="param.type === 'int' ? 0 : 2"
                :controls="false"
                class="w-full"
                @update:model-value="(value: number | undefined) => setParam(param.name, value)"
              />
              <ElSwitch
                v-else-if="param.type === 'bool'"
                :model-value="paramBoolean(param.name)"
                @update:model-value="
                  (value: string | number | boolean) => setParam(param.name, Boolean(value))
                "
              />
              <ElInput
                v-else-if="param.type === 'json'"
                :model-value="paramJson(param.name)"
                type="textarea"
                :rows="3"
                :placeholder="param.description || 'JSON 对象'"
                @update:model-value="(value: string) => setParam(param.name, value)"
              />
              <ElInput
                v-else
                :model-value="paramText(param.name)"
                :type="['body', 'message'].includes(param.name) ? 'textarea' : 'text'"
                :rows="3"
                :placeholder="param.description || param.label"
                @update:model-value="(value: string) => setParam(param.name, value)"
              />
              <div v-if="param.description" class="orch-field-tip">
                {{ param.description }}
              </div>
            </ElFormItem>
          </template>
          <ElFormItem label="节点说明">
            <ElInput
              v-model="nodeModel.data.description"
              type="textarea"
              :rows="2"
              :maxlength="200"
              placeholder="可选，仅画布展示"
            />
          </ElFormItem>
        </template>

        <template v-else-if="nodeModel.data.kind === 'condition'">
          <ElFormItem label="判断字段" required>
            <ElInput
              :model-value="condition?.field || ''"
              placeholder="如 status / body.id"
              @update:model-value="(value: string) => patchCondition('field', value)"
            />
          </ElFormItem>
          <ElFormItem label="运算符">
            <ElSelect
              :model-value="condition?.operator || 'eq'"
              class="w-full"
              @update:model-value="(value: string) => patchCondition('operator', value)"
            >
              <ElOption
                v-for="(label, value) in OPERATORS"
                :key="value"
                :label="label"
                :value="value"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="比较值" required>
            <ElInput
              :model-value="String(condition?.value ?? '')"
              placeholder="比较值"
              @update:model-value="(value: string) => patchCondition('value', value)"
            />
          </ElFormItem>
        </template>

        <template v-else-if="nodeModel.data.kind === 'approval'">
          <ElFormItem label="审批超时（秒）">
            <ElInputNumber
              :model-value="Number(nodeModel.data.params?.timeout_seconds ?? 3600)"
              :min="1"
              :max="86400"
              :controls="false"
              class="w-full"
              @update:model-value="
                (value: number | undefined) => setParam('timeout_seconds', value ?? 3600)
              "
            />
          </ElFormItem>
          <ElFormItem label="审批说明">
            <ElInput
              v-model="nodeModel.data.description"
              type="textarea"
              :rows="3"
              :maxlength="500"
              placeholder="告诉审批人需要确认什么"
            />
          </ElFormItem>
        </template>

        <template v-else>
          <ElFormItem label="节点说明">
            <ElInput
              v-model="nodeModel.data.description"
              type="textarea"
              :rows="2"
              :maxlength="200"
              placeholder="可选"
            />
          </ElFormItem>
        </template>
      </ElForm>
    </ElScrollbar>
  </aside>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { Close, Delete } from "@element-plus/icons-vue";
import type { ConditionConfig, HandlerSpec } from "@/api/module_task/orchestration";
import type { OrchNode } from "./types";
import { OPERATORS, nodeTypeLabel } from "./helpers";
import { nodeIcon } from "./icons";

defineOptions({ name: "OrchestrationNodeConfig" });

const props = defineProps<{
  node: OrchNode;
  spec?: HandlerSpec;
}>();

const emit = defineEmits<{ remove: []; close: [] }>();

const nodeModel = computed(() => props.node);
const condition = computed(() => nodeModel.value.data.condition || null);

const configHint = computed(() => {
  const kind = nodeModel.value.data.kind;
  if (kind === "start") {
    return {
      tone: "success",
      title: "手动触发入口",
      description: "保存后点击右上角「运行」即可从该节点开始执行。",
    };
  }
  if (kind === "end") {
    return {
      tone: "muted",
      title: "流程结束",
      description: "所有到达该节点的分支都会在这里结束。",
    };
  }
  if (kind === "condition") {
    return {
      tone: "info",
      title: "按上一步的输出判断",
      description:
        "例如上一步返回 { status: 200 }，字段填 status，比较值填 200。条件节点有「是 / 否」两个出口。",
    };
  }
  if (kind === "approval") {
    return {
      tone: "warning",
      title: "人工审批",
      description: "运行到该节点会暂停，审批人通过后继续；超时或拒绝会使本次运行失败。",
    };
  }
  return null;
});

function patchCondition(key: keyof ConditionConfig, value: unknown) {
  nodeModel.value.data.condition = {
    ...(nodeModel.value.data.condition || { field: "", operator: "eq", value: "" }),
    [key]: value,
  };
}

function paramText(name: string) {
  const value = nodeModel.value.data.params?.[name];
  return value === undefined || value === null ? "" : String(value);
}

function paramNumber(name: string) {
  const value = Number(nodeModel.value.data.params?.[name]);
  return Number.isFinite(value) ? value : undefined;
}

function paramBoolean(name: string) {
  return Boolean(nodeModel.value.data.params?.[name]);
}

function paramJson(name: string) {
  const value = nodeModel.value.data.params?.[name];
  if (value === undefined || value === null || value === "") return "";
  if (typeof value === "string") return value;
  return JSON.stringify(value, null, 2);
}

function setParam(name: string, value: unknown) {
  nodeModel.value.data.params = { ...(nodeModel.value.data.params || {}), [name]: value };
}
</script>

<style scoped lang="scss">
.orch-config {
  display: flex;
  flex: none;
  flex-direction: column;
  width: 330px;
  min-height: 0;
  padding: 12px;
  background: var(--fa-surface);
  border-radius: 14px;
}

.orch-panel-head {
  display: flex;
  flex: none;
  gap: 8px;
  align-items: flex-start;
  justify-content: space-between;
  padding-bottom: 10px;
  margin-bottom: 10px;
  border-bottom: 1px solid var(--fa-border);
}

.orch-panel-head strong {
  display: block;
  font-size: 13px;
  font-weight: 650;
  color: var(--fa-text-1);
}

.orch-panel-head span {
  display: block;
  margin-top: 2px;
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.orch-config {
  display: flex;
  flex: none;
  flex-direction: column;
  min-height: 0;
  padding: 12px;
  background: var(--fa-surface);
  border-radius: 14px;
}

.orch-palette {
  width: 264px;
}

.orch-config {
  width: 330px;
}

.orch-panel-head {
  display: flex;
  flex: none;
  gap: 8px;
  align-items: flex-start;
  justify-content: space-between;
  padding-bottom: 10px;
  margin-bottom: 10px;
  border-bottom: 1px solid var(--fa-border);
}

.orch-panel-head strong {
  display: block;
  font-size: 13px;
  font-weight: 650;
  color: var(--fa-text-1);
}

.orch-panel-head span {
  display: block;
  margin-top: 2px;
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.orch-palette__search {
  width: 106px;
}

.orch-config__head-actions {
  display: flex;
  flex: none;
  gap: 2px;
  align-items: center;
}

.orch-palette__scroll,
.orch-config__scroll {
  flex: 1;
  min-height: 0;
}

.orch-palette__group {
  margin-bottom: 12px;
}

.orch-palette__title {
  margin: 2px 2px 6px;
  font-size: 10px;
  font-weight: 650;
  color: var(--fa-text-3);
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

.orch-palette__item {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 8px 9px;
  margin-bottom: 6px;
  cursor: grab;
  background: var(--fa-surface);
  border: 1px solid var(--fa-border);
  border-radius: 9px;
  transition: border-color 0.16s ease;
}

.orch-palette__item:hover {
  border-color: color-mix(in srgb, var(--el-color-primary) 32%, transparent);
}

.orch-palette__item:active {
  cursor: grabbing;
}

.orch-palette__item.is-disabled {
  cursor: not-allowed;
  opacity: 0.42;
  transform: none;
}

.orch-palette__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 28px;
  height: 28px;
  font-size: 14px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 8px;
}

.orch-palette__item.is-start .orch-palette__icon {
  color: var(--el-color-success);
  background: color-mix(in srgb, var(--el-color-success) 10%, transparent);
}

.orch-palette__item.is-condition .orch-palette__icon {
  color: var(--el-color-warning);
  background: color-mix(in srgb, var(--el-color-warning) 10%, transparent);
}

.orch-palette__item.is-end .orch-palette__icon {
  color: var(--fa-text-2);
  background: var(--fa-surface-2);
}

.orch-palette__copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.orch-palette__copy strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  font-weight: 600;
  color: var(--fa-text-1);
  white-space: nowrap;
}

.orch-palette__copy em {
  margin-top: 1px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 10px;
  font-style: normal;
  color: var(--fa-text-3);
  white-space: nowrap;
}

.orch-palette__grip {
  flex: none;
  font-size: 13px;
  color: var(--fa-text-3);
  opacity: 0;
  transition: opacity 0.16s ease;
}

.orch-palette__item:hover .orch-palette__grip {
  opacity: 1;
}

.orch-palette__tip {
  padding: 9px 10px;
  margin: 10px 0 0;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--fa-text-3);
  background: var(--fa-surface-2);
  border: 1px dashed var(--fa-border);
  border-radius: 8px;
}

.orch-canvas {
  position: relative;
  flex: 1;
  min-width: 0;
  overflow: hidden;
  background: var(--fa-surface-2);
  border-radius: 14px;
}

.orch-flow__canvas {
  width: 100%;
  height: 100%;
}

.orch-canvas__meta {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 5px 10px;
  font-size: 10.5px;
  color: var(--fa-text-2);
  background: var(--fa-surface);
  border: 1px solid var(--fa-border);
  border-radius: 999px;
}

.orch-canvas__meta strong {
  font-size: 11.5px;
  color: var(--fa-text-1);
}

.orch-canvas__meta i {
  width: 1px;
  height: 10px;
  background: var(--fa-border);
}

.orch-canvas__meta .is-success {
  color: var(--el-color-success);
}

.orch-canvas__meta .is-danger {
  color: var(--el-color-danger);
}

.orch-canvas__hint {
  display: flex;
  gap: 5px;
  align-items: center;
  padding: 4px 9px;
  font-size: 10px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border: 1px solid color-mix(in srgb, var(--el-color-primary) 22%, transparent);
  border-radius: 999px;
}

.orch-canvas__empty {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  gap: 7px;
  align-items: center;
  justify-content: center;
  color: var(--fa-text-3);
  pointer-events: none;
}

.orch-canvas__empty > span {
  display: grid;
  place-items: center;
  width: 54px;
  height: 54px;
  margin-bottom: 3px;
  font-size: 26px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 16px;
}

.orch-canvas__empty strong {
  font-size: 14px;
  color: var(--fa-text-2);
}

.orch-canvas__empty p {
  margin: 0;
  font-size: 11.5px;
}

.orch-config__node {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 10px;
  margin-bottom: 12px;
  background: var(--fa-surface-2);
  border: 1px solid var(--fa-border);
  border-radius: 10px;
}

.orch-config__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 34px;
  height: 34px;
  font-size: 17px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 9px;
}

.orch-config__icon.is-start {
  color: var(--el-color-success);
  background: color-mix(in srgb, var(--el-color-success) 10%, transparent);
}

.orch-config__icon.is-condition,
.orch-config__icon.is-approval {
  color: var(--el-color-warning);
  background: color-mix(in srgb, var(--el-color-warning) 10%, transparent);
}

.orch-config__icon.is-end {
  color: var(--fa-text-2);
  background: var(--fa-surface-2);
}

.orch-config__node > div {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.orch-config__node strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 13px;
  font-weight: 650;
  color: var(--fa-text-1);
  white-space: nowrap;
}

.orch-config__node span {
  margin-top: 2px;
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.orch-config__form {
  padding: 0 2px;
}

.orch-node-hint {
  --hint-tone: var(--el-color-primary);

  display: flex;
  gap: 8px;
  align-items: flex-start;
  padding: 8px 10px;
  margin-bottom: 12px;
  font-size: 11px;
  line-height: 1.55;
  color: var(--fa-text-2);
  background: var(--fa-surface-2);
  border-radius: 9px;
}

.orch-node-hint.is-success {
  --hint-tone: var(--el-color-success);
}

.orch-node-hint.is-info {
  --hint-tone: var(--el-color-primary);
}

.orch-node-hint.is-warning {
  --hint-tone: var(--el-color-warning);
}

.orch-node-hint.is-muted {
  --hint-tone: var(--fa-text-3);
}

.orch-node-hint__icon {
  flex: none;
  margin-top: 2px;
  font-size: 13px;
  color: var(--hint-tone);
}

.orch-node-hint__body {
  min-width: 0;
}

.orch-node-hint__body strong {
  display: block;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--fa-text-1);
}

.orch-node-hint__body p {
  margin: 2px 0 0;
}

.orch-handler-card {
  display: flex;
  gap: 9px;
  align-items: center;
  width: 100%;
  padding: 9px 10px;
  background: var(--fa-surface);
  border: 1px solid var(--fa-border);
  border-radius: 9px;
}

.orch-handler-card > svg {
  flex: none;
  font-size: 18px;
  color: var(--el-color-primary);
}

.orch-handler-card > div {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.orch-handler-card strong {
  font-size: 12px;
  color: var(--fa-text-1);
}

.orch-handler-card span {
  margin-top: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 10.5px;
  color: var(--fa-text-3);
}

.orch-field-tip {
  margin-top: 4px;
  font-size: 10.5px;
  line-height: 1.5;
  color: var(--fa-text-3);
}
</style>
