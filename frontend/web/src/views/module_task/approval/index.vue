<template>
  <div class="fa-full-height approval-page">
    <FaTablePage
      v-model:columns="columns"
      :show-search-bar="false"
      :loading="loading"
      layout="refresh,size,fullscreen,columns"
      @refresh="refresh"
    >
      <template #subheader>
        <header class="approval-page__intro">
          <div class="approval-page__intro-main">
            <span class="approval-page__intro-icon" aria-hidden="true">
              <FaSvgIcon icon="ri:shield-check-line" />
            </span>
            <div class="approval-page__intro-text">
              <h1 class="approval-page__title">{{ t("approvalCenter.title") }}</h1>
              <p class="approval-page__subtitle">{{ t("approvalCenter.subtitle") }}</p>
            </div>
          </div>
          <ElButton type="primary" @click="openCreate">
            <FaSvgIcon icon="ri:add-line" class="approval-page__button-icon" />
            {{ t("approvalCenter.create") }}
          </ElButton>
        </header>
      </template>

      <template #header-left>
        <div class="approval-tabs" role="tablist" :aria-label="t('approvalCenter.tabsLabel')">
          <button
            v-for="tab in tabs"
            :key="tab.name"
            type="button"
            role="tab"
            class="approval-tabs__item"
            :class="{ 'approval-tabs__item--active': activeTab === tab.name }"
            :aria-selected="activeTab === tab.name"
            @click="activeTab = tab.name"
          >
            {{ tab.label }}
            <span v-if="tab.count" class="approval-tabs__count">{{ tab.count }}</span>
          </button>
        </div>
      </template>

      <FaTable
        :data="list"
        :columns="columns"
        :loading="loading"
        :error="loadError"
        row-key="id"
        mobile-cards
        :empty-text="t('approvalCenter.empty')"
        :pagination="pagination"
        :pagination-options="paginationOptions"
        @retry="loadList"
        @pagination:size-change="handleSizeChange"
        @pagination:current-change="handleCurrentChange"
      >
        <template #empty>
          <div class="approval-empty">
            <FaEmptyState
              :show-detail="true"
              :title="t('approvalCenter.empty')"
              :description="t('approvalCenter.emptyDesc')"
            />
          </div>
        </template>
      </FaTable>
    </FaTablePage>

    <FaDialog
      v-model="createVisible"
      :title="t('approvalCenter.createDialogTitle')"
      width="min(560px, 94vw)"
      form-mode="create"
      :confirm-loading="submitting"
      @confirm="submitCreate"
      @cancel="createVisible = false"
    >
      <div class="approval-form-tip">
        <FaSvgIcon icon="ri:information-line" class="approval-form-tip__icon" />
        <span>{{ t("approvalCenter.createTip") }}</span>
      </div>

      <ElForm label-position="top">
        <ElFormItem :label="t('approvalCenter.form.templateType')">
          <ElRadioGroup v-model="createForm.template_code" class="approval-form__radios">
            <ElRadioButton v-for="item in templates" :key="item.code" :value="item.code">
              {{ item.title }}
            </ElRadioButton>
          </ElRadioGroup>
          <p class="approval-hint">{{ templateDescription }}</p>
        </ElFormItem>

        <template v-if="createForm.template_code === 'permission_change'">
          <ElFormItem :label="t('approvalCenter.form.role')" required>
            <ElSelect
              v-model="createForm.role_ids"
              multiple
              filterable
              :placeholder="t('approvalCenter.form.rolePlaceholder')"
              class="w-full"
            >
              <ElOption
                v-for="item in options.roles"
                :key="item.id"
                :label="optionLabel(item)"
                :value="item.id"
              />
            </ElSelect>
          </ElFormItem>
        </template>

        <template v-else-if="createForm.template_code === 'sensitive_operation'">
          <ElFormItem :label="t('approvalCenter.form.actionType')" required>
            <ElRadioGroup v-model="createForm.action_code" class="approval-form__radios">
              <ElRadioButton value="user_export">
                {{ t("approvalCenter.form.userExport") }}
              </ElRadioButton>
              <ElRadioButton value="force_offline">
                {{ t("approvalCenter.form.forceOffline") }}
              </ElRadioButton>
            </ElRadioGroup>
          </ElFormItem>
          <ElFormItem
            v-if="createForm.action_code === 'force_offline'"
            :label="t('approvalCenter.form.targetUser')"
            required
          >
            <ElSelect
              v-model="createForm.user_id"
              filterable
              :placeholder="t('approvalCenter.form.targetUserPlaceholder')"
              class="w-full"
            >
              <ElOption
                v-for="item in options.users"
                :key="item.id"
                :label="optionLabel(item)"
                :value="item.id"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem v-else :label="t('approvalCenter.form.keyword')">
            <ElInput
              v-model="createForm.keyword"
              clearable
              :placeholder="t('approvalCenter.form.keywordPlaceholder')"
            />
          </ElFormItem>
        </template>

        <template v-else>
          <ElFormItem :label="t('approvalCenter.form.targetType')" required>
            <ElRadioGroup v-model="createForm.target_type" class="approval-form__radios">
              <ElRadioButton value="orchestration">
                {{ t("approvalCenter.form.orchestration") }}
              </ElRadioButton>
              <ElRadioButton value="cron_node">
                {{ t("approvalCenter.form.cronNode") }}
              </ElRadioButton>
            </ElRadioGroup>
          </ElFormItem>
          <ElFormItem :label="t('approvalCenter.form.target')" required>
            <ElSelect
              v-model="createForm.target_id"
              filterable
              :placeholder="t('approvalCenter.form.targetPlaceholder')"
              class="w-full"
            >
              <ElOption
                v-for="item in targetOptions"
                :key="item.id"
                :label="item.name"
                :value="item.id"
              />
            </ElSelect>
          </ElFormItem>
        </template>

        <ElFormItem :label="t('approvalCenter.form.reason')" required>
          <ElInput
            v-model="createForm.reason"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-word-limit
            :placeholder="t('approvalCenter.form.reasonPlaceholder')"
          />
        </ElFormItem>
      </ElForm>
    </FaDialog>

    <FaDialog
      v-model="detailVisible"
      :title="t('approvalCenter.detail.title')"
      width="min(760px, 94vw)"
      form-mode="detail"
      @close="detailVisible = false"
    >
      <div v-if="detail" v-loading="detailLoading" class="approval-detail">
        <section class="approval-detail__hero">
          <div class="approval-detail__hero-copy">
            <span class="approval-detail__type">{{ templateName(detail.template_code) }}</span>
            <h3 class="approval-detail__title">{{ detail.title }}</h3>
            <p v-if="detail.summary" class="approval-detail__summary">{{ detail.summary }}</p>
          </div>
          <FaStatusTag
            :type="approvalStatusTagType(detail.status)"
            :label="statusLabel(detail.status)"
            size="small"
          />
        </section>

        <dl class="approval-detail__facts">
          <div class="approval-detail__fact">
            <dt>{{ t("approvalCenter.detail.applicant") }}</dt>
            <dd>{{ detail.applicant_name || "-" }}</dd>
          </div>
          <div class="approval-detail__fact">
            <dt>{{ t("approvalCenter.detail.submitTime") }}</dt>
            <dd>{{ formatDateTime(detail.created_time) }}</dd>
          </div>
          <div class="approval-detail__fact">
            <dt>{{ t("approvalCenter.detail.currentProgress") }}</dt>
            <dd>{{ detail.current_step }} / {{ detail.total_steps }}</dd>
          </div>
        </dl>

        <section class="approval-section">
          <h4 class="approval-section__title">{{ t("approvalCenter.detail.content") }}</h4>
          <dl class="approval-payload-fields">
            <div
              v-for="field in payloadFieldList"
              :key="field.label"
              class="approval-payload-field"
            >
              <dt>{{ field.label }}</dt>
              <dd>{{ field.value }}</dd>
            </div>
          </dl>
          <details class="approval-raw">
            <summary class="approval-raw__summary">
              {{ t("approvalCenter.detail.rawData") }}
            </summary>
            <pre class="approval-payload">{{ rawPayload }}</pre>
          </details>
        </section>

        <section class="approval-section">
          <h4 class="approval-section__title">{{ t("approvalCenter.detail.steps") }}</h4>
          <div v-if="detail.steps.length" class="approval-steps">
            <div
              v-for="step in detail.steps"
              :key="step.id"
              class="approval-step-card"
              :class="{
                'approval-step-card--current':
                  detail.status === 'pending' && step.step_no === detail.current_step,
              }"
            >
              <div class="approval-step-card__head">
                <span class="approval-step-card__index">{{ step.step_no }}</span>
                <div class="approval-step-card__heading">
                  <strong class="approval-step-card__title">{{ step.title }}</strong>
                  <span class="approval-step-card__candidates">
                    {{
                      t("approvalCenter.detail.candidateCount", {
                        count: step.candidate_ids.length,
                      })
                    }}
                  </span>
                </div>
                <FaStatusTag
                  :type="approvalStatusTagType(step.status)"
                  :label="statusLabel(step.status)"
                  size="small"
                />
              </div>
              <p v-if="step.handler_name || step.handled_time" class="approval-step-card__handler">
                <template v-if="step.handler_name">
                  {{ t("approvalCenter.detail.handler", { name: step.handler_name }) }}
                </template>
                <template v-if="step.handler_name && step.handled_time"> · </template>
                <template v-if="step.handled_time">
                  {{ formatDateTime(step.handled_time) }}
                </template>
              </p>
              <blockquote v-if="step.comment" class="approval-step-card__comment">
                <FaSvgIcon icon="ri:chat-quote-line" class="approval-step-card__comment-icon" />
                <span>{{ step.comment }}</span>
              </blockquote>
            </div>
          </div>
          <p v-else class="approval-empty">{{ t("approvalCenter.detail.noSteps") }}</p>
        </section>

        <section class="approval-section">
          <h4 class="approval-section__title">{{ t("approvalCenter.detail.events") }}</h4>
          <ol v-if="detail.events.length" class="approval-timeline">
            <li v-for="event in detail.events" :key="event.id" class="approval-timeline__item">
              <span class="approval-timeline__dot" aria-hidden="true"></span>
              <div class="approval-timeline__body">
                <div class="approval-timeline__head">
                  <span class="approval-timeline__name">{{ eventLabel(event.event) }}</span>
                  <time class="approval-timeline__time">
                    {{ formatDateTime(event.created_time) }}
                  </time>
                </div>
                <p class="approval-timeline__operator">
                  {{ event.operator_name || t("approvalCenter.detail.system") }}
                </p>
                <p v-if="event.comment" class="approval-timeline__comment">{{ event.comment }}</p>
              </div>
            </li>
          </ol>
          <p v-else class="approval-empty">{{ t("approvalCenter.detail.noEvents") }}</p>
        </section>
      </div>

      <template #footer>
        <div class="approval-detail__footer">
          <ElButton @click="detailVisible = false">{{ t("approvalCenter.close") }}</ElButton>
          <ElButton
            v-for="action in detailActions"
            :key="action.key"
            :type="detailActionButtonType(action)"
            :plain="isQuietDetailAction(action)"
            :disabled="action.disabled"
            @click="action.run()"
          >
            {{ action.label }}
          </ElButton>
        </div>
      </template>
    </FaDialog>
  </div>
