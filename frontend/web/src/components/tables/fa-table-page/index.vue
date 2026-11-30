<template>
  <div v-if="!embedded" class="fa-full-height">
    <slot name="search" />
    <slot name="subheader" />

    <ElCard
      class="fa-table-card"
      :style="{ marginTop: showSearchBar ? 'var(--fa-space-4, 16px)' : '0' }"
    >
      <FaTableHeader
        v-model:columns="columns"
        v-model:show-search-bar="showSearchBar"
        :loading="loading"
        :layout="layout"
        @refresh="emit('refresh')"
      >
        <template #left>
          <slot name="header-left" />
        </template>
        <template #right>
          <slot name="header-right" />
        </template>
      </FaTableHeader>

      <slot />
    </ElCard>

    <slot name="dialogs" />
  </div>

  <div v-else class="fa-table-page__embedded">
    <slot name="search" />
    <slot name="subheader" />

    <FaTableHeader
      v-model:columns="columns"
      v-model:show-search-bar="showSearchBar"
      :loading="loading"
      :layout="layout"
      @refresh="emit('refresh')"
    >
      <template #left>
        <slot name="header-left" />
      </template>
      <template #right>
        <slot name="header-right" />
      </template>
    </FaTableHeader>

    <slot />
    <slot name="dialogs" />
  </div>
</template>

<script setup lang="ts">
import type { ColumnOption } from "@/types/component";

defineOptions({ name: "FaTablePage" });

withDefaults(
  defineProps<{
    loading?: boolean;
    layout?: string;
    /** 嵌入已有卡片/面板时使用：不再生成外层页面容器和 fa-table-card */
    embedded?: boolean;
  }>(),
  {
    loading: false,
    layout: "search,refresh,size,fullscreen,columns,settings",
    embedded: false,
  }
);

const showSearchBar = defineModel<boolean>("showSearchBar", { default: true });
const columns = defineModel<ColumnOption[]>("columns", { default: () => [] });

const emit = defineEmits<{ refresh: [] }>();

defineSlots<{
  search?: () => unknown;
  subheader?: () => unknown;
  "header-left"?: () => unknown;
  "header-right"?: () => unknown;
  default?: () => unknown;
  dialogs?: () => unknown;
}>();
</script>
