import type { ChatMode } from "./types";

export const AI_MODE_OPTIONS: Array<{ value: ChatMode; label: string }> = [
  { value: "project", label: "项目开发" },
  { value: "ops", label: "系统运维" },
  { value: "automation", label: "流程自动化" },
];
