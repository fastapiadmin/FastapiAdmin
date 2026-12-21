import { enableAutoUnmount, flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { createI18n } from "vue-i18n";
import zh from "@/locales/langs/zh.json";
import Panel from "./FaAiModelConfigPanel.vue";

const api = vi.hoisted(() => ({
  getModelConfig: vi.fn(),
  getReadiness: vi.fn(),
  listAvailableModels: vi.fn(),
  testModelConnection: vi.fn(),
  updateModelConfig: vi.fn(),
  createModelConfig: vi.fn(),
  activateModelConfig: vi.fn(),
  hasAuth: vi.fn(),
}));
vi.mock("@/api/module_ai/chat", () => ({ default: api }));
vi.mock("@/hooks/core/useAuth", () => ({ useAuth: () => ({ hasAuth: api.hasAuth }) }));
vi.mock("@/components/modal/fa-drawer/index.vue", () => ({
  default: { template: "<div><slot /></div>" },
}));
enableAutoUnmount(afterEach);
const identity = { model_id: "demo", base_url: "https://model.invalid" };
const credentials = { ...identity, api_key: "fake-key" };
const savedCredentials = { ...identity, api_key: "", config_id: "1" };
const success = { data: { code: 0, data: { ok: true, latency_ms: 27, model_id: "demo" } } };
const savedItem = { id: "1", name: "Demo", ...identity, has_api_key: true, temperature: 0.7 };
beforeEach(() => {
  vi.resetAllMocks();
  api.hasAuth.mockReturnValue(true);
  api.getModelConfig.mockResolvedValue({
    data: {
      code: 0,
      data: {
        items: [savedItem],
        active_id: "1",
      },
    },
  });
  api.getReadiness.mockResolvedValue({
    data: { code: 0, data: { chat: "configured", knowledge: "missing", mcp: "unknown" } },
  });
  api.testModelConnection.mockResolvedValue(success);
});
async function open(embedded = true) {
  const wrapper = mount(Panel, {
    props: { embedded, modelValue: !embedded },
    global: {
      plugins: [createI18n({ legacy: false, locale: "zh", messages: { zh } })],
      stubs: {
        FaSvgIcon: true,
        teleport: true,
        ...Object.fromEntries(
          "ElText ElRow ElCol ElCard ElSpace ElIcon ElForm ElFormItem ElScrollbar ElEmpty ElTag"
            .split(" ")
            .map((name) => [name, { template: "<div><slot /></div>" }])
        ),
        ElButton: { template: "<button><slot /></button>" },
        ElForm: {
          template: "<form><slot /></form>",
          methods: { clearValidate: vi.fn(), validate: vi.fn().mockResolvedValue(true) },
        },
        ElSelect: true,
        ElOption: true,
        ElInputNumber: true,
        ElInput: {
          props: ["modelValue"],
          template: `<input :value="modelValue" @input="$emit('update:modelValue', $event.target.value)" />`,
        },
      },
    },
  });
  await flushPromises();
  const edit = async () => {
    await wrapper.get(".ai-model-action--edit").trigger("click");
    await flushPromises();
  };
  const test = async () => {
    const button = wrapper
      .findAll("button")
      .find((b) => b.text() === zh.common.aiConfig.testConnection);
    expect(button).toBeDefined();
    await button!.trigger("click");
  };
  return { wrapper, edit, test };
}
it("只读取本地状态，点击后才探测，修改后清除结果", async () => {
  const { wrapper, edit, test } = await open();
  expect(wrapper.text()).toContain("已配置");
  expect(wrapper.text()).toContain("缺失");
  await edit();
  expect(api.testModelConnection).not.toHaveBeenCalled();
  expect(api.listAvailableModels).not.toHaveBeenCalled();
  expect((wrapper.get('input[type="password"]').element as HTMLInputElement).value).toBe("");
  expect(wrapper.text()).toContain(zh.common.aiConfig.keySavedHint);
  await test();
  await flushPromises();
  expect(api.testModelConnection).toHaveBeenCalledExactlyOnceWith(savedCredentials);
  expect(wrapper.text()).toContain("27 ms");
  await wrapper.get('input[type="password"]').setValue("changed");
  expect(wrapper.text()).not.toContain("27 ms");
});
it.each(["修改", "重开"])("%s后丢弃迟到的测试结果", async (mode) => {
  const { wrapper, edit, test } = await open(false);
  await edit();
  let finish!: (value: typeof success) => void;
  api.testModelConnection.mockReturnValueOnce(
    new Promise((resolve) => {
      finish = resolve;
    })
  );
  await test();
  if (mode === "修改") {
    await wrapper.get('input[type="password"]').setValue("changed");
    await wrapper.get('input[type="password"]').setValue(credentials.api_key);
  } else {
    await wrapper.setProps({ modelValue: false });
    await wrapper.setProps({ modelValue: true });
    await flushPromises();
    await edit();
  }
  finish(success);
  await flushPromises();
  expect(wrapper.text()).not.toContain("27 ms");
  expect(wrapper.text()).toContain("未验证");
});
it("编辑已有配置时留空密钥，保存不覆盖密钥", async () => {
  api.updateModelConfig.mockResolvedValue({ data: { code: 0, data: savedItem } });
  api.activateModelConfig.mockResolvedValue({ data: { code: 0, data: null } });
  const { wrapper, edit } = await open();
  await edit();
  const save = wrapper.findAll("button").find((b) => b.text() === zh.common.aiConfig.save);
  expect(save).toBeDefined();
  await save!.trigger("click");
  await flushPromises();
  expect(api.updateModelConfig).toHaveBeenCalledTimes(1);
  const [id, payload] = api.updateModelConfig.mock.calls[0]!;
  expect(id).toBe("1");
  expect(payload).not.toHaveProperty("api_key");
  expect(api.createModelConfig).not.toHaveBeenCalled();
});

it("编辑已有配置时留空密钥也能拉取模型", async () => {
  api.listAvailableModels.mockResolvedValue({ data: { code: 0, data: [{ id: "demo-2" }] } });
  const { wrapper, edit } = await open();
  await edit();
  const fetchButton = wrapper.findAll("button").find((b) => b.text() === "拉取");
  expect(fetchButton).toBeDefined();
  await fetchButton!.trigger("click");
  await flushPromises();
  expect(api.listAvailableModels).toHaveBeenCalledExactlyOnceWith({
    base_url: identity.base_url,
    api_key: "",
    config_id: "1",
  });
});

it("无权限不加载状态、不提供探测入口", async () => {
  api.hasAuth.mockReturnValue(false);
  const { wrapper } = await open();
  expect(api.getModelConfig).not.toHaveBeenCalled();
  expect(api.getReadiness).not.toHaveBeenCalled();
  expect(wrapper.text()).not.toContain(zh.common.aiConfig.testConnection);
  expect(api.testModelConnection).not.toHaveBeenCalled();
});
