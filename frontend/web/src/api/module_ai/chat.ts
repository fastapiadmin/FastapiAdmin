import { request } from "@utils";
import type { ExtendedRequestConfig } from "@/utils/http";

const API_PATH = "/task/ai/chat";

/** 会话分页列表查询（列表接口） */
export interface ChatSessionListQuery extends PageQuery {
  title?: string;
  created_at?: string[];
  updated_at?: string[];
}

export const AiChatAPI = {
  getSessionList(query: ChatSessionListQuery) {
    return request<ApiResponse<PageResult<ChatSession>>>({
      url: `${API_PATH}/list`,
      method: "get",
      params: query,
    });
  },

  createSession(body: { title: string; disable_memory?: boolean }) {
    return request<ApiResponse<ChatSession>>({
      url: `${API_PATH}/create`,
      method: "post",
      data: body,
    });
  },

  updateSession(id: string, body: { title: string }) {
    return request<ApiResponse<ChatSession>>({
      url: `${API_PATH}/update/${id}`,
      method: "put",
      data: body,
    });
  },

  deleteSession(body: string[]) {
    return request<ApiResponse>({
      url: `${API_PATH}/delete`,
      method: "delete",
      data: body,
    });
  },

  chat(body: {
    message: string;
    session_id?: string | null;
    use_tools?: boolean;
    mode?: string;
    skill_codes?: string[];
    mcp_server_codes?: string[];
    agent_code?: string | null;
  }) {
    return request<ApiResponse<AiChatResponse>>({
      url: `${API_PATH}/ai-chat`,
      method: "post",
      data: { ...body, use_tools: body.use_tools ?? true },
    });
  },

  getSessionDetail(sessionId: string) {
    return request<ApiResponse<ChatSessionDetail>>({
      url: `${API_PATH}/detail/${sessionId}`,
      method: "get",
    });
  },

  listTaskArtifacts(params: { task_type: "chat" | "workflow"; task_id: string }) {
    return request<ApiResponse<AiTaskArtifact[]>>({
      url: `${API_PATH}/artifacts`,
      method: "get",
      params,
    });
  },

  createTaskArtifact(body: {
    task_type: "chat" | "workflow";
    task_id: string;
    task_title?: string | null;
    name: string;
    format: "markdown" | "json" | "text";
    content: string;
  }) {
    return request<ApiResponse<AiTaskArtifact>>({
      url: `${API_PATH}/artifacts`,
      method: "post",
      data: body,
      timeout: 120000,
    });
  },

  uploadTaskArtifact(params: {
    task_type: "chat" | "workflow";
    task_id: string;
    task_title?: string | null;
    file: File;
  }) {
    const form = new FormData();
    form.append("file", params.file);
    form.append("task_type", params.task_type);
    form.append("task_id", params.task_id);
    if (params.task_title) form.append("task_title", params.task_title);
    return request<ApiResponse<AiTaskArtifact>>({
      url: `${API_PATH}/artifacts/upload`,
      method: "post",
      data: form,
      timeout: 180000,
    });
  },

  runOpsDigest() {
    return request<ApiResponse<AiOpsDigest>>({
      url: `${API_PATH}/ops/digest`,
      method: "post",
      data: {},
      timeout: 180000,
    });
  },

  listKnowledge() {
    return request<ApiResponse<{ total: number; items: AiKnowledgeDoc[] }>>({
      url: `${API_PATH}/knowledge/list`,
      method: "get",
    });
  },

  uploadKnowledge(file: File, visibility = "public", roleIds: number[] = []) {
    const form = new FormData();
    form.append("file", file);
    return request<ApiResponse<Record<string, any>>>({
      url: `${API_PATH}/knowledge/upload`,
      method: "post",
      params: { visibility, role_ids: roleIds.join(",") },
      data: form,
      timeout: 180000,
    });
  },

  ingestKnowledge(body: {
    title: string;
    content: string;
    source?: string;
    visibility?: string;
    role_ids?: number[];
  }) {
    return request<ApiResponse<Record<string, any>>>({
      url: `${API_PATH}/knowledge/text`,
      method: "post",
      data: body,
      timeout: 180000,
    });
  },

  detailKnowledge(name: string) {
    return request<ApiResponse<AiKnowledgeDetail>>({
      url: `${API_PATH}/knowledge/detail`,
      method: "get",
      params: { name },
    });
  },

  updateKnowledge(body: {
    old_name: string;
    title: string;
    content: string;
    source?: string;
    visibility?: string;
    role_ids?: number[];
  }) {
    return request<ApiResponse<Record<string, any>>>({
      url: `${API_PATH}/knowledge/update`,
      method: "put",
      data: body,
      timeout: 180000,
    });
  },

  reindexKnowledge(name: string) {
    return request<ApiResponse<Record<string, any>>>({
      url: `${API_PATH}/knowledge/reindex`,
      method: "post",
      data: { name },
      timeout: 180000,
    });
  },

  deleteKnowledge(name: string) {
    return request<ApiResponse<Record<string, any>>>({
      url: `${API_PATH}/knowledge/delete`,
      method: "delete",
      data: { name },
    });
  },

  saveEvalCaseSet(name: string, cases: Array<{ query: string; expected_title: string }>) {
    return request<ApiResponse<{ id: number }>>({
      url: `${API_PATH}/knowledge/eval/cases/save`,
      method: "post",
      data: { name, cases },
    });
  },

  listEvalCaseSets() {
    return request<ApiResponse<AiEvalCaseSet[]>>({
      url: `${API_PATH}/knowledge/eval/cases/list`,
      method: "get",
    });
  },

  deleteEvalCaseSet(recordId: number) {
    return request<ApiResponse<Record<string, any>>>({
      url: `${API_PATH}/knowledge/eval/cases/delete`,
      method: "delete",
      data: { record_id: recordId },
    });
  },

  listEvalRecords() {
    return request<ApiResponse<AiEvalRecord[]>>({
      url: `${API_PATH}/knowledge/eval/list`,
      method: "get",
    });
  },

  deleteEvalRecord(recordId: number) {
    return request<ApiResponse<Record<string, any>>>({
      url: `${API_PATH}/knowledge/eval/delete`,
      method: "delete",
      data: { record_id: recordId },
    });
  },

  evaluateRetrieval(body: {
    cases: Array<{ query: string; expected_title: string }>;
    top_k?: number;
  }) {
    return request<ApiResponse<AiRetrievalEval>>({
      url: `${API_PATH}/knowledge/retrieval/eval`,
      method: "post",
      data: body,
      timeout: 180000,
    });
  },

  runEvalSuite(body: {
    name?: string;
    team_code?: string;
    min_pass_rate?: number;
    cases: Array<{ input: string; criteria?: string; expected_tool_calls?: string[] }>;
  }) {
    return request<ApiResponse<Record<string, any>>>({
      url: `${API_PATH}/knowledge/eval/suite/run`,
      method: "post",
      data: body,
      timeout: 180000,
    });
  },

  evaluateAnswer(body: {
    query: string;
    answer: string;
    expected_answer?: string;
    criteria?: string;
  }) {
    return request<ApiResponse<AiAnswerEval>>({
      url: `${API_PATH}/knowledge/answer/eval`,
      method: "post",
      data: body,
      timeout: 180000,
    });
  },

  submitFeedback(body: {
    session_id: string;
    message_id: string;
    question: string;
    answer: string;
    rating: "up" | "down";
    comment?: string;
  }) {
    return request<ApiResponse<AiChatFeedback>>({
      url: `${API_PATH}/feedback`,
      method: "post",
      data: body,
    });
  },

  listFeedback(params?: { session_id?: string; limit?: number }) {
    return request<ApiResponse<AiChatFeedback[]>>({
      url: `${API_PATH}/feedback/list`,
      method: "get",
      params,
    });
  },

  runFeedbackEval(body: { feedback_ids: number[]; min_pass_rate?: number }) {
    return request<ApiResponse<Record<string, any>>>({
      url: `${API_PATH}/feedback/eval`,
      method: "post",
      data: body,
      timeout: 180000,
    });
  },

  askKnowledge(body: { query: string; limit?: number }) {
    return request<ApiResponse<AiKnowledgeAnswer>>({
      url: `${API_PATH}/knowledge/ask`,
      method: "post",
      data: body,
      timeout: 180000,
    });
  },

  searchKnowledge(body: { query: string; limit?: number }) {
    return request<ApiResponse<Record<string, any>>>({
      url: `${API_PATH}/knowledge/search`,
      method: "post",
      data: body,
      timeout: 180000,
    });
  },

  listTraces(params?: { session_id?: string; page?: number; page_size?: number }) {
    return request<ApiResponse<{ total: number; items: AiTrace[] }>>({
      url: `${API_PATH}/trace/list`,
      method: "get",
      params,
    });
  },

  getTraceDetail(traceId: string) {
    return request<ApiResponse<{ trace: AiTrace; spans: AiSpan[] }>>({
      url: `${API_PATH}/trace/detail/${traceId}`,
      method: "get",
    });
  },

  listMemory() {
    return request<ApiResponse<AiMemory[]>>({
      url: `${API_PATH}/memory/list`,
      method: "get",
    });
  },

  deleteMemory(memoryIds: string[] = []) {
    return request<ApiResponse<Record<string, any>>>({
      url: `${API_PATH}/memory/delete`,
      method: "delete",
      data: { memory_ids: memoryIds },
    });
  },

  startOpsFollowup() {
    return request<ApiResponse<AiOpsFollowupStart>>({
      url: `${API_PATH}/ops/followup/start`,
      method: "post",
      data: {},
      timeout: 180000,
    });
  },

  getPendingApprovals() {
    return request<
      ApiResponse<{
        hitl: AiOpsFollowupPending[];
        tools: AiToolPending[];
        workflows: AiWorkflowPending[];
        total: number;
      }>
    >({
      url: `${API_PATH}/approvals/pending`,
      method: "get",
    });
  },

  getPendingFollowups() {
    return request<ApiResponse<AiOpsFollowupPending[]>>({
      url: `${API_PATH}/ops/followup/pending`,
      method: "get",
    });
  },

  confirmOpsFollowup(runId: string) {
    return request<ApiResponse<AiOpsFollowupResult>>({
      url: `${API_PATH}/ops/followup/confirm`,
      method: "post",
      data: { run_id: runId },
      timeout: 180000,
    });
  },

  // ============ AI 写操作确认 ============ //
  getToolAudits(query: PageQuery & { tool_name?: string }) {
    return request<ApiResponse<PageResult<AiToolAudit>>>({
      url: `${API_PATH}/tools/audits`,
      method: "get",
      params: query,
    });
  },
  getPendingTools() {
    return request<ApiResponse<AiToolPending[]>>({
      url: `${API_PATH}/tools/pending`,
      method: "get",
    });
  },

  confirmTool(confirmationId: string) {
    return request<ApiResponse<AiToolConfirmResult>>({
      url: `${API_PATH}/tools/confirm`,
      method: "post",
      data: { confirmation_id: confirmationId },
    });
  },

  // ============ AI 模型配置 ============ //
  getReadiness() {
    return request<ApiResponse<AiReadiness>>({
      url: `${API_PATH}/readiness`,
      method: "get",
    });
  },

  getModelConfig() {
    return request<ApiResponse<AiModelConfigList>>({
      url: `${API_PATH}/model`,
      method: "get",
    });
  },

  createModelConfig(body: AiModelConfigInput) {
    return request<ApiResponse<AiModelConfigItem>>({
      url: `${API_PATH}/model`,
      method: "post",
      data: body,
    });
  },

  updateModelConfig(id: string, body: AiModelConfigUpdateInput) {
    return request<ApiResponse<AiModelConfigItem>>({
      url: `${API_PATH}/model/${id}`,
      method: "put",
      data: body,
    });
  },

  deleteModelConfig(id: string) {
    return request<ApiResponse<null>>({
      url: `${API_PATH}/model/${id}`,
      method: "delete",
    });
  },

  activateModelConfig(id: string) {
    return request<ApiResponse<null>>({
      url: `${API_PATH}/model/${id || "__default__"}/activate`,
      method: "post",
    });
  },

  /** 拉取接口可用模型列表（按填写中的地址与密钥探测，不落库） */
  listAvailableModels(body: { base_url: string; api_key?: string; config_id?: string }) {
    return request<ApiResponse<AiModelOption[]>>({
      url: `${API_PATH}/model/available`,
      method: "post",
      data: body,
    });
  },

  /** 测试接口连通性（按填写中的参数探测，不落库） */
  testModelConnection(body: { base_url: string; api_key?: string; config_id?: string; model_id: string }) {
    const config: ExtendedRequestConfig = {
      url: `${API_PATH}/model/test`,
      method: "post",
      showErrorMessage: false,
      data: body,
    };
    return request<ApiResponse<AiModelTestResult>>(config);
  },

  /** 在系统工单里确认或拒绝 AI 待确认项 */
  decideHitlTicket(ticketId: number, approved: boolean) {
    return request<ApiResponse<{ status?: string; tool_name?: string }>>({
      url: `${API_PATH}/hitl/tickets/${ticketId}/decision`,
      method: "post",
      data: { approved },
    });
  },
};

