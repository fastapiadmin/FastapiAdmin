import { mount, type VueWrapper } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

const zIndex = vi.hoisted(() => {
  let current = 4000;
  return {
    next: vi.fn(() => ++current),
    reset: () => {
      current = 4000;
      zIndex.next.mockClear();
    },
  };
});

vi.mock("element-plus", async (importOriginal) => {
  const actual = await importOriginal<typeof import("element-plus")>();
  return {
    ...actual,
    useZIndex: () => ({ nextZIndex: zIndex.next }),
  };
});

import FaPuzzleCaptcha from "@/components/forms/fa-puzzle-captcha/index.vue";

const baseProps = {
  bgImage: "data:image/png;base64,AAAA",
  pieceImage: "data:image/png;base64,BBBB",
  text: "拖动完成拼图",
  titleText: "拖动滑块",
  successText: "验证成功",
  closeText: "关闭",
  entryText: "点击完成拼图",
};

describe("FaPuzzleCaptcha 弹层层级", () => {
  let wrapper: VueWrapper | undefined;

  beforeEach(() => {
    zIndex.reset();
    if (!window.ResizeObserver) {
      window.ResizeObserver = class {
        observe() {}
        unobserve() {}
        disconnect() {}
      } as unknown as typeof ResizeObserver;
    }
    wrapper = mount(FaPuzzleCaptcha, {
      props: baseProps,
      attachTo: document.body,
      global: { stubs: { FaSvgIcon: true } },
    });
  });

  afterEach(() => {
    wrapper?.unmount();
    wrapper = undefined;
    document.body.innerHTML = "";
  });

  it("每次打开都向 Element Plus 申请新的 z-index，不会藏在当前弹窗遮罩之下", async () => {
    (wrapper!.vm as unknown as { open: () => void }).open();
    await nextTick();

    let overlay = document.body.querySelector(".fa-puzzle__overlay") as HTMLElement | null;
    expect(overlay).toBeTruthy();
    expect(overlay!.style.zIndex).toBe("4001");

    (wrapper!.vm as unknown as { open: () => void }).open();
    await nextTick();
    overlay = document.body.querySelector(".fa-puzzle__overlay") as HTMLElement | null;

    expect(overlay!.style.zIndex).toBe("4002");
    expect(zIndex.next).toHaveBeenCalledTimes(2);
  });
});
