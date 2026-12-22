<template>
  <div class="sidebar" :class="{ collapsed: isCollapsed }">
    <div v-if="showBrand" class="sidebar-header">
      <div class="logo-section">
        <ElIcon class="logo-icon" :size="28"><ChatDotRound /></ElIcon>
      </div>
    </div>

    <ElScrollbar class="sidebar-content" :view-class="isCollapsed ? 'p-2' : 'p-4'">
      <template v-if="!isCollapsed">
        <div class="new-session-section">
          <ElButton
            v-hasPerm="['module_task:ai:chat:create']"
            type="primary"
            class="new-session-btn"
            @click="handleNewSession"
          >
            <ElIcon class="btn-icon"><FaSvgIcon icon="ri:add-line" /></ElIcon>
            <span>新建任务</span>
          </ElButton>
        </div>

        <div class="workbench-section">
          <div class="workbench-list">
            <button
              v-for="item in CHAT_PANEL_ITEMS"
              :key="item.key"
              type="button"
              class="workbench-item"
              :class="{ active: activePanel === item.key }"
              :aria-pressed="activePanel === item.key"
              @click="handleOpenPanel(item.key)"
            >
              <FaSvgIcon :icon="item.icon" class="workbench-item__icon" />
              <span class="workbench-item__label">{{ item.label }}</span>
            </button>
          </div>
        </div>

        <div class="history-section">
          <div class="section-head">
            <template v-if="showSearch">
              <ElInput
                ref="searchInputRef"
                v-model="searchQuery"
                class="section-search"
                size="small"
                placeholder="搜索任务/会话"
                :prefix-icon="Search"
                clearable
                @input="handleSearch"
              />
              <button
                type="button"
                class="section-action"
                aria-label="关闭搜索"
                title="关闭搜索"
                @click="closeSearch"
              >
                <FaSvgIcon icon="ri:close-line" />
              </button>
            </template>
            <template v-else>
              <div class="section-caption">会话历史</div>
              <button
                type="button"
                class="section-action"
                aria-label="搜索会话"
                title="搜索会话"
                @click="openSearch"
              >
                <FaSvgIcon icon="ri:search-line" />
              </button>
            </template>
          </div>
          <div class="history-groups">
            <div class="session-list">
              <div
                v-for="session in filteredSessions"
                :key="session.id"
                class="session-item"
                :class="{ active: currentSessionId === session.id }"
                @click="handleSelectSession(session)"
              >
                <span
                  v-if="thinkingSessionId === session.id"
                  class="session-status is-loading"
                  role="status"
                  aria-label="模型思考中"
                >
                  <ElIcon class="is-loading"><Loading /></ElIcon>
                </span>
                <span
                  v-else-if="isUnread(session)"
                  class="session-status is-done"
                  role="status"
                  aria-label="有未读回复"
                />
                <span class="session-title">
                  {{ session.title || session.session_data?.session_name || "未命名会话" }}
                </span>
                <ElDropdown trigger="click" @command="(cmd) => handleSessionCommand(cmd, session)">
                  <ElIcon class="more-icon" @click.stop><FaSvgIcon icon="ri:more-2-fill" /></ElIcon>
                  <template #dropdown>
                    <ElDropdownMenu>
                      <div v-hasPerm="['module_task:ai:chat:update']" style="display: contents">
                        <ElDropdownItem command="rename" class="session-menu-item">
                          <span class="session-menu-item__inner">
                            <FaSvgIcon icon="ri:edit-line" />
                            重命名
                          </span>
                        </ElDropdownItem>
                      </div>
                      <div v-hasPerm="['module_task:ai:chat:delete']" style="display: contents">
                        <ElDropdownItem
                          command="delete"
                          divided
                          class="session-menu-item session-menu-item--danger"
                        >
                          <span class="session-menu-item__inner">
                            <FaSvgIcon icon="ri:delete-bin-4-line" />
                            删除
                          </span>
                        </ElDropdownItem>
                      </div>
                    </ElDropdownMenu>
                  </template>
                </ElDropdown>
              </div>
            </div>
            <div v-if="filteredSessions.length === 0" class="empty-state">
              <FaEmptyState
                icon="ri:inbox-line"
                title="暂无会话历史"
                description="开启新对话后，会话会保存在这里"
                compact
                show-detail
              />
            </div>
          </div>
        </div>
      </template>

      <template v-else>
        <div class="collapsed-rail">
          <ElTooltip content="新建任务" placement="right" :show-after="300">
            <ElButton
              v-hasPerm="['module_task:ai:chat:create']"
              type="primary"
              circle
              class="collapsed-rail__new"
              aria-label="新建任务"
              @click="handleNewSession"
            >
              <FaSvgIcon icon="ri:add-line" />
            </ElButton>
          </ElTooltip>
          <div class="collapsed-rail__panels">
            <ElTooltip
              v-for="item in CHAT_PANEL_ITEMS"
              :key="item.key"
              :content="item.label"
              placement="right"
              :show-after="300"
            >
              <button
                type="button"
                class="collapsed-rail__item"
                :class="{ active: activePanel === item.key }"
                :aria-label="item.label"
                :aria-pressed="activePanel === item.key"
                @click="handleOpenPanel(item.key)"
              >
                <FaSvgIcon :icon="item.icon" />
              </button>
            </ElTooltip>
          </div>
        </div>
      </template>
    </ElScrollbar>

    <div class="sidebar-footer" :class="{ 'is-collapsed': isCollapsed }">
      <ElPopover
        v-if="isCollapsed"
        v-model:visible="historyPopoverVisible"
        trigger="click"
        placement="right-end"
        :width="260"
        :persistent="false"
      >
        <template #reference>
          <button
            type="button"
            class="sidebar-settings sidebar-history is-collapsed"
            title="历史会话"
            aria-label="历史会话"
            :aria-expanded="historyPopoverVisible"
          >
            <FaSvgIcon icon="ri:history-line" />
          </button>
        </template>
        <div class="collapsed-history">
          <div class="collapsed-history__head">最近会话</div>
          <div v-if="recentSessions.length" class="collapsed-history__list">
            <button
              v-for="session in recentSessions"
              :key="session.id"
              type="button"
              class="collapsed-history__item"
              :class="{ active: currentSessionId === session.id }"
              :title="session.title || '未命名会话'"
              @click="handleHistorySelect(session)"
            >
              <span class="collapsed-history__name">
                {{ session.title || session.session_data?.session_name || "未命名会话" }}
              </span>
              <span v-if="isUnread(session)" class="collapsed-history__unread" />
            </button>
          </div>
          <div v-else class="collapsed-history__empty">暂无会话历史</div>
        </div>
      </ElPopover>
      <button
        type="button"
        class="sidebar-settings"
        :class="{ 'is-collapsed': isCollapsed }"
        :title="isCollapsed ? '设置' : undefined"
        aria-label="设置"
        @click="emit('open-config')"
      >
        <ElIcon><Setting /></ElIcon>
        <span v-if="!isCollapsed">设置</span>
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ElMessage } from "element-plus";
import { ChatDotRound, Loading, Search, Setting } from "@element-plus/icons-vue";
import { ChatSession } from "@/api/module_ai/chat";
import AiChatAPI from "@/api/module_ai/chat";
import { confirmDelete, promptAction } from "@/hooks/core/useConfirm";
import { CHAT_PANEL_ITEMS, type ChatPanelKey } from "../panels";