</template>

<script setup lang="ts">
import { computed, h, onMounted, reactive, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { ElButton, ElMessage, ElMessageBox } from "element-plus";
import { formatDateTime, type TableOperationAction } from "@utils";
import type { TableError } from "@utils/table";
import type { ColumnOption } from "@/types/component";
import FaStatusTag from "@/components/display/fa-status-tag/index.vue";
import { useAuth } from "@/hooks/core/useAuth";
import ApprovalAPI, {
  type ApprovalOptions,
  type ApprovalRecord,
  type ApprovalTemplate,
} from "@/api/module_task/approval";
import { approvalStatusTagType, approvalStatusText, canManageApproval } from "./approval-state";

defineOptions({ name: "Approval" });

type TabName = "mine" | "pending" | "handled" | "all";
type DetailField = { label: string; value: string };
type ApprovalButtonType = "primary" | "success" | "warning" | "danger" | "info";

interface ApprovalTab {
  name: TabName;
  label: string;
  count?: number;
}

const { t, te, locale } = useI18n();
const { hasAuth } = useAuth();
const canManage = computed(() => canManageApproval(hasAuth));

const activeTab = ref<TabName>("mine");
const templates = ref<ApprovalTemplate[]>([]);
const list = ref<ApprovalRecord[]>([]);
const total = ref(0);
const pageNo = ref(1);
const pageSize = ref(10);
const loading = ref(false);
const loadError = ref<TableError | null>(null);
const pendingCount = ref(0);
const detailVisible = ref(false);
const detail = ref<ApprovalRecord | null>(null);
const detailLoading = ref(false);
const createVisible = ref(false);
const submitting = ref(false);
const retryingId = ref<number | null>(null);
const downloadingId = ref<number | null>(null);
const columns = ref<ColumnOption<ApprovalRecord>[]>([]);
const paginationOptions = { pageSizes: [10, 20, 50] };

const emptyOptions = (): ApprovalOptions => ({
  roles: [],
  users: [],
  orchestrations: [],
  nodes: [],
});
const options = ref<ApprovalOptions>(emptyOptions());
const optionsLoaded = ref(false);

const createForm = reactive({
  template_code: "permission_change",
  role_ids: [] as number[],
  reason: "",
  action_code: "user_export",
  user_id: undefined as number | undefined,
  keyword: "",
  target_type: "orchestration",
  target_id: undefined as number | undefined,
});

const tabs = computed<ApprovalTab[]>(() => {
  const items: ApprovalTab[] = [
    { name: "mine", label: t("approvalCenter.tabs.mine") },
    {
      name: "pending",
      label: t("approvalCenter.tabs.pending"),
      count: pendingCount.value,
    },
    { name: "handled", label: t("approvalCenter.tabs.handled") },
  ];
  if (canManage.value) items.push({ name: "all", label: t("approvalCenter.tabs.all") });
  return items;
});

const templateDescription = computed(
  () => templates.value.find((item) => item.code === createForm.template_code)?.description || ""
);
const targetOptions = computed(() =>
  createForm.target_type === "orchestration" ? options.value.orchestrations : options.value.nodes
);
const pagination = computed(() =>
  total.value > 0 ? { current: pageNo.value, size: pageSize.value, total: total.value } : undefined
);
const detailActions = computed(() =>
  detail.value ? buildRowActions(detail.value).filter((action) => action.key !== "detail") : []
);
const payloadFieldList = computed<DetailField[]>(() =>
  detail.value ? buildPayloadFields(detail.value) : []
);
const rawPayload = computed(() => {
  if (!detail.value) return "{}";
  const visiblePayload = Object.fromEntries(
    Object.entries(detail.value.payload ?? {}).filter(([key]) => !key.startsWith("_"))
  );
  return JSON.stringify(visiblePayload, null, 2);
});

function templateName(code: string): string {
  return templates.value.find((item) => item.code === code)?.title || code;
}

function optionLabel(item: { name: string; code?: string | null }): string {
  return item.code ? `${item.name}（${item.code}）` : item.name;
}

function approvalOptionName(
  items: Array<{ id: number | string; name: string; code?: string | null }>,
  id: unknown
): string {
  const match = items.find((item) => String(item.id) === String(id));
  return match?.name || `#${String(id)}`;
}

function statusLabel(status: string): string {
  const key = `approvalCenter.status.${status}`;
  return te(key) ? t(key) : approvalStatusText(status);
}

function eventLabel(event: string): string {
  const key = `approvalCenter.events.${event}`;
  return te(key) ? t(key) : event;
}

function buildRowActions(row: ApprovalRecord): TableOperationAction[] {
  const actions: TableOperationAction[] = [];
  if (activeTab.value === "pending" && row.status === "pending") {
    actions.push(
      {
        key: "approve",
        label: t("approvalCenter.actions.approve"),
        artType: "view",
        icon: "ri:check-line",
        tone: "success",
        run: () => {
          void handleApprove(row);
        },
      },
      {
        key: "reject",
        label: t("approvalCenter.actions.reject"),
        artType: "delete",
        icon: "ri:close-line",
        tone: "danger",
        run: () => {
          void handleReject(row);
        },
      }
    );
  }
  if (activeTab.value === "mine" && row.status === "pending") {
    actions.push({
      key: "cancel",
      label: t("approvalCenter.actions.cancel"),
      artType: "edit",
      tone: "warning",
      run: () => {
        void handleCancel(row);
      },
    });
  }
  if (canManage.value && ["executing", "execution_failed"].includes(row.status)) {
    actions.push({
      key: "retry",
      label: t("approvalCenter.actions.retry"),
      artType: "view",
      icon: "ri:refresh-line",
      tone: "primary",
      disabled: retryingId.value !== null,
      run: () => {
        void handleRetry(row);
      },
    });
  }
  if (canDownload(row)) {
    actions.push({
      key: "download",
      label: t("approvalCenter.actions.download"),
      artType: "view",
      icon: "ri:download-2-line",
      tone: "primary",
      disabled: downloadingId.value !== null,
      run: () => {
        void handleDownload(row);
      },
    });
  }
  actions.push({
    key: "detail",
    label: t("approvalCenter.actions.detail"),
    artType: "view",
    run: () => {
      void openDetail(row);
    },
  });
  return actions;
}

function actionButtonType(action: TableOperationAction): ApprovalButtonType {
  const toneMap: Record<string, ApprovalButtonType> = {
    primary: "primary",
    success: "success",
    warning: "warning",
    danger: "danger",
    info: "info",
  };
  return toneMap[action.tone || "primary"] || "primary";
}

function detailActionButtonType(action: TableOperationAction): ApprovalButtonType {
  return actionButtonType(action);
}

function isQuietDetailAction(action: TableOperationAction): boolean {
  return action.key === "reject" || action.key === "cancel";
}

function renderTitleCell(row: ApprovalRecord) {
  return h("div", { class: "approval-title-cell" }, [
    h("span", { class: "approval-title-cell__title" }, row.title),
    row.summary ? h("span", { class: "approval-title-cell__summary" }, row.summary) : null,
  ]);
}

function renderTypeCell(row: ApprovalRecord) {
  return h("span", { class: "approval-type" }, templateName(row.template_code));
}

function renderProgressCell(row: ApprovalRecord) {
  const totalSteps = row.total_steps || 0;
  const currentStep = Math.min(row.current_step || 0, totalSteps);
  const percent = totalSteps > 0 ? Math.round((currentStep / totalSteps) * 100) : 0;
  return h("div", { class: "approval-progress" }, [
    h("span", { class: "approval-progress__text" }, `${currentStep} / ${totalSteps}`),
    h("span", { class: "approval-progress__track", "aria-hidden": "true" }, [
      h("span", { class: "approval-progress__bar", style: { width: `${percent}%` } }),
    ]),
  ]);
}

function renderTimeCell(row: ApprovalRecord) {
  return h("span", { class: "approval-time" }, formatDateTime(row.created_time));
}

function renderRowActions(row: ApprovalRecord) {
  return h(
    "div",
    {
      class: "approval-row-actions",
      onClick: (event: MouseEvent) => event.stopPropagation(),
    },
    buildRowActions(row).map((action) =>
      h(
        ElButton,
        {
          key: action.key,
          link: true,
          size: "small",
          type: actionButtonType(action),
          disabled: action.disabled,
          class: "approval-row-actions__button",
          onClick: action.run,
        },
        () => action.label
      )
    )
  );
}

function buildColumns(): ColumnOption<ApprovalRecord>[] {
  return [
    {
      prop: "title",
      label: t("approvalCenter.columns.title"),
      minWidth: 230,
      formatter: (row: ApprovalRecord) => renderTitleCell(row),
    },
    {
      prop: "template_code",
      label: t("approvalCenter.columns.type"),
      width: 112,
      formatter: (row: ApprovalRecord) => renderTypeCell(row),
    },
    {
      prop: "applicant_name",
      label: t("approvalCenter.columns.applicant"),
      width: 100,
      showOverflowTooltip: true,
    },
    {
      prop: "status",
      label: t("approvalCenter.columns.status"),
      width: 100,
      formatter: (row: ApprovalRecord) =>
        h(FaStatusTag, {
          type: approvalStatusTagType(row.status),
          label: statusLabel(row.status),
          size: "small",
        }),
    },
    {
      prop: "progress",
      label: t("approvalCenter.columns.progress"),
      width: 112,
      formatter: (row: ApprovalRecord) => renderProgressCell(row),
    },
    {
      prop: "created_time",
      label: t("approvalCenter.columns.createdTime"),
      width: 184,
      formatter: (row: ApprovalRecord) => renderTimeCell(row),
    },
    {
      prop: "operation",
      label: t("approvalCenter.columns.operation"),
      width: 184,
      fixed: "right",
      align: "center",
      formatter: (row: ApprovalRecord) => renderRowActions(row),
    },
  ];
}

function rebuildColumns(): void {
  columns.value = buildColumns();
}

function loadErrorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : t("approvalCenter.loadFailed");
}

