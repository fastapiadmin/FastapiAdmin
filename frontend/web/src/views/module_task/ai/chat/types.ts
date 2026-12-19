export type ChatMode = "project" | "ops" | "automation";

// 聊天消息类型
export interface ChatMessage {
  id: string;
  type: "user" | "assistant";
  content: string;
  timestamp: number;
  loading?: boolean;
  collapsed?: boolean;
  toolStatus?: string;
  files?: UploadedFile[];
  /** 服务端（Agno）消息 ID：用于回答反馈与评测回溯 */
  serverId?: string;
  /** 当前用户对该回答的反馈 */
  feedback?: "up" | "down";
  /** 反馈提交中 */
  feedbackPending?: boolean;
}

// 上传文件类型
export interface UploadedFile {
  id: string;
  name: string;
  size: number;
  type: string;
  url?: string;
  file?: File;
}

// 会话消息类型（来自后端）
export interface SessionMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_time?: string;
}

// 会话运行指标
export interface SessionMetrics {
  run_count: number;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  reasoning_tokens: number;
  cache_read_tokens: number;
  duration: number;
  avg_duration: number;
}

// 会话详情类型
export interface SessionDetail {
  id: string;
  title: string;
  created_time?: string;
  updated_time?: string;
  message_count: number;
  messages: SessionMessage[];
  metrics?: SessionMetrics;
}
