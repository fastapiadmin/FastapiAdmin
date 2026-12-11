<!-- 角色授权：宽屏矩阵布局；数据范围仍按角色统一设置 -->
<template>
  <FaDrawer
    v-model="drawerVisible"
    :title="'【' + props.roleName + '】权限分配'"
    :size="drawerSize"
    drawer-class="role-permission-drawer"
    destroy-on-close
    @close="handleCancel"
  >
    <div class="role-permission-panel">
      <div class="role-permission-head">
        <div class="role-permission-current">
          <span class="role-permission-current__label">当前角色</span>
          <ElTag type="primary" effect="plain">{{ props.roleName }}</ElTag>
        </div>
        <ElButton type="primary" :loading="loading" @click="handleDrawerSave"> 保存配置 </ElButton>
      </div>

      <div class="role-permission-scope">
        <div class="role-permission-scope__title">数据范围</div>
        <ElSelect v-model="permissionState.data_scope" class="role-permission-scope__select">
          <ElOption :key="1" label="仅本人数据权限" :value="1" />
          <ElOption :key="2" label="本部门及以下数据权限" :value="2" />
          <ElOption :key="3" label="全部数据权限" :value="3" />
          <ElOption :key="4" label="自定义部门及子部门" :value="4" />
        </ElSelect>
        <span class="role-permission-scope__hint">统一应用于该角色，不按菜单单独设置</span>
        <ElTree
          v-if="permissionState.data_scope === 4"
          ref="deptTreeRef"
          class="role-dept-tree"
          :data="deptTree"
          node-key="id"
          show-checkbox
          default-expand-all
          :props="{ label: 'name', children: 'children' }"
        />
      </div>

      <div class="role-permission-body">
        <FaMenuTreeTable
          ref="menuTreeTableRef"
          :menu-tree="rawMenuTree"
          :checked-ids="menuCheckedIds"
          :loading="loading"
        />
      </div>
    </div>

    <template #footer>
      <div class="dialog-footer">
        <ElButton @click="handleCancel">取 消</ElButton>
      </div>
    </template>
  </FaDrawer>
</template>

<script setup lang="ts">
import RoleAPI, { permissionDataType } from "@/api/module_system/role";
import MenuAPI, { MenuTable } from "@/api/module_system/menu";
import DeptAPI, { type DeptTable } from "@/api/module_system/dept";
import { DeviceEnum } from "@/enums/settings/device.enum";
import { useUserStore, useAppStore } from "@stores";
import { ElMessage, ElTree } from "element-plus";
import type FaMenuTreeTable from "@/components/navigation/fa-menu-tree-table/index.vue";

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
const drawerSize = computed(() =>
  appStore.device === DeviceEnum.DESKTOP ? "min(1440px, 96vw)" : "94%"
);

const drawerVisible = computed({
  get: () => props.modelValue,
  set(v) {
    emit("update:modelValue", v);
  },
});

const loading = ref(false);
const rawMenuTree = ref<MenuTable[]>([]);
const menuCheckedIds = ref<number[]>([]);
const deptTree = ref<DeptTable[]>([]);
const deptTreeRef = ref<InstanceType<typeof ElTree>>();
const menuTreeTableRef = ref<InstanceType<typeof FaMenuTreeTable>>();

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
    await nextTick();
    deptTreeRef.value?.setCheckedKeys(permissionState.value.dept_ids || []);
  } catch {
    // 已由全局拦截器提示
  } finally {
    loading.value = false;
  }
};

function handleCancel() {
  drawerVisible.value = false;
}

async function handleDrawerSave() {
  try {
    if (props.roleId === 1) {
      ElMessage.warning("系统默认角色，不可操作");
      return;
    }
    loading.value = true;

    const checkedIds = menuTreeTableRef.value?.getCheckedIds() ?? [];
    const menu_ids = expandMenuIdsWithAncestors(checkedIds, rawMenuTree.value);

    const submitData: permissionDataType = {
      role_ids: [props.roleId],
      menu_ids,
      data_scope: permissionState.value.data_scope,
      dept_ids:
        permissionState.value.data_scope === 4
          ? (deptTreeRef.value?.getCheckedKeys(true) as number[]) || []
          : [],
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

<style lang="scss" scoped>
.role-permission-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.role-permission-head {
  display: flex;
  gap: 16px;
  align-items: center;
  justify-content: space-between;
  padding: 4px 0 14px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.role-permission-current {
  display: flex;
  gap: 10px;
  align-items: center;
}

.role-permission-current__label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.role-permission-scope {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  padding: 12px 0;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.role-permission-scope__title {
  font-size: 13px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.role-permission-scope__select {
  width: 220px;
}

.role-permission-scope__hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.role-permission-body {
  display: flex;
  flex: 1;
  min-height: 0;
  padding-top: 12px;
}

.role-dept-tree {
  width: 100%;
  max-height: 150px;
  overflow: auto;
  padding: 8px;
  margin-top: 4px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
}
</style>
