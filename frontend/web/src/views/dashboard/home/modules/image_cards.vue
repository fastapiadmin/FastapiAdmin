<template>
  <div>
    <FaCarousel v-if="cards.length" height="400px">
      <ElCarouselItem v-for="card in cards" :key="card.id" class="mb-5">
        <FaImageCard
          :imageUrl="card.imageUrl"
          :title="card.title"
          :category="card.category"
          :readTime="card.readTime"
          :views="0"
          :comments="0"
          :date="card.date"
          @click="goNotices"
        />
      </ElCarouselItem>
    </FaCarousel>
    <FaEmptyState
      v-else
      icon="ri:article-line"
      title="暂无公告"
      description="发布公告后会展示在这里"
      class="h-100"
    />
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import FaImageCard from "@/components/cards/fa-image-card/index.vue";
import cover1 from "@imgs/cover/img1.webp";
import cover2 from "@imgs/cover/img2.webp";
import cover3 from "@imgs/cover/img3.webp";
import cover4 from "@imgs/cover/img4.webp";
import { formatDateTime } from "@utils";
import { useHomeData } from "../composables/useHomeData";

defineOptions({ name: "HomeImageCards" });

const router = useRouter();
const { state } = useHomeData();
const covers = [cover1, cover2, cover3, cover4];

const cards = computed(() =>
  state.notices.slice(0, 4).map((notice, index) => ({
    id: notice.id ?? index,
    imageUrl: covers[index % covers.length]!,
    title: notice.notice_title || "未命名公告",
    category: notice.notice_type || "公告",
    readTime: "公告",
    date: formatDateTime(notice.created_time),
  }))
);

function goNotices() {
  void router.push("/system/notice");
}
</script>