interface Props {
  currentSessionId?: string | null;
  isCollapsed?: boolean;
  showBrand?: boolean;
  activePanel?: ChatPanelKey | null;
  thinkingSessionId?: string | null;
}

interface Emits {
  (e: "select-session", session: ChatSession): void;
  (e: "new-session"): void;
  (e: "open-config"): void;
  (e: "open-panel", panel: ChatPanelKey): void;
}

const {
  currentSessionId,
  isCollapsed = false,
  showBrand = true,
  activePanel = null,
  thinkingSessionId = null,
} = defineProps<Props>();
const emit = defineEmits<Emits>();

const handleOpenPanel = (panel: ChatPanelKey) => {
  emit("open-panel", panel);
};

const sessions = ref<ChatSession[]>([]);
const searchQuery = ref("");
const showSearch = ref(false);
const searchInputRef = ref<InstanceType<typeof ElInput>>();
const historyPopoverVisible = ref(false);

const openSearch = async () => {
  showSearch.value = true;
  await nextTick();
  searchInputRef.value?.focus();
};

const closeSearch = () => {
  showSearch.value = false;
  searchQuery.value = "";
};

const filteredSessions = computed<ChatSession[]>(() => {
  if (!searchQuery.value.trim()) {
    return sessions.value;
  }
  const query = searchQuery.value.toLowerCase();
  return sessions.value.filter((session: ChatSession) =>
    (session.title || "").toLowerCase().includes(query)
  );
});