export interface AiModelOption {
  id: string;
  owned_by?: string | null;
}

export type AiReadiness = Record<"chat" | "knowledge" | "mcp", "configured" | "missing" | "unknown">;

export interface AiModelTestResult {
  ok: boolean;
  model_id: string;
  latency_ms: number;
}

export interface AiModelConfigBase {
  name: string;
  base_url: string;
  model_id: string;
  temperature: number;
  max_tokens?: number | null;
  top_p?: number | null;
}

export interface AiModelConfigInput extends AiModelConfigBase {
  api_key: string;
}

export interface AiModelConfigUpdateInput extends AiModelConfigBase {
  api_key?: string;
}

export interface AiModelConfigItem extends AiModelConfigBase {
  id: string;
  created_time: string | null;
  has_api_key: boolean;
}

export interface AiModelConfigList {
  items: AiModelConfigItem[];
  active_id: string | null;
}

export default AiChatAPI;

export interface ChatSessionMessage {
  id: string;
  role: string;
  content: string;
  created_at: number | null;
}

export interface AiTaskArtifact {
  id: number;
  task_type: "chat" | "workflow";
  task_id: string;
  task_title?: string | null;
  name: string;
  kind: "result" | "attachment";
  format?: string | null;
  content?: string | null;
  file_path?: string | null;
  file_url?: string | null;
  file_name?: string | null;
  file_size?: number | null;
  created_id?: number | null;
  created_time?: string | null;
}

