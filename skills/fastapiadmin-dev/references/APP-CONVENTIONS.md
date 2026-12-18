# frontend/app（uni-app 移动端）约定

本文件是移动端 `frontend/app` 的通用约定，已按当前代码核实（`.workbuddy/rules/*` 的旧引用已修正）。
Web 管理后台的约定见 `ELEMENT-PLUS-SPEC.md`、`FRONTEND-STYLE-SPEC.md` 等。

## 技术栈与目录

- Vue 3 + TypeScript + Vite + uni-app（H5 / 微信小程序）
- UI：**@wot-ui/ui（Wot UI v2，`wd-*` 组件）**，不是 `wot-design-uni`；另有 `@wot-ui/router`、`@wot-ui/unocss-preset`
- 状态：Pinia；请求：Alova（`@alova/adapter-uniapp`）；样式：UnoCSS；i18n：vue-i18n

```text
frontend/app/
├─ src/
│  ├─ pages/            # 主包页面：index(home) / login / work / mine
│  ├─ subPages/         # 分包：about / setting / module_ai/{chat,ai-models}
│  │                    #       module_system/{tickets,ticket-detail,notices,profile}
│  ├─ layouts/          # default.vue / tabbar.vue
│  ├─ components/  composables/  store/  api/  http/  router/
│  ├─ types/  utils/  constants/  locales/  styles/
│  ├─ theme.json  pages.json  uni-pages.d.ts
│  └─ App.ku.vue
├─ vite.config.ts  uno.config.ts  pages.config.ts  manifest.config.ts
└─ package.json
```

注意：**没有** `src/api/core`、`apiDefinitions.ts`、`src/api/mock`、`src/subEcharts`、`useManualTheme.ts`、`alova.config.ts`；请求层就在 `src/http/`。

## 常用命令

```bash
cd frontend/app
pnpm install
pnpm dev                 # uni
pnpm dev:mp-weixin       # uni -p mp-weixin
pnpm build:h5
pnpm build:mp-weixin     # 之后执行 node scripts/patch-mp-app-json.mjs
pnpm type-check          # vue-tsc --noEmit
pnpm lint                # eslint .
pnpm lint:fix
```

接口前缀来自 `.env.development` / `.env.production` 的 `VITE_APP_BASE_API=/api/v1`。

## 页面与路由

- 页面用 `definePage({ name, layout?, style })` 宏声明（例：`src/pages/index/index.vue` 的 `name: 'home'`, `layout: 'tabbar'`）。
- 路由由 `@uni-helper/vite-plugin-uni-pages` 自动生成：`vite.config.ts` 里 `UniHelperPages({ dts: 'src/uni-pages.d.ts', subPackages: ['src/subPages'], exclude: ['**/components/**/*.*'] })`。
  往 `src/subPages/` 下加页面**不用**手改路由表。
- `src/router/index.ts`：`createRouter({ routes: generateRoutes() })`（`virtual:uni-pages` 的 `pages` / `subPackages`，path 前缀 `/`）。
- 守卫：`userStore.isLoggedIn()`；未登录 → `next({ path: '/pages/login/index', navType: 'replace' })`。
  **守卫重定向必须写 `navType`**（wot-ui router 会沿用原导航类型，否则 pushTab 会被用于非 tabBar 页而报错）。
- TabBar 页跳转用 `router.pushTab({ name: 'home' })`；普通页 `router.push({ name, query })`。
- 布局由 `vite-plugin-uni-layouts` 提供：`src/layouts/default.vue`、`tabbar.vue`。
- 页面标题可用 `useI18nNavTitle('ns.key')` 走 i18n。

## API 层（Alova）