const recentSessions = computed<ChatSession[]>(() => sessions.value.slice(0, 10));

const handleSearch = () => {};

const READ_STATE_KEY = "fa-ai-chat-read-at";

const loadReadState = (): Record<string, number> => {
  try {
    const parsed = JSON.parse(localStorage.getItem(READ_STATE_KEY) || "{}");
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
      return parsed as Record<string, number>;
    }
  } catch {
    // 本地存储损坏时按未记录处理
  }
  return {};
};

const readAtMap = ref<Record<string, number>>(loadReadState());

const persistReadState = () => {
  try {
    localStorage.setItem(READ_STATE_KEY, JSON.stringify(readAtMap.value));
  } catch {
    // 存储不可用时仅保留当前页面内的已读状态
  }
};

/** 有回复且在上次查看之后有更新的会话，视为“完成但未读” */
const isUnread = (session: ChatSession) =>
  (session.message_count ?? 0) > 0 &&
  (session.updated_at ?? 0) > (readAtMap.value[session.id] ?? 0);

const markRead = (session: ChatSession) => {
  if (!session.updated_at) return;
  if ((readAtMap.value[session.id] ?? 0) >= session.updated_at) return;
  readAtMap.value[session.id] = session.updated_at;
  persistReadState();
};

const handleSelectSession = (session: ChatSession) => {
  markRead(session);
  emit("select-session", session);
};

const handleHistorySelect = (session: ChatSession) => {
  historyPopoverVisible.value = false;
  handleSelectSession(session);
};

watch(
  () => currentSessionId,
  (id) => {
    if (!id) return;
    const session = sessions.value.find((item) => item.id === id);
    if (session) markRead(session);
  }
);

const handleNewSession = () => {
  emit("new-session");
};

const handleSessionCommand = async (command: string, session: ChatSession) => {
  if (command === "rename") {
    try {
      const value = await promptAction("请输入新的会话名称", "重命名", {
        inputPattern: /.+/,
        inputErrorMessage: "会话名称不能为空",
      });
      await AiChatAPI.updateSession(session.id, { title: value });
      session.title = value;
    } catch (error) {
      if (error === "cancel") {
        ElMessage.info("已取消重命名");
      }
      // 非 cancel 的接口错误已由拦截器提示
    }
  } else if (command === "delete") {
    try {
      await confirmDelete(`确定删除「${session.title}」吗？`);
      await AiChatAPI.deleteSession([session.id]);
      const index = sessions.value.findIndex((s: ChatSession) => s.id === session.id);
      if (index > -1) {
        sessions.value.splice(index, 1);
      }
    } catch (error) {
      if (error === "cancel") {
        ElMessage.info("已取消删除");
      }
      // 非 cancel 的接口错误已由拦截器提示
    }
  }
};

