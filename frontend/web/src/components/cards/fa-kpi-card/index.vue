<template>
  <div class="monitor-kpi" :class="level ? `is-${level}` : ''">
    <div class="monitor-kpi__head">
      <span class="monitor-kpi__icon"><FaSvgIcon :icon="icon" /></span>
      <span>{{ label }}</span>
      <span v-if="stateText" class="monitor-kpi__state">{{ stateText }}</span>
    </div>
    <div class="monitor-kpi__value">
      {{ value }}<small v-if="suffix">{{ suffix }}</small>
    </div>
    <ElProgress
      v-if="percent !== undefined && percent !== null"
      :percentage="percent"
      :status="progressStatus"
      :stroke-width="6"
      :show-text="false"
    />
    <div class="monitor-kpi__foot">
      <span>{{ detail }}</span>
      <span class="truncate">{{ note }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: "FaKpiCard" });

withDefaults(
  defineProps<{
    label: string;
    value?: string | number;
    suffix?: string;
    icon?: string;
    detail?: string;
    note?: string;
    level?: "" | "primary" | "success" | "warning" | "danger";
    stateText?: string;
    percent?: number;
    progressStatus?: "" | "success" | "exception" | "warning";
  }>(),
  {
    value: "—",
    suffix: "",
    icon: "ri:line-chart-line",
    detail: "",
    note: "",
    level: "",
    stateText: "",
    progressStatus: "",
  }
);
</script>

<style scoped lang="scss">
.monitor-kpi {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
  padding: 16px;
  background: var(--default-box-color);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 12px;
}

.monitor-kpi__head {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 13px;
  color: var(--fa-text-2);
}

.monitor-kpi__icon {
  display: inline-flex;
  font-size: 16px;
  color: var(--el-color-primary);
}

.monitor-kpi__state {
  margin-left: auto;
  font-size: 12px;
  color: var(--fa-text-3);
}

.monitor-kpi.is-warning .monitor-kpi__state {
  color: var(--el-color-warning);
}

.monitor-kpi.is-danger .monitor-kpi__state {
  color: var(--el-color-danger);
}

.monitor-kpi__value {
  font-size: 30px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  line-height: 1;
  color: var(--fa-text-1);
}

.monitor-kpi__value small {
  margin-left: 3px;
  font-size: 14px;
  font-weight: 500;
  color: var(--fa-text-3);
}

.monitor-kpi__foot {
  display: flex;
  gap: 8px;
  justify-content: space-between;
  min-width: 0;
  font-size: 12px;
  color: var(--fa-text-3);
}

@media (width <= 768px) {
  .monitor-kpi__value {
    font-size: 26px;
  }
}
</style>
