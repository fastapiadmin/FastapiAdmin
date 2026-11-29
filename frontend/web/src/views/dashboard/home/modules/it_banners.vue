<template>
  <div>
    <FaCarousel v-if="banners.length" height="400px">
      <ElCarouselItem v-for="banner in banners" :key="banner.id">
        <FaCardBanner
          :title="banner.title"
          :description="banner.description"
          :button="{
            show: true,
            text: '查看公告',
            color: 'var(--theme-color)',
            textColor: '#fff',
          }"
          @click="goNotices"
        />
      </ElCarouselItem>
    </FaCarousel>
    <FaEmptyState
      v-else
      icon="ri:notification-3-line"
      title="暂无通知"
      description="系统通知会集中展示在这里"
      class="h-100"
    />
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import FaCardBanner from "@/components/banners/fa-card-banner/index.vue";
import { useHomeData } from "../composables/useHomeData";

defineOptions({ name: "HomeItBanners" });

const router = useRouter();
const { state } = useHomeData();

const banners = computed(() =>
  state.notices.slice(0, 4).map((notice, index) => ({
    id: notice.id ?? index,
    title: notice.notice_title || "未命名公告",
    description: notice.description || notice.notice_type || "查看最新系统公告",
  }))
);

function goNotices() {
  void router.push("/system/notice");
}
</script>
