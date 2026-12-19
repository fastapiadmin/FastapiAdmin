---
layout: doc
outline: "deep"
title: FastApp 移动端开发指南
description: FastApp 移动端开发指南,基于 UniApp + Vue3 + Wot UI 实现 H5、微信小程序、Android/iOS App 三端统一开发,涵盖环境配置、组件使用、API 接入与发布流程。
---
# FastApp 移动端开发指南

## 📱项目概述

**FastApp** 是 FastapiAdmin 项目的移动端应用，基于 **Uni App** 框架开发，支持一套代码多端运行（包括 H5、微信小程序、支付宝小程序、App 等）。采用 Vue 3 + TypeScript + Vite 等现代化技术栈，集成了完善的代码规范和开发工具链，为开发者提供开箱即用的移动端开发解决方案。

### 核心功能

- **用户认证**：登录、注册、密码重置、权限管理
- **首页展示**：轮播图、快捷导航、通知公告、数据统计
- **工作台**：业务功能入口，支持权限控制
- **个人中心**：个人信息、设置、FAQ、问题反馈
- **数据统计**：实时访客数、浏览量等数据展示
- **主题切换**：支持深色/浅色主题切换

### 系统功能特性

- 🔐 **用户管理** - 支持用户注册、登录、权限管理等功能，提供完善的用户体系
- 📊 **数据统计** - 提供实时数据分析和可视化报表，帮助您更好地了解业务状况
- 📁 **文件管理** - 支持文件上传、下载、分类管理，提供安全的文件存储服务
- 🔔 **消息通知** - 实时消息推送和系统通知，确保您不会错过重要信息
- 🛡️ **权限控制** - 基于RBAC的权限管理模型，灵活控制用户访问权限
- 📝 **日志审计** - 完整的操作日志记录，便于追踪和审计用户行为

## 🛠️技术栈

| 技术 | 版本 | 说明 |
|------|------|------|
| Uni App | 3.0.0+ | 跨平台移动端开发框架 |
| Vue3 | 3.4.38+ | 前端框架（Composition API） |
| TypeScript | 5.5.4+ | 类型系统 |
| Vite | 5.2.8+ | 构建工具 |
| Pinia | 2.3.1+ | 状态管理 |
| Wot UI | 2.2.0+ | UI 组件库 |
| UnoCSS | 66.0.0+ | 原子化 CSS 引擎 |
| VueUse | 11.0.3+ | Vue Composition API 工具集合 |
| Alova | 3.5.1+ | 请求与状态管理 |

## 📁项目结构

```
frontend/app/
├─ src/
│  ├─ api/module_<模块>/        # 按业务划分的 API（module_ai、module_monitor、module_system）
│  ├─ components/               # 通用组件（GlobalToast、SkeletonPage、fa-puzzle-captcha 等）
│  ├─ composables/              # useAiChat、useListPage、useTabbarActive、useWxLogin 等
│  ├─ http/                     # http 实例、拦截器与请求适配
│  ├─ layouts/                  # default.vue、tabbar.vue
│  ├─ pages/                    # 主包页面：index、work、mine、login
│  ├─ subPages/                 # 分包页面：module_ai、module_system、about、setting
│  ├─ router/index.ts           # 路由与登录守卫
│  ├─ store/                    # userStore.ts、configStore.ts、themeStore.ts、persist.ts
│  ├─ locales/                  # i18n 文案
│  ├─ styles/                   # 全局样式
│  ├─ types/、utils/            # 公共类型与工具
│  ├─ pages.json                # 由 definePage 自动生成，勿手改
│  └─ main.ts、App.vue
├─ pages.config.ts              # uni-pages 配置
├─ manifest.config.ts           # manifest 配置入口
├─ vite.config.ts
├─ uno.config.ts
├─ tsconfig.json
├─ package.json
└─ scripts/                     # 构建辅助脚本（如 patch-mp-app-json.mjs）
```

