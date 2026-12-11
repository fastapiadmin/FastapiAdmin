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
      <ElButton type="primary" size="small" plain @click="toggleExpandAll">
        <template #icon>
          <FaSvgIcon :icon="isExpanded ? 'ri:arrow-up-s-line' : 'ri:arrow-down-s-line'" />
        </template>
        {{ isExpanded ? "收起" : "展开" }}
      </ElButton>
      <ElCheckbox v-model="parentChildLinked">父子联动</ElCheckbox>
      <span class="role-matrix__count">已选 {{ selectedCount }} 项</span>
    </div>

    <ElScrollbar class="role-matrix__scroll">
      <div class="role-matrix__head">
        <span />
        <span>菜单</span>
        <span>数据权限</span>
        <span>按钮权限</span>
      </div>

      <ElTree
        ref="treeRef"
        :data="treeData"
        node-key="id"
        show-checkbox
        :check-strictly="!parentChildLinked"
        :default-expand-all="isExpanded"
        :indent="0"
        :filter-node-method="filterNode"
        :props="{ children: 'children', label: 'name' }"
        @check="onTreeCheck"
      >
        <template #default="{ data }">
          <div class="role-tree-node">
            <div
              class="role-tree-node__name"
              :style="{ paddingLeft: `${depthMap.get(data.id) || 0}px` }"
            >
              <FaMenuRouteIcon v-if="data.icon" :icon="data.icon" />
              <span class="role-tree-node__label">{{ data.name }}</span>
              <ElTag :type="nodeMeta(data).type" size="small" effect="plain">
                {{ nodeMeta(data).label }}
              </ElTag>
            </div>

            <div class="role-tree-node__scope">
              <ElTooltip content="由顶部数据范围统一控制，不按菜单单独设置" placement="top">
                <ElTag size="small" type="info" effect="plain">角色级</ElTag>
              </ElTooltip>
            </div>

            <div class="role-tree-node__buttons">
              <ElCheckbox
                v-for="button in buttonsMap.get(data.id) || []"
                :key="button.id"
                :model-value="selectedButtons.has(button.id!)"
                @change="toggleButton(button, data.id!)"
              >
                <span class="role-tree-node__button-label">
                  {{ button.name }}
                  <ElTag v-if="button.type === 4" size="small" type="danger" effect="plain"
                    >链接</ElTag
                  >
                </span>
              </ElCheckbox>
              <span v-if="!(buttonsMap.get(data.id) || []).length" class="role-tree-node__empty"
                >—</span
              >
            </div>
          </div>
        </template>
      </ElTree>

      <FaEmptyState
        v-if="!loading && !treeData.length"
        icon="ri:shield-keyhole-line"
        title="暂无菜单"
        description="菜单数据为空"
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

const props = withDefaults(
  defineProps<{
    menuTree: MenuNode[];
    checkedIds?: number[];
    loading?: boolean;
  }>(),
  { checkedIds: () => [], loading: false }
);

const treeRef = ref<any>(null);
const filterText = ref("");
const isExpanded = ref(true);
const parentChildLinked = ref(true);
const selectedButtons = ref<Set<number>>(new Set());
const depthMap = ref<Map<number, number>>(new Map());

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

const isAction = (node: MenuNode) => node.type === 3 || node.type === 4;

/** 树只渲染目录/菜单，按钮和链接作为父节点的内联权限项 */
const treeData = computed<MenuNode[]>(() => {
  const build = (nodes: MenuNode[], depth: number): MenuNode[] => {
    const out: MenuNode[] = [];
    for (const node of nodes) {
      if (!node.id || isAction(node)) continue;
      depthMap.value.set(node.id, depth * 20);
      out.push({
        ...node,
        children: node.children?.length ? build(node.children, depth + 1) : undefined,
      });
    }
    return out;
  };
  return build(props.menuTree, 0);
});

const buttonsMap = computed(() => {
  const map = new Map<number, MenuNode[]>();
  const walk = (nodes: MenuNode[]) => {
    for (const node of nodes) {
      if (node.id && node.type === 2) {
        map.set(
          node.id,
          (node.children || []).filter(isAction).filter((item) => item.id)
        );
      }
      if (node.children?.length) walk(node.children);
    }
  };
  walk(props.menuTree);
  return map;
});

const selectedCount = computed(() => {
  const menuCount = (treeRef.value?.getCheckedKeys?.() as number[] | undefined)?.length || 0;
  return menuCount + selectedButtons.value.size;
});

const getNodesMap = () => treeRef.value?.store?.nodesMap as Record<number, any> | undefined;

