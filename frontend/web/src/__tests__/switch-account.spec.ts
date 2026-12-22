import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createI18n } from "vue-i18n";
import { ElButton, ElForm, ElFormItem, ElIcon, ElInput } from "element-plus";
import { defineComponent, h, nextTick } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import FaSwitchAccountDialog from "@/layouts/fa-header-bar/widgets/FaSwitchAccountDialog.vue";
import zh from "@/locales/langs/zh.json";
import { useMessageStore, useNoticeStore, useUserStore, useWorktabStore } from "@stores";
import {
  SWITCH_ACCOUNT_TOAST_KEY,
  consumeSwitchAccountToast,
  saveSwitchAccountToast,
} from "@/utils/account-switch";
import { Auth } from "@/utils/auth";
import { createDemoAccounts } from "@/views/module_system/auth/login/accounts";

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

const mocks = vi.hoisted(() => ({
  getCaptcha: vi.fn(),
  login: vi.fn(),
  sliderComplete: vi.fn(),
  reload: vi.fn(),
}));

vi.mock("@/api/module_system/auth", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/api/module_system/auth")>();
  return {
    ...actual,
    default: {
      ...actual.default,
      getCaptcha: mocks.getCaptcha,
      login: mocks.login,
      sliderComplete: mocks.sliderComplete,
    },
  };
});

vi.mock("@/utils/account-switch", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/utils/account-switch")>();
  return { ...actual, reloadSwitchAccountPage: mocks.reload };
});

const puzzleActions = {
  reset: vi.fn(),
  open: vi.fn(),
};

const DialogStub = defineComponent({
  name: "FaDialog",
  props: {
    modelValue: { type: Boolean, default: false },
    title: { type: String, default: "" },
  },
  emits: ["update:modelValue", "closed"],
  setup(_, { slots }) {
    return () =>
      h("div", { class: "dialog-stub" }, [
        slots.default?.(),
        h("div", { class: "dialog-footer" }, slots.footer?.()),
      ]);
  },
});

const IconStub = defineComponent({
  name: "FaSvgIcon",
  setup() {
    return () => h("i", { class: "icon-stub" });
  },
});

const PuzzleStub = defineComponent({
  name: "FaPuzzleCaptcha",
  emits: ["verify", "request", "refresh"],
  setup(_, { emit, expose }) {
    expose(puzzleActions);
    return () =>
      h("div", { class: "puzzle-stub" }, [
        h(
          "button",
          {
            class: "puzzle-verify",
            type: "button",
            onClick: () => emit("verify", 100),
          },
          "mock-puzzle"
        ),
      ]);
  },
});

const mountedWrappers: VueWrapper[] = [];

function setupStore() {
  const pinia = createPinia();
  setActivePinia(pinia);
  const userStore = useUserStore();
  userStore.info = { username: "super", name: "超级管理员" } as never;
  userStore.setSearchHistory([{ path: "/home", name: "Home", meta: {} }] as never);
  const worktabStore = useWorktabStore();
  const noticeStore = useNoticeStore();
  const messageStore = useMessageStore();
  const clearAll = vi.spyOn(worktabStore, "clearAll");
  const clearUserInfo = vi.spyOn(noticeStore, "clearUserInfo");
  const resetMessage = vi.spyOn(messageStore, "reset");
  return {
    pinia,
    userStore,
    worktabStore,
    noticeStore,
    messageStore,
    clearAll,
    clearUserInfo,
    resetMessage,
  };
}

function mountDialog() {
  const i18n = createI18n({
    legacy: false,
    locale: "zh",
    messages: { zh },
  });
  const store = setupStore();
  const wrapper = mount(FaSwitchAccountDialog, {
    props: { modelValue: true },
    global: {
      plugins: [store.pinia, i18n],
      components: { ElButton, ElForm, ElFormItem, ElIcon, ElInput },
      stubs: { FaDialog: DialogStub, FaSvgIcon: IconStub, FaPuzzleCaptcha: PuzzleStub },
    },
  });
  mountedWrappers.push(wrapper);
  return { wrapper, ...store };
}

function captchaResponse(enable = false) {
  return {
    data: {
      code: 200,
      msg: "ok",
      data: {
        enable,
        key: "captcha-key-1",
        img_base: enable ? "data:image/png;base64,AAAA" : "",
        piece_base: enable ? "data:image/png;base64,BBBB" : "",
        piece_y: enable ? 10 : 0,
        piece_width: 55,
        piece_height: 48,
        bg_width: 320,
        bg_height: 160,
      },
    },
  };
}

function loginResponse(accessToken = "next-account-token") {
  return {
    data: {
      code: 200,
      msg: "ok",
      data: { access_token: accessToken, refresh_token: "", token_type: "bearer", expires_in: 0 },
    },
  };
}

async function settle() {
  await flushPromises();
  await nextTick();
  await flushPromises();
}

async function selectAccount(wrapper: VueWrapper, username: string) {
  const account = wrapper
    .findAll(".fa-switch-account__account")
    .find((item) => item.text().includes(username));
  expect(account, `account option ${username}`).toBeTruthy();
  await account!.trigger("click");
  await settle();
}

function submitButton(wrapper: VueWrapper) {
  const button = wrapper
    .findAll(".dialog-footer button")
    .find((item) => item.text().includes("验证并切换"));
  expect(button).toBeTruthy();
  return button!;
}

