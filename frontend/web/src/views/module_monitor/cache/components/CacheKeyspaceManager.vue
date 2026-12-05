<template>
  <div class="keyspace-manager">
    <div class="keyspace-toolbar">
      <ElSelect v-model="db" class="w-42.5" @change="onDbChange">
        <ElOption
          v-for="item in databases"
          :key="item.db"
          :label="`db${item.db}（${item.keys} 键）`"
          :value="item.db"
        />
      </ElSelect>
      <ElInput
        v-model="pattern"
        placeholder="键模式，如 fastapiadmin:*"
        class="w-70"
        clearable
        @keyup.enter="scan(true)"
      />
      <ElButton type="primary" :loading="loading" @click="scan(true)">扫描</ElButton>
      <ElButton :disabled="!cursor" @click="scan(false)">加载更多</ElButton>
      <ElButton type="danger" plain :disabled="!pattern.trim()" @click="removeByPattern">
        清空匹配键
      </ElButton>
      <span class="keyspace-hint">已加载 {{ keys.length }} 个键 · 敏感值自动脱敏</span>
    </div>

    <div class="keyspace-body">
      <aside class="keyspace-groups">
        <div class="keyspace-groups__title">键分组</div>
        <button
          type="button"
          class="keyspace-group"
          :class="{ 'is-active': selectedGroup === ALL_GROUP }"
          @click="selectGroup(ALL_GROUP)"
        >
          <span class="keyspace-group__name">全部键</span>
          <em>{{ keys.length }}</em>
        </button>
        <button
          v-for="group in groups"
          :key="group.name"
          type="button"
          class="keyspace-group"
          :class="{ 'is-active': selectedGroup === group.name }"
          :title="group.name"
          @click="selectGroup(group.name)"
        >
          <span class="keyspace-group__name">{{ group.name }}</span>
          <em>{{ group.count }}</em>
        </button>
      </aside>

      <section class="keyspace-main">
        <FaTable
          :loading="loading"
          :data="visibleKeys"
          :columns="columns"
          class="keyspace-table fa-table-nowrap-cells"
          height="100%"
          @row-click="selectKey"
        >
          <template #empty>
            <FaEmptyState icon="ri:inbox-line" title="没有扫描到键" compact />
          </template>
          <template #operation="{ row }">
            <ElTooltip content="删除" placement="top">
              <ElButton link type="danger" aria-label="删除" @click.stop="removeKey(row)">
                <FaSvgIcon icon="ri:delete-bin-4-line" />
              </ElButton>
            </ElTooltip>
          </template>
        </FaTable>
      </section>

      <aside class="keyspace-value-panel">
        <template v-if="value">
          <div class="keyspace-value-head">
            <strong :title="value.key">{{ value.key }}</strong>
            <ElButton link type="danger" @click="removeSelected">删除</ElButton>
          </div>
          <div class="keyspace-value-meta">
            <FaStatusTag :label="valueFormat" type="info" size="small" />
            <span v-if="valueFormat !== value.type" class="keyspace-type-hint">
              Redis {{ value.type }}
            </span>
            <span>TTL {{ formatTtl(value.ttl) }}</span>
            <span>{{ value.size == null ? "-" : `${value.size} B` }}</span>
            <span>{{ valueSummary }}</span>
            <ElButton link size="small" @click="copyValue">复制</ElButton>
          </div>
          <ElAlert
            v-if="value.masked"
            class="mt-3"
            type="warning"
            :closable="false"
            title="该键命中敏感模式，值已脱敏"
          />
          <ElAlert
            v-else-if="value.truncated"
            class="mt-3"
            type="info"
            :closable="false"
            title="值过大，仅展示前一部分"
          />
          <div class="keyspace-value-body">
            <VueJsonPretty
              v-if="jsonValue !== undefined"
              class="fa-json-tree"
              :data="jsonValue as any"
              :show-line="true"
              :show-icon="true"
              :show-length="true"
              :deep="4"
            />
            <pre v-else class="keyspace-value">{{ normalized }}</pre>
          </div>
        </template>
        <FaEmptyState
          v-else
          icon="ri:file-list-3-line"
          title="选择键查看值"
          description="点击中间列表的任意键，右侧展示类型、TTL 和值"
          compact
        />
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { ElMessage } from "element-plus";
import VueJsonPretty from "vue-json-pretty";
import "vue-json-pretty/lib/styles.css";
import { confirmDelete } from "@/hooks/core/useConfirm";
import CacheAPI from "@/api/module_monitor/cache";
import type { RedisDatabase, RedisKeyMeta, RedisValue } from "@/api/module_monitor/cache";
import type { ColumnOption } from "@/types/component";

