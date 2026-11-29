<!-- 定时任务节点：Art + useTable -->
<template>
  <FaTablePage
    v-model:show-search-bar="showSearchBar"
    :loading="loading"
    layout="search,refresh"
    @refresh="refreshData"
  >
    <template #search>
      <FaSearchBar
        v-show="showSearchBar"
        ref="searchBarRef"
        v-model="searchForm"
        :items="nodeSearchItems"
        :rules="searchBarRules"
        :is-expand="false"
        :show-expand="true"
        :show-reset="true"
        :show-search="true"
        :disabled-search="false"
        :default-expanded="false"
        include-audit
        @search="handleSearchBarSearch"
        @reset="onResetSearch"
      />
    </template>

    <template #header-left>
      <FaTableHeaderLeft
        :remove-ids="selectedIds"
        :perm-create="['module_task:cronjob:node:create']"
        :perm-delete="['module_task:cronjob:node:delete']"
        :perm-patch="['module_task:cronjob:node:update']"
        :delete-loading="batchDeleting"
        :more-loading="moreLoading"
        :create-loading="createLoading"
        @add="handleAdd"
        @delete="handleBatchDelete"
        @more="handleBatchMoreStatus"
      />
    </template>

    <FaCardGrid
      :items="data"
      :loading="loading"
      :pagination="{
        current: pagination.current,
        size: pagination.size,
        total: pagination.total,
      }"
      :xl="6"
      :lg="6"
      :md="8"
      :sm="12"
      :xs="24"
      card-class="cronjob-card"
      empty-text="暂无定时任务节点"
      @pagination:size-change="handleSizeChange"
      @pagination:current-change="handleCurrentChange"
    >
      <template #header="{ item }">
        <div class="cronjob-card__head">
          <ElCheckbox
            :model-value="selectedIds.includes(item.id as number)"
            @change="
              (value: string | number | boolean) => toggleCardSelection(item, Boolean(value))
            "
            @click.stop
          />
          <div class="cronjob-card__identity">
            <strong>{{ item.name }}</strong>
            <span>{{ item.code || "未设置节点编码" }}</span>
          </div>
          <FaStatusTag
            :type="nodeStatusMeta(item).type"
            :label="nodeStatusMeta(item).label"
            size="small"
            effect="plain"
          />
        </div>
      </template>

      <template #default="{ item }">
        <div class="cronjob-card__plan">
          <span>执行计划</span>
          <strong>{{ formatNodeTriggerCell(item) }}</strong>
        </div>

        <div class="cronjob-card__grid">
          <div>
            <span>下次运行</span>
            <strong>{{ item.next_run_time || "—" }}</strong>
          </div>
          <div>
            <span>最近运行</span>
            <strong>{{ item.last_run_time || "从未运行" }}</strong>
          </div>
        </div>

        <div class="cronjob-card__last">
          <FaStatusTag
            :type="lastRunMeta(item).type"
            :label="lastRunMeta(item).label"
            size="small"
            effect="plain"
          />
          <span>{{ item.last_run_time || "尚无执行记录" }}</span>
        </div>
      </template>

      <template #footer="{ item }">
        <div class="cronjob-card__actions">
          <ElButton
            v-hasPerm="['module_task:cronjob:node:execute']"
            link
            type="primary"
            size="small"
            @click="item.id != null && handleExecuteOnce(item.id)"
          >
            立即执行
          </ElButton>
          <ElButton
            v-hasPerm="['module_task:cronjob:node:update']"
            link
            :type="item.status === 1 ? 'success' : 'warning'"
            size="small"
            @click="handleToggleRowStatus(item)"
          >
            {{ item.status === 1 ? "启用" : "停用" }}
          </ElButton>
          <ElButton
            v-hasPerm="['module_task:cronjob:job:query']"
            link
            type="info"
            size="small"
            @click="handleCardCommand('logs', item)"
          >
            记录
          </ElButton>
          <ElButton
            v-hasPerm="['module_task:cronjob:node:update']"
            link
            type="primary"
            size="small"
            @click="handleCardCommand('edit', item)"
          >
            编辑
          </ElButton>
          <ElButton
            v-hasPerm="['module_task:cronjob:node:delete']"
            link
            type="danger"
            size="small"
            @click="handleCardCommand('delete', item)"
          >
            删除
          </ElButton>
        </div>
      </template>
    </FaCardGrid>

    <template #dialogs>
      <ExecutionLogDrawer
        v-model:visible="logVisible"
        :node-id="logNodeId"
        :job-name="logJobName"
      />

      <FaDialog
        v-model="dialogVisible.visible"
        :title="dialogVisible.title"
        @close="handleCloseDialog"
        @opened="handleDialogOpened"
        size="xl"
      >
        <ElScrollbar max-height="min(68vh, 680px)" view-style="overflow-x: hidden">
          <ElForm
            ref="dataFormRef"
            :model="formData"
            :rules="rules"
            label-suffix=":"
            label-width="100px"
            class="node-form"
            @submit.prevent
          >
            <!-- 基本信息 -->
            <section class="node-form__section">
              <h4 class="node-form__section-title">基本信息</h4>
              <ElRow :gutter="16">
                <ElCol :xs="24" :sm="12">
                  <ElFormItem label="节点名称" prop="name">
                    <ElInput v-model="formData.name" placeholder="请输入节点名称" :maxlength="50" />
                  </ElFormItem>
                </ElCol>
                <ElCol :xs="24" :sm="12">
                  <ElFormItem label="节点编码" prop="code">
                    <ElInput
                      v-model="formData.code"
                      placeholder="字母开头，可含数字、下划线"
                      :maxlength="32"
                    />
                  </ElFormItem>
                </ElCol>
              </ElRow>
            </section>

            <!-- 执行内容 -->
            <section class="node-form__section">
              <h4 class="node-form__section-title">执行内容</h4>
              <ElFormItem v-if="codeExecEnabled || handlerMode === 'code'" label="处理方式">
                <ElRadioGroup v-model="handlerMode" @change="handleHandlerModeChange">
                  <ElRadioButton value="builtin">内置处理器</ElRadioButton>
                  <ElRadioButton value="code" :disabled="!codeExecEnabled"
                    >自定义代码</ElRadioButton
                  >
                </ElRadioGroup>
              </ElFormItem>

              <template v-if="handlerMode === 'builtin'">
                <ElRow :gutter="16">
                  <ElCol :xs="24" :sm="12">
                    <ElFormItem label="处理器" required>
                      <ElSelect
                        v-model="selectedHandlerKey"
                        placeholder="请选择内置处理器"
                        filterable
                        style="width: 100%"
                        @change="handleHandlerChange"
                      >
                        <ElOption
                          v-for="item in handlers"
                          :key="item.key"
                          :label="item.label"
                          :value="item.key"
                        />
                      </ElSelect>
                    </ElFormItem>
                  </ElCol>
                  <ElCol v-if="selectedHandler" :xs="24" :sm="12">
                    <ElFormItem label="说明">
                      <span class="node-form__hint">
                        {{ selectedHandler.description || "暂无说明" }}
                      </span>
                    </ElFormItem>
                  </ElCol>
                </ElRow>

                <ElRow v-if="selectedHandler?.params.length" :gutter="16">
                  <ElCol
                    v-for="param in selectedHandler.params"
                    :key="param.name"
                    :xs="24"
                    :sm="12"
                  >
                    <ElFormItem :label="param.label" :required="param.required">
                      <div class="node-form__field">
                        <ElInputNumber
                          v-if="param.type === 'int' || param.type === 'float'"
                          :model-value="Number(handlerParams[param.name] ?? param.default ?? 0)"
                          :min="param.minimum ?? undefined"
                          :max="param.maximum ?? undefined"
                          :precision="param.type === 'float' ? 2 : 0"
                          controls-position="right"
                          style="width: 100%"
                          @update:model-value="
                            (value: number | undefined) => (handlerParams[param.name] = value)
                          "
                        />
                        <ElSwitch
                          v-else-if="param.type === 'bool'"
                          :model-value="
                            Boolean(handlerParams[param.name] ?? param.default ?? false)
                          "
                          @update:model-value="
                            (value: string | number | boolean) =>
                              (handlerParams[param.name] = Boolean(value))
                          "
                        />
                        <ElInput
                          v-else
                          :model-value="String(handlerParams[param.name] ?? param.default ?? '')"
                          :placeholder="param.description || `请输入${param.label}`"
                          @update:model-value="
                            (value: string) => (handlerParams[param.name] = value)
                          "
                        />
                        <div v-if="param.description" class="node-form__hint">
                          {{ param.description }}
                        </div>
                      </div>
                    </ElFormItem>
                  </ElCol>
                </ElRow>
                <p v-else-if="selectedHandler" class="node-form__hint node-form__hint--block">
                  该处理器无需额外参数。
                </p>
              </template>

              <template v-else>
                <ElAlert
                  v-if="!codeExecEnabled"
                  class="mb-3"
                  type="warning"
                  :closable="false"
                  show-icon
                  title="服务端已禁用自定义代码块"
                  description="该任务包含 Python 代码块，当前不会执行。请改用内置处理器；如确需代码块，请由开发人员在服务端显式开启 SCHEDULER_ALLOW_CODE_EXEC。"
                />
                <ElRow :gutter="16">
                  <ElCol :xs="24" :sm="12">
                    <ElFormItem label="位置参数">
                      <div class="node-form__field">
                        <div
                          v-for="(_item, index) in argsList"
                          :key="index"
                          class="node-form__list-row"
                        >
                          <ElInput
                            v-model="argsList[index]"
                            placeholder="参数值"
                            aria-label="参数值"
                          />
                          <ElButton
                            type="danger"
                            :icon="Delete"
                            circle
                            @click="argsList.splice(index, 1)"
                          />
                        </div>
                        <ElButton type="primary" plain :icon="Plus" @click="argsList.push('')">
                          添加位置参数
                        </ElButton>
                      </div>
                    </ElFormItem>
                  </ElCol>
                  <ElCol :xs="24" :sm="12">
                    <ElFormItem label="关键字参数">
                      <div class="node-form__field">
                        <div
                          v-for="(item, index) in kwargsList"
                          :key="item.key || index"
                          class="node-form__list-row node-form__list-row--pair"
                        >
                          <ElInput v-model="item.key" placeholder="键" aria-label="键" />
                          <ElInput v-model="item.value" placeholder="值" aria-label="值" />
                          <ElButton
                            type="danger"
                            :icon="Delete"
                            circle
                            @click="kwargsList.splice(index, 1)"
                          />
                        </div>
                        <ElButton
                          type="primary"
                          plain
                          :icon="Plus"
                          @click="kwargsList.push({ key: '', value: '' })"
                        >
                          添加关键字参数
                        </ElButton>
                      </div>
                    </ElFormItem>
                  </ElCol>
                </ElRow>
                <ElFormItem label="代码块" required>
                  <Codemirror
                    v-if="codeExecEnabled"
                    ref="codeEditorRef"
                    v-model:value="formData.func"
                    :options="codeEditorOptions"
                    border
                    height="320px"
                    width="100%"
                  />
                  <ElScrollbar v-else max-height="240px" class="w-full">
                    <pre class="node-form__code">{{ formData.func }}</pre>
                  </ElScrollbar>
                </ElFormItem>
              </template>
            </section>

            <!-- 执行计划 -->
            <section class="node-form__section">
              <h4 class="node-form__section-title">执行计划</h4>
              <ElRow :gutter="16">
                <ElCol :xs="24" :sm="12">
                  <ElFormItem label="触发方式" prop="trigger">
                    <ElSelect
                      v-model="formData.trigger"
                      clearable
                      placeholder="留空则不排程"
                      style="width: 100%"
                      @change="handleTriggerChange"
                    >
                      <ElOption label="Cron 表达式" value="cron" />
                      <ElOption label="时间间隔" value="interval" />
                      <ElOption label="固定时间" value="date" />
                    </ElSelect>
                  </ElFormItem>
                </ElCol>
                <ElCol v-if="formData.trigger" :xs="24" :sm="12">
                  <ElFormItem :label="planArgsLabel" prop="trigger_args">
                    <template v-if="formData.trigger === 'cron'">
                      <ElInput
                        v-model="formData.trigger_args"
                        placeholder="点击选择 Cron 表达式"
                        readonly
                        @click="openCron = true"
                        aria-label="Cron 表达式"
                      />
                      <FaDialog
                        v-model="openCron"
                        title="Cron 表达式"
                        width="min(700px, calc(100vw - 48px))"
                        append-to-body
                      >
                        <FaCron v-model="cronTempValue" />
                        <template #footer>
                          <ElButton @click="openCron = false">取消</ElButton>
                          <ElButton type="primary" @click="confirmCron">确定</ElButton>
                        </template>
                      </FaDialog>
                    </template>
                    <div v-else-if="formData.trigger === 'interval'" class="node-form__interval">
                      <span class="node-form__interval-hint">每</span>
                      <ElInputNumber
                        v-model="intervalValue"
                        :min="1"
                        :max="9999"
                        :controls="false"
                        class="node-form__interval-value"
                        aria-label="间隔数值"
                        @change="applyIntervalArgs"
                      />
                      <ElSelect
                        v-model="intervalUnit"
                        class="node-form__interval-unit"
                        @change="applyIntervalArgs"
                      >
                        <ElOption
                          v-for="item in intervalUnitOptions"
                          :key="item.value"
                          :label="item.label"
                          :value="item.value"
                        />
                      </ElSelect>
                      <span class="node-form__interval-hint">执行一次</span>
                    </div>
                    <ElDatePicker
                      v-else-if="formData.trigger === 'date'"
                      v-model="formData.trigger_args"
                      type="datetime"
                      format="YYYY-MM-DD HH:mm:ss"
                      value-format="YYYY-MM-DD HH:mm:ss"
                      placeholder="请选择执行时间"
                      style="width: 100%"
                    />
                  </ElFormItem>
                </ElCol>
              </ElRow>
              <ElRow v-if="isRangePlan" :gutter="16">
                <ElCol :xs="24" :sm="12">
                  <ElFormItem label="开始时间" prop="start_date">
                    <ElDatePicker
                      v-model="formData.start_date"
                      type="datetime"
                      format="YYYY-MM-DD HH:mm:ss"
                      value-format="YYYY-MM-DD HH:mm:ss"
                      placeholder="留空则立即生效"
                      style="width: 100%"
                    />
                  </ElFormItem>
                </ElCol>
                <ElCol :xs="24" :sm="12">
                  <ElFormItem label="结束时间" prop="end_date">
                    <ElDatePicker
                      v-model="formData.end_date"
                      type="datetime"
                      format="YYYY-MM-DD HH:mm:ss"
                      value-format="YYYY-MM-DD HH:mm:ss"
                      placeholder="留空则持续执行"
                      style="width: 100%"
                    />
                  </ElFormItem>
                </ElCol>
              </ElRow>
              <p v-if="!formData.trigger" class="node-form__hint node-form__hint--block">
                留空时仅保存任务定义、不注册调度，可在列表中通过“立即执行”手动运行一次。
              </p>
            </section>

            <!-- 运行策略 -->
            <section class="node-form__section">
              <h4 class="node-form__section-title">运行策略</h4>
              <ElRow :gutter="16">
                <ElCol :xs="24" :sm="12">
                  <ElFormItem label="存储器">
                    <ElSelect
                      v-model="formData.jobstore"
                      placeholder="请选择存储器"
                      style="width: 100%"
                    >
                      <ElOption
                        v-for="item in jobStoreOptions"
                        :key="item.value"
                        :label="item.label"
                        :value="item.value"
                      />
                    </ElSelect>
                  </ElFormItem>
                </ElCol>
                <ElCol :xs="24" :sm="12">
                  <ElFormItem label="执行器">
                    <ElSelect
                      v-model="formData.executor"
                      placeholder="请选择执行器"
                      style="width: 100%"
                    >
                      <ElOption
                        v-for="item in jobExecutorOptions"
                        :key="item.value"
                        :label="item.label"
                        :value="item.value"
                      />
                    </ElSelect>
                  </ElFormItem>
                </ElCol>
                <ElCol :xs="24" :sm="12">
                  <ElFormItem label="最大实例数" prop="max_instances">
                    <ElInputNumber
                      v-model="formData.max_instances"
                      controls-position="right"
                      :min="1"
                      :max="10"
                      style="width: 100%"
                    />
                  </ElFormItem>
                </ElCol>
                <ElCol :xs="24" :sm="12">
                  <ElFormItem label="合并运行">
                    <ElRadioGroup v-model="formData.coalesce">
                      <ElRadio :value="true">是</ElRadio>
                      <ElRadio :value="false">否</ElRadio>
                    </ElRadioGroup>
                  </ElFormItem>
                </ElCol>
              </ElRow>
            </section>
          </ElForm>
        </ElScrollbar>

        <template #footer>
          <div class="dialog-footer">
            <ElButton @click="handleCloseDialog">取消</ElButton>
            <ElButton
              type="primary"
              :loading="submitLoading"
              :disabled="selectedHandlerReadonly"
              @click="handleSubmit"
              >确定</ElButton
            >
          </div>
        </template>
      </FaDialog>
    </template>
  </FaTablePage>
