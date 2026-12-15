import { request } from "@utils";

const API_PATH = "/task/orchestration";

export type OrchestrationNodeKind = "start" | "handler" | "condition" | "approval" | "end";
export type ConditionOperator = "eq" | "ne" | "gt" | "gte" | "lt" | "lte" | "contains";

export interface HandlerParam {
  name: string;
  label: string;
  type: "string" | "int" | "float" | "bool" | "json";
  required: boolean;
  default: unknown;
  description: string;
  minimum?: number | null;
  maximum?: number | null;
}

export interface HandlerSpec {
  key: string;
  label: string;
  description: string;
  params: HandlerParam[];
}

export interface HandlerList {
  code_exec_enabled: boolean;
  items: HandlerSpec[];
}

export interface ConditionConfig {
  field: string;
  operator: ConditionOperator;
  value: unknown;
}

export interface OrchestrationNodeData {
  kind: OrchestrationNodeKind;
  label: string;
  handler?: string;
  params: Record<string, unknown>;
  condition?: ConditionConfig | null;
  description?: string | null;
  handlerLabel?: string;
  icon?: string;
  status?: "pending" | "running" | "success" | "failed" | "skipped";
  output?: unknown;
  error?: string | null;
  durationMs?: number;
}

export interface GraphNode {
  id: string;
  type: OrchestrationNodeKind;
  position: { x: number; y: number };
  data: OrchestrationNodeData;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  sourceHandle?: string | null;
  label?: string | null;
}

