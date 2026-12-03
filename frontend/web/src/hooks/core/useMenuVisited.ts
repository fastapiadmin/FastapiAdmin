import { ref } from "vue";
import { useUserStore } from "@stores";
import { safeGet, safeGetJSON, safeKeys, safeRemove, safeSet } from "@/utils/storage/safe";

/** 菜单访问状态：按用户隔离，一个对象 key，兼容旧平铺 key。 */
const BASE_KEY = "fa:v1:menu-visited";
const LEGACY_PREFIX = "fa:menu-visited:";
const VERSION = 1;

type VisitedMap = Record<string, number>;
const visited = ref<VisitedMap>({});
let loadedKey = "";

function currentUserSuffix(): string {
  const userId = useUserStore().basicInfo?.id;
  return userId ? `:${userId}` : "";
}

function currentKey(): string {
  return `${BASE_KEY}${currentUserSuffix()}`;
}

function readStore(key: string): VisitedMap | null {
  const raw = safeGetJSON<{ version?: number; visited?: VisitedMap } | null>(key, null);
  if (!raw || raw.version !== VERSION || !raw.visited) return null;
  return raw.visited;
}

function writeStore(key: string): void {
  safeSet(key, JSON.stringify({ version: VERSION, visited: visited.value }));
}

/** 首次读取当前用户状态，并迁移旧版逐路径 key。 */
function ensureLoaded(): void {
  const key = currentKey();
  if (loadedKey === key) return;
  loadedKey = key;
  visited.value = readStore(key) ?? {};

  // 旧版：fa:menu-visited:/system/user
  for (const legacy of safeKeys()) {
    if (!legacy.startsWith(LEGACY_PREFIX)) continue;
    if (safeGet(legacy) !== "1") continue;
    const path = legacy.slice(LEGACY_PREFIX.length);
    if (path) visited.value[path] = Date.now();
    safeRemove(legacy);
  }
  writeStore(key);
}

function routeKeys(item: { name?: unknown; path?: string; meta?: { title?: string } }): string[] {
  return [...new Set([item.path, item.name, item.meta?.title].filter(Boolean).map(String))];
}

export function useMenuVisited() {
  function isVisited(item: { name?: unknown; path?: string; meta?: { title?: string } }): boolean {
    ensureLoaded();
    return routeKeys(item).some((key) => Boolean(visited.value[key]));
  }

  function markVisited(item: { name?: unknown; path?: string; meta?: { title?: string } }): void {
    ensureLoaded();
    const keys = routeKeys(item);
    if (!keys.length) return;
    for (const key of keys) visited.value[key] = Date.now();
    writeStore(currentKey());
  }

  return { isVisited, markVisited };
}
