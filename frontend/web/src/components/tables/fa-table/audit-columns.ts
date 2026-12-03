import type { ColumnOption } from "@/types/component";

/** 全局审计列：默认隐藏，可在列设置中开启。 */
export const AUDIT_COLUMN_DEFS: ColumnOption[] = [
  { prop: "created_by.name", label: "创建人", width: 100, visible: false },
  { prop: "updated_by.name", label: "更新人", width: 100, visible: false },
];

/** 把审计列并入列定义，已有创建人/更新人列时不重复添加。 */
export function withAuditColumns<T extends ColumnOption>(columns: T[]): ColumnOption[] {
  const existing = new Set(
    columns
      .map((col) => col.prop)
      .filter((prop): prop is string => Boolean(prop))
      .map((prop) =>
        prop.startsWith("created_") ? "created" : prop.startsWith("updated_") ? "updated" : prop
      )
  );
  const additions = AUDIT_COLUMN_DEFS.filter((col) => {
    const kind = col.prop?.startsWith("created_") ? "created" : "updated";
    return !existing.has(kind);
  });
  if (!additions.length) return columns;
  const next = [...columns];
  const operationIndex = next.findIndex((col) => col.prop === "operation" || col.label === "操作");
  next.splice(operationIndex >= 0 ? operationIndex : next.length, 0, ...(additions as T[]));
  return next;
}
