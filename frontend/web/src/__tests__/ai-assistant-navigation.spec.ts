import { describe, expect, it } from "vitest";
import {
  isDirectNavigationCommand,
  resolveAssistantNavigation,
} from "@/utils/ai-assistant-navigation";

describe("AI 助手导航", () => {
  it("中文导航命令解析为对应页面", () => {
    expect(resolveAssistantNavigation("打开用户管理")).toEqual({
      type: "navigate",
      path: "/system/user",
      pageName: "用户管理",
    });
    expect(resolveAssistantNavigation("进入角色管理页面")?.path).toBe("/system/role");
  });

  it("无法识别页面的闲聊不产生动作", () => {
    expect(resolveAssistantNavigation("今天天气怎么样")).toBeNull();
  });

  it("明确的导航命令可以直接跳转，不调用模型", () => {
    expect(isDirectNavigationCommand("打开用户管理")).toBe(true);
    expect(isDirectNavigationCommand("获取姓名为张三的用户信息")).toBe(false);
    expect(isDirectNavigationCommand("随便聊聊")).toBe(false);
  });
});
