/**
 * 演示账号入口开关。
 *
 * 仅在开发与演示构建中开启；正式生产构建必须保持关闭。
 */
export function isDemoLoginEnabled(): boolean {
  return import.meta.env.VITE_APP_SHOW_DEMO_LOGIN === "true";
}
