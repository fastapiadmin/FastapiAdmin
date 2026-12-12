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
  "/system/role": [
    { key: "name", label: "角色名称" },
    { key: "code", label: "角色编码" },
    { key: "data_scope", label: "数据权限" },
    { key: "order", label: "排序" },
    { key: "status", label: "状态" },
    { key: "description", label: "描述" },
    { key: "created_time", label: "创建时间" },
  ],
  "/system/position": [
    { key: "name", label: "岗位名称" },
    { key: "status", label: "状态" },
    { key: "order", label: "排序" },
    { key: "description", label: "描述" },
    { key: "created_time", label: "创建时间" },
    { key: "updated_time", label: "更新时间" },
    { key: "created_id", label: "创建人" },
    { key: "updated_id", label: "更新人" },
  ],
  "/system/dict": [
    { key: "dict_name", label: "字典名称" },
    { key: "dict_type", label: "字典类型" },
    { key: "status", label: "状态" },
  ],
  "/system/notice": [
    { key: "notice_title", label: "通知标题" },
    { key: "status", label: "状态" },
    { key: "notice_type", label: "通知类型" },
    { key: "description", label: "描述" },
    { key: "created_time", label: "创建时间" },
    { key: "updated_time", label: "更新时间" },
    { key: "created_id", label: "创建人" },
    { key: "updated_id", label: "更新人" },
  ],
  "/system/version/list": [
    { key: "version", label: "版本号" },
    { key: "title", label: "标题" },
    { key: "status", label: "状态" },
    { key: "date", label: "发布日期" },
    { key: "sort", label: "排序" },
    { key: "created_time", label: "创建时间" },
    { key: "updated_time", label: "更新时间" },
  ],
  "/system/log": [
    { key: "request_path", label: "请求路径" },
    { key: "request_method", label: "请求方法" },
    { key: "response_code", label: "响应码" },
    { key: "request_ip", label: "请求IP" },
    { key: "process_time", label: "处理时间" },
    { key: "description", label: "描述" },
    { key: "created_time", label: "操作时间" },
    { key: "username", label: "登录用户" },
    { key: "login_ip", label: "登录IP" },
    { key: "login_location", label: "登录地点" },
    { key: "request_os", label: "操作系统" },
    { key: "request_browser", label: "浏览器" },
    { key: "msg", label: "提示消息" },
  ],
};

export function normalizeColumnPath(path?: string | null): string {
  if (!path) return "";
  return path.startsWith("/") ? path : `/${path}`;
}

export function getColumnDefinitions(path?: string | null): ColumnDefinition[] {
  return registry[normalizeColumnPath(path)] || [];
}
