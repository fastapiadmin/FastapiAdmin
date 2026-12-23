import { shallowMount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createI18n } from "vue-i18n";
import { createMemoryHistory, createRouter } from "vue-router";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

beforeAll(async () => {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    value: (query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }),
  });
  ({ default: FaScreenLock } = await import("@/layouts/fa-screen-lock/index.vue"));
  ({ useUserStore } = await import("@stores"));
});

let FaScreenLock: any;
let useUserStore: (typeof import("@stores"))["useUserStore"];

const i18n = createI18n({
  legacy: false,
  locale: "zh",
  messages: { zh: {} },
  missingWarn: false,
  fallbackWarn: false,
});

const router = createRouter({
  history: createMemoryHistory(),
  routes: [{ path: "/", component: { template: "<div />" } }],
});

describe("FaScreenLock", () => {
  let pinia: ReturnType<typeof createPinia>;

  beforeEach(() => {
    pinia = createPinia();
    setActivePinia(pinia);
    useUserStore().isLock = true;
  });

  it("为小时与分钟使用相同的居中容器", () => {
    const wrapper = shallowMount(FaScreenLock, {
      global: {
        plugins: [pinia, i18n, router],
        stubs: {
          ElInput: true,
          ElFormItem: true,
          ElForm: true,
          ElButton: true,
          ElIcon: true,
          FaSvgIcon: true,
        },
      },
    });
    const hour = wrapper.get(".hour-container");
    const minute = wrapper.get(".minute-container");

    expect(hour.classes()).toContain("flex-cc");
    expect(minute.classes()).toContain("flex-cc");
    wrapper.unmount();
  });
});
