/**
 * 顶部 AI 助手的纯导航解析。
 *
 * 顶部助手只负责把用户带到页面；不基于 function_calls 执行写操作，
 * 也不把未接入页面处理器的搜索参数塞进路由。
 */
export type AssistantNavigationAction = {
  type: "navigate";
  path: string;
  pageName: string;
};

const ROUTE_CONFIG = [
  { keywords: ["用户", "user", "user list"], path: "/system/user", name: "用户管理" },
  { keywords: ["角色", "role"], path: "/system/role", name: "角色管理" },
  { keywords: ["菜单", "menu"], path: "/system/menu", name: "菜单管理" },
  { keywords: ["部门", "dept"], path: "/system/dept", name: "部门管理" },
  { keywords: ["字典", "dict"], path: "/system/dict", name: "字典管理" },
  { keywords: ["日志", "log"], path: "/system/log", name: "系统日志" },
];

const NAVIGATION_INTENTS = ["跳转", "打开", "进入", "前往", "去", "浏览", "查看"];
const OPERATION_INTENTS = [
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

function normalizeCommand(text: string): string {
  return text.replace(/\s+/g, " ").trim().toLowerCase();
}

/** 按命令文本匹配系统页面。 */
export function matchAssistantRoute(command: string): { path: string; name: string } | null {
  const normalized = normalizeCommand(command);
  for (const config of ROUTE_CONFIG) {
    if (config.keywords.some((keyword) => normalized.includes(keyword.toLowerCase()))) {
      return { path: config.path, name: config.name };
    }
  }
  return null;
}

/** 把命令文本转换成可执行的页面导航动作。 */
export function resolveAssistantNavigation(command: string): AssistantNavigationAction | null {
  const route = matchAssistantRoute(command);
  if (!route) return null;
  return { type: "navigate", path: route.path, pageName: route.name };
}

/** 只有明确的纯导航语句才跳过模型调用。 */
export function isDirectNavigationCommand(command: string): boolean {
  const normalized = normalizeCommand(command);
  return (
    NAVIGATION_INTENTS.some((keyword) => normalized.includes(keyword)) &&
    !OPERATION_INTENTS.some((keyword) => normalized.includes(keyword)) &&
    matchAssistantRoute(command) !== null
  );
}
