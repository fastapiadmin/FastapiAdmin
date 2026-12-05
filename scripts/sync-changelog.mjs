#!/usr/bin/env node
/**
 * 统一更新日志同步器。
 *
 * Canonical: frontend/docs/src/data/changelog.json
 * Outputs:
 *   - CHANGELOG.md
 *   - backend/sql/sys_version.json
 *
 * 使用方法：
 *   node scripts/sync-changelog.mjs --from-git   # 按真实 tag/commit 全量重建
 *   node scripts/sync-changelog.mjs              # 生成 CHANGELOG.md + sys_version.json
 *   node scripts/sync-changelog.mjs --check      # 校验派生产物是否一致
 */
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const canonicalPath = path.join(root, "frontend/docs/src/data/changelog.json");
const changelogPath = path.join(root, "CHANGELOG.md");
const seedPath = path.join(root, "backend/sql/sys_version.json");
const args = process.argv.slice(2);
const fromGit = args.includes("--from-git");

const sectionLabels = { features: "新增", improvements: "优化", fixes: "修复" };
const mdSections = { features: "### 新增", improvements: "### 优化", fixes: "### 修复" };

function gitLog(range) {
  const spec = range ? [range] : ["HEAD"];
  const raw = execFileSync(
    "git",
    ["log", "--no-merges", "--date=short", "--pretty=format:%h%x09%ad%x09%s%x00", ...spec],
    { cwd: root, encoding: "utf8" },
  );
  return raw
    .split("\x00")
    .map((record) => record.trim())
    .filter(Boolean)
    .map((record) => {
      const [hash, date, ...subjectParts] = record.split("\t");
      const subject = subjectParts.join(" ").replace(/\s+/g, " ").trim();
      return { hash, date, subject };
    })
    .filter((commit) => commit.hash && commit.date && commit.subject);
}

function categorize(commits) {
  const features = [];
  const fixes = [];
  const improvements = [];
  for (const c of commits) {
    const bullet = `\`${c.hash}\` ${c.subject}`;
    if (/^feat(?:\b|\()/.test(c.subject)) features.push(bullet);
    else if (/^(?:fix|revert)(?:\b|\()/i.test(c.subject)) fixes.push(bullet);
    else improvements.push(bullet);
  }
  return { features, fixes, improvements };
}

function release(version, date, range, title, commits) {
  return {
    version,
    date,
    title,
    description: range ? `git log ${range}，共 ${commits.length} 个提交` : `git log ${version}，共 ${commits.length} 个提交`,
    ...categorize(commits),
  };
}

function gitHistory() {
  const raw = execFileSync(
    "git",
    ["for-each-ref", "--sort=creatordate", "--format=%(refname:short)%09%(creatordate:short)%09%(contents:subject)", "refs/tags"],
    { cwd: root, encoding: "utf8" },
  ).trim();
  const allTags = raw
    ? raw.split("\n").map((line) => {
        const [name, date, subject] = line.split("\t");
        return { name, date, subject: subject || `${name} 版本更新` };
      })
    : [];
  // 重复 tag 只保留主标签，避免同一提交范围重复计入
  const skip = new Set(["V1.0", "v2.0"]);
  const tags = allTags.filter((tag) => !skip.has(tag.name));

  const releases = [];
  let previous = "";
  for (const tag of tags) {
    const range = previous ? `${previous}..${tag.name}` : tag.name;
    const commits = gitLog(range);
    if (commits.length) releases.push(release(tag.name, tag.date, range, tag.subject, commits));
    previous = tag.name;
  }
  const unreleased = gitLog(previous ? `${previous}..HEAD` : "HEAD");
  if (unreleased.length) {
    releases.push(release("Unreleased", unreleased[0].date, previous ? `${previous}..HEAD` : "", `${previous || "HEAD"} 之后的真实提交`, unreleased));
  }
  return releases.reverse();
}

function readVersions() {
  const data = JSON.parse(fs.readFileSync(canonicalPath, "utf8"));
  if (!Array.isArray(data) || data.length === 0) throw new Error("changelog.json 必须是非空数组");
  return data;
}

if (fromGit) {
  const generated = gitHistory();
  fs.writeFileSync(canonicalPath, JSON.stringify(generated, null, 2) + "\n");
  const total = generated.reduce((sum, item) => sum + item.features.length + item.fixes.length + item.improvements.length, 0);
  console.log(`✅ 已按真实 tag/commit 生成 ${generated.length} 个版本、${total} 个提交`);
}

const versions = readVersions();

function markdown() {
  const lines = [
    "# 更新日志",
    "",
    "记录 FastapiAdmin 的显著变更。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。",
    "",
    "> 本文件由 `frontend/docs/src/data/changelog.json` 生成；官网文档、系统版本管理种子共用同一数据源。",
    "> 修改后执行 `node scripts/sync-changelog.mjs`；从 git 重建执行 `node scripts/sync-changelog.mjs --from-git`。",
    "",
  ];
  for (const item of versions) {
    lines.push(`## [${item.version.replace(/^v/, "")}] - ${item.date}`);
    if (item.title) lines.push("", item.title);
    for (const key of ["features", "improvements", "fixes"]) {
      const items = item[key] || [];
      if (!items.length) continue;
      lines.push("", mdSections[key], ...items.map((x) => `- ${x}`));
    }
    lines.push("");
  }
  return lines.join("\n").trimEnd() + "\n";
}

function seed() {
  return versions.map((item, index) => {
    const content = ["features", "improvements", "fixes"]
      .filter((key) => (item[key] || []).length)
      .map((key) => `${sectionLabels[key]}\n${item[key].map((x) => `- ${x}`).join("\n")}`)
      .join("\n\n");
    return {
      version: item.version,
      title: item.title || `${item.version} 版本更新`,
      date: item.date,
      content,
      description: item.description || "工程、系统、官网统一更新日志",
      sort: index + 1,
      status: 1,
      require_re_login: item.version !== "Unreleased" && item.version === versions[0]?.version,
    };
  });
}

const outputs = [
  [changelogPath, markdown()],
  [seedPath, JSON.stringify(seed(), null, 2) + "\n"],
];

if (args.includes("--check")) {
  let failed = false;
  for (const [file, expected] of outputs) {
    const actual = fs.existsSync(file) ? fs.readFileSync(file, "utf8") : "";
    if (actual !== expected) {
      console.error(`❌ 未同步：${path.relative(root, file)}`);
      failed = true;
    }
  }
  if (failed) process.exit(1);
  console.log(`✅ 更新日志已同步（${versions.length} 个版本）`);
} else {
  for (const [file, content] of outputs) fs.writeFileSync(file, content);
  console.log(`✅ 已生成根 CHANGELOG.md 与 sys_version.json（${versions.length} 个版本）`);
}