## 🔧环境搭建

### 1. 环境要求

- **Node.js** >= 22
- **pnpm** >= 9

### 2. 安装依赖

```sh
# 进入项目目录
cd FastApp

# 安装项目依赖
pnpm install
```

### 3. 配置环境变量

在项目根目录创建 `.env` 文件配置环境变量：

```bash
# API 基础地址
VITE_API_BASE_URL=http://localhost:8001

# API 前缀
VITE_APP_BASE_API=/api

# 开发服务器端口
VITE_APP_PORT=5180
```

## 🚀开发流程

### 1. 启动开发服务器

#### H5 开发

```sh
# 启动 H5 开发服务器
pnpm run dev:h5

# 访问地址
# http://localhost:5180/app
```

#### 微信小程序开发

```sh
# 启动微信小程序开发服务器
pnpm run dev:mp-weixin

# 在微信开发者工具中导入项目目录：FastApp/dist/dev/mp-weixin
```

#### 其他平台开发

```sh
# 启动支付宝小程序开发服务器
pnpm run dev:mp-alipay

# 启动百度小程序开发服务器
pnpm run dev:mp-baidu

# 启动字节跳动小程序开发服务器
pnpm run dev:mp-toutiao

# 启动 QQ 小程序开发服务器
pnpm run dev:mp-qq
```

## 📚页面开发

### 1. 创建新页面

页面路由由 `@uni-helper/vite-plugin-uni-pages` 从页面中的 `definePage(...)` 自动生成到 `src/pages.json`，**不要手改生成的 `src/pages.json`**。主包页面放在 `src/pages/<页面>/index.vue`，业务分包页面放在 `src/subPages/<模块>/<页面>/index.vue`（分包根目录在 `vite.config.ts` 中配置）。

```ts
// src/pages/about/index.vue
definePage({
  name: 'about',
  style: { navigationBarTitleText: '关于' },
})
```

需要 tabBar 等布局时显式声明 `layout: 'tabbar'`。标题需要国际化时，在页面内调用 `useI18nNavTitle('...')`，不要把文案写进路由配置。新增或修改 `definePage` 后请重启/重新构建开发服务，让 `pages.json` 重新生成。

### 2. 路由管理

页面内使用 `@wot-ui/router` 的 `useRouter()`，优先按路由 `name` 跳转：

```ts
const router = useRouter()

router.push({ name: 'work-ticket-detail', query: { id: String(id) } }) // 普通页面
router.pushTab({ name: 'home' })                                      // tabBar 页面
router.replace({ name: 'login' })                                     // 替换当前页
```

路由守卫里的重定向必须显式带 `navType: 'replace'`（见 `src/router/index.ts`）：wot-ui router 会沿用原导航类型（例如 `pushTab`），否则会对非 tabBar 页执行 `switchTab` 而报错。

`useTabbarActive(route, tabKey, onActive?)` 只在当前页匹配 `route` 的 `onShow` 时执行回调，适合刷新 tab 数据（如切回首页时静默刷新工作台与公告）。

## 📡API 调用

### 1. 请求层

移动端统一使用 `src/http` 导出的 Alova 实例 `http`（底层是 `@alova/adapter-uniapp`）：

```ts
import { http } from '@/http'
```

- `beforeRequest` 自动注入 `Authorization`；401 的 token 刷新与登录跳转由 http 层统一处理。
- 响应已由 http 层解包（如 `PageResult<T>`）。
- 业务错误默认由 http 层统一提示；需要页面自行处理时传 `meta: { silent: true }`。

不要在页面里直接调用 `uni.request`，也不要手动拼 `/api/v1` 前缀。

### 2. API 接口定义

接口文件放在 `src/api/module_<模块>/<功能>.ts` 下，例如 `src/api/module_system/notice.ts`：

