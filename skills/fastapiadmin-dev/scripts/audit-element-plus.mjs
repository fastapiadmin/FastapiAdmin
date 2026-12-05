#!/usr/bin/env node
/**
 * Element Plus 组件台账
 *
 * 从 element-plus 的公开导出提取组件清单，再扫描 frontend/web/src 的模板使用情况。
 * 用法：node skills/fastapiadmin-dev/scripts/audit-element-plus.mjs [--json]
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");
const web = path.join(root, "frontend/web");
const source = path.join(web, "src");
const globalTypes = path.join(web, "node_modules/element-plus/global.d.ts");

if (!fs.existsSync(globalTypes)) {
  console.error("找不到 element-plus，请先在 frontend/web 安装依赖");
  process.exit(1);
}

// 只读取 Element Plus 官方 GlobalComponents 清单，避免把 Props/Context 类型当成组件。
const text = fs.readFileSync(globalTypes, "utf8");
const block = text.slice(text.indexOf("export interface GlobalComponents"), text.indexOf("interface ComponentCustomProperties"));
const components = [...new Set([...block.matchAll(/^\s*(El[A-Z][A-Za-z0-9]*):/gm)].map((m) => m[1]))]
  .sort((a, b) => a.localeCompare(b));

function walk(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) return walk(full);
    // 排除自动生成的全局组件声明，否则每个组件都会被误算成“已使用”。
    if (entry.name.endsWith(".d.ts")) return [];
    if (full.includes("/__tests__/") || /\.(spec|test)\.(ts|tsx)$/.test(entry.name)) return [];
    return /\.(vue|ts|tsx)$/.test(entry.name) ? [full] : [];
  });
}

const files = walk(source);
const fileText = new Map(files.map((file) => [file, fs.readFileSync(file, "utf8")]));
const rows = components.map((component) => {
  const tag = `<${component}`;
  const hits = new Set();
  let templateCount = 0;
  let codeCount = 0;
  for (const file of files) {
    const content = fileText.get(file);
    const templateMatches = content.match(new RegExp(tag + "\\b", "g"));
    const codeMatches = content.match(new RegExp("\\b" + component + "\\b", "g"));
    if (templateMatches || codeMatches) {
      hits.add(path.relative(web, file));
    }
    templateCount += templateMatches?.length ?? 0;
    codeCount += codeMatches?.length ?? 0;
  }
  return { component, templateCount, codeCount, count: templateCount || codeCount, files: [...hits] };
});

if (process.argv.includes("--json")) {
  process.stdout.write(JSON.stringify(rows, null, 2));
  process.exit(0);
}

const used = rows.filter((row) => row.count > 0);
const unused = rows.filter((row) => row.count === 0);
console.log(`# Element Plus 组件台账\n`);
console.log(`公开组件：${rows.length}，已使用：${used.length}，未使用：${unused.length}\n`);
console.log("| 组件 | 模板 | 代码引用 | 涉及文件 |");
console.log("| --- | ---: | ---: | --- |");
for (const row of used) {
  const filesText = row.files.length > 3 ? `${row.files.slice(0, 3).join("<br>")}<br>…` : row.files.join("<br>");
  console.log(`| ${row.component} | ${row.templateCount} | ${row.codeCount} | ${filesText || "-"} |`);
}
console.log(`\n## 未使用组件\n`);
console.log(unused.map((row) => row.component).join("、") || "无");
