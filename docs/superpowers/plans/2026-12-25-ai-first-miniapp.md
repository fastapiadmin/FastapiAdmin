# AI 优先的小程序首页 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把小程序首页改成 AI 主入口——首屏是问候、AI 提问输入与按权限展示的快捷问题，同时保留原有数据看板、快捷入口、系统监控与公告；对话页支持 `prompt` / `session_id` 深链参数并在空对话时给出快捷问题。

**Architecture:** 不改后端、不加路由。复用 `pages/index/index` 作为 AI 首屏；`useTabbar.ts` 只改文案为 AI / 工作台 / 我的。新增一个纯常量模块 `src/constants/ai-entry.ts` 统一快捷问题与对话页 URL 构造，首页和对话页共用。首页新增 Hero 区域（输入、快捷问题、最近对话），用 `v-if="canUseAi"` 包裹；无 AI 权限时显示原有轮播 Banner。对话页在 `onLoad` 消费 `session_id` / `prompt` 参数一次，空对话展示同一组快捷问题。

**Tech Stack:** uni-app 3 + Vue 3 `<script setup>` + TypeScript + wot-design-uni + Pinia + vue-i18n；无前端测试脚本，验证使用 `vue-tsc`、ESLint、H5/微信小程序构建与 Playwright。

**Spec:** [docs/superpowers/specs/2026-12-25-ai-first-miniapp-design.md](../specs/2026-12-25-ai-first-miniapp-design.md)

## Global Constraints

- 不改后端接口、不改菜单权限定义、不改路由/页面路径、不改 tab 顺序。
- 首页加载**不自动调用 LLM**；只有用户点击快捷问题或提交输入后才进入/发送对话。
- 所有新增文案必须同时写 `frontend/app/src/locales/langs/zh.json` 和 `en.json`。
- 快捷问题按权限展示：`module_monitor:online:query`、`module_system:ticket:query`、`module_system:notice:query`；没有 AI 聊天权限（`module_task:ai:chat:query`）时不展示 Hero、不请求会话列表。
- 对话页 `session_id` 与 `prompt` 同时存在时以 `session_id` 为准；query 参数只消费一次，不重复发送。
- 工作区已有大量上一轮未提交改动，**不要提交、不要推送、不要覆盖无关改动**。
- 验证退出码为准；`build:mp-weixin` 会改动 `frontend/app/src/pages.json`，完成后用 `git checkout -- frontend/app/src/pages.json` 还原并确认没有其他构建产物入库。
- 参考（不直接照抄样式）：`frontend/app/src/pages/login/index.vue` 的品牌渐变、`frontend/app/src/pages/mine/index.vue` 的设置图标卡片。

---

### Task 1: 共享 AI 入口常量、文案与 tab 改名

**Files:**
- Create: `frontend/app/src/constants/ai-entry.ts`
- Modify: `frontend/app/src/locales/langs/zh.json`
- Modify: `frontend/app/src/locales/langs/en.json`
- Modify: `frontend/app/src/composables/useTabbar.ts`

**Interfaces:**
- Produces:
  ```ts
  export interface AiQuickPrompt {
    key: 'stats' | 'tickets' | 'notices' | 'help'
    labelKey: string
    promptKey: string
    permission?: string
  }
  export const AI_QUICK_PROMPTS: AiQuickPrompt[]
  export function buildAiChatUrl(options?: { prompt?: string, sessionId?: number, showSessions?: boolean }): string
  ```