```ts
import { http } from '@/http'

export const NoticeAPI = {
  getPage(params?: Record<string, unknown>) {
    return http.Get<PageResult<NoticeItem>>('/system/notice/list', params)
  },
  markRead(noticeIds?: number[]) {
    return http.Post('/system/notice/read', noticeIds ? { notice_ids: noticeIds } : {})
  },
}
```

`src/api` **不在**自动导入范围内，必须显式 `import`。

### 3. 调用 API

```ts
import { NoticeAPI } from '@/api/module_system/notice'

const res = await NoticeAPI.getPage({ page_no: 1, page_size: 10 })
```

分页列表优先使用 `useListPage`，统一处理分页、loading、刷新与加载更多。

### 4. WebSocket 实时通信

AI 流式对话使用 WebSocket，封装在 `src/composables/useAiChat.ts`，**项目没有使用 STOMP**：

```ts
import { useAiChat } from '@/composables/useAiChat'

const streamChat = useAiChat()

await streamChat.sendMessage(
  { message: '你好', session_id: '1' },
  {
    onChunk: chunk => { /* 追加到 AI 消息 */ },
    onDone: () => { /* 收到 [DONE] / [STOPPED] */ },
    onError: msg => { /* 展示错误 */ },
  },
)

streamChat.stop()          // 停止本次生成
onUnload(() => streamChat.close())
```

- 地址由 `VITE_APP_WS_ENDPOINT`（未配置时从 `VITE_API_BASE_URL` 推导）加 `/ai/chat/ws?token=...` 组成；小程序不支持自定义 WebSocket subprotocol，因此 token 走 query。
- 协议：发送 `{"message":"...","session_id":"..."}` 或 `{"action":"stop"}`；接收内容分片、`[DONE]` 与 `[STOPPED]`。
- `isStreaming` 由 `useAiChat` 在 `[DONE]`、`[STOPPED]`、错误和断线时维护。`sendMessage()` 在“发送完成”后就返回，**不要在页面的 `finally` 里提前把它置为 `false`**，否则停止按钮会立即消失。

## 🔐认证管理

### 1. 登录

登录统一走 `useUserStore()`：`login()` 会调用登录接口、保存 access/refresh token 并拉取当前用户信息；成功后只需要跳转。

```ts
import { useUserStore } from '@/store/userStore'

const userStore = useUserStore()
await userStore.login({ username, password, captcha_key, captcha })
uni.reLaunch({ url: '/pages/index/index' })
```

微信登录请使用 `useWxLogin()` 或 `userStore.wxLogin(...)` / `wxPhoneLogin(...)`，不要在页面里自行保存 token。

### 2. 退出登录

```ts
await userStore.logout() // 调用注销接口，清理本地登录状态并 reLaunch 到登录页
```

### 3. 权限控制

- 页面访问由 `src/router/index.ts` 的登录守卫加后端接口鉴权控制，前端没有 `hasPermission` 之类的权限助手。
- 读取令牌使用 `userStore.getAccessToken()` / `getRefreshToken()`；不存在 `userStore.token` 字段。
- 当前移动端没有按钮级权限指令；如需新增，请以真实的 `UserInfo` 字段与后端返回的权限为依据。

## 🎨UI 组件

### 1. 使用 Wot UI

FastApp 使用 **Wot UI** 作为 UI 组件库，提供了丰富的移动端组件：

```vue
<template>
  <view class="page">
    <!-- 按钮 -->
    <wd-button type="primary" @click="handleClick">主要按钮</wd-button>
    
    <!-- 输入框 -->
    <wd-input v-model="value" placeholder="请输入内容" />
    
    <!-- 列表 -->
    <wd-list>
      <wd-list-item title="标题" value="值" />
      <wd-list-item title="标题2" value="值2" />
    </wd-list>
    
    <!-- 弹窗 -->
    <wd-popup v-model:visible="popupVisible" title="弹窗标题">
      <view>弹窗内容</view>
    </wd-popup>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';

const value = ref('');
const popupVisible = ref(false);

const handleClick = () => {
  popupVisible.value = true;
};
</script>
```

