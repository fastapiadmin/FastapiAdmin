<template>
  <div class="fa-full-height message-center">
    <section
      class="message-center__surface"
      :aria-busy="loading"
      aria-labelledby="message-center-heading"
    >
      <header class="message-center__header">
        <div class="message-center__heading">
          <div class="message-center__heading-main">
            <span class="message-center__title-icon" aria-hidden="true">
              <FaSvgIcon icon="ri:inbox-2-line" />
            </span>
            <div class="message-center__heading-text">
              <h1 id="message-center-heading" class="message-center__title">
                {{ t("messageCenter.title") }}
              </h1>
              <p class="message-center__subtitle">{{ t("messageCenter.subtitle") }}</p>
            </div>
          </div>

          <div class="message-center__actions">
            <span class="message-center__summary">
              {{ t("messageCenter.unreadCount", { count: messageStore.unread }) }}
              <template v-if="inboxTotal > 0">
                · {{ t("messageCenter.totalCount", { count: inboxTotal }) }}
              </template>
            </span>
            <ElButton
              :disabled="messageStore.unread === 0 || markingAll"
              :loading="markingAll"
              @click="handleMarkAllRead"
            >
              <FaSvgIcon
                v-if="!markingAll"
                icon="ri:check-double-line"
                class="message-center__btn-icon"
              />
              {{ t("messageCenter.markAllRead") }}
            </ElButton>
            <MessageSoundToggle />
            <ElTooltip :content="t('common.refresh')" placement="top">
              <ElButton
                circle
                :loading="loading"
                :aria-label="t('common.refresh')"
                @click="refreshAll"
              >
                <FaSvgIcon v-if="!loading" icon="ri:refresh-line" />
              </ElButton>
            </ElTooltip>
          </div>
        </div>
      </header>

      <div class="message-center__controls">
        <div
          class="message-center__scope"
          role="group"
          :aria-label="t('messageCenter.scopeFilter')"
        >
          <button
            type="button"
            class="message-center__scope-button"
            :class="{ 'message-center__scope-button--active': filter === 'all' }"
            :aria-pressed="filter === 'all'"
            @click="handleScopeChange('all')"
          >
            {{ t("messageCenter.allShort") }}
            <span class="message-center__scope-count">{{ inboxTotal }}</span>
          </button>
          <button
            type="button"
            class="message-center__scope-button"
            :class="{ 'message-center__scope-button--active': filter === 'unread' }"
            :aria-pressed="filter === 'unread'"
            @click="handleScopeChange('unread')"
          >
            {{ t("messageCenter.unreadShort") }}
            <span class="message-center__scope-count">{{ messageStore.unread }}</span>
          </button>
        </div>

        <span class="message-center__control-divider" aria-hidden="true"></span>

        <div class="message-center__types">
          <MessageTypeFilter
            v-model="typeFilter"
            :counts="typeCounts"
            :mode="filter === 'unread' ? 'unread' : 'total'"
            nowrap
          />
        </div>
      </div>

      <div class="message-center__split">
        <section class="message-list-pane" :aria-label="t('messageCenter.listLabel')">
          <div
            class="message-list-pane__scroll"
            :class="{ 'message-list-pane__scroll--refreshing': loading && messages.length > 0 }"
          >
            <MessageListSkeleton v-if="loading && !messages.length" :count="6" />

            <div v-else-if="loadError" class="message-list-pane__state">
              <FaEmptyState :show-detail="true" :title="t('messageCenter.loadFailed')" actions>
                <ElButton type="primary" @click="refreshAll">
                  {{ t("messageCenter.retry") }}
                </ElButton>
              </FaEmptyState>
            </div>

            <div v-else-if="!messages.length" class="message-list-pane__state">
              <FaEmptyState
                :show-detail="true"
                :title="emptyTitle"
                :description="emptyDescription"
              />
            </div>

            <ul v-else class="message-list">
              <li v-for="item in messages" :key="item.key">
                <MessageListItem
                  :message="item"
                  :active="selectedItem?.key === item.key"
                  @select="handleSelectMessage"
                />
              </li>
            </ul>
          </div>

          <footer v-if="total > 0 && !loadError" class="message-list-pane__footer">
            <FaPagination
              v-model:page="pageNo"
              v-model:limit="pageSize"
              :total="total"
              :page-sizes="[10, 20, 50]"
              :pager-count="5"
              layout="total, sizes, prev, pager, next"
              size="small"
              background
              @pagination="handlePagination"
            />
          </footer>
        </section>

        <section
          v-if="isDesktop"
          class="message-reader-pane"
          :aria-label="t('messageCenter.readerLabel')"
        >
          <article
            v-if="selectedItem"
            :key="selectedItem.key"
            ref="readerRef"
            class="message-reader"
          >
            <div class="message-reader__meta">
              <span class="message-reader__type">{{ typeLabel(selectedItem.message_type) }}</span>
              <time>{{ selectedItem.created_time || "-" }}</time>
            </div>
            <h2 class="message-reader__title">{{ selectedItem.title }}</h2>
            <div class="message-reader__divider" aria-hidden="true"></div>
            <p v-if="selectedItem.content" class="message-reader__content">
              {{ selectedItem.content }}
            </p>
            <p v-else class="message-reader__empty">{{ t("messageCenter.noContent") }}</p>
            <div v-if="selectedItem.link" class="message-reader__actions">
              <ElButton type="primary" @click="openSelectedLink">
                {{ t("messageCenter.openLink") }}
                <FaSvgIcon icon="ri:arrow-right-line" class="message-reader__link-icon" />
              </ElButton>
            </div>
          </article>

          <div v-else class="message-reader__placeholder">
            <span class="message-reader__placeholder-icon" aria-hidden="true">
              <FaSvgIcon icon="ri:article-line" />
            </span>
            <p class="message-reader__placeholder-title">{{ t("messageCenter.selectToRead") }}</p>
            <p class="message-reader__placeholder-hint">{{ t("messageCenter.selectHint") }}</p>
          </div>
        </section>
      </div>
    </section>

    <MessageDetailDialog v-model="detailVisible" :item="detailItem" />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onActivated, onMounted, ref, watch } from "vue";
