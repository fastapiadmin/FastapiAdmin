import { describe, expect, it } from "vitest";
import { CHAT_CONFIG_PANEL, CHAT_PANEL_ALL, CHAT_PANEL_ITEMS } from "./panels";

describe("AI 工作台内页元数据", () => {
  it("配置中心是独立内页，不占工作台网格的位置", () => {
    expect(CHAT_PANEL_ALL).toContainEqual(CHAT_CONFIG_PANEL);
    expect(CHAT_PANEL_ITEMS.some((item) => item.key === "config")).toBe(false);
  });

  it("所有内页 key 互不重复", () => {
    const keys = CHAT_PANEL_ALL.map((item) => item.key);
    expect(new Set(keys).size).toBe(keys.length);
  });
});
