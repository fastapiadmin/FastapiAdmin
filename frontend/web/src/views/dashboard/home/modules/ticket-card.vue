<template>
  <div class="fa-card p-5 h-[406px] flex flex-col">
    <div class="flex items-start justify-between gap-3">
      <div>
        <h4 class="flex items-center gap-2 text-sm font-semibold text-g-800">
          <span
            class="inline-flex size-6 shrink-0 items-center justify-center rounded-md bg-theme/10 text-theme"
          >
            <FaSvgIcon icon="ri:file-list-3-line" />
          </span>
          工单中心
        </h4>
        <p class="mt-1 text-xs text-g-500">任何登录用户都可以提交和跟进工单</p>
      </div>
      <ElButton link type="primary" @click="goTickets">全部工单</ElButton>
    </div>

    <div v-if="loading" class="flex flex-1 items-center justify-center text-xs text-g-500">
      加载中…
    </div>
    <div v-else-if="loadError" class="flex flex-1 flex-col items-center justify-center gap-3">
      <ElAlert
        title="工单加载失败"
        description="请检查网络或权限后重试"
        type="error"
        :closable="false"
        show-icon
      />
      <ElButton text type="primary" @click="loadTickets">重新加载</ElButton>
    </div>
    <FaEmptyState
      v-else-if="!tickets.length"
      icon="ri:file-list-3-line"
      title="暂无工单"
      description="遇到问题或有建议，提交一个工单"
      compact
      fill
    />
    <div v-else class="grid grid-cols-2 gap-2 mt-4">
      <button
        v-for="item in tickets"
        :key="item.id"
        type="button"
        class="home-ticket-card min-w-0 p-2.5 text-left rounded-lg border border-line bg-g-50 hover:border-theme/30"
        @click="goTickets"
      >
        <span class="flex items-center justify-between gap-2">
          <strong class="truncate text-xs text-g-800">{{ item.title }}</strong>
          <FaStatusTag
            size="small"
            :type="statusType(item.status)"
            :label="statusLabel(item.status)"
            effect="light"
          />
        </span>
        <small class="block mt-2 truncate text-[11px] text-g-500">
          {{ item.created_by?.name || "未知用户" }} ·
          {{ item.created_time ? formatToDate(item.created_time, "MM-DD HH:mm") : "" }}
        </small>
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import TicketAPI, { type TicketTable } from "@/api/module_system/ticket";
import { formatToDate } from "@utils";

defineOptions({ name: "HomeTicketCard" });

const router = useRouter();
const loading = ref(true);
const loadError = ref(false);
const tickets = ref<TicketTable[]>([]);

const STATUS_LABELS: Record<number, string> = {
  0: "待处理",
  1: "处理中",
  2: "已完成",
  3: "已关闭",
};
const STATUS_TYPES: Record<number, "primary" | "warning" | "success" | "info"> = {
  0: "warning",
  1: "primary",
  2: "success",
  3: "info",
};

function statusLabel(status?: number) {
  return STATUS_LABELS[status ?? 0] || "未知";
}
function statusType(status?: number) {
  return STATUS_TYPES[status ?? 0] || "info";
}
function goTickets() {
  void router.push("/tickets");
}

async function loadTickets() {
  loading.value = true;
  try {
    const res = await TicketAPI.listTicket({ page_no: 1, page_size: 4 });
    tickets.value = res.data.data?.items ?? [];
    loadError.value = false;
  } catch {
    tickets.value = [];
    loadError.value = true;
  } finally {
    loading.value = false;
  }
}

onMounted(loadTickets);
</script>

<style scoped>
.home-ticket-card {
  transition:
    background-color 0.16s ease,
    border-color 0.16s ease;
}

.home-ticket-card:hover {
  background: color-mix(in srgb, var(--el-color-primary) 6%, var(--fa-surface));
}
</style>
