<template>
  <div class="ai-pending">
    <ElBadge :value="pending.length" :hidden="!pending.length" :max="9">
      <ElButton text :icon="List" @click="openDrawer"> AI 操作 </ElButton>
    </ElBadge>

    <FaDrawer v-model="drawerVisible" title="待确认的 AI 操作" size="min(520px, 94vw)">
      <div v-if="loading" class="ai-pending__state">加载中…</div>
      <div v-else-if="loadError" class="ai-pending__state">
        <ElAlert title="待确认操作加载失败" type="error" :closable="false" show-icon />
        <ElButton text type="primary" @click="loadPending">重试</ElButton>
      </div>
      <FaEmptyState
        v-else-if="!pending.length"
        icon="ri:robot-2-line"
        title="暂无待确认操作"
        description="AI 发起写操作后会显示在这里"
        compact
      />
      <div v-else class="ai-pending__list">
        <div v-for="item in pending" :key="item.confirmation_id" class="ai-pending__item">
          <div class="ai-pending__content">
            <strong>{{ item.summary || item.tool_name }}</strong>
            <span>{{ item.tool_name }}</span>
          </div>
          <ElButton
            type="primary"
            size="small"
            :loading="confirmingId === item.confirmation_id"
            @click="confirm(item)"
          >
            确认执行
          </ElButton>
        </div>
      </div>
      <template #footer>
        <div class="ai-pending__footer">
          <ElText type="info" size="small">确认后立即执行，操作不可撤销</ElText>
          <ElButton :loading="loading" @click="loadPending">刷新</ElButton>
        </div>
      </template>
    </FaDrawer>
  </div>
</template>

<script setup lang="ts">
import { List } from "@element-plus/icons-vue";
import { ElMessage } from "element-plus";
import AiChatAPI, { type AiToolPending } from "@/api/module_task/ai/chat";
import FaDrawer from "@/components/modal/fa-drawer/index.vue";

defineOptions({ name: "FaAiPendingActions" });

const pending = ref<AiToolPending[]>([]);
const loading = ref(false);
const loadError = ref(false);
const drawerVisible = ref(false);
const confirmingId = ref("");
let timer: ReturnType<typeof setInterval> | undefined;

async function loadPending() {
  if (loading.value) return;
  loading.value = true;
  loadError.value = false;
  try {
    const res = await AiChatAPI.getPendingTools();
    pending.value = res.data.data || [];
  } catch {
    pending.value = [];
    loadError.value = true;
  } finally {
    loading.value = false;
  }
}

function openDrawer() {
  drawerVisible.value = true;
  void loadPending();
}

async function confirm(item: AiToolPending) {
  confirmingId.value = item.confirmation_id;
  try {
    await AiChatAPI.confirmTool(item.confirmation_id);
    ElMessage.success("操作已执行");
    await loadPending();
  } catch {
    // 请求层已提示错误；刷新列表避免展示过期令牌
    await loadPending();
  } finally {
    confirmingId.value = "";
  }
}

onMounted(() => {
  void loadPending();
  timer = setInterval(loadPending, 30000);
});

onUnmounted(() => {
  if (timer) clearInterval(timer);
});
</script>

<style lang="scss" scoped>
.ai-pending {
  display: inline-flex;
  align-items: center;
}

.ai-pending__state {
  display: flex;
  flex-direction: column;
  gap: 10px;
  align-items: center;
  justify-content: center;
  min-height: 180px;
}

.ai-pending__list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ai-pending__item {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  padding: 12px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}

.ai-pending__content {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.ai-pending__content strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 13px;
  color: var(--el-text-color-primary);
  white-space: nowrap;
}

.ai-pending__content span {
  font-family: var(--fa-font-mono);
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.ai-pending__footer {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}
</style>