</template>

<script lang="ts" setup>
defineOptions({
  name: "Node",
  inheritAttrs: false,
});

import NodeAPI, {
  type HandlerSpec,
  type NodeForm,
  type NodeTable,
} from "@/api/module_task/cronjob/node";
import { confirmToggleStatus } from "@/hooks/core/useConfirm";
import { h } from "vue";
import { ElTooltip } from "element-plus";
import type { FormInstance, FormRules } from "element-plus";
import StatusTag from "@/components/display/fa-status-tag/index.vue";
import type { SearchFormItem } from "@/components/forms/fa-search-bar/index.vue";
import type FaSearchBar from "@/components/forms/fa-search-bar/index.vue";
import FaTable from "@/components/tables/fa-table/index.vue";
import FaDialog from "@/components/modal/fa-dialog/index.vue";
import { renderTableOperationCell, resolveStatusColumns, type TableOperationAction } from "@utils";
import { Delete, Plus, Tickets } from "@element-plus/icons-vue";
import FaCron from "@/components/others/fa-cron/index.vue";
import ExecutionLogDrawer from "@/views/module_task/cronjob/components/ExecutionLogDrawer.vue";
import Codemirror, { CmComponentRef } from "codemirror-editor-vue3";
import type { EditorConfiguration } from "codemirror";
import "codemirror/mode/python/python.js";
import "codemirror/theme/dracula.css";

