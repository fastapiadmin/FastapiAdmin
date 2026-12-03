<template>
  <FaCarousel height="220px" :interval="6500">
    <ElCarouselItem>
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
          <p v-if="showAdmin" class="home-banner__subtitle">
            系统运行平稳 · 当前在线
            <strong>{{ onlineUsers }}</strong>
            人 · 今日登录
            <strong>{{ todayLogin }}</strong>
            次
          </p>
          <p v-else class="home-banner__subtitle">欢迎回来，这里是你的个人工作台。</p>

          <div class="home-banner__identity">
            <ElAvatar v-if="currentUser.avatar" :size="34" :src="currentUser.avatar" />
            <span v-else class="home-banner__avatar">
              <FaSvgIcon icon="ri:user-3-line" />
            </span>
            <div class="home-banner__identity-copy">
              <span>{{ currentUser.dept_name }}</span>
              <small>{{ currentUser.description }} · 上次登录 {{ currentUser.last_login }}</small>
            </div>
          </div>

          <div v-if="showAdmin" class="home-banner__actions">
            <button
              type="button"
              class="home-banner__action is-primary"
              @click="go('/monitor/server')"
            >
              打开服务器监控
              <FaSvgIcon icon="ri:arrow-right-s-line" />
            </button>
            <button
              type="button"
              class="home-banner__action is-ghost"
              @click="go('/monitor/online')"
            >
              在线用户
            </button>
          </div>
        </div>

        <div v-if="showAdmin" class="home-banner__live">
          <div class="home-banner__live-head">
            <span class="home-banner__live-dot"></span>
            实时运行概览
          </div>
          <div class="home-banner__live-grid">
            <div>
              <strong>{{ onlineUsers }}</strong>
              <span>在线用户</span>
            </div>
            <div>
              <strong>{{ totalUsers }}</strong>
              <span>注册用户</span>
            </div>
            <div>
              <strong>{{ todayLogin }}</strong>
              <span>今日登录</span>
            </div>
          </div>
          <div class="home-banner__live-foot">
            <span>数据来自实时接口</span>
            <span class="home-banner__live-refresh">LIVE</span>
          </div>
        </div>
      </section>
    </ElCarouselItem>

    <ElCarouselItem v-if="showAdmin">
      <section class="home-banner home-banner--scheduler">
        <div class="home-banner__meteors" aria-hidden="true">
          <span
            v-for="(meteor, index) in meteors.slice(0, 7)"
            :key="`s-${index}`"
            class="home-banner__meteor"
            :style="{
              left: `${(meteor.left + 17) % 100}%`,
              animationDelay: `${meteor.delay + 1}s`,
              animationDuration: `${meteor.duration}s`,
            }"
          ></span>
        </div>

        <div class="home-banner__copy">
          <p class="home-banner__eyebrow">AUTOMATION · SCHEDULER</p>
          <div class="home-banner__status-title">
            <h2 class="home-banner__title">调度器{{ schedulerRunning ? "正在运行" : "已暂停" }}</h2>
            <span class="home-banner__status-pill" :class="{ 'is-paused': !schedulerRunning }">
              <i></i>
              {{ schedulerRunning ? "RUNNING" : "PAUSED" }}
            </span>
          </div>
          <p class="home-banner__subtitle">
            {{ jobCount }} 个任务已注册 · 最近执行与登录动态同步到日历
          </p>
          <div v-if="showAdmin" class="home-banner__actions">
            <button type="button" class="home-banner__action" @click="go('/task/cronjob')">
              打开定时任务
              <FaSvgIcon icon="ri:arrow-right-s-line" />
            </button>
            <button type="button" class="home-banner__action is-ghost" @click="go('/task/cronjob')">
              查看执行记录
            </button>
          </div>
        </div>

        <div class="home-banner__scheduler-card">
          <div class="home-banner__scheduler-top">
            <span>JOB QUEUE</span>
            <span class="home-banner__scheduler-code">#CRON</span>
          </div>
          <div class="home-banner__scheduler-count">
            <strong>{{ jobCount }}</strong>
            <span>个注册任务</span>
          </div>
          <div class="home-banner__scheduler-rows">
            <div>
              <span>最近执行</span>
              <strong>{{ lastExecution }}</strong>
            </div>
            <div>
              <span>下次执行</span>
              <strong>{{ nextExecution }}</strong>
            </div>
          </div>
          <div class="home-banner__scheduler-foot">
            <span :class="{ 'is-paused': !schedulerRunning }"></span>
            {{ schedulerRunning ? "调度器运行中" : "调度器已暂停" }}
            <small>{{ schedulerStatus }}</small>
          </div>
        </div>
      </section>
    </ElCarouselItem>
  </FaCarousel>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import { useUserStore } from "@stores";
