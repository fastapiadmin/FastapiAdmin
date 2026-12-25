import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useUserStore } from '@/store/userStore'

export interface AiChatStreamHandlers {
  /** 收到内容分片（追加到当前 AI 消息） */
  onChunk?: (text: string) => void
  /** 生成结束（[DONE] / [STOPPED]） */
  onDone?: () => void
  /** 连接或生成错误 */
  onError?: (message: string) => void
}

/** 构建 AI 对话 WebSocket 地址：优先 VITE_APP_WS_ENDPOINT，否则从 API 域名推导（http→ws） */
function buildChatWsUrl(): string {
  let wsBase = import.meta.env.VITE_APP_WS_ENDPOINT || ''
  if (!wsBase) {
    const apiBase = import.meta.env.VITE_API_BASE_URL || ''
    wsBase = apiBase.replace(/^http/, 'ws')
  }
  // 用 ?? 而不是 ||：允许开发预览把 VITE_APP_BASE_API 显式设为空串直连后端，
  // 否则 WebSocket 会拼出 /api/v1 前缀，而 HTTP 请求没有，两者不一致。
  const apiPrefix = import.meta.env.VITE_APP_BASE_API ?? '/api/v1'
  // 注意：AI 域挂在后端 /task 前缀下，漏掉前缀会在握手阶段直接 404
  return `${wsBase.replace(/\/$/, '')}${apiPrefix}/task/ai/chat/ws`
}

/**
 * 构建 WebSocket 子协议列表，令牌放在 `Sec-WebSocket-Protocol` 中，
 * 避免 JWT 进入反向代理与服务 access log。
 * 第一项 `access_token` 是握手成功后服务端需要回显的值。
 */
function buildChatWsProtocols(): string[] {
  const token = useUserStore().getAccessToken() || ''
  if (!token)
    return []
  return ['access_token', `access_token.${token}`]
}

/**
 * AI 对话流式输出（WebSocket）
 * 协议（对应后端 /api/v1/task/ai/chat/ws）：
 * - 发送：{"message": "...", "session_id": "..."} | {"action": "stop"}
 * - 接收：内容分片（纯文本）→ [DONE] 结束 / [STOPPED] 停止确认
 */
export function useAiChat() {
  const { t } = useI18n()
  const isStreaming = ref(false)
  let socketTask: ReturnType<typeof uni.connectSocket> | null = null
  let pendingOpen: Promise<void> | null = null
  let resolveOpen: (() => void) | null = null
  let connectTimer: ReturnType<typeof setTimeout> | null = null
  let closedByUser = false
  let handlers: AiChatStreamHandlers = {}
  const CONNECT_TIMEOUT_MS = 15000

  function ensureConnected(): Promise<void> {
    if (socketTask)
      return pendingOpen ?? Promise.resolve()
    closedByUser = false
    const opening = new Promise<void>((resolve) => {
      resolveOpen = resolve
    })
    pendingOpen = opening
    const task = uni.connectSocket({
      url: buildChatWsUrl(),
      protocols: buildChatWsProtocols(),
      complete: () => {},
    })
    socketTask = task

    function finishOpen() {
      if (connectTimer) {
        clearTimeout(connectTimer)
        connectTimer = null
      }
      resolveOpen?.()
      resolveOpen = null
      pendingOpen = null
    }

    // 网络异常时部分端不会触发 open/error 回调，必须给用户一个明确的超时反馈
    connectTimer = setTimeout(() => {
      if (socketTask !== task)
        return
      socketTask = null
      isStreaming.value = false
      finishOpen()
      handlers.onError?.(t('chat.wsConnectTimeout'))
      try {
        task.close({ code: 1000, reason: 'connect timeout' })
      }
      catch {}
    }, CONNECT_TIMEOUT_MS)

    task.onOpen(() => {
      if (socketTask !== task)
        return
      finishOpen()
    })
    task.onMessage((res) => {
      if (socketTask !== task)
        return
      const text = typeof res.data === 'string' ? res.data : ''
      if (text === '[DONE]' || text === '[STOPPED]') {
        isStreaming.value = false
        handlers.onDone?.()
      }
      else if (text) {
        handlers.onChunk?.(text)
      }
    })
    task.onError((err) => {
      if (socketTask !== task)
        return
      // A failed socket must not be reused: clear it before reporting the error
      // so the next send establishes a fresh connection.
      finishOpen()
      socketTask = null
      isStreaming.value = false
      handlers.onError?.(err?.errMsg || t('chat.wsConnectFailed'))
    })
    task.onClose(() => {
      if (socketTask !== task)
        return
      socketTask = null
      finishOpen()
      if (!closedByUser) {
        isStreaming.value = false
        handlers.onError?.(t('chat.wsDisconnected'))
      }
    })
    return opening
  }

  /** 发送一条流式对话消息（自动建立/复用连接） */
  async function sendMessage(
    payload: { message: string, session_id?: string | null },
    handler: AiChatStreamHandlers,
  ): Promise<void> {
    handlers = handler
    isStreaming.value = true
    try {
      await ensureConnected()
      socketTask?.send({
        data: JSON.stringify({ message: payload.message, session_id: payload.session_id || undefined }),
      })
    }
    catch {
      isStreaming.value = false
      handlers.onError?.(t('chat.wsSendFailed'))
    }
  }

  /** 停止当前生成（后端停止后返回 [STOPPED]） */
  function stop() {
    if (!isStreaming.value)
      return
    try {
      socketTask?.send({ data: JSON.stringify({ action: 'stop' }) })
    }
    catch { /* 忽略发送失败 */ }
  }

  /** 关闭连接（页面卸载时调用） */
  function close() {
    closedByUser = true
    isStreaming.value = false
    if (socketTask) {
      socketTask.close({ code: 1000, reason: 'page unload' })
      socketTask = null
    }
    if (pendingOpen) {
      if (connectTimer) {
        clearTimeout(connectTimer)
        connectTimer = null
      }
      resolveOpen?.()
      resolveOpen = null
      pendingOpen = null
    }
  }

  return { isStreaming, sendMessage, stop, close }
}
