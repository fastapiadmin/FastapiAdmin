<template>
  <section
    class="fa-card online-map-card"
    :class="{ 'is-dark': settingsStore.isDark, 'online-map-card--side-overlay': sideOverlay }"
  >
    <div class="online-map-main">
      <div ref="chartRef" class="online-map-canvas"></div>
      <div class="online-map-toolbar">
        <div class="online-map-switch" role="group" aria-label="地图范围">
          <button
            type="button"
            :class="{ 'is-active': mapMode === 'china' }"
            :aria-pressed="mapMode === 'china'"
            @click="setMapMode('china')"
          >
            中国
          </button>
          <button
            type="button"
            :class="{ 'is-active': mapMode === 'world' }"
            :aria-pressed="mapMode === 'world'"
            @click="setMapMode('world')"
          >
            全球
          </button>
        </div>
        <span class="online-map-count">{{ mapCountLabel }}</span>
        <button
          v-if="globalView"
          type="button"
          class="online-map-demo"
          :class="{ 'is-active': showAllWorldLabels }"
          @click="toggleWorldLabels"
        >
          {{ showAllWorldLabels ? "收起国名" : "全部国名" }}
        </button>
        <button
          v-if="isDev"
          type="button"
          class="online-map-demo"
          :class="{ 'is-active': demoMode }"
          @click="toggleDemo"
        >
          {{ demoMode ? "真实位置" : "演示位置" }}
        </button>
        <button type="button" class="online-map-reset" @click="resetView">重置视角</button>
      </div>
      <div v-if="!loading && mappedSessionCount === 0" class="online-map-empty">
        <span>{{ emptyLocationHint }}</span>
        <button v-if="mapLoadError" type="button" @click="loadMapUsers">重试</button>
      </div>
      <div v-if="!loading" class="online-map-summary">
        <span
          ><strong>{{ mapUsers.length }}</strong> 在线会话</span
        >
        <span
          ><strong>{{ mappedSessionCount }}</strong> 可定位</span
        >
        <span v-if="topLocation" class="online-map-summary__top">
          热门 {{ topLocation.name }} · {{ topLocation.count }}
        </span>
      </div>
      <div v-if="loading" class="online-map-loading">
        <FaSvgIcon icon="ri:loader-4-line" class="animate-spin" />
        加载在线会话
      </div>
      <div
        v-if="clusterState"
        class="online-map-cluster"
        :style="{ left: `${clusterState.left}px`, top: `${clusterState.top}px` }"
        role="dialog"
      >
        <div class="online-map-cluster__head">
          <strong>{{ clusterState.name }} · {{ clusterState.sessions.length }} 个会话</strong>
          <button type="button" aria-label="关闭" @click="clusterState = null">×</button>
        </div>
        <div class="online-map-cluster__list">
          <button
            v-for="session in clusterState.sessions"
            :key="session.session_id"
            type="button"
            @click="selectClusterSession(session.session_id)"
          >
            <span>{{ session.name || session.user_name || "未知用户" }}</span>
            <small>{{ session.ipaddr || "—" }} · {{ session.browser || "未知浏览器" }}</small>
          </button>
        </div>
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
import { worldCountryName } from "./worldCountryNames";

defineOptions({ name: "OnlineWorldMap" });

const props = withDefaults(
  defineProps<{
    selectedSessionId?: string | null;
    refreshKey?: number;
    /** 地图右侧有悬浮面板时，由组件内部处理留白和拼接圆角 */
    sideOverlay?: boolean;
  }>(),
  { selectedSessionId: null, refreshKey: 0, sideOverlay: false }
);
const emit = defineEmits<{ selectUser: [sessionId: string] }>();

const settingsStore = useSettingsStore();
const chartRef = ref<HTMLElement>();
const mapUsers = ref<OnlineUserTable[]>([]);
const loading = ref(true);
const mapLoadError = ref(false);
let chart: echarts.ECharts | null = null;
let resizeObserver: ResizeObserver | null = null;
let mapsRegistered = false;
let chinaGeo: any = null;
let worldGeo: any = null;

