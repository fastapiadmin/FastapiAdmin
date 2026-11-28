<template>
  <ElTree ref="elTreeRef" v-bind="$attrs">
    <template v-for="(_, name) in $slots" :key="name" #[name]="slotProps">
      <slot :name="name" v-bind="slotProps" />
    </template>
  </ElTree>
</template>

<script setup lang="ts">
import { ref } from "vue";
import { ElTree } from "element-plus";
import type { TreeInstance } from "element-plus";

defineOptions({ name: "FaTree", inheritAttrs: false });

const elTreeRef = ref<TreeInstance>();

defineExpose({ elTreeRef });
</script>