defineOptions({ name: "CacheKeyspaceManager" });

const ALL_GROUP = "__all__";
const OTHER_GROUP = "其他";
const databases = ref<RedisDatabase[]>([]);
const db = ref(0);
const pattern = ref("*");
const keys = ref<RedisKeyMeta[]>([]);
const cursor = ref(0);
const loading = ref(false);
const selectedGroup = ref(ALL_GROUP);
const selectedKey = ref("");
const value = ref<RedisValue | null>(null);

function groupOf(key: string): string {
  const index = key.indexOf(":");
  return index > 0 ? key.slice(0, index) : OTHER_GROUP;
}

const groups = computed(() => {
  const counts = new Map<string, number>();
  for (const item of keys.value) {
    const name = groupOf(item.key);
    counts.set(name, (counts.get(name) ?? 0) + 1);
  }
  return [...counts.entries()]
    .map(([name, count]) => ({ name, count }))
    .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
});

const visibleKeys = computed(() =>
  selectedGroup.value === ALL_GROUP
    ? keys.value
    : keys.value.filter((item) => groupOf(item.key) === selectedGroup.value)
);

const columns: ColumnOption[] = [
  { prop: "key", label: "键名", minWidth: 260, showOverflowTooltip: true },
  { prop: "type", label: "类型", width: 90 },
  {
    prop: "ttl",
    label: "TTL",
    width: 100,
    formatter: (row: RedisKeyMeta) => formatTtl(row.ttl),
  },
  { prop: "operation", label: "操作", width: 90, align: "center", useSlot: true },
];

const normalized = computed(() => {
  if (value.value?.value == null) return "—";
  if (typeof value.value.value === "string") return value.value.value;
  try {
    return JSON.stringify(value.value.value, null, 2);
  } catch {
    return String(value.value.value);
  }
});

/** 对象/数组或合法 JSON 字符串使用 JSON 树展示。 */
const jsonValue = computed<unknown>(() => {
  const raw = value.value?.value;
  if (raw == null) return undefined;
  if (typeof raw === "object") return raw;
  if (typeof raw !== "string") return undefined;
  const text = raw.trim();
  if (!text.startsWith("{") && !text.startsWith("[")) return undefined;
  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
});

const valueFormat = computed(() => {
  if (!value.value) return "";
  return jsonValue.value !== undefined ? "JSON" : value.value.type;
});

const valueSummary = computed(() => {
  const parsed = jsonValue.value;
  if (Array.isArray(parsed)) return `${parsed.length} 项`;
  if (parsed && typeof parsed === "object") return `${Object.keys(parsed).length} 个字段`;
  if (typeof value.value?.value === "string") return `${value.value.value.length} 字符`;
  return "";
});

async function copyValue() {
  try {
    await navigator.clipboard.writeText(normalized.value);
    ElMessage.success("已复制");
  } catch {
    ElMessage.error("复制失败，请手动选择内容");
  }
}

function formatTtl(ttl: number): string {
  return ttl === -1 ? "永不过期" : ttl === -2 ? "不存在" : `${ttl}s`;
}

async function loadDatabases() {
  const res = await CacheAPI.getRedisDatabases();
  databases.value = res.data.data ?? [];
  // 默认选中有键最多的逻辑库，通常是应用实际使用的 Redis DB
  const first = databases.value[0];
  if (first) {
    db.value = databases.value.reduce(
      (best, item) => (item.keys > best.keys ? item : best),
      first
    ).db;
  }
}

async function scan(reset: boolean) {
  if (reset) {
    keys.value = [];
    cursor.value = 0;
    selectedKey.value = "";
    value.value = null;
  }
  loading.value = true;
  try {
    const res = await CacheAPI.scanRedisKeys({
      db: db.value,
      pattern: pattern.value.trim() || "*",
      cursor: cursor.value,
      count: 100,
    });
    keys.value = reset ? res.data.data.keys : [...keys.value, ...res.data.data.keys];
    cursor.value = res.data.data.cursor;
    if (
      selectedGroup.value !== ALL_GROUP &&
      !groups.value.some((group) => group.name === selectedGroup.value)
    ) {
      selectedGroup.value = ALL_GROUP;
    }
  } finally {
    loading.value = false;
  }
}

