<template>
  <div class="trace-entry" :class="{ 'is-embedded': embedded }">
    <ElButton v-if="!embedded" text :icon="DataLine" @click="open">轨迹</ElButton>

    <FaDrawer v-model="visible" :inline="embedded" title="AI 运行轨迹" size="min(760px, 96vw)">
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
            <div v-for="span in detail.spans" :key="span.span_id" class="trace-span-block">
              <div class="trace-span" @click="toggleSpan(span.span_id)">
                <div class="trace-span__name">
                  <ElTag :type="spanTagType(span)" size="small" effect="plain">
                    {{ spanCategory(span) }}
                  </ElTag>
                  <span>{{ span.name }}</span>
                </div>
                <span class="trace-span__duration">{{ span.duration_ms }}ms</span>
              </div>
              <div v-if="expandedSpan === span.span_id" class="trace-span__detail">
                <div v-if="span.attributes?.['input.value']">
                  <strong>输入</strong>
                  <pre>{{ shortValue(span.attributes["input.value"]) }}</pre>
                </div>
                <div v-if="span.attributes?.['output.value']">
                  <strong>输出</strong>
                  <pre>{{ shortValue(span.attributes["output.value"]) }}</pre>
                </div>
                <div v-if="span.attributes?.['llm.model_name']">
                  <strong>模型</strong>
                  <span>{{ span.attributes["llm.model_name"] }}</span>
                </div>
              </div>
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

const props = withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false });

onMounted(() => {
  if (props.embedded) open();
});

const visible = ref(false);
const loading = ref(false);
const traces = ref<AiTrace[]>([]);
const current = ref<AiTrace | null>(null);
const detail = ref<{ trace: AiTrace; spans: AiSpan[] } | null>(null);
const expandedSpan = ref<string | null>(null);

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
  expandedSpan.value = null;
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

function spanCategory(span: AiSpan) {
  const name = span.name.toLowerCase();
  if (name.includes("mcp_") || name.startsWith("mcp")) return "MCP";
  if (name.includes("get_skill") || name.includes("skill")) return "技能";
  if (span.attributes?.["openinference.span.kind"] === "TOOL" || name.includes("tool"))
    return "工具";
  if (name.includes("openai") || name.includes("llm")) return "模型";
  if (name.includes("team") || name.includes("agent")) return "Team";
  return "其他";
}

function spanTagType(span: AiSpan) {
  switch (spanCategory(span)) {
    case "MCP":
      return "warning";
    case "技能":
      return "success";
    case "工具":
      return "primary";
    case "模型":
      return "info";
    default:
      return "info";
  }
}

function toggleSpan(id: string) {
  expandedSpan.value = expandedSpan.value === id ? null : id;
}

function shortValue(value: unknown) {
  return String(value || "").slice(0, 1200);
}
</script>

<style lang="scss" scoped>
.trace-entry {
  display: inline-flex;
  align-items: center;

  &.is-embedded {
    display: block;
    width: 100%;
  }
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

.trace-span-block {
  display: flex;
  flex-direction: column;
  gap: 4px;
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

.trace-span__detail {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 8px 10px;
  font-size: 11px;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color-lighter);
  border-radius: 5px;
}

.trace-span__detail strong {
  display: block;
  margin-bottom: 2px;
  color: var(--el-text-color-primary);
}

.trace-span__detail pre {
  max-height: 160px;
  padding: 6px;
  margin: 0;
  overflow: auto;
  font-family: inherit;
  font-size: 11px;
  line-height: 1.55;
  white-space: pre-wrap;
  background: var(--el-bg-color);
  border-radius: 4px;
}
</style>
