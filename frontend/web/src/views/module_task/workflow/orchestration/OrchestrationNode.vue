<!-- 画布节点：开始 / 内置任务 / 条件 / 结束 -->
<template>
  <div
    class="onode"
    :class="[`is-${kind}`, `status-${status || 'idle'}`, { 'is-selected': selected }]"
    :title="data.error || undefined"
  >
    <Handle v-if="kind !== 'start'" type="target" :position="Position.Left" class="onode__handle" />
    <Handle
      v-if="kind === 'start' || kind === 'handler' || kind === 'approval'"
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
      <span v-if="status" class="onode__status" :class="`is-${status}`">
        <FaSvgIcon class="onode__status-icon" :icon="statusIcon" />
        <span>{{ statusLabel }}</span>
      </span>
    </div>

    <div v-if="kind === 'condition'" class="onode__detail">
      {{ conditionText }}
    </div>
    <div v-else-if="kind === 'handler' && summary" class="onode__detail">
      {{ summary }}
    </div>
    <div v-else-if="kind === 'approval' && data.description" class="onode__detail">
      {{ data.description }}
    </div>

    <div v-if="data.durationMs != null" class="onode__foot">
      <span>{{ t("workflowWorkbench.duration", { ms: data.durationMs }) }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Handle, Position } from "@vue-flow/core";
import { useI18n } from "vue-i18n";
import type { OrchestrationNodeData } from "@/api/module_task/orchestration";
import { nodeIcon } from "./icons";

const props = defineProps<{
  id: string;
  type: string;
  data: OrchestrationNodeData;
  selected?: boolean;
}>();

const { t } = useI18n();

const STATUS_ICONS: Record<string, string> = {
  pending: "ri:time-line",
  running: "ri:loader-4-line",
  success: "ri:check-line",
  failed: "ri:close-line",
  skipped: "ri:skip-forward-line",
};

const kind = computed(() => props.data.kind);
const status = computed(() => props.data.status);
const statusIcon = computed(() => (status.value ? STATUS_ICONS[status.value] || "" : ""));
const statusLabel = computed(() =>
  status.value ? t(`workflowWorkbench.status.${status.value}`) : ""
);
const fallbackLabel = computed(
  () =>
    ({ start: "开始", handler: "任务", condition: "条件判断", approval: "人工审批", end: "结束" })[
      kind.value
    ] || "节点"
);

const icon = computed(() => nodeIcon(props.data));

const subtitle = computed(() => {
  if (kind.value === "start") return "手动触发";
  if (kind.value === "end") return "流程结束";
  if (kind.value === "condition") return "按结果选择分支";
  if (kind.value === "approval") return "等待人工审批";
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
  border-top: 3px solid var(--el-color-success);
}

.onode.is-handler {
  border-top: 3px solid var(--el-color-primary);
}

.onode.is-condition {
  border-top: 3px solid var(--el-color-warning);
}

.onode.is-approval {
  border-top: 3px solid var(--el-color-warning);
}

.onode.is-end {
  border-top: 3px solid var(--el-text-color-placeholder);
}

.onode.status-running {
  border-color: var(--el-color-primary);
}

.onode.status-success {
  border-color: var(--el-color-success);
}

.onode.status-failed {
  background: color-mix(in srgb, var(--el-color-danger) 8%, transparent);
  border-color: var(--el-color-danger);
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
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 8px;
}

.onode.is-start .onode__icon {
  color: var(--el-color-success);
  background: color-mix(in srgb, var(--el-color-success) 10%, transparent);
}

.onode.is-condition .onode__icon,
.onode.is-approval .onode__icon {
  color: var(--el-color-warning);
  background: color-mix(in srgb, var(--el-color-warning) 10%, transparent);
}

.onode.is-end .onode__icon {
  color: var(--fa-text-2);
  background: var(--fa-surface-2);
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
  display: inline-flex;
  flex: none;
  gap: 3px;
  align-items: center;
  height: 20px;
  padding: 0 6px;
  margin-top: 3px;
  font-size: 10px;
  font-weight: 600;
  line-height: 1;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
  background: var(--el-fill-color-light);
  border-radius: 999px;
}

.onode__status-icon {
  font-size: 11px;
}

.onode__status.is-pending {
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color-light);
}

.onode__status.is-running {
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 12%, transparent);
}

.onode__status.is-running .onode__status-icon {
  animation: onode-pulse 1.1s ease-in-out infinite;
}

.onode__status.is-success {
  color: var(--el-color-success);
  background: color-mix(in srgb, var(--el-color-success) 12%, transparent);
}

.onode__status.is-failed {
  color: var(--el-color-danger);
  background: color-mix(in srgb, var(--el-color-danger) 12%, transparent);
}

.onode__status.is-skipped {
  color: var(--fa-text-3);
  background: var(--fa-surface-2);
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
  color: var(--el-color-warning);
  background: color-mix(in srgb, var(--el-color-warning) 10%, transparent);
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

.onode__handle {
  width: 9px;
  height: 9px;
  background: var(--el-bg-color);
  border: 2px solid var(--el-text-color-secondary);
}

.onode__handle::after {
  position: absolute;
  inset: -7px;
  content: "";
  border-radius: 50%;
}

.onode__handle.is-true {
  border-color: var(--el-color-success);
}

.onode__handle.is-false {
  border-color: var(--el-color-danger);
}

.onode__branch {
  position: absolute;
  z-index: 2;
  font-size: 10px;
  font-weight: 600;
  line-height: 1;
  color: var(--el-color-success);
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
  color: var(--el-color-danger);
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
