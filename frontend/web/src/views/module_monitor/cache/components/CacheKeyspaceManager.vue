<template>
  <div class="keyspace-manager">
    <div class="keyspace-toolbar">
      <ElSelect v-model="db" style="width: 170px" @change="scan(true)">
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
        style="width: 280px"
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

    <FaTable
      :loading="loading"
      :data="keys"
      :columns="columns"
      class="keyspace-table"
      height="100%"
      @row-click="openValue"
    >
      <template #empty>
        <FaEmptyState icon="ri:inbox-line" title="没有扫描到键" compact />
      </template>
      <template #operation="{ row }">
        <ElButton link type="primary" @click.stop="openValue(row)">查看</ElButton>
        <ElButton link type="danger" @click.stop="removeKey(row)">删除</ElButton>
      </template>
    </FaTable>

    <ElDialog v-model="valueVisible" :title="`键详情：${value?.key ?? ''}`" width="760px">
      <FaDescriptions :column="3" border size="small" :data="value" :items="descriptionItems">
        <template #ttl>
          {{
            value?.ttl === -1 ? "永不过期" : value?.ttl === -2 ? "不存在" : `${value?.ttl ?? "-"}s`
          }}
        </template>
        <template #size>{{ value?.size == null ? "-" : `${value.size} B` }}</template>
      </FaDescriptions>
      <ElAlert
        v-if="value?.masked"
        class="mt-3"
        type="warning"
        :closable="false"
        title="该键命中敏感模式，值已脱敏"
      />
      <ElAlert
        v-else-if="value?.truncated"
        class="mt-3"
        type="info"
        :closable="false"
        title="值过大，仅展示前一部分"
      />
      <pre class="keyspace-value">{{ normalized }}</pre>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { ElMessage } from "element-plus";
import { confirmDelete } from "@/hooks/core/useConfirm";
import CacheAPI from "@/api/module_monitor/cache";
import type { RedisDatabase, RedisKeyMeta, RedisValue } from "@/api/module_monitor/cache";
import type { ColumnOption } from "@/types/component";

defineOptions({ name: "CacheKeyspaceManager" });

const databases = ref<RedisDatabase[]>([]);
const db = ref(0);
const pattern = ref("*");
const keys = ref<RedisKeyMeta[]>([]);
const cursor = ref(0);
const loading = ref(false);
const valueVisible = ref(false);
const value = ref<RedisValue | null>(null);

const descriptionItems = [
  { label: "类型", prop: "type" },
  { label: "TTL", prop: "ttl", slot: "ttl" },
  { label: "大小", prop: "size", slot: "size" },
];

const columns: ColumnOption[] = [
  { prop: "key", label: "键名", minWidth: 280, showOverflowTooltip: true },
  { prop: "type", label: "类型", width: 100 },
  {
    prop: "ttl",
    label: "TTL",
    width: 110,
    formatter: (row: RedisKeyMeta) =>
      row.ttl === -1 ? "永不过期" : row.ttl === -2 ? "不存在" : `${row.ttl}s`,
  },
  { prop: "operation", label: "操作", width: 170, align: "center", useSlot: true },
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

async function loadDatabases() {
  const res = await CacheAPI.getRedisDatabases();
  databases.value = res.data.data ?? [];
  if (!databases.value.some((item) => item.db === db.value)) {
    // 默认选中有键的逻辑库，通常是应用实际使用的 Redis DB
    db.value = databases.value.reduce(
      (best, item) => (item.keys > best.keys ? item : best),
      databases.value[0] ?? { db: 0, keys: 0, expires: 0 }
    ).db;
  }
}

async function scan(reset: boolean) {
  if (reset) {
    keys.value = [];
    cursor.value = 0;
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
  } finally {
    loading.value = false;
  }
}

async function openValue(row: RedisKeyMeta) {
  const res = await CacheAPI.getRedisValue({ db: db.value, key: row.key });
  value.value = res.data.data;
  valueVisible.value = true;
}

async function removeKey(row: RedisKeyMeta) {
  await confirmDelete(`确认删除键「${row.key}」？`);
  await CacheAPI.deleteRedisKey({ db: db.value, key: row.key });
  ElMessage.success("删除成功");
  await scan(true);
}

async function removeByPattern() {
  await confirmDelete(`确认清理模式「${pattern.value}」匹配的所有键？此操作不可恢复。`);
  const res = await CacheAPI.deleteRedisKeys({ db: db.value, pattern: pattern.value });
  ElMessage.success(`已清理 ${res.data.data ?? 0} 个键`);
  await scan(true);
}

onMounted(async () => {
  await loadDatabases();
  await scan(true);
});
</script>

<style scoped lang="scss">
.keyspace-manager {
  display: flex;
  flex-direction: column;
  gap: 12px;
  height: 68vh;
  min-height: 420px;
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
.keyspace-table {
  flex: 1;
  min-height: 0;
}
.keyspace-table :deep(.el-table__cell .cell) {
  white-space: nowrap;
}
.keyspace-value {
  max-height: 52vh;
  padding: 12px;
  margin-top: 12px;
  overflow: auto;
  font-family: var(--fa-font-mono);
  font-size: 12px;
  color: var(--fa-text-2);
  white-space: pre-wrap;
  background: var(--default-box-color);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 8px;
}
</style>
