<template>
  <section class="home-banner home-banner--welcome">
    <div class="home-banner__meteors" aria-hidden="true">
      <span
        v-for="(meteor, index) in meteors"
        :key="index"
        class="home-banner__meteor"
        :style="{
          left: `${meteor.left}%`,
          animationDelay: `${meteor.delay}s`,
          animationDuration: `${meteor.duration}s`,
        }"
      ></span>
    </div>

    <div class="home-banner__copy">
      <p class="home-banner__eyebrow">WELCOME BACK · FASTAPIADMIN</p>
      <h2 class="home-banner__title">{{ timefix }}，{{ currentUser.name }}</h2>
      <p class="home-banner__subtitle">欢迎回来，这里汇总了需要关注的公告与登录动态。</p>

      <div class="home-banner__identity">
        <ElAvatar v-if="currentUser.avatar" :size="34" :src="currentUser.avatar" />
        <span v-else class="home-banner__avatar">
          <FaSvgIcon icon="ri:user-3-line" />
        </span>
        <div class="home-banner__identity-copy">
          <span>{{ currentUser.dept_name }}</span>
          <small>{{ currentUser.description }} · 上次登录 {{ currentUser.last_login }}</small>
        </div>
        <div class="home-banner__actions">
          <button type="button" class="home-banner__action is-primary" @click="openOfficial">
            进入官网
            <FaSvgIcon icon="ri:external-link-line" />
          </button>
          <button type="button" class="home-banner__action is-ghost" @click="openMiniProgram">
            访问小程序
            <FaSvgIcon icon="ri:smartphone-line" />
          </button>
        </div>
      </div>
    </div>
  </section>

  <ElDialog
    v-model="miniProgramVisible"
    title="微信小程序"
    width="360px"
    align-center
    append-to-body
  >
    <div class="miniprogram-dialog">
      <img
        src="/miniprogram-qr.jpg"
        alt="FastapiApp工作台微信小程序码"
        class="miniprogram-dialog__qr"
      />
      <p class="miniprogram-dialog__title">微信扫码进入 FastapiApp工作台</p>
      <p class="miniprogram-dialog__hint">
        也可以在微信内依次打开：发现 → 小程序 → 搜索「FastapiApp工作台」。
      </p>
    </div>
  </ElDialog>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { useUserStore } from "@stores";
import { greetings, WEB_LINKS } from "@utils";

defineOptions({ name: "HomeBanner" });

const userStore = useUserStore();

const userInfo = computed(() => userStore.basicInfo);
const timefix = greetings().replace(/[!！]$/, "");

const currentUser = computed(() => ({
  avatar: userInfo.value.avatar || "",
  name: userInfo.value.name || "管理员",
  username: userInfo.value.username || "账号信息",
  description: userInfo.value.description || "用户说明",
  dept_name: userInfo.value.dept_name || "未分配部门",
  last_login: userInfo.value.last_login || "—",
}));

const meteors = Array.from({ length: 12 }, (_, index) => ({
  left: (index * 31 + 6) % 96,
  delay: (index * 0.61) % 5,
  duration: 4.8 + (index % 4) * 0.7,
}));

function openOfficial() {
  window.open(WEB_LINKS.INTRODUCE, "_blank", "noopener,noreferrer");
}

const miniProgramVisible = ref(false);

function openMiniProgram() {
  miniProgramVisible.value = true;
}
</script>

<style scoped lang="scss">
.home-banner {
  position: relative;
  display: flex;
  gap: 24px;
  align-items: center;
  justify-content: space-between;
  height: 220px;
  padding: 24px 30px;
  overflow: hidden;
  border: 1px solid transparent;
  border-radius: 16px;
}

.home-banner--welcome {
  color: var(--fa-text-1);
  background:
    radial-gradient(
      circle at 82% 20%,
      color-mix(in srgb, var(--el-color-primary) 16%, transparent),
      transparent 38%
    ),
    linear-gradient(
      118deg,
      color-mix(in srgb, var(--el-color-primary) 6%, var(--fa-surface)) 0%,
      color-mix(in srgb, var(--el-color-primary) 9%, var(--fa-surface)) 58%,
      color-mix(in srgb, var(--el-color-primary) 12%, var(--fa-surface)) 100%
    );
  border-color: color-mix(in srgb, var(--el-color-primary) 16%, transparent);
}

