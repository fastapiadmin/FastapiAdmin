#!/usr/bin/env node
/**
 * 组件使用规则门禁（Element Plus API 优先）
 *
 * 检查：
 * - EP 组件 icon / prefix-icon / suffix-icon 不能传字符串
 * - 不写小写 <el-*> 标签
 * - ElLink 不使用旧布尔 underline
 * - EP 标签上的静态 style="width: 100%"
 *
 * 用法：node skills/fastapiadmin-dev/scripts/check-component-usage.mjs
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");
const source = path.join(root, "frontend/web/src");

function walk(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) return walk(full);
    if (full.includes("/__tests__/") || /\.(spec|test)\.(ts|tsx)$/.test(entry.name)) return [];
    return entry.name.endsWith(".vue") ? [full] : [];
  });
}

const files = walk(source);
const violations = [];
const tagPattern = /<El[A-Za-z0-9]+\b[\s\S]*?>/g;
const attrPattern = /([:@\w-]+)\s*=\s*"([^"]*)"/g;

for (const file of files) {
  const text = fs.readFileSync(file, "utf8");
  const relative = path.relative(root, file);
  const lines = text.split("\n");

  for (const [lineIndex, line] of lines.entries()) {
    if (/<el-[a-z]/.test(line)) {
      violations.push({ file: relative, line: lineIndex + 1, rule: "lowercase-tag", text: line.trim() });
    }
    if (/underline="false"|:underline="false"/.test(line)) {
      violations.push({ file: relative, line: lineIndex + 1, rule: "deprecated-underline", text: line.trim() });
    }
  }

  for (const match of text.matchAll(tagPattern)) {
    const tag = match[0];
    const line = text.slice(0, match.index).split("\n").length;
    for (const attr of tag.matchAll(attrPattern)) {
      const [, rawName, value] = attr;
      const name = rawName.startsWith(":") ? rawName.slice(1) : rawName;
      if (["icon", "prefix-icon", "suffix-icon"].includes(name) && !rawName.startsWith(":")) {
        violations.push({ file: relative, line, rule: "string-icon-prop", text: tag.replace(/\s+/g, " ").slice(0, 160) });
      }
      if (rawName === "style" && /(?:^|;)\s*width\s*:\s*100%/i.test(value)) {
        violations.push({ file: relative, line, rule: "static-width-style", text: tag.replace(/\s+/g, " ").slice(0, 160) });
      }
    }
  }
}

if (violations.length === 0) {
  console.log(`组件使用规则通过：${files.length} 个 Vue 文件，0 处违规`);
  process.exit(0);
}

console.error(`组件使用规则失败：${violations.length} 处`);
for (const item of violations) {
  console.error(`${item.file}:${item.line} [${item.rule}] ${item.text}`);
}
process.exit(1);
