#!/usr/bin/env node
/**
 * 无依赖的 skills/ 布局校验（对齐全行业通用的 Agent Skills 约定）：
 * - skills/<name>/SKILL.md 一层布局，frontmatter 含 name + description
 * - name 必须等于目录名、小写字母数字连字符、唯一
 * - 不允许嵌套的 SKILL.md（编辑器只扫 skills/<name>/SKILL.md）
 * - 各编辑器入口（仓库根 .codex/skills 等）必须是指向 ../skills 的软链接
 * - 根目录 AGENTS.md 是通用 AI 入口并指向核心技能，CLAUDE.md 只通过 @AGENTS.md 导入
 *
 * 用法：node scripts/validate-skills.mjs
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const skillsDir = path.join(root, "skills");
const errors = [];

/** 各编辑器的项目级 skills 入口（相对仓库根） */
const EDITOR_ENTRIES = [
  ".agents/skills",
  ".claude/skills",
  ".codebuddy/skills",
  ".codex/skills",
  ".cursor/skills",
  ".github/skills",
  ".trae/skills",
  ".workbuddy/skills",
];

const NAME_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

function fail(text) {
  errors.push(text);
}

function parseFrontmatter(text, file) {
  const match = /^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/.exec(text);
  if (!match) {
    fail(`${file}: 缺少 YAML frontmatter（文件必须以 --- 开头）`);
    return null;
  }
  const data = {};
  for (const line of match[1].split(/\r?\n/)) {
    const kv = /^([A-Za-z0-9_-]+):\s*(.*)$/.exec(line);
    if (!kv) continue;
    data[kv[1]] = kv[2].trim().replace(/^["']|["']$/g, "");
  }
  return data;
}

function collectSkillFiles(dir, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) collectSkillFiles(full, out);
    else if (entry.name.toLowerCase() === "skill.md") out.push(full);
  }
  return out;
}

if (!fs.existsSync(skillsDir)) {
  fail("缺少 skills/ 目录");
}

const seen = new Map();
const dirs = fs
  .readdirSync(skillsDir, { withFileTypes: true })
  .filter((entry) => entry.isDirectory() && !entry.name.startsWith("."))
  .map((entry) => entry.name)
  .sort();

for (const name of dirs) {
  const rel = `skills/${name}/SKILL.md`;
  const skillFile = path.join(skillsDir, name, "SKILL.md");
  if (!fs.existsSync(skillFile)) {
    fail(`skills/${name}/: 缺少 SKILL.md`);
    continue;
  }
  const data = parseFrontmatter(fs.readFileSync(skillFile, "utf8"), rel);
  if (!data) continue;

  if (!NAME_PATTERN.test(name) || name.length > 64) {
    fail(`${rel}: 目录名 ${name} 不符合小写字母数字连字符（≤64）`);
  }
  if (!data.name) fail(`${rel}: frontmatter 缺少 name`);
  else if (data.name !== name) fail(`${rel}: frontmatter name "${data.name}" 与目录名 "${name}" 不一致`);
  if (!data.description) fail(`${rel}: frontmatter 缺少 description`);
  else if (data.description.length > 1024) fail(`${rel}: description 超过 1024 字符`);

  if (seen.has(name)) fail(`${rel}: 技能名 "${name}" 与 ${seen.get(name)} 重复`);
  else seen.set(name, rel);
}

// 只允许一层：skills/<name>/SKILL.md
for (const file of collectSkillFiles(skillsDir)) {
  const rel = path.relative(skillsDir, file).split(path.sep);
  if (rel.length !== 2) {
    fail(
      `skills/${rel.join("/")}: 嵌套的 SKILL.md（编辑器只扫描 skills/<name>/SKILL.md，请将其扁平化到 skills/ 下）`,
    );
  }
}

// 编辑器入口软链接必须存在且指向 ../skills
for (const entry of EDITOR_ENTRIES) {
  const full = path.join(root, entry);
  if (!fs.existsSync(full)) {
    fail(`${entry}: 缺少编辑器入口软链接（应指向 ../skills）`);
    continue;
  }
  const stat = fs.lstatSync(full);
  if (!stat.isSymbolicLink()) {
    fail(`${entry}: 应为指向 ../skills 的软链接（不要复制目录）`);
    continue;
  }
  if (fs.readlinkSync(full) !== "../skills") {
    fail(`${entry}: 软链接目标应为 ../skills，实际为 ${fs.readlinkSync(full)}`);
  }
  if (fs.realpathSync(full) !== fs.realpathSync(skillsDir)) {
    fail(`${entry}: 未解析到仓库 skills/ 目录`);
  }
}

// 根目录 AI 入口：AGENTS.md 是所有编辑器 AI 的通用入口，必须指向核心开发技能；
// CLAUDE.md 只通过 @AGENTS.md 导入，内容只有一份。
const agentsFile = path.join(root, "AGENTS.md");
if (!fs.existsSync(agentsFile)) {
  fail("AGENTS.md: 缺少根目录 AI 入口文件（各编辑器 AI 先读它）");
} else {
  const agents = fs.readFileSync(agentsFile, "utf8");
  for (const required of ["skills/fastapiadmin-dev/SKILL.md", "skills/fastapiadmin-dev/references/AI-QUICKSTART.md"]) {
    if (!agents.includes(required)) fail(`AGENTS.md: 缺少入口链接 ${required}`);
  }
}
const claudeFile = path.join(root, "CLAUDE.md");
if (!fs.existsSync(claudeFile)) {
  fail("CLAUDE.md: 缺少指向 AGENTS.md 的导入文件");
} else if (!fs.readFileSync(claudeFile, "utf8").includes("@AGENTS.md")) {
  fail("CLAUDE.md: 应包含 @AGENTS.md 引用（复用唯一入口）");
}

if (errors.length) {
  console.error("skills/ 布局验证失败：");
  for (const error of errors) console.error(`- ${error}`);
  process.exit(1);
}

console.log(
  `skills/ 布局验证通过：${dirs.length} 个技能（skills/<name>/SKILL.md），${EDITOR_ENTRIES.length} 个编辑器入口，根入口 AGENTS.md / CLAUDE.md`,
);
