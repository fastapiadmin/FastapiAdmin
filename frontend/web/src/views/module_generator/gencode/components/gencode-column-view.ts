import type { GenTableColumnSchema } from "@/api/module_generator/gencode";

export type GencodeColumnView = "base" | "backend" | "page" | "flags";

export const GENCODE_COLUMN_VIEW_OPTIONS: Array<{ label: string; value: GencodeColumnView }> = [
  { label: "数据库", value: "base" },
  { label: "后端", value: "backend" },
  { label: "前端", value: "page" },
  { label: "开关", value: "flags" },
];

/** 只有参与新增或编辑表单的字段才需要「表单类型 / 字典类型」配置 */
export function formConfigEnabled(
  column: Pick<GenTableColumnSchema, "is_insert" | "is_edit">
): boolean {
  return Boolean(column.is_insert || column.is_edit);
}

/** 未开启查询时，无需选择查询方式 */
export function queryConfigEnabled(column: Pick<GenTableColumnSchema, "is_query">): boolean {
  return Boolean(column.is_query);
}
