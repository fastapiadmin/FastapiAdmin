<!-- 手机号短信验证码登录 -->
<template>
  <div>
    <div class="login-page-form login-mobile-flow">
      <div class="mb-[1.1rem]">
        <ElInput
          v-model.trim="mobileForm.phone"
          class="custom-height"
          maxlength="11"
          inputmode="numeric"
          clearable
          :placeholder="$t('login.mobilePhonePlaceholder')"
          @keyup.enter="submitMobileLogin"
          :aria-label="$t('login.mobilePhonePlaceholder')"
        >
          <template #prefix>
            <ElIcon><Iphone /></ElIcon>
          </template>
        </ElInput>
      </div>

      <div class="login-mobile-code-row mb-[1.1rem] flex items-stretch gap-2 sm:gap-3">
        <div class="flex min-w-0 flex-1">
          <ElInputOtp
            v-model="otpCode"
            class="w-full"
            :length="6"
            size="large"
            inputmode="numeric"
            autofocus
            @finish="onOtpFilled"
          />
        </div>
        <ElButton
          class="login-mobile-sms-btn h-10 shrink-0 px-3 sm:px-4"
          plain
          :disabled="smsCountdown > 0 || sending"
          :loading="sending"
          @click="sendSmsCode"
        >
          {{ smsCountdown > 0 ? `${smsCountdown}s` : $t("login.getSmsCode") }}
        </ElButton>
      </div>

      <div class="login-mobile-actions flex w-full min-w-0 flex-col items-stretch gap-3">
        <ElButton
          type="primary"
          class="h-11 w-full min-w-0 rounded-lg! text-base font-medium"
          v-ripple
          :loading="sending"
          @click="submitMobileLogin"
        >
          {{ $t("login.btnText") }}
        </ElButton>
        <ElButton
          class="login-secondary-btn h-11 w-full min-w-0 rounded-lg! text-base font-medium"
          plain
          @click="$emit('back')"
        >
          {{ $t("login.backToAccountLogin") }}
        </ElButton>
      </div>
    </div>

    <FaLoginAuthLinkRow
      :hint="$t('login.noAccount')"
      :link-text="$t('login.register')"
      @link="$emit('register')"
    />
  </div>
</template>

<script setup lang="ts">
import { Iphone } from "@element-plus/icons-vue";
import { ElMessage } from "element-plus";
import { useUserStore } from "@stores";
import AuthAPI from "@/api/module_system/auth";

defineOptions({ name: "FaLoginMobilePanel" });

interface Emits {
  back: [];
  register: [];
  success: [];
}

const emit = defineEmits<Emits>();
const userStore = useUserStore();

const { t } = useI18n();

const mobileForm = reactive({
  phone: "",
});

const otpCode = ref("");
const sending = ref(false);

const smsCountdown = ref(0);
let smsTimerId: number | null = null;

function clearSmsTimer() {
  if (smsTimerId != null) {
    clearInterval(smsTimerId);
    smsTimerId = null;
  }
}

function resetMobileLoginUi() {
  mobileForm.phone = "";
  otpCode.value = "";
  smsCountdown.value = 0;
  clearSmsTimer();
}

defineExpose({ resetMobileLoginUi });

async function sendSmsCode() {
  const phone = mobileForm.phone.trim();
  if (!/^1\d{10}$/.test(phone)) {
    ElMessage.warning(t("login.message.mobile.invalid"));
    return;
  }
  if (smsCountdown.value > 0 || sending.value) return;
  sending.value = true;
  try {
    await AuthAPI.sendSmsCode(phone);
    smsCountdown.value = 60;
    clearSmsTimer();
    smsTimerId = window.setInterval(() => {
      smsCountdown.value--;
      if (smsCountdown.value <= 0) {
        clearSmsTimer();
      }
    }, 1000);
  } finally {
    sending.value = false;
  }
}

function onOtpFilled(value: string) {
  otpCode.value = value;
}

async function submitMobileLogin() {
  const phone = mobileForm.phone.trim();
  if (!/^1\d{10}$/.test(phone)) {
    ElMessage.warning(t("login.message.mobile.invalid"));
    return;
  }
  if (otpCode.value.length !== 6) {
    ElMessage.warning(t("login.smsCodeRequired"));
    return;
  }
  if (sending.value) return;
  sending.value = true;
  try {
    await userStore.smsLogin(phone, otpCode.value);
    emit("success");
  } finally {
    sending.value = false;
  }
}

onBeforeUnmount(() => {
  clearSmsTimer();
});
</script>
