<template>
  <div class="online-login-list">
    <ElInput
      v-model="username"
      placeholder="搜索用户名"
      clearable
      @keyup.enter="search"
      @clear="search"
    />

    <div class="online-login-scroll">
      <div v-for="item in rows" :key="item.id" class="online-login-item">
        <div class="online-login-head">
          <strong>{{ item.username }}</strong>
          <FaStatusTag
            :type="item.status === 1 ? 'success' : 'danger'"
            :label="item.status === 1 ? '成功' : '失败'"
          />
        </div>
        <div class="online-login-meta">
          <span><FaSvgIcon icon="ri:time-line" />{{ formatDateTime(item.created_time) }}</span>
          <span><FaSvgIcon icon="ri:global-line" />{{ item.login_ip || "—" }}</span>
          <span><FaSvgIcon icon="ri:map-pin-line" />{{ item.login_location || "未知位置" }}</span>
        </div>
        <div v-if="item.msg" class="online-login-msg">{{ item.msg }}</div>
      </div>
      <FaEmptyState v-if="!rows.length && !loading" title="暂无登录记录" compact fill />
    </div>

    <ElPagination
      v-model:current-page="pageNo"
      v-model:page-size="pageSize"
      class="online-login-pagination"
      layout="prev, pager, next"
      :total="total"
      :pager-count="5"
      size="small"
      @current-change="load"
    />
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { formatDateTime } from "@utils";
import OnlineAPI from "@/api/module_monitor/online";
import type { OnlineLoginRecord } from "@/api/module_monitor/online";

defineOptions({ name: "OnlineLoginList" });

const username = ref("");
const rows = ref<OnlineLoginRecord[]>([]);
const pageNo = ref(1);
const pageSize = ref(10);
const total = ref(0);
const loading = ref(false);

async function load() {
  loading.value = true;
  try {
    const res = await OnlineAPI.loginRecords({
      page_no: pageNo.value,
      page_size: pageSize.value,
      username: username.value.trim() || undefined,
    });
    rows.value = res.data.data?.items ?? [];
    total.value = res.data.data?.total ?? 0;
  } finally {
    loading.value = false;
  }
}

function search() {
  pageNo.value = 1;
  void load();
}

onMounted(load);
defineExpose({ refresh: load });
</script>

<style scoped lang="scss">
.online-login-list {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 10px;
  min-height: 0;
}

.online-login-scroll {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
  overflow-y: auto;
}

.online-login-item {
  padding: 10px;
  margin-bottom: 6px;
  background: var(--default-box-color);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 9px;
}

.online-login-head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.online-login-head strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 13px;
  color: var(--fa-text-1);
  white-space: nowrap;
}

.online-login-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 10px;
  margin-top: 6px;
  font-size: 11px;
  color: var(--fa-text-3);
}

.online-login-meta span {
  display: inline-flex;
  gap: 3px;
  align-items: center;
}

.online-login-msg {
  margin-top: 5px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 11px;
  color: var(--fa-text-3);
  white-space: nowrap;
}

.online-login-empty {
  padding: 32px 0;
  font-size: 12px;
  color: var(--fa-text-3);
  text-align: center;
}

.online-login-pagination {
  justify-content: center;
  padding-top: 6px;
  border-top: 1px solid var(--fa-border-subtle);
}
</style>
