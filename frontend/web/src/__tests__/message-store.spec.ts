import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import MessageAPI from "@/api/module_system/message";
import { useMessageStore } from "@/store/modules/message.store";
import { createSSEClient } from "@utils/sse";

vi.mock("@/api/module_system/message", () => ({
  default: { unreadCount: vi.fn(), markRead: vi.fn() },
}));
vi.mock("@utils/sse", () => ({
  createSSEClient: vi.fn(() => ({ disconnect: vi.fn() })),
  resolveHttpUrl: (path: string) => path,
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

  it("starts one SSE stream and updates unread count only for valid message updates", () => {
    store.startStream();
    store.startStream();
    expect(createSSEClient).toHaveBeenCalledTimes(1);

    const options = vi.mocked(createSSEClient).mock.calls[0]![0] as unknown as {
      url: string;
      onEvent: (event: string, data: string) => void;
    };
    expect(options.url).toBe("/api/v1/system/message/stream");

    options.onEvent("message_update", JSON.stringify({ unread: 6 }));
    expect(store.unread).toBe(6);
    expect(store.streamVersion).toBe(1);

    options.onEvent("message_update", "not-json");
    options.onEvent("other", JSON.stringify({ unread: 99 }));
    expect(store.unread).toBe(6);
    expect(store.streamVersion).toBe(1);

    const client = vi.mocked(createSSEClient).mock.results[0]!.value as unknown as {
      disconnect: ReturnType<typeof vi.fn>;
    };
    store.stopStream();
    expect(client.disconnect).toHaveBeenCalledTimes(1);

    store.startStream();
    expect(createSSEClient).toHaveBeenCalledTimes(2);
  });

  it("refreshes unread count, marks messages as read, and stays silent on network errors", async () => {
    vi.mocked(MessageAPI.unreadCount).mockResolvedValue(ok({ unread: 4 }));
    await store.refreshUnread();
    expect(store.unread).toBe(4);

    vi.mocked(MessageAPI.unreadCount).mockRejectedValue(new Error("offline"));
    await expect(store.refreshUnread()).resolves.toBeUndefined();
    expect(store.unread).toBe(4);

    vi.mocked(MessageAPI.markRead).mockResolvedValue(ok({ unread: 1 }));
    await expect(store.markRead([11, 12])).resolves.toBe(1);
    expect(MessageAPI.markRead).toHaveBeenCalledWith([11, 12]);
    expect(store.unread).toBe(1);

    await store.markRead();
    expect(MessageAPI.markRead).toHaveBeenLastCalledWith(undefined);
  });

  it("resets unread state and closes the stream", () => {
    store.startStream();
    store.setUnread(8);
    store.streamVersion = 3;
    store.reset();

    expect(store.unread).toBe(0);
    expect(store.streamVersion).toBe(0);

    store.startStream();
    expect(createSSEClient).toHaveBeenCalledTimes(2);
  });
});
