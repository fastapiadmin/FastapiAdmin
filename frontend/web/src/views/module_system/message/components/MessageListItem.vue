<template>
  <button
    type="button"
    class="message-list-item"
    :class="{
      'message-list-item--unread': !message.is_read,
      'message-list-item--active': active,
    }"
    :aria-current="active ? 'true' : undefined"
    :title="message.title"
    @click="emit('select', message)"
  >
    <span class="message-list-item__icon" aria-hidden="true">
      <FaSvgIcon :icon="messageTypeIcon(message.message_type)" />
    </span>
    <span class="message-list-item__body">
      <span class="message-list-item__top">
        <span class="message-list-item__title">{{ message.title }}</span>
        <span v-if="!message.is_read" class="message-list-item__dot" aria-hidden="true"></span>
      </span>
      <span v-if="message.content" class="message-list-item__excerpt">
        {{ message.content }}
      </span>
      <span class="message-list-item__meta">
        <span class="message-list-item__type">{{ typeLabel }}</span>
        <span aria-hidden="true">·</span>
        <time>{{ message.created_time || "-" }}</time>
        <span v-if="!message.is_read" class="sr-only"> · {{ t("messageCenter.unread") }} </span>
      </span>
    </span>
  </button>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import type { MessageFeedItem } from "@/api/module_system/message";
import { messageTypeIcon, messageTypeLabelKey } from "@/utils/message-center";

defineOptions({ name: "MessageListItem" });

const props = defineProps<{
  message: MessageFeedItem;
  active?: boolean;
}>();

const emit = defineEmits<{
  select: [message: MessageFeedItem];
}>();

const { t } = useI18n();

const typeLabel = computed(() => t(messageTypeLabelKey(props.message.message_type)));
</script>

<style scoped lang="scss">
.message-list-item {
  position: relative;
  display: flex;
  gap: var(--fa-space-3);
  align-items: flex-start;
  width: 100%;
  padding: var(--fa-space-3) var(--fa-space-4);
  font: inherit;
  color: inherit;
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: 0;
  transition:
    background-color 0.15s ease,
    box-shadow 0.15s ease;
}

.message-list-item:hover {
  background: var(--el-fill-color-light);
}

.message-list-item:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: -2px;
}

.message-list-item--active {
  background: color-mix(in srgb, var(--el-color-primary) 7%, var(--el-bg-color));
  box-shadow: inset 3px 0 0 var(--el-color-primary);
}

.message-list-item--active:hover {
  background: color-mix(in srgb, var(--el-color-primary) 9%, var(--el-bg-color));
}

.message-list-item__icon {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  font-size: 18px;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color-light);
  border-radius: var(--fa-radius-sm);
  transition:
    color 0.15s ease,
    background-color 0.15s ease;
}

.message-list-item--unread .message-list-item__icon {
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 11%, transparent);
}

.message-list-item__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.message-list-item__top {
  display: flex;
  gap: var(--fa-space-2);
  align-items: center;
  min-width: 0;
}

.message-list-item__title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: var(--fa-font-sm);
  font-weight: 500;
  line-height: var(--fa-font-xl);
  color: var(--el-text-color-primary);
  white-space: nowrap;
}

.message-list-item--unread .message-list-item__title {
  font-weight: 600;
}

.message-list-item__dot {
  flex-shrink: 0;
  width: 6px;
  height: 6px;
  background: var(--el-color-primary);
  border-radius: 50%;
}

.message-list-item__excerpt {
  display: -webkit-box;
  overflow: hidden;
  -webkit-line-clamp: 1;
  -webkit-box-orient: vertical;
  font-size: var(--fa-font-xs);
  line-height: 1.65;
  color: var(--el-text-color-regular);
  overflow-wrap: anywhere;
}

.message-list-item__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  font-size: var(--fa-font-xs);
  font-variant-numeric: tabular-nums;
  line-height: 1.5;
  color: var(--el-text-color-secondary);
}

.message-list-item__type {
  color: var(--el-text-color-regular);
}
</style>
