import type { OrchestrationNodeKind } from "@/api/module_task/orchestration";

export const OPERATORS: Record<string, string> = {
  eq: "等于",
  ne: "不等于",
  gt: "大于",
  gte: "大于等于",
  lt: "小于",
  lte: "小于等于",
  contains: "包含",
};

export function nodeTypeLabel(kind: OrchestrationNodeKind) {
  return { start: "开始", handler: "内置任务", condition: "条件判断", approval: "人工审批", end: "结束" }[kind] || "节点";
}
