<!-- 登录页：顶栏固定；仅插画列与表单区随布局切换 -->
<template>
  <div class="login-page-root flex h-screen w-full flex-col overflow-hidden" :style="loginBgStyle">
    <FaLoginCenterBackdrop v-if="panelAlign === 'center'" viewport-fixed />
    <FaAuthTopBar v-model:panel-align="panelAlign" />

    <div
      class="login-auth-split relative z-1 flex min-h-0 flex-1 overflow-hidden"
      :class="`login-auth-split--${panelAlign}`"
    >
      <div
        v-if="panelAlign !== 'center'"
        class="login-auth-split__col login-auth-split__col--illustration"
      >
        <FaLoginLeftView hide-top-branding />
      </div>

      <div
        class="login-auth-split__col login-auth-split__col--form login-page-panel relative flex min-h-0 min-w-0 flex-col"
        :class="panelAlign === 'center' ? 'bg-transparent' : 'bg-(--fa-canvas)'"
      >
        <div
          class="login-page-panel__main relative z-1 flex min-h-0 flex-1 flex-col overflow-hidden px-5 pb-2 pt-14 md:px-10 md:pt-18"
        >
          <ElScrollbar>
            <div
              class="login-page-panel__scroll pb-6"
              :class="panelAlign === 'center' && 'login-page-panel__scroll--centered'"
            >
              <div
                class="login-panel-align-row flex w-full items-center justify-center max-sm:min-h-0"
                :class="
                  panelAlign === 'center'
                    ? 'min-h-0 flex-1 py-4'
                    : 'min-h-[min(720px,calc(100vh-13rem))]'
                "
              >
                <div class="auth-right-wrap">
                  <div class="form">
                    <div class="form-intro">
                      <h3 class="title">{{ panelTitle }}</h3>
                      <p class="sub-title">{{ panelSubTitle }}</p>
                    </div>

                    <template v-if="authPanel === 'login'">
                      <template v-if="loginFlowMode === 'account'">
                        <FaLoginAccountForm
                          ref="accountFormRef"
                          v-model:is-passing="isPassing"
                          v-model:is-click-pass="isClickPass"
                          v-model:login-form="loginForm"
                          :rules="rules"
                          :captcha-state="captchaState"
                          :code-loading="codeLoading"
                          :demo-account-key="demoAccountKey"
                          :accounts="accounts"
                          :form-key="formKey"
                          :is-dark="isDark"
                          :drag-verify-text-color="dragVerifyTextColor"
                          :loading="loading"
                          @submit="handleSubmit"
                          @setup-account="setupAccount"
                          @get-captcha="getCaptcha"
                          @open-mobile="openMobileLogin"
                          @open-qr="openQrLogin"
                          @forget="setAuthPanel('forget')"
                          @register="setAuthPanel('register')"
                          @oauth="handleOAuthLogin"
                          @slider-pass="handleSliderPass"
                          @request-puzzle="handlePuzzleRequest"
                        />
                      </template>

                      <FaLoginMobilePanel
                        v-else-if="loginFlowMode === 'mobile'"
                        @back="backToAccountLogin"
                        @register="setAuthPanel('register')"
                        @success="handleMobileLoginSuccess"
                      />

                      <FaLoginQrPanel
                        v-else-if="loginFlowMode === 'qr'"
                        @back="backToAccountLogin"
                        @register="setAuthPanel('register')"
                      />
                    </template>

                    <FaLoginRegisterPanel
                      v-else-if="authPanel === 'register'"
                      ref="registerPanelRef"
                      v-model:register-agreement-read="registerAgreementRead"
                      v-model:register-form="registerForm"
                      :register-rules="registerRules"
                      :form-key="formKey"
                      :register-loading="registerLoading"
                      :user-agreement-href="userAgreementHref"
                      @submit="submitRegister"
                      @to-login="setAuthPanel('login')"
                      @oauth="handleOAuthLogin"
                    />

                    <FaLoginForgetPanel
                      v-else
                      ref="forgetPanelRef"
                      v-model:forget-form="forgetForm"
                      :forget-rules="forgetRules"
                      :form-key="formKey"
                      :forget-loading="forgetLoading"
                      @submit="submitForget"
                      @to-login="setAuthPanel('login')"
                    />
                  </div>
                </div>
              </div>
            </div>
          </ElScrollbar>
        </div>

        <footer
          class="login-page-footer login-page-footer--pinned shrink-0 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-3"
          :class="panelAlign === 'center' && 'login-page-footer--floating-layout'"
        >
          <div class="login-footer-text text-sm">
            <div class="login-footer-row">
              <a
                :href="configStore.configData?.git_code?.config_value || '#'"
                target="_blank"
                rel="noopener noreferrer"
                class="login-page-footer__link"
              >
                {{ configStore.configData?.copyright?.config_value || "" }}
              </a>
            </div>
            <span class="login-page-footer__sep login-footer-sep-center">|</span>
            <div class="login-footer-row">
              <a
                :href="configStore.configData?.help_doc?.config_value || '#'"
                target="_blank"
                rel="noopener noreferrer"
                class="login-page-footer__link"
              >
                {{ $t("common.help") }}
              </a>
              <span class="login-page-footer__sep">|</span>
              <a
                :href="configStore.configData?.privacy?.config_value || '#'"
                target="_blank"
                rel="noopener noreferrer"
                class="login-page-footer__link"
              >
                {{ $t("common.privacy") }}
              </a>
              <span class="login-page-footer__sep">|</span>
              <a
                :href="configStore.configData?.clause?.config_value || '#'"
                target="_blank"
                rel="noopener noreferrer"
                class="login-page-footer__link"
              >
                {{ $t("common.terms") }}
              </a>
              <span
                v-if="configStore.configData?.keep_record?.config_value"
                class="login-page-footer__sep"
                >|</span
              >
              <span
                v-if="configStore.configData?.keep_record?.config_value"
                class="login-page-footer__record"
              >
                {{ configStore.configData.keep_record.config_value }}
              </span>
            </div>
          </div>
        </footer>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { LocationQuery, RouteLocationRaw } from "vue-router";
