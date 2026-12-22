<template>
  <div class="message-skeleton" aria-hidden="true">
    <div v-for="index in count" :key="index" class="message-skeleton__row">
      <span class="message-skeleton__icon"></span>
      <span class="message-skeleton__body">
        <span class="message-skeleton__line message-skeleton__line--title"></span>
        <span class="message-skeleton__line message-skeleton__line--content"></span>
        <span class="message-skeleton__line message-skeleton__line--meta"></span>
      </span>
    </div>
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: "MessageListSkeleton" });

withDefaults(
  defineProps<{
    count?: number;
  }>(),
  {
    count: 4,
  }
);
</script>

<style scoped lang="scss">
.message-skeleton__row {
  display: flex;
  gap: var(--fa-space-3);
  align-items: flex-start;
  padding: var(--fa-space-3) var(--fa-space-4);
}

.message-skeleton__row + .message-skeleton__row {
  border-top: 1px solid var(--el-border-color-extra-light);
}

.message-skeleton__icon {
  flex-shrink: 0;
  width: 36px;
  height: 36px;
  background: var(--el-fill-color-light);
  border-radius: var(--fa-radius-sm);
}

.message-skeleton__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 8px;
  padding-top: 2px;
}

.message-skeleton__line {
  display: block;
  height: 10px;
  background: var(--el-fill-color-light);
  border-radius: var(--fa-radius-pill);
}

.message-skeleton__line--title {
  width: 58%;
  height: 12px;
}

.message-skeleton__line--content {
  width: 92%;
}

.message-skeleton__line--meta {
  width: 44%;
}

.message-skeleton__icon,
.message-skeleton__line {
  animation: message-skeleton-pulse 1.5s ease-in-out infinite;
}

@keyframes message-skeleton-pulse {
  0%,
  100% {
    opacity: 1;
  }

  50% {
    opacity: 0.45;
  }
}

@media (prefers-reduced-motion: reduce) {
  .message-skeleton__icon,
  .message-skeleton__line {
    animation: none;
  }
}
</style>
