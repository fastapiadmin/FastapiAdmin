<!-- 图标按钮：无文字按钮的统一入口，补齐 disabled / loading 状态 -->
<template>
  <button
    type="button"
    class="fa-icon-button size-8.5 inline-flex items-center justify-center cursor-pointer border-0 bg-transparent p-0 text-g-600 dark:text-g-800 text-xl rounded-lg transition duration-300 hover:bg-hover-color"
    :class="{ 'rounded-full': circle, 'is-loading': loading, 'is-disabled': disabled || loading }"
    :disabled="disabled || loading"
    :aria-busy="loading"
    :aria-label="ariaLabel || icon"
    :title="ariaLabel || icon"
  >
    <ElIcon v-if="loading" class="fa-icon-button__spinner">
      <Loading />
    </ElIcon>
    <FaSvgIcon v-else :icon="icon" />
    <slot v-if="!loading"></slot>
  </button>
</template>

<script lang="ts" setup>
import { Loading } from "@element-plus/icons-vue";

defineOptions({ name: "FaIconButton" });

interface Props {
  /** 图标名称 */
  icon: string;
  /** 圆角按钮 */
  circle?: boolean;
  /** 无障碍标签 / 悬停说明 */
  ariaLabel?: string;
  /** 禁用状态 */
  disabled?: boolean;
  /** 加载状态，同时阻止重复点击 */
  loading?: boolean;
}

withDefaults(defineProps<Props>(), {
  circle: false,
  ariaLabel: "",
  disabled: false,
  loading: false,
});
</script>

<style lang="scss" scoped>
.fa-icon-button {
  &:hover:not(:disabled) {
    color: var(--el-color-primary);
  }

  &:disabled {
    cursor: not-allowed;
    opacity: 0.55;
  }

  &__spinner {
    animation: fa-icon-button-spin 0.8s linear infinite;
  }
}

@keyframes fa-icon-button-spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