import AuthAPI, {
  type CaptchaInfo,
  type LoginFormData,
  type OAuthProvider,
} from "@/api/module_system/auth";

import UserAPI, { type ForgetPasswordForm, type RegisterForm } from "@/api/module_system/user";
import { useConfigStore, useAppStore, useSettingsStore, useUserStore } from "@stores";
import { Auth, HttpError, openOAuthLoginPopup } from "@utils";
import { ElMessage } from "element-plus";
import type { FormRules } from "element-plus";
import type { Account, AccountKey } from "./types";
import { useLoginPanelAlign } from "./components/composables/useLoginPanelAlign";
import type FaLoginAccountForm from "./components/forms/FaLoginAccountForm.vue";
import type FaLoginRegisterPanel from "./components/panels/FaLoginRegisterPanel.vue";
import type FaLoginForgetPanel from "./components/panels/FaLoginForgetPanel.vue";

defineOptions({ name: "Login" });

type AuthPanel = "login" | "register" | "forget";

/** 登录区内：账号密码 ↔ 手机号 ↔ 扫码（扫码 / 手机号为演示交互） */
type LoginFlowMode = "account" | "mobile" | "qr";

const configStore = useConfigStore();
const settingStore = useSettingsStore();
const appStore = useAppStore();
const { isDark } = storeToRefs(settingStore);
const { t, locale } = useI18n();

const { panelAlign } = useLoginPanelAlign();

const authPanel = ref<AuthPanel>("login");
const loginFlowMode = ref<LoginFlowMode>("account");

const panelTitle = computed(() => {
  if (authPanel.value === "forget") return t("login.resetPassword");
  if (
    authPanel.value === "login" &&
    (loginFlowMode.value === "mobile" || loginFlowMode.value === "qr")
  ) {
    return t("login.qrLoginTitle");
  }
  return t("login.title");
});

