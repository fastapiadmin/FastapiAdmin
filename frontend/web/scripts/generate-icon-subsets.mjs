#!/usr/bin/env node
/**
 * 生成源码实际使用的 Iconify 图标子集。
 *
 * 扫描 Web 源码、后端种子与迁移中的 `ri:` / `line-md:` / `svg-spinners:` 字面量，
 * 只保留被引用的图标，输出到 src/plugins/iconify-subset.ts。
 * 运行时如果出现未收录的图标，plugins/iconify.ts 会回退加载完整图标集。
 *
 * 用法：node scripts/generate-icon-subsets.mjs
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const webRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const repoRoot = path.resolve(webRoot, "../..");
const sourceRoots = [
  path.join(webRoot, "src"),
  path.join(repoRoot, "backend/app"),
  path.join(repoRoot, "backend/sql"),
];
const iconRoot = path.join(webRoot, "node_modules/@iconify-json");
const outputFile = path.join(webRoot, "src/plugins/iconify-subset.ts");
const PREFIXES = ["ri", "line-md", "svg-spinners"];
const SOURCE_EXTENSIONS = new Set([".vue", ".ts", ".tsx", ".js", ".mjs", ".json", ".py", ".sql"]);
const ICON_PATTERN = new RegExp(`\\b(${PREFIXES.join("|")}):([a-z0-9-]+)`, "g");
const SKIPPED_DIRS = new Set(["node_modules", "__pycache__", ".git", "dist"]);

/** @returns {string[]} */
function collectSourceFiles(dir) {
  if (!fs.existsSync(dir)) return [];
  const files = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const fullPath = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (!SKIPPED_DIRS.has(entry.name)) files.push(...collectSourceFiles(fullPath));
    } else if (SOURCE_EXTENSIONS.has(path.extname(entry.name))) {
      files.push(fullPath);
    }
  }
  return files;
}

const usedIcons = new Map(PREFIXES.map((prefix) => [prefix, new Set()]));
for (const file of sourceRoots.flatMap(collectSourceFiles)) {
  const text = fs.readFileSync(file, "utf8");
  for (const match of text.matchAll(ICON_PATTERN)) {
    usedIcons.get(match[1]).add(match[2]);
  }
}

const subsetData = {};
const missingIcons = [];
for (const prefix of PREFIXES) {
  const full = JSON.parse(fs.readFileSync(path.join(iconRoot, prefix, "icons.json"), "utf8"));
  const subset = { prefix, icons: {}, aliases: {}, width: full.width, height: full.height };

  for (const name of [...usedIcons.get(prefix)].sort()) {
    let current = name;
    let found = false;
    for (let depth = 0; depth < 16; depth += 1) {
      if (full.icons?.[current]) {
        subset.icons[current] = full.icons[current];
        found = true;
        break;
      }
      const alias = full.aliases?.[current];
      if (!alias?.parent) break;
      subset.aliases[current] = alias;
      current = alias.parent;
    }
    if (!found) missingIcons.push(`${prefix}:${name}`);
  }

  if (Object.keys(subset.aliases).length === 0) delete subset.aliases;
  subsetData[prefix] = subset;
}

const lines = [
  'import type { IconifyJSON } from "@iconify/vue/offline";',
  "",
  "// 此文件由 scripts/generate-icon-subsets.mjs 自动生成，请勿手动修改。",
  "// 仅包含源码中实际引用的图标；未收录的图标会由 plugins/iconify.ts 按需回退加载完整图标集。",
  "const iconifySubset: Record<string, IconifyJSON> = " + JSON.stringify(subsetData, null, 2) + ";",
  "",
  "export default iconifySubset;",
  "",
];
fs.writeFileSync(outputFile, lines.join("\n"));

const totals = PREFIXES.map(
  (prefix) => `${prefix}=${Object.keys(subsetData[prefix].icons).length}`
);
console.log(
  `iconify subset generated: ${totals.join(", ")} -> ${path.relative(webRoot, outputFile)}`
);
if (missingIcons.length > 0) {
  console.warn(`skipped unknown icons (${missingIcons.length}): ${missingIcons.join(", ")}`);
}
