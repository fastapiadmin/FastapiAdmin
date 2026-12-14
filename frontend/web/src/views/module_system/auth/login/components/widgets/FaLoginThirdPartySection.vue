<!-- 第三方 OAuth 登录（后端需配置各渠道 ClientId/Secret） -->
<template>
  <div class="third-party-login login-third-on-dark">
    <div class="divider-container">
      <div class="divider-line" />
      <span class="divider-text">{{ $t("login.otherLoginMethods") }}</span>
      <div class="divider-line" />
    </div>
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
          <img
            v-if="item.image"
            :src="item.image"
            :alt="item.tip"
            class="oauth-social-btn__image"
          />
          <span
            v-else-if="item.mask"
            class="oauth-social-btn__mask"
            :class="item.colorClass"
            :style="{ '--oauth-mask': `url(${item.mask})` }"
          />
          <FaSvgIcon v-else :icon="item.icon" :class="item.iconClass" />
        </button>
      </ElTooltip>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { OAuthProvider } from "@/api/module_system/auth";
import qqIconImg from "@/assets/images/oauth-qq-icon.png";
import wechatIcon from "@/assets/images/oauth-wechat.svg";
import githubIcon from "@/assets/images/oauth-github.svg";
import giteeIcon from "@/assets/images/oauth-gitee.svg";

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
    icon: "",
    mask: wechatIcon,
    colorClass: "text-[#07c160]",
  },
  {
    provider: "qq" as const,
    tip: t("login.oauthTooltip.qq"),
    icon: "",
    image: qqIconImg,
    iconClass: "",
  },
  {
    provider: "github" as const,
    tip: t("login.oauthTooltip.github"),
    icon: "",
    mask: githubIcon,
    colorClass: "text-g-800 dark:text-white/85",
  },
  {
    provider: "gitee" as const,
    tip: t("login.oauthTooltip.gitee"),
    icon: "",
    mask: giteeIcon,
    colorClass: "text-[#c71d23]",
  },
]);
</script>
