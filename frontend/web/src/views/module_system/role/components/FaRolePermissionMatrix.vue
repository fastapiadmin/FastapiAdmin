<template>
  <div v-loading="loading" class="role-matrix">
    <div class="role-matrix__toolbar">
      <ElInput
        v-model="filterText"
        clearable
        size="small"
        placeholder="搜索菜单名称"
        class="role-matrix__search"
        :prefix-icon="Search"
      />
      <span class="role-matrix__count">已选 {{ selectedCount }} 项</span>
    </div>

    <ElScrollbar class="role-matrix__scroll">
      <div class="role-matrix__head">
        <span class="role-matrix__check" />
        <span class="role-matrix__name">菜单</span>
        <span class="role-matrix__scope">数据权限</span>
        <span class="role-matrix__buttons">按钮权限</span>
      </div>

      <div
        v-for="row in visibleRows"
        :key="row.node.id"
        class="role-matrix__row"
        :class="{ 'is-dir': row.node.type === 1 }"
      >
        <div class="role-matrix__check">
          <ElCheckbox
            :model-value="isMenuChecked(row)"
            :indeterminate="isMenuIndeterminate(row)"
            @change="toggleMenu(row)"
          />
        </div>

        <div class="role-matrix__name" :style="{ paddingLeft: `${row.depth * 18}px` }">
          <FaMenuRouteIcon v-if="row.node.icon" :icon="row.node.icon" />
          <span class="role-matrix__label">{{ row.node.name }}</span>
          <ElTag :type="nodeMeta(row.node).type" size="small" effect="plain">
            {{ nodeMeta(row.node).label }}
          </ElTag>
        </div>

        <div class="role-matrix__scope">
          <ElTooltip content="由顶部数据范围统一控制，不按菜单单独设置" placement="top">
            <ElTag size="small" type="info" effect="plain">角色级</ElTag>
          </ElTooltip>
        </div>

        <div class="role-matrix__buttons">
          <ElCheckbox
            v-for="button in row.buttons"
            :key="button.id"
            :model-value="selected.has(button.id!)"
            @change="toggleButton(button, row)"
          >
            <span class="role-matrix__button-label">
              {{ button.name }}
              <ElTag v-if="button.type === 4" size="small" type="danger" effect="plain">链接</ElTag>
            </span>
          </ElCheckbox>
          <span v-if="!row.buttons.length" class="role-matrix__empty">—</span>
        </div>
      </div>

      <FaEmptyState
        v-if="!loading && !visibleRows.length"
        icon="ri:shield-keyhole-line"
        title="没有匹配的菜单"
        description="换一个关键词试试"
        compact
      />
    </ElScrollbar>
  </div>
</template>

<script setup lang="ts">
import { Search } from "@element-plus/icons-vue";
import type FaMenuRouteIcon from "@/components/navigation/fa-menu-route-icon/index.vue";

interface MenuNode {
  id?: number;
  type?: number;
  name?: string;
  icon?: string;
  children?: MenuNode[];
}

interface MatrixRow {
  node: MenuNode;
  depth: number;
  buttons: MenuNode[];
}

const props = withDefaults(
  defineProps<{
    menuTree: MenuNode[];
    checkedIds?: number[];
    loading?: boolean;
  }>(),
  { checkedIds: () => [], loading: false }
);

const selected = ref<Set<number>>(new Set());
const filterText = ref("");

const NODE_META: Record<
  number,
  { type: "primary" | "success" | "warning" | "danger" | "info"; label: string }
> = {
  1: { type: "warning", label: "目录" },
  2: { type: "primary", label: "菜单" },
  3: { type: "success", label: "按钮" },
  4: { type: "danger", label: "链接" },
};
function nodeMeta(node: MenuNode): {
  type: "primary" | "success" | "warning" | "danger" | "info";
  label: string;
} {
  return NODE_META[node.type ?? 2] ?? NODE_META[2]!;
}

const flatRows = computed<MatrixRow[]>(() => {
  const out: MatrixRow[] = [];
  const walk = (nodes: MenuNode[], depth: number) => {
    for (const node of nodes) {
      if (!node.id) continue;
      if (node.type === 3 || node.type === 4) continue;
      const buttons = (node.children || []).filter(
        (child) => child.id && (child.type === 3 || child.type === 4)
      );
      out.push({ node, depth, buttons });
      if (node.children?.length) walk(node.children, depth + 1);
    }
  };
  walk(props.menuTree, 0);
  return out;
});

