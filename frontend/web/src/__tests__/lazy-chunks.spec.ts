import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it, vi } from "vitest";
import { isIconReady } from "@/plugins/iconify";
import { ComponentLoader } from "@/router/route-loader";

// route-loader 依赖 routes.ts 中的常量；直接导入会经过 locales → store → router 的启动链。
vi.mock("@/router/routes", () => ({
  IframeRouteManager: class {},
  IframeView: {},
  ROOT_LAYOUT_ROUTE_NAME: "Root",
  ROUTE_COMPONENT_LAYOUT: "Layout",
}));

describe("lazy chunks", () => {
  it("returns a loader for page components and layout", async () => {
    const loader = new ComponentLoader();
    const page = loader.load("exception/404/index");
    expect(typeof page).toBe("function");
    expect((await page()).default).toBeTruthy();
    expect(typeof loader.loadLayout()).toBe("function");
  });

  it("serves referenced icons from the generated subset", () => {
    expect(isIconReady("ri:play-circle-line")).toBe(true);
    expect(isIconReady("ri:missing-subset-icon")).toBe(false);
  });

  it("does not statically import heavy chart or editor modules from the plugin entry", () => {
    const source = readFileSync(path.resolve(process.cwd(), "src/plugins/index.ts"), "utf-8");
    expect(source).not.toMatch(/from\s+["']\.\/(?:echarts|codemirror|terminal)["']/);
    expect(source).not.toMatch(/export\s+\*\s+from\s+["']\.\/echarts["']/);
    expect(source).not.toMatch(/\binit(?:CodeMirror|Terminal)\b/);
  });
});
