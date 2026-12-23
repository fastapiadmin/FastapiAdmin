<template>
  <div class="ops-digest" :class="{ 'is-embedded': embedded }">
    <ElButton v-if="!embedded" text :icon="DataAnalysis" :loading="loading" @click="open">
      值班摘要
    </ElButton>

    <FaDrawer v-model="visible" :inline="embedded" title="AI 运维值班" size="min(620px, 94vw)">
      <div v-if="loading" class="ops-digest__state" role="status">
        <FaSvgIcon class="ops-digest__state-icon is-loading" icon="ri:loader-4-line" />
        <div class="ops-digest__state-copy">
          <strong>正在采集指标并分析…</strong>
          <span>稍等片刻，结果会直接显示在这里。</span>
        </div>
      </div>
      <div v-else-if="error" class="ops-digest__state is-error" role="alert">
        <FaSvgIcon class="ops-digest__state-icon" icon="ri:error-warning-line" />
        <div class="ops-digest__state-copy">
          <strong>运维摘要生成失败</strong>
          <span>{{ error }}</span>
        </div>
        <div class="ops-digest__state-action">
          <ElButton type="primary" plain @click="run">重试</ElButton>
        </div>
      </div>
      <template v-else-if="digest">
        <div class="ops-digest__head">
          <ElTag :type="riskType" effect="light">{{ riskLabel }}</ElTag>
          <span>{{ digest.metrics?.generated_at || "" }}</span>
        </div>
        <p class="ops-digest__summary">{{ digest.summary }}</p>

        <div class="ops-digest__metrics">
          <div>
            <span>调度器</span>
            <strong>{{ digest.metrics?.scheduler?.status || "—" }}</strong>
          </div>
          <div>
            <span>失败日志</span>
            <strong>{{ digest.metrics?.failed_jobs_recent ?? "—" }}</strong>
          </div>
          <div>
            <span>待处理工单</span>
            <strong>{{ digest.metrics?.pending_tickets ?? "—" }}</strong>
          </div>
          <div>
            <span>在线用户</span>
            <strong>{{ digest.metrics?.online_users ?? "—" }}</strong>
          </div>
        </div>

        <section class="ops-digest__section">
          <h4>异常</h4>
          <ul v-if="digest.anomalies.length">
            <li v-for="item in digest.anomalies" :key="item">{{ item }}</li>
          </ul>
          <p v-else class="ops-digest__empty">暂未发现异常</p>
        </section>

        <section class="ops-digest__section">
          <h4>建议动作</h4>
          <ul v-if="digest.actions.length">
            <li v-for="item in digest.actions" :key="item">{{ item }}</li>
          </ul>
          <p v-else class="ops-digest__empty">暂无建议动作</p>
        </section>

        <section class="ops-digest__followup">
          <template v-if="followup">
            <ElAlert
              :title="followup.confirmation_message || '是否创建跟进工单？'"
              type="warning"
              :closable="false"
              show-icon
            />
            <div class="ops-digest__followup-actions">
              <ElButton :disabled="confirming" @click="followup = null">取消</ElButton>
              <ElButton type="primary" :loading="confirming" @click="confirmFollowup">
                确认创建工单
              </ElButton>
            </div>
          </template>
          <ElButton v-else type="primary" plain :loading="starting" @click="startFollowup">
            创建跟进工单
          </ElButton>
        </section>
      </template>
      <template #footer>
        <div class="ops-digest__footer">
          <ElText type="info" size="small">由 Agno Workflow 生成，不会自动执行任何操作</ElText>
          <ElButton v-if="!error" :loading="loading" @click="run">重新分析</ElButton>
        </div>
      </template>
    </FaDrawer>
  </div>
</template>

<script setup lang="ts">
import { DataAnalysis } from "@element-plus/icons-vue";
import { ElMessage } from "element-plus";
import AiChatAPI, { type AiOpsDigest } from "@/api/module_ai/chat";
import FaDrawer from "@/components/modal/fa-drawer/index.vue";

defineOptions({ name: "FaAiOpsDigest" });

const props = withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false });

onMounted(() => {
  if (props.embedded) open();
});

const visible = ref(false);
const loading = ref(false);
const error = ref("");
const digest = ref<AiOpsDigest | null>(null);
const followup = ref<{ run_id: string; confirmation_message: string | null } | null>(null);
const starting = ref(false);
const confirming = ref(false);

