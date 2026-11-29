<template>
  <div class="flex flex-col relative last:mb-0">
    <FaDashboardSkeleton v-if="loading" />
    <template v-else>
      <!-- 左列：主内容区 | 右列：侧边栏 -->
      <ElRow :gutter="16">
        <ElCol :xs="24" :md="16">
          <HomeHero class="mb-4" />

          <CardList />

          <HomeCapabilities class="mb-4" />

          <HomeShowcase class="mb-4" />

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
                        >日程日历</span
                      >
                      <p
                        class="mt-0.5 text-xs font-normal leading-[1.45]"
                        style="color: var(--el-text-color-secondary)"
                      >
                        点击日期添加或编辑（本地演示）
                      </p>
                    </div>
                  </div>
                </template>
                <div>
                  <FaCalendar />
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
            title="最近交易"
            subtitle="2024年12月20日"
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

import { ref, defineAsyncComponent } from "vue";
import { getDashboardMock } from "@/mock/dashboard";
import HomeHero from "./modules/home-hero.vue";
import HomeCapabilities from "./modules/home-capabilities.vue";
import HomeShowcase from "./modules/home-showcase.vue";
import ImageCards from "./modules/image_cards.vue";
import ItBanners from "./modules/it_banners.vue";
import NewUser from "./modules/new-user.vue";
import TodoList from "./modules/todo-list.vue";
import CardList from "./modules/card-list.vue";
import AboutProject from "./modules/about-project.vue";
import QuickLinks from "./modules/quick-links.vue";

const mock = getDashboardMock();
const loading = ref(false);
const timelineData = ref(mock.timeline);

// 图表组件异步导入，减少首屏 echarts 加载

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
