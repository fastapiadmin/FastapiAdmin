<!-- 顶栏消息弹窗：站内消息 + 已发布公告/通知 -->
<template>
  <div
    ref="panelRef"
    class="fa-notification-panel"
    :style="{
      transform: show ? 'scale(1)' : 'scale(0.96)',
      opacity: show ? 1 : 0,
      pointerEvents: show ? 'auto' : 'none',
    }"
    v-show="visible"
    role="dialog"
    :aria-label="t('messageCenter.title')"
    @click.stop
  >
    <header class="notification-panel__header">
      <div class="notification-panel__heading">
        <h2 class="notification-panel__title">{{ t("messageCenter.title") }}</h2>
        <span v-if="messageStore.unread > 0" class="notification-panel__unread">
          {{ t("messageCenter.unreadCount", { count: messageStore.unread }) }}
        </span>
      </div>
      <div class="notification-panel__actions">
        <MessageSoundToggle size="small" />
        <ElButton
          v-if="messageStore.unread > 0"
          text
          type="primary"
          size="small"
          :loading="markingAll"
          @click.stop="handleMarkAllRead"
        >
          <FaSvgIcon
            v-if="!markingAll"
            icon="ri:check-double-line"
            class="notification-panel__btn-icon"
          />
          {{ t("messageCenter.markAllRead") }}
        </ElButton>
      </div>
    </header>

    <div
      class="notification-panel__scopes"
      role="tablist"
      :aria-label="t('messageCenter.scopeFilter')"
    >
      <button
        type="button"
        role="tab"
        class="notification-panel__scope"
        :class="{ 'notification-panel__scope--active': scope === 'all' }"
        :aria-selected="scope === 'all'"
        @click="handleScopeChange('all')"
      >
        {{ t("messageCenter.allShort") }}
        <span v-if="allCount > 0" class="notification-panel__scope-count">{{ allCount }}</span>
      </button>
      <button
        type="button"
        role="tab"
        class="notification-panel__scope"
        :class="{ 'notification-panel__scope--active': scope === 'unread' }"
        :aria-selected="scope === 'unread'"
        @click="handleScopeChange('unread')"
      >
        {{ t("messageCenter.unreadShort") }}
        <span v-if="messageStore.unread > 0" class="notification-panel__scope-count">
          {{ messageStore.unread }}
        </span>
      </button>
    </div>

    <div class="notification-panel__types">
      <MessageTypeFilter
        v-model="selectedType"
        :counts="typeCounts"
        :mode="scope === 'unread' ? 'unread' : 'total'"
      />
    </div>

    <div
      ref="bodyRef"
      class="notification-panel__body"
      :class="{ 'notification-panel__body--refreshing': loading && messages.length > 0 }"
      :aria-busy="loading"
    >
      <MessageListSkeleton v-if="loading && !messages.length" :count="5" />

      <div v-else-if="loadError" class="notification-panel__state">
        <FaEmptyState
          compact
          fill
          :show-detail="true"
          :title="t('messageCenter.loadFailed')"
          actions
        >
          <ElButton type="primary" @click.stop="refreshPopup">{{
            t("messageCenter.retry")
          }}</ElButton>
        </FaEmptyState>
      </div>

      <div v-else-if="!messages.length" class="notification-panel__state">
        <FaEmptyState
          compact
          fill
          :show-detail="true"
          :title="emptyTitle"
          :description="emptyDescription"
        />
      </div>

      <ul v-else class="notification-panel__list">
        <li v-for="item in messages" :key="item.key">
          <MessageListItem :message="item" @select="handleSelectMessage" />
        </li>
      </ul>
    </div>

    <footer class="notification-panel__footer">
      <ElButton text type="primary" class="notification-panel__view-all" @click="handleViewAll">
        {{ t("messageCenter.viewAllMessages") }}
        <FaSvgIcon icon="ri:arrow-right-s-line" class="notification-panel__view-all-icon" />
      </ElButton>
    </footer>

    <MessageDetailDialog v-model="detailVisible" :item="detailItem" />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { useI18n } from "vue-i18n";
import { ElMessage } from "element-plus";

import MessageAPI, {
  type MessageFeedItem,
  type MessageFeedTypeCount,
  type MessageType,
} from "@/api/module_system/message";
import MessageDetailDialog from "@/views/module_system/message/components/MessageDetailDialog.vue";
import MessageListItem from "@/views/module_system/message/components/MessageListItem.vue";
import MessageListSkeleton from "@/views/module_system/message/components/MessageListSkeleton.vue";
import MessageTypeFilter from "@/views/module_system/message/components/MessageTypeFilter.vue";
import { useMessageStore } from "@stores";

defineOptions({ name: "FaNotification" });

interface Props {
  value: boolean;
}

