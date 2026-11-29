<template>
  <div class="fa-card flex flex-col p-5 h-138 overflow-hidden">
    <div class="fa-card-header">
      <div class="title">
        <h4 class="flex items-center gap-2">
          <span
            class="inline-flex size-6 shrink-0 items-center justify-center rounded-md bg-theme/10 text-theme"
          >
            <FaSvgIcon icon="ri:user-3-line" />
          </span>
          最近用户
        </h4>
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
      <ElTableColumn label="用户" min-width="130">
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
      <ElTableColumn label="部门" min-width="90">
        <template #default="{ row }">
          <span class="truncate">{{ row.dept_name || "—" }}</span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="状态" width="78">
        <template #default="{ row }">
          <FaStatusTag
            :type="row.status === 0 ? 'success' : 'info'"
            size="small"
            effect="plain"
            :label="row.status === 0 ? '启用' : '停用'"
          />
        </template>
      </ElTableColumn>
      <ElTableColumn label="创建时间" width="100">
        <template #default="{ row }">
          <span class="text-xs text-slate-500">{{
            formatDateTime(row.created_time).slice(0, 10)
          }}</span>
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
