<template>
  <FaDialog
    v-model="visible"
    :title="t('topBar.user.switchAccount')"
    width="min(620px, 94vw)"
    append-to-body
    :close-on-click-modal="false"
    :before-close="handleBeforeClose"
    @closed="resetState"
  >
    <div class="fa-switch-account">
      <p class="fa-switch-account__subtitle">
        {{ t("topBar.switchAccountDialog.subtitle") }}
      </p>

      <section class="fa-switch-account__section">
        <div class="fa-switch-account__section-head">
          <h4 class="fa-switch-account__section-title">
            {{ t("topBar.switchAccountDialog.currentAccount") }}
          </h4>
        </div>
        <div class="fa-switch-account__current">
          <span class="fa-switch-account__avatar" aria-hidden="true">
            <FaSvgIcon icon="ri:user-3-line" />
          </span>
          <span class="fa-switch-account__identity">
            <strong class="fa-switch-account__name">{{ currentAccountLabel }}</strong>
            <span v-if="currentUsername" class="fa-switch-account__username">
              {{ currentUsername }}
            </span>
          </span>
          <span class="fa-switch-account__current-tag">
            {{ t("topBar.switchAccountDialog.activeTag") }}
          </span>
        </div>
      </section>

      <section class="fa-switch-account__section">
        <div class="fa-switch-account__section-head">
          <h4 class="fa-switch-account__section-title">
            {{ t("topBar.switchAccountDialog.chooseAccount") }}
          </h4>
          <span class="fa-switch-account__section-hint">
            {{ t("topBar.switchAccountDialog.chooseHint") }}
          </span>
        </div>

        <div
          v-if="alternativeAccounts.length"
          class="fa-switch-account__list"
          role="radiogroup"
          :aria-label="t('topBar.switchAccountDialog.chooseAccount')"
        >
          <button
            v-for="account in alternativeAccounts"
            :key="account.key"
            type="button"
            role="radio"
            :aria-checked="selectedKey === account.key"
            :disabled="switching"
            class="fa-switch-account__account"
            :class="{ 'is-selected': selectedKey === account.key }"
            @click="selectAccount(account)"
          >
            <span class="fa-switch-account__account-icon" aria-hidden="true">
              <FaSvgIcon :icon="ACCOUNT_ICONS[account.key]" />
            </span>
            <span class="fa-switch-account__account-copy">
              <strong class="fa-switch-account__account-name">{{ account.label }}</strong>
              <span class="fa-switch-account__account-username">{{ account.username }}</span>
            </span>
            <span class="fa-switch-account__radio" aria-hidden="true">
              <FaSvgIcon v-if="selectedKey === account.key" icon="ri:check-line" />
            </span>
          </button>
        </div>
        <p v-else class="fa-switch-account__empty">
          {{ t("topBar.switchAccountDialog.noOtherAccount") }}
        </p>
      </section>

      <section v-if="selectedAccount" class="fa-switch-account__verify">
        <div class="fa-switch-account__verify-head">
          <div>
            <h4 class="fa-switch-account__verify-title">
              {{ t("topBar.switchAccountDialog.verifyTitle", { name: selectedAccount.label }) }}
            </h4>
            <p class="fa-switch-account__verify-hint">
              {{ t("topBar.switchAccountDialog.verifyHint") }}
            </p>
          </div>
          <span class="fa-switch-account__verify-target">
            <FaSvgIcon icon="ri:exchange-line" aria-hidden="true" />
            {{ selectedAccount.username }}
          </span>
        </div>

        <ElForm
          ref="verifyFormRef"
          :model="form"
          :rules="rules"
          label-position="top"
          class="fa-switch-account__form"
          @submit.prevent="handleSubmit"
        >
          <ElFormItem
            :label="t('topBar.switchAccountDialog.passwordLabel')"
            prop="password"
            class="fa-switch-account__field"
          >
            <ElInput
              ref="passwordInputRef"
              v-model.trim="form.password"
              type="password"
              show-password
              clearable
              autocomplete="off"
              :disabled="switching"
              :placeholder="
                t('topBar.switchAccountDialog.passwordPlaceholder', {
                  name: selectedAccount.label,
                })
              "
            >
              <template #prefix>
                <ElIcon>
                  <FaSvgIcon icon="ri:lock-2-line" />
                </ElIcon>
              </template>
            </ElInput>
          </ElFormItem>
        </ElForm>

        <div v-if="captchaState.enable && captchaState.img_base" class="fa-switch-account__puzzle">
          <FaPuzzleCaptcha
            ref="puzzleRef"
            :bg-image="captchaState.img_base"
            :piece-image="captchaState.piece_base"
            :piece-y="captchaState.piece_y"
            :piece-width="captchaState.piece_width"
            :piece-height="captchaState.piece_height"
            :bg-width="captchaState.bg_width"
            :bg-height="captchaState.bg_height"
            :passed="isPassing"
            :loading="captchaLoading && Boolean(captchaState.img_base)"
            :text="t('login.puzzleText')"
            :title-text="t('login.puzzleTitle')"
            :success-text="t('login.sliderSuccessText')"
            :close-text="t('common.closeAction')"
            :entry-text="t('login.puzzleEntry')"
            @verify="handleSliderPass"
            @request="handlePuzzleRequest"
            @refresh="loadCaptcha()"
          />
          <p v-if="isClickPass && !isPassing" class="fa-switch-account__captcha-error" role="alert">
            {{ t("login.placeholder.slider") }}
          </p>
        </div>
        <div
          v-else-if="captchaLoading"
          class="fa-switch-account__captcha-status"
          role="status"
          aria-live="polite"
        >
          <span class="fa-switch-account__spinner" aria-hidden="true" />
          <span>{{ t("topBar.switchAccountDialog.captchaLoading") }}</span>
        </div>
        <div
          v-else-if="!captchaLoaded"
          class="fa-switch-account__captcha-status is-error"
          role="alert"
        >
          <span>{{ t("topBar.switchAccountDialog.captchaLoadFailed") }}</span>
          <ElButton link type="primary" size="small" @click="loadCaptcha()">
            {{ t("common.retry") }}
          </ElButton>
        </div>
      </section>

      <p class="fa-switch-account__tip">
        <FaSvgIcon icon="ri:shield-check-line" aria-hidden="true" />
        <span>{{ t("topBar.switchAccountDialog.tip") }}</span>
      </p>
    </div>

    <template #footer>
      <div class="fa-switch-account__footer">
        <ElButton :disabled="switching" @click="closeDialog">
          {{ t("common.cancel") }}
        </ElButton>
        <ElButton
          type="primary"
          :loading="switching"
          :disabled="switching || !selectedAccount"
          @click="handleSubmit"
        >
          {{
            switching
              ? t("topBar.switchAccountDialog.submitting")
              : t("topBar.switchAccountDialog.submit")
          }}
        </ElButton>
      </div>
    </template>
  </FaDialog>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import type { FormInstance, FormRules, InputInstance } from "element-plus";