beforeEach(() => {
  vi.stubEnv("VITE_APP_SHOW_DEMO_LOGIN", "true");
  localStorage.clear();
  sessionStorage.clear();
  Auth.clearAuth();
  mocks.getCaptcha.mockReset();
  mocks.login.mockReset();
  mocks.sliderComplete.mockReset();
  mocks.reload.mockReset();
  puzzleActions.reset.mockReset();
  puzzleActions.open.mockReset();
  mocks.getCaptcha.mockResolvedValue(captchaResponse(false));
  mocks.login.mockResolvedValue(loginResponse());
  mocks.sliderComplete.mockResolvedValue({
    data: { code: 200, msg: "ok", data: { captcha_key: "captcha-key-1", verified: true } },
  });
});

afterEach(() => {
  while (mountedWrappers.length) mountedWrappers.pop()!.unmount();
  vi.unstubAllEnvs();
  Auth.clearAuth();
  localStorage.clear();
  sessionStorage.clear();
});

describe("切换账号弹窗", () => {
  it("只列出其他演示账号，验证成功后替换令牌并刷新页面", async () => {
    const { wrapper, userStore, clearAll, clearUserInfo, resetMessage } = mountDialog();

    expect(wrapper.text()).toContain("超级管理员");
    const accounts = wrapper.findAll(".fa-switch-account__account");
    expect(accounts.map((item) => item.text())).toHaveLength(2);
    expect(accounts.some((item) => item.text().includes("super"))).toBe(false);

    await selectAccount(wrapper, "admin");
    const password = wrapper.find('input[type="password"]');
    expect((password.element as HTMLInputElement).value).toBe("123456");

    await submitButton(wrapper).trigger("click");
    await settle();

    expect(mocks.login).toHaveBeenCalledTimes(1);
    expect(mocks.login).toHaveBeenCalledWith(
      expect.objectContaining({
        username: "admin",
        password: "123456",
        captcha_key: "captcha-key-1",
        remember: false,
        login_type: "PC端",
      })
    );
    expect(Auth.getAccessToken()).toBe("next-account-token");
    expect(Auth.hasSession()).toBe(true);
    expect(mocks.reload).toHaveBeenCalledTimes(1);
    expect(sessionStorage.getItem(SWITCH_ACCOUNT_TOAST_KEY)).toContain("管理员");
    expect(clearAll).toHaveBeenCalledTimes(1);
    expect(clearUserInfo).toHaveBeenCalledTimes(1);
    expect(resetMessage).toHaveBeenCalledTimes(1);
    expect(userStore.searchHistory).toEqual([]);
    expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([false]);
  });

  it("新账号登录失败时保留旧会话，不显示成功提示也不刷新", async () => {
    Auth.setTokens("current-super-token", undefined, true);
    const { wrapper, userStore } = mountDialog();
    mocks.login.mockRejectedValueOnce(new Error("密码错误"));

    await selectAccount(wrapper, "admin");
    await submitButton(wrapper).trigger("click");
    await settle();

    expect(mocks.login).toHaveBeenCalledTimes(1);
    expect(Auth.getAccessToken()).toBe("current-super-token");
    expect(Auth.hasSession()).toBe(true);
    expect(mocks.reload).not.toHaveBeenCalled();
    expect(sessionStorage.getItem(SWITCH_ACCOUNT_TOAST_KEY)).toBeNull();
    expect(userStore.searchHistory).toHaveLength(1);
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
    // 选择账号时加载一次；登录失败后刷新验证码再加载一次，便于立即重试。
    expect(mocks.getCaptcha).toHaveBeenCalledTimes(2);
  });

  it("动态验证码开启时必须先完成滑块验证", async () => {
    mocks.getCaptcha.mockResolvedValue(captchaResponse(true));
    const { wrapper } = mountDialog();

    await selectAccount(wrapper, "admin");
    expect(wrapper.find(".puzzle-stub").exists()).toBe(true);

    await submitButton(wrapper).trigger("click");
    await settle();
    expect(mocks.login).not.toHaveBeenCalled();
    expect(wrapper.find('[role="alert"]').text()).toBe(
      (zh.login.placeholder as Record<string, string>).slider
    );

    await wrapper.find(".puzzle-verify").trigger("click");
    await settle();
    expect(mocks.sliderComplete).toHaveBeenCalledWith("captcha-key-1", 100);

    await submitButton(wrapper).trigger("click");
    await settle();
    expect(mocks.login).toHaveBeenCalledTimes(1);
    expect(mocks.login).toHaveBeenCalledWith(
      expect.objectContaining({ captcha_key: "captcha-key-1" })
    );
    expect(mocks.reload).toHaveBeenCalledTimes(1);
  });

  it("未开启演示账号时不展示账号列表", () => {
    vi.stubEnv("VITE_APP_SHOW_DEMO_LOGIN", "false");
    const { wrapper } = mountDialog();

    expect(wrapper.findAll(".fa-switch-account__account")).toHaveLength(0);
    expect(wrapper.text()).toContain(
      (zh.topBar.switchAccountDialog as Record<string, string>).noOtherAccount
    );
  });
});

describe("切换账号辅助函数", () => {
  it("登录页与弹窗复用同一组演示账号", () => {
    const accounts = createDemoAccounts((key) => key);
    expect(accounts.map((account) => account.username)).toEqual(["super", "admin", "user"]);
    expect(accounts.every((account) => account.password === "123456")).toBe(true);
  });

  it("成功提示只消费一次", () => {
    expect(consumeSwitchAccountToast()).toBe("");
    saveSwitchAccountToast("已切换到管理员");
    expect(consumeSwitchAccountToast()).toBe("已切换到管理员");
    expect(consumeSwitchAccountToast()).toBe("");
  });
});
