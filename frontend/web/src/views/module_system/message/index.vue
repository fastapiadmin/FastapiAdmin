<template>
  <div class="fa-full-height">
    <ElCard class="fa-table-card" shadow="never">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 class="m-0 text-lg font-semibold">{{ t("messageCenter.title") }}</h2>
          <p class="mt-1 mb-0 text-sm text-(--el-text-color-secondary)">
            {{ t("messageCenter.subtitle") }}
          </p>
        </div>
        <ElButton
          :disabled="messageStore.unread === 0 || markingAll"
          :loading="markingAll"
          @click="handleMarkAllRead"
        >
          <FaSvgIcon icon="ri:check-line" class="mr-1" />
          {{ t("messageCenter.markAllRead") }}
        </ElButton>
      </div>

      <div class="mt-4">
        <ElRadioGroup v-model="filter" @change="handleFilterChange">
          <ElRadioButton value="all">{{ t("messageCenter.all") }}</ElRadioButton>
          <ElRadioButton value="unread">
            {{ t("messageCenter.unreadWithCount", { count: messageStore.unread }) }}
          </ElRadioButton>
        </ElRadioGroup>
      </div>

      <div v-loading="loading" class="mt-3 min-h-40">
        <FaEmptyState
          v-if="loadError"
          :show-detail="true"
          :title="t('messageCenter.loadFailed')"
          actions
        >
          <ElButton type="primary" @click="loadMessages">{{ t("messageCenter.retry") }}</ElButton>
        </FaEmptyState>
        <FaEmptyState
          v-else-if="!loading && messages.length === 0"
          :show-detail="true"
          :title="t('messageCenter.empty')"
          :description="t('messageCenter.emptyDesc')"
        />
        <div v-else class="flex flex-col gap-2">
          <div
            v-for="item in messages"
            :key="item.id"
            role="button"
            tabindex="0"
            class="message-item w-full"
            :class="{ 'message-item--unread': !item.is_read }"
            @click="handleOpenMessage(item)"
            @keydown.enter.self="handleOpenMessage(item)"
            @keydown.space.self.prevent="handleOpenMessage(item)"
          >
            <span class="message-item__icon">
              <FaSvgIcon :icon="messageIcon(item)" />
            </span>
            <span class="min-w-0 flex-1 text-left">
              <span class="flex items-center gap-2">
                <span
                  class="truncate text-sm"
                  :class="item.is_read ? 'font-medium' : 'font-semibold'"
                  :title="item.title"
                >
                  {{ item.title }}
                </span>
                <span class="message-item__type shrink-0">
                  {{ typeLabel(item.message_type) }}
                </span>
              </span>
              <span v-if="item.content" class="message-item__content" :title="item.content">
                {{ item.content }}
              </span>
              <span class="message-item__meta">
                <span>{{ item.created_time || "-" }}</span>
                <span v-if="!item.is_read" class="message-item__unread-label">
                  {{ t("messageCenter.unread") }}
                </span>
                <span v-else class="message-item__read-label">
                  {{ t("messageCenter.read") }}
                </span>
              </span>
            </span>
            <ElButton
              v-if="item.link"
              text
              type="primary"
              size="small"
              class="shrink-0"
              @click.stop="handleOpenMessage(item)"
            >
              {{ t("messageCenter.view") }}
            </ElButton>
          </div>
        </div>
      </div>

      <div v-if="total > 0" class="mt-4 flex justify-end">
        <ElPagination
          v-model:current-page="pageNo"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next"
          @current-change="loadMessages"
          @size-change="handleSizeChange"
        />
      </div>
    </ElCard>
  </div>
</template>

