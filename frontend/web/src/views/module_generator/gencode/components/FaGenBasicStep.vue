<template>
  <ElForm
    ref="formRef"
    class="gen-basic-step fa-form-fit w-full min-w-0"
    :model="info"
    :rules="rules"
    label-width="120px"
  >
    <ElRow :gutter="16">
      <!-- 左侧：基础信息 + 生成配置 -->
      <ElCol :xs="24" :lg="15">
        <ElCard
          shadow="never"
          class="gen-form-card overflow-x-hidden border-(--el-border-color-lighter)"
          body-class="overflow-x-hidden"
        >
          <template #header>
            <div class="flex items-baseline justify-between gap-3">
              <span class="font-medium">基础信息</span>
              <span class="text-[12px] text-(--el-text-color-secondary) whitespace-nowrap">
                切换步骤会先保存当前页
              </span>
            </div>
          </template>

          <section class="gen-form-section">
            <h4 class="gen-form-section__title">表信息</h4>
            <ElRow :gutter="16">
              <ElCol :xs="24" :sm="12">
                <ElFormItem label="表名称" prop="table_name">
                  <ElInput v-model="info.table_name" placeholder="请输入表名称" />
                </ElFormItem>
              </ElCol>
              <ElCol :xs="24" :sm="12">
                <ElFormItem label="表描述" prop="table_comment">
                  <ElInput v-model="info.table_comment" placeholder="请输入表描述" />
                </ElFormItem>
              </ElCol>
              <ElCol :xs="24" :sm="12">
                <ElFormItem label="实体类名称" prop="class_name">
                  <ElInput v-model="info.class_name" placeholder="请输入" />
                </ElFormItem>
              </ElCol>
            </ElRow>
          </section>

          <section class="gen-form-section">
            <h4 class="gen-form-section__title">生成配置</h4>
            <ElRow :gutter="16">
              <ElCol :xs="24" :sm="12">
                <ElFormItem prop="package_name">
                  <template #label>
                    包名
                    <ElTooltip
                      content="分系统包名（plugin 顶层目录），会自动补全 module_ 前缀。未选上级菜单时以手填值为准；选了上级菜单时按上级路由首段推断。示例：module_example"
                      placement="top"
                    >
                      <ElIcon><QuestionFilled /></ElIcon>
                    </ElTooltip>
                  </template>
                  <ElInput
                    v-model="info.package_name"
                    class="w-full"
                    placeholder="例如 module_example"
                    clearable
                  />
                  <div
                    v-if="inferredPackageName"
                    class="w-full mt-1 text-xs leading-relaxed text-(--el-text-color-secondary)"
                  >
                    已选上级目录，包名按上级路由首段自动推断为
                    <code>{{ inferredPackageName }}</code>
                    ，手填包名不生效。
                  </div>
                </ElFormItem>
              </ElCol>
              <ElCol :xs="24" :sm="12">
                <ElFormItem prop="module_name">
                  <template #label>
                    模块名
                    <ElTooltip content="包名下第二层目录。示例：demo / gen_demo" placement="top">
                      <ElIcon><QuestionFilled /></ElIcon>
                    </ElTooltip>
                  </template>
                  <ElInput v-model="info.module_name" placeholder="例如 demo" clearable />
                </ElFormItem>
              </ElCol>
              <ElCol :xs="24" :sm="12">
                <ElFormItem prop="business_name">
                  <template #label>
                    业务名
                    <ElTooltip
                      content="可选，仅作为业务标识备注保存；不参与生成路径、菜单或权限计算"
                      placement="top"
                    >
                      <ElIcon><QuestionFilled /></ElIcon>
                    </ElTooltip>
                  </template>
                  <ElInput
                    v-model="info.business_name"
                    placeholder="可选，仅作备注"
                    clearable
                  />
                </ElFormItem>
              </ElCol>
              <ElCol :xs="24" :sm="12">
                <ElFormItem prop="function_name">
                  <template #label>
                    功能名
                    <ElTooltip content="写入本地时作为菜单名称，例如 用户管理" placement="top">
                      <ElIcon><QuestionFilled /></ElIcon>
                    </ElTooltip>
                  </template>
                  <ElInput v-model="info.function_name" placeholder="例如 用户管理" />
                </ElFormItem>
              </ElCol>
              <ElCol :span="24">
                <ElFormItem>
                  <template #label>
                    上级菜单
                    <ElTooltip content="仅可选目录；留空则在侧栏根下创建模块目录" placement="top">
                      <ElIcon><QuestionFilled /></ElIcon>
                    </ElTooltip>
                  </template>
                  <ElTreeSelect
                    v-model="info.parent_menu_id"
                    :data="menuOptions"
                    placeholder="不选=根目录下挂模块目录；选=挂到该目录下"
                    check-strictly
                    filterable
                    default-expand-all
                    :render-after-expand="false"
                    clearable
                    class="w-full"
                  />
                </ElFormItem>
              </ElCol>
            </ElRow>
          </section>

          <section class="gen-form-section gen-form-section--last">
            <ElFormItem label="备注" prop="description">
              <ElInput
                v-model="info.description"
                type="textarea"
                :rows="3"
                placeholder="可选，用于说明这张表的业务用途"
              />
            </ElFormItem>
          </section>
        </ElCard>
      </ElCol>

      <!-- 右侧：生成路径 + 主子表 -->
      <ElCol :xs="24" :lg="9">
        <div class="flex flex-col h-full gap-4">
          <ElCard
            shadow="never"
            class="gen-path-card border-(--el-border-color-lighter)"
            body-class="p-4"
          >
            <template #header>
              <div class="flex items-center gap-2">
                <FaSvgIcon icon="ri:route-line" class="text-(--el-color-primary)" />
                <span class="font-medium">生成路径</span>
              </div>
            </template>

            <div class="gen-path-list">
              <div class="gen-path-item">
                <span>后端模块目录</span>
                <code>{{ backendModuleDirPreview }}</code>
              </div>
              <div class="gen-path-item">
                <span>前端视图目录</span>
                <code>{{ frontendViewDirPreview }}</code>
              </div>
              <div class="gen-path-item">
                <span>前端 API 文件</span>
                <code>{{ frontendApiFilePreview }}</code>
              </div>
              <div class="gen-path-item">
                <span class="inline-flex items-center gap-1">
                  权限前缀
                  <ElTooltip
                    content="前两段为包名、模块名；第三段为操作类型（query、detail、create、update、delete、patch、export、import、download）。"
                    placement="top"
                  >
                    <ElIcon class="text-(--el-text-color-placeholder) cursor-help">
                      <QuestionFilled />
                    </ElIcon>
                  </ElTooltip>
                </span>
                <code>{{ permissionPreview }}</code>
              </div>
            </div>

            <div
              v-if="info.sub_table_name && info.sub_table_fk_name && !info.master_sub_hint"
              class="mt-3 text-xs text-(--el-color-warning)"
            >
              将额外生成子表代码（不创建子表菜单）
            </div>
          </ElCard>

          <ElCard
            shadow="never"
            class="master-sub-card border-(--el-border-color-lighter)"
            header-class="py-2.5 px-4"
            body-class="p-4"
          >
            <template #header>
              <div class="flex items-center justify-between gap-2">
                <span class="font-medium">主子表</span>
                <span class="text-xs text-(--el-text-color-secondary)">可选</span>
              </div>
            </template>

            <ElRow :gutter="16">
              <ElCol :span="24">
                <ElFormItem prop="sub_table_name">
                  <template #label>
                    子表表名
                    <ElTooltip
                      content="数据库中已存在的物理表名，例如 gen_order_item"
                      placement="top"
                    >
                      <ElIcon><QuestionFilled /></ElIcon>
                    </ElTooltip>
                  </template>
                  <ElInput
                    v-model="info.sub_table_name"
                    placeholder="如 gen_order_item"
                    clearable
                    @blur="emit('master-sub-blur')"
                  />
                </ElFormItem>
              </ElCol>
              <ElCol :span="24">
                <ElFormItem prop="sub_table_fk_name">
                  <template #label>
                    子表外键
                    <ElTooltip
                      content="子表中指向主表主键的列名，例如 order_id（类型需与主键匹配）"
                      placement="top"
                    >
                      <ElIcon><QuestionFilled /></ElIcon>
                    </ElTooltip>
                  </template>
                  <ElInput
                    v-model="info.sub_table_fk_name"
                    placeholder="如 order_id"
                    clearable
                    @blur="emit('master-sub-blur')"
                  />
                </ElFormItem>
              </ElCol>
            </ElRow>

            <ElAlert
              v-if="info.master_sub_hint"
              class="mt-1"
              type="warning"
              :closable="false"
              show-icon
              :title="info.master_sub_hint"
            />
            <ElAlert
              v-else-if="info.sub && info.sub_table_name && info.sub_table_fk_name"
              class="mt-1"
              type="success"
              :closable="false"
              show-icon
              title="主子表结构已从数据库加载，预览与生成将包含子表代码。"
            />
          </ElCard>
        </div>
      </ElCol>
    </ElRow>
  </ElForm>
