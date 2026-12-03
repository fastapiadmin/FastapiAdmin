<!-- 空状态：统一使用 Element Plus ElEmpty（标题/说明/操作按钮） -->
<template>
  <ElEmpty
    class="fa-empty-state"
    :class="{ 'fa-empty-state--compact': compact }"
    :image-size="compact ? 44 : 80"
  >
    <template #description>
      <div v-if="title" class="fa-empty-state__title">{{ title }}</div>
      <div v-if="description" class="fa-empty-state__desc">{{ description }}</div>
    </template>
    <div v-if="$slots.default" class="fa-empty-state__actions">
      <slot />
    </div>
  </ElEmpty>
</template>

<script lang="ts" setup>
defineOptions({
  name: "FaEmptyState",
  inheritAttrs: false,
});

withDefaults(
  defineProps<{
    /** 兼容旧调用；统一后使用 Element Plus 默认空状态图 */
    icon?: string;
    /** 主标题 */
    title?: string;
    /** 说明文字 */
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
