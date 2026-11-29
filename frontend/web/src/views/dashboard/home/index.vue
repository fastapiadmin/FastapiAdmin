<template>
  <div class="flex flex-col relative last:mb-0">
    <FaDashboardSkeleton v-if="loading" />
    <template v-else>
      <!-- 左列：主内容区 | 右列：侧边栏 -->
      <ElRow :gutter="16">
        <ElCol :xs="24" :md="16">
          <Banner class="mb-4" />

          <ElRow :gutter="16">
            <ElCol :xs="24" :md="24">
              <ElRow :gutter="16">
                <ElCol :xs="24" :sm="24" :md="24">
                  <CardList />
                </ElCol>
              </ElRow>
              <ElRow :gutter="16">
                <ElCol :xs="24" :sm="8" :md="8" class="mb-4">
                  <FaStatsCard
                    icon="ri:user-3-line"
                    iconStyle="bg-theme"
                    boxStyle="bg-theme/10!"
                    title="注册用户"
                    :description="`本周新增 ${stats?.week_user_created ?? 0} 人`"
                    :count="stats?.total_users ?? 0"
                    textColor="var(--theme-color)"
                    :decimals="0"
                    :showArrow="false"
                    separator=","
                    customIconStyle="text-theme! text-3xl!"
                  />
                </ElCol>
                <ElCol :xs="24" :sm="8" :md="8" class="mb-4">
                  <FaProgressCard
                    :percentage="todayLoginRate"
                    title="今日登录率"
                    color="var(--theme-color)"
                  />
                </ElCol>
                <ElCol :xs="24" :sm="8" :md="8" class="mb-4">
                  <FaProgressCard
                    :percentage="ticketDoneRate"
                    title="工单处理率"
                    color="var(--theme-color)"
                    icon="ri:customer-service-2-line"
                    iconStyle="bg-theme/12 text-theme"
                  />
                </ElCol>
              </ElRow>
              <ElRow :gutter="16">
                <ElCol :xs="24" :sm="8" :md="8" class="mb-4">
                  <FaBarChartCard
                    :key="`login-${loginTrendTotal}-${loginTrend.length}`"
                    :isMiniChart="true"
                    :value="loginTrendTotal"
                    label="最近 7 天登录"
                    date="最近 7 天"
                    :percentage="loginChange"
                    :height="9.5"
                    barWidth="45%"
                    :chartData="loginTrend.map((item) => item.count)"
                  />
                </ElCol>
                <ElCol :xs="24" :sm="8" :md="8" class="mb-4">
                  <FaLineChartCard
                    :key="`new-user-${newUserTrendTotal}-${newUserTrend.length}`"
                    :isMiniChart="true"
                    :value="newUserTrendTotal"
                    label="最近 7 天新增用户"
                    date="最近 7 天"
                    :percentage="newUserChange"
                    :height="9.5"
                    :showAreaColor="true"
                    :chartData="newUserTrend.map((item) => item.count)"
                  />
                </ElCol>
                <ElCol :xs="24" :sm="8" :md="8" class="mb-4">
                  <FaDonutChartCard
                    :value="stats?.total_users ?? 0"
                    title="今日登录覆盖"
                    :percentage="todayLoginRate"
                    percentageLabel="今日登录"
                    :data="[
                      stats?.today_unique_users ?? 0,
                      Math.max(0, (stats?.total_users ?? 0) - (stats?.today_unique_users ?? 0)),
                    ]"
                    :height="9.5"
                    currentValue="已登录"
                    previousValue="未登录"
                    :radius="['50%', '70%']"
                  />
                </ElCol>
              </ElRow>
            </ElCol>
          </ElRow>

          <div class="home-pair">
            <div>
              <ElCard
                shadow="hover"
                class="fa-card overflow-hidden border border-(--el-border-color-lighter) rounded-xl flex flex-col h-138"
              >
                <template #header>
                  <div class="flex flex-wrap gap-3 items-start justify-between w-full">
                    <div>
                      <span
                        class="text-base font-semibold tracking-[0.02em]"
                        style="color: var(--el-text-color-primary)"
                        >系统动态日历</span
                      >
                      <p
                        class="mt-0.5 text-xs font-normal leading-[1.45]"
                        style="color: var(--el-text-color-secondary)"
                      >
                        最近任务执行与登录记录
                      </p>
                    </div>
                  </div>
                </template>
                <div>
                  <FaCalendar :initial-events="calendarEvents" readonly :demo="false" />
                </div>
              </ElCard>
            </div>
            <div>
              <NewUser />
            </div>
          </div>
        </ElCol>

        <ElCol :xs="24" :md="8" class="flex flex-col gap-4">
          <QuickLinks class="mb-4" />
          <FaTimelineListCard
            class="mb-4 home-timeline"
            :list="timelineData"
            title="最近登录"
            subtitle="实时登录日志"
          />
          <TodoList class="mb-4" />
        </ElCol>
      </ElRow>

      <ElRow :gutter="16">
        <ElCol :xs="24" :sm="6" :md="6" class="mb-4">
          <ImageCards />
        </ElCol>
        <ElCol :xs="24" :sm="6" :md="6" class="mb-4">
          <ItBanners />
        </ElCol>
        <ElCol :xs="24" :sm="12" :md="12" class="mb-4">
          <AboutProject />
        </ElCol>
      </ElRow>
    </template>
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: "Home", inheritAttrs: false });

