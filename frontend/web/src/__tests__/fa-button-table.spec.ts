import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import FaButtonTable from "@/components/forms/fa-button-table/index.vue";

describe("FaButtonTable", () => {
  it("uses distinct semantic tones for add and edit table actions", () => {
    const add = mount(FaButtonTable, {
      props: { type: "add", ariaLabel: "新增" },
      global: { stubs: { FaSvgIcon: true } },
    });
    const edit = mount(FaButtonTable, {
      props: { type: "edit", ariaLabel: "编辑" },
      global: { stubs: { FaSvgIcon: true } },
    });

    expect(add.classes()).toContain("bg-success/12");
    expect(add.classes()).toContain("text-success");
    expect(edit.classes()).toContain("bg-primary/12");
    expect(edit.classes()).not.toContain("bg-success/12");
  });

  it("provides an accessible name and keyboard activation for icon-only actions", async () => {
    const wrapper = mount(FaButtonTable, {
      props: { type: "view", ariaLabel: "详情" },
      global: { stubs: { FaSvgIcon: true } },
    });

    expect(wrapper.attributes("role")).toBe("button");
    expect(wrapper.attributes("aria-label")).toBe("详情");
    expect(wrapper.attributes("tabindex")).toBe("0");

    await wrapper.trigger("keydown", { key: "Enter" });
    expect(wrapper.emitted("click")).toHaveLength(1);
  });
});
