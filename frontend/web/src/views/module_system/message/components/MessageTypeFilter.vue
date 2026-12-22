<template>
  <div
    class="message-type-filter"
    :class="{ 'message-type-filter--nowrap': nowrap }"
    role="group"
    :aria-label="t('messageCenter.typeFilter')"
  >
    <button
      type="button"
      class="message-type-filter__item"
      :class="{ 'message-type-filter__item--active': model === '' }"
      :aria-pressed="model === ''"
      @click="model = ''"
    >
      <span>{{ t("messageCenter.allTypes") }}</span>
      <span class="message-type-filter__count">{{ countFor("") }}</span>
    </button>
    <button
      v-for="type in MESSAGE_TYPE_ORDER"
      :key="type"
      type="button"
      class="message-type-filter__item"
      :class="{ 'message-type-filter__item--active': model === type }"
      :aria-pressed="model === type"
      @click="model = type"
    >
      <span>{{ t(messageTypeLabelKey(type)) }}</span>
      <span class="message-type-filter__count">{{ countFor(type) }}</span>
    </button>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from "vue-i18n";
import type { MessageFeedTypeCount, MessageType } from "@/api/module_system/message";
import { MESSAGE_TYPE_ORDER, messageTypeLabelKey } from "@/utils/message-center";

const model = defineModel<"" | MessageType>({ default: "" });

const props = withDefaults(
  defineProps<{
    counts?: MessageFeedTypeCount[];
    mode?: "total" | "unread";
    nowrap?: boolean;
  }>(),
  {
    counts: () => [],
    mode: "total",
    nowrap: false,
  }
);

const { t } = useI18n();

function countFor(type: "" | MessageType): number {
  const rows = type ? props.counts.filter((item) => item.message_type === type) : props.counts;
  return rows.reduce(
    (total, item) => total + (props.mode === "unread" ? item.unread : item.total),
    0
  );
}
</script>

<style scoped lang="scss">
.message-type-filter {
  display: flex;
  flex-shrink: 0;
  flex-wrap: wrap;
  gap: var(--fa-space-2);
}

.message-type-filter--nowrap {
  flex-wrap: nowrap;
  overflow-x: auto;
  scrollbar-width: none;
}

.message-type-filter--nowrap::-webkit-scrollbar {
  display: none;
}

.message-type-filter__item {
  display: inline-flex;
  flex-shrink: 0;
  gap: var(--fa-space-1);
  align-items: center;
  padding: var(--fa-space-1) var(--fa-space-2);
  font-size: var(--fa-font-xs);
  color: var(--el-text-color-regular);
  cursor: pointer;
  background: var(--el-fill-color-blank);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: var(--fa-radius-pill);
  transition:
    color 0.15s ease,
    background-color 0.15s ease,
    border-color 0.15s ease;
}

.message-type-filter__item:hover {
  color: var(--el-color-primary);
  border-color: color-mix(in srgb, var(--el-color-primary) 35%, var(--el-border-color-lighter));
}

.message-type-filter__item:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 1px;
}

.message-type-filter__item--active {
  font-weight: 600;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-color: color-mix(in srgb, var(--el-color-primary) 35%, var(--el-border-color-lighter));
}

.message-type-filter__count {
  font-variant-numeric: tabular-nums;
  opacity: 0.75;
}
</style>