import { computed, defineAsyncComponent, ref } from "vue";
import { useHomeData } from "./composables/useHomeData";
import ImageCards from "./modules/image_cards.vue";
import ItBanners from "./modules/it_banners.vue";
import Banner from "./modules/banner.vue";
import NewUser from "./modules/new-user.vue";
import TodoList from "./modules/todo-list.vue";
import CardList from "./modules/card-list.vue";
import AboutProject from "./modules/about-project.vue";
import QuickLinks from "./modules/quick-links.vue";

const { state, loginTrend, newUserTrend, todayLoginRate, ticketDoneRate, calendarEvents } =
  useHomeData();
const loading = ref(false);
const stats = computed(() => state.stats);
const loginTrendTotal = computed(() => loginTrend.value.reduce((sum, item) => sum + item.count, 0));
const newUserTrendTotal = computed(() =>
  newUserTrend.value.reduce((sum, item) => sum + item.count, 0)
);
const loginChange = computed(() => {
  const values = loginTrend.value.map((item) => item.count);
  const previous = values[values.length - 2] ?? 0;
  const current = values[values.length - 1] ?? 0;
  return previous > 0 ? Number((((current - previous) / previous) * 100).toFixed(1)) : 0;
});
const newUserChange = computed(() => {
  const values = newUserTrend.value.map((item) => item.count);
  const previous = values[values.length - 2] ?? 0;
  const current = values[values.length - 1] ?? 0;
  return previous > 0 ? Number((((current - previous) / previous) * 100).toFixed(1)) : 0;
});
const timelineData = computed(() =>
  state.recentLogins.slice(0, 5).map((item) => ({
    time: item.created_time || "",
    status: item.status === 1 ? "success" : "danger",
    content: `${item.username || "未知用户"} ${item.status === 1 ? "登录成功" : "登录失败"} · ${item.login_location || item.login_ip || "未知位置"}`,
    code: item.login_ip || undefined,
  }))
);

// 图表组件异步导入，减少首屏 echarts 加载
const FaLineChartCard = defineAsyncComponent(
  () => import("@/components/cards/fa-line-chart-card/index.vue")
);
const FaBarChartCard = defineAsyncComponent(
  () => import("@/components/cards/fa-bar-chart-card/index.vue")
);
const FaDonutChartCard = defineAsyncComponent(
  () => import("@/components/cards/fa-donut-chart-card/index.vue")
);

const FaTimelineListCard = defineAsyncComponent(
  () => import("@/components/cards/fa-timeline-list-card/index.vue")
);
</script>
<style scoped>
.home-timeline {
  height: 432px;
}

.home-pair {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 16px;
}

@media (width <= 1280px) {
  .home-pair {
    grid-template-columns: 1fr;
  }
}
</style>
