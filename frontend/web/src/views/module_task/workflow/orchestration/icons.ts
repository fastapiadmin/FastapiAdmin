import type { OrchestrationNodeData, OrchestrationNodeKind } from "@/api/module_task/orchestration";

/** 固定节点类型 icon */
export const NODE_KIND_ICONS: Record<OrchestrationNodeKind, string> = {
  start: "ri:play-circle-line",
  handler: "ri:box-3-line",
  condition: "ri:git-branch-line",
  approval: "ri:user-follow-line",
  end: "ri:stop-circle-line",
};

/**
 * 固定内置任务 icon。
 * 新增 handler 时只改这一处；画布、节点库、卡片和配置面板共用。
 */
export const HANDLER_ICONS: Record<string, string> = {
  "demo_handler.demo_handler": "ri:sparkling-line",
  "system_log.cleanup_expired_logs": "ri:delete-bin-6-line",
  "orchestration.http_request": "ri:global-line",
  "orchestration.delay": "ri:time-line",
  "orchestration.log": "ri:file-text-line",
};

export function nodeKindIcon(kind: OrchestrationNodeKind): string {
  return NODE_KIND_ICONS[kind] || "ri:box-3-line";
}

export function handlerIcon(handler?: string, kind: OrchestrationNodeKind = "handler"): string {
  return HANDLER_ICONS[handler ?? ""] || nodeKindIcon(kind);
}

/**
 * 节点展示 icon：
 * - 条件/开始/结束使用固定类型 icon；
 * - 已知 handler 使用固定工具 icon（忽略历史数据里可能失效的 icon）；
 * - 未知 handler 才回退到数据里的自定义 icon。
 */
export function nodeIcon(data: OrchestrationNodeData): string {
  if (data.kind !== "handler") return nodeKindIcon(data.kind);
  const icon = HANDLER_ICONS[data.handler ?? ""];
  if (icon) return icon;
  return data.icon || "ri:box-3-line";
}
