<template>
  <div class="fa-full-height">
    <ElCard class="fa-table-card">
      <template #header>
        <div class="component-gallery__head">
          <div>
            <h2>组件示例</h2>
            <p>这些模块使用 mock 数据，用来展示 Fa 组件的组合方式；首页使用真实数据。</p>
          </div>
          <FaStatusTag type="info" effect="plain" label="Mock data" />
        </div>
      </template>

      <Banner class="mb-4" />

      <ElRow :gutter="16">
        <ElCol :xs="24" :lg="12">
          <ImageCards />
        </ElCol>
        <ElCol :xs="24" :lg="12">
          <ItBanners />
        </ElCol>
      </ElRow>

      <ElRow :gutter="16">
        <ElCol :xs="24" :lg="12">
          <NewUser />
        </ElCol>
        <ElCol :xs="24" :lg="6">
          <QuickLinks />
        </ElCol>
        <ElCol :xs="24" :lg="6">
          <TodoList />
        </ElCol>
      </ElRow>

      <ElRow :gutter="16">
        <ElCol :span="24">
          <FaTimelineListCard
            :list="timelineData"
            title="最近交易"
            subtitle="2024年12月20日"
            class="component-gallery__timeline"
          />
        </ElCol>
      </ElRow>
    </ElCard>
  </div>
</template>

<script setup lang="ts">
import { getDashboardMock } from "@/mock/dashboard";
import Banner from "./modules/banner.vue";
import ImageCards from "./modules/image-cards.vue";
import ItBanners from "./modules/it-banners.vue";
import NewUser from "./modules/new-user.vue";
import QuickLinks from "./modules/quick-links.vue";
import TodoList from "./modules/todo-list.vue";

defineOptions({ name: "DashboardComponents", inheritAttrs: false });

const timelineData = getDashboardMock().timeline;
</script>

<style scoped lang="scss">
.component-gallery__head {
  display: flex;
  gap: 16px;
  align-items: flex-start;
  justify-content: space-between;
}

.component-gallery__head h2 {
  margin: 0;
  font-size: 18px;
  font-weight: 650;
  color: var(--el-text-color-primary);
}

.component-gallery__head p {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.component-gallery__timeline {
  height: 432px;
  margin-top: 16px;
}
</style>