.home-banner--welcome::after {
  position: absolute;
  right: 180px;
  bottom: -90px;
  width: 220px;
  height: 220px;
  content: "";
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 50%;
  filter: blur(8px);
}

.home-banner__meteors {
  position: absolute;
  inset: 0;
  pointer-events: none;
  opacity: 0.55;
  mask-image: linear-gradient(to bottom, transparent, #000 18%, #000 82%, transparent);
}

.home-banner__meteor {
  position: absolute;
  top: -60px;
  width: 1px;
  height: 70px;
  background: linear-gradient(
    to bottom,
    color-mix(in srgb, var(--el-color-primary) 0%, transparent),
    color-mix(in srgb, var(--el-color-primary) 65%, transparent),
    transparent
  );
  transform: rotate(36deg);
  animation: banner-meteor linear infinite;
}

@keyframes banner-meteor {
  0% {
    opacity: 0;
    transform: translate3d(0, -80px, 0) rotate(36deg);
  }

  12% {
    opacity: 1;
  }

  75%,
  100% {
    opacity: 0;
    transform: translate3d(-210px, 330px, 0) rotate(36deg);
  }
}

.home-banner__copy {
  position: relative;
  z-index: 1;
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.home-banner__eyebrow,
.home-banner__title,
.home-banner__subtitle {
  max-width: 620px;
}

.home-banner__eyebrow {
  margin: 0;
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 9px;
  font-weight: 500;
  color: color-mix(in srgb, var(--el-color-primary) 72%, transparent);
  letter-spacing: 0.13em;
}

.home-banner__eyebrow.is-light {
  color: rgb(255 255 255 / 50%);
}

.home-banner__title {
  margin: 0;
  font-size: 26px;
  font-weight: 680;
  line-height: 1.16;
  color: var(--fa-text-1);
  letter-spacing: -0.035em;
}

.home-banner__title.is-light {
  color: var(--fa-text-1);
}

.home-banner__subtitle {
  margin: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 11px;
  line-height: 1.5;
  color: var(--fa-text-2);
  white-space: nowrap;
}

.home-banner__subtitle strong {
  font-weight: 650;
  color: var(--el-color-primary);
}

.home-banner__subtitle.is-light {
  color: rgb(235 240 255 / 62%);
}

.home-banner__identity {
  display: flex;
  gap: 9px;
  align-items: center;
  margin-top: 2px;
}

.home-banner__avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  color: var(--el-color-primary);
  background: rgb(79 107 255 / 12%);
  border-radius: 10px;
}

.home-banner__identity-copy {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.home-banner__identity-copy span {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 11px;
  font-weight: 600;
  color: var(--fa-text-1);
  white-space: nowrap;
}

.home-banner__identity-copy small {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 9px;
  color: var(--fa-text-3);
  white-space: nowrap;
}

.home-banner__actions {
  display: flex;
  flex-shrink: 0;
  gap: 8px;
  align-items: center;
  margin-left: auto;
}

.home-banner__action {
  display: inline-flex;
  gap: 4px;
  align-items: center;
  justify-content: center;
  height: 30px;
  padding: 0 12px;
  font-size: 11px;
  font-weight: 600;
  color: #fff;
  cursor: pointer;
  background: var(--el-color-primary);
  border: 1px solid var(--el-color-primary);
  border-radius: 7px;
  transition:
    background-color 0.16s ease,
    border-color 0.16s ease,
    transform 0.16s ease;
}

.home-banner__action:hover {
  background: color-mix(in srgb, var(--el-color-primary) 86%, #000);
  border-color: color-mix(in srgb, var(--el-color-primary) 86%, #000);
  transform: translateY(-1px);
}

.home-banner__action.is-ghost {
  color: var(--fa-text-2);
  background: color-mix(in srgb, var(--fa-surface) 58%, transparent);
  border-color: color-mix(in srgb, var(--el-color-primary) 20%, transparent);
}

.home-banner__action.is-ghost:hover {
  background: var(--fa-surface);
  border-color: color-mix(in srgb, var(--el-color-primary) 36%, transparent);
}

.home-banner__action.is-light {
  color: #172250;
  background: #fff;
  border-color: var(--fa-text-1);
}

.home-banner__action.is-light:hover {
  background: #e9edff;
  border-color: #e9edff;
}

.home-banner__action.is-ghost-light {
  color: var(--fa-text-2);
  background: rgb(255 255 255 / 8%);
  border-color: rgb(255 255 255 / 16%);
}

.home-banner__action.is-ghost-light:hover {
  background: color-mix(in srgb, var(--fa-surface) 16%, transparent);
  border-color: color-mix(in srgb, var(--fa-surface) 26%, transparent);
}

@media (width <= 1280px) {
  .home-banner {
    padding: 20px 24px;
  }

  .home-banner__title {
    font-size: 23px;
  }
}

@media (width <= 900px) {
  .home-banner {
    gap: 14px;
    padding: 18px 20px;
  }

  .home-banner__title {
    font-size: 22px;
  }

  .home-banner__identity-copy small {
    display: none;
  }
}
</style>

<style lang="scss">
/* Dark mode: same structure, darker surfaces. */
html.dark .home-banner--welcome {
  color: var(--fa-text-1);
  background:
    radial-gradient(
      circle at 82% 20%,
      color-mix(in srgb, var(--el-color-primary) 30%, transparent),
      transparent 38%
    ),
    linear-gradient(
      118deg,
      color-mix(in srgb, var(--el-color-primary) 12%, var(--fa-canvas)) 0%,
      color-mix(in srgb, var(--el-color-primary) 18%, var(--fa-canvas)) 58%,
      color-mix(in srgb, var(--el-color-primary) 24%, var(--fa-canvas)) 100%
    );
  border-color: color-mix(in srgb, var(--fa-surface) 10%, transparent);
}

html.dark .home-banner__title {
  color: var(--fa-text-1);
}

html.dark .home-banner__subtitle {
  color: var(--fa-text-2);
}

html.dark .home-banner__eyebrow {
  color: rgb(255 255 255 / 50%);
}

html.dark .home-banner__identity-copy span {
  color: var(--fa-text-1);
}

html.dark .home-banner__identity-copy small {
  color: var(--fa-text-3);
}

html.dark .home-banner__live {
  background: color-mix(in srgb, var(--fa-surface) 10%, transparent);
  border-color: color-mix(in srgb, var(--fa-surface) 14%, transparent);
  box-shadow: inset 0 1px 0 color-mix(in srgb, var(--fa-surface) 10%, transparent);
}

html.dark .home-banner__live-head,
html.dark .home-banner__live-grid span,
html.dark .home-banner__live-foot {
  color: var(--fa-text-3);
}

html.dark .home-banner__live-grid strong {
  color: var(--fa-text-1);
}

html.dark .home-banner__live-foot {
  border-top-color: color-mix(in srgb, var(--fa-surface) 12%, transparent);
}

html.dark .home-banner__live-refresh {
  color: #7ef0c8;
}

html.dark .home-banner__action.is-ghost {
  color: var(--fa-text-2);
  background: rgb(255 255 255 / 8%);
  border-color: rgb(255 255 255 / 16%);
}

html.dark .home-banner__action.is-ghost:hover {
  background: color-mix(in srgb, var(--fa-surface) 16%, transparent);
  border-color: color-mix(in srgb, var(--fa-surface) 26%, transparent);
}

html.dark .home-banner__meteor {
  background: linear-gradient(
    to bottom,
    color-mix(in srgb, var(--fa-text-1) 0%, transparent),
    color-mix(in srgb, var(--fa-text-1) 58%, transparent),
    transparent
  );
}

.miniprogram-dialog {
  display: flex;
  flex-direction: column;
  gap: 10px;
  align-items: center;
  text-align: center;
}

.miniprogram-dialog__qr {
  box-sizing: content-box;
  width: 220px;
  height: 220px;
  padding: 10px;
  background: #fff;
  border-radius: 16px;
}

.miniprogram-dialog__title {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.miniprogram-dialog__hint {
  margin: 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--el-text-color-secondary);
}
</style>
