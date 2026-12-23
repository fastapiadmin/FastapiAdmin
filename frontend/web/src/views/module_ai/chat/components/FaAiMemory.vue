<template>
  <div class="memory-entry" :class="{ 'is-embedded': embedded }">
    <ElButton v-if="!embedded" text :icon="Memo" @click="open">记忆</ElButton>

    <FaDrawer v-model="visible" :inline="embedded" title="AI 记忆" size="min(520px, 92vw)">
      <div class="memory-head">
        <span>Agno 会从对话中提取长期偏好和事实，跨会话使用。</span>
        <ElTooltip content="全部清除" placement="top">
          <ElButton
            class="memory-icon-btn"
            text
            type="danger"
            circle
            size="small"
            :icon="Delete"
            :disabled="!items.length"
            aria-label="全部清除"
            @click="clearAll"
          />
        </ElTooltip>
      </div>
      <div v-if="loading" class="memory-state">加载中…</div>
      <FaEmptyState v-else-if="!items.length" icon="ri:brain-line" title="暂无 AI 记忆" compact />
      <div v-else class="memory-list">
        <div v-for="item in items" :key="item.memory_id" class="memory-item">
          <p>{{ item.memory }}</p>
          <div class="memory-meta">
            <span>{{ item.updated_at || item.created_at || "" }}</span>
            <ElTooltip content="删除" placement="top">
              <ElButton
                class="memory-icon-btn"
                text
                type="danger"
                circle
                size="small"
                :icon="Delete"
                aria-label="删除"
                @click="remove(item)"
              />
            </ElTooltip>
          </div>
        </div>
      </div>
    </FaDrawer>
  </div>
</template>

<script setup lang="ts">
import { Delete, Memo } from "@element-plus/icons-vue";
import { ElMessage, ElMessageBox } from "element-plus";
import AiChatAPI, { type AiMemory } from "@/api/module_ai/chat";
import FaDrawer from "@/components/modal/fa-drawer/index.vue";

defineOptions({ name: "FaAiMemory" });

const props = withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false });

onMounted(() => {
  if (props.embedded) open();
});

const visible = ref(false);
const loading = ref(false);
const items = ref<AiMemory[]>([]);

async function load() {
  loading.value = true;
  try {
    const res = await AiChatAPI.listMemory();
    items.value = res.data.data || [];
  } catch {
    items.value = [];
  } finally {
    loading.value = false;
  }
}

function open() {
  visible.value = true;
  void load();
}

async function remove(item: AiMemory) {
  if (!item.memory_id) return;
  try {
    await AiChatAPI.deleteMemory([item.memory_id]);
    ElMessage.success("记忆已删除");
    await load();
  } catch {
    ElMessage.error("删除记忆失败");
  }
}

async function clearAll() {
  try {
    await ElMessageBox.confirm("清除当前用户的全部 AI 记忆？", "确认清除", { type: "warning" });
    await AiChatAPI.deleteMemory();
    ElMessage.success("记忆已清除");
    await load();
  } catch {
    /* 用户取消或请求失败 */
  }
}
</script>

<style lang="scss" scoped>
.memory-entry {
  display: inline-flex;
  align-items: center;

  &.is-embedded {
    display: block;
    width: 100%;
  }
}

.memory-head {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.memory-state {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 140px;
  color: var(--el-text-color-secondary);
}

.memory-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.memory-item {
  padding: 10px 12px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}

.memory-item p {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  color: var(--el-text-color-primary);
}

.memory-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 4px;
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.memory-icon-btn {
  width: 28px;
  height: 28px;
  margin-left: 0;
}
</style>