function canDownload(row: ApprovalRecord): boolean {
  return (
    row.status === "approved" &&
    row.template_code === "sensitive_operation" &&
    row.payload.action_code === "user_export"
  );
}

function buildPayloadFields(row: ApprovalRecord): DetailField[] {
  const payload = row.payload ?? {};
  const fields: DetailField[] = [];

  if (row.template_code === "permission_change") {
    const roleIds = Array.isArray(payload.role_ids) ? payload.role_ids : [];
    fields.push({
      label: t("approvalCenter.form.role"),
      value: roleIds.map((id) => approvalOptionName(options.value.roles, id)).join("、") || "-",
    });
  } else if (row.template_code === "sensitive_operation") {
    const actionCode = String(payload.action_code ?? "");
    fields.push({
      label: t("approvalCenter.form.actionType"),
      value:
        actionCode === "force_offline"
          ? t("approvalCenter.form.forceOffline")
          : actionCode === "user_export"
            ? t("approvalCenter.form.userExport")
            : actionCode || "-",
    });
    if (actionCode === "force_offline") {
      fields.push({
        label: t("approvalCenter.form.targetUser"),
        value:
          payload.user_id != null ? approvalOptionName(options.value.users, payload.user_id) : "-",
      });
    } else if (payload.keyword) {
      fields.push({
        label: t("approvalCenter.form.keyword"),
        value: String(payload.keyword),
      });
    }
  } else if (row.template_code === "task_publish") {
    const targetType = String(payload.target_type ?? "");
    fields.push({
      label: t("approvalCenter.form.targetType"),
      value:
        targetType === "orchestration"
          ? t("approvalCenter.form.orchestration")
          : targetType === "cron_node"
            ? t("approvalCenter.form.cronNode")
            : targetType || "-",
    });
    const targets =
      targetType === "orchestration" ? options.value.orchestrations : options.value.nodes;
    fields.push({
      label: t("approvalCenter.form.target"),
      value: payload.target_id != null ? approvalOptionName(targets, payload.target_id) : "-",
    });
  }

  fields.push({
    label: t("approvalCenter.form.reason"),
    value: String(payload.reason ?? "") || "-",
  });
  return fields;
}