- `buildAiChatUrl` 返回 `/subPages/module_ai/chat/index`；有 `sessionId` 时加 `?session_id=123`（优先于 prompt）；否则有非空 `prompt` 时加 `?prompt=${encodeURIComponent(prompt.trim())}`；`showSessions: true` 时追加 `sessions=1`（首页「查看全部」用，打开对话页并展示会话面板）。
- Produces i18n namespace `aiEntry`（zh/en 同构）：
  - `greeting`: `"{greeting}，{name}"` / `"{greeting}, {name}"`
  - `question`: `"有什么可以帮您？"` / `"What can I help you with?"`
  - `placeholder`: `"问问运营数据、工单或公告…"` / `"Ask about metrics, tickets, or notices..."`
  - `ask`: `"问 AI"` / `"Ask AI"`
  - `recent`: `"最近对话"` / `"Recent chats"`
  - `allSessions`: `"查看全部"` / `"View all"`
  - `prompts.stats.label/prompt`: `今日运营` / `用一句话总结今天的运营数据`
  - `prompts.tickets`: `待办工单` / `帮我梳理待处理的工单`
  - `prompts.notices`: `最近公告` / `最近有什么公告需要关注？`
  - `prompts.help`: `能做什么` / `你可以帮我做什么？`
  - 英文对应：Today's metrics / Summarize today's operations data in one sentence.；Pending tickets / Help me review the pending tickets.；Recent notices / What recent notices should I pay attention to?；What can you do / What can you help me with?

- [ ] **Step 1: 新建 `frontend/app/src/constants/ai-entry.ts`**

  ```ts
  export interface AiQuickPrompt {
    key: 'stats' | 'tickets' | 'notices' | 'help'
    labelKey: string
    promptKey: string
    permission?: string
  }

  export const AI_QUICK_PROMPTS: AiQuickPrompt[] = [
    { key: 'stats', labelKey: 'aiEntry.prompts.stats.label', promptKey: 'aiEntry.prompts.stats.prompt', permission: 'module_monitor:online:query' },
    { key: 'tickets', labelKey: 'aiEntry.prompts.tickets.label', promptKey: 'aiEntry.prompts.tickets.prompt', permission: 'module_system:ticket:query' },
    { key: 'notices', labelKey: 'aiEntry.prompts.notices.label', promptKey: 'aiEntry.prompts.notices.prompt', permission: 'module_system:notice:query' },
    { key: 'help', labelKey: 'aiEntry.prompts.help.label', promptKey: 'aiEntry.prompts.help.prompt' },
  ]

  const AI_CHAT_PATH = '/subPages/module_ai/chat/index'

  export function buildAiChatUrl(options: { prompt?: string, sessionId?: number, showSessions?: boolean } = {}): string {
    const query: string[] = []
    if (options.sessionId)
      query.push(`session_id=${options.sessionId}`)
    else if (options.prompt?.trim())
      query.push(`prompt=${encodeURIComponent(options.prompt.trim())}`)
    if (options.showSessions)
      query.push('sessions=1')
    return query.length > 0 ? `${AI_CHAT_PATH}?${query.join('&')}` : AI_CHAT_PATH
  }
  ```

- [ ] **Step 2: 中英文 i18n 同步**

  在 `zh.json` 与 `en.json` 的顶层（例如 `index` 前后）加入 `aiEntry` 对象，按上面的 Interfaces 填全所有 key。然后修改：
  - `common.tab.home`: `"首页"` → `"AI"`（en: `"Home"` → `"AI"`）
  - `index.navTitle`: `"工作台概览"` → `"AI 工作台"`（en 改为 `"AI Workspace"`）
  不要改 `common.tab.work` / `common.tab.mine`。

- [ ] **Step 3: 核对 `useTabbar.ts`**

  `home` 项 `titleKey` 保持 `common.tab.home`（文案已变为 AI），名称和跳转逻辑不动。

- [ ] **Step 4: 验证**

  ```bash
  cd frontend/app
  pnpm run type-check
  node -e "for (const f of ['src/locales/langs/zh.json','src/locales/langs/en.json','src/constants/ai-entry.ts']) console.log('check', f)"
  ```
  两个 JSON 必须能 `JSON.parse`，type-check 退出 0。
  （手动检查 `zh.json` 与 `en.json` 拥有相同的 `aiEntry` 层级。）

---

### Task 2: 首页 AI Hero、快捷问题与最近对话

**Files:**
- Modify: `frontend/app/src/pages/index/index.vue`

