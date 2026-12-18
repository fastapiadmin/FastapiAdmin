---
name: global-feedback
description: frontend/app 全局反馈（Toast 轻提示 / Message 确认弹窗 / Loading 加载）的正确用法
---

# 全局反馈（frontend/app）

三个反馈能力都是 `src/composables/` 下的 Pinia Store，已配置自动导入；全局组件挂在 `src/App.ku.vue` 的 `<wd-config-provider>` 里：`<global-loading />`、`<global-toast />`、`<global-message />`、`<global-dialog />`。

| 能力 | Composable | 动作 |
| --- | --- | --- |
| 轻提示 Toast | `useGlobalToast()` | `show` / `success` / `error` / `info` / `warning` / `close` |
| 确认弹窗 Message | `useGlobalMessage()` | `show(options)` / `close()` |
| 加载 Loading | `useGlobalLoading()` | `loading(option)` / `close()` |

## useGlobalToast

```ts
import { useGlobalToast } from '@/composables/useGlobalToast'

const { show, success, error, info, warning, close } = useGlobalToast()

success('保存成功')
error('删除失败')
show('这是一条提示')
show({ msg: '自定义提示', duration: 3000, iconName: 'success', position: 'middle', direction: 'vertical' })
```

- 所有方法都接受 `ToastOptions | string`，传字符串就是 `msg`。
- 常用选项：`duration`（默认 1500/2000）、`position: 'top' | 'middle' | 'bottom'`（默认 middle）、`direction: 'horizontal' | 'vertical'`、`iconName`。
- `wot-ui` 的 `ToastOptions` 类型，`success`/`error`/`info`/`warning` 已内置 `iconName`。

## useGlobalMessage

**只有 `show(options)` 和 `close()` 两个 action**（没有 `confirm()`）。选项类型 `GlobalMessageOptions`：

```ts
import { useGlobalMessage } from '@/composables/useGlobalMessage'

const { show, close } = useGlobalMessage()

show({
  title: '提示',
  content: '确定要删除吗？',       // 注意是 content，不是 msg
  type: 'confirm',                 // 'alert' | 'confirm'；默认 alert
  showCancel: true,                // 不传时：type === 'confirm' 才显示取消按钮
  confirmText: '确定',
  cancelText: '取消',
  success: ({ confirm, cancel }) => {
    if (confirm) doDelete()
  },
  fail: (err) => {
    console.error(err)
  },
})
```

- 底层调用 `uni.showModal`；`success` 收到 `{ confirm: boolean, cancel: boolean }`。
- 只有"触发页 == 当前页"才会弹出（`currentPage === currentPath`），避免跨页误弹。
- 需要 Promise 时自己包一层：

```ts
const confirmed = await new Promise<boolean>((resolve) => {
  show({ title: '提示', content: '确定要删除吗？', type: 'confirm',
    success: ({ confirm }) => resolve(Boolean(confirm)),
    fail: () => resolve(false) })
})
```

## useGlobalLoading

```ts
import { useGlobalLoading } from '@/composables/useGlobalLoading'

const { loading, close } = useGlobalLoading()

loading('数据加载中...')            // 或 loading({ msg: '...', duration: 0, cover: true })
try { await doSomething() } finally { close() }
```

- 只有 `loading(option)` 与 `close()` 两个 action（不是 `show` / `hide`）。
- `loading()` 默认 `iconName: 'loading'`、`duration: 0`、`cover: true`、`position: 'middle'`、`show: true`。
- 还有 `useGlobalDialog()`（`src/composables/useGlobalDialog.ts`）和挂载的 `<global-dialog />` 可做自定义弹窗。

## 注意事项

- 这些 composable 基于 Pinia Store 实现，**在 setup 或函数内部调用**（`const { success } = useGlobalToast()`）；顶层模块作用域调用会在 Pinia 激活之前失败。
- 支持跨页面调用；同一时刻只显示一个实例。
- 已经配置自动导入（`vite.config.ts` 的 `AutoImport.dirs` 含 `src/composables`），但显式 import 更清楚。
- 不要直接调 `uni.showToast`；错误提示已由 http 层（`src/http/adapters/alova.ts` 的 `notifyError`）统一走 `useGlobalToast().error()`。