async function loadTemplates(): Promise<void> {
  try {
    const res = await ApprovalAPI.templates();
    templates.value = res.data.data || [];
  } catch {
    // 请求层统一提示错误。
  }
}

async function loadOptions(reload = false): Promise<void> {
  if (optionsLoaded.value && !reload) return;
  try {
    const res = await ApprovalAPI.options();
    options.value = res.data.data || emptyOptions();
    optionsLoaded.value = true;
  } catch {
    // 选项只用于辅助填写和展示，失败不阻断审批列表。
  }
}

async function loadList(): Promise<void> {
  loading.value = true;
  loadError.value = null;
  try {
    const params = { page_no: pageNo.value, page_size: pageSize.value };
    const res =
      activeTab.value === "mine"
        ? await ApprovalAPI.my(params)
        : activeTab.value === "pending"
          ? await ApprovalAPI.pending(params)
          : activeTab.value === "handled"
            ? await ApprovalAPI.handled(params)
            : await ApprovalAPI.all(params);
    list.value = res.data.data?.items ?? [];
    total.value = res.data.data?.total ?? 0;
  } catch (error) {
    list.value = [];
    total.value = 0;
    loadError.value = {
      code: "APPROVAL_LIST_LOAD_FAILED",
      message: loadErrorMessage(error),
    };
  } finally {
    loading.value = false;
  }
}

