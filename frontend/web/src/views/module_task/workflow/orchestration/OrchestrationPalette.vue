<template>
  <aside class="orch-palette">
    <div class="orch-panel-head">
      <div>
        <strong>节点库</strong>
        <span>拖拽到画布</span>
      </div>
      <ElInput
        :model-value="search"
        size="small"
        clearable
        placeholder="搜索"
        class="orch-palette__search"
        @update:model-value="emit('update:search', $event)"
      >
        <template #prefix>
          <ElIcon><Search /></ElIcon>
        </template>
      </ElInput>
    </div>
    <ElScrollbar class="orch-palette__scroll">
      <div v-for="group in groups" :key="group.key" class="orch-palette__group">
        <div class="orch-palette__title">{{ group.label }}</div>
        <div
          v-for="item in group.items"
          :key="`${item.kind}-${item.handler || item.label}`"
          class="orch-palette__item"
          :class="[`is-${item.kind}`, { 'is-disabled': item.disabled }]"
          draggable="true"
          @dragstart="emit('dragstart', $event, item)"
          @click="emit('add', item)"
        >
          <span class="orch-palette__icon"><FaSvgIcon :icon="item.icon" /></span>
          <span class="orch-palette__copy">
            <strong>{{ item.label }}</strong>
            <em>{{ item.description }}</em>
          </span>
          <FaSvgIcon class="orch-palette__grip" icon="ri:drag-move-2-line" />
        </div>
      </div>
      <p class="orch-palette__tip">
        拖入节点后，从节点右侧端点拖线到下一个节点。条件节点有「是/否」两个出口。
      </p>
    </ElScrollbar>
  </aside>
</template>

<script setup lang="ts">
import { Search } from "@element-plus/icons-vue";
import type { PaletteGroup, PaletteItem } from "./types";

defineOptions({ name: "OrchestrationPalette" });

defineProps<{
  groups: PaletteGroup[];
  search: string;
}>();

const emit = defineEmits<{
  "update:search": [value: string];
  dragstart: [event: DragEvent, item: PaletteItem];
  add: [item: PaletteItem];
}>();
</script>

<style scoped lang="scss">
.orch-palette {
  display: flex;
  flex: none;
  flex-direction: column;
  width: 264px;
  min-height: 0;
  padding: 12px;
  background: #fff;
  border-radius: 14px;
}

.orch-panel-head {
  display: flex;
  flex: none;
  gap: 8px;
  align-items: flex-start;
  justify-content: space-between;
  padding-bottom: 10px;
  margin-bottom: 10px;
  border-bottom: 1px solid #eef2f7;
}

.orch-panel-head strong {
  display: block;
  font-size: 13px;
  font-weight: 650;
  color: #0f172a;
}

.orch-panel-head span {
  display: block;
  margin-top: 2px;
  font-size: 10.5px;
  color: #94a3b8;
}

.orch-palette__search {
  width: 106px;
}

.orch-palette__scroll {
  flex: 1;
  min-height: 0;
}

.orch-palette__group {
  margin-bottom: 12px;
}

.orch-palette__title {
  margin: 2px 2px 6px;
  font-size: 10px;
  font-weight: 650;
  color: #94a3b8;
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

.orch-palette__item {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 8px 9px;
  margin-bottom: 6px;
  cursor: grab;
  background: #fff;
  border: 1px solid #e7ebf3;
  border-radius: 9px;
  transition: border-color 0.16s ease;
}

.orch-palette__item:hover {
  border-color: #c7d2fe;
}

.orch-palette__item:active {
  cursor: grabbing;
}

.orch-palette__item.is-disabled {
  cursor: not-allowed;
  opacity: 0.42;
  transform: none;
}

.orch-palette__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 28px;
  height: 28px;
  font-size: 14px;
  color: #4f46e5;
  background: #eef2ff;
  border-radius: 8px;
}

.orch-palette__item.is-start .orch-palette__icon {
  color: #059669;
  background: #ecfdf5;
}

.orch-palette__item.is-condition .orch-palette__icon {
  color: #d97706;
  background: #fffbeb;
}

.orch-palette__item.is-end .orch-palette__icon {
  color: #475569;
  background: #f1f5f9;
}

.orch-palette__copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.orch-palette__copy strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  font-weight: 600;
  color: #1e293b;
  white-space: nowrap;
}

.orch-palette__copy em {
  margin-top: 1px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 10px;
  font-style: normal;
  color: #94a3b8;
  white-space: nowrap;
}

.orch-palette__grip {
  flex: none;
  font-size: 13px;
  color: #cbd5e1;
  opacity: 0;
  transition: opacity 0.16s ease;
}

.orch-palette__item:hover .orch-palette__grip {
  opacity: 1;
}

.orch-palette__tip {
  padding: 9px 10px;
  margin: 10px 0 0;
  font-size: 10.5px;
  line-height: 1.6;
  color: #94a3b8;
  background: #f8fafc;
  border: 1px dashed #e2e8f0;
  border-radius: 8px;
}
</style>