const panelSubTitle = computed(() => {
  if (authPanel.value === "register") return t("register.subTitle");
  if (authPanel.value === "forget") return t("forgetPassword.subTitle");
  if (authPanel.value === "login" && loginFlowMode.value === "mobile") {
    return t("login.mobileLoginSubTitle");
  }
  if (authPanel.value === "login" && loginFlowMode.value === "qr") {
    return t("login.qrLoginSubTitle");
  }
  return t("login.subTitle");
});

const userAgreementHref = computed(() => configStore.configData?.clause?.config_value || "");

function setAuthPanel(panel: AuthPanel) {
  authPanel.value = panel;
  if (panel !== "login") {
    loginFlowMode.value = "account";
  }
  nextTick(() => {
    accountFormRef.value?.clearValidate?.();
    registerPanelRef.value?.clearValidate?.();
    forgetPanelRef.value?.clearValidate?.();
  });
}

function openMobileLogin() {
  loginFlowMode.value = "mobile";
}

function openQrLogin() {
  loginFlowMode.value = "qr";
}

function backToAccountLogin() {
  loginFlowMode.value = "account";
  nextTick(() => {
    getCaptcha();
    accountFormRef.value?.resetDragVerify?.();
    isPassing.value = false;
    isClickPass.value = false;
  });
}

const OAUTH_POPUP_NAME = "fa-oauth-login";
const OAUTH_RESULT_KEY = "fa-oauth-popup-result";
let oauthPopup: Window | null = null;
let oauthPopupTimer: number | null = null;
const oauthCompleting = ref(false);

function clearOAuthPopupTimer() {
  if (oauthPopupTimer !== null) {
    window.clearInterval(oauthPopupTimer);
    oauthPopupTimer = null;
  }
}

function closeOAuthPopup() {
  clearOAuthPopupTimer();
  if (oauthPopup && !oauthPopup.closed) oauthPopup.close();
  oauthPopup = null;
}

/** opener 可能被第三方平台的 COOP 断开，结果同时写入同源 localStorage。 */
function consumeOAuthPopupResult(): boolean {
  const raw = localStorage.getItem(OAUTH_RESULT_KEY);
  if (!raw) return false;
  localStorage.removeItem(OAUTH_RESULT_KEY);
  try {
    const result = JSON.parse(raw) as { type?: string; message?: string };
    if (result.type === "fa-oauth-success") {
      closeOAuthPopup();
      void finishOAuthFromPopup();
    } else if (result.type === "fa-oauth-error") {
      closeOAuthPopup();
      ElMessage.error(result.message || t("login.oauthLoginFailed"));
    }
  } catch {
    // 非法结果直接忽略
  }
  return true;
}

function handleOAuthLogin(provider: OAuthProvider) {
  closeOAuthPopup();
  localStorage.removeItem(OAUTH_RESULT_KEY);
  oauthPopup = openOAuthLoginPopup(provider);
  if (!oauthPopup) {
    ElMessage.warning(t("login.oauthPopupBlocked"));
    return;
  }
  oauthPopup.focus();
  // 用户手动关闭弹窗时释放引用；成功消息会由 finishOAuthFromPopup 清理。
  oauthPopupTimer = window.setInterval(() => {
    if (consumeOAuthPopupResult()) return;
    if (!oauthPopup || oauthPopup.closed) closeOAuthPopup();
  }, 500);
}

async function finishOAuthFromPopup() {
  if (oauthCompleting.value) return;
  oauthCompleting.value = true;
  loading.value = true;
  try {
    await userStore.refreshTokenFn();
    await userStore.getUserInfo();
    await configStore.getConfig(true);
    userStore.setLoginStatus(true);
    ElNotification({
      title: t("login.oauthNoticeTitle"),
      message: t("login.oauthLoginSuccess"),
      type: "success",
    });
    closeOAuthPopup();
    await router.replace(resolveRedirectTarget(route.query));
    if (settingStore.showGuide) appStore.showGuide(true);
  } catch (error) {
    console.error("[Login] OAuth popup:", error);
    ElMessage.error(t("login.oauthLoginFailed"));
  } finally {
    oauthCompleting.value = false;
    loading.value = false;
  }
}

