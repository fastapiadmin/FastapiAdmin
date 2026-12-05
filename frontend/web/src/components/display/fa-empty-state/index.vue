<!-- 空状态：统一 Element Plus ElEmpty；尺寸由 size 控制，默认仅展示“暂无数据” -->
<template>
  <ElEmpty
    class="fa-empty-state"
    :class="{
      'fa-empty-state--compact': compact,
      'fa-empty-state--fill': fill,
    }"
    :image-size="resolvedSize"
    description="暂无数据"
  >
    <template v-if="showDetail" #description>
      <div class="fa-empty-state__title">{{ title || "暂无数据" }}</div>
      <div v-if="description" class="fa-empty-state__desc">{{ description }}</div>
    </template>
    <div v-if="actions && $slots.default" class="fa-empty-state__actions">
      <slot />
    </div>
  </ElEmpty>
</template>

<script lang="ts" setup>
import { computed } from "vue";

defineOptions({
  name: "FaEmptyState",
  inheritAttrs: false,
});

type EmptySize = number | "sm" | "md" | "lg";

const props = withDefaults(
  defineProps<{
    /** 兼容旧调用；统一空状态使用 ElEmpty 内置图 */
    icon?: string;
    /** 兼容旧调用；统一展示“暂无数据” */
    title?: string;
    /** 兼容旧调用；统一不展示说明 */
    description?: string;
    /** 紧凑模式：用于侧栏、卡片内部；未显式传 size 时等价于 sm */
    compact?: boolean;
    /** 图标尺寸：sm=44 / md=60 / lg=80，也可以直接传数字 */
    size?: EmptySize;
    /** 仅错误重试等必要场景显示操作区 */
    actions?: boolean;
    /** 仅错误重试等必要场景显示标题和原因 */
    showDetail?: boolean;
    /** 填满固定高度父容器并垂直居中，用于卡片/面板空态 */
    fill?: boolean;
  }>(),
  {
    icon: "ri:inbox-line",
    title: "",
    description: "",
    compact: false,
    size: undefined,
    actions: false,
    showDetail: false,
    fill: false,
  }
);

const resolvedSize = computed(() => {
  if (typeof props.size === "number") return props.size;
  if (props.size === "sm") return 44;
  if (props.size === "md") return 60;
  if (props.size === "lg") return 80;
  return props.compact ? 44 : 60;
});
</script>

<style scoped lang="scss">
.fa-empty-state--fill {
  display: flex;
  flex: 1;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 0;
  padding: 0;
}
</style>
