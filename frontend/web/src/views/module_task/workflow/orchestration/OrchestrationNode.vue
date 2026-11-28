<!-- 画布节点：开始 / 内置任务 / 条件 / 结束 -->
<template>
  <div
    class="onode"
    :class="[`is-${kind}`, `status-${status || 'idle'}`, { 'is-selected': selected }]"
    :title="data.error || undefined"
  >
    <Handle v-if="kind !== 'start'" type="target" :position="Position.Left" class="onode__handle" />
    <Handle
      v-if="kind === 'start' || kind === 'handler'"
      type="source"
      :position="Position.Right"
      class="onode__handle"
    />
    <Handle
      v-if="kind === 'condition'"
      id="true"
      type="source"
      :position="Position.Right"
      class="onode__handle is-true"
    />
    <Handle
      v-if="kind === 'condition'"
      id="false"
      type="source"
      :position="Position.Bottom"
      class="onode__handle is-false"
    />
    <span v-if="kind === 'condition'" class="onode__branch is-true">是</span>
    <span v-if="kind === 'condition'" class="onode__branch is-false">否</span>

    <div class="onode__head">
      <span class="onode__icon"><FaSvgIcon :icon="icon" /></span>
      <div class="onode__titles">
        <strong>{{ data.label || fallbackLabel }}</strong>
        <span>{{ subtitle }}</span>
      </div>
      <span v-if="status" class="onode__status" :class="`is-${status}`" />
    </div>

    <div v-if="kind === 'condition'" class="onode__detail">
      {{ conditionText }}
    </div>
    <div v-else-if="kind === 'handler' && summary" class="onode__detail">
      {{ summary }}
    </div>

    <div v-if="status === 'success' || status === 'failed'" class="onode__foot">
      <span v-if="status === 'success'" class="is-ok">成功</span>
      <span v-else class="is-err">失败</span>
      <em v-if="data.durationMs !== undefined">{{ data.durationMs }} ms</em>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Handle, Position } from "@vue-flow/core";
import type { OrchestrationNodeData } from "@/api/module_task/orchestration";
import { nodeIcon } from "./icons";

const props = defineProps<{
  id: string;
  type: string;
  data: OrchestrationNodeData;
  selected?: boolean;
}>();

const kind = computed(() => props.data.kind);
const status = computed(() => props.data.status);
const fallbackLabel = computed(
  () =>
    ({ start: "开始", handler: "任务", condition: "条件判断", end: "结束" })[kind.value] || "节点"
);

const icon = computed(() => nodeIcon(props.data));

const subtitle = computed(() => {
  if (kind.value === "start") return "手动触发";
  if (kind.value === "end") return "流程结束";
  if (kind.value === "condition") return "按结果选择分支";
  return props.data.handlerLabel || props.data.handler || "内置任务";
});

const summary = computed(() => {
  if (kind.value !== "handler") return "";
  const params = props.data.params || {};
  const handler = props.data.handler;
  if (handler === "orchestration.http_request") {
    return `${String(params.method || "GET")} ${String(params.url || "未配置 URL")}`;
  }
  if (handler === "orchestration.delay") return `等待 ${String(params.seconds ?? 1)}s`;
  if (handler === "orchestration.log") return String(params.message || "写运行日志");
  if (handler === "system_log.cleanup_expired_logs") return `保留 ${String(params.days ?? 90)} 天`;
  return "";
});

const conditionText = computed(() => {
  const condition = props.data.condition;
  if (!condition) return "未设置判断条件";
  const operator =
    {
      eq: "=",
      ne: "≠",
      gt: ">",
      gte: "≥",
      lt: "<",
      lte: "≤",
      contains: "包含",
    }[condition.operator] || condition.operator;
  return `${condition.field || "结果"} ${operator} ${String(condition.value ?? "")}`;
});
</script>