**Interfaces:**
- Consumes: `AI_QUICK_PROMPTS`、`buildAiChatUrl`（Task 1）、`ChatAPI.getSessions({ page_no: 1, page_size: 2 })`、`useAuthPermission().hasPermission`、`useI18n()` 的 `t`。
- Produces（组件内）:
  - `canUseAi = computed(() => hasPermission('module_task:ai:chat:query'))`
  - `aiPrompts = computed(() => canUseAi.value ? AI_QUICK_PROMPTS.filter(p => !p.permission || hasPermission(p.permission)) : [])`
  - `recentSessions = ref<ChatSession[]>([])`
  - `submitAiInput()`、`askAi(prompt: string)`、`openAiSession(id: number)`、`loadRecentSessions()`

- [ ] **Step 1: 脚本引入与状态**

  在 `src/pages/index/index.vue` 顶部增加：
  ```ts
  import type { ChatSession } from '@/api/module_ai/chat'
  import { ChatAPI } from '@/api/module_ai/chat'
  import { AI_QUICK_PROMPTS, buildAiChatUrl } from '@/constants/ai-entry'
  ```
  在 `canQueryNotice` 之后增加：
  ```ts
  const canUseAi = computed(() => hasPermission('module_task:ai:chat:query'))
  const aiInput = ref('')
  const recentSessions = ref<ChatSession[]>([])
  const aiPrompts = computed(() =>
    canUseAi.value ? AI_QUICK_PROMPTS.filter(item => !item.permission || hasPermission(item.permission)) : [])
  ```
  （`ref` / `computed` 已在当前 import 中。）

- [ ] **Step 2: 函数实现**

  在 `loadNotices()` 附近增加：
  ```ts
  async function loadRecentSessions() {
    if (!canUseAi.value) {
      recentSessions.value = []
      return
    }
    try {
      const res = await ChatAPI.getSessions({ page_no: 1, page_size: 2 })
      recentSessions.value = (res.items || []).slice(0, 2)
    }
    catch { /* 最近对话失败静默隐藏，不打断首页 */ }
  }

  function askAi(prompt: string) {
    const text = prompt.trim()
    if (!text || !canUseAi.value)
      return
    uni.navigateTo({ url: buildAiChatUrl({ prompt: text }) })
  }

  function submitAiInput() {
    const text = aiInput.value.trim()
    if (!text || !canUseAi.value)
      return
    askAi(text)
    aiInput.value = ''
  }

  function openAiSession(id: number) {
    if (!canUseAi.value)
      return
    uni.navigateTo({ url: buildAiChatUrl({ sessionId: id }) })
  }
  ```

- [ ] **Step 3: 刷新链路**

  ```ts
  function refreshHome() {
    return Promise.all([loadData(), loadNotices(), loadRecentSessions()])
  }
  ```
  首页加载 / 下拉刷新 / 切回首页 tab 都复用 `refreshHome()`，无 AI 权限时 `loadRecentSessions()` 不请求网络。

- [ ] **Step 4: 模板——AI Hero 与原有 Banner 二选一**

  在通知栏之后、原「轮播 Banner」`<view class="mx-4 mb-6">` 之前插入 Hero，并给原 Banner 外层加 `v-if="!canUseAi"`。Hero 结构（class 自定，沿用现有圆角/间距体系，主视觉使用品牌蓝紫渐变）：

  ```html
  <view v-if="canUseAi" class="mx-4 mb-6">
    <view class="ai-hero">
      <view class="ai-hero__greeting">
        {{ t('aiEntry.greeting', { greeting: t(`index.${getGreeting()}`), name: userStore.userInfo?.name || t('common.admin') }) }}
      </view>
      <view class="ai-hero__date">{{ getDateString() }}</view>
      <view class="ai-hero__question">{{ t('aiEntry.question') }}</view>
      <view class="ai-hero__ask">
        <wd-input
          v-model="aiInput"
          :placeholder="t('aiEntry.placeholder')"
          no-border
          confirm-type="send"
          @confirm="submitAiInput"
        />
        <wd-button size="small" type="primary" :disabled="!aiInput.trim()" @click="submitAiInput">
          {{ t('aiEntry.ask') }}
        </wd-button>
      </view>
      <view v-if="aiPrompts.length" class="ai-hero__prompts">
        <view
          v-for="item in aiPrompts"
          :key="item.key"
          class="ai-hero__prompt"
          @click="askAi(t(item.promptKey))"
        >
          {{ t(item.labelKey) }}
        </view>
      </view>
      <view v-if="recentSessions.length" class="ai-hero__recent">
        <view class="ai-hero__recent-head">
          <text class="ai-hero__recent-title">{{ t('aiEntry.recent') }}</text>
          <text class="ai-hero__recent-all" @click="uni.navigateTo({ url: buildAiChatUrl({ showSessions: true }) })">{{ t('aiEntry.allSessions') }} ›</text>
        </view>
        <view
          v-for="session in recentSessions"
          :key="session.id"
          class="ai-hero__session"
          @click="openAiSession(session.id)"
        >
          {{ session.title }}
        </view>
      </view>
    </view>
  </view>
  ```

  交互约定（设计细化）：首页输入框允许直接输入，`@confirm` 或按钮提交后带 `prompt` 跳转；不自动因聚焦跳走。快捷问题点击即带对应 `prompt` 跳转，不自动发送 LLM。Hero 改版后原 Banner 的 `<wd-swiper>` 仍包在 `v-if="!canUseAi"` 中作为无 AI 权限的回退；快捷入口、运营概览、系统监控、最新公告四段保持不动。

