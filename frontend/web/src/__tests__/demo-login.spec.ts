import { afterEach, describe, expect, it, vi } from "vitest";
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
