<!-- 在线用户：在线会话卡片 + 详情抽屉 -->
<template>
  <div class="fa-full-height">
    <FaSearchBar
      v-show="showSearchBar"
      ref="searchBarRef"
      v-model="searchForm"
      :items="onlineSearchItems"
      :rules="searchBarRules"
      :is-expand="false"
      :show-expand="true"
      :show-reset="true"
      :show-search="true"
      :disabled-search="false"
      :default-expanded="false"
      @search="handleSearchBarSearch"
      @reset="onResetSearch"
    />

    <ElCard class="fa-table-card" :style="{ 'margin-top': showSearchBar ? '12px' : '0' }">
      <FaTableHeader
        v-model:columns="columnChecks"
        v-model:showSearchBar="showSearchBar"
        :loading="loading"
        layout="search,refresh"
        @refresh="refreshData"
      >
        <template #left>
          <ElButton
            v-hasPerm="['module_monitor:online:delete']"
            type="danger"
            plain
            :loading="clearAllLoading"
            @click="handleClearAll"
          >
            强退所有
          </ElButton>
        </template>
      </FaTableHeader>

      <div class="online-overview">
        <div class="online-overview__item">
          <span class="online-overview__icon is-primary"><FaSvgIcon icon="ri:user-3-line" /></span>
          <div>
            <span>在线会话</span>
            <strong>{{ pagination.total }}</strong>
          </div>
        </div>
        <div class="online-overview__item">
          <span class="online-overview__icon is-success"><FaSvgIcon icon="ri:team-line" /></span>
          <div>
            <span>本页用户</span>
            <strong>{{ pageUserCount }}</strong>
          </div>
        </div>
        <div class="online-overview__item">
          <span class="online-overview__icon is-warning"
            ><FaSvgIcon icon="ri:shield-user-line"
          /></span>
          <div>
            <span>本页超管</span>
            <strong>{{ pageAdminCount }}</strong>
          </div>
        </div>
      </div>

      <ElAlert
        v-if="error"
        type="error"
        show-icon
        :closable="false"
        :title="error.message"
        class="mb-3"
      >
        <ElButton link type="primary" @click="getData()">重试</ElButton>
      </ElAlert>

      <FaCardGrid
        :items="data"
        :loading="loading"
        :pagination="{
          current: pagination.current,
          size: pagination.size,
          total: pagination.total,
        }"
        :xl="6"
        :lg="8"
        :md="12"
        :sm="24"
        :xs="24"
        card-class="online-session"
        empty-text="暂无在线用户"
        @pagination:size-change="handleSizeChange"
        @pagination:current-change="handleCurrentChange"
        @item-click="openDetail"
      >
        <template #empty>
          <FaEmptyState
            icon="ri:user-3-line"
            title="当前没有在线用户"
            description="用户登录后会以会话卡片出现在这里"
          />
        </template>

        <template #header="{ item }">
          <div class="online-card__head">
            <span class="online-avatar" :style="avatarStyle(item)">
              {{ userInitial(item) }}
            </span>
            <div class="online-card__identity">
              <strong>{{ item.name || item.user_name || "未知用户" }}</strong>
              <span>{{ item.user_name || "—" }}</span>
            </div>
            <FaStatusTag
              v-if="item.is_superuser"
              type="danger"
              size="small"
              effect="plain"
              label="超管"
            />
            <FaStatusTag v-else type="success" size="small" effect="plain" label="在线" />
          </div>
        </template>

        <template #default="{ item }">
          <div class="online-device">
            <span class="online-device__icon"><FaSvgIcon :icon="browserIcon(item.browser)" /></span>
            <div class="online-device__copy">
              <strong>{{ item.browser || "未知浏览器" }}</strong>
              <span>{{ item.os || "未知系统" }} · {{ item.login_type || "Web" }}</span>
            </div>
          </div>

          <div class="online-meta">
            <span><FaSvgIcon icon="ri:map-pin-line" />{{ item.login_location || "未知位置" }}</span>
            <span class="online-meta__ip">
              <FaSvgIcon icon="ri:global-line" />{{ item.ipaddr || "—" }}
              <span v-if="item.ipaddr" @click.stop>
                <FaCopyButton :text="item.ipaddr" />
              </span>
            </span>
          </div>
        </template>

        <template #footer="{ item }">
          <div class="online-foot">
            <span><FaSvgIcon icon="ri:time-line" />{{ formatDateTime(item.login_time) }}</span>
            <div class="online-actions">
              <ElButton link type="primary" size="small" @click.stop="openDetail(item)">
                详情
              </ElButton>
              <ElButton link type="danger" size="small" @click.stop="kickSession(item)">
                强退
              </ElButton>
            </div>
          </div>
        </template>
      </FaCardGrid>
    </ElCard>

    <FaDrawer v-model="detailVisible" title="在线会话详情" size="420px">
      <div v-if="detailSession" class="online-detail">
        <div class="online-detail__user">
          <span class="online-avatar" :style="avatarStyle(detailSession)">
            {{ userInitial(detailSession) }}
          </span>
          <div>
            <strong>{{ detailSession.name || detailSession.user_name }}</strong>
            <span>{{ detailSession.user_name || "—" }}</span>
          </div>
          <FaStatusTag
            :type="detailSession.is_superuser ? 'danger' : 'success'"
            size="small"
            effect="plain"
            :label="detailSession.is_superuser ? '超级管理员' : '在线用户'"
          />
        </div>

        <FaDescriptions :column="1" :data="detailData" :items="detailItems" />

        <div class="online-detail__session">
          <span>会话编号</span>
          <code>{{ detailSession.session_id }}</code>
          <FaCopyButton :text="detailSession.session_id" />
        </div>

        <div class="online-detail__actions">
          <ElButton type="danger" plain @click="kickSession(detailSession)">强退此会话</ElButton>
        </div>
      </div>
    </FaDrawer>
  </div>
