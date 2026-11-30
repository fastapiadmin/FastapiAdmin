<template>
  <div class="fa-full-height online-page">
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

const clearing = ref(false);
const searchIp = ref("");
const searchLocation = ref("");
const selectedSessionId = ref<string | null>(null);
const refreshKey = ref(0);

function selectSession(sessionId: string) {
  selectedSessionId.value = selectedSessionId.value === sessionId ? null : sessionId;
}

function handleKicked(sessionId: string) {
  if (selectedSessionId.value === sessionId) selectedSessionId.value = null;
  refreshKey.value += 1;
}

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
  height: 100%;
  min-height: 0;
}
.online-stage {
  position: relative;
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
  background: color-mix(in srgb, var(--fa-surface) 88%, transparent);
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
