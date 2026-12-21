<template>
  <div class="fa-page home-page">
    <div class="home-page__body">
      <FaDashboardSkeleton v-if="loading" />
      <template v-else>
        <ElRow :gutter="16">
          <ElCol :xs="24" :md="canLogins ? 16 : 24">
            <div class="mb-4">
              <Banner />
            </div>
            <CardList v-if="canMonitor" />

            <ElCard
              v-if="canLogins"
              shadow="hover"
              class="fa-card mt-4 overflow-hidden border border-(--el-border-color-lighter) rounded-xl flex flex-col h-138"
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
                      最近登录动态
                    </p>
                  </div>
                </div>
              </template>
              <div>
                <FaCalendar :initial-events="calendarEvents" readonly :demo="false" />
              </div>
            </ElCard>
          </ElCol>

          <ElCol :xs="24" :md="canLogins ? 8 : 24" class="home-side-stack">
            <QuickLinks />
            <TicketCard />
            <AboutProject compact />
          </ElCol>
        </ElRow>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: "Home", inheritAttrs: false });

import { computed, ref } from "vue";
import { useHomeData } from "./composables/useHomeData";
import Banner from "./modules/banner.vue";
import AboutProject from "./modules/about-project.vue";
import QuickLinks from "./modules/quick-links.vue";
import TicketCard from "./modules/ticket-card.vue";
import CardList from "./modules/card-list.vue";
import { checkPerm } from "@/utils/checkPerm";

const { calendarEvents } = useHomeData();
const loading = ref(false);

const canMonitor = computed(() => checkPerm("module_monitor:online:query"));
const canLogins = computed(() => checkPerm("module_system:login_log:query"));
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
  overflow: clip auto;
  scrollbar-gutter: stable;
  overscroll-behavior: contain;
}

.home-side-stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
</style>
