<template>
  <div class="fa-full-height fa-sidebar-table-page" :class="{ 'is-hide-side': hideSideOnMobile }">
    <FaWorkbench :side-width="sideWidth" :card-surface="cardSurface" :hide-side="hideSideOnMobile">
      <template #side>
        <slot name="side" />
      </template>

      <FaTablePage
        v-model:show-search-bar="showSearchBar"
        v-model:columns="columns"
        :loading="loading"
        :layout="layout"
        @refresh="emit('refresh')"
      >
        <template #search>
          <slot name="search" />
        </template>
        <template #header-left>
          <slot name="header-left" />
        </template>
        <slot />
        <template #dialogs>
          <slot name="dialogs" />
        </template>
      </FaTablePage>
    </FaWorkbench>
  </div>
</template>

<script setup lang="ts">
import type { ColumnOption } from "@/types/component";

defineOptions({ name: "FaSidebarTablePage" });

withDefaults(
  defineProps<{
    sideWidth?: number;
    loading?: boolean;
    layout?: string;
    hideSideOnMobile?: boolean;
    /** 透传给 FaWorkbench：右侧表格使用独立卡片表面 */
    cardSurface?: boolean;
  }>(),
  {
    sideWidth: 260,
    loading: false,
    layout: "search,refresh,size,fullscreen,columns,settings",
    hideSideOnMobile: true,
    cardSurface: false,
  }
);

const showSearchBar = defineModel<boolean>("showSearchBar", { default: true });
const columns = defineModel<ColumnOption[]>("columns", { default: () => [] });

const emit = defineEmits<{ refresh: [] }>();

defineSlots<{
  side?: () => unknown;
  search?: () => unknown;
  "header-left"?: () => unknown;
  default?: () => unknown;
  dialogs?: () => unknown;
}>();
</script>
