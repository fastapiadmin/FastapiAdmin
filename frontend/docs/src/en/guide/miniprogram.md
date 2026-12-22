---
layout: doc
outline: "deep"
title: Miniprogram Development Guide
description: "Mobile dev guide: UniApp + Vue3 + Wot UI, H5/WeChat/Alipay mini-programs, App builds."
---
# Miniprogram Development Guide

## 📋Project Overview

FastApp is the mobile application component of FastapiAdmin, based on **Uni App + Vue3 + TypeScript + Wot UI**, supporting multi-platform deployment including WeChat Mini Program, Alipay Mini Program, Web H5, iOS, and Android.

### Core Features

- **Cross-platform Development**: Write once, run on multiple platforms
- **Modern Technology Stack**: Vue3 Composition API, TypeScript
- **Rich UI Components**: Based on Wot UI, optimized for mobile
- **Unified Login**: Support for multiple login methods
- **Personal Center**: User information management, avatar upload
- **Workbench**: Quick access to commonly used functions
- **Message Push**: Real-time message notification
- **API Integration**: Seamless integration with FastapiAdmin backend
- **Responsive Design**: Adaptive layout for different screen sizes
- **Performance Optimization**: Code splitting, lazy loading, etc.

## 🛠️Technology Stack

| Category | Technology | Version | Description |
|---------|------------|---------|-------------|
| **Framework** | Uni App | 3.0.0 | Cross-platform application framework |
| **Language** | Vue | 3.4.38 | Frontend framework |
| **Language** | TypeScript | 5.5.4 | Static type checking |
| **UI Library** | Wot UI | 2.2.0 | Mobile UI component library |
| **State Management** | Pinia | 2.3.1 | Lightweight state management |
| **Routing** | Uni Router | - | Page navigation |
| **Storage** | Uni Storage | - | Local storage API |
| **Build Tool** | Vite | 5.2.8 | Next generation frontend tooling |
| **HTTP Client** | Alova | 3.5.1 | Request state management and data fetching |
| **UI Utilities** | UnoCSS | 66.0.0 | Atomic CSS engine |

## 📁Project Structure

```
frontend/app/
├── src/
│   ├── api/module_<module>/    # Feature APIs (module_ai, module_monitor, module_system)
│   ├── components/             # Shared components (GlobalToast, SkeletonPage, fa-puzzle-captcha, ...)
│   ├── composables/            # useAiChat, useListPage, useTabbarActive, useWxLogin, ...
│   ├── http/                   # Alova http instance, interceptors and adapter
│   ├── layouts/                # default.vue, tabbar.vue
│   ├── pages/                  # Main-package pages: index, work, mine, login
│   ├── subPages/               # Subpackage pages: module_ai, module_system, about, setting
│   ├── router/index.ts         # Router setup and login guard
│   ├── store/                  # userStore.ts, configStore.ts, themeStore.ts, persist.ts
│   ├── locales/                # i18n messages
│   ├── styles/                 # Global styles
│   ├── types/, utils/          # Shared types and utilities
│   ├── pages.json              # Generated from definePage — do not edit by hand
│   └── main.ts, App.vue
├── pages.config.ts             # uni-pages configuration
├── manifest.config.ts          # Manifest configuration entry
├── vite.config.ts
├── uno.config.ts
├── tsconfig.json
├── package.json
└── scripts/                    # Build helpers (for example patch-mp-app-json.mjs)
```

## 🚀Getting Started

### Environment Setup

1. **Install Node.js**

   ```sh
   # Using nvm (recommended)
   curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.7/install.sh | bash
   nvm install 20
   nvm use 20

   # Or using package manager
   # macOS
   brew install node@20

   # Ubuntu/Debian
   sudo apt update
   sudo apt install nodejs npm
   ```

2. **Install pnpm**

   ```sh
   npm install -g pnpm
   ```

