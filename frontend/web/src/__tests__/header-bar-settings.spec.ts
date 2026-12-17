import { describe, expect, it } from "vitest";
import { headerBarConfig } from "@/config/modules/headerBar";

describe("header bar settings entry", () => {
  it("does not provide a visibility flag for the settings button", () => {
    expect("settings" in headerBarConfig).toBe(false);
  });
});
