import { request } from "@utils";

const API_PATH = "/monitor/online";

const OnlineAPI = {
  // 查询在线用户列表
  listOnline(query: OnlineUserPageQuery) {
    return request<ApiResponse<PageResult<OnlineUserTable>>>({
      url: `${API_PATH}/list`,
      method: "get",
      params: query,
    });
  },

  // 强退用户
  deleteOnline(body: string) {
    return request<ApiResponse>({
      url: `${API_PATH}/delete`,
      method: "delete",
      data: body,
    });
  },

  // 在线概览统计
  overview() {
    return request<ApiResponse<OnlineOverview>>({
      url: `${API_PATH}/overview`,
      method: "get",
    });
  },

  // 登录记录（只读，来自登录日志）
  loginRecords(query: OnlineLoginRecordQuery) {
    return request<ApiResponse<PageResult<OnlineLoginRecord>>>({
      url: `${API_PATH}/login-records`,
      method: "get",
      params: query,
    });
  },

  // 获取当前用户自己的在线会话
  listCurrentOnline() {
    return request<ApiResponse<OnlineUserTable[]>>({
      url: `${API_PATH}/current`,
      method: "get",
    });
  },

  // 强退用户
  clearOnline() {
    return request<ApiResponse>({
      url: `${API_PATH}/clear`,
      method: "delete",
    });
  },
};

export default OnlineAPI;

export interface OnlineUserPageQuery extends PageQuery, UserByQueryParams {
  ipaddr?: string;
  name?: string;
  login_location?: string;
}

export interface OnlineOverview {
  online_sessions: number;
  online_users: number;
  today_login_count: number;
  today_unique_users: number;
  today_failed_count: number;
  week_new_users: number;
}

export interface OnlineLoginRecordQuery extends PageQuery {
  username?: string;
}

export interface OnlineLoginRecord {
  id: number;
  username: string;
  status: number;
  login_ip?: string;
  login_location?: string;
  request_os?: string;
  request_browser?: string;
  msg?: string;
  created_time: string;
}

export interface OnlineUserTable {
  session_id: string;
  user_id: number;
  is_superuser?: boolean;
  name: string;
  user_name: string;
  ipaddr?: string;
  login_location?: string;
  os?: string;
  browser?: string;
  login_time?: string;
  login_type?: string;
}
