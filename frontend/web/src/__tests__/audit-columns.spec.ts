import { describe, expect, it } from "vitest";
import { withAuditColumns } from "@/components/tables/fa-table/audit-columns";

describe("表格审计列", () => {
  it("默认追加创建人/更新人并保持隐藏", () => {
    const columns = withAuditColumns([{ prop: "name", label: "名称" }]);
    expect(columns.map((col) => col.prop)).toEqual(["name", "created_by.name", "updated_by.name"]);
    expect(columns[1]?.visible).toBe(false);
    expect(columns[2]?.visible).toBe(false);
  });

  it("已有审计列时不重复追加", () => {
    const columns = withAuditColumns([
      { prop: "created_id", label: "创建人" },
      { prop: "updated_id", label: "更新人" },
    ]);
    expect(columns).toHaveLength(2);
  });
});
