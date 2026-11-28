<template>
  <FaSvgIcon :icon="icon" />
</template>

<script setup lang="ts">
defineOptions({ name: "FaDeviceIcon" });

const props = withDefaults(
  defineProps<{
    browser?: string;
    os?: string;
    variant?: "line" | "fill";
    fallback?: string;
  }>(),
  {
    browser: "",
    os: "",
    variant: "line",
    fallback: "ri:question-line",
  }
);

const BROWSER_ICONS: Record<string, { line: string; fill: string }> = {
  chrome: { line: "ri:chrome-line", fill: "ri:chrome-fill" },
  edge: { line: "ri:edge-line", fill: "ri:edge-fill" },
  firefox: { line: "ri:firefox-line", fill: "ri:firefox-fill" },
  safari: { line: "ri:safari-line", fill: "ri:safari-fill" },
  opera: { line: "ri:opera-line", fill: "ri:opera-fill" },
  wechat: { line: "ri:wechat-line", fill: "ri:wechat-fill" },
  微信: { line: "ri:wechat-line", fill: "ri:wechat-fill" },
};

const OS_ICONS: Record<string, { line: string; fill: string }> = {
  windows: { line: "ri:windows-line", fill: "ri:windows-fill" },
  mac: { line: "ri:apple-line", fill: "ri:apple-fill" },
  darwin: { line: "ri:apple-line", fill: "ri:apple-fill" },
  apple: { line: "ri:apple-line", fill: "ri:apple-fill" },
  ios: { line: "ri:apple-line", fill: "ri:apple-fill" },
  iphone: { line: "ri:apple-line", fill: "ri:apple-fill" },
  linux: { line: "ri:ubuntu-line", fill: "ri:ubuntu-fill" },
  ubuntu: { line: "ri:ubuntu-line", fill: "ri:ubuntu-fill" },
  android: { line: "ri:android-line", fill: "ri:android-fill" },
};

function matchIcon(source: string, map: Record<string, { line: string; fill: string }>) {
  const key = Object.keys(map).find((item) => source.includes(item));
  return key ? map[key]![props.variant] : undefined;
}

const icon = computed(() => {
  const browser = props.browser.trim().toLowerCase();
  if (browser) return matchIcon(browser, BROWSER_ICONS) || "ri:earth-line";
  const os = props.os.trim().toLowerCase();
  if (os) return matchIcon(os, OS_ICONS) || "ri:computer-line";
  return props.fallback;
});
</script>
