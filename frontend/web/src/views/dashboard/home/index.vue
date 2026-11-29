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
                    icon="ri:customer-service-2-line"
                    iconStyle="bg-warning"
                    boxStyle="bg-warning/10!"
                    title="待处理工单"
                    :description="`全部工单 ${state.tickets.length} 条`"
                    :count="pendingTickets"
                    textColor="var(--theme-color)"
                    :showArrow="false"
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
                <ElCol :xs="24" :sm="12" :md="12" class="mb-4">
                  <FaBarChartCard
                    :key="`login-${loginTrendTotal}-${loginTrend.length}`"
                    :value="loginTrendTotal"
                    label="最近 7 天登录"
                    date="最近 7 天"
                    :percentage="loginChange"
                    :height="9.5"
                    barWidth="45%"
                    :chartData="loginTrend.map((item) => item.count)"
                  />
                </ElCol>
                <ElCol :xs="24" :sm="12" :md="12" class="mb-4">
                  <FaDonutChartCard
                    :key="`ticket-donut-${state.tickets.length}-${completedTickets}`"
                    :value="state.tickets.length"
                    title="工单完成情况"
                    :percentage="ticketDoneRate"
                    percentageLabel="已完成"
                    :data="[completedTickets, openTickets]"
                    :height="9.5"
                    currentValue="已完成"
                    previousValue="未完成"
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
          <SystemStatus />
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
import Banner from "./modules/banner.vue";
import NewUser from "./modules/new-user.vue";
import TodoList from "./modules/todo-list.vue";
import CardList from "./modules/card-list.vue";
import AboutProject from "./modules/about-project.vue";
import QuickLinks from "./modules/quick-links.vue";
import SystemStatus from "./modules/system-status.vue";

const { state, loginTrend, todayLoginRate, ticketDoneRate, calendarEvents } = useHomeData();
const loading = ref(false);
const loginTrendTotal = computed(() => loginTrend.value.reduce((sum, item) => sum + item.count, 0));
const pendingTickets = computed(() => state.tickets.filter((item) => item.status === 0).length);
const completedTickets = computed(() => state.tickets.filter((item) => item.status === 2).length);
const openTickets = computed(() => state.tickets.length - completedTickets.value);
const loginChange = computed(() => {
  const values = loginTrend.value.map((item) => item.count);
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
