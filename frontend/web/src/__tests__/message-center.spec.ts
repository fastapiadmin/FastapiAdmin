import { describe, expect, it } from "vitest";
import { MESSAGE_TYPE_ORDER, messageTypeIcon, messageTypeLabelKey } from "@/utils/message-center";

describe("消息中心类型映射", () => {
  it("覆盖全部已知消息类型", () => {
    for (const type of MESSAGE_TYPE_ORDER) {
      expect(messageTypeIcon(type)).toMatch(/^ri:/);
      expect(messageTypeLabelKey(type)).toBe(`messageCenter.types.${type}`);
    }
  });

  it("未知类型回退为系统消息，避免直接展示 i18n key", () => {
    expect(messageTypeIcon("unknown_type")).toBe("ri:mail-line");
    expect(messageTypeLabelKey("unknown_type")).toBe("messageCenter.types.system");
  });
});
