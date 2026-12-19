import { flushPromises, mount } from "@vue/test-utils";
import ElementPlus from "element-plus";
import { beforeEach, describe, expect, it, vi } from "vitest";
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
  beforeEach(() => {
    localStorage.clear();
    api.getSessionList.mockReset();
  });

  it("展示工作台入口与会话历史标题，点击工作台按钮抛出 open-panel", async () => {
    api.getSessionList.mockResolvedValue({ data: { data: { items: [] } } });
    const view = mount(FaSidebar, { global });
    await flushPromises();

    expect(view.find(".workbench-section .section-caption").exists()).toBe(false);
    expect(view.find(".history-section .section-caption").text()).toBe("会话历史");
    const buttons = view.findAll(".workbench-item");
    expect(buttons).toHaveLength(CHAT_PANEL_ITEMS.length);
    expect(view.find(".section-head .section-search").exists()).toBe(false);
    expect(view.find(".search-section").exists()).toBe(false);

    await view.find(".section-action").trigger("click");
    await flushPromises();
    expect(view.find(".section-head .section-search").exists()).toBe(true);
    expect(view.find(".search-section").exists()).toBe(false);

    const knowledge = buttons.find((button) => button.text().includes("知识库"));
    expect(knowledge).toBeTruthy();
    await knowledge!.trigger("click");
    expect(view.emitted("open-panel")?.[0]?.[0]).toBe("knowledge");
    view.unmount();
  });

  it("会话列表扁平展示，不按时间分组", async () => {
    const now = Math.floor(Date.now() / 1000);
    api.getSessionList.mockResolvedValue({
      data: {
        data: {
          items: [
            {
              session_id: "s-today",
              session_data: { session_name: "最近的会话" },
              updated_at: now,
            },
            {
              session_id: "s-earlier",
              session_data: { session_name: "很久前的会话" },
              updated_at: now - 30 * 24 * 60 * 60,
            },
          ],
        },
      },
    });
    const view = mount(FaSidebar, { global });
    await flushPromises();

    expect(view.findAll(".session-item")).toHaveLength(2);
    expect(view.find(".group-title").exists()).toBe(false);
    expect(view.find(".history-section").text()).not.toMatch(/昨天|本周|更早/);
    view.unmount();
  });

  it("进行中显示 loading，完成后恢复无状态，空会话不显示状态", async () => {
    const now = Math.floor(Date.now() / 1000);
    api.getSessionList.mockResolvedValue({
      data: {
        data: {
          items: [
            {
              session_id: "s-done",
              session_data: { session_name: "已完成的会话" },
              updated_at: now,
              message_count: 2,
            },
            {
              session_id: "s-empty",
              session_data: { session_name: "空会话" },
              updated_at: now,
              message_count: 0,
            },
          ],
        },
      },
    });
    const view = mount(FaSidebar, {
      props: { thinkingSessionId: "s-done" },
      global,
    });
    await flushPromises();

    const items = view.findAll(".session-item");
    expect(items).toHaveLength(2);
    const [done, empty] = items;
    if (!done || !empty) throw new Error("缺少会话项");
    expect(done.find(".session-status.is-loading").exists()).toBe(true);
    expect(done.find(".session-status.is-done").exists()).toBe(false);
    expect(done.find(".session-status.is-loading").attributes("aria-label")).toBe("模型思考中");
    expect(empty.find(".session-status").exists()).toBe(false);
    expect(view.find(".session-icon").exists()).toBe(false);

    await view.setProps({ thinkingSessionId: null });
    expect(done.find(".session-status.is-loading").exists()).toBe(false);
    expect(done.find(".session-status.is-done").exists()).toBe(false);
    view.unmount();
  });

  it("已完成但查看过的会话不显示绿点；之后有新回复则显示未读绿点，查看后消失", async () => {
    const now = Math.floor(Date.now() / 1000);
    const baseItems = (updated: number) => [
      {
        session_id: "s-unread",
        session_data: { session_name: "有新回复的会话" },
        updated_at: updated,
        message_count: 2,
      },
      {
        session_id: "s-other",
        session_data: { session_name: "正在查看的会话" },
        updated_at: now - 100,
        message_count: 1,
      },
    ];
    api.getSessionList.mockResolvedValue({ data: { data: { items: baseItems(now) } } });
    const view = mount(FaSidebar, {
      props: { currentSessionId: "s-other" },
      global,
    });
    await flushPromises();
    expect(view.findAll(".session-item")[0]?.find(".session-status.is-done").exists()).toBe(false);

    api.getSessionList.mockResolvedValue({
      data: { data: { items: baseItems(now + 10) } },
    });
    await (view.vm as unknown as { loadSessions: () => Promise<void> }).loadSessions();
    await flushPromises();

    const unreadItem = view.findAll(".session-item")[0];
    if (!unreadItem) throw new Error("缺少会话项");
    expect(unreadItem.find(".session-status.is-loading").exists()).toBe(false);
    expect(unreadItem.find(".session-status.is-done").exists()).toBe(true);
    expect(unreadItem.find(".session-status.is-done").attributes("aria-label")).toBe("有未读回复");

    await unreadItem.trigger("click");
    const afterClick = view.findAll(".session-item")[0];
    if (!afterClick) throw new Error("缺少会话项");
    expect(afterClick.find(".session-status.is-done").exists()).toBe(false);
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
