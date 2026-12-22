import { request } from "@utils";

const API_PATH = "/task/ai/management";

export interface AiAgent {
  id?: number;
  name: string;
  code: string;
  description?: string | null;
  instructions?: string | null;
  llm_config?: Record<string, any> | null;
  tool_keys?: string[];
  skill_codes?: string[];
  mcp_server_codes?: string[];
  visibility?: string;
  dept_id?: number | null;
  status?: number;
  created_time?: string;
}

export interface AiWorkflowRun {
  id: number;
  workflow_code: string;
  workflow_name: string;
  session_id?: string | null;
  status: string;
  input_message?: string | null;
  content?: string | null;
  steps: Array<Record<string, any>>;
  error?: string | null;
  duration_ms: number;
  created_time?: string | null;
}

export interface AiWorkflow {
  id?: number;
  name: string;
  code: string;
  description?: string | null;
  steps: Array<{ team_code: string; message?: string }>;
  status?: number;
  created_time?: string | null;
}

export interface AiTeam {
  id?: number;
  name: string;
  code: string;
  description?: string | null;
  mode: string;
  member_codes: string[];
  instructions?: string | null;
  dept_id?: number | null;
  max_iterations: number;
  enable_planning: boolean;
  enable_reflection: boolean;
  max_reflections: number;
  status?: number;
  created_time?: string;
}

export interface AiSkill {
  id?: number;
  name: string;
  code: string;
  description?: string | null;
  instructions: string;
  status?: number;
  created_time?: string;
}

export interface AiMcpServer {
  id?: number;
  name: string;
  code: string;
  description?: string | null;
  transport: string;
  command?: string | null;
  url?: string | null;
  allowed_tools: string[];
  tool_permissions: Record<string, string>;
  confirm_tools: string[];
  timeout_seconds: number;
  status?: number;
  created_time?: string;
}

export interface AiToolOption {
  name: string;
  description: string;
}

