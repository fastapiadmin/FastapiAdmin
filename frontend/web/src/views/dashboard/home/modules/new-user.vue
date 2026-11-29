<template>
  <div class="fa-card flex flex-col p-5 h-138 overflow-hidden">
    <div class="fa-card-header">
      <div class="title">
        <h4>最近用户</h4>
        <p>
          共
          <span class="text-success">{{ state.users.length }}</span>
          位
        </p>
      </div>
      <ElButton link type="primary" @click="goUsers">全部用户</ElButton>
    </div>

    <FaTable
      class="new-user-table w-full"
      height="432px"
      :data="users"
      size="large"
      :border="false"
      :stripe="false"
      :header-cell-style="{ background: 'transparent' }"
    >
      <template #empty>
        <FaEmptyState icon="ri:user-3-line" title="暂无新用户" compact />
      </template>
      <ElTableColumn type="index" label="序号" width="64" />
      <ElTableColumn label="用户" min-width="150">
        <template #default="{ row }">
          <div class="flex min-w-0 items-center">
            <ElAvatar :size="32" :src="row.avatar || undefined" class="shrink-0">
              <FaSvgIcon icon="ri:user-3-line" />
            </ElAvatar>
            <div class="ml-2 flex min-w-0 flex-col">
              <div class="truncate font-medium">{{ row.name || row.username || "—" }}</div>
              <div class="truncate text-xs text-slate-500">{{ row.username || "—" }}</div>
            </div>
          </div>
        </template>
      </ElTableColumn>
      <ElTableColumn label="部门" min-width="140">
        <template #default="{ row }">
          <span class="truncate">{{ row.dept_name || "—" }}</span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="角色" min-width="120">
        <template #default="{ row }">
          <span class="truncate">{{ (row.role_names ?? []).join("、") || "—" }}</span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="状态" width="76">
        <template #default="{ row }">
          <FaStatusTag
            :type="row.status === 0 ? 'success' : 'danger'"
            size="small"
            effect="plain"
            :label="row.status === 0 ? '启用' : '停用'"
          />
        </template>
      </ElTableColumn>
      <ElTableColumn label="创建时间" width="170">
        <template #default="{ row }">
          <span class="text-xs text-slate-500">{{ formatDateTime(row.created_time) }}</span>
        </template>
      </ElTableColumn>
    </FaTable>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import { formatDateTime } from "@utils";
import { useHomeData } from "../composables/useHomeData";

defineOptions({ name: "HomeNewUsers" });

const router = useRouter();
const { state } = useHomeData();
const users = computed(() => state.users.slice(0, 6));

function goUsers() {
  void router.push("/system/user");
}
</script>

<style scoped>
.new-user-table {
  width: 100%;
}
</style>
