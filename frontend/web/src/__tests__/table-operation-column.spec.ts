import { describe, expect, it } from "vitest";

if (typeof window !== "undefined" && !window.matchMedia) {
  (window as any).matchMedia = () => ({
    matches: false,
    addEventListener() {},
    removeEventListener() {},
  });
}

const { TABLE_OPERATION_COLUMN_CLASS, isOperationColumn, normalizeTableOperationColumn } =
  await import("@/utils/table");

describe("表格操作列统一布局", () => {
  it("识别 operation 列和名为操作的列", () => {
    expect(isOperationColumn({ prop: "operation" })).toBe(true);
    expect(isOperationColumn({ label: "操作" })).toBe(true);
    expect(isOperationColumn({ prop: "name", label: "名称" })).toBe(false);
  });

  it("无论原配置如何都居中对齐，并合并已有类名", () => {
    const column = normalizeTableOperationColumn({
      prop: "operation",
      align: "center",
      headerAlign: "center",
      className: "custom-actions",
      width: 200,
    });

    expect(column.align).toBe("center");
    expect(column.headerAlign).toBe("center");
    expect(column.className).toBe(`custom-actions ${TABLE_OPERATION_COLUMN_CLASS}`);
    expect(column.width).toBe(200);
  });

  it("重复归一化不会重复追加类名", () => {
    const once = normalizeTableOperationColumn({ prop: "operation" });
    const twice = normalizeTableOperationColumn(once);

    expect(twice.className).toBe(TABLE_OPERATION_COLUMN_CLASS);
  });
});