/** 可选对象字面量 */
type OptionItem = { label: string; value: string };

/** 存储器选项（对应 ap_scheduler jobstores 配置，不再依赖字典） */
const jobStoreOptions: OptionItem[] = [
  { label: "默认(Redis)", value: "default" },
  { label: "数据库(Sqlalchemy)", value: "sqlalchemy" },
  { label: "内存(Memory)", value: "memory" },
];

/** 执行器选项（对应 ap_scheduler executors 配置：default=AsyncIOExecutor / threadpool / processpool） */
const jobExecutorOptions: OptionItem[] = [
  { label: "异步协程(事件循环)", value: "default" },
  { label: "线程池", value: "threadpool" },
  { label: "进程池", value: "processpool" },
];

type NodeSearchForm = {
  name?: string;
  code?: string;
  created_id?: number;
  updated_id?: number;
  created_time?: string[];
  updated_time?: string[];
};

function buildNodeReplaceParams(u: NodeSearchForm): Record<string, unknown> {
  return {
    name: u.name,
    code: u.code,
    created_id: u.created_id,
    updated_id: u.updated_id,
    created_time:
      Array.isArray(u.created_time) && u.created_time.length === 2 ? u.created_time : undefined,
    updated_time:
      Array.isArray(u.updated_time) && u.updated_time.length === 2 ? u.updated_time : undefined,
  };
}

