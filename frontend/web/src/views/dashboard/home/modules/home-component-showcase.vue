<template>
  <section class="home-component-showcase">
    <div class="home-component-showcase__head">
      <div>
        <span class="home-component-showcase__eyebrow">COMPONENT SHOWCASE</span>
        <h2>组件示例</h2>
        <p>Mock 数据仅用于展示 Fa 组件组合方式；上方首页数据来自真实接口。</p>
      </div>
      <FaStatusTag type="info" effect="plain" label="Mock data" />
    </div>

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

    <FaTimelineListCard
      :list="timelineData"
      title="最近交易"
      subtitle="2024年12月20日"
      class="home-component-showcase__timeline"
    />
  </section>
</template>

<script setup lang="ts">
import { getDashboardMock } from "@/mock/dashboard";
import Banner from "./banner.vue";
import ImageCards from "./image-cards.vue";
import ItBanners from "./it-banners.vue";
import NewUser from "./new-user.vue";
import QuickLinks from "./quick-links.vue";
import TodoList from "./todo-list.vue";

defineOptions({ name: "HomeComponentShowcase" });

const timelineData = getDashboardMock().timeline;
</script>

<style scoped lang="scss">
.home-component-showcase {
  margin-top: 24px;
  padding-top: 20px;
  border-top: 1px solid var(--el-border-color-lighter);
}

.home-component-showcase__head {
  display: flex;
  gap: 16px;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 14px;
}

.home-component-showcase__eyebrow {
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 9px;
  letter-spacing: 0.12em;
  color: var(--el-text-color-placeholder);
}

.home-component-showcase__head h2 {
  margin: 5px 0 0;
  font-size: 18px;
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--el-text-color-primary);
}

.home-component-showcase__head p {
  margin: 4px 0 0;
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.home-component-showcase__timeline {
  height: 432px;
  margin-top: 16px;
}

@media (width <= 640px) {
  .home-component-showcase__head {
    flex-direction: column;
  }
}
</style>