import { formatDateTime, greetings } from "@utils";
import { useHomeData } from "../composables/useHomeData";

defineOptions({ name: "HomeBanner" });

const props = withDefaults(defineProps<{ showAdmin?: boolean }>(), { showAdmin: true });

const router = useRouter();
const userStore = useUserStore();
const { state } = useHomeData();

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

const onlineUsers = computed(() => state.stats?.online_users ?? 0);
const totalUsers = computed(() => state.stats?.total_users ?? 0);
const todayLogin = computed(() => state.stats?.today_login_count ?? 0);
const schedulerRunning = computed(() => Boolean(state.scheduler?.is_running));
const schedulerStatus = computed(() => state.scheduler?.status || "未知状态");
const jobCount = computed(() => state.scheduler?.job_count ?? 0);

const lastJob = computed(() => state.jobLogs[0]);
const lastExecution = computed(() =>
  lastJob.value?.created_time ? formatDateTime(lastJob.value.created_time).slice(5, 16) : "暂无记录"
);
const nextExecution = computed(() =>
  lastJob.value?.next_run_time ? formatDateTime(lastJob.value.next_run_time).slice(5, 16) : "待调度"
);

const meteors = Array.from({ length: 12 }, (_, index) => ({
  left: (index * 31 + 6) % 96,
  delay: (index * 0.61) % 5,
  duration: 4.8 + (index % 4) * 0.7,
}));

function go(path: string) {
  if (path) void router.push(path);
}
</script>