const searchForm = ref<NodeSearchForm>({
  name: undefined,
  code: undefined,
  created_id: undefined,
  updated_id: undefined,
  created_time: undefined,
  updated_time: undefined,
});

const showSearchBar = ref(true);
const searchBarRef = ref<InstanceType<typeof FaSearchBar> | null>(null);
const searchBarRules: Record<string, unknown> = {};

const nodeTriggerLabelMap: Record<string, string> = {
  cron: "Cron",
  interval: "间隔",
  date: "单次",
};

/** 最近一次执行状态（后端 last_run_status） */
const NODE_RUN_STATUS: Record<
  number,
  { label: string; type: "success" | "danger" | "warning" | "info" }
> = {
  0: { label: "待执行", type: "info" },
  1: { label: "执行中", type: "warning" },
  2: { label: "成功", type: "success" },
  3: { label: "失败", type: "danger" },
  4: { label: "超时", type: "danger" },
  5: { label: "已取消", type: "info" },
};

/** 运行状态列：把「启用/停用」与真实可执行性合并成一个诚实的结论 */
function formatNodeRuntimeStatus(row: NodeTable) {
  if (row.status === 1) {
    return h(StatusTag, { type: "info", label: "已停用", size: "small" });
  }
  if (!row.trigger) {
    return h(StatusTag, { type: "info", label: "仅手动", size: "small" });
  }
  if (row.schedulable === false) {
    return h(
      ElTooltip,
      {
        content: row.unschedulable_reason || "当前配置不会执行，请检查处理器或计划参数",
        placement: "top",
        effect: "dark",
      },
      () => h(StatusTag, { type: "warning", label: "配置异常", size: "small" })
    );
  }
  if (row.trigger === "date" && !row.next_run_time) {
    return h(StatusTag, {
      type: "info",
      label: row.last_run_time ? "单次已完成" : "单次已过期",
      size: "small",
    });
  }
  return h(StatusTag, { type: "success", label: "已启用", size: "small" });
}

function formatNodeLastRunCell(row: NodeTable) {
  if (!row.last_run_time) {
    return h("span", { style: { color: "var(--el-text-color-placeholder)" } }, "从未运行");
  }
  const meta = NODE_RUN_STATUS[row.last_run_status ?? -1] ?? {
    label: "未知",
    type: "info" as const,
  };
  return h("span", { style: "display:inline-flex;align-items:center;gap:6px" }, [
    h(StatusTag, { type: meta.type, label: meta.label, size: "small" }),
    h(
      "span",
      {
        style:
          "font-size:12px;color:var(--el-text-color-secondary);white-space:nowrap;font-variant-numeric:tabular-nums",
      },
      row.last_run_time
    ),
  ]);
}

/** 把「秒 分 时 天 周」的间隔参数还原成可读文案 */
function formatIntervalText(args?: string): string {
  const raw = (args || "").trim();
  if (!raw) return "间隔未配置";
  const parts = raw.split(/\s+/).map((part) => (part === "*" ? 0 : Number(part)));
  if (parts.length !== 5 || parts.some((part) => !Number.isFinite(part))) {
    return `每 ${raw}`;
  }
  const units: Array<[string, number]> = [
    ["秒", parts[0] ?? 0],
    ["分钟", parts[1] ?? 0],
    ["小时", parts[2] ?? 0],
    ["天", parts[3] ?? 0],
    ["周", parts[4] ?? 0],
  ];
  const text = units
    .filter(([, value]) => value > 0)
    .map(([unit, value]) => `${value} ${unit}`)
    .join(" ");
  return text ? `每 ${text}` : "间隔未配置";
}

function formatNodeTriggerCell(row: NodeTable): string {
  if (!row.trigger) return "仅手动执行";
  if (row.trigger === "interval") return formatIntervalText(row.trigger_args);
  const label = nodeTriggerLabelMap[row.trigger] ?? row.trigger;
  return row.trigger_args ? `${label} ${row.trigger_args}` : label;
}

function nodeStatusMeta(row: NodeTable): { type: "success" | "info" | "warning"; label: string } {
  if (row.status === 1) return { type: "info", label: "已停用" };
  if (!row.trigger) return { type: "info", label: "仅手动" };
  if (row.schedulable === false) return { type: "warning", label: "配置异常" };
  if (row.trigger === "date" && !row.next_run_time) {
    return { type: "info", label: row.last_run_time ? "单次已完成" : "单次已过期" };
  }
  return { type: "success", label: "已启用" };
}

