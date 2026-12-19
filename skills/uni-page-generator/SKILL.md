---
name: uni-page-generator
description: 基于项目规范快速生成 uni-app 页面
---

# uni-app 页面生成器

快速创建符合 FastapiAdmin `frontend/app` 项目规范的 uni-app 页面。

## 使用场景

- 创建主包页面 (`src/pages/`，TabBar 页等)
- 创建分包页面 (`src/subPages/`)
- 自动配置路由和布局

## 页面模板

### 基础页面

```vue
<script setup lang="ts">
definePage({
  name: '页面名称',           // 路由 name，用于编程式导航
  layout: 'default',         // 布局：'default' | 'tabbar'
  style: {
    navigationBarTitleText: '页面标题',
  },
})

const router = useRouter()
</script>

<template>
  <view class="p-3">
    <!-- 页面内容 -->
  </view>
</template>
```

### TabBar 页面

```vue
<script setup lang="ts">
definePage({
  name: 'home',
  layout: 'tabbar',          // 使用 tabbar 布局
  style: {
    navigationBarTitleText: '首页',
  },
})
</script>

<template>
  <view class="box-border py-3">
    <!-- TabBar 页面内容 -->
  </view>
</template>
```

## 目录结构

```
src/
├── pages/              # 主包页面（TabBar 页面）
│   ├── index/
│   │   └── index.vue
│   ├── login/ work/ mine/
│   └── ...
├── subPages/           # 分包（vite.config.ts 的 subPackages: ['src/subPages']）
│   ├── about/
│   ├── setting/
│   ├── module_ai/{chat,ai-models}/
│   └── module_system/{tickets,ticket-detail,notices,profile}/
└── layouts/{default.vue,tabbar.vue}
```

## 创建步骤

1. **确定页面位置**
   - TabBar 页面 → `src/pages/{name}/index.vue`（现有 `index`(home) / `work` / `mine` / `login`）
   - 普通/业务页面 → `src/subPages/module_<模块>/{name}/index.vue`

2. **使用 definePage 宏**
   - 配置 `name` 用于编程式导航
   - 配置 `layout` 选择布局
   - 配置 `style` 设置导航栏（`navigationBarTitleText`、`enablePullDownRefresh` 等）
   - 页面标题可用 `useI18nNavTitle('ns.key')` 走 i18n（参见现有页面）

3. **页面跳转**
```typescript
const router = useRouter()

// 使用 name 跳转
router.push({ name: 'detail' })

// 使用 path 跳转
router.push('/subPages/setting/index')

// 带参数跳转
router.push({ name: 'detail', query: { id: '123' } })
```

## 注意事项

- 分包根目录已在 `vite.config.ts` 的 `UniHelperPages({ subPackages: ['src/subPages'] })` 中注册；往 `src/subPages/` 下加页面无需改路由配置（自动生成 `src/uni-pages.d.ts`）
- 页面文件名用 `index.vue`（如 `src/subPages/module_system/tickets/index.vue`）
- 页面通过 `definePage({ name, layout?, style })` 宏声明路由；`layout: 'tabbar'` 只用于 TabBar 页，其余默认布局 `default`
- 请求走 `@/api/module_<模块>/<功能>.ts`（见 `alova-api-module`），列表分页用 `useListPage`，全局提示用 `useGlobalToast` / `useGlobalMessage`
- 使用 UnoCSS 原子化样式
