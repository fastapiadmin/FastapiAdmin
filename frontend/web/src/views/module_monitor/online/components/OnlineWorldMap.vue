<template>
  <section class="fa-card online-map-card" :class="{ 'is-dark': settingsStore.isDark }">
    <div class="online-map-main">
      <div ref="chartRef" class="online-map-canvas"></div>
      <div v-if="!points.length && !loading" class="online-map-empty">
        <FaSvgIcon icon="ri:map-pin-line" />
        <span>暂无登录位置数据</span>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";
import { getCssVar } from "@utils";
import { useSettingsStore } from "@stores";
import { echarts, type EChartsOption } from "@/plugins/echarts";
import OnlineAPI, { type OnlineUserTable } from "@/api/module_monitor/online";
import worldGeo from "@/assets/map/world.json";

defineOptions({ name: "OnlineWorldMap" });

const props = withDefaults(
  defineProps<{
    selectedSessionId?: string | null;
    refreshKey?: number;
  }>(),
  { selectedSessionId: null, refreshKey: 0 }
);
const emit = defineEmits<{ selectUser: [sessionId: string] }>();

const settingsStore = useSettingsStore();
const chartRef = ref<HTMLElement>();
const mapUsers = ref<OnlineUserTable[]>([]);
const loading = ref(true);
let chart: echarts.ECharts | null = null;
let resizeObserver: ResizeObserver | null = null;
let registered = false;

const cityCoords: Record<string, [number, number]> = {
  北京: [116.4074, 39.9042],
  上海: [121.4737, 31.2304],
  广州: [113.2644, 23.1291],
  深圳: [114.0579, 22.5431],
  成都: [104.0665, 30.5728],
  重庆: [106.5516, 29.563],
  杭州: [120.1551, 30.2741],
  武汉: [114.3055, 30.5928],
  西安: [108.9398, 34.3416],
  南京: [118.7969, 32.0603],
  天津: [117.2009, 39.0842],
  苏州: [120.5853, 31.2989],
  郑州: [113.6254, 34.7466],
  长沙: [112.9388, 28.2282],
  青岛: [120.3826, 36.0671],
  厦门: [118.0894, 24.4798],
  福州: [119.2965, 26.0745],
  昆明: [102.8329, 24.8801],
  贵阳: [106.6302, 26.647],
  南宁: [108.3669, 22.817],
  海口: [110.1983, 20.044],
  兰州: [103.8343, 36.0611],
  西宁: [101.7782, 36.6171],
  银川: [106.2309, 38.4872],
  乌鲁木齐: [87.6168, 43.8256],
  拉萨: [91.1409, 29.6456],
  哈尔滨: [126.6424, 45.756],
  长春: [125.3235, 43.8171],
  沈阳: [123.4315, 41.8057],
  大连: [121.6147, 38.914],
  济南: [117.1201, 36.6512],
  太原: [112.5489, 37.8706],
  石家庄: [114.5149, 38.0428],
  合肥: [117.2272, 31.8206],
  南昌: [115.8582, 28.6829],
  呼和浩特: [111.7492, 40.8426],
  香港: [114.1694, 22.3193],
  澳门: [113.5439, 22.1987],
  台北: [121.5654, 25.033],
  沧州: [116.8388, 38.3045],
  秦皇岛: [119.6005, 39.9354],
  驻马店: [114.0223, 33.0115],
  金华: [119.6474, 29.0792],
  保定: [115.4646, 38.8739],
  唐山: [118.1802, 39.6309],
  烟台: [121.4479, 37.4638],
  潍坊: [119.1618, 36.7069],
  临沂: [118.3564, 35.1047],
  洛阳: [112.454, 34.6197],
  襄阳: [112.1224, 32.009],
  宜昌: [111.2865, 30.6919],
  佛山: [113.1214, 23.0215],
  东莞: [113.7518, 23.0207],
  珠海: [113.5767, 22.2707],
  无锡: [120.3119, 31.4912],
  常州: [119.9741, 31.8112],
  宁波: [121.5503, 29.8746],
  温州: [120.6994, 27.9944],
  绍兴: [120.5802, 30.0303],
  嘉兴: [120.7555, 30.7461],
  泉州: [118.6757, 24.8741],
  徐州: [117.1848, 34.2618],
  淄博: [118.0548, 36.8131],
  绵阳: [104.6796, 31.4675],
  德阳: [104.3979, 31.1269],
  宜宾: [104.6432, 28.7518],
  美国: [-98.5795, 39.8283],
  华盛顿: [-77.0369, 38.9072],
  纽约: [-74.006, 40.7128],
  日本: [138.2529, 36.2048],
  东京: [139.6917, 35.6895],
  新加坡: [103.8198, 1.3521],
  英国: [-3.4359, 55.3781],
  伦敦: [-0.1276, 51.5072],
  德国: [10.4515, 51.1657],
  澳大利亚: [133.7751, -25.2744],
  悉尼: [151.2093, -33.8688],
  加拿大: [-106.3468, 56.1304],
  多伦多: [-79.3832, 43.6532],
  法国: [2.2137, 46.2276],
  巴黎: [2.3522, 48.8566],
  俄罗斯: [105.3188, 61.524],
  莫斯科: [37.6173, 55.7558],
  印度: [78.9629, 20.5937],
  韩国: [127.7669, 35.9078],
  首尔: [126.978, 37.5665],
  巴西: [-51.9253, -14.235],
  越南: [108.2772, 14.0583],
  泰国: [100.9925, 15.87],
  马来西亚: [101.9758, 4.2105],
};

