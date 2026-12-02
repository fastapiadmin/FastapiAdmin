<template>
  <div :class="embedded ? 'identity-bindings-embedded mt-8 text-left' : 'fa-card-sm p-5'">
    <div class="flex items-center justify-between gap-3 border-b border-line pb-3">
      <div>
        <h2 :class="embedded ? 'text-sm font-medium' : 'text-lg font-medium'">账号安全</h2>
        <p class="mt-1 text-xs text-g-500">一个系统账号可绑定多个第三方平台和手机号。</p>
      </div>
    </div>

    <div v-loading="loading" class="mt-4 space-y-2">
      <div v-if="!identities.length" class="text-xs text-g-500">尚未绑定任何第三方身份。</div>
      <div
        v-for="identity in identities"
        :key="identity.id"
        class="flex items-center gap-3 rounded-lg border border-line px-3 py-2"
      >
        <FaSvgIcon
          :icon="providerIcon(identity.provider)"
          class="text-lg"
          :style="{ color: providerColor(identity.provider) }"
        />
        <div class="min-w-0 flex-1">
          <div class="text-sm font-medium">{{ providerLabel(identity.provider) }}</div>
          <div class="truncate text-xs text-g-500">
            {{ identity.display_name || identity.provider_user_id }}
          </div>
        </div>
        <ElButton link type="danger" size="small" @click="unbind(identity)">解绑</ElButton>
      </div>
    </div>

    <div class="mt-5 border-t border-line pt-4">
      <div class="mb-2 text-xs text-g-500">绑定新的登录方式</div>
      <div class="flex flex-wrap gap-2">
        <ElButton
          v-for="provider in oauthProviders"
          :key="provider.key"
          plain
          size="small"
          :loading="bindingProvider === provider.key"
          @click="bindOAuth(provider.key)"
        >
          <FaSvgIcon
            :icon="provider.icon"
            class="mr-1"
            :style="{ color: providerColor(provider.key) }"
          />
          {{ provider.label }}
        </ElButton>
        <ElButton plain size="small" @click="phoneDialogVisible = true">
          <FaSvgIcon
            icon="ri:smartphone-line"
            class="mr-1"
            :style="{ color: providerColor('phone') }"
          />
          绑定手机号
        </ElButton>
      </div>
    </div>

    <FaDialog
      v-model="phoneDialogVisible"
      title="绑定手机号"
      size="sm"
      :confirm-loading="bindingPhone"
      @confirm="bindPhone"
    >
      <ElForm label-position="top">
        <ElFormItem label="手机号">
          <ElInput
            v-model.trim="phoneForm.phone"
            maxlength="11"
            inputmode="numeric"
            placeholder="请输入手机号"
          />
        </ElFormItem>
        <ElFormItem label="验证码">
          <div class="flex w-full gap-2">
            <ElInput
              v-model.trim="phoneForm.code"
              maxlength="6"
              inputmode="numeric"
              placeholder="6 位验证码"
            />
            <ElButton :disabled="countdown > 0" :loading="sendingCode" @click="sendCode">
              {{ countdown > 0 ? `${countdown}s` : "获取验证码" }}
            </ElButton>
          </div>
        </ElFormItem>
      </ElForm>
    </FaDialog>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import AuthAPI, { type IdentityItem } from "@/api/module_system/auth";

defineOptions({ name: "IdentityBindings" });

const props = withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false });

const route = useRoute();
const router = useRouter();
const loading = ref(false);
const identities = ref<IdentityItem[]>([]);
const bindingProvider = ref("");
const phoneDialogVisible = ref(false);
const bindingPhone = ref(false);
const sendingCode = ref(false);
const countdown = ref(0);
let timer: number | undefined;

const phoneForm = reactive({ phone: "", code: "" });

const oauthProviders = [
  { key: "wechat" as const, label: "微信", icon: "ri:wechat-fill" },
  { key: "qq" as const, label: "QQ", icon: "ri:qq-fill" },
  { key: "github" as const, label: "GitHub", icon: "ri:github-fill" },
  { key: "gitee" as const, label: "Gitee", icon: "ri:gitee-fill" },
];

function providerLabel(provider: string) {
  return (
    { wechat: "微信", qq: "QQ", github: "GitHub", gitee: "Gitee", phone: "手机号" }[provider] ??
    provider
  );
}

function providerColor(provider: string) {
  return (
    {
      wechat: "#07C160",
      qq: "#12B7F5",
      github: "var(--el-text-color-primary)",
      gitee: "#C71D23",
      phone: "var(--el-color-primary)",
    }[provider] ?? "var(--el-text-color-secondary)"
  );
}

function providerIcon(provider: string) {
  return (
    {
      wechat: "ri:wechat-fill",
      qq: "ri:qq-fill",
      github: "ri:github-fill",
      gitee: "ri:gitee-fill",
      phone: "ri:smartphone-line",
    }[provider] ?? "ri:link"
  );
}

async function load() {
  loading.value = true;
  try {
    const response = await AuthAPI.getIdentities();
    identities.value = response.data.data ?? [];
  } finally {
    loading.value = false;
  }
}

async function unbind(identity: IdentityItem) {
  await ElMessageBox.confirm(
    `确定解绑「${providerLabel(identity.provider)}」吗？`,
    "解绑登录身份",
    {
      type: "warning",
    }
  );
  await AuthAPI.unbindIdentity(identity.id);
  ElMessage.success("解绑成功");
  await load();
}

async function bindOAuth(provider: "wechat" | "qq" | "github" | "gitee") {
  const redirectUri = window.location.href.split("?")[0]!;
  bindingProvider.value = provider;
  try {
    const response = await AuthAPI.getOAuthBindUrl(provider, redirectUri);
    const url = response.data.data?.url;
    if (!url) throw new Error("未获取到授权地址");
    window.location.href = url;
  } finally {
    bindingProvider.value = "";
  }
}

async function sendCode() {
  if (!/^1\d{10}$/.test(phoneForm.phone)) {
    ElMessage.warning("请输入正确的手机号");
    return;
  }
  sendingCode.value = true;
  try {
    await AuthAPI.sendPhoneBindCode(phoneForm.phone);
    countdown.value = 60;
    timer = window.setInterval(() => {
      countdown.value--;
      if (countdown.value <= 0 && timer) window.clearInterval(timer);
    }, 1000);
  } finally {
    sendingCode.value = false;
  }
}

async function bindPhone() {
  if (!/^1\d{10}$/.test(phoneForm.phone) || phoneForm.code.length !== 6) {
    ElMessage.warning("请输入手机号和 6 位验证码");
    return;
  }
  bindingPhone.value = true;
  try {
    await AuthAPI.bindPhone(phoneForm.phone, phoneForm.code);
    ElMessage.success("手机号绑定成功");
    phoneDialogVisible.value = false;
    phoneForm.phone = "";
    phoneForm.code = "";
    await load();
  } finally {
    bindingPhone.value = false;
  }
}

async function consumeBindCallback() {
  const bound = route.query.oauth_bound;
  if (typeof bound !== "string") return;
  ElMessage.success(`已绑定${providerLabel(bound)}`);
  const query = { ...route.query };
  delete query.oauth_bound;
  await router.replace({ query });
  await load();
}

onMounted(async () => {
  await consumeBindCallback();
  await load();
});

onBeforeUnmount(() => {
  if (timer) window.clearInterval(timer);
});
</script>
