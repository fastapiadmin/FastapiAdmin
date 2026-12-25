import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import i18n, { getDefaultLanguage, setI18nLocale } from "@/locales";
import { LanguageEnum } from "@/enums/appEnum";

describe("header language switcher & locale persistence", () => {
  beforeEach(() => {
    localStorage.clear();
    setI18nLocale(LanguageEnum.ZH);
  });

  afterEach(() => {
    localStorage.clear();
    setI18nLocale(LanguageEnum.ZH);
  });

  it("wraps ElDropdown inside ElTooltip instead of nesting ElTooltip inside ElDropdown", () => {
    const headerBarPath = resolve(__dirname, "../layouts/fa-header-bar/index.vue");
    const source = readFileSync(headerBarPath, "utf-8");

    expect(source).not.toMatch(/<ElDropdown[^>]*>\s*<ElTooltip/);
    expect(source).toMatch(/<ElDropdown[\s\S]*?@command="changeLanguage"[\s\S]*?<span[^>]*>\s*<FaIconButton/);
  });

  it("restores persisted user.language from Pinia user key before legacy keys", () => {
    localStorage.setItem("user", JSON.stringify({ language: "en" }));
    expect(getDefaultLanguage()).toBe(LanguageEnum.EN);

    localStorage.setItem("user", JSON.stringify({ language: "unknown" }));
    expect(getDefaultLanguage()).toBe(LanguageEnum.ZH);
  });

  it("updates vue-i18n locale and document lang attribute via setI18nLocale", () => {
    setI18nLocale(LanguageEnum.EN);
    const current =
      typeof i18n.global.locale === "string" ? i18n.global.locale : i18n.global.locale.value;
    expect(current).toBe(LanguageEnum.EN);
    expect(document.documentElement.lang).toBe("en");

    setI18nLocale(LanguageEnum.ZH);
    expect(document.documentElement.lang).toBe("zh-CN");
  });
});
