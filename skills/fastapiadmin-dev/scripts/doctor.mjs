#!/usr/bin/env node
/**
 * Skill / 工程环境自检。
 * 用法：node skills/fastapiadmin-dev/scripts/doctor.mjs
 */
import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { spawnSync } from "node:child_process";

const root = resolve(import.meta.dirname, "../../..");
const required = [
  "backend",
  "frontend/web",
  "frontend/app",
  "frontend/docs",
  "docker",
  "skills/fastapiadmin-dev/SKILL.md",
  "skills/fastapiadmin-dev/references/AI-QUICKSTART.md",
];
const optional = [
  "backend/env/.env.dev",
  "frontend/web/package.json",
  "frontend/docs/package.json",
  "skills/fastapiadmin-dev/assets/tokens.json",
];

let failed = false;
const line = (ok, text) => console.log(`${ok ? "✅" : "❌"} ${text}`);

for (const path of required) {
  const ok = existsSync(resolve(root, path));
  line(ok, `目录/文件 ${path}`);
  if (!ok) failed = true;
}

for (const path of optional) {
  const ok = existsSync(resolve(root, path));
  console.log(`${ok ? "✅" : "⚠️"} 可选 ${path}${ok ? "" : "（缺失时按快速上手配置）"}`);
}

function command(name, args) {
  const result = spawnSync(name, args, { encoding: "utf8" });
  if (result.error || result.status !== 0) {
    console.log(`⚠️ 未检测到 ${name}${args.length ? " " + args.join(" ") : ""}`);
    return;
  }
  console.log(`✅ ${name} ${args.join(" ")} → ${result.stdout.trim().split("\n")[0]}`);
}

command("node", ["--version"]);
command("pnpm", ["--version"]);
command("uv", ["--version"]);
command("python3", ["--version"]);

if (failed) {
  console.error("\n自检失败：请检查仓库是否完整，或是否在错误的目录执行。");
  process.exit(1);
}
console.log("\n自检通过。下一步：阅读 skills/fastapiadmin-dev/references/AI-QUICKSTART.md。");
