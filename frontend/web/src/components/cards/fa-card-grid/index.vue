<!--
  FaCardGrid：ElRow/ElCol + ElCard 卡片网格 + 分页。
  - 提供 header/body/footer 三个插槽，透传 item、index。
  - 分页配置与 FaTable 一致：pagination { current, size, total } + paginationOptions 合并默认值。
-->
<template>
  <div class="fa-card-grid">
    <ElScrollbar
      class="fa-card-grid__main"
      :view-style="{ display: 'flex', flexDirection: 'column', minHeight: '100%' }"
    >
      <!-- 加载骨架 -->
      <div v-if="loading && isEmpty" class="fa-card-grid__skeleton">
        <ElSkeleton animated>
          <template #template>
            <ElRow :gutter="gutter">
              <ElCol
                v-for="i in skeletonItems"
                :key="i"
                :xs="xs"
                :sm="sm"
                :md="md"
                :lg="lg"
                :xl="xl"
                class="mb-4"
              >
                <ElSkeletonItem
                  variant="rect"
                  class="w-full"
                  :style="{ height: skeletonHeight, borderRadius: 'var(--custom-radius)' }"
                />
              </ElCol>
            </ElRow>
          </template>
        </ElSkeleton>
      </div>

      <!-- 卡片网格 -->
      <div v-else-if="!isEmpty" :style="{ padding: `0 ${gutter / 2}px` }">
        <ElRow :gutter="gutter">
          <ElCol
            v-for="(item, index) in items"
            :key="item[keyField] ?? index"
            :xs="xs"
            :sm="sm"
            :md="md"
            :lg="lg"
            :xl="xl"
            class="mb-4"
          >
            <ElCard
              class="fa-card"
              :class="cardClass"
              shadow="hover"
              :header-class="resolvedHeaderClass"
              :body-class="resolvedBodyClass"
              :footer-class="resolvedFooterClass"
              @click="(e: MouseEvent) => emit('itemClick', item, e)"
            >
              <template v-if="$slots.header" #header>
                <slot name="header" :item="item" :index="index" />
              </template>

              <slot :item="item" :index="index" />

              <template v-if="$slots.footer" #footer>
                <slot name="footer" :item="item" :index="index" />
              </template>
            </ElCard>
          </ElCol>
        </ElRow>
      </div>

      <!-- 空状态：有数据时不能渲染，否则会盖在卡片上显示“暂无数据” -->
      <div v-if="isEmpty" class="fa-card-grid__empty">
        <slot v-if="$slots.empty" name="empty" />
        <FaEmptyState
          v-else
          icon="ri:inbox-line"
          :title="emptyText || t('common.noData')"
          :size="emptyImageSize"
        />
      </div>
    </ElScrollbar>

    <!-- 分页 -->
    <div v-if="showPagination" class="fa-card-grid__pagination">
      <FaPagination
        :page="pagination!.current"
        :limit="pagination!.size"
        :total="pagination!.total"
        :page-sizes="mergedPaginationOptions.pageSizes"
        :layout="mergedPaginationOptions.layout"
        :background="mergedPaginationOptions.background"
        :pager-count="mergedPaginationOptions.pagerCount"
        :size="mergedPaginationOptions.size"
        :disabled="!!loading"
        @pagination="handlePaginationEvent"
      />
    </div>
  </div>
</template>

<script setup lang="ts" generic="T extends Record<string, any>">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { useWindowSize } from "@vueuse/core";
import { ElCard, ElRow, ElCol, ElSkeleton, ElSkeletonItem, ElScrollbar } from "element-plus";
import FaPagination from "@/components/tables/fa-pagination/index.vue";

defineOptions({ name: "FaCardGrid" });

const { t } = useI18n();

/** 分页状态 */
interface FaPaginationConfig {
  current: number;
  size: number;
  total: number;
}

/** 分页配置选项 */
interface PaginationOptions {
  pageSizes?: number[];
  layout?: string;
  background?: boolean;
  pagerCount?: number;
  size?: "" | "default" | "small" | "large";
  hideOnSinglePage?: boolean;
}

