import type { FitViewParams } from "@vue-flow/core";
import type { OrchestrationNodeKind } from "@/api/module_task/orchestration";

/** 画布适配视图时保留缩略图/工具栏空间，并避免小图被过度放大。 */
export const FIT_VIEW_OPTIONS: FitViewParams = {
  padding: 0.2,
  minZoom: 0.65,
  maxZoom: 1,
};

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
  return (
    {
      start: "开始",
      handler: "内置任务",
      condition: "条件判断",
      approval: "人工审批",
      end: "结束",
    }[kind] || "节点"
  );
}

export interface ViewportTransform {
  x: number;
  y: number;
  zoom: number;
}

export interface CanvasSize {
  width: number;
  height: number;
}

export interface NodeBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** 节点的屏幕坐标完全落在画布可视范围（留出安全边距）内时才认为可见。 */
export function isNodeFullyVisible(
  viewport: ViewportTransform,
  canvas: CanvasSize,
  node: NodeBox,
  margin = 16
): boolean {
  if (canvas.width <= margin * 2 || canvas.height <= margin * 2) return false;

  const left = node.x * viewport.zoom + viewport.x;
  const top = node.y * viewport.zoom + viewport.y;
  const right = left + node.width * viewport.zoom;
  const bottom = top + node.height * viewport.zoom;
  return (
    left >= margin &&
    top >= margin &&
    right <= canvas.width - margin &&
    bottom <= canvas.height - margin
  );
}

/** 快捷键需要避开输入控件和可编辑区域，避免抢走撤销/保存等原生行为。 */
export function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof Element)) return false;
  return Boolean(
    target.closest("input, textarea, select, [contenteditable]:not([contenteditable='false'])")
  );
}