- [ ] **Step 5: 样式**

  在 `index.vue` 的 `<style scoped>` 增加 `.ai-hero` 系列（建议变量：`padding: 32rpx; border-radius: 32rpx; background: linear-gradient(135deg, #3550d8, #7c62f6); color: #fff; box-shadow: 0 16rpx 40rpx rgba(63, 81, 181, 0.22);`）。输入容器为白底圆角，快捷问题为半透明白色 pill（`rgba(255,255,255,0.16)`），最近对话用低对比白色文字；不要用 `:deep` / `!important` / `.el-*` 选择器。

- [ ] **Step 6: 验证**

  ```bash
  cd frontend/app
  pnpm run type-check
  pnpm exec eslint src/pages/index/index.vue src/constants/ai-entry.ts
  ```
  退出码均须 0。此时在 H5 预览（见 Task 4）检查：首页首屏出现 Hero；四个快捷问题对 super 可见；点击「今日运营」跳转到 `/subPages/module_ai/chat/index?prompt=...`；无 AI 权限的账号看到旧 Banner、Hero 不显示且网络面板没有 `/task/ai/chat/list` 请求。

---

### Task 3: 对话页 query 参数进会话 + 空对话快捷问题

**Files:**
- Modify: `frontend/app/src/subPages/module_ai/chat/index.vue`

**Interfaces:**
- Consumes: `AI_QUICK_PROMPTS`、`buildAiChatUrl`；
- query: `session_id`（string）与 `prompt`（string，URL encoded）；
- 复用现有函数：`loadSessions()`、`selectSession(id, title?)`、`sendMessage()`、`guardStreaming()`、`streaming`、`messages`、`visibleMessages`。

- [ ] **Step 1: 增加 query 解析与入口函数**

  在 `onLoad` 前加入：
  ```ts
  function firstQueryValue(value: string | string[] | undefined): string {
    return Array.isArray(value) ? value[0] || '' : value || ''
  }

  async function consumeEntryQuery(query: Record<string, string | string[] | undefined> | undefined) {
    if (firstQueryValue(query?.sessions) === '1')
      showSessions.value = true
    const rawSessionId = firstQueryValue(query?.session_id)
    const rawPrompt = firstQueryValue(query?.prompt).trim()
    const sessionId = Number(rawSessionId)
    if (!rawSessionId && !rawPrompt)
      return
    await loadSessions()
    if (sessionId > 0) {
      const session = sessions.value.find(item => item.id === sessionId)
      await selectSession(sessionId, session?.title)
      return
    }
    if (rawPrompt) {
      inputText.value = rawPrompt
      await sendMessage()
    }
  }
  ```
  注意：**不要在 `onLoad` 里直接 `await`**；`onLoad` 仍然只调一次：
  ```ts
  onLoad((options) => {
    messages.value = [{ role: 'ai', content: t('chat.welcome') }]
    void consumeEntryQuery(options as Record<string, string | string[] | undefined>)
  })
  ```
  先保留原有 `loadSessions()` 调用（或合并进 `consumeEntryQuery`），确保不带 query 时行为不变。确认 `sendMessage()` 会读取 `inputText`、必要时自动创建会话；若 `sendMessage()` 在流式状态下已有保护，沿用 `guardStreaming()`。

