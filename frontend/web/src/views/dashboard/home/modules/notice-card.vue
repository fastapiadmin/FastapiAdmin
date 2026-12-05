<template>
  <div class="fa-card home-notice-card h-[406px] p-5 flex flex-col overflow-hidden">
    <div class="home-panel-head">
      <h4>
        <span class="home-panel-head__icon"><FaSvgIcon icon="ri:notification-3-line" /></span>
        最新公告
      </h4>
      <ElButton v-if="showLink" link type="primary" @click="goNotices">全部公告</ElButton>
    </div>

    <template v-if="featured">
      <button type="button" class="home-notice-feature" @click="goNotices">
        <span class="home-notice-feature__tag">{{ featured.category }}</span>
        <strong>{{ featured.title }}</strong>
        <p>{{ featured.summary }}</p>
        <span class="home-notice-feature__meta">{{ featured.date }} · 查看详情 →</span>
      </button>

      <div class="home-notice-list">
        <button v-for="item in rest" :key="item.id" type="button" @click="goNotices">
          <span class="home-notice-list__dot"></span>
          <span class="home-notice-list__title">{{ item.title }}</span>
          <time>{{ item.date.slice(5, 10) }}</time>
        </button>
      </div>
    </template>

    <FaEmptyState
      v-else
      icon="ri:article-line"
      title="暂无公告"
      description="发布公告后会展示在这里"
      compact
      fill
    />
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import { formatDateTime } from "@utils";
import { useHomeData } from "../composables/useHomeData";

defineOptions({ name: "HomeNoticeCard" });

withDefaults(defineProps<{ showLink?: boolean }>(), { showLink: true });

const router = useRouter();
const { state } = useHomeData();

const notices = computed(() =>
  state.notices.map((notice, index) => ({
    id: notice.id ?? index,
    title: notice.notice_title || "未命名公告",
    category: notice.notice_type === "2" ? "公告" : "通知",
    summary: stripHtml(notice.description || notice.notice_content || "点击查看公告详情"),
    date: formatDateTime(notice.created_time).slice(0, 10),
  }))
);
const featured = computed(() => notices.value[0]);
const rest = computed(() => notices.value.slice(1, 3));

function stripHtml(value: string): string {
  return value.replace(/<[^>]+>/g, "").trim() || "点击查看公告详情";
}

function goNotices() {
  void router.push("/system/notice");
}
</script>

<style scoped lang="scss">
.home-panel-head {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.home-panel-head h4 {
  display: flex;
  gap: 8px;
  align-items: center;
  margin: 0;
  font-size: 13px;
  font-weight: 650;
  color: var(--el-text-color-primary);
}

.home-panel-head__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 7px;
}

.home-notice-feature {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  width: 100%;
  padding: 14px;
  text-align: left;
  cursor: pointer;
  background:
    radial-gradient(
      circle at 100% 0%,
      color-mix(in srgb, var(--el-color-primary) 14%, transparent),
      transparent 50%
    ),
    linear-gradient(
      135deg,
      color-mix(in srgb, var(--el-color-primary) 8%, var(--el-bg-color)),
      var(--el-bg-color)
    );
  border: 1px solid color-mix(in srgb, var(--el-color-primary) 14%, var(--el-border-color-lighter));
  border-radius: 12px;
  transition:
    border-color 0.16s ease,
    transform 0.16s ease;
}

.home-notice-feature:hover {
  border-color: color-mix(in srgb, var(--el-color-primary) 32%, var(--el-border-color-lighter));
  transform: translateY(-1px);
}

.home-notice-feature__tag {
  padding: 2px 6px;
  margin-bottom: 8px;
  font-size: 9px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 4px;
}

.home-notice-feature strong {
  display: -webkit-box;
  overflow: hidden;
  -webkit-line-clamp: 2;
  font-size: 13px;
  font-weight: 620;
  line-height: 1.45;
  color: var(--el-text-color-primary);
  -webkit-box-orient: vertical;
}

.home-notice-feature p {
  display: -webkit-box;
  margin: 6px 0 8px;
  overflow: hidden;
  -webkit-line-clamp: 2;
  font-size: 10px;
  line-height: 1.55;
  color: var(--el-text-color-secondary);
  -webkit-box-orient: vertical;
}

.home-notice-feature__meta {
  font-size: 9px;
  color: var(--el-text-color-placeholder);
}

.home-notice-list {
  display: flex;
  flex-direction: column;
  min-height: 0;
  margin-top: 8px;
}

.home-notice-list button {
  display: flex;
  gap: 8px;
  align-items: center;
  width: 100%;
  padding: 7px 2px;
  color: inherit;
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: 0;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.home-notice-list button:last-child {
  border-bottom: 0;
}

.home-notice-list__dot {
  flex: 0 0 auto;
  width: 4px;
  height: 4px;
  background: var(--el-color-primary);
  border-radius: 50%;
}

.home-notice-list__title {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 10px;
  color: var(--el-text-color-regular);
  white-space: nowrap;
}

.home-notice-list time {
  flex: 0 0 auto;
  font-size: 9px;
  color: var(--el-text-color-placeholder);
}
</style>