3. **Install HBuilderX** (recommended for Uni App development)

   Download from [HBuilderX Official Website](https://www.dcloud.io/hbuilderx.html)

### Project Setup

1. **Clone the repository**

   ```sh
   git clone https://github.com/fastapiadmin/FastApp.git
   cd FastApp
   ```

2. **Install dependencies**

   ```sh
   pnpm install
   ```

3. **Configure environment variables**

   ```sh
   cp .env.development.example .env.development
   # Edit .env.development file
   ```

4. **Start development server**

   ```sh
   # Start H5 development server
   pnpm run dev:h5

   # Start WeChat Mini Program development server
   pnpm run dev:mp-weixin

   # Start Alipay Mini Program development server
   pnpm run dev:mp-alipay
   ```

   - H5: `http://localhost:5180/app`
   - WeChat Mini Program: Use WeChat Developer Tools to open `dist/dev/mp-weixin`
   - Alipay Mini Program: Use Alipay Developer Tools to open `dist/dev/mp-alipay`

### Build for Production

```sh
# Build H5 version
pnpm run build:h5

# Build WeChat Mini Program version
pnpm run build:mp-weixin

# Build Alipay Mini Program version
pnpm run build:mp-alipay

```

## 📝Development Process

> The old examples in this section referenced removed APIs (`src/utils/request`, `src/stores/...`, STOMP, hand-edited `pages.json`). They have been removed. Use the current Page Development, API Calls and Authentication sections below; source files under `frontend/app/src` are the source of truth.

## 📄Page Development

### 1. Create a New Page

Page routes are generated by `@uni-helper/vite-plugin-uni-pages` from each page's `definePage(...)` call into `src/pages.json`. **Do not edit the generated `src/pages.json` by hand.** Put main-package pages under `src/pages/<page>/index.vue` and subpackage pages under `src/subPages/<module>/<page>/index.vue` (the subpackage root is configured in `vite.config.ts`).

```ts
// src/pages/about/index.vue
definePage({
  name: 'about',
  style: { navigationBarTitleText: 'About' },
})
```

Declare `layout: 'tabbar'` explicitly when needed. For localized titles, call `useI18nNavTitle('...')` inside the page instead of hard-coding text in the route. Restart/rebuild the dev server after adding or changing `definePage` so `pages.json` is regenerated.

### 2. Route Management

Use `useRouter()` from `@wot-ui/router` and navigate by route `name`:

```ts
const router = useRouter()

router.push({ name: 'work-ticket-detail', query: { id: String(id) } }) // normal page
router.pushTab({ name: 'home' })                                      // tabBar page
router.replace({ name: 'login' })                                     // replace current page
```

A redirect in the route guard must include `navType: 'replace'` (see `src/router/index.ts`): wot-ui router keeps the original navigation type (for example `pushTab`), which would call `switchTab` for a non-tab page.

`useTabbarActive(route, tabKey, onActive?)` runs its callback on `onShow` only when the current page matches `route`. Use it to refresh tab data (for example the home dashboard refreshes silently when switched back to).

## 📡API Calls

### 1. Request layer

Mobile requests use the Alova instance exported from `src/http` (backed by `@alova/adapter-uniapp`):

```ts
import { http } from '@/http'
```

- `beforeRequest` injects `Authorization`; the http layer handles 401 token refresh and login redirect.
- Responses are unwrapped by the http layer (for example `PageResult<T>`).
- Business errors are surfaced by the shared http layer; pass `meta: { silent: true }` when a page wants to handle the toast itself.

Do not call `uni.request` in pages or prefix URLs with `/api/v1` manually.

### 2. API modules

Put API functions in `src/api/module_<module>/<feature>.ts`, for example `src/api/module_system/notice.ts`:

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

`src/api` is **not** auto-imported — import API modules explicitly.

### 3. Calling APIs

```ts
import { NoticeAPI } from '@/api/module_system/notice'

const res = await NoticeAPI.getPage({ page_no: 1, page_size: 10 })
```

Prefer `useListPage` for paginated lists: pagination, loading, refresh and load-more are handled in one place.

### 4. WebSocket streaming

AI chat streaming uses WebSocket, encapsulated in `src/composables/useAiChat.ts`. **This project does not use STOMP.**

```ts
import { useAiChat } from '@/composables/useAiChat'

const streamChat = useAiChat()

await streamChat.sendMessage(
  { message: 'Hello', session_id: '1' },
  {
    onChunk: chunk => { /* append to the AI message */ },
    onDone: () => { /* [DONE] or [STOPPED] received */ },
    onError: msg => { /* show the error */ },
  },
)

streamChat.stop()          // stop the current generation
onUnload(() => streamChat.close())
```

- The URL is `VITE_APP_WS_ENDPOINT` (or derived from `VITE_API_BASE_URL`) plus `/ai/chat/ws?token=...`. Mini programs cannot set a custom WebSocket subprotocol, so the token is passed in the query string.
- Protocol: send `{"message":"...","session_id":"..."}` or `{"action":"stop"}`; receive content chunks, `[DONE]` and `[STOPPED]`.
- `useAiChat` maintains `isStreaming` and resets it on `[DONE]`, `[STOPPED]`, errors and disconnects. `sendMessage()` resolves as soon as the request is sent, so **do not reset it in the page's `finally`** — doing so hides the stop button immediately.

## 🔒Authentication

### 1. Sign in

Sign-in goes through `useUserStore()`. `login()` calls the login endpoint, stores access/refresh tokens and loads the current user; after it resolves, only navigate:

```ts
import { useUserStore } from '@/store/userStore'

const userStore = useUserStore()
await userStore.login({ username, password, captcha_key, captcha })
uni.reLaunch({ url: '/pages/index/index' })
```

For WeChat use `useWxLogin()` or `userStore.wxLogin(...)` / `wxPhoneLogin(...)`; do not save tokens manually in the page.

### 2. Sign out

```ts
await userStore.logout() // calls the logout API, clears local auth state and reLaunches the login page
```

### 3. Permissions

- Page access is enforced by the login guard in `src/router/index.ts` plus backend API authorization. There is no `hasPermission` helper.
- Read tokens with `userStore.getAccessToken()` / `getRefreshToken()`; there is no `userStore.token` state field.
- The mobile app has no button-level permission directive. If one is added, base it on the real `UserInfo` fields and backend permissions.

## 📱UI Components

### 1. Common Components

#### Layout Components

- **wd-cell-group**: Group of cells
- **wd-cell**: List item with title and value
- **wd-grid**: Grid layout
- **wd-flex**: Flexible layout

#### Form Components

- **wd-input**: Text input
- **wd-button**: Button
- **wd-checkbox**: Checkbox
- **wd-radio**: Radio button
- **wd-picker**: Picker for date, time, etc.
- **wd-upload**: File upload

#### Feedback Components

- **wd-toast**: Toast message
- **wd-loading**: Loading indicator
- **wd-dialog**: Dialog box
- **wd-action-sheet**: Action sheet
- **wd-popup**: Popup layer

#### Navigation Components

- **wd-nav-bar**: Navigation bar
- **wd-tab-bar**: Tab bar
- **wd-steps**: Step indicator

### 2. Custom Components

Create custom components in the `src/components/` directory for reuse across the application.

#### Example Custom Component

```vue
<!-- src/components/CustomCard.vue -->
<template>
  <view class="custom-card" :class="{ 'card-border': border }">
    <view class="card-header" v-if="title">
      <wd-text class="card-title">{{ title }}</wd-text>
      <slot name="header"></slot>
    </view>
    <view class="card-content">
      <slot></slot>
    </view>
    <view class="card-footer" v-if="footer">
      <slot name="footer"></slot>
    </view>
  </view>
</template>

<script setup lang="ts">
defineProps({
  title: {
    type: String,
    default: ''
  },
  border: {
    type: Boolean,
    default: true
  },
  footer: {
    type: Boolean,
    default: false
  }
})
</script>

<style scoped>
.custom-card {
  background-color: #fff;
  border-radius: 8px;
  overflow: hidden;
  margin-bottom: 16px;
}

.card-border {
  border: 1px solid #e5e5e5;
}

.card-header {
  padding: 16px;
  border-bottom: 1px solid #f0f0f0;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-title {
  font-size: 16px;
  font-weight: bold;
  color: #333;
}

.card-content {
  padding: 16px;
}

.card-footer {
  padding: 16px;
  border-top: 1px solid #f0f0f0;
  display: flex;
  justify-content: flex-end;
}
</style>
```

## 🔧Multi-platform Adaptation

### 1. Platform-specific Code

Use conditional compilation to write platform-specific code:

```vue
<template>
  <view class="platform-demo">
    <!-- Platform-specific UI -->
    <view v-if="isWeChat">
      <text>WeChat Mini Program</text>
    </view>
    <view v-else-if="isAlipay">
      <text>Alipay Mini Program</text>
    </view>
    <view v-else-if="isH5">
      <text>Web H5</text>
    </view>
    <view v-else>
      <text>Other Platforms</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const isWeChat = computed(() => {
  return uni.getSystemInfoSync().platform === 'devtools' || 
         uni.getSystemInfoSync().platform === 'ios' || 
         uni.getSystemInfoSync().platform === 'android'
})

const isAlipay = computed(() => {
  // Check if running in Alipay Mini Program
  return typeof my !== 'undefined'
})

const isH5 = computed(() => {
  return uni.getSystemInfoSync().platform === 'h5'
})
</script>
```

### 2. Platform-specific Styles

```css
/* Common styles */
.common-style {
  font-size: 16px;
  color: #333;
}

/* H5-specific styles */
@media screen and (min-width: 750px) {
  .h5-specific {
    padding: 20px;
  }
}

/* Mini Program-specific styles */
/* WeChat Mini Program */
/* #ifdef MP-WEIXIN */
.mp-weixin-specific {
  background-color: #f7f7f7;
}
/* #endif */

/* Alipay Mini Program */
/* #ifdef MP-ALIPAY */
.mp-alipay-specific {
  background-color: #f5f5f5;
}
/* #endif */
```

### 3. Platform-specific APIs

```javascript
// Use platform-specific APIs
if (uni.canIUse('getLocation')) {
  uni.getLocation({
    type: 'wgs84',
    success: (res) => {
      console.log('Latitude:', res.latitude)
      console.log('Longitude:', res.longitude)
    }
  })
} else {
  // API not supported
  uni.showToast({
    title: 'Location API not supported',
    icon: 'none'
  })
}
```

## ⚡Performance Optimization

### 1. Code Splitting

- **Lazy Loading**: Lazy load pages and components
- **Dynamic Import**: Use dynamic import for large modules
- **Tree Shaking**: Remove unused code during build

### 2. Rendering Optimization

- **Reduce Re-renders**: Use computed properties and memoization
- **Virtual Scrolling**: Use virtual scrolling for long lists
- **Avoid Inline Styles**: Use class-based styles instead of inline styles
- **Optimize Images**: Use appropriate image formats and sizes

### 3. Network Optimization

- **API Caching**: Cache frequently used API responses
- **Request Batching**: Combine multiple requests when possible
- **Compression**: Enable GZIP compression for API responses
- **CDN**: Use CDN for static assets

### 4. Storage Optimization

- **Local Storage**: Use uni.setStorageSync for small amounts of data
- **IndexedDB**: Use for larger datasets
- **Cleanup**: Remove unused data from storage
- **Encryption**: Encrypt sensitive data before storing

### 5. Startup Optimization

- **Splash Screen**: Use splash screen for better user experience
- **Preloading**: Preload essential resources during splash screen
- **Minimize Bundle Size**: Optimize build output
- **Code Splitting**: Load only essential code on startup

## 📦Packaging and Deployment

### 1. WeChat Mini Program

1. **Build** the WeChat Mini Program version
2. **Open** the `dist/build/mp-weixin` directory in WeChat Developer Tools
3. **Test** the mini program in developer tools
4. **Submit** for review in WeChat Mini Program backend
5. **Publish** after approval

### 2. Alipay Mini Program

1. **Build** the Alipay Mini Program version
2. **Open** the `dist/build/mp-alipay` directory in Alipay Developer Tools
3. **Test** the mini program in developer tools
4. **Submit** for review in Alipay Mini Program backend
5. **Publish** after approval

### 3. H5 Deployment

1. **Build** the H5 version
2. **Deploy** the `dist/build/h5` directory to a web server
3. **Configure** Nginx or Apache for static file serving
4. **Enable** HTTPS for better security

### 4. Mobile App (iOS/Android)

1. **Build** the app version using HBuilderX
2. **Configure** app information in manifest.json
3. **Generate** iOS/Android app packages
4. **Submit** to App Store and Google Play

## 🐛Common Issues and Solutions

### 1. Platform Compatibility Issues

**Issue**: Code works on H5 but not on mini programs
**Solution**: Check for platform-specific APIs, use conditional compilation, test on target platforms

### 2. Network Request Issues

**Issue**: API requests fail with CORS errors
**Solution**: Configure CORS on backend, use proxy during development

**Issue**: Request timeout errors
**Solution**: Increase timeout, check network connection, optimize API response time

### 3. UI Display Issues

**Issue**: Layout looks different on different devices
**Solution**: Use responsive design, test on multiple devices, use flexbox for layouts

**Issue**: Components not rendering correctly
**Solution**: Check component usage, ensure proper props, update UI library version

### 4. Performance Issues

**Issue**: App is slow to launch
**Solution**: Optimize startup process, reduce initial bundle size, use code splitting

**Issue**: Scroll lag on long lists
**Solution**: Use virtual scrolling, optimize list items, reduce DOM nodes

### 5. Storage Issues

**Issue**: Storage quota exceeded
**Solution**: Clean up unused data, use appropriate storage mechanism, monitor storage usage

### 6. Authentication Issues

**Issue**: Token expired
**Solution**: Implement token refresh mechanism, prompt user to re-login

**Issue**: Auto login not working
**Solution**: Check token storage, verify token validity on startup

## 🛠️Code Standards

The project ships with a complete linting toolchain:

```bash
# ESLint check
pnpm run lint

# ESLint auto-fix
pnpm run lint:fix

# TypeScript type check
pnpm run type-check
```

## 📦Auto Import

Auto-import is configured for the following — no manual import needed:

- Vue 3 APIs (`ref`, `computed`, `watch`, etc.)
- uni-app APIs (`uni.request`, `uni.navigateTo`, etc.)
- Pinia (`defineStore`, `storeToRefs`, etc.)
- Router (`useRouter`, `useRoute`, etc.)
- Component library utilities (`useToast`, `useDialog`, `useNotify`, etc.)
- Composables in `src/composables/`
- Utility functions in `src/utils/`
- Pinia stores in `src/store/`
- Note: API functions in `src/api/` are **not** auto-imported and must be imported explicitly

## 📚Reference Documentation

- **UniApp official docs**: [https://uniapp.dcloud.io/](https://uniapp.dcloud.io/)
- **Wot UI docs**: [https://wot-ui.cn/](https://wot-ui.cn/)
- **Vue3 official docs**: [https://vuejs.org/](https://vuejs.org/)
- **TypeScript official docs**: [https://www.typescriptlang.org/](https://www.typescriptlang.org/)
- **WeChat Mini Program docs**: [https://developers.weixin.qq.com/miniprogram/dev/framework/](https://developers.weixin.qq.com/miniprogram/dev/framework/)

## 📚Best Practices

### 1. Coding Standards

- **File Naming**: Use kebab-case for files, PascalCase for components
- **Variable Naming**: Use camelCase for variables, PascalCase for components
- **Function Naming**: Use camelCase for functions, PascalCase for classes
- **Constant Naming**: Use UPPER_SNAKE_CASE for constants
- **Indentation**: Use 2 spaces for indentation
- **Line Length**: Keep lines under 120 characters
- **Comments**: Add comments for complex logic

### 2. Component Design

- **Single Responsibility**: Each component should have a single responsibility
- **Props Validation**: Validate props with TypeScript
- **Event Naming**: Use kebab-case for event names
- **Slot Naming**: Use kebab-case for slot names
- **Reusability**: Design components for reuse across the application

### 3. State Management

- **Store Structure**: Organize stores by feature or domain
- **Actions**: Use actions for asynchronous operations
- **Getters**: Use getters for derived state
- **Modules**: Split large stores into modules
- **Persistence**: Persist essential state to local storage

### 4. API Design

- **Endpoint Naming**: Use RESTful API naming conventions
- **Error Handling**: Unified error handling for API requests
- **Request Interceptors**: Add common logic (e.g., authentication) to request interceptors
- **Response Interceptors**: Add common logic (e.g., error handling) to response interceptors
- **Caching**: Implement caching for frequently used data

### 5. Security

- **Input Validation**: Validate all user input
- **Token Security**: Securely store and transmit tokens
- **HTTPS**: Use HTTPS for all communications
- **Data Protection**: Encrypt sensitive data
- **Rate Limiting**: Implement rate limiting to prevent abuse

## 🎉Conclusion

FastApp provides a comprehensive mobile application solution for FastapiAdmin, leveraging the power of Uni App to achieve cross-platform deployment. By following the guidelines in this document, you can develop high-quality, performant, and maintainable mobile applications that seamlessly integrate with the FastapiAdmin backend.

For more detailed information about Uni App, Vue3, or Wot UI, please refer to their official documentation:

- [Uni App Documentation](https://uniapp.dcloud.io/)
- [Vue3 Documentation](https://vuejs.org/)
- [Wot UI Documentation](https://wot-ui.cn/)
- [TypeScript Documentation](https://www.typescriptlang.org/)