- `import { http } from '@/http'`（`src/http/index.ts` → `export const http = alovaHttp`，来自 `src/http/adapters/alova.ts`）。
- `createAlova({ baseURL: API_DOMAINS.DEFAULT + import.meta.env.VITE_APP_BASE_API, ...AdapterUniapp(), timeout: 10000, statesHook: VueHook, beforeRequest, responded })`
  - `beforeRequest`：自动加 `Authorization: Bearer <token>`；`meta.ignoreAuth` 跳过；`meta.domain` 切域。
  - `responded`：成功直接 `return data`（已解包）；401 走刷新 token + 重放；业务失败抛 `throwApiError`，
    除非请求 `meta.silent: true`，否则自动 `useGlobalToast().error(...)`。
- 一个功能一个文件：`src/api/module_<模块>/<功能>.ts`，如 `src/api/module_system/notice.ts`：
  `const NOTICE_BASE = '/system'`；`http.Get<PageResult<NoticeItem>>(\`${NOTICE_BASE}/notice/list\`, params)`；`http.Post` / `http.Put` / `http.Delete`；详情可设 `method.config.cacheFor = 0`。
- `PageResult<T>`（`src/types/global.d.ts`）：`{ items: T[]; total: number; page_no?: number; page_size?: number; has_next?: boolean }`。
- 列表分页用 `useListPage`：

```ts
const { list, total, loading, error, loadData, refreshData, reload, pageParams } = useListPage({
  fetcher: params => NoticeAPI.getList(params),
  pageSize: 10,
})
```

  入参 `{ fetcher, pageSize?, onError? }`；返回 `list, total, loading, error, pageParams, loadData, refreshData, reload, loadPrev, loadNext, toFirst`（内部是 alova `usePagination`，`cacheFor = 0`）。
- AutoImport 已注册 vue / vueuse / pinia / uni-app、`@wot-ui/router`（createRouter、useRouter、useRoute）、`@wot-ui/ui`（useToast、useDialog、useNotify）、`alova/client`（usePagination、useRequest），并可自动导入 `src/composables`、`src/store`、`src/utils`；显式 import 也可以。

## 状态管理（Pinia）

- 文件 `src/store/{name}Store.ts`，导出 `use{Name}Store = defineStore('<id>', { state, getters, actions })`（Options Store）。
- 现有 store id：`appConfig`（configStore）、`theme`（themeStore）、`appUserInfo`（userStore）。
- 持久化由 `persistPlugin` 自动接管（`src/main.ts` 中 `pinia.use(persistPlugin)`，`src/store/persist.ts`）：
  启动 `uni.getStorageSync(store.$id)` → `$patch`；`$subscribe` → `uni.setStorageSync(store.$id, ...)`。
  **默认全部持久化**，key 就是 store id；排除名单是 `['temp', 'theme']`。**没有** `createPersistedState`。
- 组件里用 `storeToRefs(store)` 保持响应性；复杂逻辑封装到 `src/composables/use{Name}.ts`。

## 全局反馈与样式

- 全局反馈（`src/composables/` 下的 Pinia store）：`useGlobalToast()`（show/success/error/info/warning/close）、
  `useGlobalMessage()`（**show(options) / close()**，options：content/type/showCancel/confirmText/cancelText/success({confirm,cancel})/fail）、
  `useGlobalLoading()`（loading(option) / close()）。组件挂载在 `src/App.ku.vue`：`<global-toast />`、`<global-message />`、`<global-loading />`、`<global-dialog />`。
  不要直接调 `uni.showToast`。
- 样式优先 UnoCSS 原子类（`presetUni` + `presetWot` + `presetIcons`）；主题用 `useTheme()`（theme / isDark / toggleTheme / openThemeColorPicker / currentThemeColor / themeVars），
  在 `<wd-config-provider :theme="theme" :theme-vars="themeVars">` 使用；主题色配置在 `src/theme.json`。
- 中英文文案在 `src/locales/`，改文案两端同步。

## 移动端技能

`skills/` 下与本目录相关的技能：`alova-api-module`、`global-feedback`、`pinia-store-generator`、`uni-page-generator`、`vue-composable-creator`、`wot-router-usage`（索引见 `skills/README.md`）。

## 校验

```bash
node scripts/validate-skills.mjs
```
