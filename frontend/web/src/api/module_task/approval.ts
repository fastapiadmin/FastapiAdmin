import { request } from "@utils";

const API_PATH = "/task/approval";

export type ApprovalStatus =
  | "pending"
  | "executing"
  | "approved"
  | "rejected"
  | "cancelled"
  | "invalid"
  | "execution_failed";

export interface ApprovalTemplate {
  code: string;
  title: string;
  description: string;
}

export interface ApprovalStep {
  id: number;
  request_id: number;
  step_no: number;
  title: string;
  candidate_ids: number[];
  status: string;
  handler_id?: number | null;
  handler_name?: string | null;
  comment?: string | null;
  handled_time?: string | null;
}

export interface ApprovalEvent {
  id: number;
  event: string;
  operator_name?: string | null;
  comment?: string | null;
  created_time?: string | null;
}

export interface ApprovalRecord {
  id: number;
  template_code: string;
  title: string;
  applicant_id: number;
  applicant_name: string;
  dept_id?: number | null;
  payload: Record<string, unknown>;
  summary: string;
  status: ApprovalStatus;
  current_step: number;
  total_steps: number;
  result?: Record<string, unknown> | null;
  finished_time?: string | null;
  created_time?: string | null;
  updated_time?: string | null;
  steps: ApprovalStep[];
  events: ApprovalEvent[];
}

export interface ApprovalTemplateCreate {
  template_code: string;
  payload: Record<string, unknown>;
}

export interface ApprovalCount {
  pending: number;
}

export interface ApprovalOption {
  id: number;
  name: string;
  code?: string | null;
}

export interface ApprovalOptions {
  roles: ApprovalOption[];
  users: ApprovalOption[];
  orchestrations: ApprovalOption[];
  nodes: ApprovalOption[];
}

const ApprovalAPI = {
  templates() {
    return request<ApiResponse<ApprovalTemplate[]>>({
      url: `${API_PATH}/templates`,
      method: "get",
    });
  },
  my(params: PageQuery) {
    return request<ApiResponse<PageResult<ApprovalRecord>>>({
      url: `${API_PATH}/my`,
      method: "get",
      params,
    });
  },
  pending(params: PageQuery) {
    return request<ApiResponse<PageResult<ApprovalRecord>>>({
      url: `${API_PATH}/pending`,
      method: "get",
      params,
    });
  },
  handled(params: PageQuery) {
    return request<ApiResponse<PageResult<ApprovalRecord>>>({
      url: `${API_PATH}/handled`,
      method: "get",
      params,
    });
  },
  all(params: PageQuery) {
    return request<ApiResponse<PageResult<ApprovalRecord>>>({
      url: `${API_PATH}/all`,
      method: "get",
      params,
    });
  },
  count() {
    return request<ApiResponse<ApprovalCount>>({
      url: `${API_PATH}/count`,
      method: "get",
    });
  },
  options() {
    return request<ApiResponse<ApprovalOptions>>({
      url: `${API_PATH}/options`,
      method: "get",
    });
  },
  detail(id: number) {
    return request<ApiResponse<ApprovalRecord>>({
      url: `${API_PATH}/detail/${id}`,
      method: "get",
    });
  },
  create(body: ApprovalTemplateCreate) {
    return request<ApiResponse<ApprovalRecord>>({
      url: `${API_PATH}/create`,
      method: "post",
      data: body,
    });
  },
  approve(id: number, comment = "") {
    return request<ApiResponse<ApprovalRecord>>({
      url: `${API_PATH}/approve/${id}`,
      method: "post",
      data: { comment },
    });
  },
  reject(id: number, comment: string) {
    return request<ApiResponse<ApprovalRecord>>({
      url: `${API_PATH}/reject/${id}`,
      method: "post",
      data: { comment },
    });
  },
  cancel(id: number) {
    return request<ApiResponse<ApprovalRecord>>({
      url: `${API_PATH}/cancel/${id}`,
      method: "post",
      data: {},
    });
  },
  retry(id: number) {
    return request<ApiResponse<ApprovalRecord>>({
      url: `${API_PATH}/retry/${id}`,
      method: "post",
      data: {},
    });
  },
  download(id: number) {
    return request<Blob>({
      url: `${API_PATH}/download/${id}`,
      method: "get",
      responseType: "blob",
    });
  },
};

export default ApprovalAPI;