function lastRunMeta(row: NodeTable): {
  type: "success" | "info" | "warning" | "danger";
  label: string;
} {
  if (!row.last_run_time) return { type: "info", label: "未运行" };
  const meta = NODE_RUN_STATUS[row.last_run_status ?? -1] ?? { label: "未知", type: "info" };
  return { type: meta.type as "success" | "info" | "warning" | "danger", label: meta.label };
}

function toggleCardSelection(row: NodeTable, checked: boolean) {
  if (checked) {
    if (!selectedRows.value.some((item) => item.id === row.id)) selectedRows.value.push(row);
    return;
  }
  selectedRows.value = selectedRows.value.filter((item) => item.id !== row.id);
}

function handleCardCommand(command: string, row: NodeTable) {
  if (command === "logs") {
    logNodeId.value = row.id;
    logJobName.value = row.name;
    logVisible.value = true;
    return;
  }
  if (command === "edit" && row.id != null) {
    void handleOpenDialog("update", row.id);
    return;
  }
  if (command === "delete") {
    void deleteNodeRow(row.id, String(row?.name ?? row?.id ?? ""));
  }
}

const nodeSearchItems = computed<SearchFormItem[]>(() => [
  {
    label: "节点名称",
    key: "name",
    type: "input",
    placeholder: "请输入节点名称",
    clearable: true,
    span: 6,
  },
  {
    label: "节点编码",
    key: "code",
    type: "input",
    placeholder: "请输入节点编码",
    clearable: true,
    span: 6,
  },
  {
    label: "状态",
    key: "status",
    type: "select",
    props: {
      placeholder: "请选择状态",
      options: [
        { label: "启用", value: 0 },
        { label: "停用", value: 1 },
      ],
      clearable: true,
    },
    span: 6,
  },
]);

const selectedRows = ref<NodeTable[]>([]);
const logVisible = ref(false);
const logJobName = ref("");
const logNodeId = ref<number | undefined>(undefined);
const selectedIds = computed(() =>
  selectedRows.value.map((r) => r.id).filter((id): id is number => typeof id === "number")
);
const batchDeleting = ref(false);
const moreLoading = ref(false);

async function deleteNodeRow(id: number | undefined, name: string | number) {
  if (id == null) return;
  try {
    await confirmDelete(`确定删除节点「${name}」吗？`);
    await NodeAPI.deleteNode([id]);
    selectedRows.value = [];
    await refreshRemove();
  } catch {
    // 用户取消
  }
}

function buildNodeRowActions(row: NodeTable): TableOperationAction[] {
  const disabled = row.status === 1;
  const all: TableOperationAction[] = [
    {
      key: "execute",
      label: "立即执行",
      artType: "more",
      icon: "ri:play-circle-line",
      iconColor: "var(--el-color-primary)",
      perm: "module_task:cronjob:node:execute",
      run: () => {
        if (row.id != null) void handleExecuteOnce(row.id);
      },
    },
    {
      key: disabled ? "enable" : "disable",
      label: disabled ? "启用" : "停用",
      artType: "more",
      icon: disabled ? "ri:play-line" : "ri:pause-circle-line",
      iconColor: disabled ? "var(--el-color-success)" : "var(--el-color-warning)",
      perm: "module_task:cronjob:node:update",
      run: () => {
        if (row.id != null) void handleToggleRowStatus(row);
      },
    },
    {
      key: "logs",
      label: "执行记录",
      artType: "more",
      icon: "ri:file-list-3-line",
      iconColor: "var(--el-color-info)",
      perm: "module_task:cronjob:job:query",
      run: () => {
        logNodeId.value = row.id;
        logJobName.value = row.name;
        logVisible.value = true;
      },
    },
    {
      key: "edit",
      label: "编辑",
      artType: "edit",
      icon: "ri:edit-2-line",
      perm: "module_task:cronjob:node:update",
      run: () => {
        if (row.id != null) void handleOpenDialog("update", row.id);
      },
    },
    {
      key: "delete",
      label: "删除",
      artType: "delete",
      icon: "ri:delete-bin-4-line",
      perm: "module_task:cronjob:node:delete",
      run: () => {
        void deleteNodeRow(row.id, String(row?.name ?? row?.id ?? ""));
      },
    },
  ];
  return all;
}

/** 立即执行一次（走后端临时 job，不影响已保存的执行计划） */
async function handleExecuteOnce(id: number) {
  try {
    await NodeAPI.executeNode(id);
    await refreshData();
  } catch (error: unknown) {
    if (import.meta.env.DEV) console.error(error);
  }
}

/** 单行启停联动（后端会同步注册/卸载调度） */
async function handleToggleRowStatus(row: NodeTable) {
  if (row.id == null) return;
  const enable = row.status === 1;
  try {
    await confirmToggleStatus(enable ? "enable" : "disable");
    await NodeAPI.batchNode({ ids: [row.id], status: enable ? 0 : 1 });
    await refreshData();
  } catch {
    // 用户取消
  }
}

/** 批量启停联动 */
async function handleBatchMoreStatus(type: "enable" | "disable") {
  const ids = selectedIds.value;
  if (ids.length === 0) return;
  try {
    await confirmToggleStatus(type);
    moreLoading.value = true;
    await NodeAPI.batchNode({ ids, status: type === "enable" ? 0 : 1 });
    selectedRows.value = [];
    selectedRows.value = [];
    await refreshData();
  } catch {
    // 用户取消
  } finally {
    moreLoading.value = false;
  }
}

function formatNodeOperationCell(row: NodeTable) {
  return renderTableOperationCell(buildNodeRowActions(row), {
    wrapperClass:
      "inline-flex items-center justify-center gap-1 whitespace-nowrap cronjob-node-table-actions",
  });
}

async function handleBatchDelete() {
  const ids = selectedIds.value;
  if (ids.length === 0) return;
  try {
    await confirmBatchDelete(
      ids.length,
      selectedRows.value.map((r) => String(r?.name ?? r?.id ?? ""))
    );
    batchDeleting.value = true;
    await NodeAPI.deleteNode(ids);
    selectedRows.value = [];
    await refreshRemove();
  } catch {
    // 用户取消
  } finally {
    batchDeleting.value = false;
  }
}

