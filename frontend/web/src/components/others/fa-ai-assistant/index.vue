<template>
  <ElDrawer
    v-model="drawerOpen"
    direction="rtl"
    :with-header="false"
    :size="drawerSize"
    class="ai-assistant-drawer"
    append-to-body
    @open="handleOpen"
  >
    <div class="ai-assistant-resizer" title="拖动调整宽度" @pointerdown="onResizeStart" />
    <div class="ai-assistant-panel">
      <header class="ai-assistant-panel__header">
        <div class="ai-assistant-panel__title">
          <span class="ai-assistant-panel__mark">
            <FaSvgIcon :icon="assistantIcon" />
          </span>
          <span>AI 智能助手</span>
        </div>
        <button
          type="button"
          class="ai-assistant-panel__close"
          aria-label="关闭 AI 助手"
          @click="handleClose"
        >
          <FaSvgIcon icon="ri:close-line" />
        </button>
      </header>

      <div class="ai-assistant-panel__body">
        <div class="ai-command-intro">
          <span class="ai-command-intro__eyebrow">QUICK ACTION</span>
          <h3>需要我做什么？</h3>
          <p>用一句话描述，AI 会帮你找到页面或执行操作。</p>
        </div>

        <ElInput
          v-model="command"
          type="textarea"
          :autosize="{ minRows: 2, maxRows: 4 }"
          resize="none"
          placeholder="例如：打开用户管理，或搜索 test 用户"
          :disabled="loading"
          @keydown.ctrl.enter="handleExecute"
        />

        <div class="ai-command-examples">
          <div class="ai-command-examples__head">
            <span>快捷命令</span>
            <span>点击填入</span>
          </div>
          <button
            v-for="example in examples"
            :key="example"
            type="button"
            class="ai-command-example"
            @click="command = example"
          >
            <span>{{ example }}</span>
            <FaSvgIcon icon="ri:arrow-right-up-line" />
          </button>
        </div>

        <div v-if="response" class="ai-command-response">
          <ElAlert :title="response.explanation" type="success" :closable="false" show-icon />
          <div v-if="response.action" class="ai-command-action">
            <div class="ai-command-action__head">将要执行</div>
            <div class="ai-command-action__body">
              <div v-if="response.action.type === 'navigate'">
                <ElIcon><Position /></ElIcon>
                跳转到 <strong>{{ response.action.pageName }}</strong>
                <span v-if="response.action.query">
                  ，并搜索 <ElTag type="warning" size="small">{{ response.action.query }}</ElTag>
                </span>
              </div>
              <div v-if="response.action.type === 'navigate-and-execute'">
                <ElIcon><Position /></ElIcon>
                跳转至 <strong>{{ response.action.pageName }}</strong>
                <span v-if="response.action.query">
                  ，并搜索 <ElTag type="warning" size="small">{{ response.action.query }}</ElTag>
                </span>
                <ElDivider direction="vertical" />
                <ElIcon><Tools /></ElIcon>
                执行 <strong>{{ response.action.functionCall.name }}</strong>
              </div>
              <div v-if="response.action.type === 'execute'">
                <ElIcon><Tools /></ElIcon>
                执行 <strong>{{ response.action.functionName }}</strong>
              </div>
            </div>
          </div>
        </div>
      </div>

      <footer class="ai-assistant-panel__footer">
        <span class="ai-command-hint">Ctrl + Enter 执行</span>
        <div class="ai-command-actions">
          <ElButton text @click="openWorkspace">打开完整助手</ElButton>
          <ElButton type="primary" :loading="loading" @click="handleExecute">
            <ElIcon><MagicStick /></ElIcon>
            执行命令
          </ElButton>
        </div>
      </footer>
    </div>
  </ElDrawer>
</template>

<script setup lang="ts">
defineOptions({ name: "FaAiAssistant" });

import { onBeforeUnmount, ref, computed } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { MagicStick, Position, Tools } from "@element-plus/icons-vue";
import { useSettingsStore } from "@stores";
import { AiChatAPI, ChatSession, ChatSessionDetail } from "@/api/module_task/ai/chat";

type ToolFunctionCall = {
  name: string;
  arguments: Record<string, any>;
};

// 统一的动作描述（区分“跳转”、“跳转+执行”、“仅执行”三种场景）
type AiAction =
  | {
      type: "navigate";
      path: string;
      pageName: string;
      query?: string;
    }
  | {
      type: "navigate-and-execute";
      path: string;
      pageName: string;
      query?: string;
      functionCall: ToolFunctionCall;
    }
  | {
      type: "execute";
      functionName: string;
      functionCall: ToolFunctionCall;
    };