async function loadCount(): Promise<void> {
  try {
    const res = await ApprovalAPI.count();
    pendingCount.value = res.data.data?.pending ?? 0;
  } catch {
    pendingCount.value = 0;
  }
}

async function refresh(): Promise<void> {
  await Promise.all([loadList(), loadCount()]);
}

function handleSizeChange(size: number): void {
  pageSize.value = size;
  pageNo.value = 1;
  void loadList();
}

function handleCurrentChange(page: number): void {
  pageNo.value = page;
  void loadList();
}

async function openDetail(row: ApprovalRecord): Promise<void> {
  detail.value = row;
  detailVisible.value = true;
  detailLoading.value = true;
  try {
    const res = await ApprovalAPI.detail(row.id);
    detail.value = res.data.data;
  } catch {
    // 请求层统一提示错误，保留当前列表行作为兜底。
  } finally {
    detailLoading.value = false;
  }
}

function resetCreateForm(): void {
  Object.assign(createForm, {
    template_code: "permission_change",
    role_ids: [],
    reason: "",
    action_code: "user_export",
    user_id: undefined,
    keyword: "",
    target_type: "orchestration",
    target_id: undefined,
  });
}

async function openCreate(): Promise<void> {
  resetCreateForm();
  createVisible.value = true;
  await loadOptions(true);
}

function buildPayload(): Record<string, unknown> | null {
  const reason = createForm.reason.trim();
  if (!reason) {
    ElMessage.warning(t("approvalCenter.messages.reasonRequired"));
    return null;
  }
  if (createForm.template_code === "permission_change") {
    if (!createForm.role_ids.length) {
      ElMessage.warning(t("approvalCenter.messages.roleRequired"));
      return null;
    }
    return { role_ids: [...createForm.role_ids], reason };
  }
  if (createForm.template_code === "sensitive_operation") {
    if (createForm.action_code === "force_offline") {
      if (!createForm.user_id) {
        ElMessage.warning(t("approvalCenter.messages.userRequired"));
        return null;
      }
      return { action_code: "force_offline", user_id: createForm.user_id, reason };
    }
    return {
      action_code: "user_export",
      reason,
      ...(createForm.keyword.trim() ? { keyword: createForm.keyword.trim() } : {}),
    };
  }
  if (!createForm.target_id) {
    ElMessage.warning(t("approvalCenter.messages.targetRequired"));
    return null;
  }
  return {
    target_type: createForm.target_type,
    target_id: createForm.target_id,
    reason,
  };
}

async function submitCreate(): Promise<void> {
  if (submitting.value) return;
  const payload = buildPayload();
  if (!payload) return;
  submitting.value = true;
  try {
    await ApprovalAPI.create({ template_code: createForm.template_code, payload });
    ElMessage.success(t("approvalCenter.messages.created"));
    createVisible.value = false;
    activeTab.value = "mine";
    pageNo.value = 1;
    await refresh();
  } catch {
    // 请求层统一提示错误。
  } finally {
    submitting.value = false;
  }
}

