import { describe, expect, it } from "vitest";
import {
  cloneWorkflowSteps,
  getWorkflowStepsError,
  normalizeWorkflowSteps,
} from "@/views/module_ai/agent/workflow-steps";

describe("AI workflow step form helpers", () => {
  it("loads an independent copy of saved steps", () => {
    const saved = [{ team_code: "ops_team", message: "检查服务状态" }];
    const draft = cloneWorkflowSteps(saved);

    expect(draft).toEqual(saved);
    expect(draft).not.toBe(saved);
    expect(draft[0]).not.toBe(saved[0]);
  });

  it("normalizes step input before submitting", () => {
    expect(
      normalizeWorkflowSteps([
        { team_code: " ops_team ", message: " 检查服务状态 " },
        { team_code: "project_internal_team", message: "   " },
      ])
    ).toEqual([
      { team_code: "ops_team", message: "检查服务状态" },
      { team_code: "project_internal_team" },
    ]);
  });

  it("requires at least one step and a team for every step", () => {
    expect(getWorkflowStepsError([])).toBe("请至少添加一个 Workflow 步骤");
    expect(getWorkflowStepsError([{ team_code: "" }])).toBe("请为第 1 个步骤选择执行团队");
    expect(getWorkflowStepsError([{ team_code: "ops_team" }, { team_code: " " }])).toBe(
      "请为第 2 个步骤选择执行团队"
    );
    expect(getWorkflowStepsError([{ team_code: "ops_team" }])).toBe("");
  });
});