<script setup lang="ts">
import { onActivated, onMounted, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import MessageAPI, { type MessageTable, type MessageType } from "@/api/module_system/message";
import { useMessageStore } from "@stores";

defineOptions({ name: "PublicMessageCenter" });

const { t } = useI18n();
const router = useRouter();
const messageStore = useMessageStore();

const filter = ref<"all" | "unread">("all");
const pageNo = ref(1);
const pageSize = ref(10);
const total = ref(0);
const messages = ref<MessageTable[]>([]);
const loading = ref(false);
const loadError = ref(false);
const markingAll = ref(false);
const loadedOnce = ref(false);

const typeIcons: Record<string, string> = {
  workflow_approval: "ri:time-line",
  workflow_result: "ri:git-branch-line",
  system: "ri:mail-line",
};

function messageIcon(item: MessageTable): string {
  return typeIcons[item.message_type] ?? "ri:mail-line";
}

function typeLabel(type: MessageType | string): string {
  const key = typeIcons[type] ? type : "system";
  return t(`messageCenter.types.${key}`);
}

async function loadMessages(): Promise<void> {
  loading.value = true;
  loadError.value = false;
  try {
    const response = await MessageAPI.list({
      page_no: pageNo.value,
      page_size: pageSize.value,
      ...(filter.value === "unread" ? { is_read: false } : {}),
    });
    if (!response.data.success) {
      loadError.value = true;
      return;
    }
    const page = response.data.data;
    messages.value = page?.items ?? [];
    total.value = page?.total ?? 0;
  } catch {
    loadError.value = true;
  } finally {
    loading.value = false;
  }
}

function handleFilterChange(): void {
  pageNo.value = 1;
  void loadMessages();
}

function handleSizeChange(): void {
  pageNo.value = 1;
  void loadMessages();
}

async function handleOpenMessage(item: MessageTable): Promise<void> {
  try {
    if (!item.is_read && typeof item.id === "number") {
      await messageStore.markRead([item.id]);
      item.is_read = true;
      if (filter.value === "unread") {
        await loadMessages();
      }
    }
    if (item.link) {
      await router.push(item.link);
    }
  } catch {
    ElMessage.error(t("messageCenter.loadFailed"));
  }
}

async function handleMarkAllRead(): Promise<void> {
  if (markingAll.value) return;
  markingAll.value = true;
  try {
    await messageStore.markRead();
    await loadMessages();
    ElMessage.success(t("messageCenter.markAllSuccess"));
  } catch {
    ElMessage.error(t("messageCenter.loadFailed"));
  } finally {
    markingAll.value = false;
  }
}

watch(
  () => messageStore.streamVersion,
  () => {
    if (loadedOnce.value) void loadMessages();
  }
);

onMounted(async () => {
  messageStore.startStream();
  void messageStore.refreshUnread();
  await loadMessages();
  loadedOnce.value = true;
});

onActivated(() => {
  if (loadedOnce.value) void loadMessages();
});
</script>

<style scoped lang="scss">
.message-item {
  display: flex;
  gap: var(--fa-space-3);
  align-items: flex-start;
  padding: var(--fa-space-3);
  text-align: left;
  cursor: pointer;
  background: var(--el-fill-color-blank);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: var(--fa-radius-sm);
  transition:
    background-color 0.15s ease,
    border-color 0.15s ease;
}

.message-item:hover {
  background: var(--el-fill-color-light);
  border-color: var(--el-border-color);
}

.message-item:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
}

.message-item--unread {
  background: color-mix(in srgb, var(--el-color-primary) 10%, var(--el-bg-color));
  border-color: color-mix(in srgb, var(--el-color-primary) 25%, var(--el-border-color-lighter));
}

.message-item__icon {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: calc(var(--fa-control-h-lg) - var(--fa-space-1));
  height: calc(var(--fa-control-h-lg) - var(--fa-space-1));
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 12%, transparent);
  border-radius: var(--fa-radius-sm);
}

.message-item__type {
  padding: 0 var(--fa-space-2);
  font-size: var(--fa-font-xs);
  line-height: var(--fa-font-xl);
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color-light);
  border-radius: var(--fa-radius-pill);
}

.message-item__content {
  display: -webkit-box;
  margin-top: var(--fa-space-2);
  overflow: hidden;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  font-size: var(--fa-font-sm);
  line-height: 1.6;
  color: var(--el-text-color-regular);
  overflow-wrap: anywhere;
}

.message-item__meta {
  display: flex;
  gap: var(--fa-space-2);
  align-items: center;
  margin-top: var(--fa-space-2);
  font-size: var(--fa-font-xs);
  color: var(--el-text-color-secondary);
  font-variant-numeric: tabular-nums;
}

.message-item__unread-label {
  color: var(--el-color-primary);
}

.message-item__read-label {
  color: var(--el-text-color-placeholder);
}
</style>
