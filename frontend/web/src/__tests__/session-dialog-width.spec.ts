import { describe, expect, it } from "vitest";
import { getSessionDialogWidth } from "@/views/module_ai/memory/dialog";

describe("AI 会话记录弹窗宽度", () => {
  it("详情保持宽弹窗以展示消息时间线", () => {
    expect(getSessionDialogWidth("detail")).toBe("min(1180px, 96vw)");
  });

  it.each(["create", "update"] as const)("%s 使用紧凑表单宽度", (type) => {
    expect(getSessionDialogWidth(type)).toBe("min(520px, 92vw)");
  });
});
