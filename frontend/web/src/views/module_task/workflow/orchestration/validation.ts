import type { OrchEdge, OrchNode } from "./types";

/** 连线校验失败的原因，和页面提示文案一一对应。 */
export type ConnectionIssue = "self" | "condition-handle" | "duplicate" | "cycle";

type ConnectionLike = {
  source: string | null;
  target: string | null;
  sourceHandle?: string | null;
};
type EdgeLike = Pick<OrchEdge, "source" | "target" | "sourceHandle">;

/**
 * 判断在现有边上新增 source -> target 是否会形成有向环。
 * 只需要从 target 出发，看能否沿现有有向边走回 source。
 */
export function createsCycle(
  source: string,
  target: string,
  edges: ReadonlyArray<Pick<OrchEdge, "source" | "target">>
): boolean {
  if (!source || !target) return false;
  if (source === target) return true;

  const adjacency = new Map<string, string[]>();
  for (const edge of edges) {
    const targets = adjacency.get(edge.source);
    if (targets) targets.push(edge.target);
    else adjacency.set(edge.source, [edge.target]);
  }

  const stack = [target];
  const seen = new Set<string>();
  while (stack.length) {
    const current = stack.pop()!;
    if (current === source) return true;
    if (seen.has(current)) continue;
    seen.add(current);
    stack.push(...(adjacency.get(current) || []));
  }
  return false;
}

/**
 * 拖线过程中和 onConnect 兜底共用的校验入口；null 表示允许连接。
 * 这里不修改节点/边，也不做提示，提示由调用方根据返回原因展示。
 */
export function getConnectionIssue(
  connection: ConnectionLike,
  nodes: ReadonlyArray<Pick<OrchNode, "id" | "data">>,
  edges: ReadonlyArray<EdgeLike>
): ConnectionIssue | null {
  const { source, target, sourceHandle } = connection;
  if (!source || !target) return null;
  if (source === target) return "self";

  const sourceNode = nodes.find((node) => node.id === source);
  if (
    sourceNode?.data.kind === "condition" &&
    sourceHandle !== "true" &&
    sourceHandle !== "false"
  ) {
    return "condition-handle";
  }

  if (
    edges.some(
      (edge) =>
        edge.source === source &&
        edge.target === target &&
        (edge.sourceHandle ?? null) === (sourceHandle ?? null)
    )
  ) {
    return "duplicate";
  }

  if (createsCycle(source, target, edges)) return "cycle";
  return null;
}
