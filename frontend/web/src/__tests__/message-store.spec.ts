import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import MessageAPI from "@/api/module_system/message";
import { useMessageStore } from "@/store/modules/message.store";
import {
  isMessageSoundEnabled,
  playMessageSound,
  setMessageSoundEnabled,
} from "@utils/message-sound";
import { createSSEClient } from "@utils/sse";

vi.mock("@/api/module_system/message", () => ({
  default: { feedUnreadCount: vi.fn(), feedMarkRead: vi.fn() },
}));
vi.mock("@utils/sse", () => ({
  createSSEClient: vi.fn(() => ({ disconnect: vi.fn() })),
  resolveHttpUrl: (path: string) => path,
}));
vi.mock("@utils/message-sound", () => ({
  isMessageSoundEnabled: vi.fn(() => true),
  playMessageSound: vi.fn(),
  setMessageSoundEnabled: vi.fn(),
}));

function ok<T>(data: T) {
  return { data: { data, success: true } } as never;
}

describe("message store", () => {
  let store: ReturnType<typeof useMessageStore>;

  beforeEach(() => {
    setActivePinia(createPinia());
    vi.clearAllMocks();
    store = useMessageStore();
  });

  afterEach(() => {
    store.stopStream();
  });

  it("starts one SSE stream and refreshes unified unread count on valid message updates", async () => {
    vi.mocked(MessageAPI.feedUnreadCount).mockResolvedValue(ok({ unread: 6 }));
    store.startStream();
    store.startStream();
    expect(createSSEClient).toHaveBeenCalledTimes(1);

    const options = vi.mocked(createSSEClient).mock.calls[0]![0] as unknown as {
      url: string;
      onEvent: (event: string, data: string) => void;
    };
    expect(options.url).toBe("/api/v1/system/message/stream");

    options.onEvent("message_update", JSON.stringify({ unread: 1 }));
    await vi.waitFor(() => expect(MessageAPI.feedUnreadCount).toHaveBeenCalledTimes(1));
    expect(store.unread).toBe(6);
    expect(store.streamVersion).toBe(1);
    expect(playMessageSound).not.toHaveBeenCalled();

    options.onEvent("message_update", "not-json");
    options.onEvent("other", JSON.stringify({ unread: 99 }));
    expect(store.unread).toBe(6);
    expect(store.streamVersion).toBe(1);
    expect(MessageAPI.feedUnreadCount).toHaveBeenCalledTimes(1);

    const client = vi.mocked(createSSEClient).mock.results[0]!.value as unknown as {
      disconnect: ReturnType<typeof vi.fn>;
    };
    store.stopStream();
    expect(client.disconnect).toHaveBeenCalledTimes(1);

    store.startStream();
    expect(createSSEClient).toHaveBeenCalledTimes(2);
  });

  it("refreshes unread count, marks messages as read, and stays silent on network errors", async () => {
    vi.mocked(MessageAPI.feedUnreadCount).mockResolvedValue(ok({ unread: 4 }));
    await store.refreshUnread();
    expect(store.unread).toBe(4);

    vi.mocked(MessageAPI.feedUnreadCount).mockRejectedValue(new Error("offline"));
    await expect(store.refreshUnread()).resolves.toBeUndefined();
    expect(store.unread).toBe(4);

    vi.mocked(MessageAPI.feedMarkRead).mockResolvedValue(ok({ unread: 1 }));
    await expect(store.markRead({ message_ids: [11, 12] })).resolves.toBe(1);
    expect(MessageAPI.feedMarkRead).toHaveBeenCalledWith({ message_ids: [11, 12] });
    expect(store.unread).toBe(1);

    await store.markRead();
    expect(MessageAPI.feedMarkRead).toHaveBeenLastCalledWith({});
    await store.markRead({ notice_ids: [8] });
    expect(MessageAPI.feedMarkRead).toHaveBeenLastCalledWith({ notice_ids: [8] });
  });

  it("plays a sound only for newly created messages and respects the persisted mute switch", () => {
    vi.mocked(MessageAPI.feedUnreadCount).mockResolvedValue(ok({ unread: 5 }));
    store.startStream();
    const options = vi.mocked(createSSEClient).mock.calls[0]![0] as unknown as {
      onEvent: (event: string, data: string) => void;
    };

    expect(store.soundEnabled).toBe(true);
    expect(isMessageSoundEnabled).toHaveBeenCalled();

    options.onEvent("message_update", JSON.stringify({ unread: 2, created: true }));
    expect(playMessageSound).toHaveBeenCalledTimes(1);

    // 仅未读数变化（标记已读、首次同步）不能误报为新消息。
    options.onEvent("message_update", JSON.stringify({ unread: 2 }));
    options.onEvent("message_update", JSON.stringify({ unread: 2, created: "true" }));
    expect(playMessageSound).toHaveBeenCalledTimes(1);

    store.setSoundEnabled(false);
    expect(store.soundEnabled).toBe(false);
    expect(setMessageSoundEnabled).toHaveBeenLastCalledWith(false);

    options.onEvent("message_update", JSON.stringify({ unread: 3, created: true }));
    expect(playMessageSound).toHaveBeenCalledTimes(1);

    expect(store.toggleSoundEnabled()).toBe(true);
    expect(store.soundEnabled).toBe(true);
    expect(setMessageSoundEnabled).toHaveBeenLastCalledWith(true);
  });

  it("resets unread state and closes the stream", () => {
    store.startStream();
    store.setUnread(8);
    store.streamVersion = 3;
    store.setSoundEnabled(false);
    store.reset();

    expect(store.unread).toBe(0);
    expect(store.streamVersion).toBe(0);
    expect(store.soundEnabled).toBe(false);

    store.startStream();
    expect(createSSEClient).toHaveBeenCalledTimes(2);
  });
});
