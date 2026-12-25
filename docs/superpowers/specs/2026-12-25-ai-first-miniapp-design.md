# AI 优先的小程序首页设计（v1）

日期：2026-12-25
状态：已确认（2026-12-25）

## 目标与原因

小程序定位为「管理者的掌上工作台 + AI 助理」。当前 AI 助手仍藏在首页快捷入口里，
首页第一眼是轮播 Banner 和数据概览，AI 只是附属功能。这次改版让 AI 成为打开
小程序后的第一屏，同时保留原有数据看板与管理入口，不推倒重来。

已选方案：**A. AI 主入口**（用户 2026-12-25 确认）。备选 B「当前结构 + AI 增强」
改动最小但 AI 仍不突出；C「彻底对话式」需要重做导航并扩展后端，风险过大。

## 目标 / 非目标 / 反目标

目标：
- 打开小程序，第一屏能看到问候、AI 提问入口、语境相关的快捷问题。
- 首页已有的数据/待办成为 AI 提问的上下文入口，点击即开始一段 AI 对话。
- 所有功能仍可达，不因改版丢失入口或破坏权限边界。

非目标（v1 不做）：
- 语音输入、主动推送、每日自动生成简报（避免首次改版引入新的定时/费用逻辑）。
- 不新增后端接口，不改 AI 模型、工具和权限定义。
- 不移除现有首页数据看板、不重排路由、不重做工作台/我的页面。

反目标：
- 不做成「只有聊天框、其余功能都被藏起来」的小程序。
- 不向没有权限的用户展示会 403 的快捷问题或入口。

## 现状与约束

- 底部 tab：`pages/index/index`（首页）、`pages/work/index`、`pages/mine/index`；
  tab 定义在 `frontend/app/src/composables/useTabbar.ts`。
- 首页 `frontend/app/src/pages/index/index.vue` 顶部是轮播 Banner，然后是快捷入口、
  运营概览、系统监控、最新公告；现有权限判断：`canQueryTicket`、`canQueryNotice`。
- 对话页为 `frontend/app/src/subPages/module_ai/chat/index.vue`，会话列表/创建走
  `ChatAPI`，流式回复由 `useAiChat()`（WebSocket，路径 `/api/v1/task/ai/chat/ws`）完成。
- 权限用 `useAuthPermission().hasPermission(code)`；超管由该 composable 直接放行。
- 数据接口：`DashboardAPI.getStats()`（`module_monitor:online:query`）、
  `TicketAPI.getPage({ status: '0', page_size: 1 })`（`module_system:ticket:query`）、
  `NoticeAPI.getPage({ page_size: 3, status: 1 })`（`module_system:notice:query`）。
- 对话权限：`module_task:ai:chat:query`。

## 体验设计

### 导航

底部 tab 文案：`AI` / `工作台` / `我的`。路由与 tab 顺序不变（AI 仍对应
`pages/index/index`），所以不需要修改页面跳转与分享路径。首页导航标题改为
「AI 工作台」（中英文同步）。

### AI 首页（`pages/index/index.vue` 顶部）

用 AI Hero 替换现有轮播 Banner，并把原 Banner 的问候信息并入 Hero：

```
┌──────────────────────────────┐
│ 晚上好，超级管理员     [日期] │
│ 有什么可以帮您？              │
│ ┌──────────────────────────┐ │
│ │ 问问运营数据、工单或公告… │ │
│ └──────────────────────────┘ │
│  [今日运营] [待办工单] [公告] [能做什么] │
│ 最近对话：xxx          查看全部 → │
└──────────────────────────────┘
```

- 输入框：点击/聚焦进入对话页；提交文本时把文本作为 `prompt` 参数带入对话页。
- 快捷问题（按权限展示，最多 4 个）：
  - 「用一句话总结今天的运营数据」→ 需要 `module_monitor:online:query`
  - 「帮我梳理待处理的工单」→ 需要 `module_system:ticket:query`
  - 「最近有什么公告需要关注？」→ 需要 `module_system:notice:query`
  - 「你可以帮我做什么？」→ 始终可用（有 AI 对话权限时）
- 「最近对话」：读取 `ChatAPI.getSessions()` 前 2 条，点击后带 `session_id` 进入
  对话页加载该会话；读取失败静默隐藏，不打断首页。
- Hero 以下原样保留：快捷入口、运营概览、系统监控、最新公告。原 Banner 移除；
  待办工单数量仍展示在运营概览/快捷入口，并作为快捷问题出现。
- 没有任何 AI 对话权限时：不显示 Hero、不请求会话列表、不显示 AI 快捷问题；页面
  仍然可用（保留原首页内容）。

### 对话页增强（`chat/index.vue`）

- 支持进入参数：
  - `?prompt=...`：首次加载会话列表后，自动创建一个新会话并发送该问题；
  - `?session_id=123`：加载对应历史会话；
  - 二者同时出现时以 `session_id` 为准。
- 参数只消费一次，不因页面重新获得焦点而重复发送；发送沿用现有的
  `guardStreaming()` / `useAiChat` 流程。
- 空对话（只有欢迎语）时，在欢迎语下面展示同样的快捷问题；有消息后自动隐藏。
- 首页「查看全部」按钮打开对话页的会话列表（沿用现有会话面板交互）。
- 快捷问题发送失败/模型未配置时沿用现有错误提示，不新增特例。

### i18n 与文案

- 中英文同时新增：tab 文案、Hero 文案、快捷问题、最近对话、对话页空态提示。
- 已有 key（如 `chat.welcome`、`common.retry` 等）尽量复用。

## 关键取舍（我的决定）

- AI 首页复用 `pages/index/index`，不新增路由/页面文件：改动最小、分享路径不变。
- 对话页通过 URL query 接收 prompt/session：无需新增全局状态，深链可分享。
- 今日数据继续由原首页 API 渲染，不自动调用 LLM：「今日简报」是数据卡片 + 可点击
  提问，不在页面加载时花钱调用模型；每日简报生成留到 v2。
- 不展示「未读公告」角标（现在没有已读状态接口），只展示公告问题入口。

## 验证计划（实现后）

- `pnpm run type-check`、改动文件 ESLint、`build:h5`、`build:mp-weixin` 全部通过。
- 用 H5 预览在 390×844 视口登录超管，确认首屏出现 AI Hero、快捷问题可点击并进入
  对话页自动发送；带 `session_id` 可打开已有会话。
- 构造无 AI 权限的账号（或模拟权限），确认 Hero/快捷问题隐藏且首页其余内容正常。
- 不提交、不推送（除非用户另行要求）。
