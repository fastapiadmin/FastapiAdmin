<template>
  <div class="flex flex-col relative last:mb-0">
    <!-- 左列：主内容区 | 右列：侧边栏 -->
    <ElRow :gutter="16">
      <ElCol :xs="24" :md="16">
        <HomeHero class="mb-4" />

        <CardList />

        <HomeCapabilities class="mb-4" />

        <HomeShowcase class="mb-4" />
      </ElCol>

      <ElCol :xs="24" :md="8" class="flex flex-col gap-4">
        <HomeQuickStart class="mb-4" />
        <HomeActivity class="mb-4" />
      </ElCol>
    </ElRow>

    <HomeComponentShowcase />

    <ElRow :gutter="16">
      <ElCol :span="24" class="mb-4">
        <AboutProject />
      </ElCol>
    </ElRow>
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: "Home", inheritAttrs: false });

import HomeHero from "./modules/home-hero.vue";
import HomeCapabilities from "./modules/home-capabilities.vue";
import HomeShowcase from "./modules/home-showcase.vue";
import HomeActivity from "./modules/home-activity.vue";
import HomeQuickStart from "./modules/home-quick-start.vue";
import CardList from "./modules/card-list.vue";
import AboutProject from "./modules/about-project.vue";
import HomeComponentShowcase from "./modules/home-component-showcase.vue";
</script>