import AuthAPI, { type CaptchaInfo, type LoginFormData } from "@/api/module_system/auth";
import FaDialog from "@/components/modal/fa-dialog/index.vue";
import FaPuzzleCaptcha from "@/components/forms/fa-puzzle-captcha/index.vue";
import { useMessageStore, useNoticeStore, useUserStore, useWorktabStore } from "@stores";
import { Auth, isDemoLoginEnabled, reloadSwitchAccountPage, saveSwitchAccountToast } from "@utils";
import { createDemoAccounts } from "@/views/module_system/auth/login/accounts";
import type { Account, AccountKey } from "@/views/module_system/auth/login/types";

defineOptions({ name: "FaSwitchAccountDialog" });

interface Props {
  modelValue: boolean;
}

const props = defineProps<Props>();
const emit = defineEmits<{
  "update:modelValue": [value: boolean];
}>();

const { t } = useI18n();
const userStore = useUserStore();
const { info: userInfo } = storeToRefs(userStore);
const showDemoLogin = isDemoLoginEnabled();

const ACCOUNT_ICONS: Record<AccountKey, string> = {
  super: "ri:shield-user-line",
  admin: "ri:user-settings-line",
  user: "ri:user-3-line",
};

const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit("update:modelValue", value),
});

const allAccounts = computed<Account[]>(() => (showDemoLogin ? createDemoAccounts(t) : []));

const currentUsername = computed(() => {
  const username = (userInfo.value as { username?: string })?.username;
  return typeof username === "string" ? username.trim() : "";
});

const currentAccount = computed(() =>
  allAccounts.value.find((account) => account.username === currentUsername.value)
);

const currentAccountLabel = computed(() => {
  if (currentAccount.value) return currentAccount.value.label;
  return (userInfo.value as { name?: string })?.name || currentUsername.value || "—";
});

