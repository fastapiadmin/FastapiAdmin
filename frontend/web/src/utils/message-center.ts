import type { MessageType } from "@/api/module_system/message";

/** 消息类型在筛选条和分组中的展示顺序。 */
export const MESSAGE_TYPE_ORDER: MessageType[] = [
  "workflow_approval",
  "workflow_result",
  "system",
  "notice",
  "announcement",
];

const MESSAGE_TYPE_ICONS: Record<MessageType, string> = {
  workflow_approval: "ri:time-line",
  workflow_result: "ri:git-branch-line",
  system: "ri:mail-line",
  notice: "ri:notification-3-line",
  announcement: "ri:megaphone-line",
};

export function messageTypeIcon(type: string): string {
  return MESSAGE_TYPE_ICONS[type as MessageType] ?? "ri:mail-line";
}

/** 未识别的后端消息类型仍按系统消息展示，不直接泄露 i18n key。 */
export function messageTypeLabelKey(type: string): string {
  return MESSAGE_TYPE_ICONS[type as MessageType]
    ? `messageCenter.types.${type}`
    : "messageCenter.types.system";
}
