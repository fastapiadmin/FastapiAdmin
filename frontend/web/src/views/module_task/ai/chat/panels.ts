/**
 * AI 工作台侧栏「工作台」分组的功能入口（原「设置 → 功能入口」）。
 * 点击后在主区域以内页替换对话，而不是弹出抽屉。
 */
export type ChatPanelKey =
  | "template"
  | "task"
  | "workspace"
  | "knowledge"
  | "memory"
  | "traces"
  | "ops"
  | "pending";

export interface ChatPanelMeta {
  key: ChatPanelKey;
  label: string;
  icon: string;
}

export const CHAT_PANEL_ITEMS: ChatPanelMeta[] = [
  { key: "template", label: "模板", icon: "ri:file-list-3-line" },
  { key: "task", label: "任务", icon: "ri:task-line" },
  { key: "workspace", label: "工作台", icon: "ri:apps-2-line" },
  { key: "knowledge", label: "知识库", icon: "ri:book-open-line" },
  { key: "memory", label: "记忆", icon: "ri:brain-line" },
  { key: "traces", label: "轨迹", icon: "ri:footprint-line" },
  { key: "ops", label: "值班摘要", icon: "ri:line-chart-line" },
  { key: "pending", label: "AI 操作", icon: "ri:list-check-2" },
];