const alternativeAccounts = computed(() =>
  allAccounts.value.filter((account) => account.username !== currentUsername.value)
);

const selectedKey = ref<AccountKey | "">("");
const selectedAccount = computed(
  () => allAccounts.value.find((account) => account.key === selectedKey.value) || null
);

const verifyFormRef = ref<FormInstance>();
const passwordInputRef = ref<InputInstance>();
const puzzleRef = ref<InstanceType<typeof FaPuzzleCaptcha> | null>(null);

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

const form = reactive<LoginFormData>({
  username: "",
  password: "",
  captcha_key: "",
});

const rules = computed<FormRules>(() => ({
  password: [
    {
      required: true,
      trigger: "blur",
      message: t("login.message.password.required"),
    },
    {
      min: 6,
      trigger: "blur",
      message: t("login.message.password.min"),
    },
  ],
}));

const switching = ref(false);
const isPassing = ref(false);
const isClickPass = ref(false);
const captchaLoading = ref(false);
const captchaLoaded = ref(false);

let captchaSeq = 0;
let captchaRetryTimer: ReturnType<typeof setTimeout> | undefined;

function clearCaptchaRetry(): void {
  if (captchaRetryTimer !== undefined) {
    clearTimeout(captchaRetryTimer);
    captchaRetryTimer = undefined;
  }
}

function invalidateCaptchaRequests(): void {
  captchaSeq++;
  clearCaptchaRetry();
  captchaLoading.value = false;
}

function resetCaptchaState(): void {
  captchaState.enable = false;
  captchaState.key = "";
  captchaState.img_base = "";
  captchaState.piece_base = "";
  captchaState.piece_y = 0;
  captchaState.piece_width = 55;
  captchaState.piece_height = 48;
  captchaState.bg_width = 320;
  captchaState.bg_height = 160;
  form.captcha_key = "";
  isPassing.value = false;
  isClickPass.value = false;
  captchaLoaded.value = false;
}

function resetState(): void {
  invalidateCaptchaRequests();
  resetCaptchaState();
  switching.value = false;
  selectedKey.value = "";
  form.username = "";
  form.password = "";
  nextTick(() => verifyFormRef.value?.clearValidate());
}

/**
 * 获取一张新的拼图验证码。
 * 请求可能因切换账号/关闭弹窗而失效，只接受最新一次请求的结果；
 * 网络抖动自动重试，仍失败时保留手动重试入口，不把验证码静默隐藏。
 */
async function loadCaptcha(attempt = 0): Promise<void> {
  clearCaptchaRetry();
  const seq = ++captchaSeq;
  captchaLoading.value = true;
  let retryScheduled = false;

  try {
    const response = await AuthAPI.getCaptcha();
    if (seq !== captchaSeq) return;
    const data = response.data.data;
    if (!data) throw new Error("验证码响应为空");
    if (data.enable && (!data.img_base || !data.piece_base)) {
      throw new Error("验证码响应缺少图片");
    }

    form.captcha_key = data.key;
    captchaState.enable = Boolean(data.enable);
    captchaState.key = data.key;
    captchaState.img_base = data.img_base ?? "";
    captchaState.piece_base = data.piece_base ?? "";
    captchaState.piece_y = data.piece_y ?? 0;
    captchaState.piece_width = data.piece_width ?? 55;
    captchaState.piece_height = data.piece_height ?? 48;
    captchaState.bg_width = data.bg_width ?? 320;
    captchaState.bg_height = data.bg_height ?? 160;
    isPassing.value = false;
    isClickPass.value = false;
    captchaLoaded.value = true;
  } catch {
    if (seq !== captchaSeq) return;
    if (attempt < 2) {
      retryScheduled = true;
      captchaRetryTimer = setTimeout(() => void loadCaptcha(attempt + 1), 600 * (attempt + 1));
    } else {
      // 重试耗尽：清掉可能已失效的题目，让用户明确看到重试入口。
      resetCaptchaState();
      puzzleRef.value?.reset();
    }
  } finally {
    if (seq === captchaSeq && !retryScheduled) {
      captchaLoading.value = false;
    }
  }
}

function selectAccount(account: Account): void {
  if (switching.value) return;
  if (selectedKey.value === account.key) {
    void nextTick(() => passwordInputRef.value?.focus());
    return;
  }

  selectedKey.value = account.key;
  form.username = account.username;
  form.password = account.password;
  invalidateCaptchaRequests();
  resetCaptchaState();
  puzzleRef.value?.reset();
  void loadCaptcha();
  void nextTick(() => passwordInputRef.value?.focus());
}

