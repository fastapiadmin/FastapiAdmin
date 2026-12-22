import type { DialogType } from "@/hooks/core/useCrudDialog";

/** 详情需要容纳消息时间线，新增/编辑只有标题字段，使用紧凑宽度。 */
export function getSessionDialogWidth(type: DialogType): string {
  return type === "detail" ? "min(1180px, 96vw)" : "min(520px, 92vw)";
}
