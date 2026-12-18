---
name: alova-api-module
description: 在 FastapiAdmin 移动端 frontend/app 的 Alova 请求层上新增或修改 API 模块（src/api/module_<模块>/<功能>.ts）
---

# Alova API 模块（frontend/app）

`frontend/app` 用 **Alova**（`createAlova` + `@alova/adapter-uniapp`）发请求，但目录**不是**旧版 wot-starter 的 `src/api/core` + `apiDefinitions.ts`。以当前代码为准：`src/http/` 是统一实例，`src/api/module_<模块>/<功能>.ts` 是业务 API。

## 目录

```text
frontend/app/src/
├── http/
│   ├── index.ts              # 导出 http（= alovaInstance）
│   ├── adapters/alova.ts     # createAlova：baseURL、超时、Bearer、401 刷新、错误提示
│   ├── types.ts              # IResponse / PageParams / CustomRequestOptions
│   └── tools/                # enum / queryString
└── api/
    ├── module_ai/chat.ts
    ├── module_monitor/{dashboard.ts,server.ts}
    └── module_system/{auth.ts,notice.ts,params.ts,ticket.ts,user.ts,version.ts}
```

- 新增：`src/api/module_<模块>/<功能>.ts`，导出 `XxxAPI` 对象（如 `NoticeAPI`），用 `import { http } from '@/http'`。
- **不要**新建 `src/api/core`、`apiDefinitions.ts`、`createApis.ts`、`src/api/mock`：当前仓库没有这些目录，也没有 `alova.config.ts`（`alova-gen` 脚本虽在 package.json 中，但以手写 API 模块为准）。

## 写一个 API 模块

```ts
// src/api/module_system/notice.ts
import { http } from '@/http'

const SYSTEM_BASE = '/system'

export interface NoticeItem {
  id: number
  title: string
  content: string
}

export interface NoticeForm {
  title: string
  content: string
}

export const NoticeAPI = {
  getPage(params?: Record<string, any>) {
    return http.Get<PageResult<NoticeItem>>(`${SYSTEM_BASE}/notice/list`, params)
  },
  getDetail(id: number) {
    const method = http.Get<NoticeItem>(`${SYSTEM_BASE}/notice/detail/${id}`)
    method.config.cacheFor = 0 // 关闭 alova 的 GET 缓存（详情要实时数据时）
    return method
  },
  create(data: NoticeForm): Promise<NoticeItem> {
    return http.Post(`${SYSTEM_BASE}/notice/create`, data)
  },
  update(id: number, data: NoticeForm): Promise<void> {
    return http.Put(`${SYSTEM_BASE}/notice/update/${id}`, data)
  },
  remove(ids: number[]): Promise<void> {
    return http.Delete(`${SYSTEM_BASE}/notice/delete`, ids)
  },
}
```

- 类型（`NoticeItem`、`NoticeForm` 等）可写在同一文件或 `src/types/`；全局 `PageResult<T>` 在 `src/types/global.d.ts`，字段是 `{ items, total, page_no?, page_size?, has_next? }`（列表用 `items`，不是 `list`）。
- 页面里直接 `await NoticeAPI.getPage({ page_no: 1, page_size: 10 })` 即可拿到业务数据。

## http 层已经做了什么（不要重复做）

- baseURL = `API_DOMAINS.DEFAULT + import.meta.env.VITE_APP_BASE_API`（dev/prod 为 `/api/v1`）；业务路径写 `/system/...`、`/ai/chat/...`，不要写 `/api/v1`。
- 响应拦截器已把 `{ code, data, msg }` 解包成 `data`：返回的 `Promise<T>` 就是业务数据，不要再取 `.data`。
- 自动注入 `Authorization: Bearer <token>`（`beforeRequest`）；`meta.ignoreAuth` 可跳过（登录/验证码/刷新令牌）。
- 401 自动刷新 token 并重放并发请求；非 200 / `code !== SUCCESS` 会 `throwApiError` 并 `useGlobalToast().error(msg)`。
- 想自己处理错误（如聊天页内联展示）：`http.Post(url, data, { meta: { silent: true } })`（见 `module_ai/chat.ts` 的 `sendMessage`）。
- `meta.domain` 可覆盖 baseURL 走另一个域名。
- `http.Get/Post/Put/Delete` 返回的是 Alova Method（可被 `useRequest` / `usePagination` 消费），也可直接 `await`。

## 列表分页：用 useListPage

列表接口统一 `page_no` / `page_size` → `{ items, total }`。页面里优先复用 `src/composables/useListPage.ts`，不要手写 alova `usePagination`：

```ts
const { list, total, loading, loadData, refreshData, reload, loadNext } = useListPage<NoticeItem>({
  fetcher: ({ page_no, page_size }) => NoticeAPI.getPage({ page_no, page_size }),
})
```

`useListPage` 已禁用 GET 缓存、`immediate: false`（由页面 onLoad / 搜索 / 翻页触发），并从 `PageResult.items/total` 取值。`useRequest` / `usePagination` 由自动导入提供（来源 `alova/client`），但项目里一般用 `useListPage`。

## 检查

- `pnpm run type-check`；改了页面交互再跑 `pnpm run lint`。