import { useMediaQuery } from "@vueuse/core";
import { useI18n } from "vue-i18n";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import MessageAPI, {
  type MessageFeedItem,
  type MessageFeedTypeCount,
  type MessageType,
} from "@/api/module_system/message";
import { messageTypeLabelKey } from "@/utils/message-center";
import { useMessageStore } from "@stores";
import MessageDetailDialog from "./components/MessageDetailDialog.vue";
import MessageListItem from "./components/MessageListItem.vue";
import MessageListSkeleton from "./components/MessageListSkeleton.vue";
import MessageTypeFilter from "./components/MessageTypeFilter.vue";

defineOptions({ name: "MessageCenter" });

const { t } = useI18n();
const router = useRouter();
const messageStore = useMessageStore();
const isDesktop = useMediaQuery("(min-width: 1025px)");

const filter = ref<"all" | "unread">("all");
const typeFilter = ref<"" | MessageType>("");
const typeCounts = ref<MessageFeedTypeCount[]>([]);
const pageNo = ref(1);
const pageSize = ref(10);
const total = ref(0);
const messages = ref<MessageFeedItem[]>([]);
const loading = ref(false);
const loadError = ref(false);
const markingAll = ref(false);
const loadedOnce = ref(false);
const detailVisible = ref(false);
const detailItem = ref<MessageFeedItem | null>(null);
const selectedItem = ref<MessageFeedItem | null>(null);
const readerRef = ref<HTMLElement | null>(null);

let listRequestSeq = 0;

const inboxTotal = computed(() => {
  const counted = typeCounts.value.reduce((sum, item) => sum + item.total, 0);
  return counted || total.value;
});

