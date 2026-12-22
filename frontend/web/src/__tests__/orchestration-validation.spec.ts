import { describe, expect, it } from "vitest";
import type { OrchEdge, OrchNode } from "@/views/module_task/workflow/orchestration/types";
import {
  createsCycle,
  getConnectionIssue,
} from "@/views/module_task/workflow/orchestration/validation";

function node(id: string, kind: string): OrchNode {
  return {
    id,
    type: "orchestration",
    position: { x: 0, y: 0 },
    data: { kind } as OrchNode["data"],
  };
}

function edge(source: string, target: string, sourceHandle: string | null = null): OrchEdge {
  return {
    id: `${source}-${target}-${sourceHandle ?? "default"}`,
    source,
    target,
    sourceHandle,
  };
}

const nodes = [
  node("start", "start"),
  node("handler", "handler"),
  node("condition", "condition"),
  node("approval", "approval"),
  node("end", "end"),
];

describe("workflow connection validation", () => {
  it("accepts a valid plain-node connection", () => {
    expect(
      getConnectionIssue({ source: "handler", target: "approval", sourceHandle: null }, nodes, [])
    ).toBeNull();
  });

  it("rejects a connection to the node itself", () => {
    expect(
      getConnectionIssue({ source: "handler", target: "handler", sourceHandle: null }, nodes, [])
    ).toBe("self");
  });

  it.each([null, "", "other"])("rejects a condition source with handle %j", (sourceHandle) => {
    expect(
      getConnectionIssue({ source: "condition", target: "end", sourceHandle }, nodes, [])
    ).toBe("condition-handle");
  });

  it.each(["true", "false"])("accepts the condition %s handle when acyclic", (sourceHandle) => {
    expect(
      getConnectionIssue({ source: "condition", target: "end", sourceHandle }, nodes, [])
    ).toBeNull();
  });

  it("rejects an exact duplicate, but keeps true/false branches distinct", () => {
    const existing = [edge("condition", "end", "true")];
    expect(
      getConnectionIssue(
        { source: "condition", target: "end", sourceHandle: "true" },
        nodes,
        existing
      )
    ).toBe("duplicate");
    expect(
      getConnectionIssue(
        { source: "condition", target: "end", sourceHandle: "false" },
        nodes,
        existing
      )
    ).toBeNull();
    expect(
      getConnectionIssue({ source: "handler", target: "approval", sourceHandle: null }, nodes, [
        edge("handler", "approval"),
      ])
    ).toBe("duplicate");
  });

  it("rejects an edge that closes a cycle", () => {
    const existing = [edge("start", "handler"), edge("handler", "approval")];
    expect(createsCycle("approval", "start", existing)).toBe(true);
    expect(createsCycle("start", "approval", existing)).toBe(false);
    expect(
      getConnectionIssue(
        { source: "approval", target: "start", sourceHandle: null },
        nodes,
        existing
      )
    ).toBe("cycle");
  });

  it("handles empty and branchy graphs without mutating its inputs", () => {
    const edges = [edge("start", "handler"), edge("handler", "condition")];
    const before = JSON.stringify(edges);
    expect(createsCycle("condition", "handler", edges)).toBe(true);
    expect(createsCycle("condition", "end", edges)).toBe(false);
    expect(JSON.stringify(edges)).toBe(before);
  });

  it("returns null for an incomplete connection", () => {
    expect(
      getConnectionIssue({ source: null, target: "end", sourceHandle: null }, nodes, [])
    ).toBeNull();
  });
});
