import { defineStore } from "pinia";
import { ref } from "vue";
import MessageAPI from "@/api/module_system/message";
import { createSSEClient, resolveHttpUrl, type SSEClient } from "@utils/sse";

let streamClient: SSEClient | null = null;

/**
 * 站内消息：顶栏未读角标 + 当前用户 SSE 实时通道。
 *
 * 未读数由后端持久化，不使用 localStorage；SSE 只负责提醒，列表数据始终重新查询。
 */
export const useMessageStore = defineStore("messageStore", () => {
  const unread = ref(0);
  /** 服务端推送一次未读数变化就递增，页面可据此刷新当前列表。 */
  const streamVersion = ref(0);

  function setUnread(value: number): void {
    unread.value = Math.max(0, value);
  }

  async function refreshUnread(): Promise<void> {
    try {
      const response = await MessageAPI.unreadCount();
      const value = response.data?.data?.unread;
      if (typeof value === "number") setUnread(value);
    } catch {
      // 顶栏信息会随后端 SSE 重连和下一次操作再同步，不打断页面。
    }
  }

  function startStream(): void {
    if (streamClient) return;
    streamClient = createSSEClient({
      url: resolveHttpUrl("/api/v1/system/message/stream"),
      onEvent: (event, data) => {
        if (event !== "message_update") return;
        try {
          const payload = JSON.parse(data) as { unread?: unknown };
          if (typeof payload.unread === "number") {
            setUnread(payload.unread);
            streamVersion.value += 1;
          }
        } catch {
          // 忽略无法解析的推送帧，等待下一次数据库刷新。
        }
      },
    });
  }

  function stopStream(): void {
    streamClient?.disconnect();
    streamClient = null;
  }

  async function markRead(messageIds?: number[]): Promise<number> {
    const response = await MessageAPI.markRead(messageIds);
    const value = response.data?.data?.unread;
    if (typeof value === "number") setUnread(value);
    return unread.value;
  }

  function reset(): void {
    stopStream();
    unread.value = 0;
    streamVersion.value = 0;
  }

  return {
    unread,
    streamVersion,
    setUnread,
    refreshUnread,
    startStream,
    stopStream,
    markRead,
    reset,
  };
});
