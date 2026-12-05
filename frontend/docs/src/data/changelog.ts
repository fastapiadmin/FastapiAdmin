/**
 * Changelog 数据 — 唯一结构化数据源：./changelog.json
 *
 * 根 CHANGELOG.md、系统版本管理种子 backend/sql/sys_version.json 均由
 * `node scripts/sync-changelog.mjs` 从同一份 JSON 生成，禁止三处各写一份。
 */
import raw from './changelog.json'

export interface ChangelogVersion {
  version: string
  date: string
  title?: string
  description?: string
  features: string[]
  improvements: string[]
  fixes: string[]
}

export const versions = raw as ChangelogVersion[]
