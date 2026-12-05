<template>
  <FaDialog
    v-model="visible"
    title="写入本地 · 生成计划"
    size="xl"
    body-class="p-0"
    @cancel="emit('cancel')"
  >
    <div v-loading="loading" class="gen-preflight">
      <template v-if="plan">
        <div class="gen-preflight__summary">
          <div class="gen-preflight__stat">
            <strong>{{ plan.files_new }}</strong>
            <span>新增文件</span>
          </div>
          <div class="gen-preflight__stat" :class="{ 'is-warn': plan.files_modify > 0 }">
            <strong>{{ plan.files_modify }}</strong>
            <span>覆盖文件</span>
          </div>
          <div class="gen-preflight__stat">
            <strong>{{ plan.menu_new }}</strong>
            <span>新增菜单/权限</span>
          </div>
          <div class="gen-preflight__stat" :class="{ 'is-error': plan.errors > 0 }">
            <strong>{{ plan.errors }}</strong>
            <span>阻塞项</span>
          </div>
          <div class="gen-preflight__stat" :class="{ 'is-warn': plan.warnings > 0 }">
            <strong>{{ plan.warnings }}</strong>
            <span>警告项</span>
          </div>
        </div>

        <ElAlert
          v-if="!plan.write_enabled"
          class="mb-3"
          type="error"
          :closable="false"
          show-icon
          title="当前环境已关闭「写入本地」，请使用下载代码或联系管理员"
        />
        <ElAlert
          v-else-if="plan.errors === 0"
          class="mb-3"
          type="success"
          :closable="false"
          show-icon
          :title="
            plan.warnings
              ? `预检通过，有 ${plan.warnings} 项提示需要确认`
              : '预检通过，可以写入本地'
          "
        />

        <div v-if="checks.length" class="gen-preflight__checks">
          <ElAlert
            v-for="check in checks"
            :key="`${check.level}-${check.code}-${check.message}`"
            :type="
              check.level === 'error' ? 'error' : check.level === 'warning' ? 'warning' : 'info'
            "
            :closable="false"
            show-icon
            :title="check.message"
          />
        </div>

        <div class="gen-preflight__columns">
          <section class="gen-preflight__section">
            <div class="gen-preflight__section-head">
              <span>文件计划</span>
              <span>{{ plan.files.length }} 个</span>
            </div>
            <ElScrollbar max-height="220px">
              <div v-for="file in plan.files" :key="file.path" class="gen-preflight__row">
                <span class="gen-preflight__name" :title="file.path">{{ file.path }}</span>
                <ElTag
                  :type="file.status === 'new' ? 'success' : 'warning'"
                  size="small"
                  effect="plain"
                >
                  {{ file.status === "new" ? "新增" : "覆盖" }}
                </ElTag>
              </div>
              <div v-if="!plan.files.length" class="gen-preflight__empty">无文件计划</div>
            </ElScrollbar>
          </section>

          <section class="gen-preflight__section">
            <div class="gen-preflight__section-head">
              <span>菜单计划</span>
              <span>{{ plan.menus.length }} 项</span>
            </div>
            <ElScrollbar max-height="220px">
              <div
                v-for="menu in plan.menus"
                :key="`${menu.kind}-${menu.name}`"
                class="gen-preflight__row"
              >
                <span class="gen-preflight__name" :title="menu.name">{{ menu.name }}</span>
                <ElTag
                  :type="menu.status === 'new' ? 'success' : 'info'"
                  size="small"
                  effect="plain"
                >
                  {{ menu.status === "new" ? "新增" : "已存在" }}
                </ElTag>
              </div>
              <div v-if="!plan.menus.length" class="gen-preflight__empty">无菜单计划</div>
            </ElScrollbar>
          </section>
        </div>

        <div v-if="plan.files_modify" class="gen-preflight__footnote">
          写入会覆盖 {{ plan.files_modify }} 个已存在文件，请确认这些文件没有被手工修改。
        </div>
      </template>
      <FaEmptyState v-else-if="!loading" title="无法获取生成计划" compact />
    </div>

    <template #footer>
      <div class="fa-dialog-footer">
        <ElButton @click="emit('cancel')">取消</ElButton>
        <ElButton
          v-hasPerm="['module_generator:gencode:code']"
          type="primary"
          :disabled="!plan?.can_write || loading"
          :loading="confirmLoading"
          @click="emit('confirm')"
        >
          确认写入本地
        </ElButton>
      </div>
    </template>
  </FaDialog>
</template>

<script setup lang="ts">
import type { GenPreflightSchema } from "@/api/module_generator/gencode";
import FaDialog from "@/components/modal/fa-dialog/index.vue";

defineOptions({ name: "GenPreflightDialog" });

const visible = defineModel<boolean>({ required: true });

const props = withDefaults(
  defineProps<{
    plan: GenPreflightSchema | null;
    loading?: boolean;
    confirmLoading?: boolean;
  }>(),
  { loading: false, confirmLoading: false }
);

const emit = defineEmits<{ cancel: []; confirm: [] }>();

const checks = computed(() => (props.plan?.checks ?? []).filter((check) => check.level !== "info"));
</script>

<style scoped lang="scss">
.gen-preflight {
  min-height: 200px;
  padding: 16px 20px;
}

.gen-preflight__summary {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 16px;
}

.gen-preflight__stat {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 10px 12px;
  background: var(--el-fill-color-light);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;

  strong {
    font-size: 20px;
    font-weight: 650;
    color: var(--el-text-color-primary);
  }

  span {
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }

  &.is-warn strong {
    color: var(--el-color-warning);
  }

  &.is-error strong {
    color: var(--el-color-danger);
  }
}

.gen-preflight__checks {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 12px;
}

.gen-preflight__columns {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
  gap: 16px;
}

.gen-preflight__section {
  min-width: 0;
  overflow: hidden;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}

.gen-preflight__section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color-light);
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.gen-preflight__row {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  padding: 7px 12px;
  border-bottom: 1px solid var(--el-border-color-lighter);

  &:last-child {
    border-bottom: 0;
  }
}

.gen-preflight__name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  font-family: var(--fa-font-mono);
  font-size: 12px;
  color: var(--el-text-color-regular);
  white-space: nowrap;
}

.gen-preflight__empty {
  padding: 20px 12px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  text-align: center;
}

.gen-preflight__footnote {
  padding-top: 12px;
  font-size: 12px;
  color: var(--el-color-warning);
}

@media (width <= 768px) {
  .gen-preflight__summary {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .gen-preflight__columns {
    grid-template-columns: 1fr;
  }
}
</style>