</template>

<script setup lang="ts">
defineOptions({
  name: "MonitorOnline",
  inheritAttrs: false,
});

import OnlineAPI, { type OnlineUserTable } from "@/api/module_monitor/online";
import { formatDateTime } from "@utils";
import { confirmDelete } from "@/hooks/core/useConfirm";
import type FaSearchBar from "@/components/forms/fa-search-bar/index.vue";
import type { DescriptionsItem } from "@/components/display/fa-descriptions/index.vue";
import type { SearchFormItem } from "@/components/forms/fa-search-bar/index.vue";
import FaCopyButton from "@/components/actions/fa-copy-button/index.vue";

type OnlineSearchForm = {
  ipaddr?: string;
  name?: string;
  login_location?: string;
};

const BROWSER_ICONS: Record<string, string> = {
  chrome: "ri:chrome-line",
  edge: "ri:edge-line",
  firefox: "ri:firefox-line",
  safari: "ri:safari-line",
  wechat: "ri:wechat-line",
  微信: "ri:wechat-line",
};

const searchForm = ref<OnlineSearchForm>({
  ipaddr: undefined,
  name: undefined,
  login_location: undefined,
});

const showSearchBar = ref(true);
const searchBarRef = ref<InstanceType<typeof FaSearchBar> | null>(null);
const searchBarRules: Record<string, unknown> = {};

const onlineSearchItems = computed<SearchFormItem[]>(() => [
  {
    label: "IP地址",
    key: "ipaddr",
    type: "input",
    placeholder: "请输入IP地址",
    clearable: true,
    span: 6,
  },
  {
    label: "用户名",
    key: "name",
    type: "input",
    placeholder: "请输入用户名",
    clearable: true,
    span: 6,
  },
  {
    label: "登录位置",
    key: "login_location",
    type: "input",
    placeholder: "请输入登录位置",
    clearable: true,
    span: 6,
  },
]);

const clearAllLoading = ref(false);
const detailVisible = ref(false);
const detailSession = ref<OnlineUserTable | null>(null);

const detailData = computed<Record<string, unknown> | null>(() =>
  detailSession.value
    ? {
        ...detailSession.value,
        login_time: formatDateTime(detailSession.value.login_time),
      }
    : null
);

const detailItems: DescriptionsItem[] = [
  { label: "用户名", prop: "name" },
  { label: "账号", prop: "user_name" },
  {
    label: "身份",
    prop: "is_superuser",
    tag: {
      map: {
        true: { type: "danger", text: "超级管理员" },
        false: { type: "info", text: "普通用户" },
      },
    },
  },
  { label: "IP地址", prop: "ipaddr" },
  { label: "登录位置", prop: "login_location" },
  { label: "浏览器", prop: "browser" },
  { label: "操作系统", prop: "os" },
  { label: "登录方式", prop: "login_type" },
  { label: "登录时间", prop: "login_time" },
];

const {
  columnChecks,
  data,
  error,
  loading,
  pagination,
  getData,
  replaceSearchParams,
  resetSearchParams,
  handleSizeChange,
  handleCurrentChange,
  refreshData,
} = useTable({
  core: {
    apiFn: OnlineAPI.listOnline,
    apiParams: {
      page_no: 1,
      page_size: 12,
    },
    columnsFactory: () => [],
  },
});

const pageUserCount = computed(() => new Set(data.value.map((item) => item.user_id)).size);
const pageAdminCount = computed(() => data.value.filter((item) => item.is_superuser).length);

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

function browserIcon(browser?: string) {
  const key = (browser || "").toLowerCase();
  return BROWSER_ICONS[key] || "ri:global-line";
}

