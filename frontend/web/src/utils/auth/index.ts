/**
 * Auth 认证令牌管理。
 *
 * 注意：令牌存储直接操作 localStorage / sessionStorage，而非经过 @utils/storage 的
 * Storage 工具类。这是因为：
 * 1. 令牌使用固定键名（access_token / refresh_token），不需要版本化键名前缀
 * 2. rememberMe 机制需要在两端（localStorage / sessionStorage）间切换
 * 3. 令牌值已是字符串，无需 JSON 序列化/反序列化
 *
 * @module Auth
 */

const AUTH_KEYS = {
  ACCESS_TOKEN: "access_token",
  REFRESH_TOKEN: "refresh_token",
  REMEMBER_ME: "remember_me",
  HAS_SESSION: "fa_has_session",
} as const;

/**
 * Access Token 只驻留内存，避免 XSS 从 localStorage 直接读取。
 * Refresh Token 由后端写入 HttpOnly Cookie，前端完全接触不到。
 */
let accessToken = "";

export class Auth {
  static isLoggedIn(): boolean {
    return !!accessToken;
  }

  /** 当前标签页是否曾登录，用于刷新后静默续期。 */
  static hasSession(): boolean {
    return localStorage.getItem(AUTH_KEYS.HAS_SESSION) === "true";
  }

  static getAccessToken(): string {
    return accessToken;
  }

  /** 兼容旧调用；Web 端 refresh token 不再落 localStorage。 */
  static getRefreshToken(): string {
    return "";
  }

  static setTokens(accessTokenValue: string, _refreshToken?: string, rememberMe = false): void {
    accessToken = accessTokenValue;
    localStorage.setItem(AUTH_KEYS.REMEMBER_ME, String(rememberMe));
    localStorage.setItem(AUTH_KEYS.HAS_SESSION, "true");
    // 清理升级前残留的 token 明文
    localStorage.removeItem(AUTH_KEYS.ACCESS_TOKEN);
    localStorage.removeItem(AUTH_KEYS.REFRESH_TOKEN);
    sessionStorage.removeItem(AUTH_KEYS.ACCESS_TOKEN);
    sessionStorage.removeItem(AUTH_KEYS.REFRESH_TOKEN);
  }

  static clearAuth(): void {
    accessToken = "";
    localStorage.removeItem(AUTH_KEYS.HAS_SESSION);
    localStorage.removeItem(AUTH_KEYS.ACCESS_TOKEN);
    localStorage.removeItem(AUTH_KEYS.REFRESH_TOKEN);
    sessionStorage.removeItem(AUTH_KEYS.ACCESS_TOKEN);
    sessionStorage.removeItem(AUTH_KEYS.REFRESH_TOKEN);
  }

  static getRememberMe(): boolean {
    return localStorage.getItem(AUTH_KEYS.REMEMBER_ME) === "true";
  }
}

export { AUTH_KEYS };

import { router } from "@/router";
import { useUserStore } from "@stores";
import { ElMessage } from "element-plus";
import type { OAuthProvider } from "@/api/module_system/auth";

/** 登录页跳转进行中，合并并发调用，避免重复通知与重复路由 */
let redirectToLoginInFlight: Promise<void> | null = null;

/**
 * 认证失效或需重新登录时跳转登录页：清空本地会话并带上 redirect。
 * 与 HTTP 拦截器、改密后重登等场景共用；并发只执行一次。
 */
export async function redirectToLogin(message: string = "请重新登录"): Promise<void> {
  if (redirectToLoginInFlight) return redirectToLoginInFlight;

  redirectToLoginInFlight = (async () => {
    try {
      // 使用 Message 统一走全局短时合并，避免与 401 错误提示/页面提示叠加
      ElMessage.warning(message);

      await useUserStore().resetAllState();

      const currentPath = router.currentRoute.value.fullPath;
      const redirectQuery = currentPath.startsWith("/login")
        ? ""
        : `?redirect=${encodeURIComponent(currentPath)}`;
      await router.push(`/login${redirectQuery}`);
    } catch (error: any) {
      ElMessage.error(error?.message ?? String(error));
    } finally {
      redirectToLoginInFlight = null;
    }
  })();

  return redirectToLoginInFlight;
}

// ── OAuth 第三方登录 ──

/** 构造后端 OAuth 入口地址；回调只回带 oauth=1，由 HttpOnly Cookie 恢复会话。 */
export function buildOAuthLoginUrl(provider: OAuthProvider): string {
  const base = (import.meta.env.VITE_APP_BASE_API || "/api/v1").replace(/\/$/, "");
  const basePath = (import.meta.env.BASE_URL || "/").replace(/\/$/, "");
  const redirectUri = `${window.location.origin}${basePath}/#/login`;
  return `${base}/system/auth/oauth/${provider}/login?redirect_uri=${encodeURIComponent(redirectUri)}`;
}

/** 整页跳转至后端 OAuth 入口（保留给需要全页跳转的场景）。 */
export function startOAuthLogin(provider: OAuthProvider): void {
  window.location.href = buildOAuthLoginUrl(provider);
}

/**
 * 以独立弹窗打开 OAuth 授权页。
 * 返回 null 表示浏览器拦截了弹窗，调用方应提示用户允许弹窗。
 */
export function openOAuthLoginPopup(provider: OAuthProvider): Window | null {
  // 各平台授权页的桌面布局宽度差异很大：Gitee/GitHub 是双栏宽页，
  // 微信扫码/QQ 是窄页。按渠道给尺寸，避免把页面裁成半截。
  const sizes: Record<OAuthProvider, { width: number; height: number }> = {
    github: { width: 900, height: 720 },
    gitee: { width: 1000, height: 780 },
    wechat: { width: 900, height: 720 },
    qq: { width: 900, height: 720 },
  };
  const preferred = sizes[provider];
  // 小屏幕下留出窗口边缘，避免超出可视区域。
  const width = Math.min(preferred.width, Math.max(480, window.screen.availWidth - 40));
  const height = Math.min(preferred.height, Math.max(600, window.screen.availHeight - 40));
  // 按屏幕可用区域居中，而不是相对当前浏览器窗口偏移。
  const screen = window.screen as Screen & { availLeft?: number; availTop?: number };
  const left = Math.max(
    0,
    Math.round((screen.availLeft ?? 0) + (screen.availWidth - width) / 2)
  );
  const top = Math.max(
    0,
    Math.round((screen.availTop ?? 0) + (screen.availHeight - height) / 2)
  );
  const popup = window.open(
    buildOAuthLoginUrl(provider),
    "fa-oauth-login",
    `popup=yes,width=${width},height=${height},left=${left},top=${top},resizable=yes,scrollbars=yes`
  );
  // 个别浏览器会忽略 window.open 的 top/left；打开后立即纠正一次。
  if (popup) {
    try {
      popup.moveTo(left, top);
      popup.resizeTo(width, height);
      popup.focus();
    } catch {
      // 跨域/浏览器限制下忽略，至少 features 已带坐标
    }
  }
  return popup;
}
