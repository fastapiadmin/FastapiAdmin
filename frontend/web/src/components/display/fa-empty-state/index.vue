<!-- 空状态：全局统一使用 Element Plus ElEmpty，仅展示“暂无数据” -->
<template>
  <ElEmpty
    class="fa-empty-state"
    :class="{ 'fa-empty-state--compact': compact }"
    :image-size="compact ? 44 : 80"
    description="暂无数据"
  />
</template>

<script lang="ts" setup>
defineOptions({
  name: "FaEmptyState",
  inheritAttrs: false,
});

withDefaults(
  defineProps<{
    /** 兼容旧调用；统一空状态不再使用自定义图标 */
    icon?: string;
    /** 兼容旧调用；统一展示“暂无数据” */
    title?: string;
    /** 兼容旧调用；统一空状态不再展示说明 */
    description?: string;
    /** 紧凑模式：用于侧栏、卡片内部 */
    compact?: boolean;
  }>(),
  {
    icon: "ri:inbox-line",
    title: "",
    description: "",
    compact: false,
  }
);
</script>
