<!-- 表格按钮 -->
<template>
  <div
    :class="[
      'inline-flex items-center justify-center size-8 p-0 text-sm cursor-pointer rounded-lg align-middle transition-all duration-200 hover:brightness-95 active:brightness-90',
      buttonClass,
    ]"
    :style="{ backgroundColor: resolvedButtonBgColor, color: iconColor }"
    :role="ariaLabel ? 'button' : undefined"
    :tabindex="ariaLabel ? 0 : undefined"
    :aria-label="ariaLabel || undefined"
    @click="handleClick"
    @keydown.enter.prevent.stop="handleClick"
    @keydown.space.prevent.stop="handleClick"
  >
    <FaSvgIcon :icon="iconContent" />
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: "FaButtonTable" });

interface Props {
  /** 按钮类型 */
  type?: "add" | "edit" | "delete" | "more" | "view";
  /** 按钮图标 */
  icon?: string;
  /** 按钮样式类 */
  iconClass?: string;
  /** icon 颜色 */
  iconColor?: string;
  /** 按钮背景色 */
  buttonBgColor?: string;
  /** 无障碍名称（仅图标按钮必须提供） */
  ariaLabel?: string;
}

const props = withDefaults(defineProps<Props>(), {});

interface Emits {
  click: [];
}

const emit = defineEmits<Emits>();

// 默认按钮配置
const defaultButtons = {
  add: { icon: "ri:add-fill", class: "bg-success/12 text-success" },
  edit: { icon: "ri:pencil-line", class: "bg-primary/12 text-primary" },
  delete: { icon: "ri:delete-bin-5-line", class: "bg-error/12 text-error" },
  view: { icon: "ri:eye-line", class: "bg-info/12 text-info" },
  more: { icon: "ri:more-2-fill", class: "bg-secondary/12 text-secondary" },
} as const;

// 获取图标内容
const iconContent = computed(() => {
  return props.icon || (props.type ? defaultButtons[props.type]?.icon : "") || "";
});

// 获取按钮样式类
const buttonClass = computed(() => {
  return props.iconClass || (props.type ? defaultButtons[props.type]?.class : "") || "";
});

// 语义色的浅底方块；显式背景色优先
const resolvedButtonBgColor = computed(() => {
  if (props.buttonBgColor) return props.buttonBgColor;
  if (!props.iconColor) return undefined;
  return `color-mix(in srgb, ${props.iconColor} 12%, transparent)`;
});

const handleClick = () => {
  emit("click");
};
</script>