</template>

<script setup lang="ts">
import type { FormInstance, FormRules } from "element-plus";
import { QuestionFilled } from "@element-plus/icons-vue";
import type { GenTableSchema } from "@/api/module_generator/gencode";
import { GENCODE_BASIC_FORM_KEY } from "../gencodeInjectionKeys";

defineOptions({ name: "GenBasicStep" });

const info = defineModel<GenTableSchema>("info", { required: true });

const props = defineProps<{
  rules: FormRules;
  menuOptions: OptionType[];
}>();

/** 菜单树选项在通用 OptionType 基础上携带 route_path（见 formatMenuTreeWithMeta） */
type MenuOptionNode = OptionType & { route_path?: string };

function findOptionByValue(
  options: MenuOptionNode[],
  value: number | string
): MenuOptionNode | null {
  for (const opt of options) {
    if (String(opt.value) === String(value)) return opt;
    if (opt.children?.length) {
      const hit = findOptionByValue(opt.children, value);
      if (hit) return hit;
    }
  }
  return null;
}

function inferPackageNameFromParentMenu(): string | null {
  const pid = info.value.parent_menu_id;
  if (pid == null) return null;
  const node = findOptionByValue(props.menuOptions || [], pid);
  const routePath = (node?.route_path ?? "").toString().trim();
  if (!routePath) return null;
  const seg = routePath.replace(/^\/+/, "").split("/", 1)[0]?.trim();
  if (!seg) return null;
  return seg.startsWith("module_") ? seg : `module_${seg}`;
}