const loadSessions = async () => {
  try {
    const res = await AiChatAPI.getSessionList({ page_no: 1, page_size: 100 });
    const responseData = res.data;
    const data = responseData?.data;

    if (data?.items && Array.isArray(data.items)) {
      sessions.value = data.items
        .filter((item: any) => item.session_id !== undefined)
        .map((item: any) => ({
          id: item.session_id,
          title: item.session_data?.session_name || item.session_id?.slice(0, 8) || "新会话",
          created_at: item.created_at,
          updated_at: item.updated_at,
          message_count: item.message_count ?? item.runs?.length ?? 0,
          session_id: item.session_id,
          session_type: item.session_type,
          agent_id: item.agent_id,
          user_id: item.user_id,
          team_id: item.team_id,
          team_name: item.team_name,
          workflow_id: item.workflow_id,
          summary: item.summary,
          metadata: item.metadata,
          runs: item.runs,
          session_data: item.session_data,
          agent_data: item.agent_data,
          team_data: item.team_data,
          workflow_data: item.workflow_data,
          created_time: item.created_at ? new Date(item.created_at * 1000).toISOString() : null,
          updated_time: item.updated_at ? new Date(item.updated_at * 1000).toISOString() : null,
          messages: item.messages || [],
        }));

      // 首次见到的历史会话视为已读；之后更新的会话刷新后显示未读圆点
      let stateChanged = false;
      for (const session of sessions.value) {
        if (readAtMap.value[session.id] === undefined && session.updated_at) {
          readAtMap.value[session.id] = session.updated_at;
          stateChanged = true;
        }
        if (session.id === currentSessionId) markRead(session);
      }
      if (stateChanged) persistReadState();
    }
  } catch (error) {
    console.error("加载会话列表失败:", error);
  }
};

onMounted(() => {
  loadSessions();
});

defineExpose({
  loadSessions,
});
</script>