const visibleRows = computed(() => {
  const keyword = filterText.value.trim().toLowerCase();
  if (!keyword) return flatRows.value;
  return flatRows.value.filter(
    (row) =>
      (row.node.name || "").toLowerCase().includes(keyword) ||
      row.buttons.some((button) => (button.name || "").toLowerCase().includes(keyword))
  );
});

const selectedCount = computed(() => {
  let count = 0;
  for (const row of flatRows.value) {
    if (selected.value.has(row.node.id!)) count++;
    count += row.buttons.filter((button) => selected.value.has(button.id!)).length;
  }
  return count;
});

function descendants(row: MatrixRow): number[] {
  const ids: number[] = [];
  const collect = (node: MenuNode) => {
    for (const child of node.children || []) {
      if (child.id) ids.push(child.id);
      collect(child);
    }
  };
  collect(row.node);
  return ids;
}

function isMenuChecked(row: MatrixRow) {
  if (selected.value.has(row.node.id!)) return true;
  return row.buttons.length > 0 && row.buttons.every((button) => selected.value.has(button.id!));
}

function isMenuIndeterminate(row: MatrixRow) {
  if (selected.value.has(row.node.id!)) return false;
  const checked = row.buttons.filter((button) => selected.value.has(button.id!)).length;
  return checked > 0 && checked < row.buttons.length;
}

function commit(next: Set<number>) {
  selected.value = next;
}

function toggleMenu(row: MatrixRow) {
  const next = new Set(selected.value);
  const ids = [row.node.id!, ...descendants(row)];
  if (isMenuChecked(row)) {
    ids.forEach((id) => next.delete(id));
  } else {
    ids.forEach((id) => next.add(id));
  }
  commit(next);
}

function toggleButton(button: MenuNode, row: MatrixRow) {
  const next = new Set(selected.value);
  if (next.has(button.id!)) {
    next.delete(button.id!);
  } else {
    next.add(button.id!);
    next.add(row.node.id!);
  }
  commit(next);
}

function initSelected() {
  selected.value = new Set(props.checkedIds || []);
}

watch(() => props.checkedIds, initSelected, { immediate: true });
watch(() => props.menuTree, initSelected);

defineExpose({
  getCheckedIds: () => [...selected.value],
  refresh: initSelected,
});
</script>

<style lang="scss" scoped>
.role-matrix {
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: 100%;
}

.role-matrix__toolbar {
  display: flex;
  gap: 12px;
  align-items: center;
  padding: 10px 0;
}

.role-matrix__search {
  width: min(280px, 40vw);
}

.role-matrix__count {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.role-matrix__scroll {
  min-height: 0;
  overflow: auto;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}

.role-matrix__head,
.role-matrix__row {
  display: grid;
  grid-template-columns: 42px minmax(220px, 1.3fr) 110px minmax(280px, 2fr);
  gap: 12px;
  align-items: center;
  min-width: 900px;
}

.role-matrix__head {
  position: sticky;
  top: 0;
  z-index: 2;
  padding: 9px 14px;
  font-size: 12px;
  font-weight: 600;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color-light);
}

.role-matrix__row {
  min-height: 52px;
  padding: 8px 14px;
  border-top: 1px solid var(--el-border-color-lighter);
}

.role-matrix__row:hover {
  background: var(--el-fill-color-lighter);
}

.role-matrix__row.is-dir {
  background: var(--el-fill-color-lighter);
}

.role-matrix__check {
  display: flex;
  justify-content: center;
}

.role-matrix__name {
  display: flex;
  gap: 8px;
  align-items: center;
  min-width: 0;
}

.role-matrix__label {
  overflow: hidden;
  font-size: 13px;
  color: var(--el-text-color-primary);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.role-matrix__buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  align-items: center;
}

.role-matrix__button-label {
  display: inline-flex;
  gap: 4px;
  align-items: center;
  font-size: 12px;
}

.role-matrix__empty {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}
</style>
