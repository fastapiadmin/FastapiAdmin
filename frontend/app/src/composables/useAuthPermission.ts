import type { MenuTable } from '@/api/module_system/user'
import { computed } from 'vue'
import { useUserStore } from '@/store/userStore'

/** 从当前用户菜单树收集权限标识（含按钮节点） */
export function collectMenuPermissions(menus?: MenuTable[]): Set<string> {
  const result = new Set<string>()
  const walk = (nodes?: MenuTable[]) => {
    nodes?.forEach((node) => {
      if (node.permission)
        result.add(node.permission)
      walk(node.children)
    })
  }
  walk(menus)
  return result
}

/**
 * 移动端权限判断：超管放行；普通用户按菜单树中的 permission 判断。
 * 与后端 AuthPermission 的「满足任一权限」语义保持一致。
 */
export function useAuthPermission() {
  const userStore = useUserStore()
  const permissions = computed(() => collectMenuPermissions(userStore.userInfo?.menus))

  function hasPermission(required: string | string[]): boolean {
    if (userStore.userInfo?.is_superuser)
      return true
    const requiredList = (Array.isArray(required) ? required : [required]).filter(Boolean)
    if (!requiredList.length)
      return true
    return requiredList.some(code => permissions.value.has(code))
  }

  return { hasPermission }
}
