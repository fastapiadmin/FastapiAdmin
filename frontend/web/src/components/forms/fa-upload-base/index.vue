<template>
  <ElUpload ref="elUploadRef" v-bind="$attrs">
    <template v-for="(_, name) in $slots" :key="name" #[name]="slotProps">
      <slot :name="name" v-bind="slotProps" />
    </template>
  </ElUpload>
</template>

<script setup lang="ts">
import { ref } from "vue";
import { ElUpload } from "element-plus";

defineOptions({ name: "FaUploadBase", inheritAttrs: false });

const elUploadRef = ref<InstanceType<typeof ElUpload>>();

defineExpose({ elUploadRef });
</script>
