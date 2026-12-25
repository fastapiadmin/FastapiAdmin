/**
 * AI 聊天 API 模块（对应后端 module_ai 插件）
 */
import { http } from '@/http'

const AI_BASE = '/task/ai/chat'

export const ChatAPI = {
  /** 获取会话列表 */
  getSessions(params?: Record<string, any>): Promise<PageResult<ChatSession>> {
    return http.Get(`${AI_BASE}/list`, params)
  },
  /** 创建会话 */
  createSession(title?: string): Promise<ChatSession> {
    return http.Post(`${AI_BASE}/create`, { title: title || '新对话' })
  },
  /** 获取会话详情（含消息列表） */
  getDetail(sessionId: string): Promise<{ messages: ChatMessage[] }> {
    return http.Get(`${AI_BASE}/detail/${sessionId}`)
  },
  /** 更新会话标题 */
  updateSession(sessionId: string, data: Record<string, any>): Promise<void> {
    return http.Put(`${AI_BASE}/update/${sessionId}`, data)
  },
  /** 删除会话 */
  removeSession(ids: string[]): Promise<void> {
    return http.Delete(`${AI_BASE}/delete`, ids)
  },
  /** 发送消息 (非流式) */
  sendMessage(sessionId: string, content: string): Promise<ChatMessage> {
    // silent：聊天页将错误内联展示为 AI 消息，避免与全局 toast 重复提示
    return http.Post(`${AI_BASE}/ai-chat`, { session_id: sessionId, content }, { meta: { silent: true } })
  },
  /** 获取 AI 模型配置列表 */
  getModels(): Promise<AIModelList> {
    return http.Get(`${AI_BASE}/model`)
  },
  /** 新增 AI 模型配置 */
  createModel(data: AIModelForm): Promise<AIModelConfig> {
    return http.Post(`${AI_BASE}/model`, data)
  },
  /** 更新 AI 模型配置（api_key 留空表示保留已保存的密钥） */
  updateModel(configId: string, data: AIModelUpdateForm): Promise<AIModelConfig> {
    return http.Put(`${AI_BASE}/model/${configId}`, data)
  },
  /** 删除 AI 模型配置 */
  deleteModel(configId: string): Promise<void> {
    return http.Delete(`${AI_BASE}/model/${configId}`)
  },
  /** 切换激活的 AI 模型配置 */
  activateModel(configId: string): Promise<void> {
    return http.Post(`${AI_BASE}/model/${configId}/activate`)
  },
}

/* ==================== 类型定义 ==================== */

export interface ChatSession {
  id: string
  session_id?: string
  session_name?: string
  title?: string
  created_at?: number
}

export interface ChatMessage {
  id?: string
  role: string
  content: string
  created_at?: number
  time?: string
}

export interface AIModelForm {
  name: string
  base_url: string
  api_key: string
  model_id: string
  temperature?: number
  max_tokens?: number | null
  top_p?: number | null
}

/** 更新时 api_key 可省略或留空，表示保留已保存的密钥 */
export type AIModelUpdateForm = Omit<AIModelForm, 'api_key'> & { api_key?: string }

/** 后端配置项：id 为字符串，密钥只返回是否已保存，不回显明文 */
export interface AIModelConfig {
  id: string
  name: string
  base_url: string
  model_id: string
  temperature?: number
  max_tokens?: number | null
  top_p?: number | null
  has_api_key: boolean
  created_time?: string
}

/** 模型配置列表响应：items 为配置数组，active_id 为当前激活的配置 id */
export interface AIModelList {
  items: AIModelConfig[]
  active_id: string | null
}
