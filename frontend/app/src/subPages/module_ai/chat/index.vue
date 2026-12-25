<script setup lang="ts">
import type { ChatMessage, ChatSession } from '@/api/module_ai/chat'
import { onLoad, onUnload } from '@dcloudio/uni-app'
import { computed, nextTick, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ChatAPI } from '@/api/module_ai/chat'
import { useAiChat } from '@/composables/useAiChat'
import { useAuthPermission } from '@/composables/useAuthPermission'
import { useI18nNavTitle } from '@/composables/useI18nNavTitle'
import { useShare } from '@/composables/useShare'
import { AI_QUICK_PROMPTS } from '@/constants/ai-entry'
import { MARKDOWN_TAG_STYLE } from '@/constants/markdown.constant'
import { formatMessage } from '@/locales/format'

const { t } = useI18n()

useShare({
  title: t('chat.shareTitle'),
  path: '/subPages/module_ai/chat/index',
})

definePage({ name: 'work-chat', style: { navigationBarTitleText: 'AI 助手' } })
useI18nNavTitle('chat.title')

const toast = useToast()
const sessions = ref<ChatSession[]>([])
const currentSession = ref<string | null>(null)
const currentTitle = ref(t('chat.title'))
const messages = ref<ChatMessage[]>([])
const inputText = ref('')
const loading = ref(false)
const sessionsError = ref(false)
const messagesError = ref(false)
const showSessions = ref(false)

/** 流式对话（WebSocket） */
const streamChat = useAiChat()
const streaming = streamChat.isStreaming
const { hasPermission } = useAuthPermission()
const canUseAi = computed(() => hasPermission('module_task:ai:chat:query'))
const chatPrompts = computed(() =>
  canUseAi.value ? AI_QUICK_PROMPTS.filter(item => !item.permission || hasPermission(item.permission)) : [])

// ===== 消息窗口化渲染 =====
// 长会话只渲染最近 MAX_VISIBLE_MESSAGES 条，避免消息过多时 DOM 节点与 setData 数据量膨胀导致卡顿；
// 通过"加载更早消息"按步长扩大渲染窗口，保持浏览位置不跳变。
const MAX_VISIBLE_MESSAGES = 60
const INCREMENT = 40
const messageWindow = ref(MAX_VISIBLE_MESSAGES)
const scrollTarget = ref('')
const visibleMessages = computed(() => messages.value.slice(-messageWindow.value))
const hasOlderMessages = computed(() => messages.value.length > messageWindow.value)
const showSuggestions = computed(() =>
  !streaming.value && messages.value.length === 1 && messages.value[0]?.role === 'ai')

function loadOlderMessages() {
  messageWindow.value += INCREMENT
  // 滚动到新增窗口边界，保持已读消息位置不跳变
  scrollTarget.value = `msg-${INCREMENT - 1}`
  nextTick(() => {
    scrollTarget.value = ''
  })
}

function resetWindow() {
  messageWindow.value = MAX_VISIBLE_MESSAGES
  scrollTarget.value = ''
}

