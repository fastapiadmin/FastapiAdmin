/**
 * 国际化配置
 *
 * 基于 vue-i18n 实现的多语言国际化解决方案。
 * 支持中文和英文切换，自动从本地存储恢复用户的语言偏好。
 *
 * ## 主要功能
 *
 * - 多语言支持 - 支持中文（简体）和英文两种语言
 * - 语言切换 - 运行时动态切换语言，无需刷新页面
 * - 持久化存储 - 自动保存和恢复用户的语言偏好
 * - 全局注入 - 在任何组件中都可以使用 $t 函数进行翻译
 * - 类型安全 - 提供 TypeScript 类型支持
 *
 * ## 支持的语言
 *
 * - zh: 简体中文
 * - en: English
 *
 * @module locales
 * @author FastapiAdmin Team
 */

import { LanguageEnum } from "@/enums/appEnum";
import { createI18n } from "vue-i18n";
import type { I18n, I18nOptions } from "vue-i18n";
import type { App } from "vue";
import { getSystemStorage, StorageKeyManager } from "@utils/storage";

// 同步导入语言文件
import enMessages from "./langs/en.json";
import zhMessages from "./langs/zh.json";

/**
 * 存储键管理器实例
 */
const storageKeyManager = new StorageKeyManager();

/**
 * 语言消息对象
 */
const messages = {
  [LanguageEnum.EN]: enMessages,
  [LanguageEnum.ZH]: zhMessages,
};

/**
 * 语言选项列表
 * 用于语言切换下拉框
 */
export const languageOptions = [
  { value: LanguageEnum.ZH, label: "简体中文" },
  { value: LanguageEnum.EN, label: "English" },
];

/**
 * 校验语言值是否合法
 */
const isValidLanguage = (value: unknown): value is LanguageEnum =>
  typeof value === "string" && Object.values(LanguageEnum).includes(value as LanguageEnum);

/**
 * 同步 <html lang> 属性
 */
export const syncDocumentLang = (lang: LanguageEnum): void => {
  if (typeof document !== "undefined" && document.documentElement) {
    document.documentElement.lang = lang === LanguageEnum.EN ? "en" : "zh-CN";
  }
};

/**
 * 从存储中获取语言设置
 * 优先读取 Pinia user store 持久化键 `user`，再兼容旧版版本化存储键与系统存储
 * @returns 语言设置，如果获取失败则返回默认语言
 */
export const getDefaultLanguage = (): LanguageEnum => {
  if (typeof localStorage === "undefined") {
    return LanguageEnum.ZH;
  }

  // 1. 优先读取 Pinia user store 当前持久化键 ("user")
  try {
    const persistedUser = localStorage.getItem("user");
    if (persistedUser) {
      const { language } = JSON.parse(persistedUser);
      if (isValidLanguage(language)) {
        return language;
      }
    }
  } catch (error) {
    console.warn("[i18n] 从用户存储获取语言设置失败:", error);
  }

  // 2. 兼容读取版本化存储键 (sys-v{ver}-user)
  try {
    const storageKey = storageKeyManager.getStorageKey("user");
    const userStore = localStorage.getItem(storageKey);

    if (userStore) {
      const { language } = JSON.parse(userStore);
      if (isValidLanguage(language)) {
        return language;
      }
    }
  } catch (error) {
    console.warn("[i18n] 从版本化存储获取语言设置失败:", error);
  }

  // 3. 兼容读取旧系统存储对象
  try {
    const sys = getSystemStorage() as { user?: { language?: string } } | null;
    const lang = sys?.user?.language;
    if (isValidLanguage(lang)) {
      return lang;
    }
  } catch (error) {
    console.warn("[i18n] 从系统存储获取语言设置失败:", error);
  }

  // 返回默认语言
  console.debug("[i18n] 使用默认语言:", LanguageEnum.ZH);
  return LanguageEnum.ZH;
};

const initialLanguage = getDefaultLanguage();
syncDocumentLang(initialLanguage);

/**
 * i18n 配置选项
 */
const i18nOptions: I18nOptions = {
  locale: initialLanguage,
  legacy: false,
  globalInjection: true,
  fallbackLocale: LanguageEnum.ZH,
  messages,
};

/**
 * i18n 实例
 */
const i18n: I18n = createI18n(i18nOptions);

/**
 * 统一更新 vue-i18n 语言并同步 <html lang>
 */
export const setI18nLocale = (lang: LanguageEnum): void => {
  const next = isValidLanguage(lang) ? lang : LanguageEnum.ZH;
  const globalLocale = i18n.global.locale as { value: string } | string;
  if (typeof globalLocale === "object" && globalLocale !== null && "value" in globalLocale) {
    globalLocale.value = next;
  } else {
    (i18n.global as unknown as { locale: string }).locale = next;
  }
  syncDocumentLang(next);
};

/**
 * 翻译函数类型
 */
interface Translation {
  (key: string): string;
}

/**
 * 全局翻译函数
 * 可在任何地方使用，无需导入 useI18n
 */
export const $t = i18n.global.t as Translation;

export default i18n;

/**
 * 初始化 i18n（由 `initPlugins` / `main` 注册）
 * @param app Vue 应用实例
 */
export function initI18n(app: App<Element>) {
  app.use(i18n);
}