### 2. 使用 UnoCSS

FastApp 集成了 UnoCSS 原子化 CSS 引擎，支持类名方式快速开发：

```vue
<template>
  <view class="flex flex-col items-center p-4">
    <view class="text-xl font-bold mb-4">Hello FastApp</view>
    <view class="w-full max-w-md bg-white rounded-lg shadow-md p-4">
      <view class="text-gray-700">Welcome to FastApp</view>
    </view>
  </view>
</template>
```

### 3. 自定义组件

可以在 `src/components` 目录下创建自定义组件：

```vue
<!-- src/components/custom-button.vue -->
<template>
  <view class="custom-button" @click="$emit('click')">
    <slot></slot>
  </view>
</template>

<script setup lang="ts">
defineEmits(['click']);
</script>

<style scoped>
.custom-button {
  padding: 12rpx 24rpx;
  background-color: #007aff;
  color: #fff;
  border-radius: 8rpx;
  text-align: center;
}
</style>
```

## 📱多平台适配

### 1. 条件编译

使用 Uni App 的条件编译语法，可以为不同平台编写不同的代码：

```vue
<template>
  <view>
    <!-- #ifdef H5 -->
    <view>这是 H5 平台的内容</view>
    <!-- #endif -->
    
    <!-- #ifdef MP-WEIXIN -->
    <view>这是微信小程序平台的内容</view>
    <!-- #endif -->
    
    <!-- #ifdef APP-PLUS -->
    <view>这是 App 平台的内容</view>
    <!-- #endif -->
  </view>
</template>

<script setup lang="ts">
// #ifdef H5
console.log('H5 平台');
// #endif

// #ifdef MP-WEIXIN
console.log('微信小程序平台');
// #endif
</script>

<style scoped>
/* #ifdef H5 */
.view {
  font-size: 16px;
}
/* #endif */

/* #ifdef MP-WEIXIN */
.view {
  font-size: 28rpx;
}
/* #endif */
</style>
```

### 2. 平台特有 API

使用平台特有 API 时，需要注意添加条件编译：

```typescript
// 调用微信小程序特有 API
// #ifdef MP-WEIXIN
wx.getLocation({
  type: 'wgs84',
  success: (res) => {
    console.log('位置信息：', res);
  }
});
// #endif

// 调用 App 特有 API
// #ifdef APP-PLUS
plus.device.getInfo({
  success: (info) => {
    console.log('设备信息：', info);
  }
});
// #endif
```

## 🚀性能优化

### 1. 代码优化

- **减少页面层级**：尽量减少页面嵌套层级，最多不超过 5 层
- **按需加载**：使用分包加载、组件按需导入等方式减少初始包大小
- **避免频繁更新**：使用 `nextTick` 合并更新，避免频繁触发渲染
- **使用虚拟列表**：长列表使用虚拟列表，避免一次性渲染过多数据

### 2. 网络优化

- **缓存数据**：使用本地存储缓存不常变化的数据
- **请求合并**：合并多个请求，减少网络请求次数
- **延迟加载**：非关键资源延迟加载
- **使用 WebSocket**：实时数据使用 WebSocket，减少轮询

### 3. 存储优化

- **合理使用本地存储**：根据数据类型选择合适的存储方式（localStorage、sessionStorage、IndexedDB）
- **清理过期数据**：定期清理过期或无用的数据
- **加密敏感数据**：敏感数据（如 token）进行加密存储

## 📦打包发布

### 1. 构建生产版本

#### H5 构建

```bash
pnpm run build:h5

# 构建产物在 dist/build/h5 目录
```

#### 微信小程序构建

```bash
pnpm run build:mp-weixin

# 构建产物在 dist/build/mp-weixin 目录
```

