import { flushPromises, mount } from "@vue/test-utils";
import ElementPlus from "element-plus";
import { describe, expect, it, vi } from "vitest";
import { CHAT_PANEL_ITEMS } from "../panels";

const api = vi.hoisted(() => ({
  getSessionList: vi.fn(),
}));

vi.mock("@/api/module_task/ai/chat", () => ({ default: api }));
vi.mock("@/hooks/core/useConfirm", () => ({
  confirmDelete: vi.fn(),
  promptAction: vi.fn(),
}));

import FaSidebar from "./FaSidebar.vue";

const global = {
  plugins: [ElementPlus],
  directives: { hasPerm: {} },
  stubs: { FaSvgIcon: true, FaEmptyState: true },
};

describe("FaSidebar", () => {
  it("展示工作台与会话历史分组，点击工作台按钮抛出 open-panel", async () => {
    api.getSessionList.mockResolvedValue({ data: { data: { items: [] } } });
    const view = mount(FaSidebar, { global });
    await flushPromises();

    expect(view.find(".workbench-section .section-caption").text()).toBe("工作台");
    expect(view.find(".history-section .section-caption").text()).toBe("会话历史");
    const buttons = view.findAll(".workbench-item");
    expect(buttons).toHaveLength(CHAT_PANEL_ITEMS.length);
    expect(view.find(".search-section").exists()).toBe(false);

    await view.find(".section-action").trigger("click");
    expect(view.find(".search-section").exists()).toBe(true);

    const knowledge = buttons.find((button) => button.text().includes("知识库"));
    expect(knowledge).toBeTruthy();
    await knowledge!.trigger("click");
    expect(view.emitted("open-panel")?.[0]?.[0]).toBe("knowledge");
    view.unmount();
  });

  it("高亮当前激活的功能入口", async () => {
    api.getSessionList.mockResolvedValue({ data: { data: { items: [] } } });
    const view = mount(FaSidebar, { props: { activePanel: "traces" }, global });
    await flushPromises();

    const active = view.find(".workbench-item.active");
    expect(active.exists()).toBe(true);
    expect(active.text()).toContain("轨迹");
    view.unmount();
  });
});
