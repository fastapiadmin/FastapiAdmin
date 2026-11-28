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
                style="width: 100%"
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
          <ElAlert
            type="info"
            :closable="false"
            show-icon
            title="从上一个任务的输出里取值"
            description="例如上一个任务返回 { status: 200 }，字段填 status，比较值填 200。条件节点有「是/否」两个出口。"
          />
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
              style="width: 100%"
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

        <template v-else>
          <ElAlert
            :type="nodeModel.data.kind === 'start' ? 'success' : 'info'"
            :closable="false"
            show-icon
            :title="nodeModel.data.kind === 'start' ? '手动触发入口' : '流程结束'"
            :description="
              nodeModel.data.kind === 'start'
                ? '保存后点击右上角「运行」即可从该节点开始执行。'
                : '所有到达该节点的分支都会在这里结束。'
            "
          />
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
  background: #fff;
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
  border-bottom: 1px solid #eef2f7;
}

.orch-panel-head strong {
  display: block;
  font-size: 13px;
  font-weight: 650;
  color: #0f172a;
}

.orch-panel-head span {
  display: block;
  margin-top: 2px;
  font-size: 10.5px;
  color: #94a3b8;
}

.orch-config {
  display: flex;
  flex: none;
  flex-direction: column;
  min-height: 0;
  padding: 12px;
  background: #fff;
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
  border-bottom: 1px solid #eef2f7;
}

.orch-panel-head strong {
  display: block;
  font-size: 13px;
  font-weight: 650;
  color: #0f172a;
}

.orch-panel-head span {
  display: block;
  margin-top: 2px;
  font-size: 10.5px;
  color: #94a3b8;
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
  color: #94a3b8;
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
  background: #fff;
  border: 1px solid #e7ebf3;
  border-radius: 9px;
  transition: border-color 0.16s ease;
}

.orch-palette__item:hover {
  border-color: #c7d2fe;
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
  color: #4f46e5;
  background: #eef2ff;
  border-radius: 8px;
}

.orch-palette__item.is-start .orch-palette__icon {
  color: #059669;
  background: #ecfdf5;
}

.orch-palette__item.is-condition .orch-palette__icon {
  color: #d97706;
  background: #fffbeb;
}

.orch-palette__item.is-end .orch-palette__icon {
  color: #475569;
  background: #f1f5f9;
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
  color: #1e293b;
  white-space: nowrap;
}

.orch-palette__copy em {
  margin-top: 1px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 10px;
  font-style: normal;
  color: #94a3b8;
  white-space: nowrap;
}

.orch-palette__grip {
  flex: none;
  font-size: 13px;
  color: #cbd5e1;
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
  color: #94a3b8;
  background: #f8fafc;
  border: 1px dashed #e2e8f0;
  border-radius: 8px;
}

.orch-canvas {
  position: relative;
  flex: 1;
  min-width: 0;
  overflow: hidden;
  background: #fbfcff;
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
  color: #64748b;
  background: #fff;
  border: 1px solid #e7ebf3;
  border-radius: 999px;
}

.orch-canvas__meta strong {
  font-size: 11.5px;
  color: #0f172a;
}

.orch-canvas__meta i {
  width: 1px;
  height: 10px;
  background: #e2e8f0;
}

.orch-canvas__meta .is-success {
  color: #059669;
}

.orch-canvas__meta .is-danger {
  color: #dc2626;
}

.orch-canvas__hint {
  display: flex;
  gap: 5px;
  align-items: center;
  padding: 4px 9px;
  font-size: 10px;
  color: #6366f1;
  background: #eef2ff;
  border: 1px solid #e0e7ff;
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
  color: #94a3b8;
  pointer-events: none;
}

.orch-canvas__empty > span {
  display: grid;
  place-items: center;
  width: 54px;
  height: 54px;
  margin-bottom: 3px;
  font-size: 26px;
  color: #6366f1;
  background: #eef2ff;
  border-radius: 16px;
}

.orch-canvas__empty strong {
  font-size: 14px;
  color: #475569;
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
  background: #f8fafc;
  border: 1px solid #eef2f7;
  border-radius: 10px;
}

.orch-config__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 34px;
  height: 34px;
  font-size: 17px;
  color: #4f46e5;
  background: #eef2ff;
  border-radius: 9px;
}

.orch-config__icon.is-start {
  color: #059669;
  background: #ecfdf5;
}

.orch-config__icon.is-condition {
  color: #d97706;
  background: #fffbeb;
}

.orch-config__icon.is-end {
  color: #475569;
  background: #f1f5f9;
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
  color: #0f172a;
  white-space: nowrap;
}

.orch-config__node span {
  margin-top: 2px;
  font-size: 10.5px;
  color: #94a3b8;
}

.orch-config__form {
  padding: 0 2px;
}

.orch-config__form :deep(.el-form-item) {
  margin-bottom: 14px;
}

.orch-config__form :deep(.el-form-item__label) {
  padding-bottom: 4px;
  font-size: 11.5px;
  font-weight: 600;
  color: #475569;
}

.orch-handler-card {
  display: flex;
  gap: 9px;
  align-items: center;
  width: 100%;
  padding: 9px 10px;
  background: #fff;
  border: 1px solid #e7ebf3;
  border-radius: 9px;
}

.orch-handler-card > svg {
  flex: none;
  font-size: 18px;
  color: #6366f1;
}

.orch-handler-card > div {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.orch-handler-card strong {
  font-size: 12px;
  color: #1e293b;
}

.orch-handler-card span {
  margin-top: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 10.5px;
  color: #94a3b8;
}

.orch-field-tip {
  margin-top: 4px;
  font-size: 10.5px;
  line-height: 1.5;
  color: #94a3b8;
}
</style>