- [ ] **Step 2: 空对话快捷问题**

  引入：
  ```ts
  import { AI_QUICK_PROMPTS } from '@/constants/ai-entry'
  import { useAuthPermission } from '@/composables/useAuthPermission'
  ```
  ```ts
  const { hasPermission } = useAuthPermission()
  const canUseAi = computed(() => hasPermission('module_task:ai:chat:query'))
  const prompts = computed(() =>
    canUseAi.value ? AI_QUICK_PROMPTS.filter(item => !item.permission || hasPermission(item.permission)) : [])
  const showSuggestions = computed(() => !streaming.value && messages.value.length === 1 && messages.value[0]?.role === 'ai')
  function askPrompt(prompt: string) {
    if (streaming.value)
      return
    inputText.value = prompt
    void sendMessage()
  }
  ```
  （确认脚本里是否已有 `useAuthPermission` / `computed`；避免重复 import。若 `messages` 初始欢迎语之外还会收到 SSE 占位消息，`showSuggestions` 在用户消息入队后自然为 false。）

  在消息列表 `v-for="(msg, i) in visibleMessages"` 之后（同一个 scroll-view 内）增加：
  ```html
  <view v-if="showSuggestions" class="mx-4 mb-3">
    <view class="chat-suggestions">
      <view
        v-for="item in prompts"
        :key="item.key"
        class="chat-suggestions__item"
        @click="askPrompt(t(item.promptKey))"
      >
        {{ t(item.labelKey) }}
      </view>
    </view>
  </view>
  ```

- [ ] **Step 3: 一点交互细节**

  - `navigateTo('work-chat')` 从首页点「查看全部」进入时，不带 `session_id` 不会触发进入页参数逻辑；现有会话面板照旧可用。
  - `sessions=1`：`consumeEntryQuery` 最前面处理 `if (firstQueryValue(query?.sessions) === '1') showSessions.value = true`，不触发发送；首页「查看全部」用 `buildAiChatUrl({ showSessions: true })` 跳转到对话页并直接展开会话列表。
  - 仅 `prompt` 的入口在 `loadSessions()` 后调用 `sendMessage()`。如果 `sendMessage()` 要求已有 `currentSession` 才工作，先 `await createSession()` 或检查其内部是否已自动创建（当前 `sendMessage()` 在无 session 时会 `ChatAPI.createSession()`）。保持当前行为，不要引入重复创建。
  - query 为空字符串/空白不为 prompt；`Number('abc')` NaN，不当作 session。

- [ ] **Step 4: 样式**

  `.chat-suggestions` 采用两列 flex wrap，每个 pill 用主题色描边/10% 浅底、高 64rpx、圆角 32rpx。可放在现有 scoped style 尾部；不要覆盖消息气泡样式。

- [ ] **Step 5: 验证**

  ```bash
  cd frontend/app
  pnpm run type-check
  pnpm exec eslint src/subPages/module_ai/chat/index.vue
  ```
  退出码均须 0。H5 中验证：无 query 正常进入欢迎态且出现快捷问题；点击一个快捷问题后用户消息入列、快捷问题消失；首页点「今日运营」直达后自动发问；`?session_id=1` 能打开对应历史会话；两个参数同时出现时优先打开会话不自动发问。

---

### Task 4: 全量验证与清理

**Files:** 无源码变更（验证；必要时只修本计划范围内的错误）

- [ ] **Step 1: 静态检查与构建**

  ```bash
  cd frontend/app
  pnpm run type-check
  pnpm exec eslint src/pages/index/index.vue src/subPages/module_ai/chat/index.vue src/constants/ai-entry.ts src/composables/useTabbar.ts src/api/module_ai/chat.ts src/composables/useAiChat.ts src/composables/useAuthPermission.ts
  pnpm run build:h5
  pnpm run build:mp-weixin
  cd ../.. && git diff --check
  git checkout -- frontend/app/src/pages.json   # mp 构建会改写，还原后确认 git status
  ```
  全部退出 0；`git status --short` 中不能新增 dist / pages.json 变更。

