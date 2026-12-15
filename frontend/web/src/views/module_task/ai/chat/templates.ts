import type { ChatMode } from "./types";

export interface AiTemplate {
  title: string;
  body: string;
  prompt: string;
  icon: string;
}

export interface AiModeTemplateContent {
  categories: Array<{ label: string; icon: string; prompt: string }>;
  cards: AiTemplate[];
}

export const AI_MODE_OPTIONS: Array<{ value: ChatMode; label: string }> = [
  { value: "project", label: "项目开发" },
  { value: "ops", label: "系统运维" },
  { value: "automation", label: "流程自动化" },
];

export const AI_MODE_TEMPLATES: Record<ChatMode, AiModeTemplateContent> = {
  project: {
    categories: [
      { label: "模块开发", icon: "ri:code-box-line", prompt: "帮我按项目约定设计并实现一个后台模块" },
      { label: "流程排障", icon: "ri:bug-line", prompt: "帮我排查最近一次流程编排失败的原因" },
      { label: "数据库迁移", icon: "ri:database-2-line", prompt: "帮我检查当前模型变更并设计数据库迁移" },
      { label: "权限菜单", icon: "ri:shield-user-line", prompt: "这个功能需要哪些菜单、按钮权限和数据权限？" },
    ],
    cards: [
      {
        title: "新增 CRUD 模块",
        body: "按 FastapiAdmin 约定生成后端和 Web 页面",
        prompt: "如何在 FastapiAdmin 中新增一个完整的 CRUD 模块？请按项目约定给出步骤和文件位置。",
        icon: "ri:add-box-line",
      },
      {
        title: "流程编排排查",
        body: "检查 DBOS workflow、节点日志和失败状态",
        prompt: "帮我排查流程编排运行失败的问题，先说明应该检查哪些证据，再给出定位步骤。",
        icon: "ri:flow-chart",
      },
      {
        title: "数据库迁移",
        body: "对照模型变更生成并验证 Alembic 迁移",
        prompt: "请检查当前项目的数据库模型变更，说明如何生成、验证和回滚 Alembic 迁移。",
        icon: "ri:database-2-line",
      },
      {
        title: "权限设计",
        body: "补齐菜单、按钮权限和数据范围",
        prompt: "新增一个后台功能时，FastapiAdmin 的菜单、按钮权限和数据权限应该如何设计？",
        icon: "ri:shield-check-line",
      },
    ],
  },
  ops: {
    categories: [
      { label: "DBOS 状态", icon: "ri:flow-chart", prompt: "检查当前 DBOS 队列、定时任务和运行状态" },
      { label: "日志分析", icon: "ri:file-search-line", prompt: "分析最近的操作日志和错误日志" },
      { label: "服务器健康", icon: "ri:server-line", prompt: "检查服务器、PostgreSQL、Redis 当前健康状态" },
      { label: "部署巡检", icon: "ri:rocket-line", prompt: "生成上线前和上线后的检查清单" },
    ],
    cards: [
      {
        title: "DBOS 运行状况",
        body: "队列、调度、待审批和运行记录",
        prompt: "请检查 FastapiAdmin 当前的 DBOS 队列、定时任务、待审批和运行记录情况，并指出异常。",
        icon: "ri:flow-chart",
      },
      {
        title: "生产巡检",
        body: "服务、数据库、Redis 和调度器",
        prompt: "请给出 FastapiAdmin 生产环境巡检步骤和必须核对的指标。",
        icon: "ri:server-line",
      },
      {
        title: "错误日志定位",
        body: "从日志中找异常并给出最小修复建议",
        prompt: "帮我分析最近的后端错误日志，先提出需要查看的证据，再给出排查结论。",
        icon: "ri:error-warning-line",
      },
      {
        title: "发布回滚",
        body: "评估改动影响并准备回滚方案",
        prompt: "准备一次 FastapiAdmin 发布时，如何设计发布前检查、灰度验证和回滚步骤？",
        icon: "ri:rewind-line",
      },
    ],
  },
  automation: {
    categories: [
      { label: "人工审批", icon: "ri:user-follow-line", prompt: "帮我设计一个带人工审批的流程" },
      { label: "定时任务", icon: "ri:calendar-check-line", prompt: "帮我设计一个 DBOS 定时任务" },
      { label: "AI 工作流", icon: "ri:magic-line", prompt: "帮我设计一个多步骤 AI 工作流" },
      { label: "技能/MCP", icon: "ri:puzzle-line", prompt: "什么时候应该使用技能和 MCP？" },
    ],
    cards: [
      {
        title: "审批流程",
        body: "人工审批节点、通过/拒绝、超时和审批记录",
        prompt: "请帮我在 FastapiAdmin 中设计一个需要人工审批的任务流程，说明节点、超时和失败处理。",
        icon: "ri:user-follow-line",
      },
      {
        title: "定时调度",
        body: "Cron、DBOS schedule 和失败重试",
        prompt: "如何在 FastapiAdmin 中创建一个可靠的 DBOS 定时任务？请说明 Cron、重试和日志要求。",
        icon: "ri:calendar-check-line",
      },
      {
        title: "AI 工作流",
        body: "把多步 AI 任务串成可复用流程",
        prompt: "帮我设计一个 AI 工作流，包含输入、多个步骤、失败重试和结果输出。",
        icon: "ri:magic-line",
      },
      {
        title: "技能与连接器",
        body: "判断该用技能还是 MCP",
        prompt: "FastapiAdmin 中的技能、MCP 和外置工具应该如何选择？请结合项目场景说明。",
        icon: "ri:puzzle-line",
      },
    ],
  },
};
