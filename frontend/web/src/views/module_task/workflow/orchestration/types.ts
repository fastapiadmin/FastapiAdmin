import type { ConditionConfig, OrchestrationNodeKind } from "@/api/module_task/orchestration";

export interface PaletteItem {
  kind: OrchestrationNodeKind;
  label: string;
  description: string;
  icon: string;
  handler?: string;
  params?: Record<string, unknown>;
  condition?: ConditionConfig;
  disabled?: boolean;
}

export interface PaletteGroup {
  key: string;
  label: string;
  items: PaletteItem[];
}

export interface RunStatusMeta {
  label: string;
  type: "success" | "warning" | "danger" | "info";
}

export interface ApprovalRequest {
  node_id: string;
  label?: string | null;
  description?: string | null;
  timeout_seconds?: number | null;
}

export interface OrchNode {
  id: string;
  type: string;
  position: { x: number; y: number };
  data: import("@/api/module_task/orchestration").OrchestrationNodeData;
  selected?: boolean;
}

export interface OrchEdge {
  id: string;
  source: string;
  target: string;
  sourceHandle?: string | null;
  label?: string;
  type?: string;
  markerEnd?: string;
  animated?: boolean;
  style?: Record<string, string | number>;
}