function formatSessionTime(value?: string | number) {
  if (!value)
    return ''
  const raw = String(value)
  const numeric = /^\d+$/.test(raw)
  const date = numeric
    ? new Date(Number(raw) * (raw.length === 10 ? 1000 : 1))
    : new Date(raw)
  if (Number.isNaN(date.getTime()))
    return raw
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

async function loadSessions() {
  loading.value = true
  sessionsError.value = false
  try {
    const res = await ChatAPI.getSessions()
    sessions.value = res.items || []
  }
  catch {
    sessions.value = []
    sessionsError.value = true
    toast.error(t('chat.loadSessionsFailed'))
  }
  finally { loading.value = false }
}

async function createSession() {
  if (guardStreaming())
    return
  try {
    const res = await ChatAPI.createSession(t('chat.newSession'))
    // 兼容后端可能返回 { data: ChatSession } 或直接 ChatSession 两种结构
    const newSession = (res as { data?: ChatSession })?.data ?? (res as ChatSession)
    if (newSession?.id) {
      sessions.value.unshift(newSession)
      selectSession(newSession.id, newSession.title)
    }
    toast.success(t('chat.newSessionSuccess'))
  }
  catch { toast.error(t('chat.createFailed')) }
}

/** 生成过程中切换/删除会话会把流式内容写到已被替换的消息列表里，先提示用户停止 */
function guardStreaming(): boolean {
  if (!streaming.value)
    return false
  toast.warning(t('chat.streamingBusy'))
  return true
}

async function selectSession(id: string, title?: string) {
  if (guardStreaming())
    return
  currentSession.value = id
  currentTitle.value = title || formatMessage(t, 'chat.sessionId', { id })
  showSessions.value = false
  loading.value = true
  messagesError.value = false
  try {
    const detail = await ChatAPI.getDetail(id)
    // 兼容后端可能返回 { messages: [] } 或 { data: { messages: [] } } 两种结构
    const detailRes = detail as { messages?: ChatMessage[], data?: { messages?: ChatMessage[] } }
    const msgs = detailRes?.messages || detailRes?.data?.messages || []
    resetWindow()
    messages.value = msgs.length
      ? msgs.map(m => ({ role: m.role || 'ai', content: m.content || '', time: formatSessionTime(m.created_at) || String(m.time || '') }))
      : [{ role: 'ai', content: t('chat.welcome') }]
  }
  catch {
    messages.value = []
    messagesError.value = true
    toast.error(t('chat.loadMessagesFailed'))
  }
  finally { loading.value = false }
}

function retryMessages() {
  if (currentSession.value)
    selectSession(currentSession.value, currentTitle.value)
}

async function deleteSession(id: string) {
  if (guardStreaming())
    return
  uni.showModal({
    title: t('common.title'),
    content: t('chat.deleteConfirm'),
    success: async (r) => {
      if (r.confirm) {
        try {
          await ChatAPI.removeSession([id])
          sessions.value = sessions.value.filter(s => s.id !== id)
          if (currentSession.value === id) {
            currentSession.value = null
            currentTitle.value = t('chat.title')
            messages.value = [{ role: 'ai', content: t('chat.welcome') }]
          }
          toast.success(t('chat.deleted'))
        }
        catch { toast.error(t('chat.deleteFailed')) }
      }
    },
  })
}

async function sendMessage() {
  const text = inputText.value.trim()
  if (!text || streaming.value)
    return
  // 无会话时自动创建，避免"请先创建会话"的额外步骤
  let sid = currentSession.value
  if (!sid) {
    try {
      const res = await ChatAPI.createSession()
      // 兼容后端可能返回 { data: ChatSession } 或直接 ChatSession 两种结构
      const newSession = (res as { data?: ChatSession })?.data ?? (res as ChatSession)
      if (newSession?.id) {
        sessions.value.unshift(newSession)
        sid = newSession.id
        currentSession.value = sid
        currentTitle.value = newSession.title || t('chat.title')
      }
      else {
        return toast.error(t('chat.createFailed'))
      }
    }
    catch {
      return toast.error(t('chat.createFailed'))
    }
  }

  messages.value.push({ role: 'user', content: text, time: new Date().toLocaleTimeString() })
  inputText.value = ''
  // 占位 AI 消息，流式分片实时追加（打字机效果）
  messages.value.push({ role: 'ai', content: '', time: new Date().toLocaleTimeString() })
  // 取回响应式代理：直接改 push 前的原始对象不会触发视图更新
  const aiMsg = messages.value[messages.value.length - 1]!
  scrollToBottom()

  // isStreaming 只由 useAiChat 在 [DONE]/[STOPPED]/错误/断线时维护；
  // sendMessage() 在“发送完成”后就返回，这里不能提前把它清掉。
  await streamChat.sendMessage({ message: text, session_id: String(sid) }, {
    onChunk: (chunk) => {
      // 后端在回答末尾附带 \x1eMESSAGE_ID:<id>\x1e 控制记录（供反馈/评测定位消息），
      // 它不是回答正文，展示前需要过滤掉。
      const content = chunk
        .split(String.fromCharCode(30))
        .filter(part => !part.startsWith('MESSAGE_ID:'))
        .join('')
      if (content) {
        aiMsg.content += content
        scrollToBottom()
      }
    },
    onDone: () => {
      if (!aiMsg.content)
        aiMsg.content = t('chat.noReply')
    },
    onError: (err) => {
      aiMsg.content = err || t('chat.requestFailed')
    },
  })
}

/** 停止当前生成 */
function stopGenerate() {
  streamChat.stop()
}

/** 滚动到最新一条消息 */
function scrollToBottom() {
  scrollTarget.value = `msg-${visibleMessages.value.length - 1}`
  nextTick(() => {
    scrollTarget.value = ''
  })
}

function askPrompt(prompt: string) {
  const text = prompt.trim()
  if (!text || streaming.value)
    return
  inputText.value = text
  void sendMessage()
}

function firstQueryValue(value: string | string[] | undefined): string {
  return Array.isArray(value) ? value[0] || '' : value || ''
}

async function consumeEntryQuery(query?: Record<string, string | string[] | undefined>) {
  const showSessionsParam = firstQueryValue(query?.sessions) === '1'
  if (showSessionsParam)
    showSessions.value = true

  const rawSessionId = firstQueryValue(query?.session_id).trim()
  const rawPrompt = firstQueryValue(query?.prompt).trim()
  await loadSessions()
  if (showSessionsParam)
    return
  if (!rawSessionId && !rawPrompt)
    return

  if (rawSessionId) {
    const session = sessions.value.find(item => item.id === rawSessionId || item.session_id === rawSessionId)
    await selectSession(rawSessionId, session?.title)
    return
  }
  if (rawPrompt) {
    inputText.value = rawPrompt
    await sendMessage()
  }
}

onUnload(() => {
  streamChat.close()
})

onLoad((options) => {
  messages.value = [{ role: 'ai', content: t('chat.welcome') }]
  void consumeEntryQuery(options as Record<string, string | string[] | undefined>)
})
</script>

<template>
  <view class="page-wraper" style="display:flex;flex-direction:column;position:relative;height:calc(100vh - var(--window-top, 0px));overflow:hidden;">
    <!-- 会话操作条：原生导航已提供页面标题，这里不再重复画标题栏 -->
    <view class="chat-toolbar wot-bg-filled-oppo wot-border-border-main">
      <view
        class="tap-target chat-toolbar__action"
        aria-role="button"
        :aria-label="t('chat.sessionList')"
        @click="showSessions = !showSessions"
      >
        <wd-icon name="menu" size="18px" color="var(--wot-text-main)" />
        <text class="chat-toolbar__label">
          {{ t('chat.sessionList') }}
        </text>
      </view>
      <view
        class="tap-target chat-toolbar__action"
        aria-role="button"
        :aria-label="t('chat.newSession')"
        @click="createSession"
      >
        <wd-icon name="plus" size="18px" color="var(--wot-primary-6)" />
        <text class="chat-toolbar__label chat-toolbar__label--primary">
          {{ t('chat.new') }}
        </text>
      </view>
    </view>

    <!-- Session panel overlay -->
    <view v-if="showSessions" class="session-overlay wot-bg-filled-oppo" style="position:absolute;top:44px;left:0;right:0;bottom:0;z-index:100;overflow-y:auto;">
      <view class="p-sm">
        <SkeletonPage v-if="loading && sessions.length === 0" />
        <view v-else-if="sessionsError && sessions.length === 0" class="flex flex-col items-center gap-3 py-12">
          <wd-icon name="no-result" size="48px" color="var(--wot-text-auxiliary)" />
          <wd-text class="wot-text-text-secondary text-3" :text="t('chat.loadSessionsFailed')" />
          <wd-button size="small" type="primary" @click="loadSessions">
            {{ t('common.retry') }}
          </wd-button>
        </view>
        <template v-else>
          <view v-for="s in sessions" :key="s.id" class="admin-card">
            <wd-cell :title="s.title" :label="formatSessionTime(s.created_at)" center is-link @click="selectSession(s.id, s.title)">
              <template #default>
                <view class="icon-action" aria-role="button" :aria-label="t('common.delete')" @click.stop="deleteSession(s.id)">
                  <wd-icon name="delete" size="18px" color="var(--wot-danger-main)" />
                </view>
              </template>
            </wd-cell>
          </view>
          <wd-empty v-if="!loading && sessions.length === 0" :tip="t('chat.empty')" />
        </template>
      </view>
    </view>

    <!-- Messages -->
    <scroll-view
      scroll-y
      class="chat-messages wot-p-tight"
      style="flex:1;min-height:0;"
      :scroll-into-view="scrollTarget || `msg-${visibleMessages.length - 1}`"
      :scroll-with-animation="true"
    >
      <view v-if="messagesError" class="flex flex-col items-center gap-3 py-12">
        <wd-icon name="no-result" size="48px" color="var(--wot-text-auxiliary)" />
        <wd-text class="wot-text-text-secondary text-3" :text="t('chat.loadMessagesFailed')" />
        <wd-button size="small" type="primary" @click="retryMessages">
          {{ t('common.retry') }}
        </wd-button>
      </view>
      <!-- 窗口化渲染：仅渲染最近 N 条消息，支持加载更早消息 -->
      <view v-if="!messagesError && hasOlderMessages" style="padding:16rpx 0;text-align:center;">
        <wd-button size="small" variant="plain" @click="loadOlderMessages">
          {{ formatMessage(t, 'chat.loadMore', { count: messages.length - visibleMessages.length }) }}
        </wd-button>
      </view>
      <template v-if="!messagesError">
        <view v-for="(msg, i) in visibleMessages" :id="`msg-${i}`" :key="i" style="margin-bottom:24rpx;">
          <view class="flex items-start gap-sm" :class="msg.role === 'user' ? 'flex-row-reverse' : ''">
            <view
              v-if="msg.role === 'user'"
              class="h-8 w-8 flex shrink-0 items-center justify-center rounded-full"
              style="background: linear-gradient(135deg, var(--wot-primary-6), var(--wot-primary-7));"
            >
              <wd-icon name="user" size="18px" color="#FFFFFF" />
            </view>
            <wd-avatar v-else size="32px" shape="round" src="/static/logo.png" />
            <view
              class="max-w-[72%] break-words px-3 py-2"
              :class="msg.role === 'user' ? 'wot-bg-primary-6 wot-text-text-white' : 'wot-bg-filled-oppo wot-text-text-main wot-border-border-main'"
              :style="{
                borderRadius: msg.role === 'user' ? '12px 12px 4px 12px' : '12px 12px 12px 4px',
                border: msg.role === 'user' ? 'none' : '1px solid var(--wot-border-main)',
              }"
            >
              <!-- AI 消息渲染 markdown；用户消息保持纯文本 -->
              <template v-if="msg.role !== 'user'">
                <wd-loading v-if="streaming && !msg.content" />
                <mp-html v-else :content="msg.content" markdown :tag-style="MARKDOWN_TAG_STYLE" />
              </template>
              <wd-text v-else style="white-space:pre-wrap;font-size:var(--font-sm);line-height:1.7;" :text="msg.content" />
              <wd-text v-if="msg.time" style="font-size:12px;opacity:0.85;margin-top:8rpx;display:block;" :style="msg.role === 'user' ? 'text-align:right' : 'text-align:left'" :text="msg.time" />
            </view>
          </view>
        </view>
      </template>
      <view v-if="showSuggestions && !messagesError && chatPrompts.length" class="chat-suggestions-wrap">
        <view class="chat-suggestions__title wot-text-text-secondary">
          {{ t('aiEntry.question') }}
        </view>
        <view class="chat-suggestions">
          <view
            v-for="item in chatPrompts"
            :key="item.key"
            class="chat-suggestions__item"
            @click="askPrompt(t(item.promptKey))"
          >
            {{ t(item.labelKey) }}
          </view>
        </view>
      </view>
    </scroll-view>

    <!-- Input -->
    <view class="chat-composer">
      <view class="chat-composer__row">
        <wd-input
          v-model="inputText"
          :placeholder="t('chat.inputPlaceholder')"
          :disabled="streaming"
          custom-class="chat-composer__input"
          confirm-type="send"
          @confirm="sendMessage"
        />
        <wd-button
          v-if="streaming"
          custom-class="chat-composer__action"
          type="danger"
          variant="plain"
          size="medium"
          round
          @click="stopGenerate"
        >
          {{ t('chat.stop') }}
        </wd-button>
        <wd-button
          v-else
          custom-class="chat-composer__action"
          :disabled="!inputText.trim()"
          type="primary"
          size="medium"
          round
          @click="sendMessage"
        >
          {{ t('common.send') }}
        </wd-button>
      </view>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.chat-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-shrink: 0;
  padding: 0 8px;
  border-bottom: 1px solid var(--wot-border-main);
}

