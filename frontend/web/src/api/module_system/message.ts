import { request } from "@utils";

const API_PATH = "/system/message";

export type MessageType =
  | "workflow_approval"
  | "workflow_result"
  | "system"
  | "notice"
  | "announcement";

export type MessageSource = "message" | "notice";

/** 统一消息中心条目：站内消息 + 已发布的公告/通知。 */
export interface MessageFeedItem {
  key: string;
  source: MessageSource;
  id: number;
  title: string;
  content?: string | null;
  message_type: MessageType;
  is_read: boolean;
  read_time?: string | null;
  link?: string | null;
  created_time?: string | null;
}

export interface MessageFeedQuery extends PageQuery {
  is_read?: boolean;
  message_type?: MessageType;
}

export interface MessageFeedRead {
  message_ids?: number[];
  notice_ids?: number[];
}

export interface MessageUnread {
  unread: number;
}

export interface MessageFeedTypeCount {
  message_type: MessageType | string;
  total: number;
  unread: number;
}

const MessageAPI = {
  feedList(query: MessageFeedQuery) {
    return request<ApiResponse<PageResult<MessageFeedItem>>>({
      url: `${API_PATH}/feed/list`,
      method: "get",
      params: query,
    });
  },

  feedUnreadCount() {
    return request<ApiResponse<MessageUnread>>({
      url: `${API_PATH}/feed/unread-count`,
      method: "get",
    });
  },

  feedTypeCounts() {
    return request<ApiResponse<MessageFeedTypeCount[]>>({
      url: `${API_PATH}/feed/type-counts`,
      method: "get",
    });
  },

  /** 按来源传 ID；都不传表示把统一消息中心的全部未读标为已读。 */
  feedMarkRead(payload: MessageFeedRead = {}) {
    return request<ApiResponse<MessageUnread>>({
      url: `${API_PATH}/feed/read`,
      method: "post",
      data: payload,
    });
  },
};

export default MessageAPI;
