<template>
  <div class="trace-entry">
    <ElButton text :icon="DataLine" @click="open">轨迹</ElButton>

    <FaDrawer v-model="visible" title="AI 运行轨迹" size="min(760px, 96vw)">
      <div v-if="loading" class="trace-state">加载中…</div>
      <div v-else-if="!traces.length" class="trace-state">
        <FaEmptyState icon="ri:route-line" title="暂无运行轨迹" compact />
        <span>完成一次 AI 对话后会自动生成 Team / 模型 / 工具调用轨迹。</span>
      </div>
      <template v-else>
        <div class="trace-list">
          <div
            v-for="trace in traces"
            :key="trace.trace_id"
            class="trace-item"
            :class="{ active: current?.trace_id === trace.trace_id }"
            @click="showDetail(trace)"
          >
            <div class="trace-item__main">
              <strong>{{ trace.name }}</strong>
              <span>
                {{ formatTime(trace.start_time) }} · {{ trace.duration_ms }}ms ·
                {{ trace.total_spans }} spans
              </span>
            </div>
            <ElTag :type="trace.status === 'OK' ? 'success' : 'danger'" size="small">
              {{ trace.status }}
            </ElTag>
          </div>
        </div>
        <div v-if="detail" class="trace-detail">
          <div class="trace-detail__head">
            <strong>{{ detail.trace.name }}</strong>
            <span>{{ detail.spans.length }} spans · {{ detail.trace.duration_ms }}ms</span>
          </div>
          <div class="trace-spans">
            <div v-for="span in detail.spans" :key="span.span_id" class="trace-span">
              <div class="trace-span__name">
                <span class="trace-span__kind">{{ span.span_kind }}</span>
                <span>{{ span.name }}</span>
              </div>
              <span class="trace-span__duration">{{ span.duration_ms }}ms</span>
            </div>
          </div>
        </div>
      </template>
    </FaDrawer>
  </div>
</template>

<script setup lang="ts">
import { DataLine } from "@element-plus/icons-vue";
import AiChatAPI, { type AiSpan, type AiTrace } from "@/api/module_task/ai/chat";
import FaDrawer from "@/components/modal/fa-drawer/index.vue";

defineOptions({ name: "FaAiTraces" });

const visible = ref(false);
const loading = ref(false);
const traces = ref<AiTrace[]>([]);
const current = ref<AiTrace | null>(null);
const detail = ref<{ trace: AiTrace; spans: AiSpan[] } | null>(null);

async function load() {
  loading.value = true;
  try {
    const res = await AiChatAPI.listTraces({ page: 1, page_size: 30 });
    traces.value = res.data.data?.items || [];
  } catch {
    traces.value = [];
  } finally {
    loading.value = false;
  }
}

function open() {
  visible.value = true;
  void load();
}

async function showDetail(trace: AiTrace) {
  current.value = trace;
  try {
    const res = await AiChatAPI.getTraceDetail(trace.trace_id);
    detail.value = res.data.data || null;
  } catch {
    detail.value = null;
  }
}

function formatTime(value: string) {
  return value ? value.replace("T", " ").slice(0, 19) : "";
}
</script>

<style lang="scss" scoped>
.trace-entry {
  display: inline-flex;
  align-items: center;
}

.trace-state {
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
  justify-content: center;
  min-height: 180px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.trace-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 260px;
  overflow: auto;
}

.trace-item {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  padding: 9px 12px;
  cursor: pointer;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;

  &.active,
  &:hover {
    background: var(--el-fill-color-lighter);
    border-color: var(--el-color-primary-light-7);
  }
}

.trace-item__main {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.trace-item__main strong {
  font-size: 13px;
  color: var(--el-text-color-primary);
}

.trace-item__main span {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.trace-detail {
  margin-top: 14px;
}

.trace-detail__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.trace-spans {
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-height: 360px;
  overflow: auto;
}

.trace-span {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  padding: 7px 10px;
  font-size: 12px;
  background: var(--el-fill-color-lighter);
  border-radius: 5px;
}

.trace-span__name {
  display: flex;
  gap: 8px;
  align-items: center;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.trace-span__kind {
  flex-shrink: 0;
  font-size: 10px;
  color: var(--el-text-color-secondary);
}

.trace-span__duration {
  flex-shrink: 0;
  color: var(--el-text-color-secondary);
}
</style>