function handleOAuthStorage(event: StorageEvent) {
  if (event.key === OAUTH_RESULT_KEY && event.newValue) consumeOAuthPopupResult();
}

function handleOAuthMessage(event: MessageEvent) {
  if (event.origin !== window.location.origin) return;
  const data = event.data as { type?: string; message?: string } | null;
  if (!data || typeof data.type !== "string") return;
  if (data.type === "fa-oauth-success") {
    closeOAuthPopup();
    void finishOAuthFromPopup();
  } else if (data.type === "fa-oauth-error") {
    closeOAuthPopup();
    ElMessage.error(data.message || t("login.oauthLoginFailed"));
  }
}

async function handleMobileLoginSuccess() {
  await router.replace(resolveRedirectTarget(route.query));
}

function oauthRedirectTarget(query: Record<string, unknown>): RouteLocationRaw {
  const rest: Record<string, unknown> = { ...query };
  delete rest.oauth_error;
  delete rest.access_token;
  delete rest.refresh_token;
  delete rest.token_type;
  return resolveRedirectTarget(rest as LocationQuery);
}

async function tryConsumeOAuthCallback() {
  const q = route.query;
  const oauthError = q.oauth_error as string | undefined;
  const access = q.access_token as string | undefined;
  const oauthSession = q.oauth === "1";

  if (!oauthError && !access && !oauthSession) return;

  // 弹窗授权：在弹窗内完成会话恢复，然后通知 opener；不把弹窗导航到后台首页。
  const isOAuthPopup = Boolean(window.opener && window.opener !== window && !window.opener.closed);
  if (isOAuthPopup) {
    const notify = (type: "fa-oauth-success" | "fa-oauth-error", message?: string) => {
      const payload = { type, message, at: Date.now() };
      try {
        localStorage.setItem(OAUTH_RESULT_KEY, JSON.stringify(payload));
      } catch {
        // localStorage 不可用时仍尝试 postMessage
      }
      try {
        window.opener?.postMessage(payload, window.location.origin);
      } catch {
        // opener 可能已关闭或跨域被隔离；忽略即可
      }
    };
    if (oauthError) {
      notify("fa-oauth-error", decodeURIComponent(oauthError));
      window.close();
      return;
    }
    try {
      await userStore.refreshTokenFn();
      await userStore.getUserInfo();
      await configStore.getConfig(true);
      userStore.setLoginStatus(true);
      notify("fa-oauth-success");
    } catch (error) {
      console.error("[Login] OAuth popup callback:", error);
      notify("fa-oauth-error", t("login.oauthLoginFailed"));
    }
    window.close();
    return;
  }

  const rest: Record<string, unknown> = { ...q };
  delete rest.oauth_error;
  delete rest.access_token;
  delete rest.refresh_token;
  delete rest.token_type;
  delete rest.oauth;

  if (oauthError) {
    ElMessage.error(decodeURIComponent(oauthError));
    await router.replace({ path: route.path, query: rest as LocationQuery });
    return;
  }

  if (oauthSession) {
    try {
      await userStore.refreshTokenFn();
      await userStore.getUserInfo();
      await configStore.getConfig(true);
      userStore.setLoginStatus(true);
      ElNotification({
        title: t("login.oauthNoticeTitle"),
        message: t("login.oauthLoginSuccess"),
        type: "success",
      });
      await router.replace(oauthRedirectTarget(rest as Record<string, unknown>));
      if (settingStore.showGuide) {
        appStore.showGuide(true);
      }
    } catch (error) {
      console.error("[Login] OAuth session:", error);
      ElMessage.error(t("login.oauthLoginFailed"));
      await router.replace({ path: route.path, query: rest as LocationQuery });
    }
    return;
  }

  if (access) {
    try {
      // refresh token 由后端写入 HttpOnly Cookie，URL 不再携带
      Auth.setTokens(access, undefined, true);
      userStore.setToken(access, "");
      userStore.setLoginStatus(true);
      ElNotification({
        title: t("login.oauthNoticeTitle"),
        message: t("login.oauthLoginSuccess"),
        type: "success",
      });
      await router.replace(oauthRedirectTarget(rest as Record<string, unknown>));
      if (settingStore.showGuide) {
        appStore.showGuide(true);
      }
    } catch (error) {
      console.error("[Login] OAuth callback:", error);
      ElMessage.error(t("login.oauthLoginFailed"));
      await router.replace({ path: route.path, query: rest as LocationQuery });
    }
  }
}

