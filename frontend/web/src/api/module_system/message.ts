import { request } from "@utils";

const API_PATH = "/system/message";

export type MessageType = "workflow_approval" | "workflow_result" | "system";

export interface MessageTable extends BaseType {
  title: string;
  content?: string | null;
  message_type: MessageType;
  biz_type?: string | null;
  biz_id?: string | null;
  link?: string | null;
  is_read: boolean;
  read_time?: string | null;
  user_id?: number;
}

export interface MessagePageQuery extends PageQuery {
  is_read?: boolean;
  message_type?: MessageType;
}

export interface MessageUnread {
  unread: number;
}

const MessageAPI = {
  list(query: MessagePageQuery) {
    return request<ApiResponse<PageResult<MessageTable>>>({
      url: `${API_PATH}/list`,
      method: "get",
      params: query,
    });
  },

  unreadCount() {
    return request<ApiResponse<MessageUnread>>({
      url: `${API_PATH}/unread-count`,
      method: "get",
    });
  },

  markRead(messageIds?: number[]) {
    return request<ApiResponse<MessageUnread>>({
      url: `${API_PATH}/read`,
      method: "post",
      data: messageIds === undefined ? {} : { message_ids: messageIds },
    });
  },
};

export default MessageAPI;