const {
  data,
  error,
  loading,
  pagination,
  getData,
  replaceSearchParams,
  resetSearchParams,
  handleSizeChange,
  handleCurrentChange,
  refreshData,
  refreshCreate,
  refreshUpdate,
  refreshRemove,
} = useTable({
  core: {
    apiFn: NodeAPI.listNode,
    apiParams: {
      page_no: 1,
      page_size: 10,
    },
    columnsFactory: () => [],
  },
});

async function handleSearchBarSearch(params: NodeSearchForm) {
  await searchBarRef.value?.validate?.();
  replaceSearchParams(buildNodeReplaceParams(params));
  await getData();
}

async function onResetSearch() {
  searchForm.value = {
    name: undefined,
    code: undefined,
    created_id: undefined,
    updated_id: undefined,
    created_time: undefined,
    updated_time: undefined,
  };
  await resetSearchParams();
}

const codeEditorOptions: EditorConfiguration = {
  mode: "python",
  lineNumbers: true,
  smartIndent: true,
  indentUnit: 4,
  tabSize: 4,
  theme: "dracula",
  lineWrapping: true,
  autofocus: false,
};

const dataFormRef = ref<FormInstance>();
const submitLoading = ref(false);
const createLoading = ref(false);
const openCron = ref(false);
const cronTempValue = ref("");
const confirmCron = () => {
  if (cronTempValue.value) {
    formData.value.trigger_args = cronTempValue.value;
    dataFormRef.value?.clearValidate("trigger_args");
  }
  openCron.value = false;
};
const codeEditorRef = ref<CmComponentRef>();

type HandlerMode = "builtin" | "code";
const handlerMode = ref<HandlerMode>("builtin");
const codeExecEnabled = ref(false);
const handlers = ref<HandlerSpec[]>([]);
const selectedHandlerKey = ref("");
const handlerParams = ref<Record<string, unknown>>({});
const selectedHandler = computed(() =>
  handlers.value.find((item) => item.key === selectedHandlerKey.value)
);
const selectedHandlerReadonly = computed(
  () => handlerMode.value === "code" && !codeExecEnabled.value
);

async function loadHandlers() {
  if (handlers.value.length) return;
  try {
    const response = await NodeAPI.getHandlers();
    codeExecEnabled.value = Boolean(response.data.data.code_exec_enabled);
    handlers.value = response.data.data.items || [];
    if (!selectedHandlerKey.value && handlers.value.length) {
      selectedHandlerKey.value = handlers.value[0]?.key || "";
      applyHandlerDefaults();
    }
  } catch {
    handlers.value = [];
  }
}

function applyHandlerDefaults(overwrite = false) {
  const spec = selectedHandler.value;
  if (!spec) return;
  const next: Record<string, unknown> = overwrite ? {} : { ...handlerParams.value };
  for (const param of spec.params) {
    if (next[param.name] === undefined) {
      next[param.name] =
        param.default ??
        (param.type === "bool" ? false : param.type === "int" || param.type === "float" ? 0 : "");
    }
  }
  handlerParams.value = next;
}

function handleHandlerChange() {
  applyHandlerDefaults(true);
}

function handleHandlerModeChange() {
  if (handlerMode.value === "code") {
    // 从内置处理器切到代码模式时，避免把 builtin:xxx 当作代码提交
    if (!formData.value.func?.trim() || formData.value.func.startsWith("builtin:")) {
      formData.value.func = defaultCodeBlock;
    }
    return;
  }
  pickHandler();
}

function syncHandlerFromFunc(func?: string) {
  const value = (func || "").trim();
  if (value.startsWith("builtin:")) {
    handlerMode.value = "builtin";
    selectedHandlerKey.value = value.slice("builtin:".length);
    try {
      const parsed = formData.value.kwargs ? JSON.parse(formData.value.kwargs) : {};
      handlerParams.value = parsed && typeof parsed === "object" ? parsed : {};
    } catch {
      handlerParams.value = {};
    }
    applyHandlerDefaults();
  } else {
    handlerMode.value = "code";
  }
}

function pickHandler() {
  if (handlerMode.value === "builtin" && selectedHandler.value) {
    formData.value.func = `builtin:${selectedHandler.value.key}`;
  }
}

const defaultCodeBlock = `def handler(*args, **kwargs):
    """
    Demo: 调用工程中的方法处理数据

    演示如何:
    1. 从工程中导入方法
    2. 调用处理器处理数据
    3. 返回处理结果
    """

    # 从工程中导入方法
    from app.modules.task.cronjob.node.handlers.demo_handler import (
        demo_handler,
        process_data
    )

    print("=" * 50)
    print("Demo 任务开始执行")
    print("=" * 50)

    # 1. 调用 demo_handler
    print("1. 调用 demo_handler:")
    result1 = demo_handler("参数1", "参数2", key="value")
    print(f"   返回: {result1}")

    # 2. 调用 process_data 计算平均值
    print("2. 数据处理 - 计算平均值:")
    numbers = [10, 20, 30, 40, 50]
    result2 = process_data(numbers, operation="avg")
    print(f"   输入: {numbers}")
    print(f"   结果: {result2}")

    # 3. 调用 process_data 计算总和
    print("3. 数据处理 - 计算总和:")
    result3 = process_data(numbers, operation="sum")
    print(f"   输入: {numbers}")
    print(f"   结果: {result3}")

    print("=" * 50)
    print("Demo 任务执行完成")
    print("=" * 50)

    return {
        "status": "success",
        "demo_result": result1,
        "avg_result": result2,
        "sum_result": result3
    }
`;

const formData = ref<NodeForm>({
  id: undefined,
  name: "",
  code: undefined,
  jobstore: "default",
  executor: "default",
  func: defaultCodeBlock,
  args: undefined,
  kwargs: undefined,
  coalesce: false,
  max_instances: 1,
  trigger: undefined,
  trigger_args: undefined,
  start_date: undefined,
  end_date: undefined,
});

const argsList = ref<string[]>([]);
const kwargsList = ref<{ key: string; value: string }[]>([]);

/** 间隔调度的单位（后端存储为「秒 分 时 天 周」五段，前端只暴露一个数值 + 单位） */
type IntervalUnit = "second" | "minute" | "hour" | "day";