<style scoped lang="scss">
.home-banner {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  height: 100%;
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

.home-banner--scheduler {
  color: var(--fa-text-1);
  background:
    radial-gradient(
      circle at 78% 16%,
      color-mix(in srgb, var(--el-color-primary) 18%, transparent),
      transparent 42%
    ),
    radial-gradient(
      circle at 10% 92%,
      color-mix(in srgb, var(--el-color-primary) 12%, transparent),
      transparent 40%
    ),
    linear-gradient(
      118deg,
      color-mix(in srgb, var(--el-color-primary) 8%, var(--fa-surface)) 0%,
      color-mix(in srgb, var(--el-color-primary) 11%, var(--fa-surface)) 58%,
      color-mix(in srgb, var(--el-color-primary) 14%, var(--fa-surface)) 100%
    );
  border-color: color-mix(in srgb, var(--el-color-primary) 16%, transparent);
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

.home-banner--scheduler .home-banner__meteor {
  background: linear-gradient(
    to bottom,
    color-mix(in srgb, var(--fa-text-1) 0%, transparent),
    color-mix(in srgb, var(--fa-text-1) 58%, transparent),
    transparent
  );
  opacity: 0.5;
}

@keyframes banner-meteor {
  0% {
    transform: translate3d(0, -80px, 0) rotate(36deg);
    opacity: 0;
  }

  12% {
    opacity: 1;
  }

  75%,
  100% {
    transform: translate3d(-210px, 330px, 0) rotate(36deg);
    opacity: 0;
  }
}

.home-banner__copy {
  position: relative;
  z-index: 1;
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  max-width: 620px;
  gap: 6px;
}

.home-banner__eyebrow {
  margin: 0;
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 9px;
  font-weight: 500;
  letter-spacing: 0.13em;
  color: color-mix(in srgb, var(--el-color-primary) 72%, transparent);
}

.home-banner__eyebrow.is-light {
  color: rgb(255 255 255 / 50%);
}

.home-banner__title {
  margin: 0;
  font-size: 26px;
  font-weight: 680;
  line-height: 1.16;
  letter-spacing: -0.035em;
  color: var(--fa-text-1);
}

.home-banner__title.is-light {
  color: var(--fa-text-1);
}

.home-banner__subtitle {
  margin: 0;
  overflow: hidden;
  font-size: 11px;
  line-height: 1.5;
  color: var(--fa-text-2);
  text-overflow: ellipsis;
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
  min-width: 0;
  gap: 1px;
}

.home-banner__identity-copy span {
  overflow: hidden;
  font-size: 11px;
  font-weight: 600;
  color: var(--fa-text-1);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.home-banner__identity-copy small {
  overflow: hidden;
  font-size: 9px;
  color: var(--fa-text-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.home-banner__actions {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-top: 4px;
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

.home-banner__live {
  position: relative;
  z-index: 1;
  width: 270px;
  padding: 14px 16px;
  background: color-mix(in srgb, var(--fa-surface) 64%, transparent);
  border: 1px solid color-mix(in srgb, var(--el-color-primary) 12%, transparent);
  border-radius: 12px;
  box-shadow: 0 12px 30px color-mix(in srgb, var(--el-color-primary) 8%, transparent);
  backdrop-filter: blur(10px);
}

.home-banner__live-head {
  display: flex;
  gap: 7px;
  align-items: center;
  font-size: 10px;
  font-weight: 600;
  color: var(--fa-text-2);
}

.home-banner__live-dot {
  width: 6px;
  height: 6px;
  background: #22c55e;
  border-radius: 50%;
  box-shadow: 0 0 0 3px rgb(34 197 94 / 12%);
}

.home-banner__live-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  padding: 12px 0 10px;
}

.home-banner__live-grid div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.home-banner__live-grid strong {
  font-size: 24px;
  font-weight: 680;
  line-height: 1;
  color: var(--fa-text-1);
  letter-spacing: -0.04em;
}

.home-banner__live-grid span {
  font-size: 9px;
  color: var(--fa-text-3);
}

.home-banner__live-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 8px;
  font-size: 9px;
  color: var(--fa-text-3);
  border-top: 1px solid color-mix(in srgb, var(--el-color-primary) 10%, transparent);
}

.home-banner__live-refresh {
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 8px;
  letter-spacing: 0.1em;
  color: var(--el-color-success);
}

.home-banner__status-title {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
}

.home-banner__status-pill {
  display: inline-flex;
  gap: 5px;
  align-items: center;
  height: 20px;
  padding: 0 8px;
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 8px;
  letter-spacing: 0.08em;
  color: #7ef0c8;
  background: rgb(34 197 94 / 14%);
  border: 1px solid rgb(126 240 200 / 22%);
  border-radius: 999px;
}

.home-banner__status-pill i {
  width: 5px;
  height: 5px;
  background: #7ef0c8;
  border-radius: 50%;
  box-shadow: 0 0 0 3px rgb(126 240 200 / 12%);
}

.home-banner__status-pill.is-paused {
  color: #ffd899;
  background: rgb(245 158 11 / 14%);
  border-color: rgb(255 216 153 / 22%);
}

.home-banner__status-pill.is-paused i {
  background: #ffd899;
}

.home-banner__scheduler-card {
  position: relative;
  z-index: 1;
  width: 276px;
  padding: 14px 16px;
  background: color-mix(in srgb, var(--fa-surface) 66%, transparent);
  border: 1px solid color-mix(in srgb, var(--el-color-primary) 14%, transparent);
  border-radius: 12px;
  box-shadow: 0 12px 30px color-mix(in srgb, var(--el-color-primary) 8%, transparent);
  backdrop-filter: blur(10px);
}

.home-banner__scheduler-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 8px;
  letter-spacing: 0.1em;
  color: var(--fa-text-3);
}

.home-banner__scheduler-code {
  color: #4f5bd5;
}

.home-banner__scheduler-count {
  display: flex;
  gap: 7px;
  align-items: baseline;
  padding: 8px 0 10px;
}

.home-banner__scheduler-count strong {
  font-size: 34px;
  font-weight: 680;
  line-height: 1;
  color: var(--fa-text-1);
  letter-spacing: -0.04em;
}

.home-banner__scheduler-count span {
  font-size: 9px;
  color: var(--fa-text-3);
}

.home-banner__scheduler-rows {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 8px 0;
  border-top: 1px solid color-mix(in srgb, var(--el-color-primary) 12%, transparent);
  border-bottom: 1px solid color-mix(in srgb, var(--el-color-primary) 12%, transparent);
}

.home-banner__scheduler-rows div {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.home-banner__scheduler-rows span {
  font-size: 9px;
  color: var(--fa-text-3);
}

.home-banner__scheduler-rows strong {
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 9px;
  font-weight: 500;
  color: var(--el-color-primary);
}

.home-banner__scheduler-foot {
  display: flex;
  gap: 6px;
  align-items: center;
  padding-top: 8px;
  font-size: 9px;
  color: var(--fa-text-2);
}

.home-banner__scheduler-foot > span {
  width: 5px;
  height: 5px;
  background: #7ef0c8;
  border-radius: 50%;
}

.home-banner__scheduler-foot > span.is-paused {
  background: #ffd899;
}

.home-banner__scheduler-foot small {
  margin-left: auto;
  font-size: 8px;
  color: var(--fa-text-3);
}

@media (width <= 1280px) {
  .home-banner {
    padding: 20px 24px;
  }

  .home-banner__live,
  .home-banner__scheduler-card {
    width: 230px;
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

  .home-banner__live,
  .home-banner__scheduler-card {
    display: none;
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

html.dark .home-banner--scheduler {
  color: var(--fa-text-1);
  background:
    radial-gradient(
      circle at 78% 16%,
      color-mix(in srgb, var(--el-color-primary) 42%, transparent),
      transparent 42%
    ),
    radial-gradient(
      circle at 12% 92%,
      color-mix(in srgb, var(--el-color-primary) 26%, transparent),
      transparent 40%
    ),
    linear-gradient(
      118deg,
      color-mix(in srgb, var(--el-color-primary) 14%, var(--fa-canvas)) 0%,
      color-mix(in srgb, var(--el-color-primary) 20%, var(--fa-canvas)) 58%,
      color-mix(in srgb, var(--el-color-primary) 27%, var(--fa-canvas)) 100%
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

html.dark .home-banner__scheduler-card {
  background: color-mix(in srgb, var(--fa-surface) 10%, transparent);
  border-color: color-mix(in srgb, var(--fa-surface) 14%, transparent);
  box-shadow: inset 0 1px 0 color-mix(in srgb, var(--fa-surface) 10%, transparent);
}

html.dark .home-banner__scheduler-top {
  color: var(--fa-text-3);
}

html.dark .home-banner__scheduler-code {
  color: #9ea9ff;
}

html.dark .home-banner__scheduler-count strong {
  color: var(--fa-text-1);
}

html.dark .home-banner__scheduler-count span,
html.dark .home-banner__scheduler-rows span,
html.dark .home-banner__scheduler-foot {
  color: var(--fa-text-3);
}

html.dark .home-banner__scheduler-rows {
  border-top-color: rgb(255 255 255 / 9%);
  border-bottom-color: rgb(255 255 255 / 9%);
}

html.dark .home-banner__scheduler-rows strong {
  color: var(--fa-text-2);
}

html.dark .home-banner__scheduler-foot small {
  color: var(--fa-text-3);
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
</style>
