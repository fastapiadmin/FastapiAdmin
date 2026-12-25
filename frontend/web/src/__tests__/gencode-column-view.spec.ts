import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { describe, expect, it } from "vitest";
import GenColumnsStep from "@/views/module_generator/gencode/components/FaGenColumnsStep.vue";
import {
  GENCODE_COLUMN_VIEW_OPTIONS,
  formConfigEnabled,
  queryConfigEnabled,
} from "@/views/module_generator/gencode/components/gencode-column-view";

describe("代码生成器字段配置视图", () => {
  it("四个页签依次为数据库、后端、前端、开关", () => {
    expect(GENCODE_COLUMN_VIEW_OPTIONS.map((option) => option.label)).toEqual([
      "数据库",
      "后端",
      "前端",
      "开关",
    ]);
  });

  it("未开启新增和编辑时不需要表单配置", () => {
    expect(formConfigEnabled({ is_insert: false, is_edit: false })).toBe(false);
    expect(formConfigEnabled({ is_insert: null, is_edit: null })).toBe(false);
  });

  it("开启新增或编辑任一开关后需要表单配置", () => {
    expect(formConfigEnabled({ is_insert: true, is_edit: false })).toBe(true);
    expect(formConfigEnabled({ is_insert: false, is_edit: true })).toBe(true);
  });

  it("只有开启查询时才启用查询方式", () => {
    expect(queryConfigEnabled({ is_query: false })).toBe(false);
    expect(queryConfigEnabled({ is_query: null })).toBe(false);
    expect(queryConfigEnabled({ is_query: true })).toBe(true);
  });
});

const passThrough = { template: "<div><slot /></div>" };
const segmentedStub = {
  props: ["options"],
  template:
    '<div><span v-for="option in options" :key="option.value">{{ option.label }}</span></div>',
};
const buttonStub = { template: "<button><slot /></button>" };

function mountStep() {
  return mount(GenColumnsStep, {
    props: {
      info: { columns: [] },
      dictOptions: [],
      loading: false,
      bulkSet: () => undefined,
    },
    global: {
      directives: { loading: {} },
      stubs: {
        ElAlert: true,
        ElSegmented: segmentedStub,
        ElInput: true,
        ElSpace: passThrough,
        ElDropdown: passThrough,
        ElButton: buttonStub,
        ElDropdownMenu: passThrough,
        ElDropdownItem: buttonStub,
        FaTable: true,
        FaEmptyState: true,
        ElSelect: true,
        ElOption: true,
        ElCheckbox: true,
        ElTooltip: true,
        ElIcon: true,
      },
    },
  });
}

describe("字段配置页签工具栏", () => {
  it("默认数据库页签不显示批量设置", () => {
    const wrapper = mountStep();
    expect(wrapper.text()).toContain("数据库");
    expect(wrapper.text()).toContain("后端");
    expect(wrapper.text()).toContain("前端");
    expect(wrapper.text()).toContain("开关");
    expect(wrapper.text()).not.toContain("批量设置");
  });

  it("切到开关页签后，批量设置紧跟在页签之后显示", async () => {
    const wrapper = mountStep();
    (wrapper.vm as unknown as { columnView: string }).columnView = "flags";
    await nextTick();
    const text = wrapper.text();
    expect(text).toContain("批量设置：查询列表新增编辑");
  });
});