.chat-toolbar__action {
  gap: 8px;
}

.chat-toolbar__label {
  font-size: 14px;
  color: var(--wot-text-secondary);
}

.chat-toolbar__label--primary {
  color: var(--wot-primary-6);
}

.chat-suggestions-wrap {
  padding: 4px 2px 8px;
}

.chat-suggestions__title {
  margin-bottom: 8px;
  font-size: 12px;
}

.chat-suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.chat-suggestions__item {
  padding: 7px 14px;
  border: 1px solid rgba(79, 70, 229, 0.22);
  border-radius: 999px;
  background: rgba(79, 70, 229, 0.07);
  color: var(--wot-primary-6);
  font-size: 13px;
  line-height: 1.4;
}
</style>

<style lang="scss">
.chat-composer {
  flex-shrink: 0;
  padding: 8px 12px calc(10px + env(safe-area-inset-bottom, 0px));
  border-top: 1px solid var(--wot-border-main);
  background: var(--wot-bg-filled-oppo);
  box-shadow: 0 -2px 12px rgba(15, 23, 42, 0.04);
}

.chat-composer__row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.chat-composer__input {
  flex: 1;
  min-width: 0;
  height: 40px;
  padding: 0 14px;
  border: 1px solid var(--wot-border-main);
  border-radius: 20px;
  background: var(--wot-filled-content);
  box-sizing: border-box;
  transition: border-color 0.2s ease, background-color 0.2s ease, box-shadow 0.2s ease;
}

.chat-composer__input:focus-within {
  border-color: var(--wot-primary-6);
  background: var(--wot-bg-filled-oppo);
  box-shadow: 0 0 0 3px rgba(79, 107, 255, 0.12);
}

.chat-composer__input .wd-input__inner {
  height: 24px;
  min-height: 24px;
  line-height: 24px;
  font-size: 14px;
}

.chat-composer .chat-composer__action {
  flex-shrink: 0;
  height: 40px;
  line-height: 40px;
  min-width: 68px;
  padding: 0 16px;
  font-size: 14px;
}
</style>
