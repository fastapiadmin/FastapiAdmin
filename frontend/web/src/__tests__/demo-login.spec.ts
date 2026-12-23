import { afterEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { isDemoLoginEnabled } from "@/utils/demo-login";

describe("demo login gate", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("enables demo login for the literal true flag", () => {
    vi.stubEnv("VITE_APP_SHOW_DEMO_LOGIN", "true");
    expect(isDemoLoginEnabled()).toBe(true);
  });

  it.each(["false", "", "1", "TRUE"])("keeps demo login disabled for %j", (value) => {
    vi.stubEnv("VITE_APP_SHOW_DEMO_LOGIN", value);
    expect(isDemoLoginEnabled()).toBe(false);
  });
});

describe("production demo login entry", () => {
  it("enables the quick account selector for the production demo deployment", () => {
    const demoEnv = readFileSync(resolve(process.cwd(), ".env.demo"), "utf-8");
    const deployScript = readFileSync(resolve(process.cwd(), "../../deploy.sh"), "utf-8");
    const webBuildCommands = deployScript.match(/pnpm run build:(?:prod|demo)/g) ?? [];

    expect(demoEnv).toMatch(/^VITE_APP_SHOW_DEMO_LOGIN\s*=\s*true\s*$/m);
    expect(webBuildCommands.length).toBeGreaterThan(0);
    expect(webBuildCommands.every((command) => command === "pnpm run build:demo")).toBe(true);
  });
});