/** 每次点击入口都先换一张新题，再打开拼图弹层。 */
async function handlePuzzleRequest(): Promise<void> {
  await loadCaptcha();
  if (captchaState.enable && captchaState.img_base) {
    puzzleRef.value?.open();
  }
}

/** 拼图滑块释放后交给后端校验位置。 */
async function handleSliderPass(position: number): Promise<void> {
  if (!form.captcha_key) return;
  try {
    await AuthAPI.sliderComplete(form.captcha_key, position);
    isPassing.value = true;
  } catch {
    isPassing.value = false;
    puzzleRef.value?.reset();
    await loadCaptcha();
  }
}

function clearAccountScopedState(): void {
  // 这三个 store 会落盘；仅靠 reload 清不掉其他账号的页签、通知和搜索历史。
  useWorktabStore().clearAll();
  useNoticeStore().clearUserInfo();
  useMessageStore().reset();
  userStore.setSearchHistory([]);
}

function switchToNewSession(accessToken: string): void {
  Auth.setTokens(accessToken, undefined, Auth.getRememberMe());
  try {
    clearAccountScopedState();
  } catch (error) {
    // 清理失败不能阻止刷新；刷新后内存状态仍会重置。
    console.error("[switch-account] clear account scoped state failed", error);
  }
  saveSwitchAccountToast(
    t("topBar.switchAccountDialog.success", {
      name: selectedAccount.value?.label || form.username,
    })
  );
  visible.value = false;
  reloadSwitchAccountPage();
}

async function handleSubmit(): Promise<void> {
  if (switching.value || !selectedAccount.value) return;
  if (!verifyFormRef.value) return;

  try {
    await verifyFormRef.value.validate();
  } catch {
    return;
  }

  if (captchaState.enable && !isPassing.value) {
    isClickPass.value = true;
    return;
  }
  isClickPass.value = false;
  switching.value = true;

  try {
    const response = await AuthAPI.login({
      ...form,
      captcha_key: form.captcha_key,
      remember: Auth.getRememberMe(),
      login_type: "PC端",
    });
    const accessToken = response.data.data?.access_token || "";
    if (!accessToken) throw new Error("登录响应缺少 access_token");
    switchToNewSession(accessToken);
  } catch {
    // 旧会话的刷新 Cookie 未动，验证失败可以继续使用当前账号。
    isPassing.value = false;
    isClickPass.value = false;
    puzzleRef.value?.reset();
    await loadCaptcha();
  } finally {
    switching.value = false;
  }
}

function handleBeforeClose(done: () => void): void {
  if (!switching.value) done();
}

function closeDialog(): void {
  if (!switching.value) visible.value = false;
}

watch(
  () => props.modelValue,
  (isOpen) => {
    if (isOpen) {
      resetState();
    } else {
      invalidateCaptchaRequests();
    }
  },
  { immediate: true }
);

onBeforeUnmount(() => {
  invalidateCaptchaRequests();
});
</script>

<style scoped>
.fa-switch-account {
  display: flex;
  flex-direction: column;
  gap: var(--fa-space-4, 16px);
  font-size: 14px;
  line-height: 1.5;
  color: var(--el-text-color-primary);
}

.fa-switch-account__subtitle {
  margin: 0;
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.fa-switch-account__section-head {
  display: flex;
  flex-wrap: wrap;
  gap: var(--fa-space-2, 8px);
  align-items: baseline;
  margin-bottom: var(--fa-space-2, 8px);
}

.fa-switch-account__section-title,
.fa-switch-account__verify-title {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
}

.fa-switch-account__section-hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.fa-switch-account__current {
  display: flex;
  gap: var(--fa-space-3, 12px);
  align-items: center;
  padding: 12px 14px;
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: var(--fa-radius-md, 12px);
}

.fa-switch-account__avatar,
.fa-switch-account__account-icon {
  display: grid;
  flex-shrink: 0;
  place-items: center;
  width: 34px;
  height: 34px;
  font-size: 18px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 12%, transparent);
  border-radius: 50%;
}

.fa-switch-account__identity {
  display: flex;
  flex: 1;
  gap: var(--fa-space-2, 8px);
  align-items: baseline;
  min-width: 0;
}