const dragVerifyTextColor = computed(() =>
  isDark.value ? "rgba(255, 255, 255, 0.45)" : "var(--fa-gray-700)"
);
const formKey = ref(0);

watch(locale, () => {
  formKey.value++;
});

watch(authPanel, (panel) => {
  if (panel !== "login") return;
  if (loginFlowMode.value !== "account") return;
  getCaptcha();
  accountFormRef.value?.resetDragVerify?.();
  isPassing.value = false;
  isClickPass.value = false;
});

const showDemoLogin = import.meta.env.VITE_APP_SHOW_DEMO_LOGIN === "true";

const accounts = computed<Account[]>(() =>
  !showDemoLogin
    ? []
    : [
        {
          key: "super",
          label: t("login.roles.super"),
          username: "super",
          password: "123456",
          roles: ["R_SUPER"],
        },
        {
          key: "admin",
          label: t("login.roles.admin"),
          username: "admin",
          password: "123456",
          roles: ["R_ADMIN"],
        },
        {
          key: "user",
          label: t("login.roles.user"),
          username: "user",
          password: "123456",
          roles: ["R_USER"],
        },
      ]
);

const demoAccountKey = ref<AccountKey>("super");
const userStore = useUserStore();
const router = useRouter();
const route = useRoute();
const isPassing = ref(false);
const isClickPass = ref(false);

const accountFormRef = ref<InstanceType<typeof FaLoginAccountForm> | null>(null);
const registerPanelRef = ref<InstanceType<typeof FaLoginRegisterPanel> | null>(null);
const forgetPanelRef = ref<InstanceType<typeof FaLoginForgetPanel> | null>(null);

const loading = ref(false);
const registerLoading = ref(false);
const forgetLoading = ref(false);
const codeLoading = ref(true);

const registerAgreementRead = ref(false);

const registerForm = reactive<RegisterForm>({
  username: "",
  name: "",
  password: "",
  confirmPassword: "",
});

const forgetForm = reactive<ForgetPasswordForm>({
  username: "",
});

const validateRegisterPassword = (_rule: unknown, value: string, callback: (e?: Error) => void) => {
  if (!value) {
    callback(new Error(t("login.message.password.required")));
    return;
  }
  if (registerForm.confirmPassword) {
    registerPanelRef.value?.validateField?.("confirmPassword");
  }
  callback();
};

const validateRegisterConfirm = (_rule: unknown, value: string, callback: (e?: Error) => void) => {
  if (!value) {
    callback(new Error(t("login.message.password.required")));
    return;
  }
  if (value !== registerForm.password) {
    callback(new Error(t("login.message.password.inconformity")));
    return;
  }
  callback();
};

const registerRules = computed<FormRules<RegisterForm>>(() => ({
  username: [{ required: true, message: t("login.message.username.required"), trigger: "blur" }],
  name: [{ required: true, message: "请输入昵称", trigger: "blur" }],
  password: [
    { required: true, validator: validateRegisterPassword, trigger: "blur" },
    { min: 6, message: t("login.message.password.min"), trigger: "blur" },
  ],
  confirmPassword: [
    { required: true, message: t("login.message.password.required"), trigger: "blur" },
    { min: 6, message: t("login.message.password.min"), trigger: "blur" },
    { validator: validateRegisterConfirm, trigger: "blur" },
  ],
}));

const forgetRules = computed<FormRules<ForgetPasswordForm>>(() => ({
  username: [{ required: true, message: t("login.message.username.required"), trigger: "blur" }],
}));