const emptyTitle = computed(() => {
  if (typeFilter.value) return t("messageCenter.emptyFiltered");
  if (filter.value === "unread") return t("messageCenter.emptyUnread");
  return t("messageCenter.empty");
});

const emptyDescription = computed(() => {
  if (typeFilter.value) return t("messageCenter.emptyFilteredDesc");
  if (filter.value === "unread") return t("messageCenter.emptyUnreadDesc");
  return t("messageCenter.emptyDesc");
});

function typeLabel(type: string): string {
  return t(messageTypeLabelKey(type));
}

function syncSelectedItem(): void {
  const current = selectedItem.value;
  if (!current) return;
  const fresh = messages.value.find((item) => item.key === current.key);
  if (fresh) selectedItem.value = fresh;
}

async function loadMessages(): Promise<void> {
  const requestId = ++listRequestSeq;
  loading.value = true;
  loadError.value = false;
  try {
    const response = await MessageAPI.feedList({
      page_no: pageNo.value,
      page_size: pageSize.value,
      ...(filter.value === "unread" ? { is_read: false } : {}),
      ...(typeFilter.value ? { message_type: typeFilter.value } : {}),
    });
    if (requestId !== listRequestSeq) return;
    if (!response.data.success) {
      messages.value = [];
      total.value = 0;
      loadError.value = true;
      return;
    }
    const page = response.data.data;
    messages.value = page?.items ?? [];
    total.value = page?.total ?? 0;
    syncSelectedItem();
  } catch {
    if (requestId !== listRequestSeq) return;
    messages.value = [];
    total.value = 0;
    loadError.value = true;
  } finally {
    if (requestId === listRequestSeq) loading.value = false;
  }
}

async function loadTypeCounts(): Promise<void> {
  try {
    const response = await MessageAPI.feedTypeCounts();
    if (response.data.success) {
      typeCounts.value = response.data.data ?? [];
    }
  } catch {
    // 类型统计只是辅助信息，失败不阻断消息列表与重试状态
  }
}

async function refreshAll(): Promise<void> {
  await Promise.all([loadMessages(), loadTypeCounts()]);
}

function resetListForFilterChange(): void {
  pageNo.value = 1;
  messages.value = [];
  total.value = 0;
  loadError.value = false;
  void loadMessages();
}

function handleScopeChange(scope: "all" | "unread"): void {
  if (filter.value === scope) return;
  filter.value = scope;
  resetListForFilterChange();
}

function handlePagination(): void {
  void loadMessages();
}

async function markItemRead(item: MessageFeedItem): Promise<void> {
  if (item.is_read) return;
  const payload = item.source === "notice" ? { notice_ids: [item.id] } : { message_ids: [item.id] };
  await messageStore.markRead(payload);
  item.is_read = true;
  if (selectedItem.value?.key === item.key) {
    selectedItem.value = { ...selectedItem.value, is_read: true };
  }
  if (detailItem.value?.key === item.key) {
    detailItem.value = { ...detailItem.value, is_read: true };
  }
  void loadTypeCounts();
  if (filter.value === "unread") {
    await loadMessages();
  }
}

async function markItemReadWithToast(item: MessageFeedItem): Promise<void> {
  try {
    await markItemRead(item);
  } catch {
    ElMessage.error(t("messageCenter.markReadFailed"));
  }
}

function handleSelectMessage(item: MessageFeedItem): void {
  if (!isDesktop.value) {
    detailItem.value = item;
    detailVisible.value = true;
  }
  selectedItem.value = item;
  void nextTick(() => readerRef.value?.scrollTo({ top: 0 }));
  void markItemReadWithToast(item);
}

