/** 可配置列权限的页面列清单（key 与 FaTable 列的 prop/columnKey 对齐）。 */
export interface ColumnDefinition {
  key: string;
  label: string;
}

const registry: Record<string, ColumnDefinition[]> = {
  "/system/user": [
    { key: "avatar", label: "头像" },
    { key: "username", label: "账号" },
    { key: "name", label: "用户名" },
    { key: "status", label: "状态" },
    { key: "dept", label: "部门" },
    { key: "gender", label: "性别" },
    { key: "created_time", label: "创建时间" },
  ],
};

export function normalizeColumnPath(path?: string | null): string {
  if (!path) return "";
  return path.startsWith("/") ? path : `/${path}`;
}

export function getColumnDefinitions(path?: string | null): ColumnDefinition[] {
  return registry[normalizeColumnPath(path)] || [];
}
