<template>
  <ElRow v-loading="previewLoading" element-loading-text="正在加载预览…">
    <ElCol v-if="!previewLoading && isTreeEmpty" :span="24">
      <FaEmptyState
        icon="ri:file-list-3-line"
        title="暂无预览文件"
        description="若刚保存过仍为空，可将「预览范围」改为「全部」；或返回上一步检查字段与主子表后重新进入。"
        compact
      />
    </ElCol>
    <template v-else>
      <ElCol :span="24" class="mb-2">
        <div class="flex items-center gap-3">
          <span class="text-sm text-(--el-text-color-secondary)">预览范围</span>
          <ElRadioGroup v-model="previewScope" size="small">
            <ElRadioButton value="all">全部</ElRadioButton>
            <ElRadioButton value="frontend">前端</ElRadioButton>
            <ElRadioButton value="backend">后端</ElRadioButton>
          </ElRadioGroup>
          <span class="ml-3 text-sm text-(--el-text-color-secondary)">类型</span>
          <ElCheckboxGroup v-model="previewTypes" size="small">
            <ElCheckboxButton v-for="t in previewTypeOptions" :key="t" :value="t">
              {{ t }}
            </ElCheckboxButton>
          </ElCheckboxGroup>
        </div>
      </ElCol>
      <ElCol :span="6" :xs="24" :md="6">
        <ElScrollbar max-height="72vh">
          <FaTree
            :data="filteredTreeData"
            default-expand-all
            highlight-current
            @node-click="onTreeNodeClick"
          >
            <template #default="{ data }">
              <!-- 优先使用 resolveLocalIconUrl（@utils/icons），无对应 svg 时再走 Iconify -->
              <img
                v-if="previewIconAssetUrl(data.label)"
                :src="previewIconAssetUrl(data.label)"
                class="inline-block h-[1em] w-[1em] shrink-0 align-middle object-contain"
                alt=""
                aria-hidden="true"
              />
              <FaSvgIcon
                v-else
                :icon="resolveIconForFaSvgIcon(getFileTreeNodeIcon(data.label))"
                class="inline shrink-0 text-base"
              />
              <span class="ml-1" :title="data.full_path || data.label">
                {{ data.label }}
              </span>
            </template>
          </FaTree>
        </ElScrollbar>
      </ElCol>
      <ElCol :span="18" :xs="24" :md="18">
        <div class="gen-preview-editor">
          <div class="gen-preview-editor__head">
            <span class="gen-preview-editor__file" :title="activeFileName">
              <FaSvgIcon
                :icon="resolveIconForFaSvgIcon(getFileTreeNodeIcon(activeFileName))"
                class="shrink-0"
              />
              <span class="truncate">{{ activeFileName || "选择文件" }}</span>
            </span>
            <ElButton link type="primary" size="small" @click="emit('copy-code')">
              <ElIcon><FaSvgIcon icon="ri:file-copy-line" /></ElIcon>
              复制代码
            </ElButton>
          </div>

          <Codemirror
            ref="cmRef"
            v-model:value="code"
            :options="cmOptions"
            :readonly="true"
            height="100%"
            width="100%"
          />
        </div>
      </ElCol>
    </template>
  </ElRow>
</template>

<script setup lang="ts">
import "codemirror/mode/javascript/javascript.js";
import "codemirror/mode/python/python.js";
import "codemirror/mode/htmlmixed/htmlmixed.js";
import "codemirror/mode/css/css.js";
import "codemirror/mode/sql/sql.js";
import "codemirror/mode/markdown/markdown.js";
import "codemirror/mode/yaml/yaml.js";
import Codemirror from "codemirror-editor-vue3";
import type { EditorConfiguration } from "codemirror";
import type { CmComponentRef } from "codemirror-editor-vue3";
import { resolveLocalIconUrl, resolveIconForFaSvgIcon } from "@utils";
import { GENCODE_CM_KEY } from "../gencodeInjectionKeys";
import type { TreeNode } from "../types";

