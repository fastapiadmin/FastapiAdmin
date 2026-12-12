<!-- 角色授权 -->
<template>
  <FaDrawer
    v-model="drawerVisible"
    :title="'【' + props.roleName + '】权限分配'"
    :size="drawerSize"
    drawer-class="role-permission-drawer"
    destroy-on-close
    @close="handleCancel"
  >
    <div class="drawer-perm-content flex flex-col flex-1 overflow-hidden">
      <div class="role-perm-summary">
        <div class="role-perm-summary__item">
          <strong>{{ selectedPageCount }}</strong>
          <span>已选页面</span>
        </div>
        <div class="role-perm-summary__item">
          <strong>{{ selectedButtonCount }}</strong>
          <span>功能按钮</span>
        </div>
        <div class="role-perm-summary__item">
          <strong>{{ dataScopeLabel }}</strong>
          <span>数据范围</span>
        </div>
        <div class="role-perm-summary__item">
          <strong>{{ columnPageCount }}</strong>
          <span>列权限页面</span>
        </div>
      </div>

      <ElContainer class="h-full min-h-0 flex-1">
        <!-- 数据权限 -->
        <ElAside width="250px">
          <div
            class="border-r border-r-(--el-border-color-lighter) b-r-solid h-full p-5 box-border"
          >
            <div class="flex items-center">
              <div class="flex gap-2.5">
                <div class="w-2.5 bg-(--el-color-primary)"></div>
                <div>
                  <span class="text-[16px]">数据授权</span>
                  <ElTooltip placement="right">
                    <template #content>
                      <span>授权用户可操作的数据范围</span>
                    </template>
                    <ElIcon class="ml-1 inline-block cursor-pointer">
                      <QuestionFilled />
                    </ElIcon>
                  </ElTooltip>
                </div>
              </div>
            </div>
            <div class="mt-3">
              <ElForm ref="dataFormRef" :model="permissionState">
                <ElFormItem prop="data_scope">
                  <ElSelect v-model="permissionState.data_scope">
                    <ElOption :key="1" label="仅本人数据权限" :value="1" />
                    <ElOption :key="2" label="本部门及以下数据权限" :value="2" />
                    <ElOption :key="3" label="全部数据权限" :value="3" />
                    <ElOption :key="4" label="自定义部门及子部门" :value="4" />
                  </ElSelect>
                </ElFormItem>
                <div class="role-data-scope-hint">{{ dataScopeHint }}</div>
                <ElFormItem v-if="permissionState.data_scope === 4" label="选择部门">
                  <ElTree
                    ref="deptTreeRef"
                    class="role-dept-tree"
                    :data="deptTree"
                    node-key="id"
                    show-checkbox
                    default-expand-all
                    :props="{ label: 'name', children: 'children' }"
                  />
                </ElFormItem>
              </ElForm>
            </div>
          </div>
        </ElAside>

        <!-- 菜单权限 -->
        <ElMain>
          <div class="flex gap-2.5">
            <div class="w-2.5 bg-(--el-color-primary)"></div>
            <div>
              <span class="text-[16px]">菜单授权</span>
              <ElTooltip placement="right">
                <template #content>
                  <span>勾选菜单和对应的功能按钮权限</span>
                </template>
                <ElIcon class="ml-1 inline-block cursor-pointer">
                  <QuestionFilled />
                </ElIcon>
              </ElTooltip>
            </div>
          </div>
          <div class="mt-3 flex-1 min-h-0">
            <ElAlert
              v-if="pageAccessWarnings.length"
              type="warning"
              :closable="false"
              show-icon
              class="role-permission-warning"
              :title="`${pageAccessWarnings.length} 个菜单未勾选页面访问权限`"
            >
              {{ pageAccessWarnings.join("、") }}
            </ElAlert>
            <FaMenuTreeTable
              ref="menuTreeTableRef"
              :menu-tree="rawMenuTree"
              :checked-ids="menuCheckedIds"
              :loading="loading"
              @change="handleMenuCheckedChange"
              @column="openColumnDialog"
            />
          </div>
        </ElMain>
      </ElContainer>
    </div>

    <ElDialog
      v-model="columnDialogVisible"
      :title="`列权限：${columnMenu?.name || ''}`"
      width="min(520px, 92vw)"
      append-to-body
    >
      <ElAlert
        v-if="columnEnforced"
        type="success"
        :closable="false"
        show-icon
        title="接口层已脱敏"
        description="未勾选字段会在后端响应中置空，不只是前端隐藏。"
        class="mb-3"
      />
      <ElAlert
        v-else
        type="warning"
        :closable="false"
        show-icon
        title="仅前端隐藏"
        description="该页面接口仍会返回完整字段；不要把列权限当作接口安全边界。"
        class="mb-3"
      />
      <div class="role-column-help">勾选该角色在表格中可见的列；全部取消表示隐藏所有数据列。</div>
      <ElCheckboxGroup v-model="columnSelection" class="role-column-list">
        <ElCheckbox v-for="option in columnOptions" :key="option.key" :value="option.key">
          {{ option.label }}
        </ElCheckbox>
      </ElCheckboxGroup>
      <template #footer>
        <ElButton @click="columnDialogVisible = false">取消</ElButton>
        <ElButton type="primary" @click="saveColumnDialog">保存</ElButton>
      </template>
    </ElDialog>

    <template #footer>
      <div class="dialog-footer">
        <ElButton @click="handleCancel">取 消</ElButton>
        <ElButton type="primary" :loading="loading" @click.stop="handleDrawerSave">确 定</ElButton>
      </div>
    </template>
  </FaDrawer>