function selectGroup(group: string) {
  selectedGroup.value = group;
}

async function selectKey(row: RedisKeyMeta) {
  selectedKey.value = row.key;
  const res = await CacheAPI.getRedisValue({ db: db.value, key: row.key });
  value.value = res.data.data;
}

async function removeKey(row: RedisKeyMeta) {
  await confirmDelete(`确认删除键「${row.key}」？`);
  await CacheAPI.deleteRedisKey({ db: db.value, key: row.key });
  ElMessage.success("删除成功");
  if (selectedKey.value === row.key) {
    selectedKey.value = "";
    value.value = null;
  }
  await scan(true);
}

async function removeSelected() {
  if (!value.value) return;
  await removeKey({ key: value.value.key, type: value.value.type, ttl: value.value.ttl });
}

async function removeByPattern() {
  await confirmDelete(`确认清理模式「${pattern.value}」匹配的所有键？此操作不可恢复。`);
  const res = await CacheAPI.deleteRedisKeys({ db: db.value, pattern: pattern.value });
  ElMessage.success(`已清理 ${res.data.data ?? 0} 个键`);
  selectedGroup.value = ALL_GROUP;
  await scan(true);
}

async function onDbChange() {
  selectedGroup.value = ALL_GROUP;
  await scan(true);
}

onMounted(async () => {
  await loadDatabases();
  await scan(true);
});
</script>

<style scoped lang="scss">
.keyspace-type-hint {
  font-size: 11px;
  color: var(--fa-text-3);
}

.keyspace-manager {
  display: flex;
  flex-direction: column;
  gap: 12px;
  height: 68vh;
  min-height: 460px;
}

.keyspace-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.keyspace-hint {
  font-size: 12px;
  color: var(--fa-text-3);
}

.keyspace-body {
  display: grid;
  flex: 1;
  grid-template-columns: 190px minmax(0, 1fr) 400px;
  gap: 12px;
  min-height: 0;
}

.keyspace-groups {
  min-height: 0;
  padding: 8px;
  overflow-y: auto;
  background: var(--default-box-color);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 10px;
}

.keyspace-groups__title {
  padding: 4px 6px 8px;
  font-size: 12px;
  color: var(--fa-text-3);
}

.keyspace-group {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding: 8px 9px;
  margin-bottom: 2px;
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: 1px solid transparent;
  border-radius: 7px;
}

.keyspace-group:hover {
  background: var(--fa-surface-2);
}

.keyspace-group.is-active {
  background: color-mix(in srgb, var(--el-color-primary) 8%, var(--fa-surface));
  border-color: color-mix(in srgb, var(--el-color-primary) 30%, transparent);
}

.keyspace-group__name {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  color: var(--fa-text-2);
  white-space: nowrap;
}

.keyspace-group em {
  flex: none;
  font-size: 11px;
  color: var(--fa-text-3);
}

.keyspace-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}

.keyspace-table {
  flex: 1;
  min-height: 0;
}

.keyspace-value-panel {
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: 12px;
  overflow: hidden;
  background: var(--default-box-color);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 10px;
}

.keyspace-value-head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.keyspace-value-head strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 13px;
  color: var(--fa-text-1);
  white-space: nowrap;
}

.keyspace-value-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-top: 8px;
  font-size: 11px;
  color: var(--fa-text-3);
}

.keyspace-value-body {
  flex: 1;
  min-height: 0;
  margin-top: 10px;
  overflow: auto;
  background: transparent;
  border: 1px solid var(--fa-border-subtle);
  border-radius: 8px;
}

.keyspace-value {
  padding: 10px;
  margin: 0;
  overflow: auto;
  font-family: var(--fa-font-mono);
  font-size: 12px;
  color: var(--fa-text-2);
  white-space: pre-wrap;
}
@media (width <= 1100px) {
  .keyspace-body {
    grid-template-columns: 150px minmax(0, 1fr) 320px;
  }
}
</style>
