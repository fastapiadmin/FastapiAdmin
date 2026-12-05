#!/usr/bin/env node
/**
 * 页面层样式边界检查：
 * - 业务页面（src/views）禁止 :deep(...) 和 !important
 * - 禁止静态固定内联宽高（动态绑定 :style 不受影响）
 *
 * 组件层/布局层允许对第三方内部结构做受控适配，不在此脚本范围内。
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";

const ROOT = new URL("../", import.meta.url).pathname;
const VIEWS = join(ROOT, "src/views");

function walk(dir) {
  const out = [];
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) out.push(...walk(path));
    else if (path.endsWith(".vue")) out.push(path);
  }
  return out;
}

const violations = [];

for (const file of walk(VIEWS)) {
  const source = readFileSync(file, "utf8");
  const rel = relative(ROOT, file);

  const deepMatches = source.matchAll(/:deep\(/g);
  for (const match of deepMatches) {
    const line = source.slice(0, match.index).split("\n").length;
    violations.push(`${rel}:${line}  页面层禁止 :deep()`);
  }

  const importantMatches = source.matchAll(/!important/g);
  for (const match of importantMatches) {
    const line = source.slice(0, match.index).split("\n").length;
    violations.push(`${rel}:${line}  页面层禁止 !important`);
  }

  const staticSize = /style="[^"]*(?:width|height)\s*:\s*\d+px/g;
  for (const match of source.matchAll(staticSize)) {
    const line = source.slice(0, match.index).split("\n").length;
    violations.push(`${rel}:${line}  页面层禁止静态固定内联宽高`);
  }
}

if (violations.length) {
  console.error("页面层样式边界检查失败：\n");
  console.error(violations.join("\n"));
  process.exit(1);
}

console.log("页面层样式边界检查通过：0 处 :deep / !important / 静态固定内联尺寸");