function closeDetailIfCurrent(row: ApprovalRecord): void {
  if (detailVisible.value && detail.value?.id === row.id) {
    detailVisible.value = false;
  }
}

async function handleApprove(row: ApprovalRecord): Promise<void> {
  try {
    const { value } = await ElMessageBox.prompt(
      t("approvalCenter.messages.approveConfirm"),
      t("approvalCenter.messages.approveTitle"),
      {
        confirmButtonText: t("approvalCenter.actions.approve"),
        cancelButtonText: t("common.cancel"),
        inputType: "textarea",
        inputPlaceholder: t("approvalCenter.messages.approvePlaceholder"),
      }
    );
    await ApprovalAPI.approve(row.id, (value || "").trim());
    ElMessage.success(t("approvalCenter.messages.approved"));
    closeDetailIfCurrent(row);
    await refresh();
  } catch {
    // 用户取消或请求层提示错误。
  }
}

async function handleReject(row: ApprovalRecord): Promise<void> {
  try {
    const { value } = await ElMessageBox.prompt(
      t("approvalCenter.messages.rejectPrompt"),
      t("approvalCenter.messages.rejectTitle"),
      {
        confirmButtonText: t("approvalCenter.actions.reject"),
        cancelButtonText: t("common.cancel"),
        inputType: "textarea",
        inputPlaceholder: t("approvalCenter.messages.rejectPlaceholder"),
        inputValidator: (input: string) =>
          (input && input.trim()) || t("approvalCenter.messages.rejectRequired"),
      }
    );
    await ApprovalAPI.reject(row.id, value.trim());
    ElMessage.success(t("approvalCenter.messages.rejected"));
    closeDetailIfCurrent(row);
    await refresh();
  } catch {
    // 用户取消或请求层提示错误。
  }
}

async function handleCancel(row: ApprovalRecord): Promise<void> {
  try {
    await ElMessageBox.confirm(
      t("approvalCenter.messages.cancelConfirm", { title: row.title }),
      t("approvalCenter.messages.cancelTitle"),
      { type: "warning" }
    );
    await ApprovalAPI.cancel(row.id);
    ElMessage.success(t("approvalCenter.messages.cancelled"));
    closeDetailIfCurrent(row);
    await refresh();
  } catch {
    // 用户取消或请求层提示错误。
  }
}

async function handleRetry(row: ApprovalRecord): Promise<void> {
  if (retryingId.value) return;
  try {
    await ElMessageBox.confirm(
      t("approvalCenter.messages.retryConfirm", { title: row.title }),
      t("approvalCenter.messages.retryTitle"),
      { type: "warning" }
    );
    retryingId.value = row.id;
    await ApprovalAPI.retry(row.id);
    ElMessage.success(t("approvalCenter.messages.retried"));
    closeDetailIfCurrent(row);
    await refresh();
  } catch {
    // 用户取消或请求层提示错误。
  } finally {
    retryingId.value = null;
  }
}

async function handleDownload(row: ApprovalRecord): Promise<void> {
  if (downloadingId.value) return;
  downloadingId.value = row.id;
  try {
    const res = await ApprovalAPI.download(row.id);
    const blob = (res as unknown as { data: Blob }).data;
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `approval-${row.id}.xlsx`;
    link.click();
    URL.revokeObjectURL(url);
  } catch {
    // 请求层统一提示错误。
  } finally {
    downloadingId.value = null;
  }
}

watch(activeTab, () => {
  pageNo.value = 1;
  void loadList();
});

watch(locale, rebuildColumns);

onMounted(() => {
  rebuildColumns();
  void loadTemplates();
  void loadOptions();
  void refresh();
});
</script>

<style scoped lang="scss">
.approval-page__intro {
  display: flex;
  flex-wrap: wrap;
  gap: var(--fa-space-4);
  align-items: center;
  justify-content: space-between;
  padding: var(--fa-space-1) 2px var(--fa-space-4);
}

.approval-page__intro-main {
  display: flex;
  gap: var(--fa-space-3);
  align-items: center;
  min-width: 0;
}

.approval-page__intro-icon {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  font-size: 20px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: var(--fa-radius-sm);
}

.approval-page__intro-text {
  min-width: 0;
}

.approval-page__title {
  margin: 0;
  font-size: var(--fa-font-lg);
  font-weight: 600;
  line-height: 1.4;
  color: var(--el-text-color-primary);
}

.approval-page__subtitle {
  margin: 4px 0 0;
  font-size: var(--fa-font-xs);
  line-height: 1.55;
  color: var(--el-text-color-secondary);
}

.approval-page__button-icon {
  margin-right: 4px;
}

.approval-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: var(--fa-space-1);
  align-items: center;
}

.approval-tabs__item {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 6px var(--fa-space-3);
  font: inherit;
  font-size: var(--fa-font-sm);
  font-weight: 500;
  line-height: 1.5;
  color: var(--el-text-color-regular);
  cursor: pointer;
  background: transparent;
  border: 0;
  border-radius: var(--fa-radius-sm);
  transition:
    color 0.15s ease,
    background-color 0.15s ease;
}

.approval-tabs__item:hover {
  color: var(--el-color-primary);
  background: var(--el-fill-color-light);
}

.approval-tabs__item:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 1px;
}

.approval-tabs__item--active {
  font-weight: 600;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 9%, transparent);
}

.approval-tabs__count {
  min-width: 18px;
  padding: 0 5px;
  font-size: 11px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  line-height: 18px;
  color: var(--el-color-white);
  text-align: center;
  background: var(--el-color-primary);
  border-radius: var(--fa-radius-pill);
}