async function handleMarkAllRead(): Promise<void> {
  if (markingAll.value) return;
  markingAll.value = true;
  try {
    await messageStore.markRead();
    if (selectedItem.value && !selectedItem.value.is_read) {
      selectedItem.value = { ...selectedItem.value, is_read: true };
    }
    if (detailItem.value && !detailItem.value.is_read) {
      detailItem.value = { ...detailItem.value, is_read: true };
    }
    if (filter.value === "unread") pageNo.value = 1;
    await refreshAll();
    ElMessage.success(t("messageCenter.markAllSuccess"));
  } catch {
    ElMessage.error(t("messageCenter.markReadFailed"));
  } finally {
    markingAll.value = false;
  }
}

function openSelectedLink(): void {
  const link = selectedItem.value?.link;
  if (link) void router.push(link);
}

watch(typeFilter, () => {
  resetListForFilterChange();
});

watch(
  () => messageStore.streamVersion,
  () => {
    if (loadedOnce.value) void refreshAll();
  }
);

onMounted(async () => {
  messageStore.startStream();
  void messageStore.refreshUnread();
  await refreshAll();
  loadedOnce.value = true;
});

onActivated(() => {
  if (loadedOnce.value) void refreshAll();
});
</script>

<style scoped lang="scss">
.message-center__surface {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: var(--fa-radius-md, 12px);
}

.message-center__header {
  flex-shrink: 0;
  padding: var(--fa-space-5) var(--fa-space-6) var(--fa-space-3);
}

.message-center__heading {
  display: flex;
  flex-wrap: wrap;
  gap: var(--fa-space-4);
  align-items: center;
  justify-content: space-between;
}

.message-center__heading-main {
  display: flex;
  gap: var(--fa-space-3);
  align-items: center;
  min-width: 0;
}

.message-center__title-icon {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  font-size: 20px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: var(--fa-radius-sm);
}

.message-center__heading-text {
  min-width: 0;
}

.message-center__title {
  margin: 0;
  font-size: var(--fa-font-lg);
  font-weight: 600;
  line-height: 1.4;
  color: var(--el-text-color-primary);
}

.message-center__subtitle {
  margin: 4px 0 0;
  font-size: var(--fa-font-xs);
  line-height: 1.55;
  color: var(--el-text-color-secondary);
}

.message-center__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--fa-space-2);
  align-items: center;
}

.message-center__summary {
  margin-right: var(--fa-space-1);
  font-size: var(--fa-font-xs);
  font-variant-numeric: tabular-nums;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.message-center__btn-icon {
  margin-right: 4px;
}

.message-center__controls {
  display: flex;
  flex-shrink: 0;
  flex-wrap: wrap;
  gap: var(--fa-space-3);
  align-items: center;
  padding: 0 var(--fa-space-6) var(--fa-space-4);
}

.message-center__scope {
  display: inline-flex;
  flex-shrink: 0;
  gap: 2px;
  padding: 2px;
  background: var(--el-fill-color-light);
  border-radius: var(--fa-radius-sm);
}

.message-center__scope-button {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 4px var(--fa-space-2);
  font: inherit;
  font-size: var(--fa-font-xs);
  line-height: 1.6;
  color: var(--el-text-color-regular);
  cursor: pointer;
  background: transparent;
  border: 0;
  border-radius: 6px;
  transition:
    color 0.15s ease,
    background-color 0.15s ease;
}

.message-center__scope-button:hover {
  color: var(--el-color-primary);
}

.message-center__scope-button:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 1px;
}

.message-center__scope-button--active {
  font-weight: 600;
  color: var(--el-color-primary);
  background: var(--el-bg-color);
  box-shadow: 0 1px 2px color-mix(in srgb, var(--el-text-color-primary) 10%, transparent);
}

.message-center__scope-count {
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  opacity: 0.65;
}

.message-center__scope-button--active .message-center__scope-count {
  opacity: 1;
}

.message-center__control-divider {
  flex-shrink: 0;
  width: 1px;
  height: 18px;
  background: var(--el-border-color-lighter);
}

.message-center__types {
  flex: 1;
  min-width: 0;
  overflow: hidden;
}

