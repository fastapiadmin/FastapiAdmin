export const APPROVAL_STATUS_LABELS: Record<string, string> = {
  pending: "待审批",
  executing: "执行中",
  approved: "已通过",
  rejected: "已驳回",
  cancelled: "已撤回",
  invalid: "已失效",
  execution_failed: "执行失败",
};

export function approvalStatusText(status: string): string {
  return APPROVAL_STATUS_LABELS[status] ?? status;
}

export function approvalStatusTagType(
  status: string
): "primary" | "success" | "info" | "warning" | "danger" {
  if (status === "approved") return "success";
  if (status === "pending" || status === "executing") return "primary";
  if (status === "execution_failed" || status === "rejected") return "danger";
  if (status === "invalid") return "warning";
  return "info";
}

export function canManageApproval(hasAuth: (permission: string) => boolean): boolean {
  return hasAuth("module_task:approval:manage");
}