.approval-empty {
  --fa-gray-500: var(--el-text-color-regular);
  --fa-gray-400: var(--el-text-color-secondary);

  padding: var(--fa-space-4) var(--fa-space-4) var(--fa-space-6);
}

.approval-form-tip {
  display: flex;
  gap: var(--fa-space-2);
  align-items: flex-start;
  padding: var(--fa-space-2) var(--fa-space-3);
  margin-bottom: var(--fa-space-4);
  font-size: var(--fa-font-xs);
  line-height: 1.65;
  color: var(--el-text-color-regular);
  background: var(--el-fill-color-light);
  border-radius: var(--fa-radius-sm);
}

.approval-form-tip__icon {
  flex-shrink: 0;
  margin-top: 2px;
  font-size: var(--fa-font-sm);
  color: var(--el-color-primary);
}

.approval-form__radios {
  flex-wrap: wrap;
  row-gap: var(--fa-space-2);
}

.approval-hint {
  width: 100%;
  margin: var(--fa-space-1) 0 0;
  font-size: var(--fa-font-xs);
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

.approval-detail {
  display: flex;
  flex-direction: column;
  gap: var(--fa-space-4);
  max-height: 66vh;
  padding-right: 2px;
  overflow-y: auto;
}

.approval-detail > * {
  flex-shrink: 0;
}

.approval-detail__hero {
  display: flex;
  flex-wrap: wrap;
  gap: var(--fa-space-3);
  align-items: flex-start;
  justify-content: space-between;
}

.approval-detail__hero-copy {
  flex: 1 1 280px;
  min-width: 0;
}

.approval-detail__type {
  display: inline-block;
  padding: 1px var(--fa-space-2);
  font-size: var(--fa-font-xs);
  line-height: 1.7;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: var(--fa-radius-pill);
}

.approval-detail__title {
  margin: var(--fa-space-2) 0 0;
  font-size: var(--fa-font-xl);
  font-weight: 600;
  line-height: 1.45;
  color: var(--el-text-color-primary);
  overflow-wrap: anywhere;
}

.approval-detail__summary {
  margin: var(--fa-space-1) 0 0;
  font-size: var(--fa-font-sm);
  line-height: 1.65;
  color: var(--el-text-color-secondary);
}

.approval-detail__facts {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--fa-space-1);
  padding: var(--fa-space-3) var(--fa-space-4);
  margin: 0;
  background: var(--el-fill-color-light);
  border-radius: var(--fa-radius-sm);
}

.approval-detail__fact {
  min-width: 0;
}

.approval-detail__fact dt {
  margin: 0 0 4px;
  font-size: var(--fa-font-xs);
  color: var(--el-text-color-secondary);
}

.approval-detail__fact dd {
  margin: 0;
  font-size: var(--fa-font-sm);
  font-weight: 500;
  color: var(--el-text-color-primary);
  overflow-wrap: anywhere;
}

.approval-section {
  display: flex;
  flex-direction: column;
  gap: var(--fa-space-3);
}

.approval-section__title {
  margin: 0;
  font-size: var(--fa-font-sm);
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.approval-payload-fields {
  display: flex;
  flex-direction: column;
  gap: 0;
  margin: 0;
  overflow: hidden;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: var(--fa-radius-sm);
}

.approval-payload-field {
  display: grid;
  grid-template-columns: 112px minmax(0, 1fr);
  gap: var(--fa-space-3);
  padding: var(--fa-space-2) var(--fa-space-3);
}

.approval-payload-field + .approval-payload-field {
  border-top: 1px solid var(--el-border-color-extra-light);
}

.approval-payload-field dt {
  font-size: var(--fa-font-xs);
  line-height: 1.7;
  color: var(--el-text-color-secondary);
}

.approval-payload-field dd {
  margin: 0;
  font-size: var(--fa-font-sm);
  line-height: 1.65;
  color: var(--el-text-color-regular);
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.approval-raw {
  width: 100%;
}

.approval-raw__summary {
  width: fit-content;
  padding: 2px 0;
  font-size: var(--fa-font-xs);
  color: var(--el-text-color-secondary);
  cursor: pointer;
  user-select: none;
  list-style: none;
}

.approval-raw__summary::before {
  display: inline-block;
  width: 14px;
  color: var(--el-text-color-secondary);
  content: "▸";
  transition: transform 0.15s ease;
}

.approval-raw[open] .approval-raw__summary::before {
  transform: rotate(90deg);
}

.approval-raw__summary:hover {
  color: var(--el-color-primary);
}

.approval-raw__summary:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
  border-radius: 4px;
}

.approval-payload {
  padding: var(--fa-space-3);
  margin: var(--fa-space-2) 0 0;
  overflow-x: auto;
  font-size: var(--fa-font-xs);
  line-height: 1.6;
  color: var(--el-text-color-regular);
  background: var(--el-fill-color-light);
  border-radius: var(--fa-radius-sm);
}

.approval-steps {
  display: flex;
  flex-direction: column;
  gap: var(--fa-space-2);
}

.approval-step-card {
  display: flex;
  flex-direction: column;
  gap: var(--fa-space-2);
  padding: var(--fa-space-3);
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: var(--fa-radius-sm);
}

.approval-step-card--current {
  background: color-mix(in srgb, var(--el-color-primary) 5%, var(--el-bg-color));
  border-color: color-mix(in srgb, var(--el-color-primary) 30%, var(--el-border-color-lighter));
}

.approval-step-card__head {
  display: flex;
  gap: var(--fa-space-3);
  align-items: center;
}

.approval-step-card__index {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  font-size: 11px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--el-text-color-regular);
  background: var(--el-fill-color-light);
  border-radius: 50%;
}

