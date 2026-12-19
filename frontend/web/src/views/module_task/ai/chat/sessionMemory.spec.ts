import { flushPromises, shallowMount } from "@vue/test-utils";
import { afterEach, expect, it, vi } from "vitest";
import ElementPlus from "element-plus";
import Chat from "./index.vue";

vi.hoisted(() => vi.stubGlobal("matchMedia", () => ({ matches: false })));
const api = vi.hoisted(() => ({
  createSession: vi.fn(),
  getSessionDetail: vi.fn(),
  listFeedback: vi.fn(async () => ({ data: { code: 0, data: [] } })),
}));
vi.mock("@/api/module_task/ai/chat", () => ({ default: api }));
vi.mock("@utils/auth", () => ({ Auth: { getAccessToken: () => null } }));
vi.mock("vue-i18n", async (importOriginal) => ({
  ...(await importOriginal<typeof import("vue-i18n")>()),
  useI18n: () => ({ t: (key: string) => key }),
}));

const send = vi.fn();
class Socket {
  static OPEN = 1;
  readyState = 1;
  send = send;
  close = vi.fn();
  onopen?: () => void;
  constructor() {
    queueMicrotask(() => this.onopen?.());
  }
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

async function openChat() {
  vi.stubGlobal("WebSocket", Socket);
  const view = shallowMount(Chat, {
    global: {
      plugins: [ElementPlus],
      mocks: { $t: (key: string) => key },
      stubs: {
        ElCheckbox: false,
        FaSvgIcon: true,
        FaChatNavbar: { template: "<div />", inheritAttrs: false },
        FaSidebar: {
          template: `<div><button class="select" @click="$emit('select-session', { id: 'a' })" />
            <button class="old" @click="$emit('select-session', { id: 'b' })" />
            <button class="new" @click="$emit('new-session')" /></div>`,
          methods: { loadSessions: vi.fn() },
        },
        FaChatInput: {
          template: `<button class="send" @click="$emit('send', 'hello')" />`,
          methods: { reset: vi.fn() },
        },
        FaChatMessages: { template: "<div />", methods: { scrollToBottom: vi.fn() } },
      },
    },
  });
  await flushPromises();
  return view;
}

const response = (data: object) => ({ data: { code: 0, data } });

it("新会话只在创建时提交选择，发送后只读", async () => {
  api.createSession.mockResolvedValueOnce(response({ id: "a", disable_memory: true }));
  const view = await openChat();
  await view.get('input[type="checkbox"]').setValue(true);
  await view.get(".send").trigger("click");
  await flushPromises();
  expect(api.createSession).toHaveBeenCalledWith({ title: "hello", disable_memory: true });
  expect(send).toHaveBeenCalledOnce();
  expect(JSON.parse(send.mock.calls[0]?.[0])).not.toHaveProperty("disable_memory");
  expect(view.text()).toContain("aiSessionMemory.disabled");
  expect(view.find('input[type="checkbox"]').exists()).toBe(false);
  view.unmount();
});

it("重新打开按详情显示，旧记录与新建都不沿用上个会话的选择", async () => {
  const view = await openChat();
  for (const [button, detail, key] of [
    [".select", { disable_memory: true }, "disabled"],
    [".old", {}, "inherited"],
    [".select", { disable_memory: true }, "disabled"],
  ] as const) {
    api.getSessionDetail.mockResolvedValueOnce(response(detail));
    await view.get(button).trigger("click");
    await flushPromises();
    expect(view.text()).toContain(`aiSessionMemory.${key}`);
  }
  await view.get(".new").trigger("click");
  await flushPromises();
  expect(view.get<HTMLInputElement>('input[type="checkbox"]').element.checked).toBe(false);
  view.unmount();
});

it("后端未确认禁用时不发送首条消息", async () => {
  api.createSession.mockResolvedValueOnce(response({ id: "a" }));
  const view = await openChat();
  await view.get('input[type="checkbox"]').setValue(true);
  await view.get(".send").trigger("click");
  await flushPromises();
  expect(api.createSession).toHaveBeenCalledOnce();
  expect(send).not.toHaveBeenCalled();
  view.unmount();
});