</template>

<script setup lang="ts">
import { QuestionFilled } from "@element-plus/icons-vue";
import RoleAPI, { permissionDataType } from "@/api/module_system/role";
import MenuAPI, { MenuTable } from "@/api/module_system/menu";
import DeptAPI, { type DeptTable } from "@/api/module_system/dept";
import { DeviceEnum } from "@/enums/settings/device.enum";
import { useUserStore, useAppStore } from "@stores";
import { ElMessage, ElMessageBox, ElTree } from "element-plus";
import type FaMenuTreeTable from "@/components/navigation/fa-menu-tree-table/index.vue";
import FaDrawer from "@/components/modal/fa-drawer/index.vue";
import {
  getColumnDefinitions,
  isColumnEnforced,
  normalizeColumnPath,
  type ColumnDefinition,
} from "../columnRegistry";

const props = defineProps<{
  roleName: string;
  roleId: number;
  modelValue: boolean;
}>();

interface Emits {
  "update:modelValue": [v: boolean];
  saved: [];
}

const emit = defineEmits<Emits>();

const appStore = useAppStore();
const drawerSize = computed(() => (appStore.device === DeviceEnum.DESKTOP ? "980px" : "96%"));

const drawerVisible = computed({
  get: () => props.modelValue,
  set(v) {
    emit("update:modelValue", v);
  },
});

const loading = ref(false);
const rawMenuTree = ref<MenuTable[]>([]);
const menuCheckedIds = ref<number[]>([]);
const selectedMenuIds = ref<number[]>([]);
const deptTree = ref<DeptTable[]>([]);
const deptTreeRef = ref<InstanceType<typeof ElTree>>();
const menuTreeTableRef = ref<InstanceType<typeof FaMenuTreeTable>>();
const columnDialogVisible = ref(false);
const columnMenu = ref<MenuTable | null>(null);
const columnOptions = ref<ColumnDefinition[]>([]);
const columnSelection = ref<string[]>([]);
const columnPermissions = ref<Record<string, string[]>>({});
const columnEnforced = computed(() =>
  isColumnEnforced(normalizeColumnPath(columnMenu.value?.route_path))
);

const permissionState = ref<permissionDataType>({
  role_ids: [],
  menu_ids: [],
  data_scope: 1,
});

const init = async () => {
  loading.value = true;
  try {
    const [menuResponse, deptResponse] = await Promise.all([
      MenuAPI.listMenu(),
      DeptAPI.listDept({}),
    ]);
    rawMenuTree.value = menuResponse.data.data || [];
    deptTree.value = deptResponse.data.data || [];

    const roleResponse = await RoleAPI.detailRole(props.roleId);
    const savedMenuIds = roleResponse.data.data.menus?.map((menu) => menu.id) || [];

    permissionState.value = {
      role_ids: [props.roleId],
      menu_ids: savedMenuIds,
      data_scope: roleResponse.data.data.data_scope || 1,
      dept_ids: roleResponse.data.data.data_scope_depts || [],
    };

    menuCheckedIds.value = savedMenuIds;
    selectedMenuIds.value = savedMenuIds;
    columnPermissions.value = roleResponse.data.data.column_permissions || {};
    await nextTick();
    deptTreeRef.value?.setCheckedKeys(permissionState.value.dept_ids || []);
  } catch {
    // 已由全局拦截器提示
  } finally {
    loading.value = false;
  }
};

function missingPageAccess(ids: number[]): string[] {
  const checked = new Set(ids);
  const warnings: string[] = [];
  const walk = (nodes: MenuTable[]) => {
    for (const node of nodes) {
      if (node.type === 2) {
        const access = node.access_permission;
        if (access) {
          const viewButton = (node.children || []).find(
            (child) => child.type === 3 && child.permission === access
          );
          if (!viewButton) {
            warnings.push(`${node.name || "未命名菜单"}（缺少查看按钮）`);
          } else if (checked.has(node.id!) && !checked.has(viewButton.id!)) {
            warnings.push(node.name || "未命名菜单");
          }
        }
      }
      walk(node.children || []);
    }
  };
  walk(rawMenuTree.value);
  return warnings;
}