const loginForm = reactive<LoginFormData>({
  username: "",
  password: "",
  captcha_key: "",
  remember: true,
  login_type: "PC端",
});

// —— 登录页背景 ——
const loginBgStyle = computed(() => {
  const bg = configStore.configData?.login_bg?.config_value?.trim();
  return bg
    ? { backgroundImage: `url(${bg})`, backgroundSize: "cover", backgroundPosition: "center" }
    : {};
});

const captchaState = reactive<CaptchaInfo>({
  enable: false,
  key: "",
  img_base: "",
  piece_base: "",
  piece_y: 0,
  piece_width: 55,
  piece_height: 48,
  bg_width: 320,
  bg_height: 160,
});

const rules = computed<FormRules>(() => {
  const base: FormRules = {
    username: [
      {
        required: true,
        trigger: "blur",
        message: t("login.message.username.required"),
      },
    ],
    password: [
      {
        required: true,
        trigger: "blur",
        message: t("login.message.password.required"),
      },
      {
        min: 6,
        message: t("login.message.password.min"),
        trigger: "blur",
      },
    ],
  };
  return base;
});

function setupAccount(key: AccountKey) {
  const selected = accounts.value.find((a: Account) => a.key === key);
  demoAccountKey.value = key;
  loginForm.username = selected?.username ?? "";
  loginForm.password = selected?.password ?? "";
}

const captchaRequestSeq = ref(0);
let captchaRetryTimer: ReturnType<typeof setTimeout> | undefined;

function clearCaptchaRetry() {
  if (captchaRetryTimer) {
    clearTimeout(captchaRetryTimer);
    captchaRetryTimer = undefined;
  }
}

/**
 * 获取拼图验证码。
 * onMounted / onActivated / route watch 会并发触发，只允许最新请求写入状态；
 * 网络抖动时自动重试，不能因为一次失败就把验证码永久隐藏。
 */
async function getCaptcha(attempt = 0) {
  clearCaptchaRetry();
  const seq = ++captchaRequestSeq.value;
  if (attempt === 0) codeLoading.value = true;

  try {
    const response = await AuthAPI.getCaptcha();
    if (seq !== captchaRequestSeq.value) return;
    const data = response.data.data;
    if (!data) throw new Error("验证码响应为空");

    loginForm.captcha_key = data.key;
    captchaState.img_base = data.img_base ?? "";
    captchaState.piece_base = data.piece_base ?? "";
    captchaState.piece_y = data.piece_y ?? 0;
    captchaState.piece_width = data.piece_width ?? 55;
    captchaState.piece_height = data.piece_height ?? 48;
    captchaState.bg_width = data.bg_width ?? 320;
    captchaState.bg_height = data.bg_height ?? 160;
    captchaState.enable = Boolean(data.enable);
    // 重置滑块状态
    isPassing.value = false;
    isClickPass.value = false;
  } catch {
    if (seq !== captchaRequestSeq.value) return;
    // 已有验证码时保留最后一张，避免网络抖动让 UI 直接消失
    if (attempt < 2) {
      captchaRetryTimer = setTimeout(() => getCaptcha(attempt + 1), 600 * (attempt + 1));
    } else if (!captchaState.img_base) {
      captchaState.enable = false;
      loginForm.captcha_key = "";
    }
  } finally {
    if (seq === captchaRequestSeq.value) codeLoading.value = false;
  }
}

/** 每次点击入口都换一张新题，再打开弹窗 */
async function handlePuzzleRequest() {
  await getCaptcha();
  accountFormRef.value?.openPuzzle?.();
}

/** 拼图滑块释放后交给后端校验位置 */
async function handleSliderPass(position: number) {
  if (!loginForm.captcha_key) return;
  try {
    await AuthAPI.sliderComplete(loginForm.captcha_key, position);
    isPassing.value = true;
  } catch {
    isPassing.value = false;
    accountFormRef.value?.resetDragVerify?.();
    await getCaptcha();
  }
}