export interface ChatSession {
  disable_memory?: boolean;
  session_id: string;
  agent_id: string | null;
  team_id: string | null;
  team_name: string | null;
  workflow_id: string | null;
  user_id: string | null;
  session_data: Record<string, any> | null;
  agent_data: Record<string, any> | null;
  team_data: Record<string, any> | null;
  workflow_data: Record<string, any> | null;
  metadata: Record<string, any> | null;
  runs: Array<Record<string, any>> | null;
  metrics?: SessionMetrics | null;
  summary: Record<string, any> | null;
  created_at: number | null;
  updated_at: number | null;

  id: string;
  title: string | null;
  created_time: string | null;
  updated_time: string | null;
  message_count: number;
  messages: ChatSessionMessage[];
  agent_code?: string | null;
  agent_name?: string | null;
}

export interface SessionGroup {
  id: string;
  title: string;
  sessions: ChatSession[];
}

export interface UserInfo {
  id: number;
  name: string;
  username: string;
  avatar: string;
  email: string;
}

export interface AiChatResponse {
  response: string;
  session_id: string;
  function_calls: Array<{
    name: string;
    arguments: Record<string, any>;
  }> | null;
  action: Record<string, any> | null;
}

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

export interface ChatSessionDetail {
  disable_memory?: boolean;
  mode?: "project" | "ops" | "automation";
  skill_codes?: string[];
  mcp_server_codes?: string[];
  session_id: string;
  agent_id: string | null;
  team_id: string | null;
  team_name: string | null;
  workflow_id: string | null;
  user_id: string | null;
  session_data: Record<string, any> | null;
  agent_data: Record<string, any> | null;
  team_data: Record<string, any> | null;
  workflow_data: Record<string, any> | null;
  metadata: Record<string, any> | null;
  runs: Array<Record<string, any>> | null;
  metrics?: SessionMetrics | null;
  summary: Record<string, any> | null;
  created_at: number | null;
  updated_at: number | null;