.fa-switch-account__name {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 14px;
  font-weight: 600;
  white-space: nowrap;
}

.fa-switch-account__username {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.fa-switch-account__current-tag {
  flex-shrink: 0;
  padding: 3px 9px;
  font-size: 12px;
  font-weight: 500;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: var(--fa-radius-pill, 999px);
}

.fa-switch-account__list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: var(--fa-space-2, 8px);
}

.fa-switch-account__account {
  display: flex;
  gap: 10px;
  align-items: center;
  width: 100%;
  padding: 10px 12px;
  font: inherit;
  color: inherit;
  text-align: left;
  cursor: pointer;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: var(--fa-radius-md, 12px);
  transition:
    border-color 0.18s ease,
    background-color 0.18s ease,
    box-shadow 0.18s ease;
}

.fa-switch-account__account:hover:not(:disabled) {
  background: var(--el-fill-color-light);
  border-color: var(--el-color-primary-light-5);
}

.fa-switch-account__account:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
}

.fa-switch-account__account.is-selected {
  background: color-mix(in srgb, var(--el-color-primary) 8%, transparent);
  border-color: var(--el-color-primary);
}

.fa-switch-account__account:disabled {
  cursor: not-allowed;
  opacity: 0.65;
}

.fa-switch-account__account-icon {
  width: 30px;
  height: 30px;
  font-size: 16px;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color);
}

.fa-switch-account__account.is-selected .fa-switch-account__account-icon {
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 12%, transparent);
}

.fa-switch-account__account-copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.fa-switch-account__account-name {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
}

.fa-switch-account__account-username {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.fa-switch-account__radio {
  display: grid;
  flex-shrink: 0;
  place-items: center;
  width: 18px;
  height: 18px;
  font-size: 12px;
  color: var(--el-color-white);
  border: 1px solid var(--el-border-color);
  border-radius: 50%;
}

.fa-switch-account__account.is-selected .fa-switch-account__radio {
  background: var(--el-color-primary);
  border-color: var(--el-color-primary);
}

.fa-switch-account__empty {
  padding: 12px 14px;
  margin: 0;
  font-size: 13px;
  color: var(--el-text-color-secondary);
  border: 1px dashed var(--el-border-color-lighter);
  border-radius: var(--fa-radius-md, 12px);
}

.fa-switch-account__verify {
  display: flex;
  flex-direction: column;
  gap: var(--fa-space-3, 12px);
  padding: 14px 16px;
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: var(--fa-radius-md, 12px);
}

.fa-switch-account__verify-head {
  display: flex;
  flex-wrap: wrap;
  gap: var(--fa-space-3, 12px);
  align-items: flex-start;
  justify-content: space-between;
}

.fa-switch-account__verify-title {
  margin-bottom: 4px;
}

.fa-switch-account__verify-hint {
  margin: 0;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.fa-switch-account__verify-target {
  display: inline-flex;
  gap: 4px;
  align-items: center;
  padding: 3px 8px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
  background: var(--el-bg-color);
  border-radius: var(--fa-radius-pill, 999px);
}

.fa-switch-account__field {
  margin-bottom: 0;
}

.fa-switch-account__puzzle {
  min-width: 0;
}

.fa-switch-account__captcha-error {
  margin: 6px 0 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--el-color-danger);
}

.fa-switch-account__captcha-status {
  display: flex;
  flex-wrap: wrap;
  gap: var(--fa-space-2, 8px);
  align-items: center;
  padding: 10px 12px;
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--el-text-color-secondary);
  background: var(--el-bg-color);
  border: 1px dashed var(--el-border-color);
  border-radius: var(--fa-radius-md, 12px);
}

.fa-switch-account__captcha-status.is-error {
  color: var(--el-color-danger);
}

.fa-switch-account__spinner {
  flex-shrink: 0;
  width: 14px;
  height: 14px;
  border: 2px solid var(--el-border-color);
  border-top-color: var(--el-color-primary);
  border-radius: 50%;
  animation: fa-switch-account-spin 0.8s linear infinite;
}

.fa-switch-account__tip {
  display: flex;
  gap: 6px;
  align-items: flex-start;
  margin: 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

.fa-switch-account__tip > :first-child {
  flex-shrink: 0;
  margin-top: 2px;
  font-size: 15px;
  color: var(--el-color-success);
}

.fa-switch-account__footer {
  display: flex;
  justify-content: flex-end;
}

@keyframes fa-switch-account-spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
