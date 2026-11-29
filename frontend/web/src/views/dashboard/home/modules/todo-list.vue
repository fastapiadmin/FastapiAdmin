<template>
  <div class="fa-card p-5 h-[552px] overflow-hidden">
    <div class="fa-card-header">
      <div class="title">
        <h4 class="flex items-center gap-2">
          <span
            class="inline-flex size-6 shrink-0 items-center justify-center rounded-md bg-theme/10 text-theme"
          >
            <FaSvgIcon icon="ri:file-list-3-line" />
          </span>
          最近工单
        </h4>
        <p>
          共
          <span class="text-danger">{{ state.tickets.length }}</span>
          条
        </p>
      </div>
      <ElButton link type="primary" @click="goTickets">全部工单</ElButton>
    </div>

    <div class="h-[434px]">
      <ElScrollbar class="h-full" view-style="padding-right: 16px">
        <FaEmptyState
          v-if="!tickets.length"
          icon="ri:file-list-3-line"
          title="暂无工单"
          description="新建工单后会出现在这里"
          compact
        />
        <button
          v-for="item in tickets"
          :key="item.id"
          type="button"
          class="home-ticket-row"
          @click="goTickets"
        >
          <span class="home-ticket-row__copy">
            <strong>{{ item.title }}</strong>
            <small
              >{{ item.ticket_type || "工单" }} · {{ formatDateTime(item.created_time) }}</small
            >
          </span>
          <FaStatusTag
            :type="ticketTone(item.status)"
            size="small"
            effect="plain"
            :label="ticketLabel(item.status)"
          />
        </button>
      </ElScrollbar>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import { formatDateTime } from "@utils";
import { useHomeData } from "../composables/useHomeData";

defineOptions({ name: "HomeTodoList" });

const router = useRouter();
const { state } = useHomeData();
const tickets = computed(() => state.tickets.slice(0, 8));

function ticketTone(status?: number) {
  if (status === 0) return "warning";
  if (status === 1) return "primary";
  return "success";
}

function ticketLabel(status?: number) {
  return (
    ({ 0: "待处理", 1: "处理中", 2: "已完成" } as Record<number, string>)[Number(status)] ?? "未知"
  );
}

function goTickets() {
  void router.push("/system/ticket");
}
</script>

<style scoped lang="scss">
.home-ticket-row {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding: 12px 0;
  color: inherit;
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: 0;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.home-ticket-row:last-child {
  border-bottom: 0;
}

.home-ticket-row:hover strong {
  color: var(--el-color-primary);
}

.home-ticket-row__copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  gap: 3px;
}

.home-ticket-row__copy strong,
.home-ticket-row__copy small {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.home-ticket-row__copy strong {
  font-size: 12px;
  font-weight: 500;
  color: var(--el-text-color-primary);
}

.home-ticket-row__copy small {
  font-size: 10px;
  color: var(--el-text-color-placeholder);
}
</style>
