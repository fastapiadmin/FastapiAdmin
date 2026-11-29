<template>
  <FaCarousel height="220px" :interval="6500">
    <ElCarouselItem>
      <FaBasicBanner
        height="100%"
        :title="welcomeTitle"
        :subtitle="welcomeSubtitle"
        boxStyle="bg-theme/10!"
        titleColor="var(--fa-gray-900)"
        subtitleColor="var(--fa-gray-500)"
        :decoration="false"
        :meteorConfig="{ enabled: true, count: 10 }"
        :buttonConfig="{
          show: true,
          text: '查看在线用户',
          color: 'var(--fa-success)',
          textColor: '#fff',
          radius: '6px',
        }"
        :imageConfig="{
          src: bannerCover,
          width: '18rem',
          bottom: '-7.5rem',
        }"
        @buttonClick="go('/monitor/online')"
        @click="go('/monitor/online')"
      >
        <div class="flex items-center gap-3 mt-2">
          <ElAvatar
            v-if="currentUser.avatar"
            :size="44"
            :src="currentUser.avatar"
            style="background-color: transparent"
          />
          <ElIcon v-else :size="40" class="text-g-500"><UserFilled /></ElIcon>
          <div>
            <div class="text-base font-semibold text-g-800">{{ currentUser.name }}</div>
            <div class="text-xs text-g-600">
              {{ currentUser.dept_name }} · {{ currentUser.description }} ·
              {{ currentUser.last_login }}
            </div>
          </div>
        </div>
      </FaBasicBanner>
    </ElCarouselItem>

    <ElCarouselItem>
      <FaBasicBanner
        height="100%"
        title="系统运行概览"
        :subtitle="overviewSubtitle"
        titleColor="var(--fa-gray-900)"
        subtitleColor="var(--fa-gray-500)"
        boxStyle="!bg-[#D4F1F7]"
        :meteorConfig="{ enabled: true, count: 10 }"
        :buttonConfig="{
          show: true,
          text: '查看监控',
          color: 'var(--fa-success)',
          textColor: '#fff',
          radius: '6px',
        }"
        @buttonClick="go('/monitor/online')"
        @click="go('/monitor/online')"
      />
    </ElCarouselItem>

    <ElCarouselItem>
      <FaBasicBanner
        height="100%"
        :title="schedulerTitle"
        :subtitle="schedulerSubtitle"
        titleColor="var(--fa-gray-900)"
        subtitleColor="var(--fa-gray-500)"
        boxStyle="!bg-theme/15"
        :meteorConfig="{ enabled: true, count: 12 }"
        :buttonConfig="{
          show: true,
          text: '打开定时任务',
          color: 'var(--fa-primary)',
          textColor: '#fff',
          radius: '6px',
        }"
        @buttonClick="go('/task/cronjob')"
        @click="go('/task/cronjob')"
      />
    </ElCarouselItem>
  </FaCarousel>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import bannerCover from "@imgs/login/lf_icon2.webp";
import { useUserStore } from "@stores";
import { greetings } from "@utils";
import { UserFilled } from "@element-plus/icons-vue";
import { useHomeData } from "../composables/useHomeData";

defineOptions({ name: "HomeBanner" });

const router = useRouter();
const userStore = useUserStore();
const { state } = useHomeData();

const userInfo = computed(() => userStore.basicInfo);
const timefix = greetings();

const currentUser = {
  avatar: userStore.basicInfo.avatar || "",
  name: userInfo.value.name || "管理员",
  username: userInfo.value.username || "账号信息",
  description: userInfo.value.description || "用户说明",
  dept_name: userInfo.value.dept_name || "未分配部门",
  last_login: userInfo.value.last_login || "—",
};

const welcomeTitle = computed(
  () => `欢迎回来 ～ ${currentUser.name}（${currentUser.username}） ${timefix} 祝你开心每一天！`
);
const welcomeSubtitle = computed(
  () =>
    `当前在线 ${state.stats?.online_users ?? 0} 人 · 注册用户 ${state.stats?.total_users ?? 0} 人 · 今日登录 ${state.stats?.today_login_count ?? 0} 次`
);
const overviewSubtitle = computed(
  () =>
    `在线用户 ${state.stats?.online_users ?? 0} 人，今日唯一登录 ${state.stats?.today_unique_users ?? 0} 人，本周新增 ${state.stats?.week_user_created ?? 0} 人。`
);
const schedulerTitle = computed(() => `调度器 · ${state.scheduler?.status || "未知状态"}`);
const schedulerSubtitle = computed(
  () =>
    `${state.scheduler?.job_count ?? 0} 个已注册任务，当前${state.scheduler?.is_running ? "运行中" : "未运行"}。`
);

function go(path: string) {
  if (path) void router.push(path);
}
</script>

<style scoped>
:deep(.basic-banner__title) {
  font-size: 22px;
  line-height: 1.4;
}

@media (width <= 1440px) {
  :deep(.basic-banner__background-image) {
    display: none;
  }
}
</style>