function resolveRedirectTarget(query: LocationQuery): RouteLocationRaw {
  const defaultPath = "/";
  const rawRedirect = (query.redirect as string) || defaultPath;
  try {
    const resolved = router.resolve(rawRedirect);
    return {
      path: resolved.path,
      query: resolved.query,
    };
  } catch {
    return { path: defaultPath };
  }
}

onMounted(async () => {
  if (showDemoLogin) setupAccount("super");
  // 验证码与初始化配置互不依赖，并行加载，避免串行等待拖慢首屏。
  const configPromise = configStore.getConfig(true);
  getCaptcha();
  await configPromise;
  window.addEventListener("message", handleOAuthMessage);
  window.addEventListener("storage", handleOAuthStorage);
  await tryConsumeOAuthCallback();
  if (userStore.isLogin) {
    await router.replace(resolveRedirectTarget(route.query));
    return;
  }
});

onActivated(() => {
  if (authPanel.value !== "login" || loginFlowMode.value !== "account") return;
  getCaptcha();
});

onBeforeUnmount(() => {
  clearCaptchaRetry();
  captchaRequestSeq.value++;
  window.removeEventListener("message", handleOAuthMessage);
  window.removeEventListener("storage", handleOAuthStorage);
  closeOAuthPopup();
});

function retryCaptchaWhenVisible() {
  if (document.visibilityState !== "visible") return;
  if (authPanel.value !== "login" || loginFlowMode.value !== "account") return;
  getCaptcha();
}

onMounted(() => {
  window.addEventListener("online", retryCaptchaWhenVisible);
  document.addEventListener("visibilitychange", retryCaptchaWhenVisible);
});

onBeforeUnmount(() => {
  window.removeEventListener("online", retryCaptchaWhenVisible);
  document.removeEventListener("visibilitychange", retryCaptchaWhenVisible);
});

watch(
  () => route.fullPath,
  () => {
    if (authPanel.value !== "login" || loginFlowMode.value !== "account") return;
    getCaptcha();
  }
);

const handleSubmit = async () => {
  if (loading.value || !accountFormRef.value) return;
  loading.value = true;

  try {
    const valid = await accountFormRef.value.validate?.();
    if (!valid) return;

    if (captchaState.enable && !isPassing.value) {
      isClickPass.value = true;
      return;
    }

    await userStore.login(loginForm);
    await router.replace(resolveRedirectTarget(route.query));

    if (settingStore.showGuide) {
      appStore.showGuide(true);
    }
  } catch (error) {
    // 自增 formKey 强制重新挂载表单（滑块自动重置为初始状态）
    formKey.value++;
    await getCaptcha();
    if (!(error instanceof HttpError)) {
      console.error("[Login] Unexpected error:", error);
      ElNotification({
        title: "提示",
        message: error instanceof Error ? error.message : String(error),
        type: "error",
      });
    }
  } finally {
    loading.value = false;
  }
};

async function submitRegister() {
  if (registerLoading.value) return;
  if (!registerAgreementRead.value) {
    ElMessage.warning(t("login.message.agree.required"));
    return;
  }
  if (!registerPanelRef.value) return;
  registerLoading.value = true;
  try {
    await registerPanelRef.value.validate?.();
    await UserAPI.register(registerForm);
    // 注册成功后自动填充登录表单并提交
    loginForm.username = registerForm.username;
    loginForm.password = registerForm.password;
    registerForm.username = "";
    registerForm.password = "";
    registerForm.confirmPassword = "";
    registerForm.name = "";
    registerAgreementRead.value = false;
    setAuthPanel("login");
    await handleSubmit();
  } catch (error) {
    console.error("[Login] register:", error);
  } finally {
    registerLoading.value = false;
  }
}

async function submitForget() {
  if (forgetLoading.value || !forgetPanelRef.value) return;
  forgetLoading.value = true;
  try {
    await forgetPanelRef.value.validate?.();
    await UserAPI.forgetPassword(forgetForm);
    forgetForm.username = "";
    setAuthPanel("login");
  } catch (error) {
    console.error("[Login] forget password:", error);
  } finally {
    forgetLoading.value = false;
  }
}
</script>
