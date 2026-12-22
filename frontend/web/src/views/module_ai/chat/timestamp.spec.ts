import { describe, expect, it, vi } from "vitest";
import { toChatTimestamp } from "./timestamp";

describe("toChatTimestamp", () => {
  it("keeps millisecond timestamps unchanged", () => {
    expect(toChatTimestamp(1_766_400_000_000)).toBe(1_766_400_000_000);
  });

  it("converts second timestamps to milliseconds", () => {
    expect(toChatTimestamp(1_766_400_000)).toBe(1_766_400_000_000);
  });

  it("falls back to now for missing or invalid values", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-22T12:00:00Z"));
    expect(toChatTimestamp()).toBe(Date.now());
    expect(toChatTimestamp(null)).toBe(Date.now());
    expect(toChatTimestamp(0)).toBe(Date.now());
    expect(toChatTimestamp(Number.NaN)).toBe(Date.now());
    vi.useRealTimers();
  });
});
