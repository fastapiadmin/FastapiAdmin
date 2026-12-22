<template>
  <FaDialog
    :model-value="modelValue"
    :title="t('messageCenter.detailTitle')"
    width="min(620px, 94vw)"
    append-to-body
    @update:model-value="emit('update:modelValue', $event)"
  >
    <article v-if="item" class="message-detail">
      <div class="message-detail__meta">
        <span class="message-detail__type">{{ typeLabel }}</span>
        <time class="message-detail__time">{{ item.created_time || "-" }}</time>
      </div>
      <h3 class="message-detail__title">{{ item.title }}</h3>
      <div class="message-detail__divider" aria-hidden="true"></div>
      <p v-if="item.content" class="message-detail__content">{{ item.content }}</p>
      <p v-else class="message-detail__empty">{{ t("messageCenter.noContent") }}</p>
    </article>

    <template #footer>
      <div class="message-detail__footer">
        <ElButton @click="close">{{ t("messageCenter.close") }}</ElButton>
        <ElButton v-if="item?.link" type="primary" @click="openLink">
          {{ t("messageCenter.openLink") }}
          <FaSvgIcon icon="ri:arrow-right-line" class="message-detail__link-icon" />
        </ElButton>
      </div>
    </template>
  </FaDialog>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { useRouter } from "vue-router";
import type { MessageFeedItem } from "@/api/module_system/message";
import { messageTypeLabelKey } from "@/utils/message-center";

defineOptions({ name: "MessageDetailDialog" });

const props = defineProps<{
  modelValue: boolean;
  item: MessageFeedItem | null;
}>();

const emit = defineEmits<{
  "update:modelValue": [value: boolean];
}>();

const { t } = useI18n();
const router = useRouter();

const typeLabel = computed(() =>
  props.item ? t(messageTypeLabelKey(props.item.message_type)) : ""
);

function close(): void {
  emit("update:modelValue", false);
}

function openLink(): void {
  if (!props.item?.link) return;
  const link = props.item.link;
  close();
  void router.push(link);
}
</script>

<style scoped lang="scss">
.message-detail {
  display: flex;
  flex-direction: column;
  gap: var(--fa-space-3);
}

.message-detail__meta {
  display: flex;
  flex-wrap: wrap;
  gap: var(--fa-space-3);
  align-items: center;
  font-size: var(--fa-font-xs);
  font-variant-numeric: tabular-nums;
  color: var(--el-text-color-secondary);
}

.message-detail__type {
  padding: 1px var(--fa-space-2);
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: var(--fa-radius-pill);
}

.message-detail__time {
  color: var(--el-text-color-secondary);
}

.message-detail__title {
  margin: 0;
  font-size: var(--fa-font-xl);
  font-weight: 600;
  line-height: 1.45;
  color: var(--el-text-color-primary);
  overflow-wrap: anywhere;
}

.message-detail__divider {
  width: 100%;
  height: 1px;
  background: var(--el-border-color-lighter);
}

.message-detail__content {
  max-height: 56vh;
  margin: 0;
  overflow-y: auto;
  font-size: var(--fa-font-sm);
  line-height: 1.85;
  color: var(--el-text-color-regular);
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.message-detail__empty {
  margin: 0;
  font-size: var(--fa-font-sm);
  color: var(--el-text-color-secondary);
}

.message-detail__footer {
  display: flex;
  gap: var(--fa-space-2);
  align-items: center;
  justify-content: flex-end;
}

.message-detail__link-icon {
  margin-left: 4px;
}
</style>