const ManagementAPI = {
  listAgents(params: Record<string, any> = {}) {
    return request<ApiResponse<PageResult<AiAgent>>>({
      url: `${API_PATH}/agents`,
      method: "get",
      params,
    });
  },
  createAgent(body: AiAgent) {
    return request<ApiResponse<AiAgent>>({ url: `${API_PATH}/agents`, method: "post", data: body });
  },
  updateAgent(id: number, body: AiAgent) {
    return request<ApiResponse<AiAgent>>({
      url: `${API_PATH}/agents/${id}`,
      method: "put",
      data: body,
    });
  },
  deleteAgent(ids: number[]) {
    return request<ApiResponse>({ url: `${API_PATH}/agents`, method: "delete", data: ids });
  },
  listWorkflows(params: Record<string, any> = {}) {
    return request<ApiResponse<PageResult<AiWorkflow>>>({
      url: `${API_PATH}/workflows`,
      method: "get",
      params,
    });
  },
  createWorkflow(body: AiWorkflow) {
    return request<ApiResponse<AiWorkflow>>({
      url: `${API_PATH}/workflows`,
      method: "post",
      data: body,
    });
  },
  updateWorkflow(id: number, body: AiWorkflow) {
    return request<ApiResponse<AiWorkflow>>({
      url: `${API_PATH}/workflows/${id}`,
      method: "put",
      data: body,
    });
  },
  deleteWorkflow(ids: number[]) {
    return request<ApiResponse>({ url: `${API_PATH}/workflows`, method: "delete", data: ids });
  },
  listWorkflowRuns(params: Record<string, any> = {}) {
    return request<ApiResponse<PageResult<AiWorkflowRun>>>({
      url: `${API_PATH}/workflow-runs`,
      method: "get",
      params,
    });
  },
  resumeWorkflow(
    id: number,
    body: { run_id: string; session_id: string; step_id: string; confirmed?: boolean }
  ) {
    return request<ApiResponse<Record<string, any>>>({
      url: `${API_PATH}/workflows/${id}/resume`,
      method: "post",
      data: body,
      timeout: 180000,
    });
  },
  runWorkflow(id: number, body: { message: string; session_id?: string }) {
    return request<ApiResponse<{ content: string; session_id: string; steps?: any[] }>>({
      url: `${API_PATH}/workflows/${id}/run`,
      method: "post",
      data: body,
      timeout: 180000,
    });
  },
  listTeams(params: Record<string, any> = {}) {
    return request<ApiResponse<PageResult<AiTeam>>>({
      url: `${API_PATH}/teams`,
      method: "get",
      params,
    });
  },
  createTeam(body: AiTeam) {
    return request<ApiResponse<AiTeam>>({ url: `${API_PATH}/teams`, method: "post", data: body });
  },
  updateTeam(id: number, body: AiTeam) {
    return request<ApiResponse<AiTeam>>({
      url: `${API_PATH}/teams/${id}`,
      method: "put",
      data: body,
    });
  },
  deleteTeam(ids: number[]) {
    return request<ApiResponse>({ url: `${API_PATH}/teams`, method: "delete", data: ids });
  },
  runTeam(id: number, body: { message: string; session_id?: string }) {
    return request<ApiResponse<{ content: string; session_id: string; metrics?: any }>>({
      url: `${API_PATH}/teams/${id}/run`,
      method: "post",
      data: body,
      timeout: 180000,
    });
  },
  listSkills(params: Record<string, any> = {}) {
    return request<ApiResponse<PageResult<AiSkill>>>({
      url: `${API_PATH}/skills`,
      method: "get",
      params,
    });
  },
  createSkill(body: AiSkill) {
    return request<ApiResponse<AiSkill>>({ url: `${API_PATH}/skills`, method: "post", data: body });
  },
  updateSkill(id: number, body: AiSkill) {
    return request<ApiResponse<AiSkill>>({
      url: `${API_PATH}/skills/${id}`,
      method: "put",
      data: body,
    });
  },
  deleteSkill(ids: number[]) {
    return request<ApiResponse>({ url: `${API_PATH}/skills`, method: "delete", data: ids });
  },
  listMcpServers(params: Record<string, any> = {}) {
    return request<ApiResponse<PageResult<AiMcpServer>>>({
      url: `${API_PATH}/mcp`,
      method: "get",
      params,
    });
  },
  createMcpServer(body: AiMcpServer) {
    return request<ApiResponse<AiMcpServer>>({
      url: `${API_PATH}/mcp`,
      method: "post",
      data: body,
    });
  },
  updateMcpServer(id: number, body: AiMcpServer) {
    return request<ApiResponse<AiMcpServer>>({
      url: `${API_PATH}/mcp/${id}`,
      method: "put",
      data: body,
    });
  },
  deleteMcpServer(ids: number[]) {
    return request<ApiResponse>({ url: `${API_PATH}/mcp`, method: "delete", data: ids });
  },
  getMcpStats(days = 7) {
    return request<ApiResponse<AiMcpStats>>({
      url: `${API_PATH}/mcp/stats`,
      method: "get",
      params: { days },
    });
  },
  testMcpServer(id: number) {
    return request<ApiResponse<{ connected: boolean; tool_count: number; tools: string[] }>>({
      url: `${API_PATH}/mcp/${id}/test`,
      method: "post",
      timeout: 120000,
    });
  },

  listDepartments() {
    return request<ApiResponse<Array<{ value: number; label: string }>>>({
      url: `${API_PATH}/departments`,
      method: "get",
    });
  },

  listTools() {
    return request<ApiResponse<AiToolOption[]>>({ url: `${API_PATH}/tools`, method: "get" });
  },
};

export default ManagementAPI;

export interface AiMcpStatsItem {
  path: string;
  server_code: string;
  server_name: string;
  tool: string;
  calls: number;
  success: number;
  errors: number;
  avg_ms: number;
  last_time?: string | null;
}

export interface AiMcpStats {
  days: number;
  total: number;
  items: AiMcpStatsItem[];
  daily: Array<{ date: string; calls: number; errors: number }>;
}