interface Props {
  items: T[];
  loading?: boolean;
  emptyText?: string;
  /** 空状态图片尺寸（与其它页面保持一致，默认 60） */
  emptyImageSize?: number;
  /** 分页状态（传入后显示分页器） */
  pagination?: FaPaginationConfig;
  /** 分页配置覆盖 */
  paginationOptions?: PaginationOptions;
  gutter?: number;
  keyField?: string;
  xs?: number;
  sm?: number;
  md?: number;
  lg?: number;
  xl?: number;
  cardClass?: string;
  headerClass?: string;
  bodyClass?: string;
  footerClass?: string;
  skeletonCount?: number;
  skeletonHeight?: string;
}

const props = withDefaults(defineProps<Props>(), {
  loading: false,
  emptyText: "",
  emptyImageSize: 60,
  pagination: undefined,
  paginationOptions: () => ({}),
  gutter: 16,
  keyField: "id",
  xs: 24,
  sm: 12,
  md: 8,
  lg: 6,
  xl: undefined,
  cardClass: "",
  headerClass: "",
  bodyClass: "",
  footerClass: "",
  skeletonCount: undefined,
  skeletonHeight: "340px",
});

const resolvedHeaderClass = computed(() =>
  ["fa-card__header", props.headerClass].filter(Boolean).join(" ")
);
const resolvedBodyClass = computed(() =>
  ["fa-card__body", props.bodyClass].filter(Boolean).join(" ")
);
const resolvedFooterClass = computed(() =>
  ["fa-card__footer", props.footerClass].filter(Boolean).join(" ")
);

interface Emits {
  (e: "itemClick", item: T, event: MouseEvent): void;
  (e: "pagination:size-change", val: number): void;
  (e: "pagination:current-change", val: number): void;
}

const emit = defineEmits<Emits>();

const { width } = useWindowSize();

/** 与 FaTable 保持同一套响应式分页控件顺序 */
const PAGINATION_LAYOUT = {
  MOBILE: "prev, pager, next, sizes, jumper, total",
  IPAD: "prev, pager, next, jumper, total",
  DESKTOP: "total, prev, pager, next, sizes, jumper",
} as const;

const responsiveLayout = computed(() => {
  if (width.value < 640) return PAGINATION_LAYOUT.MOBILE;
  if (width.value < 1024) return PAGINATION_LAYOUT.IPAD;
  return PAGINATION_LAYOUT.DESKTOP;
});

const DEFAULT_PAGINATION_OPTIONS: PaginationOptions = {
  pageSizes: [12, 24, 48],
  hideOnSinglePage: false,
};

const mergedPaginationOptions = computed(() => ({
  ...DEFAULT_PAGINATION_OPTIONS,
  layout: responsiveLayout.value,
  background: true,
  pagerCount: width.value > 1200 ? 7 : 5,
  ...props.paginationOptions,
}));

const isEmpty = computed(() => !props.items?.length);
const showPagination = computed(() => !!props.pagination);
const skeletonItems = computed(() => props.skeletonCount ?? props.pagination?.size ?? 6);

function handlePaginationEvent(payload: { page: number; limit: number }) {
  const p = props.pagination;
  if (!p) return;
  if (payload.limit !== p.size) {
    emit("pagination:size-change", payload.limit);
    return;
  }
  if (payload.page !== p.current) {
    emit("pagination:current-change", payload.page);
  }
}
</script>

<style scoped>
.fa-card-grid {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
}

.fa-card-grid__main {
  flex: 1;
  min-height: 0;
  padding-top: 10px;
}

.fa-card-grid__empty {
  display: flex;
  flex: 1;
  align-items: center;
  justify-content: center;
  min-height: 240px;
  padding: 32px 0;
}

.fa-card-grid__skeleton {
  padding: 6px 0;
}

.fa-card-grid__pagination {
  display: flex;
  flex-shrink: 0;
  justify-content: center;
  margin-top: var(--fa-space-2);
  padding-top: 13px;
  border-top: 1px solid var(--el-border-color-lighter);
}

/* 统一卡片壳层：所有 FaCardGrid 页面共用 */
.fa-card {
  display: flex;
  flex-direction: column;
}
</style>
