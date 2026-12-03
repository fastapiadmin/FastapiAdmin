<template>
  <div class="fa-full-height online-page">
    <div class="online-stats">
      <div v-for="card in statCards" :key="card.label" class="online-stat-card">
        <span class="online-stat-icon" :class="card.tone">
          <FaSvgIcon :icon="card.icon" />
        </span>
        <span class="online-stat-main">
          <small>{{ card.label }}</small>
          <strong>{{ card.value }}</strong>
        </span>
      </div>
    </div>

    <div class="online-stage">
      <div class="online-stage__map">
        <OnlineWorldMap
          :selected-session-id="selectedSessionId"
          :refresh-key="refreshKey"
          @select-user="selectSession"
          @kicked="handleKicked"
        />
      </div>

      <aside class="online-stage__side">
        <ElTabs v-model="sideTab" class="online-side-tabs">
          <ElTabPane label="在线用户" name="online">
            <div class="online-side-pane">
              <div class="online-side-search">
                <ElInput v-model="searchIp" placeholder="IP 地址" clearable />
                <ElInput v-model="searchLocation" placeholder="登录位置" clearable />
              </div>

              <div class="online-side-title">
                <span>在线用户 <small>会话与登录信息</small></span>
                <ElButton
                  v-hasPerm="['module_monitor:online:delete']"
                  link
                  type="danger"
                  size="small"
                  :loading="clearing"
                  @click="handleClearAll"
                >
                  强退所有
                </ElButton>
              </div>

              <OnlineUserList
                :search-ip="searchIp"
                :search-location="searchLocation"
                :selected-session-id="selectedSessionId"
                :refresh-key="refreshKey"
                @select-user="selectSession"
                @kicked="handleKicked"
              />
            </div>
          </ElTabPane>
          <ElTabPane label="最近登录" name="login">
            <div class="online-side-pane">
              <OnlineLoginList />
            </div>
          </ElTabPane>
        </ElTabs>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: "MonitorOnline", inheritAttrs: false });

import OnlineAPI from "@/api/module_monitor/online";
import { confirmDelete } from "@/hooks/core/useConfirm";
import OnlineWorldMap from "./components/OnlineWorldMap.vue";
import OnlineUserList from "./components/OnlineUserList.vue";
import OnlineLoginList from "./components/OnlineLoginList.vue";
import type { OnlineOverview } from "@/api/module_monitor/online";

const clearing = ref(false);
const searchIp = ref("");
const searchLocation = ref("");
const selectedSessionId = ref<string | null>(null);
const refreshKey = ref(0);
const sideTab = ref("online");
const overview = ref<OnlineOverview>({
  online_sessions: 0,
  online_users: 0,
  today_login_count: 0,
  today_unique_users: 0,
  today_failed_count: 0,
  week_new_users: 0,
});

const statCards = computed(() => [
  {
    label: "当前在线会话",
    value: overview.value.online_sessions,
    icon: "ri:user-voice-line",
    tone: "primary",
  },
  { label: "在线用户", value: overview.value.online_users, icon: "ri:team-line", tone: "success" },
  {
    label: "今日登录",
    value: overview.value.today_login_count,
    icon: "ri:login-box-line",
    tone: "primary",
  },
  {
    label: "今日独立用户",
    value: overview.value.today_unique_users,
    icon: "ri:user-star-line",
    tone: "success",
  },
  {
    label: "今日失败登录",
    value: overview.value.today_failed_count,
    icon: "ri:error-warning-line",
    tone: "danger",
  },
]);

async function loadOverview() {
  try {
    const res = await OnlineAPI.overview();
    overview.value = res.data.data;
  } catch {
    // 统计失败不阻断在线列表
  }
}

function selectSession(sessionId: string) {
  selectedSessionId.value = selectedSessionId.value === sessionId ? null : sessionId;
}

function handleKicked(sessionId: string) {
  if (selectedSessionId.value === sessionId) selectedSessionId.value = null;
  refreshKey.value += 1;
}

watch(refreshKey, () => void loadOverview());
onMounted(() => void loadOverview());

async function handleClearAll() {
  try {
    await confirmDelete("确认强制退出所有用户?");
    clearing.value = true;
    await OnlineAPI.clearOnline();
    selectedSessionId.value = null;
    refreshKey.value += 1;
  } finally {
    clearing.value = false;
  }
}
</script>

<style scoped lang="scss">
.online-page {
  display: flex;
  flex-direction: column;
  gap: 12px;
  height: 100%;
  min-height: 0;
}
.online-stats {
  display: grid;
  flex: none;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 10px;
}
.online-stat-card {
  display: flex;
  gap: 10px;
  align-items: center;
  min-width: 0;
  padding: 10px 12px;
  background: var(--default-box-color);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 10px;
}
.online-stat-icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 30px;
  height: 30px;
  font-size: 15px;
  border-radius: 8px;
}
.online-stat-icon.primary {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}
.online-stat-icon.success {
  color: var(--el-color-success);
  background: var(--el-color-success-light-9);
}
.online-stat-icon.danger {
  color: var(--el-color-danger);
  background: var(--el-color-danger-light-9);
}
.online-stat-main {
  display: flex;
  min-width: 0;
  flex-direction: column;
}
.online-stat-main small {
  overflow: hidden;
  font-size: 11px;
  color: var(--fa-text-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.online-stat-main strong {
  font-size: 20px;
  font-weight: 650;
  line-height: 1.2;
  color: var(--fa-text-1);
  font-variant-numeric: tabular-nums;
}
.online-stage {
  position: relative;
  display: flex;
  flex: 1;
  min-height: 0;
}
.online-stage__map {
  width: 100%;
  height: 100%;
}
.online-stage__map :deep(.online-map-card) {
  height: 100%;
  margin-bottom: 0;
}

/* 地图在悬浮面板左侧的可见区域内居中，避免视觉上偏右 */
.online-stage__map :deep(.online-map-main) {
  padding-right: 360px;
}
.online-side-tabs {
  flex: 1;
  min-height: 0;
}
.online-side-tabs :deep(.el-tabs__content) {
  flex: 1;
  min-height: 0;
}
.online-side-tabs :deep(.el-tab-pane) {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}
.online-side-pane {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
  gap: 10px;
}
.online-side-tabs {
  display: flex;
  flex-direction: column;
}
.online-side-tabs :deep(.el-tabs__content) {
  display: flex;
  flex-direction: column;
}
.online-stage__side {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  z-index: 20;
  display: flex;
  flex-direction: column;
  width: 360px;
  min-height: 0;
  padding: 14px;
  overflow: hidden;
  background: var(--default-box-color);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 0 var(--fa-radius-md, 12px) var(--fa-radius-md, 12px) 0;
  box-shadow: -18px 0 42px rgba(15, 35, 60, 0.12);
  backdrop-filter: blur(18px);
}
.online-side-search {
  display: grid;
  gap: 8px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--fa-border-subtle);
}
.online-side-title {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  padding: 10px 2px 8px;
}
.online-side-title span {
  display: inline-flex;
  gap: 6px;
  align-items: baseline;
  font-size: 12px;
  font-weight: 650;
  color: var(--fa-text-1);
}
.online-side-title small {
  font-size: 9px;
  color: var(--fa-text-3);
}
@media (width <= 900px) {
  .online-page {
    height: auto;
  }
  .online-stage {
    height: auto;
  }
  .online-stage__map {
    height: 440px;
  }
  .online-stage__map :deep(.online-map-main) {
    padding-right: 0;
  }
  .online-stage__side {
    position: relative;
    inset: auto;
    width: 100%;
    height: 500px;
    margin-top: 10px;
  }
}
</style>