function openDetail(row: OnlineUserTable) {
  detailSession.value = row;
  detailVisible.value = true;
}

async function kickSession(row: OnlineUserTable) {
  try {
    await confirmDelete(`确认强制退出「${row.name || row.user_name || row.session_id}」的会话？`);
    await OnlineAPI.deleteOnline(row.session_id);
    detailVisible.value = false;
    await refreshData();
  } catch {
    // 用户取消或操作失败
  }
}

async function handleSearchBarSearch(params: OnlineSearchForm) {
  await searchBarRef.value?.validate?.();
  replaceSearchParams({
    ipaddr: params.ipaddr,
    name: params.name,
    login_location: params.login_location,
  });
  getData();
}

async function onResetSearch() {
  searchForm.value = {
    ipaddr: undefined,
    name: undefined,
    login_location: undefined,
  };
  await resetSearchParams();
}

async function handleClearAll() {
  try {
    await confirmDelete("确认强制退出所有用户?");
    clearAllLoading.value = true;
    await OnlineAPI.clearOnline();
    await refreshData();
  } catch {
    // 用户取消
  } finally {
    clearAllLoading.value = false;
  }
}
</script>

<style scoped lang="scss">
.online-overview {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 14px;
}

.online-overview__item {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 12px 14px;
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 10px;
}

.online-overview__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 34px;
  height: 34px;
  font-size: 17px;
  background: var(--el-color-primary-light-9);
  border-radius: 9px;
  color: var(--el-color-primary);
}

.online-overview__icon.is-success {
  color: var(--el-color-success);
  background: var(--el-color-success-light-9);
}

.online-overview__icon.is-warning {
  color: var(--el-color-warning);
  background: var(--el-color-warning-light-9);
}

.online-overview__item > div {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.online-overview__item span {
  font-size: 10.5px;
  color: var(--el-text-color-secondary);
}

.online-overview__item strong {
  font-size: 18px;
  font-weight: 650;
  line-height: 1.2;
  color: var(--el-text-color-primary);
}

.online-card__head {
  display: flex;
  gap: 9px;
  align-items: center;
  min-width: 0;
}

.online-avatar {
  display: grid;
  flex: none;
  place-items: center;
  width: 38px;
  height: 38px;
  font-size: 15px;
  font-weight: 700;
  color: #fff;
  border-radius: 50%;
}

.online-card__identity {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  gap: 1px;
}

.online-card__identity strong,
.online-card__identity span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.online-card__identity strong {
  font-size: 13px;
  color: var(--el-text-color-primary);
}

.online-card__identity span {
  font-size: 10.5px;
  color: var(--el-text-color-secondary);
}

.online-device {
  display: flex;
  gap: 9px;
  align-items: center;
  padding: 9px 10px;
  background: var(--el-fill-color-lighter);
  border-radius: 9px;
}

.online-device__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 28px;
  height: 28px;
  font-size: 15px;
  color: var(--el-color-primary);
}

.online-device__copy {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 1px;
}

.online-device__copy strong {
  overflow: hidden;
  font-size: 11.5px;
  color: var(--el-text-color-primary);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.online-device__copy span {
  overflow: hidden;
  font-size: 10px;
  color: var(--el-text-color-secondary);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.online-meta {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-top: 8px;
  font-size: 10.5px;
  color: var(--el-text-color-secondary);
}

.online-meta > span {
  display: flex;
  gap: 4px;
  align-items: center;
  min-width: 0;
  overflow: hidden;
}

.online-meta__ip {
  overflow: visible !important;
}

.online-meta__ip > svg {
  flex: none;
}

.online-foot {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  font-size: 10px;
  color: var(--el-text-color-placeholder);
}

.online-foot > span {
  display: inline-flex;
  gap: 4px;
  align-items: center;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.online-actions {
  display: flex;
  flex: none;
  gap: 2px;
}

.online-session {
  cursor: pointer;
}

.online-session:hover {
  border-color: var(--el-color-primary-light-5);
}

.online-detail {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.online-detail__user {
  display: flex;
  gap: 10px;
  align-items: center;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.online-detail__user > div {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  gap: 2px;
}

.online-detail__user strong {
  font-size: 14px;
  color: var(--el-text-color-primary);
}

.online-detail__user span {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.online-detail__session {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  padding: 10px 12px;
  font-size: 11px;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color-lighter);
  border-radius: 8px;
}

.online-detail__session code {
  flex: 1;
  min-width: 0;
  overflow-wrap: anywhere;
  font-family: var(--fa-font-mono);
  font-size: 10.5px;
  color: var(--el-text-color-primary);
}

.online-detail__actions {
  display: flex;
  justify-content: flex-end;
}

@media (width <= 768px) {
  .online-overview {
    grid-template-columns: 1fr;
  }
}
</style>
