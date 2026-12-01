<template>
  <div class="access-list-editor">
    <div class="access-list-editor__toolbar">
      <span class="access-list-editor__hint">支持 IPv4/IPv6 与 CIDR，启用项才参与匹配。</span>
      <ElButton size="small" type="primary" plain @click="addEntry">
        <ElIcon><FaSvgIcon icon="ri:add-line" /></ElIcon>
        添加记录
      </ElButton>
    </div>

    <ElTable :data="entries" row-key="key" size="small" class="access-list-editor__table">
      <ElTableColumn label="IP / CIDR" min-width="180">
        <template #default="{ row }">
          <ElInput v-model="row.value" placeholder="例如 10.0.0.0/8" @input="emitChange" />
        </template>
      </ElTableColumn>
      <ElTableColumn label="类型" width="100">
        <template #default="{ row }">
          <ElSelect v-model="row.type" class="w-full!" @change="emitChange">
            <ElOption label="IP" value="ip" />
            <ElOption label="CIDR" value="cidr" />
          </ElSelect>
        </template>
      </ElTableColumn>
      <ElTableColumn label="备注（谁 / 用途）" min-width="180">
        <template #default="{ row }">
          <ElInput
            v-model="row.remark"
            maxlength="200"
            placeholder="例如：张三-办公网"
            @input="emitChange"
          />
        </template>
      </ElTableColumn>
      <ElTableColumn label="启用" width="80" align="center">
        <template #default="{ row }">
          <ElSwitch v-model="row.enabled" @change="emitChange" />
        </template>
      </ElTableColumn>
      <ElTableColumn label="操作" width="70" align="center">
        <template #default="{ $index }">
          <ElButton link type="danger" @click="removeEntry($index)">删除</ElButton>
        </template>
      </ElTableColumn>
      <template #empty>
        <FaEmptyState
          icon="ri:shield-keyhole-line"
          title="暂无访问控制记录"
          description="添加 IP 或 CIDR 后立即生效"
        />
      </template>
    </ElTable>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from "vue";

interface AccessListEntry {
  key: string;
  value: string;
  type: "ip" | "cidr";
  remark: string;
  enabled: boolean;
}

const props = defineProps<{ modelValue: string }>();
const emit = defineEmits<{ "update:modelValue": [value: string] }>();

const entries = ref<AccessListEntry[]>([]);

function makeKey() {
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function parseEntries(raw: string): AccessListEntry[] {
  try {
    const parsed = JSON.parse(raw || "[]");
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((item) => item && typeof item === "object" && typeof item.value === "string")
      .map((item) => ({
        key: makeKey(),
        value: item.value,
        type: item.type === "cidr" ? "cidr" : "ip",
        remark: typeof item.remark === "string" ? item.remark : "",
        enabled: item.enabled !== false,
      }));
  } catch {
    return [];
  }
}

function emitChange() {
  emit(
    "update:modelValue",
    JSON.stringify(
      entries.value.map(({ value, type, remark, enabled }) => ({ value, type, remark, enabled }))
    )
  );
}

function addEntry() {
  entries.value.push({ key: makeKey(), value: "", type: "ip", remark: "", enabled: true });
  emitChange();
}

function removeEntry(index: number) {
  entries.value.splice(index, 1);
  emitChange();
}

watch(
  () => props.modelValue,
  (value) => {
    entries.value = parseEntries(value);
  },
  { immediate: true }
);
</script>

<style scoped>
.access-list-editor__toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}

.access-list-editor__hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.access-list-editor__table {
  width: 100%;
}
</style>