type AiResponse = {
  explanation: string;
  action: AiAction | null;
};

const router = useRouter();
const settingsStore = useSettingsStore();

// 悬浮助手图标：比默认 ai 图标更有机器人形态
const assistantIcon = "ri:sparkling-line";

// 状态管理
const drawerOpen = computed({
  get: () => settingsStore.aiAssistantOpen,
  set: (value: boolean) => {
    settingsStore.aiAssistantOpen = value;
  },
});

const drawerWidth = useStorage<number>("vea:ui:ai_assistant_width", 460);
const drawerSize = computed(() => `${drawerWidth.value}px`);
let resizing = false;
let resizeStartX = 0;
let resizeStartWidth = 0;

function onResizeStart(event: PointerEvent): void {
  if (event.button !== 0) return;
  event.preventDefault();
  resizing = true;
  resizeStartX = event.clientX;
  resizeStartWidth = drawerWidth.value;
  window.addEventListener("pointermove", onResizeMove);
  window.addEventListener("pointerup", onResizeEnd, { once: true });
  document.body.style.cursor = "col-resize";
  document.body.style.userSelect = "none";
}

function onResizeMove(event: PointerEvent): void {
  if (!resizing) return;
  const maxWidth = Math.max(360, Math.min(900, window.innerWidth - 48));
  const next = resizeStartWidth + (resizeStartX - event.clientX);
  drawerWidth.value = Math.min(Math.max(next, 360), maxWidth);
}

function onResizeEnd(): void {
  resizing = false;
  window.removeEventListener("pointermove", onResizeMove);
  document.body.style.cursor = "";
  document.body.style.userSelect = "";
}

const command = ref("");
const loading = ref(false);
const response = ref<AiResponse | null>(null);

// 会话管理
const sessions = ref<ChatSession[]>([]);
const currentSessionId = ref<string | null>(null);
const currentSession = ref<ChatSessionDetail | null>(null);
const sessionLoading = ref(false);

// 快捷命令示例
const examples = [
  "跳转到用户管理",
  "打开角色管理页面",
  "修改test用户的姓名为测试人员",
  "获取姓名为张三的用户信息",
];

// 加载会话列表
const loadSessions = async () => {
  try {
    sessionLoading.value = true;
    const response = await AiChatAPI.getSessionList({ page_no: 1, page_size: 100 });
    if (response.data?.success) {
      sessions.value = response.data.data?.items || [];
    }
  } catch (error) {
    console.error("加载会话列表失败:", error);
  } finally {
    sessionLoading.value = false;
  }
};

// 加载会话详情
const loadSessionDetail = async (sessionId: string) => {
  try {
    sessionLoading.value = true;
    const response = await AiChatAPI.getSessionDetail(sessionId);
    if (response.data?.success) {
      currentSessionId.value = sessionId;
      currentSession.value = response.data.data;
    } else {
      ElMessage.error("获取会话详情失败");
    }
  } catch (error) {
    console.error("获取会话详情失败:", error);
    ElMessage.error("获取会话详情失败");
  } finally {
    sessionLoading.value = false;
  }
};

function openWorkspace(): void {
  drawerOpen.value = false;
  const resolved = router.resolve("/task/ai/chat");
  window.open(resolved.href, "_blank", "noopener,noreferrer");
}

// 打开抽屉
const handleOpen = () => {
  command.value = "";
  response.value = null;
  loadSessions();
};

// 关闭抽屉
const handleClose = () => {
  drawerOpen.value = false;
  command.value = "";
  response.value = null;
};

// 执行命令
const handleExecute = async () => {
  const rawCommand = command.value.trim();
  if (!rawCommand) {
    ElMessage.warning("请输入命令");
    return;
  }

  // 优先检测无需调用 AI 的纯跳转命令
  const directNavigation = tryDirectNavigate(rawCommand);
  if (directNavigation && directNavigation.action) {
    response.value = directNavigation;
    await executeAction(directNavigation.action);
    return;
  }

  loading.value = true;

  try {
    // 调用 AI API 解析命令
    const result = await AiChatAPI.chat({
      message: rawCommand,
      session_id: currentSessionId.value || undefined,
    });

    if (!result.data.success) {
      ElMessage.error(result.data.msg || "命令解析失败");
      return;
    }

    // 更新会话ID
    if (result.data.data?.session_id) {
      currentSessionId.value = result.data.data.session_id;
      // 重新加载会话列表和详情
      await loadSessions();
      await loadSessionDetail(result.data.data.session_id);
    }

    // 解析 AI 返回的操作类型
    const action = parseAction(result.data.data, rawCommand);
    response.value = {
      explanation: result.data.data?.response ?? "命令解析成功，准备执行操作",
      action,
    };

    // 等待用户确认后执行
    if (action) {
      await executeAction(action);
    }
  } catch (error: any) {
    console.error("AI 命令执行失败:", error);
    ElMessage.error(error.message || "命令执行失败");
  } finally {
    loading.value = false;
  }
};