const provinceCoords: Record<string, [number, number]> = {
  河北: [114.5149, 38.0428],
  山西: [112.5489, 37.8706],
  辽宁: [123.4315, 41.8057],
  吉林: [125.3235, 43.8171],
  黑龙江: [126.6424, 45.756],
  江苏: [118.7969, 32.0603],
  浙江: [120.1551, 30.2741],
  安徽: [117.2272, 31.8206],
  福建: [119.2965, 26.0745],
  江西: [115.8582, 28.6829],
  山东: [117.1201, 36.6512],
  河南: [113.6254, 34.7466],
  湖北: [114.3055, 30.5928],
  湖南: [112.9388, 28.2282],
  广东: [113.2644, 23.1291],
  海南: [110.1983, 20.044],
  四川: [104.0665, 30.5728],
  贵州: [106.6302, 26.647],
  云南: [102.8329, 24.8801],
  陕西: [108.9398, 34.3416],
  甘肃: [103.8343, 36.0611],
  青海: [101.7782, 36.6171],
  台湾: [121.5654, 25.033],
  内蒙古: [111.7492, 40.8426],
  广西: [108.3669, 22.817],
  西藏: [91.1409, 29.6456],
  宁夏: [106.2309, 38.4872],
  新疆: [87.6168, 43.8256],
};

const points = ref<
  Array<{
    name: string;
    value: [number, number, number];
    sessionId: string;
    user: OnlineUserTable;
    selected: boolean;
  }>
>([]);
const countryCoords: Record<string, [number, number]> = {
  China: [104, 35],
  "United States": [-98, 39],
  Japan: [138, 36],
  Singapore: [103.8, 1.35],
  "United Kingdom": [-1.5, 52.5],
  Germany: [10.5, 51],
  Australia: [134, -25],
  Canada: [-106, 56],
  France: [2.5, 46],
  Russia: [100, 60],
  India: [78, 22],
  "South Korea": [127.8, 36],
  Brazil: [-51, -10],
  Vietnam: [106, 16],
  Thailand: [101, 15],
  Malaysia: [102, 4],
  Indonesia: [113, -2],
};

function isChinaPoint(point: { value: [number, number, number] }) {
  return (
    point.value[0] >= 73 && point.value[0] <= 135 && point.value[1] >= 18 && point.value[1] <= 54
  );
}
const hasForeignPoint = computed(() => points.value.some((point) => !isChinaPoint(point)));
const selectedPoint = computed(() => points.value.find((point) => point.selected));
const globalView = computed(() => hasForeignPoint.value);
function resolveLocation(location?: string): [number, number] | null {
  if (!location) return null;
  for (const [key, coord] of Object.entries(cityCoords)) {
    if (location.includes(key)) return coord;
  }
  for (const [key, coord] of Object.entries(provinceCoords)) {
    if (location.includes(key)) return coord;
  }
  const country = countryName(location);
  return country ? (countryCoords[country] ?? null) : null;
}

async function loadMapUsers() {
  loading.value = true;
  try {
    const res = await OnlineAPI.listOnline({ page_no: 1, page_size: 100 });
    mapUsers.value = res.data.data?.items ?? [];
  } catch {
    mapUsers.value = [];
  } finally {
    loading.value = false;
  }
  buildPoints();
  nextTick(render);
}

