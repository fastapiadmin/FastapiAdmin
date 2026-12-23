import { describe, expect, it } from "vitest";
import fastEnterConfig from "@/config/modules/fastEnter";

describe("快速入口配置", () => {
  it("快捷入口提供消息中心而不是角色管理", () => {
    const applications = fastEnterConfig.applications.filter((item) => item.enabled !== false);

    expect(applications.some((item) => item.routeName === "Role")).toBe(false);
    expect(applications.find((item) => item.routeName === "MessageCenter")).toMatchObject({
      name: "消息中心",
      description: "站内通知与审批消息",
      icon: "ri:notification-3-line",
    });
  });
});