.approval-step-card--current .approval-step-card__index {
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 12%, transparent);
}

.approval-step-card__heading {
  display: flex;
  flex: 1;
  flex-wrap: wrap;
  gap: var(--fa-space-2);
  align-items: baseline;
  min-width: 0;
}

.approval-step-card__title {
  font-size: var(--fa-font-sm);
  font-weight: 600;
  line-height: 1.5;
  color: var(--el-text-color-primary);
  overflow-wrap: anywhere;
}

.approval-step-card__candidates {
  font-size: var(--fa-font-xs);
  color: var(--el-text-color-secondary);
}

.approval-step-card__handler {
  margin: 0 0 0 34px;
  font-size: var(--fa-font-xs);
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

.approval-step-card__comment {
  display: flex;
  gap: var(--fa-space-2);
  align-items: flex-start;
  padding: var(--fa-space-2) var(--fa-space-3);
  margin: 0 0 0 34px;
  font-size: var(--fa-font-xs);
  line-height: 1.65;
  color: var(--el-text-color-regular);
  background: var(--el-fill-color-light);
  border-left: 2px solid var(--el-border-color);
  border-radius: 0 var(--fa-radius-sm) var(--fa-radius-sm) 0;
}

.approval-step-card__comment-icon {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--el-text-color-secondary);
}

.approval-timeline {
  display: flex;
  flex-direction: column;
  gap: var(--fa-space-4);
  padding: 0;
  margin: 0;
  list-style: none;
}

.approval-timeline__item {
  position: relative;
  display: flex;
  gap: var(--fa-space-3);
  align-items: flex-start;
}

.approval-timeline__item:not(:last-child)::before {
  position: absolute;
  top: 12px;
  bottom: calc(-1 * var(--fa-space-4));
  left: 3px;
  width: 1px;
  content: "";
  background: var(--el-border-color-lighter);
}

.approval-timeline__dot {
  z-index: 1;
  flex-shrink: 0;
  width: 7px;
  height: 7px;
  margin-top: 6px;
  background: var(--el-color-primary);
  border-radius: 50%;
  box-shadow: 0 0 0 3px var(--el-bg-color);
}

.approval-timeline__body {
  flex: 1;
  min-width: 0;
}

.approval-timeline__head {
  display: flex;
  flex-wrap: wrap;
  gap: var(--fa-space-2);
  align-items: baseline;
  justify-content: space-between;
}

.approval-timeline__name {
  font-size: var(--fa-font-sm);
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.approval-timeline__time {
  font-size: var(--fa-font-xs);
  font-variant-numeric: tabular-nums;
  color: var(--el-text-color-secondary);
}

.approval-timeline__operator {
  margin: 3px 0 0;
  font-size: var(--fa-font-xs);
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

.approval-timeline__comment {
  padding: var(--fa-space-2) var(--fa-space-3);
  margin: var(--fa-space-2) 0 0;
  font-size: var(--fa-font-xs);
  line-height: 1.65;
  color: var(--el-text-color-regular);
  overflow-wrap: anywhere;
  white-space: pre-wrap;
  background: var(--el-fill-color-light);
  border-radius: var(--fa-radius-sm);
}

.approval-empty {
  margin: 0;
  font-size: var(--fa-font-sm);
  color: var(--el-text-color-secondary);
}

.approval-detail__footer {
  display: flex;
  flex-wrap: wrap;
  gap: var(--fa-space-2);
  align-items: center;
  justify-content: flex-end;
}

@media (width <= 640px) {
  .approval-page__intro {
    align-items: flex-start;
    padding-bottom: var(--fa-space-3);
  }

  .approval-detail__facts {
    grid-template-columns: 1fr;
    gap: var(--fa-space-2);
  }

  .approval-payload-field {
    grid-template-columns: 1fr;
    gap: 2px;
  }

  .approval-step-card__handler,
  .approval-step-card__comment {
    margin-left: 0;
  }
}
</style>

<!-- 表格单元格由脚本中的 h() 生成，不携带 scoped 属性，单独使用全局类名。 -->
<style lang="scss">
.approval-title-cell {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.approval-title-cell__title {
  overflow: hidden;
  text-overflow: ellipsis;
  font-weight: 500;
  color: var(--el-text-color-primary);
  white-space: nowrap;
}

.approval-title-cell__summary {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: var(--fa-font-xs);
  line-height: 1.5;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.approval-type {
  display: inline-block;
  max-width: 100%;
  padding: 1px var(--fa-space-2);
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: var(--fa-font-xs);
  line-height: 1.7;
  color: var(--el-text-color-regular);
  white-space: nowrap;
  background: var(--el-fill-color-light);
  border-radius: var(--fa-radius-pill);
}

.approval-progress {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.approval-progress__text {
  font-size: var(--fa-font-xs);
  font-variant-numeric: tabular-nums;
  line-height: 1.3;
  color: var(--el-text-color-secondary);
}

.approval-progress__track {
  display: block;
  width: 48px;
  height: 4px;
  overflow: hidden;
  background: var(--el-fill-color);
  border-radius: var(--fa-radius-pill);
}

.approval-progress__bar {
  display: block;
  height: 100%;
  background: var(--el-color-primary);
  border-radius: inherit;
}

.approval-row-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
  align-items: center;
  justify-content: center;
}

.approval-row-actions__button {
  margin-left: 0;
}

.approval-time {
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
</style>
