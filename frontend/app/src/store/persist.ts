import type { PiniaPluginContext } from 'pinia'

function persist({ store }: PiniaPluginContext, excludedIds: string[]) {
  // 检查当前store的id是否在排除列表中
  const isExcluded = excludedIds.includes(store.$id)

  // 如果当前store的id在排除列表中，则不进行持久化
  if (isExcluded) {
    return
  }

  // 暂存State
  let persistState = CommonUtil.deepClone(store.$state)
  // 从缓存中读取
  const storageState = uni.getStorageSync(store.$id)
  if (storageState) {
    persistState = storageState
  }
  // 使用 $patch 回填持久化状态：响应式更新且保留当前默认值（浅合并），
  // 避免直接赋值 $state 绕过 Pinia 内部状态管理（DevTools 状态异常/丢失响应式）
  store.$patch(persistState)
  store.$subscribe(() => {
    // 在存储变化的时候将store缓存
    uni.setStorageSync(store.$id, CommonUtil.deepClone(store.$state))
  })
}

export function persistPlugin(context: PiniaPluginContext) {
  // 调用persist函数，并传入排除列表
  // theme 需要持久化：手动主题/主题色/跟随系统设置在重启后应保留
  persist(context, ['temp'])
}