// 路由配置映射表
const routeConfig = [
  { keywords: ["用户", "user", "user list"], path: "/system/user", name: "用户管理" },
  { keywords: ["角色", "role"], path: "/system/role", name: "角色管理" },
  { keywords: ["菜单", "menu"], path: "/system/menu", name: "菜单管理" },
  { keywords: ["部门", "dept"], path: "/system/dept", name: "部门管理" },
  { keywords: ["字典", "dict"], path: "/system/dict", name: "字典管理" },
  { keywords: ["日志", "log"], path: "/system/log", name: "系统日志" },
];

// 根据函数名推断路由（如 getUserInfo -> /system/user）
const normalizeText = (text: string) => text.replace(/\s+/g, " ").trim().toLowerCase();

const inferRouteFromFunction = (functionName: string) => {
  const fnLower = normalizeText(functionName);
  for (const config of routeConfig) {
    // 检查函数名是否包含关键词（如 getUserInfo 包含 user）
    if (config.keywords.some((kw) => fnLower.includes(kw.toLowerCase()))) {
      return { path: config.path, name: config.name };
    }
  }
  return null;
};

// 根据命令文本匹配路由
const matchRouteFromCommand = (cmd: string) => {
  const normalized = normalizeText(cmd);
  for (const config of routeConfig) {
    if (config.keywords.some((kw) => normalized.includes(kw.toLowerCase()))) {
      return { path: config.path, name: config.name };
    }
  }
  return null;
};

const extractKeywordFromCommand = (cmd: string): string => {
  const normalized = normalizeText(cmd);
  // 从 routeConfig 动态获取所有数据类型关键词
  const allKeywords = routeConfig.flatMap((config) =>
    config.keywords.map((kw) => kw.toLowerCase())
  );
  const keywordsPattern = allKeywords.join("|");

  const patterns = [
    new RegExp(`(?:查询|获取|搜索|查找|找).*?([^\\s，。]+?)(?:的)?(?:${keywordsPattern})`, "i"),
    new RegExp(`(?:${keywordsPattern}).*?([^\\s，。]+?)(?:的|信息|详情)?`, "i"),
    new RegExp(
      `(?:姓名为|名字叫|叫做|名称为|名是|为)([^\\s，。]+?)(?:的)?(?:${keywordsPattern})?`,
      "i"
    ),
    new RegExp(`([^\\s，。]+?)(?:的)?(?:${keywordsPattern})(?:信息|详情)?`, "i"),
  ];

  for (const pattern of patterns) {
    const match = normalized.match(pattern);
    if (match && match[1]) {
      let extracted = match[1].trim();
      extracted = extracted.replace(/姓名为|名字叫|叫做|名称为|名是|为|的|信息|详情/g, "");
      if (
        extracted &&
        !allKeywords.some((type) => extracted.toLowerCase().includes(type.toLowerCase()))
      ) {
        return extracted;
      }
    }
  }
  return "";
};

const tryDirectNavigate = (rawCommand: string): AiResponse | null => {
  const navigationIntents = ["跳转", "打开", "进入", "前往", "去", "浏览", "查看"];
  const operationIntents = [
    "修改",
    "更新",
    "变更",
    "删除",
    "添加",
    "创建",
    "设置",
    "获取",
    "查询",
    "搜索",
  ];

  const hasNavigationIntent = navigationIntents.some((keyword) => rawCommand.includes(keyword));
  const hasOperationIntent = operationIntents.some((keyword) => rawCommand.includes(keyword));

  if (!hasNavigationIntent || hasOperationIntent) {
    return null;
  }

  const routeInfo = matchRouteFromCommand(rawCommand);
  if (!routeInfo) {
    return null;
  }

  const keyword = extractKeywordFromCommand(rawCommand);
  const action: AiAction = {
    type: "navigate",
    path: routeInfo.path,
    pageName: routeInfo.name,
    query: keyword || undefined,
  };

  return {
    explanation: `检测到跳转命令，正在前往 ${routeInfo.name}`,
    action,
  };
};

