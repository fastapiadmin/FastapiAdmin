---
name: pinia-store-generator
description: 创建符合 FastapiAdmin frontend/app 规范的 Pinia Store（src/store/{name}Store.ts）
---

# Pinia Store 生成器（frontend/app）

`frontend/app` 的状态管理统一用 **Pinia Options Store**（`state` / `getters` / `actions`），store 放在 `src/store/`。

## 目录

```text
src/store/
├── persist.ts          # persistPlugin：按 store id 自动持久化到 uni storage
├── configStore.ts      # 示例：useConfigStore = defineStore('appConfig', ...)
├── themeStore.ts       # 示例：useThemeStore = defineStore('theme', ...)
├── userStore.ts        # 示例：useUserStore = defineStore('appUserInfo', ...)
└── {name}Store.ts      # 新建的 store
```

- 文件名 `{name}Store.ts`，导出 `use{Name}Store`。
- store id 用字符串（如 `'appUserInfo'`），**它同时是持久化的 storage key**。

## 模板

```ts
// src/store/{name}Store.ts
import { defineStore } from 'pinia'
import XxxAPI from '@/api/module_x/xxx'

export interface {Name}State {
  data: {DataType} | null
  loading: boolean
  error: Error | null
}

export const use{Name}Store = defineStore('{name}', {
  state: (): {Name}State => ({
    data: null,
    loading: false,
    error: null,
  }),

  getters: {
    isLoaded: state => state.data !== null,
    hasError: state => state.error !== null,
  },

  actions: {
    setData(data: {DataType} | null) {
      this.data = data
    },

    async fetchData() {
      this.loading = true
      this.error = null
      try {
        // API 模块返回的就是业务数据（http 层已解包 { code, data, msg }）
        this.data = await XxxAPI.getDetail(1)
      }
      catch (err) {
        this.error = err as Error
      }
      finally {
        this.loading = false
      }
    },

    reset() {
      this.$reset()
    },
  },
})
```

- 类型 `{Name}State` 可放 `src/types/` 或同文件；接口类型跟随 API 模块（`@/api/...`）。
- 不要用 `useRequest(Apis.xxx)` 这类旧 wot-starter 写法；项目 API 在 `src/api/module_<模块>/`，直接 `await`。

## 持久化：persistPlugin 自动生效

- `src/main.ts`：`pinia.use(persistPlugin)`。
- `src/store/persist.ts`：启动时 `uni.getStorageSync(store.$id)` → `store.$patch(...)`；`$subscribe` 时 `uni.setStorageSync(store.$id, deepClone(store.$state))`。
- **默认所有 store 都持久化**，不用写 `persist: ...`，也**没有** `createPersistedState` 这个函数。
- 排除名单在 `persist(context, ['temp', 'theme'])`：当前排除 `temp` 与 `theme`。不想持久化就把 store id 加入这个数组。
- 主题由 `themeStore` 自己管理（id 是 `theme`，在排除名单里）。
- 敏感数据不要交给 store 持久化（token 在 `@/utils/storage` 的 `Storage` 里单独存取，见 `userStore`）。

## 在组件 / composable 中使用

```ts
const store = use{Name}Store()
const { data, loading } = storeToRefs(store) // 保持响应性
await store.fetchData()
```

- `src/store` 在 `vite.config.ts` `AutoImport.dirs` 中，`use{Name}Store` / `storeToRefs` 可自动导入；显式 `import` 也可以。
- 复杂逻辑建议再封装到 `src/composables/use{Name}.ts`（参考 `vue-composable-creator`）。
- 命名：`use{Name}Store`，不要与现有 store 重名（`useConfigStore` / `useThemeStore` / `useUserStore`）。