const inferredPackageName = computed(() => inferPackageNameFromParentMenu());

const effectivePackageName = computed(() => {
  return inferredPackageName.value || (info.value.package_name || "").trim();
});

const permissionPreview = computed(() => {
  const pkg = effectivePackageName.value;
  const mod = (info.value.module_name || "").trim();
  if (!pkg || !mod) return "<module_xxx>:<module>:<操作>";
  // 与后端 permission_prefix + 模板一致；第三段为操作类型，示例用 query
  return `${pkg}:${mod}:query`;
});

const backendModuleDirPreview = computed(() => {
  const pkg = effectivePackageName.value;
  const mod = (info.value.module_name || "").trim();
  if (!pkg || !mod) return "backend/app/plugin/<module_xxx>/<module>/";
  return `backend/app/plugin/${pkg}/${mod}/`;
});

const frontendViewDirPreview = computed(() => {
  const pkg = effectivePackageName.value;
  const mod = (info.value.module_name || "").trim();
  if (!pkg || !mod) return "frontend/web/src/views/<module_xxx>/<module>/";
  return `frontend/web/src/views/${pkg}/${mod}/`;
});

const frontendApiFilePreview = computed(() => {
  const pkg = effectivePackageName.value;
  const mod = (info.value.module_name || "").trim();
  if (!pkg || !mod) return "frontend/web/src/api/<module_xxx>/<module>.ts";
  return `frontend/web/src/api/${pkg}/${mod}.ts`;
});

interface Emits {
  "clear-master-sub": [];
  "master-sub-blur": [];
}

const emit = defineEmits<Emits>();

const formRef = ref<FormInstance>();
const injected = inject(GENCODE_BASIC_FORM_KEY, undefined);

/** 表名 → 合法目录片段（小写、下划线），用于无模块名时推导包名 */
function slugFromTableName(table: string): string {
  let s = table.trim().toLowerCase();
  if (!s) return "";
  if (s.startsWith("gen_")) s = s.slice(4);
  else if (s.startsWith("tb_")) s = s.slice(3);
  s = s
    .replace(/[^a-z0-9_]/g, "_")
    .replace(/_+/g, "_")
    .replace(/^_|_$/g, "");
  return s || "table";
}

watch(
  () => [info.value.parent_menu_id, info.value.module_name, info.value.table_name] as const,
  () => {
    if (info.value.parent_menu_id != null) return;
    const current = (info.value.package_name || "").trim();
    if (current && current !== "gencode" && current !== "module_gencode") return;
    const mod = (info.value.module_name || "").trim();
    const tn = (info.value.table_name || "").trim();
    const slug = tn ? slugFromTableName(tn) : "";
    const next = mod
      ? mod.startsWith("module_")
        ? mod
        : `module_${mod}`
      : slug
        ? `module_${slug}`
        : "";
    if (next) info.value.package_name = next;
  },
  { immediate: true }
);

watch(
  formRef,
  (v) => {
    if (injected) injected.value = v;
  },
  { immediate: true }
);

onUnmounted(() => {
  if (injected) injected.value = undefined;
});
</script>

<style scoped lang="scss">
.gen-form-section {
  & + & {
    padding-top: 16px;
    margin-top: 4px;
    border-top: 1px solid var(--el-border-color-lighter);
  }

  &--last {
    padding-bottom: 2px;
  }
}

.gen-form-section__title {
  display: flex;
  gap: 8px;
  align-items: center;
  margin: 0 0 14px;
  font-size: 13px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.gen-path-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.gen-path-item {
  display: flex;
  flex-direction: column;
  gap: 4px;

  > span {
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }

  code {
    display: block;
    padding: 6px 8px;
    font-family: var(--fa-font-mono);
    font-size: 12px;
    line-height: 1.55;
    color: var(--el-text-color-regular);
    overflow-wrap: anywhere;
    background: var(--el-fill-color-light);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 6px;
  }
}
</style>