const riskLabel = computed(() => {
  const map: Record<string, string> = { low: "低风险", medium: "中风险", high: "高风险" };
  return map[digest.value?.risk || "unknown"] || "未知风险";
});
const riskType = computed(() => {
  if (digest.value?.risk === "high") return "danger";
  if (digest.value?.risk === "medium") return "warning";
  if (digest.value?.risk === "low") return "success";
  return "info";
});

async function run() {
  loading.value = true;
  error.value = "";
  try {
    const res = await AiChatAPI.runOpsDigest();
    digest.value = res.data.data || null;
  } catch {
    error.value = "请检查网络或 AI 模型配置后重试";
  } finally {
    loading.value = false;
  }
}

function open() {
  visible.value = true;
  followup.value = null;
  if (!digest.value && !loading.value) void run();
}

async function startFollowup() {
  starting.value = true;
  try {
    const res = await AiChatAPI.startOpsFollowup();
    followup.value = res.data.data || null;
  } catch {
    ElMessage.error("启动跟进流程失败");
  } finally {
    starting.value = false;
  }
}

async function confirmFollowup() {
  if (!followup.value) return;
  confirming.value = true;
  try {
    const res = await AiChatAPI.confirmOpsFollowup(followup.value.run_id);
    ElMessage.success(`已创建跟进工单 #${res.data.data?.result?.ticket_id ?? ""}`);
    followup.value = null;
  } catch {
    ElMessage.error("确认失败或已过期");
  } finally {
    confirming.value = false;
  }
}
</script>

<style lang="scss" scoped>
.ops-digest {
  display: inline-flex;
  align-items: center;

  &.is-embedded {
    display: block;
    width: 100%;
  }
}

.ops-digest__state {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  padding: 14px 16px;
  margin-top: 4px;
  color: var(--fa-text-2);
  background: var(--fa-surface-2);
  border-radius: 10px;
}

.ops-digest__state.is-error {
  background: color-mix(in srgb, var(--el-color-danger) 7%, var(--fa-surface));
  border: 1px solid color-mix(in srgb, var(--el-color-danger) 18%, transparent);
}

.ops-digest__state-icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 32px;
  height: 32px;
  font-size: 18px;
  color: var(--el-color-danger);
  background: color-mix(in srgb, var(--el-color-danger) 10%, transparent);
  border-radius: 8px;
}

.ops-digest__state-icon.is-loading {
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  animation: ops-digest-spin 1.2s linear infinite;
}

.ops-digest__state-copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  font-size: 12px;
  line-height: 1.55;
}

.ops-digest__state-copy strong {
  font-size: 13px;
  font-weight: 600;
  color: var(--fa-text-1);
}

.ops-digest__state-copy span {
  overflow-wrap: anywhere;
}

.ops-digest__state-action {
  flex: none;
  align-self: center;
}

@keyframes ops-digest-spin {
  to {
    transform: rotate(360deg);
  }
}

.ops-digest__head {
  display: flex;
  gap: 10px;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.ops-digest__summary {
  margin: 14px 0;
  font-size: 14px;
  line-height: 1.75;
  color: var(--el-text-color-primary);
}

.ops-digest__metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  padding: 12px;
  background: var(--el-fill-color-lighter);
  border-radius: 8px;
}

.ops-digest__metrics div {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.ops-digest__metrics span {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.ops-digest__metrics strong {
  font-size: 15px;
  color: var(--el-text-color-primary);
}

.ops-digest__followup {
  padding-top: 16px;
  margin-top: 18px;
  border-top: 1px solid var(--el-border-color-lighter);
}

.ops-digest__followup-actions {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
  margin-top: 10px;
}

.ops-digest__section {
  margin-top: 18px;
}

.ops-digest__section h4 {
  margin: 0 0 8px;
  font-size: 13px;
  color: var(--el-text-color-primary);
}

.ops-digest__section ul {
  padding-left: 18px;
  margin: 0;
  font-size: 13px;
  line-height: 1.8;
  color: var(--el-text-color-regular);
}

.ops-digest__empty {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.ops-digest__footer {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}

@media (width <= 560px) {
  .ops-digest__metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