const intervalUnitOptions: Array<{ label: string; value: IntervalUnit }> = [
  { label: "秒", value: "second" },
  { label: "分钟", value: "minute" },
  { label: "小时", value: "hour" },
  { label: "天", value: "day" },
];
const intervalUnitField: Record<IntervalUnit, number> = {
  second: 0,
  minute: 1,
  hour: 2,
  day: 3,
};
const intervalValue = ref(30);
const intervalUnit = ref<IntervalUnit>("minute");

/** 从历史五段参数还原为「数值 + 单位」，用于编辑回填 */
function parseIntervalArgs(args?: string): { value: number; unit: IntervalUnit } {
  const raw = (args || "").trim();
  if (!raw) return { value: 30, unit: "minute" };
  const parts = raw.split(/\s+/).map((part) => (part === "*" ? 0 : Number(part)));
  if (parts.length !== 5 || parts.some((part) => !Number.isFinite(part))) {
    return { value: 30, unit: "minute" };
  }
  const candidates: Array<[number, IntervalUnit]> = [
    [parts[0] ?? 0, "second"],
    [parts[1] ?? 0, "minute"],
    [parts[2] ?? 0, "hour"],
    [parts[3] ?? 0, "day"],
  ];
  const hit = candidates.find(([value]) => value > 0);
  if (hit) return { value: hit[0], unit: hit[1] };
  if ((parts[4] ?? 0) > 0) return { value: (parts[4] ?? 0) * 7, unit: "day" };
  return { value: 30, unit: "minute" };
}

function syncIntervalFromArgs(args?: string) {
  const parsed = parseIntervalArgs(args);
  intervalValue.value = parsed.value;
  intervalUnit.value = parsed.unit;
}

/** 把「数值 + 单位」写回 trigger_args；只在用户改动时调用，编辑回填不重写原值 */
function applyIntervalArgs() {
  if (formData.value.trigger !== "interval") return;
  const value = Math.min(9999, Math.max(1, Math.round(Number(intervalValue.value) || 1)));
  intervalValue.value = value;
  const parts = [0, 0, 0, 0, 0];
  parts[intervalUnitField[intervalUnit.value]] = value;
  formData.value.trigger_args = parts.join(" ");
  dataFormRef.value?.clearValidate("trigger_args");
}

const dialogVisible = reactive({
  title: "",
  visible: false,
  type: "create" as "create" | "update" | "detail",
});

function validateEndDate(_: unknown, value: string | undefined, callback: (error?: Error) => void) {
  if (value && formData.value.start_date && value < formData.value.start_date) {
    callback(new Error("结束时间不能早于开始时间"));
    return;
  }
  callback();
}

const rules: FormRules = {
  name: [{ required: true, message: "请输入节点名称", trigger: "blur" }],
  code: [
    { required: true, message: "请输入节点编码", trigger: "blur" },
    {
      pattern: /^[A-Za-z][A-Za-z0-9_]*$/,
      message: "节点编码必须以字母开头，仅允许字母、数字、下划线",
      trigger: "blur",
    },
  ],
  trigger_args: [{ required: true, message: "请设置执行计划参数", trigger: "change" }],
  end_date: [{ validator: validateEndDate, trigger: "change" }],
};

/** 执行计划参数的表单标签随触发方式变化 */
const planArgsLabel = computed(() => {
  switch (formData.value.trigger) {
    case "cron":
      return "Cron 表达式";
    case "interval":
      return "间隔时间";
    case "date":
      return "执行时间";
    default:
      return "计划参数";
  }
});

/** Cron / 间隔计划才支持设置起止时间 */
const isRangePlan = computed(
  () => formData.value.trigger === "cron" || formData.value.trigger === "interval"
);

const initialFormData: Partial<NodeForm> = {
  id: undefined,
  name: "",
  code: undefined,
  jobstore: "default",
  executor: "default",
  func: "",
  args: undefined,
  kwargs: undefined,
  coalesce: false,
  max_instances: 5,
  trigger: undefined,
  trigger_args: undefined,
  start_date: undefined,
  end_date: undefined,
};

async function resetForm() {
  dataFormRef.value?.resetFields();
  dataFormRef.value?.clearValidate();
  Object.assign(formData.value, initialFormData);
  argsList.value = [];
  kwargsList.value = [];
  handlerMode.value = "builtin";
  selectedHandlerKey.value = "";
  handlerParams.value = {};
  intervalValue.value = 30;
  intervalUnit.value = "minute";
  openCron.value = false;
}

async function handleCloseDialog() {
  dialogVisible.visible = false;
  await resetForm();
}

async function handleAdd() {
  createLoading.value = true;
  try {
    await handleOpenDialog("create");
  } finally {
    createLoading.value = false;
  }
}

async function handleOpenDialog(type: "create" | "update", id?: number) {
  dialogVisible.type = type;
  await loadHandlers();
  resetForm();
  if (id) {
    const response = await NodeAPI.detailNode(id);
    dialogVisible.title = "修改节点";
    const data = response.data.data;
    Object.assign(formData.value, data);
    if (data.trigger === "interval") syncIntervalFromArgs(data.trigger_args);
    argsList.value = data.args ? data.args.split(",").map((v: string) => v.trim()) : [];
    kwargsList.value = data.kwargs
      ? Object.entries(JSON.parse(data.kwargs)).map(([key, value]) => ({
          key,
          value: String(value),
        }))
      : [];
    syncHandlerFromFunc(data.func);
  } else {
    dialogVisible.title = "新增节点";
    selectedHandlerKey.value = handlers.value[0]?.key || "";
    applyHandlerDefaults();
    pickHandler();
  }
  dialogVisible.visible = true;
}

function handleDialogOpened() {
  if (!codeExecEnabled.value) return;
  nextTick(() => {
    setTimeout(() => {
      codeEditorRef.value?.refresh?.();
    }, 100);
  });
}

