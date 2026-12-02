<template>
  <div class="setting-drawer">
    <FaDrawer
      v-model="visible"
      size="300px"
      :show-header="false"
      :lock-scroll="true"
      :before-close="handleClose"
      :destroy-on-close="false"
      modal-class="setting-modal"
      @opened="handleOpen"
      @close="handleDrawerClose"
    >
      <div class="drawer-con">
        <slot />
      </div>
    </FaDrawer>
  </div>
</template>

<script setup lang="ts">
import FaDrawer from "@/components/modal/fa-drawer/index.vue";

defineOptions({ name: "FaSettingDrawer" });

interface Props {
  modelValue: boolean;
}

interface Emits {
  (e: "update:modelValue", value: boolean): void;
  (e: "open"): void;
  (e: "close"): void;
}

const props = withDefaults(defineProps<Props>(), {});
const emit = defineEmits<Emits>();

const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit("update:modelValue", value),
});

const handleOpen = () => {
  emit("open");
};

const handleDrawerClose = () => {
  emit("close");
};

const handleClose = () => {
  visible.value = false;
};
</script>