<style lang="scss" scoped>
.sidebar {
  display: flex;
  flex-direction: column;
  height: 100%;
  transition: width 0.3s ease;

  .sidebar-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px;

    .logo-section {
      display: flex;
      gap: 12px;
      align-items: center;

      .logo-icon {
        color: var(--el-color-primary);
      }

      .project-name {
        font-size: 16px;
        font-weight: 600;
        color: var(--el-text-color-primary);
      }
    }
  }

  .sidebar-content {
    flex: 1;

    .section-caption {
      padding: 0 4px;
      margin-bottom: 8px;
      font-size: 12px;
      font-weight: 500;
      color: var(--el-text-color-secondary);
      user-select: none;
    }

    .section-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 8px;

      .section-caption {
        margin-bottom: 0;
      }
    }

    .section-action {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 24px;
      height: 24px;
      padding: 0;
      font-size: 14px;
      color: var(--el-text-color-secondary);
      cursor: pointer;
      background: transparent;
      border: 0;
      border-radius: 6px;
      transition:
        color 0.16s ease,
        background-color 0.16s ease;

      &:hover {
        color: var(--el-color-primary);
        background: var(--el-fill-color-light);
      }
    }

    .new-session-section {
      margin-bottom: 16px;

      .new-session-btn {
        display: flex;
        gap: 8px;
        align-items: center;
        justify-content: center;
        width: 100%;
        border-radius: 20px;
        transition:
          background-color 0.2s ease,
          border-color 0.2s ease,
          color 0.2s ease,
          box-shadow 0.2s ease,
          transform 0.2s ease;

        .btn-icon {
          font-size: 16px;
        }

        &:hover {
          box-shadow: var(--el-box-shadow);
          transform: translateY(-1px);
        }

        &:active {
          transform: translateY(0);
        }
      }
    }

    .workbench-section {
      margin-bottom: 18px;

      .workbench-list {
        display: flex;
        flex-direction: column;
        gap: 2px;
      }

      .workbench-item {
        display: flex;
        gap: 10px;
        align-items: center;
        width: 100%;
        min-width: 0;
        padding: 8px 10px;
        font-size: 13.5px;
        line-height: 1.4;
        color: var(--el-text-color-regular);
        cursor: pointer;
        background: transparent;
        border: 0;
        border-radius: 10px;
        transition:
          color 0.16s ease,
          background-color 0.16s ease;

        &:hover {
          color: var(--el-color-primary);
          background: var(--el-fill-color-light);
        }

        &.active {
          color: var(--el-color-primary);
          background: var(--el-color-primary-light-9);
        }

        .workbench-item__icon {
          flex-shrink: 0;
          font-size: 17px;
        }

        .workbench-item__label {
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }
      }
    }

    .history-section {
      .section-search {
        flex: 1;
        min-width: 0;
      }

      .history-groups {
        .session-list {
          .session-item {
            position: relative;
            display: flex;
            gap: 10px;
            align-items: center;
            padding: 4px;
            margin-bottom: 6px;
            cursor: pointer;
            border: 1px solid transparent;
            border-radius: 14px;
            transition:
              background-color 0.2s ease,
              border-color 0.2s ease,
              color 0.2s ease,
              box-shadow 0.2s ease,
              transform 0.2s ease;

            &:hover {
              background: var(--el-fill-color-light);
              border-color: var(--el-border-color-light);
              transform: translateX(2px);
            }

            &.active {
              color: var(--el-color-primary);
              background: var(--el-color-primary-light-9);
              border-color: var(--el-border-color-light);
              box-shadow: none;
            }

            .session-status {
              display: inline-flex;
              flex-shrink: 0;
              align-items: center;
              justify-content: center;
              width: 16px;
              height: 16px;
              font-size: 14px;
              color: var(--el-color-primary);
            }

            .session-status.is-done {
              width: 8px;
              height: 8px;
              margin: 0 4px;
              background: var(--el-color-success);
              border-radius: 50%;
            }

            .session-title {
              flex: 1;
              overflow: hidden;
              text-overflow: ellipsis;
              font-size: 14px;
              font-weight: 400;
              white-space: nowrap;
              transition: font-weight 0.2s;
            }

            &.active .session-title {
              font-weight: 500;
            }

            .more-icon {
              flex-shrink: 0;
              padding: 4px;
              font-size: 16px;
              border-radius: 4px;
              opacity: 0;
              transition:
                background-color 0.2s,
                border-color 0.2s,
                color 0.2s,
                box-shadow 0.2s,
                transform 0.2s;

              &:hover {
                color: var(--el-color-primary);
                background: var(--el-fill-color);
              }
            }

            &:hover .more-icon {
              opacity: 1;
            }
          }
        }

        .empty-state {
          display: flex;
          flex-direction: column;
          gap: 8px;
          align-items: center;
          justify-content: center;
          padding: 40px 20px;
          color: var(--el-text-color-secondary);
        }
      }
    }
  }

  .sidebar-footer {
    display: flex;
    justify-content: stretch;
    padding: 12px;
    border-top: 1px solid var(--el-border-color-light);

    .sidebar-settings {
      display: flex;
      gap: 10px;
      align-items: center;
      justify-content: flex-start;
      width: 100%;
      padding: 8px 10px;
      font-size: 13.5px;
      color: var(--el-text-color-secondary);
      cursor: pointer;
      background: transparent;
      border: 0;
      border-radius: var(--fa-radius-sm, 8px);
      transition:
        color 0.16s ease,
        background-color 0.16s ease;

      &:hover {
        color: var(--el-color-primary);
        background: var(--el-fill-color-light);
      }

      &.is-collapsed {
        justify-content: center;
        padding: 8px;
        font-size: 18px;
      }
    }
  }
}

