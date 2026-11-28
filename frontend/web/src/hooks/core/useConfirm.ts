/**
 * 确认弹窗 —— 封装 ElMessageBox.confirm 常用配置
 */

import { ElMessageBox } from "element-plus";

/** 删除确认 */
export async function confirmDelete(message = "确认删除该项数据?"): Promise<void> {
  await ElMessageBox.confirm(message, "警告", {
    confirmButtonText: "确定",
    cancelButtonText: "取消",
    type: "warning",
  });
}

/** 批量删除确认 */
export async function confirmBatchDelete(count: number, names?: string[]): Promise<void> {
  const detail = names?.length
    ? `（${names.slice(0, 5).join("、")}${names.length > 5 ? `…等${count}条` : ""}）`
    : "";
  await ElMessageBox.confirm(`确定删除选中的 ${count} 条数据吗？${detail}`, "批量删除", {
    confirmButtonText: "确定",
    cancelButtonText: "取消",
    type: "warning",
  });
}

/** 状态切换确认 */
export async function confirmToggleStatus(value: "enable" | "disable"): Promise<void> {
  await ElMessageBox.confirm(`确认${value === "enable" ? "启用" : "停用"}该项数据?`, "警告", {
    confirmButtonText: "确定",
    cancelButtonText: "取消",
    type: "warning",
  });
}

/** 通用确认 */
export async function confirmAction(message: string, title = "警告"): Promise<void> {
  await ElMessageBox.confirm(message, title, {
    confirmButtonText: "确定",
    cancelButtonText: "取消",
    type: "warning",
  });
}

/** 输入确认选项 */
export interface PromptActionOptions {
  inputType?: "text" | "textarea" | "password" | "number";
  inputPattern?: RegExp;
  inputErrorMessage?: string;
  inputPlaceholder?: string;
  inputValue?: string;
  confirmButtonText?: string;
  cancelButtonText?: string;
  draggable?: boolean;
}

/** 输入确认，返回用户输入内容；取消时 reject("cancel") */
export async function promptAction(
  message: string,
  title = "请输入",
  options: PromptActionOptions = {}
): Promise<string> {
  const { value } = await ElMessageBox.prompt(message, title, {
    confirmButtonText: options.confirmButtonText ?? "确定",
    cancelButtonText: options.cancelButtonText ?? "取消",
    inputType: options.inputType,
    inputPattern: options.inputPattern,
    inputErrorMessage: options.inputErrorMessage,
    inputPlaceholder: options.inputPlaceholder,
    inputValue: options.inputValue,
    draggable: options.draggable,
  });
  return value;
}