<style scoped lang="scss">
.onode {
  position: relative;
  width: 224px;
  padding: 12px 14px;
  background: var(--el-bg-color);
  border: 1.5px solid var(--el-border-color-lighter);
  border-radius: 12px;
  transition: border-color 0.16s ease;
}

.onode:hover {
  border-color: var(--el-border-color);
}

.onode.is-selected {
  outline: 2px solid var(--el-color-primary-light-7);
  outline-offset: 1px;
  border-color: var(--el-color-primary);
}

.onode.is-start {
  border-top: 3px solid #10b981;
}

.onode.is-handler {
  border-top: 3px solid #6366f1;
}

.onode.is-condition {
  border-top: 3px solid #f59e0b;
}

.onode.is-end {
  border-top: 3px solid #64748b;
}

.onode.status-running {
  border-color: #6366f1;
}

.onode.status-success {
  border-color: #10b981;
}

.onode.status-failed {
  background: #fff7f7;
  border-color: #ef4444;
}

.onode.status-skipped {
  opacity: 0.58;
}

.onode__head {
  display: flex;
  gap: 9px;
  align-items: flex-start;
}

.onode__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 28px;
  height: 28px;
  font-size: 15px;
  color: #6366f1;
  background: #eef2ff;
  border-radius: 8px;
}

.onode.is-start .onode__icon {
  color: #059669;
  background: #ecfdf5;
}

.onode.is-condition .onode__icon {
  color: #d97706;
  background: #fffbeb;
}

.onode.is-end .onode__icon {
  color: #475569;
  background: #f1f5f9;
}

.onode__titles {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.onode__titles strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 13px;
  font-weight: 650;
  color: var(--el-text-color-primary);
  white-space: nowrap;
}

.onode__titles span {
  margin-top: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 11px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.onode__status {
  flex: none;
  width: 8px;
  height: 8px;
  margin-top: 4px;
  background: var(--el-text-color-placeholder);
  border-radius: 50%;
}

.onode__status.is-running {
  background: #6366f1;
  animation: onode-pulse 1.1s ease-in-out infinite;
}

.onode__status.is-success {
  background: #10b981;
}

.onode__status.is-failed {
  background: #ef4444;
}

.onode__status.is-skipped {
  background: #cbd5e1;
}

.onode__detail {
  display: -webkit-box;
  margin-top: 8px;
  overflow: hidden;
  -webkit-line-clamp: 2;
  font-size: 11px;
  line-height: 1.5;
  color: var(--el-text-color-secondary);
  -webkit-box-orient: vertical;
}

.onode.is-condition .onode__detail {
  padding: 5px 7px;
  font-family: var(--fa-font-mono);
  color: #b45309;
  background: #fffbeb;
  border-radius: 5px;
}

.onode__foot {
  display: flex;
  gap: 8px;
  align-items: center;
  padding-top: 7px;
  margin-top: 8px;
  font-size: 11px;
  border-top: 1px dashed var(--el-border-color-lighter);
}

.onode__foot .is-ok {
  color: #059669;
}

.onode__foot .is-err {
  color: #dc2626;
}

.onode__foot em {
  font-style: normal;
  color: var(--el-text-color-placeholder);
}

.onode__handle {
  width: 9px;
  height: 9px;
  background: var(--el-bg-color);
  border: 2px solid #94a3b8;
}

.onode__handle.is-true {
  border-color: #10b981;
}

.onode__handle.is-false {
  border-color: #f43f5e;
}

.onode__branch {
  position: absolute;
  z-index: 2;
  font-size: 10px;
  font-weight: 600;
  line-height: 1;
  color: #10b981;
  pointer-events: none;
}

.onode__branch.is-true {
  top: 50%;
  right: -17px;
  transform: translateY(-50%);
}

.onode__branch.is-false {
  bottom: -15px;
  left: 50%;
  color: #f43f5e;
  transform: translateX(-50%);
}

@keyframes onode-pulse {
  0%,
  100% {
    opacity: 1;
  }

  50% {
    opacity: 0.35;
  }
}
</style>