/* 折叠态：保留完整功能入口的图标轨 */
.sidebar .sidebar-content .collapsed-rail {
  display: flex;
  flex-direction: column;
  gap: 12px;
  align-items: center;
}

.sidebar .sidebar-content .collapsed-rail__new {
  width: 36px;
  height: 36px;
  padding: 0;
  border-radius: 50%;
}

.sidebar .sidebar-content .collapsed-rail__new .fa-svg-icon {
  font-size: 18px;
}

.sidebar .sidebar-content .collapsed-rail__panels {
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-items: center;
}

.sidebar .sidebar-content .collapsed-rail__item {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  padding: 0;
  font-size: 18px;
  color: var(--el-text-color-regular);
  cursor: pointer;
  background: transparent;
  border: 0;
  border-radius: var(--fa-radius-sm, 8px);
  transition:
    color 0.16s ease,
    background-color 0.16s ease;

  &:hover {
    color: var(--el-color-primary);
    background: var(--el-fill-color-light);
  }

  &.active {
    color: var(--el-color-primary);
    background: var(--el-color-primary-light-9);
  }

  &:focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }
}

.sidebar .sidebar-footer.is-collapsed {
  flex-direction: column;
  gap: 4px;
  align-items: center;
  padding: 8px 12px;
}

.sidebar .sidebar-footer .sidebar-history {
  position: relative;
}

.collapsed-history {
  display: flex;
  flex-direction: column;
  gap: 8px;

  .collapsed-history__head {
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }

  .collapsed-history__list {
    display: flex;
    flex-direction: column;
    gap: 2px;
    max-height: 320px;
    overflow-y: auto;
  }

  .collapsed-history__item {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
    width: 100%;
    padding: 8px 10px;
    font-size: 13px;
    color: var(--el-text-color-regular);
    text-align: left;
    cursor: pointer;
    background: transparent;
    border: 0;
    border-radius: var(--fa-radius-sm, 8px);

    &:hover {
      background: var(--el-fill-color-light);
    }

    &.active {
      color: var(--el-color-primary);
      background: var(--el-color-primary-light-9);
    }

    &:focus-visible {
      outline: 2px solid var(--el-color-primary);
      outline-offset: -2px;
    }
  }

  .collapsed-history__name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .collapsed-history__unread {
    flex-shrink: 0;
    width: 6px;
    height: 6px;
    background: var(--el-color-success);
    border-radius: 50%;
  }

  .collapsed-history__empty {
    padding: 18px 0;
    font-size: 13px;
    color: var(--el-text-color-secondary);
    text-align: center;
  }
}

/* 与 FaSidePanel 工作区风格对齐：方角、紧凑行、无位移动效 */
.sidebar .sidebar-header {
  padding: 10px 12px 8px;
}

.sidebar .logo-section .project-name {
  font-size: 14px;
}

.sidebar .sidebar-content .new-session-btn {
  border-radius: var(--fa-radius-sm, 8px);
}

.sidebar .sidebar-content .new-session-btn:hover {
  box-shadow: none;
  transform: none;
}

.sidebar .history-section .session-list .session-item {
  padding: 7px 8px;
  border-radius: var(--fa-radius-sm, 8px);
}

.sidebar .history-section .session-list .session-item:hover {
  border-color: transparent;
  transform: none;
}

.sidebar .history-section .session-list .session-item .session-title {
  font-size: 13px;
}

:global(.el-dropdown-menu__item.session-menu-item) {
  color: var(--el-text-color-regular);
}

:global(.el-dropdown-menu__item.session-menu-item--danger) {
  color: var(--el-color-danger);
}

:global(.el-dropdown-menu__item.session-menu-item--danger:hover) {
  color: var(--el-color-danger);
  background: var(--el-color-danger-light-9);
}

.session-menu-item__inner {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  font-size: 13px;
}

.session-menu-item__inner .fa-svg-icon {
  font-size: 14px;
}
</style>