type MapMode = "china" | "world";
const mapMode = ref<MapMode>("china");
const demoMode = ref(false);
const showAllWorldLabels = ref(false);
const isDev = import.meta.env.DEV;
const clusterState = ref<{
  name: string;
  left: number;
  top: number;
  sessions: OnlineUserTable[];
} | null>(null);

const demoUsers: OnlineUserTable[] = [
  {
    session_id: "demo-bj",
    user_id: 1,
    name: "北京 · 管理员",
    user_name: "demo-bj",
    ipaddr: "203.0.113.10",
    login_location: "北京",
    os: "macOS",
    browser: "Chrome",
    login_time: "2026-12-06 09:10:00",
  },
  {
    session_id: "demo-sh",
    user_id: 2,
    name: "上海 · 运营",
    user_name: "demo-sh",
    ipaddr: "203.0.113.20",
    login_location: "上海",
    os: "Windows",
    browser: "Edge",
    login_time: "2026-12-06 09:12:00",
  },
  {
    session_id: "demo-sz",
    user_id: 3,
    name: "深圳 · 开发",
    user_name: "demo-sz",
    ipaddr: "203.0.113.30",
    login_location: "深圳",
    os: "macOS",
    browser: "Safari",
    login_time: "2026-12-06 09:15:00",
  },
  {
    session_id: "demo-cd",
    user_id: 4,
    name: "成都 · 设计",
    user_name: "demo-cd",
    ipaddr: "203.0.113.40",
    login_location: "成都",
    os: "Windows",
    browser: "Chrome",
    login_time: "2026-12-06 09:18:00",
  },
  {
    session_id: "demo-hz",
    user_id: 5,
    name: "杭州 · 研发",
    user_name: "demo-hz",
    ipaddr: "203.0.113.50",
    login_location: "杭州",
    os: "macOS",
    browser: "Chrome",
    login_time: "2026-12-06 09:20:00",
  },
  {
    session_id: "demo-ny",
    user_id: 6,
    name: "纽约 · 海外",
    user_name: "demo-ny",
    ipaddr: "198.51.100.10",
    login_location: "纽约",
    os: "Linux",
    browser: "Firefox",
    login_time: "2026-12-06 09:25:00",
  },
  {
    session_id: "demo-sg",
    user_id: 7,
    name: "新加坡 · 海外",
    user_name: "demo-sg",
    ipaddr: "198.51.100.20",
    login_location: "新加坡",
    os: "Android",
    browser: "Chrome",
    login_time: "2026-12-06 09:28:00",
  },
  {
    session_id: "demo-ln",
    user_id: 8,
    name: "伦敦 · 海外",
    user_name: "demo-ln",
    ipaddr: "198.51.100.30",
    login_location: "伦敦",
    os: "macOS",
    browser: "Safari",
    login_time: "2026-12-06 09:30:00",
  },
];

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
    count: number;
    sessions: OnlineUserTable[];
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
const selectedPoint = computed(() => points.value.find((point) => point.selected));
const mappedSessionCount = computed(() =>
  points.value.reduce((sum, point) => sum + point.count, 0)
);
const mapCountLabel = computed(() =>
  mapUsers.value.length > 0
    ? `${mappedSessionCount.value} / ${mapUsers.value.length} 可定位`
    : "0 个可定位会话"
);
const topLocations = computed(() => {
  const counts = new Map<string, number>();
  for (const user of mapUsers.value) {
    const name = user.login_location?.trim();
    if (!name || /内网|未知|本机|localhost|127\.0\.0\.1/i.test(name)) continue;
    if (!resolveLocation(name)) continue;
    counts.set(name, (counts.get(name) ?? 0) + 1);
  }
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3)
    .map(([name, count]) => ({ name, count }));
});
const topLocation = computed(() => topLocations.value[0]);
const emptyLocationHint = computed(() => {
  if (mapLoadError.value) return "在线会话加载失败";
  return mapUsers.value.length > 0 ? "当前会话均为内网 IP，暂无可定位位置" : "暂无可定位的在线会话";
});
// 中国视图默认展示省级地图；境外用户或手动切换时使用世界地图。
const globalView = computed(() => mapMode.value === "world");
function setMapMode(mode: MapMode) {
  mapMode.value = mode;
  render();
}