const pageAccessWarnings = computed(() => missingPageAccess(selectedMenuIds.value));
const selectedPageCount = computed(() => countCheckedByType(2));
const selectedButtonCount = computed(() => countCheckedByType(3));
const columnPageCount = computed(() => Object.keys(columnPermissions.value).length);
const dataScopeLabel = computed(
  () =>
    ({
      1: "仅本人",
      2: "本部门及以下",
      3: "全部数据",
      4: "自定义部门",
    })[permissionState.value.data_scope] || "未设置"
);
const dataScopeHint = computed(
  () =>
    ({
      1: "只能访问本人创建的数据",
      2: "可访问本部门及下级部门数据",
      3: "可访问系统内全部业务数据",
      4: "按勾选部门范围访问数据",
    })[permissionState.value.data_scope] || ""
);

function countCheckedByType(type: number): number {
  const checked = new Set(selectedMenuIds.value);
  let count = 0;
  const walk = (nodes: MenuTable[]) => {
    for (const node of nodes) {
      if (node.type === type && node.id != null && checked.has(node.id)) count++;
      walk(node.children || []);
    }
  };
  walk(rawMenuTree.value);
  return count;
}

function handleMenuCheckedChange(ids: number[]) {
  selectedMenuIds.value = ids;
}

function openColumnDialog(menu: MenuTable) {
  const path = normalizeColumnPath(menu.route_path);
  columnMenu.value = menu;
  columnOptions.value = getColumnDefinitions(path);
  const saved = columnPermissions.value[path];
  columnSelection.value = saved ? [...saved] : columnOptions.value.map((item) => item.key);
  columnDialogVisible.value = true;
}

function saveColumnDialog() {
  if (!columnMenu.value) return;
  const path = normalizeColumnPath(columnMenu.value.route_path);
  columnPermissions.value = {
    ...columnPermissions.value,
    [path]: [...columnSelection.value],
  };
  columnDialogVisible.value = false;
}

function handleCancel() {
  drawerVisible.value = false;
}

async function handleDrawerSave() {
  try {
    if (props.roleId === 1) {
      ElMessage.warning("系统默认角色，不可操作");
      return;
    }
    const checkedIds = menuTreeTableRef.value?.getCheckedIds() ?? [];
    const warnings = missingPageAccess(checkedIds);
    if (warnings.length) {
      try {
        await ElMessageBox.confirm(
          `以下菜单没有勾选页面访问权限，保存后这些页面会被隐藏：${warnings.join("、")}`,
          "页面权限提示",
          {
            type: "warning",
            confirmButtonText: "仍然保存",
            cancelButtonText: "返回检查",
          }
        );
      } catch {
        return;
      }
    }

    loading.value = true;
    const menu_ids = expandMenuIdsWithAncestors(checkedIds, rawMenuTree.value);

    const submitData: permissionDataType = {
      role_ids: [props.roleId],
      menu_ids,
      data_scope: permissionState.value.data_scope,
      dept_ids:
        permissionState.value.data_scope === 4
          ? (deptTreeRef.value?.getCheckedKeys(true) as number[]) || []
          : [],
      column_permissions: columnPermissions.value,
    };

    await RoleAPI.setPermission(submitData);

    const userStore = useUserStore();
    await userStore.getUserInfo();

    drawerVisible.value = false;
    emit("saved");
  } catch (error: unknown) {
    console.error(error);
  } finally {
    loading.value = false;
  }
}

/** 将选中的菜单/按钮 ID 展开为包含所有祖先菜单的完整集合 */
function expandMenuIdsWithAncestors(checkedIds: number[], roots: MenuTable[]): number[] {
  const parentById = new Map<number, number | undefined>();
  const walk = (nodes: MenuTable[], parent: number | undefined) => {
    for (const n of nodes) {
      const id = n.id!;
      parentById.set(id, parent);
      if (n.children?.length) walk(n.children as MenuTable[], id);
    }
  };
  walk(roots, undefined);
  const out = new Set<number>();
  for (const id of checkedIds) {
    let cur: number | undefined = id;
    while (cur !== undefined) {
      out.add(cur);
      cur = parentById.get(cur);
    }
  }
  return [...out];
}

onMounted(async () => {
  await init();
});
</script>

<style scoped>
.role-perm-summary {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  padding: 0 20px 16px;
}

.role-perm-summary__item {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 10px 12px;
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}

.role-perm-summary__item strong {
  font-size: 17px;
  line-height: 1.2;
  color: var(--el-text-color-primary);
}

.role-perm-summary__item span {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.role-data-scope-hint {
  margin: -8px 0 10px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--el-text-color-secondary);
}

@media (max-width: 720px) {
  .role-perm-summary {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    padding-inline: 12px;
  }
}
</style>
