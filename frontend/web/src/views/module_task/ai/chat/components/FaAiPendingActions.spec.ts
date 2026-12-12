import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";

vi.hoisted(() => {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    value: (query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: () => undefined,
      removeListener: () => undefined,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      dispatchEvent: () => false,
    }),
  });
});

const api = vi.hoisted(() => ({
  getPendingApprovals: vi.fn(),
  getToolAudits: vi.fn(),
  confirmTool: vi.fn(),
}));

vi.mock("@/api/module_task/ai/chat", () => ({ default: api }));
vi.mock("element-plus", () => ({ ElMessage: { success: vi.fn(), error: vi.fn() } }));

import FaAiPendingActions from "./FaAiPendingActions.vue";

const ButtonStub = {
  name: "ElButton",
  emits: ["click"],
  template: '<button type="button" @click="$emit(\'click\')"><slot /></button>',
};
const SlotStub = { template: "<div><slot /></div>" };
const SelectStub = {
  props: ["modelValue"],
  emits: ["update:modelValue", "change"],
  template:
    "<select :value=\"modelValue\" @change=\"$emit('update:modelValue', $event.target.value); $emit('change', $event.target.value)\"><slot /></select>",
};

function stubs() {
  return {
    FaDrawer: SlotStub,
    FaEmptyState: SlotStub,
    FaSvgIcon: true,
    ElBadge: SlotStub,
    ElButton: ButtonStub,
    ElDivider: SlotStub,
    ElSelect: SelectStub,
    ElOption: SlotStub,
    ElAlert: SlotStub,
    ElText: SlotStub,
    ElTag: SlotStub,
  };
}

describe("FaAiPendingActions", () => {
  it("加载待确认操作并确认执行", async () => {
    api.getPendingApprovals.mockResolvedValue({
      data: {
        data: {
          hitl: [],
          tools: [
            {
              confirmation_id: "conf-1",
              tool_name: "create_ticket",
              summary: "将创建工单「测试」",
              arguments: { title: "测试" },
            },
          ],
          total: 1,
        },
      },
    });
    api.getToolAudits.mockResolvedValue({ data: { data: { items: [], total: 0 } } });
    api.confirmTool.mockResolvedValue({ data: { code: 0 } });

    const wrapper = mount(FaAiPendingActions, { global: { stubs: stubs() } });
    await flushPromises();

    expect(api.getPendingApprovals).toHaveBeenCalled();
    expect(wrapper.text()).toContain("将创建工单「测试」");

    const confirm = wrapper.findAll("button").find((button) => button.text().includes("确认执行"));
    expect(confirm).toBeTruthy();
    await confirm!.trigger("click");
    await flushPromises();

    expect(api.confirmTool).toHaveBeenCalledWith("conf-1");
    wrapper.unmount();
  });
});
