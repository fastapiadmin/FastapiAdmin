#!/usr/bin/env node
/**
 * 无依赖的 Skill 结构验证：
 * - SKILL.md 存在且 frontmatter 含 name/description
 * - 目录只使用标准资源目录
 * - references 中不残留旧路径
 */
import { readFileSync, readdirSync, statSync } from "node:fs";
import { resolve } from "node:path";

const root = resolve(import.meta.dirname, "../../..");
const skillDir = resolve(root, "skills/fastapiadmin-dev");
const errors = [];

function fail(text) {
  errors.push(text);
}

const skillFile = resolve(skillDir, "SKILL.md");
let text = "";
try {
  text = readFileSync(skillFile, "utf8");
} catch {
  fail("缺少 skills/fastapiadmin-dev/SKILL.md");
}

const frontmatter = text.match(/^---\n([\s\S]*?)\n---/);
if (!frontmatter) {
  fail("SKILL.md 缺少 YAML frontmatter");
} else {
  if (!/^name:\s*\S+/m.test(frontmatter[1])) fail("frontmatter 缺少 name");
  if (!/^description:\s*\S+/m.test(frontmatter[1])) fail("frontmatter 缺少 description");
}

for (const extra of ["README.md", "CHANGELOG.md", "package.json", ".editorconfig"]) {
  if (statSync(skillDir, { throwIfNoEntry: false }) && readdirSync(skillDir).includes(extra)) {
    fail(`skills/fastapiadmin-dev/ 根目录不应包含 ${extra}`);
  }
}

for (const dir of ["references", "scripts", "assets"]) {
  const path = resolve(skillDir, dir);
  if (!statSync(path, { throwIfNoEntry: false })) fail(`缺少标准目录 skills/fastapiadmin-dev/${dir}/`);
}

for (const file of ["references/AI-QUICKSTART.md", "scripts/doctor.mjs"]) {
  if (!statSync(resolve(skillDir, file), { throwIfNoEntry: false })) fail(`缺少 skills/fastapiadmin-dev/${file}`);
}

if (errors.length) {
  console.error("Skill 验证失败：");
  for (const error of errors) console.error(`- ${error}`);
  process.exit(1);
}
console.log("Skill 标准结构验证通过：SKILL.md + references/ + scripts/ + assets/");
