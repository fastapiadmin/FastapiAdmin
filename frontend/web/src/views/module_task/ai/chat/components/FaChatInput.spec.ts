import { mount, flushPromises } from "@vue/test-utils";
import { expect, it, vi } from "vitest";
import ElementPlus from "element-plus";
import FaChatInput from "./FaChatInput.vue";
import FaWelcomeScreen from "./FaWelcomeScreen.vue";

vi.mock("@/api/module_task/ai/chat", () => ({
  default: { getModelConfig: async () => ({ data: { code: 0, data: { items: [] } } }) },
}));
vi.mock("@/hooks/core/useAuth", () => ({ useAuth: () => ({ hasAuth: () => true }) }));
vi.mock("@/api/module_task/ai/management", () => {
  const list = async () => ({
    data: { data: { items: [{ code: "demo", name: "示例能力", status: 0 }] } },
  });
  return { default: { listAgents: list, listSkills: list, listMcpServers: list } };
});
const global = {
  plugins: [ElementPlus],
  stubs: { FaSvgIcon: true, FaUploadBase: true, FaStatusTag: true },
};
it("推荐随模式切换，点选只填入提示", async () => {
  const view = mount(FaWelcomeScreen, { props: { mode: "project" }, global });
  const first = view.text();
  await view.setProps({ mode: "ops" });
  expect(view.text()).not.toBe(first);
  await view.get("button").trigger("click");
  expect(view.emitted("prompt-click")?.[0]?.[0]).toBeTruthy();
  view.unmount();
});
it("显示已选技能，中文选词和换行不发送，发送前保留草稿", async () => {
  const view = mount(FaChatInput, {
    props: { mode: "project", skillCodes: ["demo"], isConnected: true },
    global,
  });
  await flushPromises();
  expect(view.get(".choices").text()).toContain("技能 · 示例能力");
  const input = view.get("textarea");
  await input.setValue("测试");
  await input.trigger("keydown", { key: "Enter", isComposing: true });
  await input.trigger("keydown", { key: "Enter", shiftKey: true });
  expect(view.emitted("send")).toBeUndefined();
  await input.trigger("keydown", { key: "Enter" });
  expect(view.emitted("send")).toHaveLength(1);
  expect(input.element.value).toBe("测试");
  view.vm.reset();
  await flushPromises();
  expect(input.element.value).toBe("");
  view.unmount();
});
