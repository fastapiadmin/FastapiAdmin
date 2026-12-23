import { mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { formatToDateTime } from "@utils";
import MessageItem from "./FaMessageItem.vue";

vi.mock("@stores", () => ({
  useUserStoreHook: () => ({ basicInfo: { name: "测试用户" } }),
}));

const stubs = {
  ElButton: {
    inheritAttrs: false,
    template: '<button type="button" v-bind="$attrs"><slot /></button>',
  },
  ElIcon: { template: "<span><slot /></span>" },
  FaSvgIcon: true,
  FaMarkdownRenderer: {
    props: ["content"],
    template: "<div>{{ content }}</div>",
  },
};

describe("FaMessageItem message footer", () => {
  const timestamp = Date.UTC(2026, 11, 22, 12, 34);
  const formattedTime = formatToDateTime(timestamp, "YYYY-MM-DD HH:mm");

  it("用户消息下方是时间，然后复制按钮", () => {
    const wrapper = mount(MessageItem, {
      props: {
        message: { id: "u1", type: "user", content: "你好", timestamp },
      },
      global: { stubs },
    });

    expect(wrapper.find(".message-header .copy-button").exists()).toBe(false);
    const footer = wrapper.get(".message-footer");
    const children = Array.from(footer.element.children);
    expect(children[0]?.className).toContain("message-time");
    expect(children[1]?.className).toContain("copy-button");
    expect(footer.get(".message-time").text()).toBe(formattedTime);
    expect(footer.findAll("button")).toHaveLength(1);
    expect(footer.get(".copy-button").attributes("aria-label")).toBe("复制消息");
  });

  it("AI 回答下方按复制、反馈、时间的顺序排列", async () => {
    const wrapper = mount(MessageItem, {
      props: {
        message: {
          id: "a1",
          type: "assistant",
          content: "回答正文",
          timestamp,
          serverId: "srv-1",
          loading: false,
        },
      },
      global: { stubs },
    });

    expect(wrapper.find(".message-body .message-feedback").exists()).toBe(false);
    const footer = wrapper.get(".message-footer");
    expect(footer.findAll("button").map((button) => button.attributes("aria-label"))).toEqual([
      "复制消息",
      "回答有帮助",
      "回答没帮助",
    ]);
    expect(footer.element.lastElementChild?.className).toContain("message-time");
    expect(footer.get(".message-time").text()).toBe(formattedTime);

    await footer.get('button[aria-label="回答有帮助"]').trigger("click");
    expect(wrapper.emitted("feedback")?.[0]).toEqual(["up"]);
  });

  it("反馈按钮不受 Element Plus 相邻按钮的默认外边距影响，与复制按钮等距", () => {
    const sfc = readFileSync(
      resolve(process.cwd(), "src/views/module_ai/chat/components/FaMessageItem.vue"),
      "utf-8"
    );

    expect(sfc).toMatch(/\.feedback-button\s*\{[^}]*margin-left:\s*0;/s);
  });
});
