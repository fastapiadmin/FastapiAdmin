import type { AiWorkflow } from "@/api/module_ai/management";

export type WorkflowStep = AiWorkflow["steps"][number];

export function cloneWorkflowSteps(
  steps: readonly WorkflowStep[] | null | undefined
): WorkflowStep[] {
  return Array.isArray(steps) ? steps.map((step) => ({ ...step })) : [];
}

export function normalizeWorkflowSteps(steps: readonly WorkflowStep[]): WorkflowStep[] {
  return steps.map((step) => {
    const next: WorkflowStep = { team_code: String(step.team_code ?? "").trim() };
    const message = typeof step.message === "string" ? step.message.trim() : "";
    if (message) next.message = message;
    return next;
  });
}

export function getWorkflowStepsError(steps: readonly WorkflowStep[]): string {
  if (!steps.length) return "请至少添加一个 Workflow 步骤";
  const index = steps.findIndex((step) => !String(step.team_code ?? "").trim());
  if (index >= 0) return `请为第 ${index + 1} 个步骤选择执行团队`;
  return "";
}