- [ ] **Step 2: H5 运行态走查（390×844）**

  本地预览方案（已完成过一次，可复用）：
  - 前端：`cd frontend/app && pnpm dev:h5`（http://localhost:5180/app/）。
  - 后端：`cd backend && UV_CACHE_DIR=/tmp/uv-cache-test DATABASE_TYPE=sqlite DATABASE_NAME=/tmp/fa-preview.db REDIS_HOST=127.0.0.1 REDIS_PORT=6390 DEMO_ENABLE=False CAPTCHA_ENABLE=False LANGFUSE_ENABLED=False uv run --no-sync main.py run --env=dev`，并起 redis-server --port 6390；必要时临时 `.env.development.local` 设 `VITE_APP_BASE_API=` 直连 8001（**验证后必须删除**，它是未入库临时文件）。
  - Playwright：登录 super / 123456；截图 390×844：
    1. 首页首屏可见 AI Hero、问候、输入框、4 个快捷问题；旧轮播 Banner 不在。
    2. 点「今日运营」→ URL 含 `?prompt=`，对话页出现输入的用户消息 + AI welcome/回复，快捷问题消失。
    3. 返回首页→点最近会话→ URL 含 `?session_id=`，加载历史；再直接打开同时含两参数的 URL，确认只加载历史不自动发送。
    4. 无 AI 权限账号：Hero 不显示、旧 Banner 回退、无 `/task/ai/chat/list` 请求（可在 Playwright 用 route 拦截改写 permissions 或直接检查 `canUseAi` 分支）。
    5. 切换 tab 文案显示 AI / 工作台 / 我的；AI 页面导航标题「AI 工作台」。
  - 走查结束后停止 dev server/后端/redis，删除临时脚本与 `.env.development.local`。
  - 不能声称“全部通过”之前必须有实际命令退出码与截图证据。

- [ ] **Step 3: 最终检查**

  `git status --short` 应只包含计划范围内 expected 文件与之前已存在的未提交改动；不 `git add`、不 commit、不 push。

---

## Self-Review

- **Spec 覆盖:** 导航改名（Task 1）、Hero + 快捷问题 + 最近对话 + 无权限回退（Task 2）、prompt/session_id 进对话 + 空态快捷问题（Task 3）、i18n（Task 1/2/3）、验证（Task 4）均有任务对应。不做语音/简报/主动推送/后端改动，符合 v1 非目标。
- **占位符扫描:** 没有 TBD / TODO / “similar to” 的实现步骤；所有新增导出、i18n key、query 参数名在任务间一致。
- **类型一致性:** `AI_QUICK_PROMPTS` 的 `key`、`labelKey`、`promptKey`、`permission?` 在 Task 1 定义，稍后 Task 2 和 Task 3 以同名消费；`buildAiChatUrl` 的 `prompt`/`sessionId` 两个选项在 Task 2 的调用一致；`ChatSession.id` 是 number，`session_id` 走 query string。
- **已知风险 / Review Focus:**
  1. 首页 AI 输入与「聚焦即跳转」的设计措辞有冲突：本计划选择“在首页可直接输入并提交后带 prompt 跳转”，避免聚焦即丢输入；执行时 UI 文案保持一致即可。
  2. `sendMessage()` 模板事件绑定用不带括号的写法；新增带参数调用只能从脚本调用，别把函数改造成 `@click="sendMessage"` 会传入 Event 的签名。
  3. `consumeEntryQuery` 必须只从 `onLoad` 调一次；切勿在 `onShow` 里重复消费导致重复发送。
  4. `loadSessions()` 与 send/create 的先后顺序要 await 串行，避免列表响应覆盖新建会话。
  5. 无 AI 权限分支不仅要隐藏模板，还要看 `loadRecentSessions()` 不发请求；`hasPermission` 对超管直接放行。
  6. `build:mp-weixin` 会自动改 `src/pages.json`，必须还原；临时 `.env.development.local` 必须删除。
  7. 当前工作区已有大量未提交改动：只编辑本计划 Files 列出的文件。