// 解析 AI 返回的操作类型
const parseAction = (result: any, rawCommand: string): AiAction | null => {
  const cmd = normalizeText(rawCommand);
  // 后端返回的是 function_calls（下划线命名）
  const functionCalls = result.function_calls || result.functionCalls;
  const primaryCall = functionCalls?.[0];
  const functionName = primaryCall?.name;

  // 优先从函数名推断路由，其次从命令文本匹配
  let routeInfo = functionName ? inferRouteFromFunction(functionName) : null;
  if (!routeInfo) {
    routeInfo = matchRouteFromCommand(cmd);
  }

  const routePath = routeInfo?.path || "";
  const pageName = routeInfo?.name || "";
  const keyword = extractKeywordFromCommand(cmd);

  if (primaryCall && functionName) {
    const fnNameLower = functionName.toLowerCase();

    // 1) 查询类函数（query/search/list/get）-> 跳转并执行筛选操作
    const isQueryFunction =
      fnNameLower.includes("query") ||
      fnNameLower.includes("search") ||
      fnNameLower.includes("list") ||
      fnNameLower.includes("get");

    if (isQueryFunction) {
      // 统一使用 keywords 参数（约定大于配置）
      const args = (primaryCall.arguments || {}) as Record<string, unknown>;
      const keywords =
        typeof args.keywords === "string" && args.keywords.trim().length > 0
          ? args.keywords
          : keyword;

      if (routePath) {
        return {
          type: "navigate-and-execute",
          path: routePath,
          pageName,
          functionCall: primaryCall,
          query: keywords || undefined,
        };
      }
    }

    // 2) 其他操作类函数（修改/删除/创建/更新等）-> 跳转并执行
    const isModifyFunction =
      fnNameLower.includes("update") ||
      fnNameLower.includes("modify") ||
      fnNameLower.includes("edit") ||
      fnNameLower.includes("delete") ||
      fnNameLower.includes("remove") ||
      fnNameLower.includes("create") ||
      fnNameLower.includes("add") ||
      fnNameLower.includes("save");

    if (isModifyFunction && routePath) {
      return {
        type: "navigate-and-execute",
        path: routePath,
        pageName,
        functionCall: primaryCall,
      };
    }

    // 3) 其他未匹配的函数，如果有路由则跳转，否则执行
    if (routePath) {
      return {
        type: "navigate-and-execute",
        path: routePath,
        pageName,
        functionCall: primaryCall,
      };
    }

    return {
      type: "execute",
      functionName,
      functionCall: primaryCall,
    };
  }

  // 4) 无函数调用，仅跳转
  if (routePath) {
    return {
      type: "navigate",
      path: routePath,
      pageName,
      query: keyword || undefined,
    };
  }

  return null;
};

// 定时器引用（用于清理）
let navigationTimer: ReturnType<typeof setTimeout> | null = null;
let executeTimer: ReturnType<typeof setTimeout> | null = null;

