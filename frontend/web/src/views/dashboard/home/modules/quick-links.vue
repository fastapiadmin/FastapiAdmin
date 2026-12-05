<template>
  <div class="fa-card p-4 h-[250px] flex flex-col">
    <div class="flex items-start justify-between gap-3">
      <div>
        <h4 class="flex items-center gap-2 text-sm font-semibold text-g-800">
          <span
            class="inline-flex size-6 shrink-0 items-center justify-center rounded-md bg-theme/10 text-theme"
          >
            <FaSvgIcon icon="ri:apps-2-line" />
          </span>
          快捷入口
        </h4>
        <p class="mt-1 text-xs text-g-500">标签页星标收藏后显示</p>
      </div>
    </div>

    <div
      v-if="visibleLinks.length"
      class="grid grid-cols-3 auto-rows-[44px] content-start gap-1.5 mt-3 flex-1 min-h-0 overflow-y-auto pr-1"
    >
      <button
        v-for="item in visibleLinks"
        :key="item.path"
        type="button"
        class="home-quick-link group flex items-center gap-1.5 min-w-0 h-11 p-1.5 text-left rounded-lg border border-transparent transition focus-visible:outline-none"
        :title="item.title"
        @click="go(item.path)"
      >
        <span
          class="flex items-center justify-center size-6 shrink-0 rounded-md bg-theme/10 text-theme"
        >
          <FaSvgIcon :icon="item.icon" class="text-xs" />
        </span>
        <span class="min-w-0 flex-1">
          <strong class="block truncate text-[10px] leading-4 font-medium text-g-800">{{
            item.title
          }}</strong>
          <small class="block truncate text-[8px] leading-3 text-g-500">{{
            item.description
          }}</small>
        </span>
      </button>
    </div>
    <FaEmptyState
      v-if="!visibleLinks.length"
      icon="ri:star-line"
      title="暂无快捷入口"
      description="将鼠标移到标签页，点击星标即可收藏"
      compact
      fill
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onScopeDispose, ref } from "vue";
import { useRouter } from "vue-router";
import { useMenuStore } from "@stores";
import { quickStartManager } from "@utils";
import type { AppRouteRecord } from "@/types/router";

defineOptions({ name: "HomeQuickLinks" });

const router = useRouter();
const menuStore = useMenuStore();
const favoriteLinks = ref(quickStartManager.getQuickLinks());

function syncFavorites(): void {
  favoriteLinks.value = quickStartManager.getQuickLinks();
}
quickStartManager.addListener(syncFavorites);
onScopeDispose(() => quickStartManager.removeListener(syncFavorites));

function collectMenuPaths(items: AppRouteRecord[], paths: Set<string>): void {
  for (const item of items) {
    if (item.path) paths.add(item.path.split("?")[0]!);
    if (item.children?.length) collectMenuPaths(item.children, paths);
  }
}

const accessiblePaths = computed(() => {
  const paths = new Set<string>();
  collectMenuPaths(menuStore.menuList, paths);
  return paths;
});

function isReachable(path: string): boolean {
  const barePath = path.split("?")[0] || path;
  return (
    accessiblePaths.value.has(barePath) ||
    barePath.startsWith("/fastlink/") ||
    barePath === "/tickets"
  );
}

const visibleLinks = computed(() =>
  favoriteLinks.value
    .filter((item) => isReachable(item.href))
    .map((item) => ({
      title: item.title,
      description: "我的收藏",
      path: item.href,
      icon: item.icon || "ri:apps-2-line",
    }))
);

function go(path: string) {
  void router.push(path);
}
</script>

<style scoped lang="scss">
.home-quick-link:hover,
.home-quick-link:focus-visible {
  background: color-mix(in srgb, var(--el-color-primary) 7%, var(--fa-surface));
  border-color: color-mix(in srgb, var(--el-color-primary) 20%, var(--border-color-lighter));
}

.home-quick-link:focus-visible {
  outline: none;
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--el-color-primary) 32%, transparent);
}
</style>