defineOptions({ name: "GenPreviewStep" });

const previewScope = defineModel<"all" | "frontend" | "backend">("previewScope", {
  required: true,
});
const previewTypes = defineModel<string[]>("previewTypes", { required: true });

const props = defineProps<{
  previewLoading: boolean;
  previewTypeOptions: string[];
  filteredTreeData: TreeNode[];
  cmOptions: EditorConfiguration;
  activeFileName: string;
}>();

const isTreeEmpty = computed(() => !props.filteredTreeData || props.filteredTreeData.length === 0);

const code = defineModel<string>("code", { required: true });

interface Emits {
  "file-click": [data: TreeNode];
  "copy-code": [];
}

const emit = defineEmits<Emits>();

const cmRef = ref<CmComponentRef>();
const injected = inject(GENCODE_CM_KEY, undefined);

watch(
  cmRef,
  (v) => {
    if (injected) injected.value = v;
  },
  { immediate: true }
);

onUnmounted(() => {
  if (injected) injected.value = undefined;
});

function onTreeNodeClick(data: TreeNode) {
  emit("file-click", data);
}

/** 与 `src/assets/images/svg/*.svg` 基名对齐，供本地文件优先展示 */
function getFileTreeNodeIcon(label: string): string {
  const baseName = label.split(/[/\\]/).pop() ?? label;
  const lower = baseName.toLowerCase();
  if (lower.endsWith(".py")) return "python";
  if (lower.endsWith(".vue")) return "vue";
  if (lower.endsWith(".tsx") || lower.endsWith(".ts")) return "typescript";
  if (
    lower.endsWith(".jsx") ||
    lower.endsWith(".js") ||
    lower.endsWith(".mjs") ||
    lower.endsWith(".cjs")
  )
    return "item-js";
  if (lower.endsWith(".json")) return "file-json";
  if (lower.endsWith(".html") || lower.endsWith(".htm")) return "file-html";
  if (
    lower.endsWith(".css") ||
    lower.endsWith(".scss") ||
    lower.endsWith(".sass") ||
    lower.endsWith(".less")
  )
    return "file-css";
  if (lower.endsWith(".sql")) return "sql";
  if (lower.endsWith(".java")) return "java";
  if (lower.endsWith(".xml")) return "xml";
  if (lower.endsWith(".md")) return "document";
  if (lower.endsWith(".yaml") || lower.endsWith(".yml")) return "file-json";
  // toml：无本地 svg，走 Iconify（离线注册的 ri 图标集，文件+齿轮更贴合配置文件语义）
  if (lower.endsWith(".toml")) return "ri:file-settings-line";
  if (/\.(png|jpe?g|gif|webp|svg|ico)$/i.test(lower)) return "file-image";
  if (/\.(zip|rar|7z)$/i.test(lower)) return "file-zip";
  if (/\.(pdf)$/i.test(lower)) return "file-pdf";
  return "file";
}

/** 若 assets/images/svg 存在对应 svg 则返回 Vite 资源 URL，否则 undefined → 回退 Iconify */
function previewIconAssetUrl(label: string): string | undefined {
  return resolveLocalIconUrl(getFileTreeNodeIcon(label));
}
</script>

<style scoped lang="scss">
.gen-preview-editor {
  display: flex;
  flex-direction: column;
  height: min(72vh, 720px);
  overflow: hidden;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: var(--fa-radius-md, 12px);

  &__head {
    display: flex;
    flex: 0 0 auto;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    padding: 8px 12px;
    background: var(--el-fill-color-light);
    border-bottom: 1px solid var(--el-border-color-lighter);
  }

  &__file {
    display: flex;
    gap: 6px;
    align-items: center;
    min-width: 0;
    font-family: var(--fa-font-mono);
    font-size: 12px;
    color: var(--el-text-color-regular);
  }
}
</style>
