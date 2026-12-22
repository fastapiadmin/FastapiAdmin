import { describe, expect, it } from "vitest";
import {
  isEditableTarget,
  isNodeFullyVisible,
} from "@/views/module_task/workflow/orchestration/helpers";

describe("workflow editor helpers", () => {
  it("recognizes editable targets and their descendants", () => {
    const input = document.createElement("input");
    const textarea = document.createElement("textarea");
    const select = document.createElement("select");
    const editable = document.createElement("div");
    editable.setAttribute("contenteditable", "true");
    const editableChild = document.createElement("span");
    editable.append(editableChild);
    const button = document.createElement("button");

    expect(isEditableTarget(input)).toBe(true);
    expect(isEditableTarget(textarea)).toBe(true);
    expect(isEditableTarget(select)).toBe(true);
    expect(isEditableTarget(editableChild)).toBe(true);
    expect(isEditableTarget(button)).toBe(false);
    expect(isEditableTarget(null)).toBe(false);
  });

  it("treats a node as visible only when all of its bounds are inside the padded canvas", () => {
    const viewport = { x: 100, y: 50, zoom: 1 };
    const canvas = { width: 800, height: 600 };
    const node = { x: 20, y: 20, width: 200, height: 100 };

    // screen bounds: (120,70)-(420,220)
    expect(isNodeFullyVisible(viewport, canvas, node)).toBe(true);
    expect(isNodeFullyVisible({ x: -12, y: 50, zoom: 1 }, canvas, node, 16)).toBe(false);
    expect(isNodeFullyVisible({ x: -400, y: 50, zoom: 1 }, canvas, node)).toBe(false);
    expect(isNodeFullyVisible({ x: 100, y: -250, zoom: 1 }, canvas, node)).toBe(false);
    expect(isNodeFullyVisible({ x: 600, y: 50, zoom: 1 }, canvas, node)).toBe(false);
  });

  it("accounts for zoom, including a scaled node that no longer fits", () => {
    const canvas = { width: 500, height: 400 };
    const node = { x: 100, y: 50, width: 300, height: 200 };

    expect(isNodeFullyVisible({ x: 0, y: 0, zoom: 0.75 }, canvas, node)).toBe(true);
    expect(isNodeFullyVisible({ x: 0, y: 0, zoom: 1.5 }, canvas, node)).toBe(false);
    expect(isNodeFullyVisible({ x: 0, y: 0, zoom: 1 }, { width: 10, height: 10 }, node)).toBe(
      false
    );
  });
});
