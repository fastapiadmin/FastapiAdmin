/** 切换账号成功后的一次性提示，跨整页刷新传递给新页面。 */
export const SWITCH_ACCOUNT_TOAST_KEY = "fa-switch-account-toast";

export function saveSwitchAccountToast(message: string): void {
  try {
    sessionStorage.setItem(SWITCH_ACCOUNT_TOAST_KEY, message);
  } catch {
    // 会话存储不可用时只是少一次成功提示，不影响账号切换
  }
}

export function consumeSwitchAccountToast(): string {
  try {
    const message = sessionStorage.getItem(SWITCH_ACCOUNT_TOAST_KEY) || "";
    sessionStorage.removeItem(SWITCH_ACCOUNT_TOAST_KEY);
    return message;
  } catch {
    return "";
  }
}

/**
 * 整页刷新是切换账号的最后一步：清理内存状态，按新账号重新加载菜单与权限。
 * 单独导出便于单测替换。
 */
export function reloadSwitchAccountPage(): void {
  window.location.reload();
}
