<template>
  <div class="online-user-list">
    <div class="online-user-scroll">
      <button
        v-for="item in rows"
        :key="item.session_id"
        type="button"
        class="online-user-item"
        :class="{ 'is-selected': item.session_id === localSelected }"
        @click="handleSelect(item.session_id)"
      >
        <span class="online-user-avatar" :style="avatarStyle(item)">
          {{ userInitial(item) }}
        </span>
        <span class="online-user-main">
          <span class="online-user-top">
            <strong>{{ item.name || item.user_name || "未知用户" }}</strong>
            <em :class="isOnline(item) ? 'is-online' : 'is-offline'">
              {{ isOnline(item) ? "在线" : "离线" }}
            </em>
          </span>
          <span class="online-user-meta">
            <span><FaSvgIcon icon="ri:global-line" />{{ item.ipaddr || "—" }}</span>
            <span><FaSvgIcon icon="ri:map-pin-line" />{{ item.login_location || "未知位置" }}</span>
          </span>
          <span class="online-user-meta">
            <span
              ><FaSvgIcon icon="ri:computer-line" />{{ item.browser || "未知浏览器" }} ·
              {{ item.os || "未知系统" }}</span
            >
            <span><FaSvgIcon icon="ri:time-line" />{{ formatDateTime(item.login_time) }}</span>
          </span>
        </span>
        <span
          v-hasPerm="['module_monitor:online:delete']"
          class="online-kick"
          role="button"
          tabindex="0"
          title="强制退出该会话"
          @click.stop="kickSession(item)"
          @keydown.enter.stop="kickSession(item)"
        >
          强退
        </span>
      </button>
      <FaEmptyState v-if="!rows.length" title="暂无在线用户" compact fill />
    </div>
    <ElPagination
      v-model:current-page="pageNo"
      v-model:page-size="pageSize"
      class="online-user-pagination"
      layout="prev, pager, next"
      :total="total"
      :pager-count="5"
      size="small"
      @current-change="loadRows"
    />
    <div class="online-status-bottom">
      <span><i class="is-online"></i>在线</span>
      <span><i class="is-offline"></i>离线</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref, watch } from "vue";
import { formatDateTime } from "@utils";
import OnlineAPI from "@/api/module_monitor/online";
import type { OnlineUserTable } from "@/api/module_monitor/online";
import { Auth } from "@utils/auth";
import { confirmDelete } from "@/hooks/core/useConfirm";

defineOptions({ name: "OnlineUserList" });

const props = withDefaults(
  defineProps<{
    searchIp?: string;
    searchLocation?: string;
    selectedSessionId?: string | null;
    refreshKey?: number;
  }>(),
  { searchIp: "", searchLocation: "", selectedSessionId: null, refreshKey: 0 }
);
const emit = defineEmits<{ selectUser: [sessionId: string]; kicked: [sessionId: string] }>();

const rows = ref<OnlineUserTable[]>([]);
const localSelected = ref<string | null>(null);
const pageNo = ref(1);
const pageSize = ref(10);
const total = ref(0);
const loading = ref(false);
let searchTimer: ReturnType<typeof setTimeout> | undefined;

watch(
  () => props.selectedSessionId,
  (value) => {
    localSelected.value = value;
  },
  { immediate: true }
);

function handleSelect(sessionId: string) {
  localSelected.value = localSelected.value === sessionId ? null : sessionId;
  emit("selectUser", sessionId);
}

function search() {
  pageNo.value = 1;
  void loadRows();
}

function currentSessionId() {
  try {
    const token = Auth.getAccessToken();
    if (!token) return "";
    const encoded = token.split(".")[1];
    if (!encoded) return "";
    const payload = JSON.parse(atob(encoded.replace(/-/g, "+").replace(/_/g, "/")));
    return String(payload.sub || "");
  } catch {
    return "";
  }
}

async function kickSession(item: OnlineUserTable) {
  try {
    await confirmDelete(
      `确认强制退出「${item.name || item.user_name || item.session_id}」的会话？`
    );
    await OnlineAPI.deleteOnline(item.session_id);
    emit("kicked", item.session_id);
  } catch {
    // 用户取消或操作失败
  }
}

async function loadRows() {
  loading.value = true;
  try {
    const res = await OnlineAPI.listOnline({
      page_no: pageNo.value,
      page_size: pageSize.value,
      ipaddr: props.searchIp.trim() || undefined,
      login_location: props.searchLocation.trim() || undefined,
    });
    rows.value = res.data.data?.items ?? [];
    total.value = res.data.data?.total ?? 0;
    if (!rows.value.length && pageNo.value > 1) {
      pageNo.value -= 1;
      return loadRows();
    }
    if (!props.selectedSessionId) {
      const sessionId = currentSessionId();
      if (sessionId && rows.value.some((item) => item.session_id === sessionId)) {
        localSelected.value = sessionId;
        emit("selectUser", sessionId);
      }
    }
  } catch {
    rows.value = [];
    total.value = 0;
  } finally {
    loading.value = false;
  }
}