function resetView() {
  render();
}

function toggleWorldLabels() {
  showAllWorldLabels.value = !showAllWorldLabels.value;
  render();
}

function toggleDemo() {
  demoMode.value = !demoMode.value;
  void loadMapUsers();
}

function selectClusterSession(sessionId: string) {
  emit("selectUser", sessionId);
  clusterState.value = null;
}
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
  mapLoadError.value = false;
  try {
    if (demoMode.value) {
      mapUsers.value = demoUsers;
    } else {
      const res = await OnlineAPI.listOnline({ page_no: 1, page_size: 100 });
      mapUsers.value = res.data.data?.items ?? [];
    }
  } catch {
    mapUsers.value = [];
    mapLoadError.value = true;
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
  // 默认只标注中国和实际有在线用户的国家；避免把未涉及区域（例如日本）的国名压在台湾省周边。
  const names = new Set(points.value.map((point) => countryName(point.user.login_location)));
  names.add("China");
  return [...names].filter(Boolean).map((name) => ({ name }));
});

function buildPoints() {
  const grouped = new Map<string, (typeof points.value)[number]>();
  mapUsers.value.forEach((user) => {
    const coord = resolveLocation(user.login_location);
    if (!coord) return;
    const key = coord.join(",");
    const selected = user.session_id === props.selectedSessionId;
    const existing = grouped.get(key);
    if (existing) {
      existing.count += 1;
      existing.sessions.push(user);
      existing.value[2] = existing.count;
      if (selected) {
        existing.selected = true;
        existing.sessionId = user.session_id;
        existing.user = user;
      }
      return;
    }
    grouped.set(key, {
      name: user.login_location || user.name || user.user_name || "未知位置",
      value: [coord[0], coord[1], 1],
      sessionId: user.session_id,
      user,
      selected,
      count: 1,
      sessions: [user],
    });
  });
  points.value = [...grouped.values()];
  // 中国视图下若只有境外可定位会话，自动切到全球，避免地图一片空白。
  // 只要存在海外定位，就默认切到全球视图，避免国内视图裁掉海外会话。
  if (points.value.length > 0 && points.value.some((point) => !isChinaPoint(point))) {
    mapMode.value = "world";
  } else if (points.value.length > 0 && points.value.every((point) => isChinaPoint(point))) {
    mapMode.value = "china";
  } else if (!points.value.length) {
    mapMode.value = "china";
  }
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
  if (!chartRef.value || !mapsRegistered) return;
  if (!chart) {
    chart = echarts.init(chartRef.value);
    chart.on("click", (params: any) => {
      const data = params?.data;
      if (!data?.sessions?.length) return;
      if (data.sessions.length === 1) {
        emit("selectUser", data.sessionId);
        return;
      }
      const event = params.event;
      const rect = chartRef.value?.getBoundingClientRect();
      clusterState.value = {
        name: data.name,
        left: Math.min(
          Math.max(12, event?.offsetX ?? 24),
          Math.max(12, (rect?.width ?? 600) - 262)
        ),
        top: Math.min(
          Math.max(12, event?.offsetY ?? 24),
          Math.max(12, (rect?.height ?? 400) - 150)
        ),
        sessions: data.sessions,
      };
    });
  }
  const dark = settingsStore.isDark;
  const primary = getCssVar("--el-color-primary") || "#4f6bff";
  const text = getCssVar("--fa-text-1") || (dark ? "#e5e7eb" : "#111827");
  const muted = getCssVar("--fa-text-3") || (dark ? "#8b93a1" : "#6b7280");
  const areaColor = dark ? "#0a1d30" : "#eef5ff";
  const chinaColor = dark ? "#123a61" : "#d7e8ff";
  const borderColor = dark ? "#2b5b85" : "#a9c4e6";
  const gridColor = dark ? "rgba(82, 158, 220, .13)" : "rgba(76, 116, 170, .10)";
  const labelColor = dark ? "#bcd9f7" : "#46678f";
  const pointColor = dark ? "#38cfff" : "#2563eb";
  const option: EChartsOption = {
    backgroundColor: "transparent",
    animation: false,
    tooltip: {
      trigger: "item",
      backgroundColor: dark ? "#1b1e24" : "#fff",
      borderColor: dark ? "#2d333d" : "#d7e3f5",
      textStyle: { color: text, fontSize: 11 },
      formatter: (params: any) => {
        const data = params.data;
        if (!data?.user) return "";
        const user = data.user;
        const count = data.count > 1 ? `<br/><b>${data.count} 个在线会话</b>` : "";
        return `<b>${data.name || user.name || user.user_name}</b>${count}<br/>${user.ipaddr || "—"} · ${user.login_location || "未知位置"}<br/><span style="color:${muted}">${user.browser || "未知浏览器"} · ${user.os || "未知系统"}</span>`;
      },
    },
    geo: {
      map: mapMode.value,
      roam: true,
      scaleLimit: { min: 0.8, max: 8 },
      silent: false,
      left: "center",
      top: "center",
      layoutCenter: ["50%", "50%"],
      layoutSize: "100%",
      center: globalView.value ? [0, 12] : [104, 35],
      zoom: globalView.value ? 1.45 : 1.42,
      itemStyle: {
        areaColor,
        borderColor,
        borderWidth: 0.65,
        shadowBlur: 18,
        shadowColor: dark ? "rgba(0,0,0,.32)" : "rgba(69,102,190,.10)",
        shadowOffsetY: 6,
      },
      regions: globalView.value
        ? userCountryRegions.value.map((region) => ({
            ...region,
            label: {
              show: true,
              color: labelColor,
              fontSize: 9,
              formatter: (params: any) => worldCountryName(String(params.name || "")),
            },
            itemStyle: region.name === "China" ? { areaColor: chinaColor } : undefined,
          }))
        : [],
      emphasis: {
        itemStyle: { areaColor: dark ? "#333338" : "#d8dbe0" },
        label: {
          show: true,
          color: dark ? "#f0f0f2" : "#3f444b",
          formatter: (params: any) =>
            globalView.value
              ? worldCountryName(String(params.name || ""))
              : String(params.name || ""),
        },
      },
      label: {
        // 世界地图 215 个国名全部铺开会重叠；世界视图仅用 regions 显示有在线用户的国家。
        show: !globalView.value || showAllWorldLabels.value,
        color: labelColor,
        fontSize: 9,
        formatter: (params: any) => {
          const name = String(params.name || "");
          if (globalView.value) return worldCountryName(name);
          return name
            .replace(/壮族自治区|回族自治区|维吾尔自治区|自治区|特别行政区|省|市$/g, "")
            .replace(/市$/, "");
        },
      },
    },
    series: [
      {
        type: "lines",
        coordinateSystem: "geo",
        polyline: true,
        silent: true,
        data: globalView.value ? graticuleData() : [],
        lineStyle: { color: gridColor, width: 0.55, opacity: 0.9 },
        z: 1,
        zlevel: 0,
      },
      {
        type: "effectScatter",
        coordinateSystem: "geo",
        data: points.value
          .filter((point) => !point.selected)
          .map((point) => ({
            ...point,
            symbolSize: point.count > 1 ? Math.min(20, 9 + point.count * 1.5) : 9,
          })),
        rippleEffect: { scale: 2, brushType: "stroke" },
        itemStyle: {
          color: pointColor,
          borderColor: dark ? "#0b1b30" : "#fff",
          borderWidth: 1,
          shadowBlur: 8,
          shadowColor: pointColor,
        },
        label: {
          show: true,
          formatter: (params: any) => (params.data?.count > 1 ? String(params.data.count) : ""),
          position: "inside",
          color: "#fff",
          fontSize: 9,
          fontWeight: 600,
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
  chart.setOption(option, { notMerge: true, lazyUpdate: true });
}

/**
 * 全球底图使用 ECharts 世界面数据，台湾省外岛未完整包含。
 * 中国视图的台湾要素已按《公开地图内容表示规范》包含钓鱼岛、赤尾屿等离岛；
 * 注册全球地图前将这些离岛并入 China 要素，避免外岛被显示成周边国家的颜色。
 */
function mergeChinaOutlyingIslands(world: any, china: any) {
  const chinaFeature = world?.features?.find(
    (feature: any) => feature?.properties?.name === "China"
  );
  const taiwanFeature = china?.features?.find(
    (feature: any) => feature?.properties?.name === "台湾省"
  );
  const worldPolygons = chinaFeature?.geometry?.coordinates;
  const taiwanPolygons = taiwanFeature?.geometry?.coordinates;
  if (!Array.isArray(worldPolygons) || !Array.isArray(taiwanPolygons)) return;
  const mainIsland = taiwanPolygons.reduce((largest: any[] | null, polygon: any[]) => {
    const points = polygon?.[0] || [];
    return !largest || points.length > (largest[0]?.length || 0) ? polygon : largest;
  }, null);
  for (const polygon of taiwanPolygons) {
    if (polygon === mainIsland) continue;
    worldPolygons.push(polygon);
  }
}

async function registerMaps() {
  if (mapsRegistered) return;
  const [china, world] = await Promise.all([
    import("@/assets/map/china.json"),
    import("@/assets/map/world.json"),
  ]);
  chinaGeo = china.default;
  worldGeo = world.default;
  mergeChinaOutlyingIslands(worldGeo, chinaGeo);
  echarts.registerMap("china", chinaGeo);
  echarts.registerMap("world", worldGeo);
  mapsRegistered = true;
}

onMounted(async () => {
  await registerMaps();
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
    clusterState.value = null;
    buildPoints();
    if (selectedPoint.value && !isChinaPoint(selectedPoint.value)) {
      mapMode.value = "world";
    }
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

  &.online-map-card--side-overlay .online-map-main {
    padding-right: var(--online-side-width, 360px);
  }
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
  background:
    radial-gradient(
      circle at 50% 42%,
      color-mix(in srgb, var(--el-color-primary) 8%, transparent),
      transparent 58%
    ),
    linear-gradient(145deg, var(--default-box-color), var(--el-fill-color-lighter));
  border: 1px solid var(--fa-border-subtle);
  border-radius: 10px;
}

.online-map-loading {
  position: absolute;
  top: 50%;
  left: 50%;
  z-index: 9;
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 7px 12px;
  font-size: 12px;
  color: var(--fa-text-3);
  pointer-events: none;
  background: color-mix(in srgb, var(--default-box-color) 88%, transparent);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 8px;
  backdrop-filter: blur(8px);
  transform: translate(-50%, -50%);
}

.online-map-cluster {
  position: absolute;
  z-index: 12;
  width: 250px;
  padding: 8px;
  background: var(--default-box-color);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 9px;
  box-shadow: var(--el-box-shadow-light);
}

.online-map-cluster__head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  padding: 2px 4px 7px;
  border-bottom: 1px solid var(--fa-border-subtle);

  strong {
    overflow: hidden;
    text-overflow: ellipsis;
    font-size: 12px;
    white-space: nowrap;
  }

  button {
    flex: none;
    width: 20px;
    height: 20px;
    padding: 0;
    font-size: 16px;
    line-height: 18px;
    color: var(--fa-text-3);
    cursor: pointer;
    background: transparent;
    border: 0;
    border-radius: 4px;

    &:hover {
      color: var(--fa-text-1);
      background: var(--el-fill-color-light);
    }
  }
}

.online-map-cluster__list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 210px;
  padding-top: 4px;
  overflow-y: auto;

  button {
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 6px;
    text-align: left;
    cursor: pointer;
    background: transparent;
    border: 0;
    border-radius: 5px;

    &:hover {
      background: var(--el-fill-color-light);
    }

    span {
      overflow: hidden;
      text-overflow: ellipsis;
      font-size: 12px;
      color: var(--fa-text-1);
      white-space: nowrap;
    }

    small {
      overflow: hidden;
      text-overflow: ellipsis;
      font-size: 11px;
      color: var(--fa-text-3);
      white-space: nowrap;
    }
  }
}

.online-map-toolbar {
  position: absolute;
  top: 12px;
  left: 12px;
  z-index: 10;
  display: flex;
  gap: 8px;
  align-items: center;
}

.online-map-switch {
  display: inline-flex;
  padding: 2px;
  background: color-mix(in srgb, var(--default-box-color) 88%, transparent);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 7px;
  box-shadow: 0 2px 10px rgb(15 23 42 / 8%);
  backdrop-filter: blur(8px);

  button {
    padding: 4px 10px;
    font-size: 12px;
    line-height: 18px;
    color: var(--fa-text-3);
    cursor: pointer;
    background: transparent;
    border: 0;
    border-radius: 5px;
    transition:
      color 0.18s ease,
      background-color 0.18s ease;

    &:hover {
      color: var(--fa-text-1);
    }

    &.is-active {
      color: var(--theme-color);
      background: color-mix(in srgb, var(--theme-color) 12%, transparent);
    }
  }
}

.online-map-empty {
  position: absolute;
  top: 50%;
  left: 50%;
  z-index: 9;
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 6px 12px;
  font-size: 12px;
  color: var(--fa-text-3);
  background: color-mix(in srgb, var(--default-box-color) 88%, transparent);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 7px;
  backdrop-filter: blur(8px);
  transform: translate(-50%, -50%);

  button {
    padding: 1px 7px;
    font-size: 11px;
    color: var(--theme-color);
    cursor: pointer;
    background: transparent;
    border: 1px solid var(--theme-color);
    border-radius: 4px;
  }
}

.online-map-demo {
  padding: 3px 8px;
  font-size: 11px;
  color: var(--fa-text-3);
  cursor: pointer;
  background: color-mix(in srgb, var(--default-box-color) 88%, transparent);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 6px;
  backdrop-filter: blur(8px);

  &:hover,
  &.is-active {
    color: var(--theme-color);
    border-color: color-mix(in srgb, var(--theme-color) 42%, transparent);
  }
}

.online-map-summary {
  position: absolute;
  bottom: 12px;
  left: 12px;
  z-index: 10;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  padding: 5px 9px;
  font-size: 11px;
  color: var(--fa-text-3);
  background: color-mix(in srgb, var(--default-box-color) 88%, transparent);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 7px;
  backdrop-filter: blur(8px);

  strong {
    margin-right: 2px;
    font-weight: 650;
    color: var(--fa-text-1);
  }

  &__top {
    padding-left: 8px;
    border-left: 1px solid var(--fa-border-subtle);
  }
}

.online-map-reset {
  padding: 3px 8px;
  font-size: 11px;
  color: var(--fa-text-3);
  cursor: pointer;
  background: color-mix(in srgb, var(--default-box-color) 88%, transparent);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 6px;
  backdrop-filter: blur(8px);

  &:hover {
    color: var(--fa-text-1);
  }
}

.online-map-count {
  padding: 3px 8px;
  font-size: 11px;
  color: var(--fa-text-3);
  background: color-mix(in srgb, var(--default-box-color) 88%, transparent);
  border: 1px solid var(--fa-border-subtle);
  border-radius: 6px;
  backdrop-filter: blur(8px);
}

.online-map-card.is-dark .online-map-canvas {
  background:
    radial-gradient(circle at 50% 42%, rgb(30 123 190 / 18%), transparent 58%),
    linear-gradient(145deg, #061322, #0a1e35 55%, #071625);
  border-color: var(--fa-border);
}

.online-map-canvas canvas {
  position: relative;
  z-index: 1;
}
@media (width > 900px) {
  .online-map-card--side-overlay .online-map-canvas {
    border-right: 0;
    border-radius: 10px 0 0 10px;
  }
}

@media (width <= 900px) {
  .online-map-card--side-overlay .online-map-main {
    padding-right: 0;
  }
}

@media (width <= 640px) {
  .online-map-canvas {
    height: 250px;
  }
}
</style>
