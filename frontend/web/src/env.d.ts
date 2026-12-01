/// <reference types="vite/client" />
/// <reference types="element-plus/global" />

// https://cn.vitejs.dev/guide/env-and-mode

// TypeScript 类型提示都为 string： https://github.com/vitejs/vite/issues/6930
interface ImportMetaEnv {
  /** 环境标识 */

  /** 项目名称 */
  VITE_APP_TITLE: string;

  /** API 请求基础路径 */

  /** 开发环境代理目标地址 */
  VITE_API_BASE_URL: string;

  /** 代理前缀 */
  VITE_APP_BASE_API: string;

  /** 开发服务器端口 */
  VITE_PORT: number;

  /** 网络请求超时时间（毫秒） */
  VITE_API_TIMEOUT: number;

  /** WebSocket/SSE 可选端点；留空自动同源 */
  VITE_APP_WS_ENDPOINT?: string;

  /** 登录页演示账号快捷选择（构建期开关） */
  VITE_APP_SHOW_DEMO_LOGIN: string;

  /** 顶栏系统设置面板（构建期开关） */
  VITE_APP_SHOW_SETTINGS_PANEL: string;

  /** 应用部署基础路径 */
  VITE_BASE_URL: string;

  /** 权限模式 */
  VITE_ACCESS_MODE: string;

  /** 跨域请求是否携带 Cookie */
  VITE_WITH_CREDENTIALS: string;

  /** 是否在控制台输出路由信息 */
  VITE_OPEN_ROUTE_INFO: string;

  /** 锁屏加密密钥 */
  VITE_LOCK_ENCRYPT_KEY: string;

  /** 是否删除控制台输出 */

  /** 应用版本号 */
  VITE_VERSION: string;
}

// Vite 环境变量类型提示
interface ImportMeta {
  readonly env: ImportMetaEnv;
}

// 平台的名称、版本、运行所需的`node`版本、依赖、构建时间的类型提示
declare const __APP_INFO__: {
  pkg: {
    name: string;
    version: string;
    engines: {
      node: string;
    };
    dependencies: Record<string, string>;
    devDependencies: Record<string, string>;
  };
  buildTimestamp: number;
};

// 进度条类型提示
declare module "nprogress";

// 加密类型提示
declare module "crypto-js";

// 图片裁剪类型提示
declare module "vue-img-cutter";

// 文件保存类型提示
declare module "file-saver";

// 二维码类型提示
declare module "qrcode.vue" {
  export type Level = "L" | "M" | "Q" | "H";
  export type RenderAs = "canvas" | "svg";
  export type GradientType = "linear" | "radial";
  export interface ImageSettings {
    src: string;
    height: number;
    width: number;
    excavate: boolean;
  }
  export interface QRCodeProps {
    value: string;
    size?: number;
    level?: Level;
    background?: string;
    foreground?: string;
    renderAs?: RenderAs;
  }
  const QrcodeVue: any;
  export default QrcodeVue;
}
