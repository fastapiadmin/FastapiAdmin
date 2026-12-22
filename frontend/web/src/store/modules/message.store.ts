import { defineStore } from "pinia";
import { ref } from "vue";
import MessageAPI, { type MessageFeedRead } from "@/api/module_system/message";
import {
  isMessageSoundEnabled,
  playMessageSound,
  setMessageSoundEnabled,
} from "@utils/message-sound";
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
  /** 提示音只针对“收到新消息”，打开弹窗、标记已读等未读变化不会发声。 */
  const soundEnabled = ref(isMessageSoundEnabled());

  function setUnread(value: number): void {
    unread.value = Math.max(0, value);
  }

  function setSoundEnabled(value: boolean): void {
    soundEnabled.value = value;
    setMessageSoundEnabled(value);
  }

  function toggleSoundEnabled(): boolean {
    setSoundEnabled(!soundEnabled.value);
    return soundEnabled.value;
  }

  async function refreshUnread(): Promise<void> {
    try {
      const response = await MessageAPI.feedUnreadCount();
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
        let payload: { created?: unknown };
        try {
          payload = JSON.parse(data) as { created?: unknown };
        } catch {
          return;
        }
        // 推送的 unread 只代表站内消息，统一未读数还包含公告/通知，因此重新查询。
        streamVersion.value += 1;
        void refreshUnread();
        if (payload.created === true && soundEnabled.value) playMessageSound();
      },
    });
  }

  function stopStream(): void {
    streamClient?.disconnect();
    streamClient = null;
  }

  async function markRead(payload: MessageFeedRead = {}): Promise<number> {
    const response = await MessageAPI.feedMarkRead(payload);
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
    soundEnabled,
    setUnread,
    setSoundEnabled,
    toggleSoundEnabled,
    refreshUnread,
    startStream,
    stopStream,
    markRead,
    reset,
  };
});
