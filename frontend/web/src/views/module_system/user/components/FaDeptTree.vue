<!-- 部门树（无外层卡片，由用户页左侧 ElCard 统一包裹） -->
<template>
  <div class="box-border px-1.5 pt-4 pb-3 pl-2.5">
    <div class="flex items-stretch">
      <ElInput
        v-model="deptName"
        class="flex-1 min-w-0"
        placeholder="部门名称"
        size="small"
        clearable
        aria-label="部门名称"
      >
        <template #prefix>
          <ElIcon class="text-(--el-text-color-placeholder)">
            <FaSvgIcon icon="ri:search-line" />
          </ElIcon>
        </template>
        <template #suffix>
          <ElTooltip :content="treeExpanded ? '收起全部' : '展开全部'" placement="top">
            <span
              class="dept-tree-expand-trigger"
              role="button"
              tabindex="0"
              @click.stop="toggleTreeExpandAll"
              @keydown.enter.prevent="toggleTreeExpandAll"
            >
              <ElIcon :size="15">
                <Switch />
              </ElIcon>
            </span>
          </ElTooltip>
        </template>
      </ElInput>
    </div>

    <FaTree
      ref="deptTreeRef"
      class="mt-2.5"
      node-key="value"
      :data="deptOptions"
      :props="{ children: 'children', label: 'label', disabled: 'disabled' }"
      :expand-on-click-node="false"
      :filter-node-method="handleFilter"
      default-expand-all
      @node-click="handleNodeClick"
    >
      <template #empty>
        <FaEmptyState icon="ri:node-tree" title="暂无部门" compact />
      </template>
    </FaTree>
  </div>
</template>

<script setup lang="ts">
import { Switch } from "@element-plus/icons-vue";
import DeptAPI from "@/api/module_system/dept";
import { formatTree } from "@utils";
import type { FilterNodeMethodFunction, TreeInstance } from "element-plus";

interface Props {
  modelValue?: string | number;
}

const props = withDefaults(defineProps<Props>(), {
  modelValue: undefined,
});

const deptOptions = ref<OptionType[]>([]); // 部门列表
const deptTreeRef = ref<{ elTreeRef?: TreeInstance }>(); // 部门树
const deptName = ref(); // 部门名称
/** 与「全部展开」状态同步，用于按钮提示（手动展开单节点后可能不完全一致） */
const treeExpanded = ref(true);

const emits = defineEmits(["node-click", "update:modelValue"]);

const deptId = useVModel(props, "modelValue", emits);

watch(deptName, (val) => {
  deptTreeRef.value?.elTreeRef?.filter(val);
});

type TreeStoreNode = {
  childNodes?: TreeStoreNode[];
  expand: () => void;
  collapse: () => void;
};

function getTreeRoot() {
  const tree = deptTreeRef.value?.elTreeRef as TreeInstance & { store?: { root: TreeStoreNode } };
  return tree?.store?.root;
}

/** 展开整棵树 */
function expandAllTreeNodes() {
  const root = getTreeRoot();
  if (!root) return;
  const walk = (node: TreeStoreNode) => {
    node.childNodes?.forEach((child) => {
      if (child.childNodes?.length) {
        child.expand();
        walk(child);
      }
    });
  };
  walk(root);
}

/** 收起整棵树 */
function collapseAllTreeNodes() {
  const root = getTreeRoot();
  if (!root) return;
  const walk = (node: TreeStoreNode) => {
    node.childNodes?.forEach((child) => {
      walk(child);
      child.collapse();
    });
  };
  walk(root);
}

function toggleTreeExpandAll() {
  if (treeExpanded.value) {
    collapseAllTreeNodes();
    treeExpanded.value = false;
  } else {
    expandAllTreeNodes();
    treeExpanded.value = true;
  }
}

interface Tree {
  [key: string]: any;
}

/**
 * 部门筛选
 */
const handleFilter: FilterNodeMethodFunction = (value: string, data: Tree) => {
  if (!value) return true;
  return data.label.includes(value);
};

/** 部门树节点 Click */
function handleNodeClick(data: { [key: string]: any }) {
  deptId.value = data.value;
  emits("node-click");
}

onBeforeMount(async () => {
  const response = await DeptAPI.listDept({});
  deptOptions.value = formatTree(response.data.data);
});
</script>

<style scoped lang="scss">
.dept-tree-expand-trigger {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 2px;
  margin-right: -2px;
  vertical-align: middle;
  color: var(--el-text-color-secondary);
  cursor: pointer;
  border-radius: var(--el-border-radius-small);
  transition:
    color 0.15s ease,
    background-color 0.15s ease;

  &:hover {
    color: var(--el-color-primary);
    background-color: var(--el-fill-color-light);
  }

  &:focus-visible {
    outline: 2px solid var(--el-color-primary-light-5);
    outline-offset: 1px;
  }
}
</style>