// 执行操作
const executeAction = async (action: AiAction) => {
  // 🎯 新增：跳转并执行操作
  if (action.type === "navigate-and-execute") {
    ElMessage.success(`正在跳转到 ${action.pageName} 并执行操作...`);

    // 清理之前的定时器
    if (navigationTimer) {
      clearTimeout(navigationTimer);
    }

    // 跳转并传递待执行的操作信息
    navigationTimer = setTimeout(() => {
      navigationTimer = null;
      const queryParams: any = {
        // 通过 URL 参数传递 AI 操作信息
        aiAction: encodeURIComponent(
          JSON.stringify({
            functionName: action.functionCall.name,
            arguments: action.functionCall.arguments,
            timestamp: Date.now(),
          })
        ),
      };

      // 如果有查询关键字，也一并传递
      if (action.query) {
        queryParams.keywords = action.query;
        queryParams.autoSearch = "true";
      }

      router.push({
        path: action.path,
        query: queryParams,
      });

      // 关闭 Popover
      handleClose();
    }, 800);
    return;
  }

  if (action.type === "navigate") {
    // 检查是否已经在目标页面
    const currentPath = router.currentRoute.value.path;

    if (currentPath === action.path) {
      // 如果已经在目标页面
      if (action.query) {
        // 有查询关键字，直接在当前页面执行搜索
        ElMessage.info(`您已在 ${action.pageName} 页面，为您执行搜索：${action.query}`);

        // 触发路由更新，让页面执行搜索
        router.replace({
          path: action.path,
          query: {
            keywords: action.query,
            autoSearch: "true",
            _t: Date.now().toString(), // 添加时间戳强制刷新
          },
        });
      } else {
        // 没有查询关键字，只是跳转，给出提示
        ElMessage.warning(`您已经在 ${action.pageName} 页面了`);
      }

      // 关闭 Popover
      handleClose();
      return;
    }

    // 不在目标页面，正常跳转
    ElMessage.success(`正在跳转到 ${action.pageName}...`);

    // 清理之前的定时器
    if (navigationTimer) {
      clearTimeout(navigationTimer);
    }

    // 延迟一下让用户看到提示
    navigationTimer = setTimeout(() => {
      navigationTimer = null;
      // 跳转并传递查询参数
      router.push({
        path: action.path,
        query: action.query
          ? {
              keywords: action.query, // 传递关键字参数
              autoSearch: "true", // 标记自动搜索
            }
          : undefined,
      });

      // 关闭 Popover
      handleClose();
    }, 1000);
  } else if (action.type === "execute") {
    // 执行函数调用
    ElMessage.info("功能开发中，请前往 AI 命令助手页面体验完整功能");

    // 清理之前的定时器
    if (executeTimer) {
      clearTimeout(executeTimer);
    }

    // 可以跳转到完整的 AI 命令页面
    executeTimer = setTimeout(() => {
      executeTimer = null;
      router.push("/function/ai-command");
      handleClose();
    }, 1000);
  }
};

onBeforeUnmount(() => {
  onResizeEnd();
  if (navigationTimer) {
    clearTimeout(navigationTimer);
    navigationTimer = null;
  }
  if (executeTimer) {
    clearTimeout(executeTimer);
    executeTimer = null;
  }
});
</script>

<style scoped lang="scss">
:global(.ai-assistant-popover) {
  max-width: calc(100vw - 24px);
  overflow: hidden;
}

/* 无外圈悬浮入口：直接放大 AI 图标，点击后从右侧推出 */
.ai-assistant-fab {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  padding: 0;
  color: var(--el-color-primary);
  touch-action: none;
  cursor: grab;
  user-select: none;
  background: transparent;
  border: 0;
  border-radius: 0;
  transition:
    transform 0.2s ease,
    filter 0.2s ease;

  .fa-svg-icon {
    display: block;
    width: 48px;
    height: 48px;
    font-size: 48px;
    line-height: 1;
    filter: drop-shadow(0 4px 10px rgb(15 23 42 / 18%));
    transform-origin: 50% 72%;
    animation: ai-robot-idle 5.2s ease-in-out infinite;
  }

  &:hover .fa-svg-icon {
    animation: ai-robot-react 0.75s ease-in-out;
  }

  &.is-open .fa-svg-icon {
    animation: ai-robot-happy 1.8s ease-in-out infinite;
  }

  &.is-busy .fa-svg-icon {
    animation: ai-robot-working 0.55s ease-in-out infinite;
  }

  &:hover {
    filter: drop-shadow(0 8px 18px rgb(15 23 42 / 24%));
    transform: translateY(-2px) scale(1.04);
  }

  &:focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 4px;
  }
}

.ai-assistant-collapsed {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  padding: 0;
  color: var(--el-color-primary);
  cursor: pointer;
  background: transparent;
  border: 0;
  border-radius: 0;

  .fa-svg-icon {
    width: 30px;
    height: 30px;
  }
}

.ai-assistant-panel {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: min(680px, 78vh);
  background: var(--default-box-color);
}

.ai-assistant-panel__header {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.ai-assistant-panel__title {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 14px;
  font-weight: 650;
  color: var(--el-text-color-primary);
}

.ai-assistant-panel__mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  font-size: 18px;
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border-radius: 7px;
}

.ai-assistant-panel__close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  padding: 0;
  color: var(--el-text-color-secondary);
  cursor: pointer;
  background: transparent;
  border: 0;
  border-radius: 6px;

  &:hover {
    color: var(--el-color-primary);
    background: var(--el-fill-color-light);
  }
}

.ai-assistant-panel__body {
  flex: 1;
  min-height: 0;
  padding: 18px;
  overflow-y: auto;
}

.ai-command-intro {
  margin-bottom: 14px;

  h3 {
    margin: 0 0 5px;
    font-size: 18px;
    font-weight: 650;
    color: var(--el-text-color-primary);
    letter-spacing: -0.02em;
  }

  p {
    margin: 0;
    font-size: 12px;
    line-height: 1.6;
    color: var(--el-text-color-secondary);
  }
}