.message-center__split {
  display: flex;
  flex: 1;
  min-height: 0;
  border-top: 1px solid var(--el-border-color-lighter);
}

.message-list-pane {
  display: flex;
  flex: 0 0 clamp(330px, 36%, 400px);
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  border-right: 1px solid var(--el-border-color-lighter);
}

.message-list-pane__scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  transition: opacity 0.15s ease;
}

.message-list-pane__scroll--refreshing {
  opacity: 0.62;
}

.message-list {
  padding: 0;
  margin: 0;
  list-style: none;
}

.message-list > li + li {
  border-top: 1px solid var(--el-border-color-extra-light);
}

.message-list-pane__state {
  --fa-gray-500: var(--el-text-color-regular);
  --fa-gray-400: var(--el-text-color-secondary);

  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  min-height: 320px;
  padding: var(--fa-space-6) var(--fa-space-4);
}

.message-list-pane__footer {
  flex-shrink: 0;
  padding: var(--fa-space-2) var(--fa-space-3);
  border-top: 1px solid var(--el-border-color-lighter);
}

.message-reader-pane {
  flex: 1;
  min-width: 0;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.message-reader {
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: var(--fa-space-3);
  max-width: 860px;
  padding: 28px var(--fa-space-6) 32px;
}

.message-reader__meta {
  display: flex;
  flex-wrap: wrap;
  gap: var(--fa-space-3);
  align-items: center;
  font-size: var(--fa-font-xs);
  font-variant-numeric: tabular-nums;
  color: var(--el-text-color-secondary);
}

.message-reader__type {
  padding: 1px var(--fa-space-2);
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: var(--fa-radius-pill);
}

.message-reader__title {
  margin: 0;
  font-size: var(--fa-font-xl);
  font-weight: 600;
  line-height: 1.45;
  color: var(--el-text-color-primary);
  overflow-wrap: anywhere;
}

.message-reader__divider {
  width: 100%;
  height: 1px;
  background: var(--el-border-color-lighter);
}

.message-reader__content {
  margin: 0;
  font-size: var(--fa-font-sm);
  line-height: 1.9;
  color: var(--el-text-color-regular);
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.message-reader__empty {
  margin: 0;
  font-size: var(--fa-font-sm);
  color: var(--el-text-color-secondary);
}

.message-reader__actions {
  display: flex;
  padding-top: var(--fa-space-2);
}

.message-reader__link-icon {
  margin-left: 4px;
}

.message-reader__placeholder {
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  min-height: 360px;
  padding: var(--fa-space-6) var(--fa-space-4);
  text-align: center;
}

.message-reader__placeholder-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  margin-bottom: var(--fa-space-4);
  font-size: 28px;
  color: var(--el-text-color-placeholder);
  background: var(--el-fill-color-light);
  border-radius: 50%;
}

.message-reader__placeholder-title {
  margin: 0;
  font-size: var(--fa-font-sm);
  font-weight: 600;
  line-height: 1.5;
  color: var(--el-text-color-regular);
}

.message-reader__placeholder-hint {
  max-width: 280px;
  margin: 6px 0 0;
  font-size: var(--fa-font-xs);
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

@media (width <= 1024px) {
  .message-list-pane {
    flex: 1;
    border-right: 0;
  }
}

@media (width <= 640px) {
  .message-center__header {
    padding: var(--fa-space-4) var(--fa-space-4) var(--fa-space-2);
  }

  .message-center__heading {
    gap: var(--fa-space-3);
    align-items: flex-start;
  }

  .message-center__controls {
    padding: 0 var(--fa-space-4) var(--fa-space-3);
  }

  .message-center__actions {
    width: 100%;
  }

  .message-center__summary {
    flex-basis: 100%;
    margin-right: 0;
  }

  .message-center__control-divider {
    display: none;
  }

  .message-center__types {
    flex-basis: 100%;
  }

  .message-reader {
    padding: var(--fa-space-5) var(--fa-space-4) var(--fa-space-6);
  }
}
</style>
