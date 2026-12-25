<template>
  <ElCollapse
    class="gencode-help-collapse fa-collapse-dense overflow-hidden border border-(--el-border-color-lighter) rounded mb-4"
    accordion
  >
    <ElCollapseItem name="rules">
      <template #title>
        <span class="inline-flex gap-1.5 items-center">
          <ElIcon class="shrink-0"><FaSvgIcon icon="ri:information-line" /></ElIcon>
          菜单、页面路由与接口路径对照（写入本地时）
        </span>
      </template>
      <FaTable
        :data="rows"
        :columns="helpColumns"
        border
        size="small"
        class="gencode-rules-table"
      />
      <p
        class="gencode-help-footnote mt-2.5 text-xs leading-relaxed text-(--el-text-color-secondary)"
      >
        包名、模块名、功能名决定生成目录、页面路由、接口路径与权限，可与
        <code>module_example</code>
        中
        <code>demo</code>
        和
        <code>gen_demo</code>
        对照）。权限为
        <code>包名:模块名:操作</code>
        ，第三段是操作类型（如
        <code>query</code>
        、
        <code>create</code>
        ）。动态路由将
        <code>module_xxx</code>
        映射为接口前缀
        <code>/xxx</code>
        ，故页面 URL（<code>/包名/模块名</code>）与接口路径（<code>/短包名/模块名</code>）可以不同。“业务名”仅作可选备注保存，不参与路径、菜单或权限生成。选择上级菜单时，包名按上级目录路由首段自动推断（<code>module_xxx</code>），手填包名不生效。仅「下载 ZIP」不会创建菜单，可执行包内 <code>menu.sql</code> 初始化菜单。
      </p>
    </ElCollapseItem>
  </ElCollapse>
</template>

<script setup lang="ts">
import type { ColumnOption } from "@/types/component";

defineOptions({ name: "GencodeHelpPanel" });

const helpColumns: ColumnOption[] = [
  { prop: "parent", label: "上级目录", minWidth: 88 },
  { prop: "sidebar", label: "侧栏结构（目录→菜单→按钮）", minWidth: 200 },
  { prop: "page", label: "浏览器地址（页面路由）", minWidth: 160 },
  { prop: "api", label: "前端请求的 HTTP 路径", minWidth: 160 },
];

const rows = [
  {
    parent: "已选",
    sidebar: "上级目录 → 模块目录（模块名） → 功能菜单 → 按钮",
    page: "/包名/模块名",
    api: "/短包名/模块名",
  },
  {
    parent: "未选",
    sidebar: "模块目录（模块名） → 功能菜单 → 按钮",
    page: "/包名/模块名",
    api: "/短包名/模块名",
  },
];
</script>

<style scoped lang="scss">
.gencode-help-footnote code {
  padding: 0 4px;
  font-size: 12px;
  background: var(--el-fill-color);
  border-radius: 3px;
}
</style>