const countryAliases: Array<[string, string]> = [
  ["美国", "United States"],
  ["华盛顿", "United States"],
  ["纽约", "United States"],
  ["日本", "Japan"],
  ["东京", "Japan"],
  ["新加坡", "Singapore"],
  ["英国", "United Kingdom"],
  ["伦敦", "United Kingdom"],
  ["德国", "Germany"],
  ["澳大利亚", "Australia"],
  ["悉尼", "Australia"],
  ["加拿大", "Canada"],
  ["多伦多", "Canada"],
  ["法国", "France"],
  ["巴黎", "France"],
  ["俄罗斯", "Russia"],
  ["莫斯科", "Russia"],
  ["印度", "India"],
  ["韩国", "South Korea"],
  ["首尔", "South Korea"],
  ["巴西", "Brazil"],
  ["越南", "Vietnam"],
  ["泰国", "Thailand"],
  ["马来西亚", "Malaysia"],
  ["中国", "China"],
  ["China", "China"],
  ["United States", "United States"],
  ["USA", "United States"],
  ["Japan", "Japan"],
  ["Singapore", "Singapore"],
  ["United Kingdom", "United Kingdom"],
  ["UK", "United Kingdom"],
  ["Germany", "Germany"],
  ["Australia", "Australia"],
  ["Canada", "Canada"],
  ["France", "France"],
  ["Russia", "Russia"],
  ["India", "India"],
  ["South Korea", "South Korea"],
  ["Brazil", "Brazil"],
  ["Vietnam", "Vietnam"],
  ["Thailand", "Thailand"],
  ["Malaysia", "Malaysia"],
  ["印度尼西亚", "Indonesia"],
  ["Indonesia", "Indonesia"],
];
function countryName(location?: string) {
  if (!location) return "";
  for (const [alias, name] of countryAliases) {
    if (location.includes(alias)) return name;
  }
  return "";
}
const userCountryRegions = computed(() => {
  const names = new Set(points.value.map((point) => countryName(point.user.login_location)));
  names.add("China");
  return [...names].filter(Boolean).map((name) => ({ name }));
});

function buildPoints() {
  points.value = mapUsers.value.flatMap((user, index) => {
    const coord = resolveLocation(user.login_location);
    if (!coord) return [];
    const seed = (index + 1) * 37;
    const lng = coord[0] + ((seed % 9) - 4) * 0.18;
    const lat = coord[1] + ((Math.floor(seed / 9) % 9) - 4) * 0.14;
    return [
      {
        name: user.name || user.user_name || "未知用户",
        value: [lng, lat, 1] as [number, number, number],
        sessionId: user.session_id,
        user,
        selected: user.session_id === props.selectedSessionId,
      },
    ];
  });
}

function graticuleData() {
  const lines: Array<{ coords: [number, number][] }> = [];
  for (let lng = -180; lng <= 180; lng += 30) {
    const coords: [number, number][] = [];
    for (let lat = -80; lat <= 80; lat += 5) coords.push([lng, lat]);
    lines.push({ coords });
  }
  for (let lat = -60; lat <= 60; lat += 30) {
    const coords: [number, number][] = [];
    for (let lng = -180; lng <= 180; lng += 5) coords.push([lng, lat]);
    lines.push({ coords });
  }
  return lines;
}

