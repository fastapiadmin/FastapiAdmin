<!-- 表格按钮 -->
<template>
  <div
    :class="[
      'inline-flex items-center justify-center min-w-8 h-8 px-2.5 mr-2.5 text-sm cursor-pointer rounded-md align-middle transition-all duration-200 hover-btn',
      buttonClass,
    ]"
    :style="{ backgroundColor: buttonBgColor, color: iconColor }"
    @click="handleClick"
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
}

const props = withDefaults(defineProps<Props>(), {});

interface Emits {
  click: [];
}

const emit = defineEmits<Emits>();

// 默认按钮配置
const defaultButtons = {
  add: { icon: "ri:add-fill", class: "text-theme" },
  edit: { icon: "ri:pencil-line", class: "text-primary" },
  delete: { icon: "ri:delete-bin-5-line", class: "text-error" },
  view: { icon: "ri:eye-line", class: "text-info" },
  more: { icon: "ri:more-2-fill", class: "text-secondary" },
} as const;

// 获取图标内容
const iconContent = computed(() => {
  return props.icon || (props.type ? defaultButtons[props.type]?.icon : "") || "";
});

// 获取按钮样式类
const buttonClass = computed(() => {
  return props.iconClass || (props.type ? defaultButtons[props.type]?.class : "") || "";
});

const handleClick = () => {
  emit("click");
};
</script>
