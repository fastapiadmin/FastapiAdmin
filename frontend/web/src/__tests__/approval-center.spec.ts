import { describe, expect, it } from "vitest";
import {
  approvalStatusTagType,
  approvalStatusText,
  canManageApproval,
} from "@/views/module_task/approval/approval-state";

describe("审批中心状态展示", () => {
  it("执行失败不能显示为已通过", () => {
    expect(approvalStatusText("execution_failed")).toBe("执行失败");
    expect(approvalStatusText("execution_failed")).not.toBe("已通过");
    expect(approvalStatusTagType("execution_failed")).toBe("danger");
  });

  it("覆盖待审批、执行中、已通过、已驳回、已撤回和已失效", () => {
    expect(approvalStatusText("pending")).toBe("待审批");
    expect(approvalStatusText("executing")).toBe("执行中");
    expect(approvalStatusText("approved")).toBe("已通过");
    expect(approvalStatusText("rejected")).toBe("已驳回");
    expect(approvalStatusText("cancelled")).toBe("已撤回");
    expect(approvalStatusText("invalid")).toBe("已失效");
  });

  it("全部申请仅对 manage 权限开放", () => {
    expect(canManageApproval((perm) => perm === "module_task:approval:manage")).toBe(true);
    expect(canManageApproval((perm) => perm === "module_task:approval:view")).toBe(false);
  });
});