function filterNode(value: string, data: MenuNode) {
  if (!value) return true;
  const keyword = value.toLowerCase();
  if ((data.name || "").toLowerCase().includes(keyword)) return true;
  return (buttonsMap.value.get(data.id!) || []).some((button) =>
    (button.name || "").toLowerCase().includes(keyword)
  );
}

function toggleExpandAll() {
  isExpanded.value = !isExpanded.value;
  nextTick(() => {
    const nodesMap = getNodesMap();
    if (!nodesMap) return;
    for (const node of Object.values(nodesMap)) {
      node.expanded = isExpanded.value;
    }
  });
}

function descendantButtons(node: MenuNode): number[] {
  const ids: number[] = [];
  const walk = (current: MenuNode) => {
    for (const child of current.children || []) {
      if (isAction(child) && child.id) ids.push(child.id);
      walk(child);
    }
  };
  walk(node);
  return ids;
}

function setTreeChecked(id: number, checked: boolean) {
  treeRef.value?.setChecked(id, checked, false);
}

function initSelected() {
  const actionIds = new Set<number>();
  const menuIds: number[] = [];
  const actionOwner = new Map<number, number>();
  const walk = (nodes: MenuNode[], owner?: number) => {
    for (const node of nodes) {
      if (isAction(node) && node.id) {
        if (owner) actionOwner.set(node.id, owner);
      } else if (node.id) {
        menuIds.push(node.id);
      }
      if (node.children?.length) walk(node.children, node.type === 2 ? node.id : owner);
    }
  };
  walk(props.menuTree);

  for (const id of props.checkedIds || []) {
    if (actionOwner.has(id)) actionIds.add(id);
  }
  selectedButtons.value = actionIds;

  nextTick(() => {
    const validMenuIds = new Set(menuIds);
    treeRef.value?.setCheckedKeys((props.checkedIds || []).filter((id) => validMenuIds.has(id)));
    // 已保存的按钮权限要保证其父菜单也被勾选
    for (const id of actionIds) {
      const owner = actionOwner.get(id);
      if (owner) setTreeChecked(owner, true);
    }
  });
}

function onTreeCheck(node: MenuNode, state: { checkedKeys: Array<number | string> }) {
  const checked = state.checkedKeys.includes(node.id!);
  const buttons = parentChildLinked.value
    ? descendantButtons(node)
    : node.type === 2
      ? (buttonsMap.value.get(node.id!) || []).map((button) => button.id!)
      : [];
  if (!buttons.length) return;
  const next = new Set(selectedButtons.value);
  if (checked) buttons.forEach((id) => next.add(id));
  else buttons.forEach((id) => next.delete(id));
  selectedButtons.value = next;
}

function toggleButton(button: MenuNode, ownerId: number) {
  const next = new Set(selectedButtons.value);
  if (next.has(button.id!)) {
    next.delete(button.id!);
  } else {
    next.add(button.id!);
    nextTick(() => setTreeChecked(ownerId, true));
  }
  selectedButtons.value = next;
}

function getCheckedIds(): number[] {
  const menuIds = (treeRef.value?.getCheckedKeys?.() as number[] | undefined) || [];
  return [...new Set([...menuIds, ...selectedButtons.value])];
}

watch(
  () => props.checkedIds,
  () => initSelected(),
  { immediate: true }
);
watch(
  () => props.menuTree,
  () => initSelected()
);
watch(filterText, (value) => treeRef.value?.filter(value));

defineExpose({ getCheckedIds, refresh: initSelected });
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
  margin-left: auto;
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
.role-tree-node {
  display: grid;
  grid-template-columns: minmax(260px, 1.3fr) 110px minmax(300px, 2fr);
  gap: 12px;
  align-items: center;
  min-width: 760px;
}

.role-matrix__head {
  position: sticky;
  top: 0;
  z-index: 2;
  padding: 9px 14px 9px 56px;
  font-size: 12px;
  font-weight: 600;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color-light);
}

.role-tree-node {
  flex: 1;
  min-width: 760px;
  padding: 3px 14px 3px 0;
}

.role-tree-node__name {
  display: flex;
  gap: 8px;
  align-items: center;
  min-width: 0;
}

.role-tree-node__label {
  overflow: hidden;
  font-size: 13px;
  color: var(--el-text-color-primary);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.role-tree-node__buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 16px;
  align-items: center;
}

.role-tree-node__button-label {
  display: inline-flex;
  gap: 4px;
  align-items: center;
  font-size: 12px;
}

.role-tree-node__empty {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}
</style>