interface Emits {
  "update:value": [value: boolean];
}

const props = withDefaults(defineProps<Props>(), {});
const emit = defineEmits<Emits>();

const router = useRouter();
const { t } = useI18n();
const messageStore = useMessageStore();

const panelRef = ref<HTMLElement | null>(null);
const bodyRef = ref<HTMLElement | null>(null);
const show = ref(false);
const visible = ref(false);
const loading = ref(false);
const loadError = ref(false);
const markingAll = ref(false);
const messages = ref<MessageFeedItem[]>([]);
const detailVisible = ref(false);
const detailItem = ref<MessageFeedItem | null>(null);
const selectedType = ref<"" | MessageType>("");
const typeCounts = ref<MessageFeedTypeCount[]>([]);
const scope = ref<"all" | "unread">("all");
let hideTimer: ReturnType<typeof setTimeout> | undefined;
let requestSeq = 0;

const allCount = computed(() => typeCounts.value.reduce((sum, item) => sum + item.total, 0));

const emptyTitle = computed(() => {
  if (selectedType.value) return t("messageCenter.emptyFiltered");
  if (scope.value === "unread") return t("messageCenter.emptyUnread");
  return t("messageCenter.empty");
});

const emptyDescription = computed(() => {
  if (selectedType.value) return t("messageCenter.emptyFilteredDesc");
  if (scope.value === "unread") return t("messageCenter.emptyUnreadDesc");
  return t("messageCenter.emptyDesc");
});

function setOpen(open: boolean): void {
  if (hideTimer) {
    clearTimeout(hideTimer);
    hideTimer = undefined;
  }
  if (open) {
    visible.value = true;
    setTimeout(() => {
      show.value = true;
    }, 5);
  } else {
    show.value = false;
    hideTimer = setTimeout(() => {
      visible.value = false;
    }, 220);
  }
}

async function fetchMessages(): Promise<void> {
  const requestId = ++requestSeq;
  loading.value = true;
  loadError.value = false;
  try {
    const response = await MessageAPI.feedList({
      page_no: 1,
      page_size: 8,
      ...(selectedType.value ? { message_type: selectedType.value } : {}),
      ...(scope.value === "unread" ? { is_read: false } : {}),
    });
    if (requestId !== requestSeq) return;
    if (!response.data.success) {
      messages.value = [];
      loadError.value = true;
      return;
    }
    messages.value = response.data.data?.items ?? [];
  } catch {
    if (requestId !== requestSeq) return;
    messages.value = [];
    loadError.value = true;
  } finally {
    if (requestId === requestSeq) loading.value = false;
  }
}

async function fetchTypeCounts(): Promise<void> {
  try {
    const response = await MessageAPI.feedTypeCounts();
    typeCounts.value = response.data.success ? (response.data.data ?? []) : [];
  } catch {
    typeCounts.value = [];
  }
}

function refreshPopup(): void {
  void fetchMessages();
  void fetchTypeCounts();
  void messageStore.refreshUnread();
}

async function markItemRead(item: MessageFeedItem): Promise<void> {
  if (item.is_read) return;
  const payload = item.source === "notice" ? { notice_ids: [item.id] } : { message_ids: [item.id] };
  await messageStore.markRead(payload);
  item.is_read = true;
}

async function handleSelectMessage(item: MessageFeedItem): Promise<void> {
  emit("update:value", false);
  detailItem.value = { ...item };
  detailVisible.value = true;
  if (item.is_read) return;

  try {
    await markItemRead(item);
    if (detailItem.value?.key === item.key) {
      detailItem.value = { ...detailItem.value, is_read: true };
    }
    void fetchTypeCounts();
    if (scope.value === "unread") void fetchMessages();
  } catch {
    ElMessage.error(t("messageCenter.markReadFailed"));
  }
}

async function handleMarkAllRead(): Promise<void> {
  if (markingAll.value) return;
  markingAll.value = true;
  try {
    await messageStore.markRead();
    if (detailItem.value && !detailItem.value.is_read) {
      detailItem.value = { ...detailItem.value, is_read: true };
    }
    await Promise.all([fetchMessages(), fetchTypeCounts()]);
    ElMessage.success(t("messageCenter.markAllSuccess"));
  } catch {
    ElMessage.error(t("messageCenter.markReadFailed"));
  } finally {
    markingAll.value = false;
  }
}

function handleScopeChange(nextScope: "all" | "unread"): void {
  if (scope.value === nextScope) return;
  scope.value = nextScope;
  bodyRef.value?.scrollTo({ top: 0 });
  void fetchMessages();
}

function handleViewAll(): void {
  emit("update:value", false);
  void router.push({ name: "MessageCenter" });
}

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === "Escape" && props.value) {
    emit("update:value", false);
  }
}