.ai-command-intro__eyebrow {
  display: block;
  margin-bottom: 6px;
  font-size: 10px;
  font-weight: 700;
  color: var(--el-color-primary);
  letter-spacing: 0.16em;
}

.ai-command-examples {
  margin-top: 14px;
}

.ai-command-examples__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 7px;
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.ai-command-example {
  display: flex;
  gap: 10px;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding: 9px 10px;
  color: var(--el-text-color-regular);
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: 0;
  border-bottom: 1px solid var(--el-border-color-lighter);
  transition:
    color 0.16s ease,
    background-color 0.16s ease;

  &:first-of-type {
    border-top: 1px solid var(--el-border-color-lighter);
  }

  &:hover {
    color: var(--el-color-primary);
    background: var(--el-fill-color-light);
  }

  .fa-svg-icon {
    flex: 0 0 auto;
    color: var(--el-text-color-placeholder);
  }
}

.ai-command-response {
  margin-top: 16px;
}

.ai-command-action {
  padding: 10px 12px;
  margin-top: 10px;
  background: var(--el-fill-color-light);
  border-radius: 8px;
}

.ai-command-action__head {
  margin-bottom: 6px;
  font-size: 11px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.ai-command-action__body {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  align-items: center;
  font-size: 12px;
  color: var(--el-text-color-regular);
}

.ai-assistant-panel__footer {
  display: flex;
  flex: 0 0 auto;
  gap: 10px;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  border-top: 1px solid var(--el-border-color-lighter);
}

.ai-command-hint {
  font-size: 10px;
  color: var(--el-text-color-placeholder);
}

.ai-command-actions {
  display: flex;
  gap: 4px;
  align-items: center;
}

/* 机器人待机：轻微悬浮 + 左右张望 */
@keyframes ai-robot-idle {
  0%,
  100% {
    transform: translate3d(0, 0, 0) rotate(0deg);
  }

  18% {
    transform: translate3d(-1px, -2px, 0) rotate(-2.5deg);
  }

  34% {
    transform: translate3d(0, -1px, 0) rotate(0deg);
  }

  52% {
    transform: translate3d(1px, -2px, 0) rotate(2.5deg);
  }

  70% {
    transform: translate3d(0, 0, 0) rotate(0deg);
  }
}

/* 鼠标靠近：抬头 + 小幅歪头 */
@keyframes ai-robot-react {
  0% {
    transform: translateY(0) rotate(0deg) scale(1);
  }

  35% {
    transform: translateY(-5px) rotate(-5deg) scale(1.06);
  }

  70% {
    transform: translateY(-2px) rotate(3deg) scale(1.03);
  }

  100% {
    transform: translateY(0) rotate(0deg) scale(1);
  }
}

/* 面板展开：轻轻点头 */
@keyframes ai-robot-happy {
  0%,
  100% {
    transform: translateY(0) rotate(0deg);
  }

  50% {
    transform: translateY(-3px) rotate(-3deg);
  }
}

/* 执行命令：机器人工作抖动 */
@keyframes ai-robot-working {
  0%,
  100% {
    transform: translate3d(0, 0, 0) rotate(-1deg);
  }

  25% {
    transform: translate3d(-2px, -2px, 0) rotate(2deg);
  }

  50% {
    transform: translate3d(2px, 0, 0) rotate(-2deg);
  }

  75% {
    transform: translate3d(-1px, 1px, 0) rotate(1deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .ai-assistant-fab .fa-svg-icon,
  .ai-assistant-fab:hover .fa-svg-icon,
  .ai-assistant-fab.is-open .fa-svg-icon,
  .ai-assistant-fab.is-busy .fa-svg-icon {
    animation: none;
  }
}

/* 抽屉形态：左侧可拖动调宽 */
:global(.ai-assistant-drawer .el-drawer__body) {
  position: relative;
  height: 100%;
  padding: 0;
  overflow: hidden;
}

.ai-assistant-drawer .ai-assistant-panel {
  height: 100%;
}

.ai-assistant-resizer {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  z-index: 3;
  width: 6px;
  cursor: col-resize;
  background: transparent;
  transition: background-color 0.16s ease;
}

.ai-assistant-resizer:hover,
.ai-assistant-resizer:active {
  background: color-mix(in srgb, var(--el-color-primary) 35%, transparent);
}
</style>