#### 其他平台构建

```bash
# 构建支付宝小程序
pnpm run build:mp-alipay

# 构建百度小程序
pnpm run build:mp-baidu

# 构建字节跳动小程序
pnpm run build:mp-toutiao

# 构建 QQ 小程序
pnpm run build:mp-qq
```

### 2. 发布流程

#### H5 部署

1. 执行构建命令：`pnpm run build:h5`
2. 将 `dist/build/h5` 目录部署到 Web 服务器
3. 配置服务器支持 SPA 路由（如 Nginx 的 `try_files`）

#### 小程序发布

1. 执行对应平台的构建命令
2. 使用对应平台的开发者工具打开构建产物目录
3. 在开发者工具中上传代码并提交审核

#### App 打包

1. 使用 HBuilderX 打开项目
2. 配置 App 相关信息（图标、启动页等）
3. 选择云打包或本地打包
4. 下载安装包并发布到应用商店

## 🐛常见问题及解决方案

### 1. 开发环境问题

**问题**：H5 开发时跨域错误
**解决方案**：在 `vite.config.ts` 中配置代理：

```typescript
// vite.config.ts
proxy: {
  [env.VITE_APP_BASE_API]: {
    changeOrigin: true,
    target: env.VITE_API_BASE_URL,
  },
}
```

**问题**：微信小程序开发时 API 请求失败
**解决方案**：在微信公众平台设置合法域名，或在开发者工具中开启「不校验合法域名」选项。

### 2. 运行时问题

**问题**：页面白屏
**解决方案**：检查是否有语法错误、API 调用错误，查看控制台日志。

**问题**：数据加载失败
**解决方案**：检查网络连接，API 地址是否正确，后端服务是否正常。

**问题**：样式错乱
**解决方案**：检查样式代码，使用条件编译适配不同平台。

### 3. 发布问题

**问题**：微信小程序审核失败
**解决方案**：根据审核反馈修改代码，确保符合微信小程序规范。

**问题**：包大小超过限制
**解决方案**：使用分包加载、按需导入组件、压缩资源等方式减少包大小。

## 📚代码规范

项目集成了完善的代码规范工具：

```bash
# ESLint 检查
pnpm run lint

# ESLint 自动修复
pnpm run lint:fix

# TypeScript 类型检查
pnpm run type-check
```

## 📚自动导入

项目配置了自动导入，以下内容无需手动导入：

- Vue 3 API（`ref`, `computed`, `watch` 等）
- uni-app API（`uni.request`, `uni.navigateTo` 等）
- Pinia（`defineStore`, `storeToRefs` 等）
- 路由（`useRouter`, `useRoute` 等）
- 组件库工具（`useToast`, `useDialog`, `useNotify` 等）
- `src/composables` 目录下的组合式函数
- `src/utils` 目录下的工具函数
- `src/store` 目录下的 Pinia store
- 注意：`src/api` 目录下的 API 函数**不会**自动导入，需显式 `import`

## 📚参考文档

- **Uni App 官方文档**：[https://uniapp.dcloud.io/](https://uniapp.dcloud.io/)
- **Wot UI 文档**：[https://wot-ui.cn/](https://wot-ui.cn/)
- **Vue3 官方文档**：[https://cn.vuejs.org/](https://cn.vuejs.org/)
- **TypeScript 官方文档**：[https://www.typescriptlang.org/](https://www.typescriptlang.org/)
- **微信小程序开发文档**：[https://developers.weixin.qq.com/miniprogram/dev/framework/](https://developers.weixin.qq.com/miniprogram/dev/framework/)

## 🤝贡献指南

欢迎为 FastApp 项目贡献代码！请遵循以下步骤：

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启 Pull Request

## 📄许可协议

FastApp 项目采用 MIT 许可协议，详见 [LICENSE](https://github.com/fastapiadmin/FastApp/blob/master/LICENSE) 文件。
