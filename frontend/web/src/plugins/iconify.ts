/**
 * 本地注册 Iconify 图标集，实现离线显示（不再从 CDN 加载）
 *
 * 启动时只注册源码实际引用的图标子集；运行时如遇到子集外的图标，
 * 再按需加载对应的完整图标集兜底。
 */
import type { IconifyJSON } from "@iconify/vue/offline";
import { addCollection } from "@iconify/vue/offline";
import iconifySubset from "./iconify-subset";

type CollectionLoader = () => Promise<{ default: IconifyJSON }>;

const fullCollectionLoaders: Record<string, CollectionLoader> = {
  ri: () => import("@iconify-json/ri/icons.json"),
  "svg-spinners": () => import("@iconify-json/svg-spinners/icons.json"),
  "line-md": () => import("@iconify-json/line-md/icons.json"),
};

const registeredPrefixes = new Set<string>();
const fullLoadedPrefixes = new Set<string>();
const subsetIconNames = new Map<string, Set<string>>();
const pendingFullLoads = new Map<string, Promise<void>>();

function parseIconName(iconName: string): { prefix: string; name: string } | null {
  const normalized = iconName.split("?")[0] ?? "";
  const separator = normalized.indexOf(":");
  if (separator <= 0 || separator === normalized.length - 1) return null;
  return {
    prefix: normalized.slice(0, separator),
    name: normalized.slice(separator + 1),
  };
}

function registerSubset(prefix: string): void {
  if (registeredPrefixes.has(prefix)) return;
  registeredPrefixes.add(prefix);
  const subset = iconifySubset[prefix];
  if (!subset) return;
  try {
    addCollection(subset);
  } catch (error) {
    registeredPrefixes.delete(prefix);
    console.error(`[Iconify] 注册图标子集 ${prefix} 失败:`, error);
    return;
  }
  subsetIconNames.set(
    prefix,
    new Set([...Object.keys(subset.icons), ...Object.keys(subset.aliases ?? {})])
  );
}

function loadFullCollection(prefix: string): Promise<void> {
  if (fullLoadedPrefixes.has(prefix)) return Promise.resolve();
  const pending = pendingFullLoads.get(prefix);
  if (pending) return pending;

  const loader = fullCollectionLoaders[prefix];
  if (!loader) return Promise.resolve();

  const task = loader()
    .then(({ default: collection }) => {
      addCollection(collection);
      fullLoadedPrefixes.add(prefix);
    })
    .catch((error) => {
      console.error(`[Iconify] 加载图标集 ${prefix} 失败:`, error);
    })
    .finally(() => {
      pendingFullLoads.delete(prefix);
    });
  pendingFullLoads.set(prefix, task);
  return task;
}

/** 判断图标当前是否已注册（不触发异步加载） */
export function isIconReady(iconName: string): boolean {
  const parsed = parseIconName(iconName);
  if (!parsed) return false;
  const { prefix, name } = parsed;
  if (!fullCollectionLoaders[prefix]) return false;
  registerSubset(prefix);
  if (fullLoadedPrefixes.has(prefix)) return true;
  return subsetIconNames.get(prefix)?.has(name) ?? false;
}

/** 确认图标已经可用；子集未收录时再按需加载完整图标集 */
export async function ensureIcon(iconName: string): Promise<void> {
  const parsed = parseIconName(iconName);
  if (!parsed) return;
  const { prefix, name } = parsed;
  if (!fullCollectionLoaders[prefix]) return;
  registerSubset(prefix);
  if (fullLoadedPrefixes.has(prefix) || subsetIconNames.get(prefix)?.has(name)) return;
  await loadFullCollection(prefix);
}

/** 启动时只注册图标子集，不再加载完整图标集 */
export async function initIconifyAsync(): Promise<void> {
  for (const prefix of Object.keys(fullCollectionLoaders)) {
    registerSubset(prefix);
  }
}
