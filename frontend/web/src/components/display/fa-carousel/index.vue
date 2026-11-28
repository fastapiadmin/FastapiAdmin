<template>
  <ElCarousel v-bind="$attrs">
    <slot />
  </ElCarousel>
</template>

<script setup lang="ts">
import { ElCarousel } from "element-plus";

defineOptions({ name: "FaCarousel", inheritAttrs: false });
</script>