watch(
  () => props.value,
  (open) => {
    setOpen(open);
    if (open) {
      refreshPopup();
      void nextTick(() => bodyRef.value?.scrollTo({ top: 0 }));
    }
  }
);

watch(selectedType, () => {
  bodyRef.value?.scrollTo({ top: 0 });
  void fetchMessages();
});

watch(
  () => messageStore.streamVersion,
  () => {
    if (props.value) refreshPopup();
  }
);

onMounted(() => {
  window.addEventListener("keydown", handleKeydown);
});

onUnmounted(() => {
  if (hideTimer) clearTimeout(hideTimer);
  window.removeEventListener("keydown", handleKeydown);
});
</script>

<style scoped lang="scss">
.fa-notification-panel {
  position: absolute;
  top: 3.625rem;
  right: 1.25rem;
  z-index: 30;
  display: flex;
  flex-direction: column;
  width: min(420px, calc(100vw - 24px));
  height: min(640px, calc(100vh - 100px));
  max-height: min(640px, calc(100vh - 100px));
  overflow: hidden;
  background: var(--el-bg-color-overlay, var(--el-bg-color));
  border: 1px solid var(--el-border-color-lighter);
  border-radius: var(--fa-radius-lg, 16px);
  box-shadow: var(--el-box-shadow-light);
  transform-origin: top right;
  transition:
    transform 0.2s ease,
    opacity 0.2s ease;
}

.notification-panel__header {
  display: flex;
  flex-shrink: 0;
  gap: var(--fa-space-3);
  align-items: center;
  justify-content: space-between;
  padding: var(--fa-space-4) var(--fa-space-4) var(--fa-space-2);
}

.notification-panel__heading {
  display: flex;
  gap: var(--fa-space-2);
  align-items: center;
  min-width: 0;
}

.notification-panel__actions {
  display: flex;
  flex-shrink: 0;
  gap: var(--fa-space-1);
  align-items: center;
}

.notification-panel__title {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  line-height: 1.5;
  color: var(--el-text-color-primary);
}

.notification-panel__unread {
  padding: 0 7px;
  font-size: var(--fa-font-xs);
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  line-height: 20px;
  color: var(--el-color-primary);
  white-space: nowrap;
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: var(--fa-radius-pill);
}

.notification-panel__btn-icon {
  margin-right: 4px;
}

.notification-panel__scopes {
  display: flex;
  flex-shrink: 0;
  gap: var(--fa-space-4);
  align-items: center;
  padding: 0 var(--fa-space-4);
  border-bottom: 1px solid var(--el-border-color-extra-light);
}

.notification-panel__scope {
  position: relative;
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: var(--fa-space-2) 0;
  font: inherit;
  font-size: var(--fa-font-xs);
  font-weight: 500;
  line-height: 1.6;
  color: var(--el-text-color-regular);
  cursor: pointer;
  background: none;
  border: 0;
  transition: color 0.15s ease;
}

.notification-panel__scope:hover {
  color: var(--el-color-primary);
}

.notification-panel__scope:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
  border-radius: 4px;
}

.notification-panel__scope--active {
  font-weight: 600;
  color: var(--el-color-primary);
}

.notification-panel__scope--active::after {
  position: absolute;
  right: 0;
  bottom: -1px;
  left: 0;
  height: 2px;
  content: "";
  background: var(--el-color-primary);
  border-radius: 2px;
}

.notification-panel__scope-count {
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  opacity: 0.7;
}

.notification-panel__types {
  flex-shrink: 0;
  padding: var(--fa-space-2) var(--fa-space-4);
  overflow: hidden;
}

.notification-panel__body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  transition: opacity 0.15s ease;
}

.notification-panel__body--refreshing {
  opacity: 0.62;
}

.notification-panel__state {
  --fa-gray-500: var(--el-text-color-regular);
  --fa-gray-400: var(--el-text-color-secondary);

  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 240px;
  padding: var(--fa-space-4);
}

.notification-panel__list {
  padding: 0;
  margin: 0;
  list-style: none;
}

.notification-panel__list > li + li {
  border-top: 1px solid var(--el-border-color-extra-light);
}

.notification-panel__footer {
  flex-shrink: 0;
  padding: var(--fa-space-2) var(--fa-space-3);
  border-top: 1px solid var(--el-border-color-lighter);
}

.notification-panel__view-all {
  width: 100%;
}

.notification-panel__view-all-icon {
  margin-left: 4px;
}

@media (width <= 640px) {
  .fa-notification-panel {
    top: 4.0625rem;
    right: 0;
    width: 100vw;
    height: min(640px, 80vh);
    max-height: 80vh;
    border-top: 0;
    border-radius: 0 0 var(--fa-radius-lg, 16px) var(--fa-radius-lg, 16px);
  }
}
</style>