export interface OrchestrationGraph {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface OrchestrationItem {
  id: number;
  name: string;
  description?: string | null;
  status: number;
  node_count: number;
  edge_count: number;
  last_run_at?: string | null;
  last_run_status?: string | null;
  rev: number;
  created_time?: string | null;
  updated_time?: string | null;
}

export interface OrchestrationDetail extends OrchestrationItem {
  graph: OrchestrationGraph;
}

export interface OrchestrationPayload {
  name: string;
  description?: string | null;
  graph: OrchestrationGraph;
  status?: number;
}

export interface RunNodeResult {
  id: string;
  label: string;
  type: OrchestrationNodeKind;
  status: "success" | "failed" | "skipped";
  output: unknown;
  error?: string | null;
  duration_ms: number;
}

export interface DBOSWorkflowStep {
  function_id?: number | null;
  function_name?: string | null;
  output?: unknown;
  error?: string | null;
  child_workflow_id?: string | null;
  started_at_epoch_ms?: number | null;
  completed_at_epoch_ms?: number | null;
}

export interface DBOSWorkflowStatus {
  workflow_id: string;
  status: string;
  name?: string | null;
  queue_name?: string | null;
  app_version?: string | null;
  created_at_epoch_ms?: number | null;
  updated_at_epoch_ms?: number | null;
  completed_at_epoch_ms?: number | null;
  error?: string | null;
  steps: DBOSWorkflowStep[];
}

export interface ApprovalRequest {
  node_id: string;
  label?: string | null;
  description?: string | null;
  timeout_seconds?: number | null;
}

export interface PendingApproval {
  run_id: number;
  orchestration_id: number;
  orchestration_name: string;
  dbos_workflow_id: string;
  started_at?: string | null;
  node_id: string;
  label?: string | null;
  description?: string | null;
  timeout_seconds?: number | null;
}

export interface ApprovalRecord {
  id: number;
  orchestration_id?: number | null;
  orchestration_name?: string | null;
  run_id?: number | null;
  dbos_workflow_id: string;
  node_id: string;
  node_label?: string | null;
  approved: boolean;
  comment?: string | null;
  operator_id?: number | null;
  operator_name?: string | null;
  decided_at?: string | null;
}

export interface StartRunResult {
  run_id: number;
  orchestration_id: number;
  dbos_workflow_id: string;
  status: string;
}

export interface RunStatus {
  run_id: number;
  orchestration_id: number;
  status: "running" | "success" | "failed" | "cancelled";
  duration_ms?: number | null;
  dbos_workflow_id?: string | null;
  nodes: RunNodeResult[];
  logs: string[];
  error?: string | null;
  started_at?: string | null;
  ended_at?: string | null;
  pending_approval?: ApprovalRequest | null;
}

export interface RunRecord {
  id: number;
  orchestration_id: number;
  orchestration_name: string;
  status: string;
  node_results: RunNodeResult[];
  logs: string[];
  error?: string | null;
  duration_ms?: number | null;
  dbos_workflow_id?: string | null;
  started_at?: string | null;
  ended_at?: string | null;
}

export interface RunResult {
  run_id: number;
  dbos_workflow_id?: string | null;
  orchestration_id: number;
  status: "success" | "failed" | "cancelled";
  duration_ms: number;
  nodes: RunNodeResult[];
  logs: string[];
  error?: string | null;
  started_at?: string | null;
  ended_at?: string | null;
}

const OrchestrationAPI = {
  page(params: Record<string, unknown>) {
    return request<ApiResponse<PageResult<OrchestrationItem>>>({
      url: `${API_PATH}/page`,
      method: "get",
      params,
    });
  },
  detail(id: number) {
    return request<ApiResponse<OrchestrationDetail>>({
      url: `${API_PATH}/detail/${id}`,
      method: "get",
    });
  },
  handlers() {
    return request<ApiResponse<HandlerList>>({ url: `${API_PATH}/handlers`, method: "get" });
  },
  create(data: OrchestrationPayload) {
    return request<ApiResponse<OrchestrationDetail>>({
      url: `${API_PATH}/create`,
      method: "post",
      data,
    });
  },
  update(id: number, data: OrchestrationPayload & { rev?: number }) {
    return request<ApiResponse<OrchestrationDetail>>({
      url: `${API_PATH}/update/${id}`,
      method: "put",
      data,
    });
  },
  remove(ids: number[]) {
    return request<ApiResponse>({ url: `${API_PATH}/delete`, method: "delete", data: ids });
  },
  run(id: number) {
    return request<ApiResponse<RunResult>>({
      url: `${API_PATH}/run/${id}`,
      method: "post",
      timeout: 120000,
    });
  },
  startRun(id: number) {
    return request<ApiResponse<StartRunResult>>({
      url: `${API_PATH}/start/${id}`,
      method: "post",
    });
  },
  pendingApprovals() {
    return request<ApiResponse<PendingApproval[]>>({
      url: `${API_PATH}/approvals/pending`,
      method: "get",
    });
  },
  approvalHistory(params: Record<string, unknown>) {
    return request<ApiResponse<PageResult<ApprovalRecord>>>({
      url: `${API_PATH}/approvals/history`,
      method: "get",
      params,
    });
  },
  runStatus(runId: number) {
    return request<ApiResponse<RunStatus>>({
      url: `${API_PATH}/run/${runId}`,
      method: "get",
    });
  },
  cancelRun(runId: number) {
    return request<ApiResponse<null>>({
      url: `${API_PATH}/run/${runId}/cancel`,
      method: "post",
    });
  },
  approve(workflowId: string, data: { node_id: string; approved: boolean; comment?: string | null }) {
    return request<ApiResponse<null>>({
      url: `${API_PATH}/workflow/${encodeURIComponent(workflowId)}/approve`,
      method: "post",
      data,
    });
  },
  runs(id: number, params: Record<string, unknown>) {
    return request<ApiResponse<PageResult<RunRecord>>>({
      url: `${API_PATH}/runs/${id}`,
      method: "get",
      params,
    });
  },
  workflowStatus(workflowId: string) {
    return request<ApiResponse<DBOSWorkflowStatus>>({
      url: `${API_PATH}/workflow/${encodeURIComponent(workflowId)}`,
      method: "get",
    });
  },
  cancelWorkflow(workflowId: string) {
    return request<ApiResponse<null>>({
      url: `${API_PATH}/workflow/${encodeURIComponent(workflowId)}/cancel`,
      method: "post",
    });
  },
};

export default OrchestrationAPI;