  id: string;
  title: string | null;
  created_time: string | null;
  updated_time: string | null;
  message_count: number;
  messages: ChatSessionMessage[];
  agent_code?: string | null;
  agent_name?: string | null;
}

export interface AiToolPending {
  confirmation_id: string;
  tool_name: string;
  summary: string;
  arguments: Record<string, any>;
}

export interface AiToolConfirmResult {
  tool_name: string;
  status: string;
  result: Record<string, any>;
}

export interface AiToolAudit {
  id: number;
  username: string;
  description?: string | null;
  request_path: string;
  request_method: string;
  response_code: number;
  process_time?: string | null;
  request_ip?: string | null;
  created_time?: string | null;
}

export interface AiOpsDigest {
  session_id: string;
  summary: string;
  anomalies: string[];
  actions: string[];
  risk: "low" | "medium" | "high" | "unknown" | string;
  metrics: Record<string, any>;
}

export interface AiOpsFollowupStart {
  run_id: string;
  session_id: string;
  confirmation_message: string | null;
  digest: Record<string, any>;
}

export interface AiWorkflowPending {
  run_id: string | null;
  workflow_id: number | null;
  workflow_code: string;
  workflow_name: string;
  session_id: string | null;
  requirements: Array<{ step_id?: string; confirmation_message?: string; step_name?: string }>;
  created_time?: string | null;
}