function render() {
  if (!chartRef.value) return;
  if (!chart) {
    chart = echarts.init(chartRef.value);
    chart.on("click", (params: any) => {
      const sessionId = params?.data?.sessionId;
      if (sessionId) emit("selectUser", sessionId);
    });
  }
  const dark = settingsStore.isDark;
  const primary = getCssVar("--el-color-primary") || "#4f6bff";
  const text = getCssVar("--fa-text-1") || (dark ? "#e5e7eb" : "#111827");
  const muted = getCssVar("--fa-text-3") || (dark ? "#8b93a1" : "#6b7280");
  const areaColor = dark ? "#1b1b1d" : "#eef0f2";
  const chinaColor = dark ? "#26262a" : "#e2e5e8";
  const borderColor = dark ? "#3a3a40" : "#cdd1d6";
  const gridColor = dark ? "rgba(180, 180, 190, .08)" : "rgba(110, 115, 125, .08)";
  const labelColor = dark ? "#a6a6ad" : "#666b73";
  const pointColor = dark ? "#63bfe8" : "#2563eb";
  const selectedColor = dark ? "#88d9f2" : "#1d4ed8";
  const option: EChartsOption = {
    backgroundColor: "transparent",
    tooltip: {
      trigger: "item",
      backgroundColor: dark ? "#1b1e24" : "#fff",
      borderColor: dark ? "#2d333d" : "#d7e3f5",
      textStyle: { color: text, fontSize: 11 },
      formatter: (params: any) => {
        const user = params.data?.user;
        if (!user) return "";
        return `<b>${user.name || user.user_name}</b><br/>${user.ipaddr || "—"} · ${user.login_location || "未知位置"}<br/><span style="color:${muted}">${user.browser || "未知浏览器"} · ${user.os || "未知系统"}</span>`;
      },
    },
    geo: {
      map: "world",
      roam: true,
      scaleLimit: { min: 0.8, max: 5 },
      silent: false,
      left: "center",
      top: "center",
      center: globalView.value ? [10, 20] : [104, 36],
      zoom: globalView.value ? 1.1 : 3.2,
      itemStyle: {
        areaColor,
        borderColor,
        borderWidth: 0.65,
        shadowBlur: 18,
        shadowColor: dark ? "rgba(0,0,0,.32)" : "rgba(69,102,190,.10)",
        shadowOffsetY: 6,
      },
      regions: userCountryRegions.value.map((region) => ({
        ...region,
        label: { show: true, color: labelColor, fontSize: 9 },
        itemStyle: region.name === "China" ? { areaColor: chinaColor } : undefined,
      })),
      emphasis: {
        itemStyle: { areaColor: dark ? "#333338" : "#d8dbe0" },
        label: { show: true, color: dark ? "#f0f0f2" : "#3f444b" },
      },
      label: {
        show: false,
        color: labelColor,
        fontSize: 9,
        formatter: (params: any) =>
          String(params.name || "")
            .replace(/壮族自治区|回族自治区|维吾尔自治区|自治区|特别行政区|省|市$/g, "")
            .replace(/市$/, ""),
      },
    },
    series: [
      {
        type: "lines",
        coordinateSystem: "geo",
        polyline: true,
        silent: true,
        data: graticuleData(),
        lineStyle: { color: gridColor, width: 0.55, opacity: 0.9 },
        z: 1,
        zlevel: 0,
      },
      {
        type: "effectScatter",
        coordinateSystem: "geo",
        data: points.value
          .filter((point) => !point.selected)
          .map((point) => ({ ...point, symbolSize: 9 })),
        rippleEffect: { scale: 2, brushType: "stroke" },
        itemStyle: {
          color: pointColor,
          borderColor: dark ? "#0b1b30" : "#fff",
          borderWidth: 1,
          shadowBlur: 8,
          shadowColor: pointColor,
        },
        emphasis: { scale: 1.35 },
        clip: false,
        z: 8,
        zlevel: 2,
      },
      {
        type: "effectScatter",
        coordinateSystem: "geo",
        symbol: "pin",
        data: points.value
          .filter((point) => point.selected)
          .map((point) => ({ ...point, symbolSize: 34 })),
        rippleEffect: { scale: 3.2, brushType: "stroke", period: 3 },
        itemStyle: {
          color: primary,
          borderColor: dark ? "#0b1b30" : "#fff",
          borderWidth: 2,
          shadowBlur: 20,
          shadowColor: primary,
        },
        label: {
          show: true,
          formatter: (params: any) => params.data?.name ?? "",
          position: "top",
          distance: 6,
          padding: [3, 6],
          fontSize: 9,
          color: text,
          backgroundColor: dark ? "rgba(7, 21, 38, .92)" : "rgba(255, 255, 255, .95)",
          borderColor: dark ? "#2b5b85" : "#cddff7",
          borderWidth: 1,
          borderRadius: 4,
        },
        clip: false,
        z: 20,
        zlevel: 3,
      },
    ] as any,
  };
  chart.setOption(option, true);
}

function registerWorld() {
  if (registered) return;
  echarts.registerMap("world", worldGeo as any);
  registered = true;
}

onMounted(() => {
  registerWorld();
  void loadMapUsers();
  resizeObserver = new ResizeObserver(() => chart?.resize());
  if (chartRef.value) resizeObserver.observe(chartRef.value);
});
watch(
  () => props.refreshKey,
  () => void loadMapUsers()
);
watch(
  () => props.selectedSessionId,
  () => {
    buildPoints();
    nextTick(render);
  }
);
watch(() => settingsStore.isDark, render);
onUnmounted(() => {
  resizeObserver?.disconnect();
  chart?.dispose();
  chart = null;
});
</script>

<style scoped lang="scss">
.online-map-card {
  display: flex;
  flex-direction: column;
  height: 100%;
  margin-bottom: 0;
}

.online-map-main {
  position: relative;
  flex: 1;
  min-width: 0;
  min-height: 0;
}
.online-map-canvas {
  position: relative;
  height: 100%;
  min-height: 300px;
  overflow: hidden;
  background: var(--default-box-color);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 10px;
}

.online-map-card.is-dark .online-map-canvas {
  background: var(--default-box-color);
  border-color: var(--fa-border);
}

.online-map-canvas canvas {
  position: relative;
  z-index: 1;
}
.online-map-empty {
  position: absolute;
  inset: 0;
  z-index: 2;
  pointer-events: none;
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  color: var(--fa-text-3);
}
.online-map-empty .fa-svg-icon {
  font-size: 26px;
  opacity: 0.45;
}

@media (width <= 640px) {
  .online-map-canvas {
    height: 250px;
  }
}
</style>
