<template>
  <div class="fa-page home-page">
    <div class="home-page__body">
      <FaDashboardSkeleton v-if="loading" />
      <template v-else>
        <!-- 左列：主内容区 | 右列：侧边栏 -->
        <ElRow :gutter="16">
          <ElCol :xs="24" :md="16">
            <Banner class="mb-4" :show-admin="canMonitor" />

            <ElRow :gutter="16">
              <ElCol :xs="24" :md="24">
                <ElRow :gutter="16">
                  <ElCol :xs="24" :sm="24" :md="24">
                    <CardList v-if="canMonitor" />
                  </ElCol>
                </ElRow>
              </ElCol>
            </ElRow>

            <div v-if="canCalendar || canUsers" class="home-pair">
              <div>
                <ElCard
                  v-if="canCalendar"
                  shadow="hover"
                  class="fa-card overflow-hidden border border-(--el-border-color-lighter) rounded-xl flex flex-col h-138"
                >
                  <template #header>
                    <div class="flex flex-wrap gap-3 items-start justify-between w-full">
                      <div>
                        <div class="flex items-center gap-2">
                          <span
                            class="inline-flex size-6 shrink-0 items-center justify-center rounded-md bg-theme/10 text-theme"
                          >
                            <FaSvgIcon icon="ri:calendar-line" />
                          </span>
                          <span
                            class="text-base font-semibold tracking-[0.02em]"
                            style="color: var(--el-text-color-primary)"
                            >系统动态日历</span
                          >
                        </div>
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
              <div v-if="canUsers">
                <NewUser />
              </div>
            </div>
          </ElCol>

          <ElCol v-if="canLogins || canTickets" :xs="24" :md="8" class="flex flex-col gap-4">
            <FaTimelineListCard
              v-if="canLogins"
              class="mb-4 home-timeline"
              :list="timelineData"
              title="最近登录"
              subtitle="实时登录日志"
              :max-count="4"
              icon="ri:time-line"
            />
            <TodoList v-if="canTickets" class="mb-4" />
          </ElCol>
        </ElRow>

        <ElRow :gutter="16">
          <ElCol :xs="24" :sm="6" :md="6" class="mb-4">
            <NoticeCard :show-link="checkPerm('module_system:notice:query')" />
          </ElCol>
          <ElCol :xs="24" :sm="6" :md="6" class="mb-4">
            <SystemStatus v-if="canTasks" />
          </ElCol>
          <ElCol :xs="24" :sm="12" :md="12" class="mb-4">
            <AboutProject />
          </ElCol>
        </ElRow>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: "Home", inheritAttrs: false });

import { computed, defineAsyncComponent, ref } from "vue";
import { useHomeData } from "./composables/useHomeData";
import NoticeCard from "./modules/notice-card.vue";
import Banner from "./modules/banner.vue";
import NewUser from "./modules/new-user.vue";
import TodoList from "./modules/todo-list.vue";
import CardList from "./modules/card-list.vue";
import AboutProject from "./modules/about-project.vue";
import SystemStatus from "./modules/system-status.vue";
import { checkPerm } from "@/utils/checkPerm";

const { state, calendarEvents } = useHomeData();
const loading = ref(false);

const canMonitor = computed(() => checkPerm("module_monitor:online:query"));
const canUsers = computed(() => checkPerm("module_system:user:query"));
const canTickets = computed(() => checkPerm("module_system:ticket:query"));
const canLogins = computed(() => checkPerm("module_system:login_log:query"));
const canLogs = computed(() => checkPerm("module_system:log:query"));
const canTasks = computed(() => checkPerm("module_task:cronjob:job:query"));
const canCalendar = computed(() => canLogins.value || canTasks.value);

const timelineData = computed(() =>
  state.recentLogins.slice(0, 5).map((item) => ({
    time: item.created_time || "",
    status: item.status === 1 ? "success" : "danger",
    content: `${item.username || "未知用户"} ${item.status === 1 ? "登录成功" : "登录失败"} · ${item.login_location || item.login_ip || "未知位置"}`,
    code: item.login_ip || undefined,
  }))
);

const FaTimelineListCard = defineAsyncComponent(
  () => import("@/components/cards/fa-timeline-list-card/index.vue")
);
</script>
<style scoped>
.home-page {
  height: 100%;
  min-height: 0;
}

.home-page__body {
  flex: 1;
  min-height: 0;
  padding-right: 2px;
  overflow-y: auto;
  overflow-x: clip;
  overscroll-behavior: contain;
  scrollbar-gutter: stable;
}

/* 最后一行不再叠加 mb-4，底部只保留页面统一间距 */
.home-page__body > .el-row:last-child > .el-col {
  margin-bottom: 0 !important;
}

.home-timeline {
  height: 356px;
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