export interface AiOpsFollowupPending {
  run_id: string;
  session_id?: string | null;
  summary: string;
  anomalies: string[];
  actions: string[];
  risk: string;
  confirmation_message?: string | null;
}

export interface AiOpsFollowupResult {
  run_id: string;
  status: string;
  result: { ticket_id: number; title: string };
}

export interface AiKnowledgeDoc {
  name: string;
  source: string;
  visibility?: string;
  chunks: number;
  updated_at?: string | null;
}

export interface AiKnowledgeAnswer {
  answer: string;
  citations: Array<{ title: string; source: string }>;
}

export interface AiKnowledgeDetail {
  name: string;
  content: string;
  source: string;
  visibility: string;
  role_ids: number[];
}

export interface AiMemory {
  memory_id?: string;
  memory: string;
  topics?: string[];
  created_at?: string;
  updated_at?: string;
}

export interface AiAnswerEval {
  score: number | null;
  passed: boolean;
  reason: string;
  criteria: string;
  pass_rate: number;
}

export interface AiRetrievalEvalItem {
  query: string;
  expected_title: string;
  hit: boolean;
  rank: number | null;
  titles: string[];
}

export interface AiRetrievalEval {
  total: number;
  top_k: number;
  hit_rate: number;
  mrr: number;
  items: AiRetrievalEvalItem[];
}

export interface AiEvalRecord {
  id: number;
  name: string;
  eval_type: string;
  cases: any;
  result: any;
  created_time?: string | null;
}

export interface AiEvalCaseSet {
  id: number;
  name: string;
  cases: Array<{ query: string; expected_title: string }>;
  created_time?: string | null;
}

export interface AiChatFeedback {
  id: number;
  session_id: string;
  message_id: string;
  question: string;
  answer: string;
  rating: "up" | "down";
  comment: string;
  eval_record_id: number | null;
  created_time?: string | null;
  updated_time?: string | null;
}

export interface AiTrace {
  trace_id: string;
  name: string;
  status: string;
  start_time: string;
  end_time: string;
  duration_ms: number;
  total_spans: number;
  error_count: number;
  run_id?: string | null;
  session_id?: string | null;
  user_id?: string | null;
  created_at: string;
}

export interface AiSpan {
  span_id: string;
  trace_id: string;
  parent_span_id?: string | null;
  name: string;
  span_kind: string;
  status_code: string;
  status_message?: string | null;
  start_time: string;
  end_time: string;
  duration_ms: number;
  attributes: Record<string, any>;
}