watch(
  () => [props.searchIp, props.searchLocation],
  () => {
    if (searchTimer) clearTimeout(searchTimer);
    searchTimer = setTimeout(search, 300);
  }
);
watch(
  () => props.refreshKey,
  () => void loadRows()
);
onMounted(loadRows);

function isOnline(row: OnlineUserTable) {
  return (row as OnlineUserTable & { online?: boolean }).online !== false;
}

function userInitial(row: OnlineUserTable) {
  return (row.name || row.user_name || "U").trim().slice(0, 1).toUpperCase();
}

function avatarStyle(row: OnlineUserTable) {
  const source = row.session_id || row.user_name || "online";
  let hash = 0;
  for (let i = 0; i < source.length; i += 1) hash = (hash * 31 + source.charCodeAt(i)) % 360;
  return {
    background: `linear-gradient(135deg, hsl(${hash} 62% 54%), hsl(${(hash + 38) % 360} 68% 46%))`,
  };
}
</script>

<style scoped lang="scss">
.online-user-list {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
}

.online-user-scroll {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
  overflow-y: auto;
}

.online-user-item {
  display: flex;
  flex: none;
  gap: 9px;
  align-items: flex-start;
  width: 100%;
  padding: 9px 8px;
  margin-bottom: 4px;
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: 1px solid transparent;
  border-radius: 9px;
  transition: 0.18s ease;
}

.online-user-item:hover {
  background: var(--default-box-color);
}

.online-user-item.is-selected {
  background: color-mix(in srgb, var(--el-color-primary) 8%, var(--default-box-color));
  border-color: color-mix(in srgb, var(--el-color-primary) 35%, transparent);
}

.online-user-avatar {
  display: grid;
  flex: none;
  place-items: center;
  width: 30px;
  height: 30px;
  font-size: 12px;
  font-weight: 700;
  color: #fff;
  border-radius: 50%;
}

.online-user-main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.online-user-top {
  display: flex;
  gap: 6px;
  align-items: center;
}

.online-user-top strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 11px;
  color: var(--fa-text-1);
  white-space: nowrap;
}

.online-user-top em {
  flex: none;
  padding: 1px 4px;
  font-size: 8px;
  font-style: normal;
  border-radius: 3px;
}

.online-user-top .is-online {
  color: var(--el-color-success);
  background: color-mix(in srgb, var(--el-color-success) 10%, transparent);
}

.online-user-top .is-offline {
  color: var(--el-color-danger);
  background: color-mix(in srgb, var(--el-color-danger) 10%, transparent);
}

.online-user-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 3px 8px;
  font-size: 9px;
  color: var(--fa-text-3);
}

.online-kick {
  flex: none;
  padding: 2px 6px;
  font-size: 9px;
  color: var(--el-color-danger);
  cursor: pointer;
  background: color-mix(in srgb, var(--el-color-danger) 8%, transparent);
  border: 1px solid color-mix(in srgb, var(--el-color-danger) 20%, transparent);
  border-radius: 4px;
  opacity: 0;
  transition: opacity 0.16s ease;
}

.online-user-item:hover .online-kick,
.online-user-item.is-selected .online-kick {
  opacity: 1;
}
@media (hover: none) {
  .online-kick {
    opacity: 1;
  }
}

.online-user-meta span {
  display: inline-flex;
  gap: 3px;
  align-items: center;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.online-user-empty {
  padding: 40px 0;
  font-size: 10px;
  color: var(--fa-text-3);
  text-align: center;
}

.online-user-pagination {
  justify-content: center;
  padding: 6px 0;
  border-top: 1px solid var(--fa-border-subtle);
}

.online-status-bottom {
  display: flex;
  flex: none;
  gap: 16px;
  align-items: center;
  justify-content: flex-end;
  padding: 9px 2px 2px;
  margin-top: auto;
  font-size: 10px;
  color: var(--fa-text-2);
  border-top: 1px solid var(--fa-border-subtle);
}

.online-status-bottom span {
  display: inline-flex;
  gap: 6px;
  align-items: center;
}

.online-status-bottom i {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}

.online-status-bottom .is-online {
  background: var(--el-color-success);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--el-color-success) 12%, transparent);
}

.online-status-bottom .is-offline {
  background: var(--el-color-danger);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--el-color-danger) 12%, transparent);
}
</style>