async function handleSubmit() {
  dataFormRef.value?.validate(async (valid: boolean) => {
    if (valid) {
      submitLoading.value = true;
      const id = formData.value.id;
      const trig = formData.value.trigger;
      const kvList = kwargsList.value.filter((v) => v.key.trim());
      try {
        if (handlerMode.value === "builtin") {
          const spec = selectedHandler.value;
          if (!spec) {
            ElMessage.warning("请选择内置处理器");
            return;
          }
          const missing = spec.params
            .filter((param) => param.required)
            .filter(
              (param) =>
                handlerParams.value[param.name] === undefined ||
                handlerParams.value[param.name] === ""
            );
          if (missing.length) {
            ElMessage.warning(`请填写：${missing.map((item) => item.label).join("、")}`);
            return;
          }
          pickHandler();
        }
        // 显式组装：执行计划随节点定义一起保存，trigger 为空则不排程
        const submitData = {
          name: formData.value.name,
          code: formData.value.code || undefined,
          jobstore: formData.value.jobstore,
          executor: formData.value.executor,
          func: formData.value.func,
          coalesce: formData.value.coalesce,
          max_instances: formData.value.max_instances,
          args:
            handlerMode.value === "builtin"
              ? undefined
              : argsList.value.filter((v) => v.trim()).join(",") || undefined,
          kwargs:
            handlerMode.value === "builtin"
              ? Object.keys(handlerParams.value).length > 0
                ? JSON.stringify(handlerParams.value)
                : undefined
              : kvList.length > 0
                ? JSON.stringify(Object.fromEntries(kvList.map((v) => [v.key, v.value])))
                : undefined,
          trigger: trig || undefined,
          trigger_args: trig ? formData.value.trigger_args || undefined : undefined,
          start_date:
            trig === "cron" || trig === "interval"
              ? formData.value.start_date || undefined
              : undefined,
          end_date:
            trig === "cron" || trig === "interval"
              ? formData.value.end_date || undefined
              : undefined,
        };
        if (id) {
          await NodeAPI.updateNode(id, submitData);
        } else {
          await NodeAPI.createNode(submitData);
        }
        dialogVisible.visible = false;
        await resetForm();
        if (id) {
          await refreshUpdate();
        } else {
          await refreshCreate();
        }
      } catch (error: unknown) {
        if (import.meta.env.DEV) console.error(error);
      } finally {
        submitLoading.value = false;
      }
    }
  });
}

/** 用户切换执行计划类型时清空旧参数，避免 cron 表达式等残留到新控件 */
function handleTriggerChange(value?: string | number) {
  formData.value.trigger_args = undefined;
  dataFormRef.value?.clearValidate("trigger_args");
  if (value === "interval") applyIntervalArgs();
}

watch(openCron, (val) => {
  if (val) cronTempValue.value = formData.value.trigger_args || "";
});

defineExpose({ refreshData });
</script>

<style scoped lang="scss">
.node-form {
  :deep(.el-form-item) {
    margin-bottom: 16px;
  }

  :deep(.el-form-item__content) {
    max-width: 100%;
  }

  :deep(.el-form-item__label) {
    white-space: nowrap;
  }
}

.node-form__section + .node-form__section {
  padding-top: 18px;
  margin-top: 2px;
  border-top: 1px dashed var(--el-border-color-lighter);
}

.node-form__section-title {
  display: flex;
  gap: 8px;
  align-items: center;
  margin: 0 0 14px;
  font-size: 14px;
  font-weight: 600;
  line-height: 1;
  color: var(--el-text-color-primary);

  &::before {
    width: 3px;
    height: 14px;
    content: "";
    background: var(--el-color-primary);
    border-radius: 2px;
  }
}

.node-form__field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
}

.node-form__list-row {
  display: flex;
  gap: 8px;
  align-items: center;
  width: 100%;

  :deep(.el-input) {
    flex: 1;
    min-width: 0;
  }
}

.node-form__interval {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  width: 100%;
}

.node-form__interval-value {
  flex: none;
  width: 110px;
}

.node-form__interval-unit {
  flex: none;
  width: 90px;
}

.node-form__interval-hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.node-form__hint {
  font-size: 12px;
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

.node-form__hint--block {
  display: block;
  padding-left: 100px;
  margin: 0;
}

.node-form__code {
  padding: 12px;
  margin: 0;
  overflow: auto;
  font-family: var(--fa-font-mono);
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  background: var(--el-fill-color-light);
  border-radius: 8px;
}

@media (width <= 640px) {
  .node-form__section + .node-form__section {
    padding-top: 14px;
  }
}

.cronjob-card {
  border-radius: 12px;
}
.cronjob-card :deep(.el-card__header) {
  padding: 12px 14px;
}
.cronjob-card :deep(.el-card__body) {
  padding: 12px 14px;
}
.cronjob-card :deep(.el-card__footer) {
  padding: 9px 14px;
}
.cronjob-card__head {
  display: flex;
  gap: 9px;
  align-items: center;
  min-width: 0;
}
.cronjob-card__identity {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}
.cronjob-card__identity strong {
  overflow: hidden;
  font-size: 13px;
  color: var(--fa-text-1);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.cronjob-card__identity span {
  overflow: hidden;
  font-family: var(--fa-font-mono);
  font-size: 9px;
  color: var(--fa-text-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.cronjob-card__plan {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 9px 10px;
  margin-bottom: 10px;
  background: var(--fa-surface-2);
  border-radius: 8px;
}
.cronjob-card__plan span,
.cronjob-card__grid span {
  font-size: 9px;
  color: var(--fa-text-3);
}
.cronjob-card__plan strong {
  overflow: hidden;
  font-size: 11px;
  color: var(--fa-text-1);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.cronjob-card__grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}
.cronjob-card__grid div {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}
.cronjob-card__grid strong {
  overflow: hidden;
  font-size: 10px;
  color: var(--fa-text-2);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.cronjob-card__last {
  display: flex;
  gap: 6px;
  align-items: center;
  padding-top: 9px;
  margin-top: 9px;
  overflow: hidden;
  border-top: 1px solid var(--fa-border-subtle);
}
.cronjob-card__last span {
  overflow: hidden;
  font-size: 9px;
  color: var(--fa-text-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.cronjob-card__actions {
  display: flex;
  gap: 6px;
  align-items: center;
  justify-content: space-between;
  white-space: nowrap;
}
.cronjob-card__actions :deep(.el-button) {
  padding: 0;
  margin-left: 0;
  font-size: 10px;
}
</style>
