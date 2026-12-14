<!-- 第三方 OAuth 登录（后端需配置各渠道 ClientId/Secret） -->
<template>
  <div class="third-party-login login-third-on-dark">
    <div class="divider-container">
      <div class="divider-line" />
      <span class="divider-text">{{ $t("login.otherLoginMethods") }}</span>
      <div class="divider-line" />
    </div>
    <button type="button" class="qq-login-btn" aria-label="QQ登录" @click="$emit('oauth', 'qq')">
      <img :src="qqLoginImg" alt="用QQ账号登录" width="230" height="48" />
    </button>
    <div
      class="login-third-party-icons flex w-full items-center justify-center gap-x-3 sm:gap-x-4 max-sm:gap-x-2"
    >
      <ElTooltip
        v-for="item in oauthItems"
        :key="item.provider"
        :content="item.tip"
        placement="top"
      >
        <button
          type="button"
          class="oauth-social-btn flex size-10 max-sm:size-8 shrink-0 cursor-pointer items-center justify-center rounded-full border-0 bg-transparent transition-colors duration-200 outline-none"
          :aria-label="item.tip"
          @click="$emit('oauth', item.provider)"
        >
          <FaSvgIcon :icon="item.icon" :class="item.iconClass" />
        </button>
      </ElTooltip>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { OAuthProvider } from "@/api/module_system/auth";
import qqLoginImg from "@/assets/images/oauth-qq-login.png";

defineOptions({ name: "FaLoginThirdPartySection" });

interface Emits {
  oauth: [provider: OAuthProvider];
}

defineEmits<Emits>();

const { t } = useI18n();

const oauthItems = computed(() => [
  {
    provider: "wechat" as const,
    tip: t("login.oauthTooltip.wechat"),
    icon: "ri:wechat-fill",
    iconClass: "size-[22px] max-sm:size-[18px] text-[#07c160]",
  },
  {
    provider: "github" as const,
    tip: t("login.oauthTooltip.github"),
    icon: "ri:github-fill",
    iconClass: "size-[22px] max-sm:size-[18px] text-g-800 dark:text-white/85",
  },
  {
    provider: "gitee" as const,
    tip: t("login.oauthTooltip.gitee"),
    icon: "ri:gitee-fill",
    iconClass: "size-[22px] max-sm:size-[18px] text-[#c71d23]",
  },
]);
</script>
