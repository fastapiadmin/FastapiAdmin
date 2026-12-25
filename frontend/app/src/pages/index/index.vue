<script setup lang="ts">
import type { SwiperItem } from '@wot-ui/ui/components/wd-swiper/types'
import type { ChatSession } from '@/api/module_ai/chat'
import type { DashboardStats, LoginTrendItem } from '@/api/module_monitor/dashboard'
import type { NoticeItem } from '@/api/module_system/notice'
import { onPullDownRefresh, onReady } from '@dcloudio/uni-app'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ChatAPI } from '@/api/module_ai/chat'
import { DashboardAPI } from '@/api/module_monitor/dashboard'
import { NoticeAPI } from '@/api/module_system/notice'
import { TicketAPI } from '@/api/module_system/ticket'
import { useAuthPermission } from '@/composables/useAuthPermission'
import { useI18nNavTitle } from '@/composables/useI18nNavTitle'
import { useShare } from '@/composables/useShare'
import { useTabbarActive } from '@/composables/useTabbarActive'
import { AI_QUICK_PROMPTS, buildAiChatUrl } from '@/constants/ai-entry'
import { formatMessage } from '@/locales/format'
import { useThemeStore } from '@/store/themeStore'
import { useUserStore } from '@/store/userStore'

const { t, locale } = useI18n()
const userStore = useUserStore()
const themeStore = useThemeStore()
const { hasPermission } = useAuthPermission()
const canQueryTicket = computed(() => hasPermission('module_system:ticket:query'))
const canQueryNotice = computed(() => hasPermission('module_system:notice:query'))
const canUseAi = computed(() => hasPermission('module_task:ai:chat:query'))
const canViewMonitor = computed(() => hasPermission('module_monitor:online:query'))

/** 主题主色（primary6）→ rgba，供通知栏背景使用 */
function hexToRgba(hex: string, alpha: number): string {
  const r = Number.parseInt(hex.slice(1, 3), 16)
  const g = Number.parseInt(hex.slice(3, 5), 16)
  const b = Number.parseInt(hex.slice(5, 7), 16)
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}

useShare(() => ({
  title: formatMessage(t, 'index.shareTitle', { greeting: t(`index.${getGreeting()}`), name: userStore.userInfo?.name || t('common.admin') }),
  path: '/pages/index/index',
}))

definePage({
  name: 'home',
  layout: 'tabbar',
  style: { navigationBarTitleText: '工作台概览' },
})
useI18nNavTitle('index.navTitle')

let _router: ReturnType<typeof useRouter> | null = null
function getRouter() {
  if (!_router) {
    try {
      _router = useRouter()
    }
    catch {}
  }
  return _router
}

const loading = ref(false)
const statsError = ref(false)
const bannerPaused = ref(false)
const dashboardStats = ref<DashboardStats | null>(null)
const pendingTickets = ref(0)
const recentNotices = ref<NoticeItem[]>([])
const aiInput = ref('')
const recentSessions = ref<ChatSession[]>([])
const aiPrompts = computed(() =>
  canUseAi.value ? AI_QUICK_PROMPTS.filter(item => !item.permission || hasPermission(item.permission)) : [])

/** 最新公告标题（通知栏单行展示，无公告则隐藏通知栏） */
const latestNotice = computed(() => (recentNotices.value[0]?.notice_title || '').replace(/\s+/g, ' ').trim())

/** 通知栏背景/文字跟随主题色（CSS 变量无法直接取主色透明值，用 JS 计算） */
const noticeBarColors = computed(() => {
  const shades = themeStore.currentThemeColor.primaryShades
  const main = themeStore.isDark ? shades.primary5 : shades.primary6
  return {
    color: main,
    background: hexToRgba(main, themeStore.isDark ? 0.16 : 0.1),
  }
})

/** 页面滚动距离（供 wd-backtop 判断显示） */
const scrollTop = ref(0)

onPageScroll((e) => {
  scrollTop.value = e.scrollTop
})

const NAV_LIST = [
  { icon: 'notification', titleKey: 'common.nav.notices', name: 'work-notices', color: 'var(--fa-icon-blue)', soft: 'fa-soft', permission: 'module_system:notice:query' },
  { icon: 'message', titleKey: 'common.nav.tickets', name: 'work-tickets', color: 'var(--fa-icon-violet)', soft: 'fa-soft-violet', permission: 'module_system:ticket:query' },
  { icon: 'interaction', titleKey: 'common.nav.aiChat', name: 'work-chat', color: 'var(--fa-icon-blue)', soft: 'fa-soft', permission: 'module_task:ai:chat:query' },
  { icon: 'robot', titleKey: 'common.nav.aiModels', name: 'work-ai-models', color: 'var(--fa-icon-violet)', soft: 'fa-soft-violet', permission: 'module_task:ai:chat:query' },
]
/** 按当前用户权限过滤入口，避免普通用户点进去 403 */
const navList = computed(() => NAV_LIST.filter(item => !item.permission || hasPermission(item.permission)))

/** 轮播 Banner 条目 */
interface BannerItem extends SwiperItem {
  key: string
  tag: string
  cls: string
  title: string
  subtitle: string
  desc: string
  cta: string
  hidden?: boolean
  onClick: () => void
}

/**
 * 顶部轮播 Banner（轮播图风格首页核心）：
 * 1. 今日问候  2. 待办工单  3. 数据概览
 */
const banners = computed<BannerItem[]>(() => [
  {
    key: 'greet',
    tag: t('index.today'),
    cls: 'banner-slide--greet',
    title: `${t(`index.${getGreeting()}`)}，${userStore.userInfo?.name || t('common.admin')}`,
    subtitle: getDateString(),
    desc: t('index.welcomeBack'),
    cta: canViewMonitor.value ? t('index.dataTitle') : '',
    onClick: () => scrollToMonitor(),
  },
  {
    key: 'ticket',
    hidden: !canQueryTicket.value,
    tag: t('index.todo'),
    cls: pendingTickets.value > 0 ? 'banner-slide--ticket' : 'banner-slide--ticket-empty',
    title: pendingTickets.value > 0 ? formatMessage(t, 'index.pendingCount', { count: pendingTickets.value }) : t('index.allDone'),
    subtitle: pendingTickets.value > 0 ? t('index.todoSubtitle') : t('index.doneSubtitle'),
    desc: t('index.ticketDesc'),
    cta: pendingTickets.value > 0 ? t('index.goHandle') : t('index.viewTickets'),
    onClick: () => navigateTo('work-tickets'),
  },
  {
    key: 'stats',
    hidden: !canViewMonitor.value,
    tag: t('index.data'),
    cls: 'banner-slide--stats',
    title: t('index.dataTitle'),
    subtitle: t('index.dataSubtitle'),
    desc: formatMessage(t, 'index.dataDesc', {
      total: dashboardStats.value?.total_users ?? '-',
      online: dashboardStats.value?.online_users ?? '-',
      today: dashboardStats.value?.today_login_count ?? '-',
    }),
    cta: t('index.viewDetail'),
    onClick: () => scrollToMonitor(),
  },
].filter(item => !item.hidden))

function navigateTo(name: string) {
  const r = getRouter()
  if (r)
    r.push({ name })
}

// ===== 系统监控（原数据概览 dashboard 合并） =====

/** 近7天登录趋势（后端 monitor/online/stats 返回，含今日） */
const loginTrend = ref<LoginTrendItem[]>([])

/** 三条趋势分别按各自最大值归一化，避免登录量级过大把访客/新增压成一条线 */
const trendSeries = computed(() => [
  { key: 'login', label: t('index.loginCount'), values: loginTrend.value.map(i => i.logins) },
  { key: 'visitor', label: t('index.visitor'), values: loginTrend.value.map(i => i.unique_users) },
  { key: 'new', label: t('index.newUser'), values: loginTrend.value.map(i => i.new_users) },
])

function seriesHeight(values: number[], value: number) {
  const max = Math.max(1, ...values)
  return `${Math.max(6, Math.round((value / max) * 100))}%`
}

function seriesTotal(values: number[]) {
  return values.reduce((sum, v) => sum + v, 0)
}

/** 滚动定位到系统监控区块（dashboard 合并后无独立页面，Banner 点击改为页内定位） */
function scrollToMonitor() {
  const query = uni.createSelectorQuery()
  query.select('#monitor-section').boundingClientRect()
  query.exec((res) => {
    const rect = res[0] as UniApp.NodeInfo | null
    if (rect && typeof rect.top === 'number') {
      uni.pageScrollTo({
        scrollTop: Math.max(rect.top + scrollTop.value - 12, 0),
        duration: 300,
      })
    }
  })
}

async function loadData() {
  loading.value = true
  try {
    const statsPromise = canViewMonitor.value ? DashboardAPI.getStats() : Promise.resolve(null)
    const [statsRes, ticketRes] = await Promise.allSettled([
      statsPromise,
      canQueryTicket.value ? TicketAPI.getPage({ page_no: 1, page_size: 1, status: '0' }) : Promise.resolve(null),
    ])
    statsError.value = canViewMonitor.value && statsRes.status === 'rejected'
    if (canViewMonitor.value && statsRes.status === 'fulfilled' && statsRes.value) {
      dashboardStats.value = statsRes.value
      loginTrend.value = statsRes.value.login_trend || []
    }
    if (ticketRes.status === 'fulfilled' && ticketRes.value)
      pendingTickets.value = ticketRes.value.total || 0
  }
  catch { /* silent */ }
  finally {
    loading.value = false
  }
}

async function loadNotices() {
  // 公告管理列表需要 module_system:notice:query；没有权限的用户不请求，避免 403 噪音
  if (!canQueryNotice.value) {
    recentNotices.value = []
    return
  }
  try {
    const res = await NoticeAPI.getPage({ page_no: 1, page_size: 1, status: 1 })
    recentNotices.value = res.items || []
  }
  catch { /* silent */ }
}

async function loadRecentSessions() {
  if (!canUseAi.value) {
    recentSessions.value = []
    return
  }
  try {
    const res = await ChatAPI.getSessions({ page_no: 1, page_size: 2 })
    recentSessions.value = (res.items || []).slice(0, 2)
  }
  catch { /* 最近对话失败静默隐藏，不打断首页 */ }
}

function askAi(prompt: string) {
  const text = prompt.trim()
  if (!text || !canUseAi.value)
    return
  uni.navigateTo({ url: buildAiChatUrl({ prompt: text }) })
}

function submitAiInput() {
  const text = aiInput.value.trim()
  if (!text || !canUseAi.value)
    return
  askAi(text)
  aiInput.value = ''
}

function openAiSession(id: string) {
  if (!canUseAi.value)
    return
  uni.navigateTo({ url: buildAiChatUrl({ sessionId: id }) })
}

function openAiSessionList() {
  if (!canUseAi.value)
    return
  uni.navigateTo({ url: buildAiChatUrl({ showSessions: true }) })
}

/** 首次 onReady 完成前 onShow 会先触发，用该标记避免首屏加载两次 */
let homeReady = false

function refreshHome() {
  return Promise.all([loadData(), loadNotices(), loadRecentSessions()])
}

onReady(() => {
  homeReady = true
  void refreshHome()
})

onPullDownRefresh(async () => {
  await refreshHome()
  uni.stopPullDownRefresh()
})

useTabbarActive('pages/index/index', 'index', () => {
  // 切回首页 Tab 时后台刷新数据，避免一直显示上次进入时的旧统计和旧公告
  if (homeReady)
    void refreshHome()
})

/** 星期名称常量：日期格式化是本地化逻辑而非模板文案，script 中不走 i18n */
const WEEK_ZH = ['日', '一', '二', '三', '四', '五', '六']
const WEEK_EN = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

function getDateString() {
  const now = new Date()
  const y = now.getFullYear()
  const m = now.getMonth() + 1
  const d = now.getDate()
  return locale.value.startsWith('zh')
    ? `${y}年${m}月${d}日 星期${WEEK_ZH[now.getDay()]}`
    : `${WEEK_EN[now.getDay()]}, ${m}/${d}/${y}`
}

function getGreeting() {
  const hour = new Date().getHours()
  if (hour < 6)
    return 'night'
  if (hour < 9)
    return 'morning'
  if (hour < 12)
    return 'forenoon'
  if (hour < 14)
    return 'noon'
  if (hour < 18)
    return 'afternoon'
  return 'evening'
}
</script>

<template>
  <view class="tabbar-wraper pt-3">
    <!-- 顶部通知栏：接入最新一条公告（无公告自动隐藏），点击进入公告列表 -->
    <view v-if="recentNotices.length > 0" class="mx-4">
      <wd-notice-bar
        :text="latestNotice"
        :scrollable="false"
        closable
        type="info"
        prefix="notification"
        custom-class="home-notice"
        custom-style="margin-bottom: 24px; border-radius: 12px;"
        :color="noticeBarColors.color"
        :background-color="noticeBarColors.background"
        @click="navigateTo('work-notices')"
      />
    </view>

    <!-- AI Hero：首页第一屏的提问入口 -->
    <view v-if="canUseAi" class="mx-4 mb-6">
      <view class="ai-hero">
        <view class="ai-hero__greeting">
          {{ formatMessage(t, 'aiEntry.greeting', { greeting: t(`index.${getGreeting()}`), name: userStore.userInfo?.name || t('common.admin') }) }}
        </view>
        <view class="ai-hero__date">
          {{ getDateString() }}
        </view>
        <view class="ai-hero__question">
          {{ t('aiEntry.question') }}
        </view>
        <view class="ai-hero__ask">
          <input
            v-model="aiInput"
            class="ai-hero__input"
            :placeholder="t('aiEntry.placeholder')"
            placeholder-style="color: rgba(255, 255, 255, 0.58);"
            confirm-type="send"
            @confirm="submitAiInput"
          >
          <view class="ai-hero__send" :class="{ 'is-disabled': !aiInput.trim() }" @click="submitAiInput">
            {{ t('aiEntry.ask') }}
          </view>
        </view>
        <view v-if="aiPrompts.length" class="ai-hero__prompts">
          <view
            v-for="item in aiPrompts"
            :key="item.key"
            class="ai-hero__prompt"
            @click="askAi(t(item.promptKey))"
          >
            {{ t(item.labelKey) }}
          </view>
        </view>
        <view v-if="recentSessions.length" class="ai-hero__recent">
          <view class="ai-hero__recent-head">
            <text class="ai-hero__recent-title">
              {{ t('aiEntry.recent') }}
            </text>
            <text class="ai-hero__recent-all" @click="openAiSessionList">
              {{ t('aiEntry.allSessions') }} ›
            </text>
          </view>
          <view
            v-for="session in recentSessions"
            :key="session.id"
            class="ai-hero__session"
            @click="openAiSession(session.id)"
          >
            <text class="ai-hero__session-title">
              {{ session.title }}
            </text>
            <text class="ai-hero__session-arrow">
              ›
            </text>
          </view>
        </view>
      </view>
    </view>

    <!-- 轮播 Banner（无 AI 权限时回退） -->
    <view v-if="!canUseAi" class="mx-4 mb-6">
      <wd-swiper
        :list="banners"
        height="120"
        radius="16"
        :interval="4500"
        :autoplay="!bannerPaused"
        :loop="true"
        adjust-height="none"
      >
        <template #default="{ index }">
          <view class="banner-slide" :class="banners[index].cls" aria-role="button" :aria-label="banners[index].title" @click="banners[index].onClick">
            <view class="banner-slide__scrim" />
            <view class="banner-slide__body">
              <view class="banner-slide__tag">
                <wd-tag size="small" round bg-color="rgba(15, 23, 42, 0.38)" color="#FFFFFF">
                  {{ banners[index].tag }}
                </wd-tag>
              </view>
              <view class="banner-slide__title">
                {{ banners[index].title }}
              </view>
              <view class="banner-slide__subtitle">
                {{ banners[index].subtitle }}
              </view>
              <view class="banner-slide__desc">
                {{ banners[index].desc }}
              </view>
            </view>
            <view v-if="banners[index].cta" class="banner-slide__cta">
              <text class="banner-slide__cta-text">
                {{ banners[index].cta }}
              </text>
              <text class="banner-slide__cta-arrow">
                ›
              </text>
            </view>
          </view>
        </template>
        <template #indicator="{ current, total }">
          <view class="banner-dots">
            <view
              v-for="i in total"
              :key="i"
              class="banner-dots__dot"
              :class="{ 'is-active': i === current + 1 }"
            />
          </view>
          <view
            class="banner-pause"
            aria-role="button"
            :aria-label="bannerPaused ? t('index.playBanner') : t('index.pauseBanner')"
            @click.stop="bannerPaused = !bannerPaused"
          >
            <wd-icon :name="bannerPaused ? 'play' : 'pause'" size="14px" color="#FFFFFF" />
          </view>
        </template>
      </wd-swiper>
    </view>

    <!-- 快捷入口 -->
    <view v-if="navList.length" class="wot-bg-filled-oppo mx-4 mb-6 rounded-4 p-3">
      <wd-grid :column="4" :border="false" clickable>
        <wd-grid-item
          v-for="item in navList"
          :key="item.name"
          @click="navigateTo(item.name)"
        >
          <view class="w-full flex flex-col items-center">
            <view
              class="h-11 w-11 flex items-center justify-center rounded-xl"
              :class="item.soft"
            >
              <wd-icon :name="item.icon" size="20px" :color="item.color" />
            </view>
            <view class="wot-text-text-secondary mt-1 w-full text-center text-3">
              {{ t(item.titleKey) }}
            </view>
          </view>
        </wd-grid-item>
      </wd-grid>
    </view>

    <!-- 运营概览 -->
    <view v-if="canViewMonitor" class="section-head">
      <view class="section-head__bar" />
      <text class="section-head__title">
        {{ t('index.opsOverview') }}
      </text>
    </view>
    <view v-if="statsError" class="home-error mx-4 mb-6">
      <text class="home-error__text">
        {{ t('index.loadFailed') }}
      </text>
      <view
        class="home-error__action tap-target"
        aria-role="button"
        :aria-label="t('common.retry')"
        @click="loadData"
      >
        {{ t('common.retry') }}
      </view>
    </view>
    <SkeletonPage v-if="canViewMonitor && loading && !dashboardStats" :rows="3" />
    <view v-else-if="dashboardStats" class="mx-4">
      <wd-row :gutter="12">
        <wd-col :span="8">
          <view class="stat-card wot-bg-filled-oppo">
            <view class="stat-card__icon fa-soft">
              <wd-icon name="user-group" size="20px" color="var(--wot-primary-6)" />
            </view>
            <text v-if="dashboardStats?.total_users != null" class="stat-count wot-text-primary-6">
              {{ dashboardStats.total_users }}
            </text>
            <view v-else class="wot-text-text-main text-5 font-bold">
              -
            </view>
            <view class="wot-text-text-secondary mt-1 text-3">
              {{ t('index.registered') }}
            </view>
            <view class="wot-text-text-auxiliary mt-0.5 text-3">
              {{ formatMessage(t, 'index.weekNew', { count: dashboardStats?.week_user_created ?? 0 }) }}
            </view>
          </view>
        </wd-col>
        <wd-col :span="8">
          <view class="stat-card wot-bg-filled-oppo">
            <view class="stat-card__icon wot-bg-success-surface">
              <wd-icon name="eye" size="20px" color="var(--fa-success-text)" />
            </view>
            <text v-if="dashboardStats?.online_users != null" class="stat-count fa-text-success">
              {{ dashboardStats.online_users }}
            </text>
            <view v-else class="wot-text-text-main text-5 font-bold">
              -
            </view>
            <view class="wot-text-text-secondary mt-1 text-3">
              {{ t('index.online') }}
            </view>
            <view class="wot-text-text-auxiliary mt-0.5 text-3">
              {{ t('index.currentOnline') }}
            </view>
          </view>
        </wd-col>
        <wd-col :span="8">
          <view class="stat-card wot-bg-filled-oppo">
            <view class="stat-card__icon wot-bg-warning-surface">
              <wd-icon name="clock-circle" size="20px" color="var(--fa-warning-text)" />
            </view>
            <text v-if="dashboardStats?.today_login_count != null" class="stat-count fa-text-warning">
              {{ dashboardStats.today_login_count }}
            </text>
            <view v-else class="wot-text-text-main text-5 font-bold">
              -
            </view>
            <view class="wot-text-text-secondary mt-1 text-3">
              {{ t('index.todayLogin') }}
            </view>
            <view class="wot-text-text-auxiliary mt-0.5 text-3">
              {{ formatMessage(t, 'index.independentUser', { count: dashboardStats?.today_unique_users ?? 0 }) }}
            </view>
          </view>
        </wd-col>
      </wd-row>
    </view>

    <!-- 系统监控（原数据概览 dashboard 合并，Banner 点击可滚动到此区块） -->
    <view v-if="loginTrend.length" id="monitor-section" class="mt-2">
      <view class="section-head">
        <view class="section-head__bar" />
        <text class="section-head__title">
          {{ t('index.sysMonitor') }}
        </text>
      </view>

      <!-- 登录趋势折线图 -->
      <view class="wot-bg-filled-oppo mx-4 mb-6 rounded-4 p-4">
        <view class="mb-4 flex items-center gap-2">
          <wd-text class="wot-text-text-main text-3.5" :text="t('index.loginTrend')" bold />
        </view>
        <view class="trend-rows">
          <view
            v-for="series in trendSeries"
            :key="series.key"
            class="trend-row"
            :aria-label="`${series.label}：${seriesTotal(series.values)}`"
          >
            <view class="trend-row__label">
              <view class="trend-dot" :class="`trend-dot--${series.key}`" />
              <text class="trend-row__name">
                {{ series.label }}
              </text>
            </view>
            <view class="trend-row__bars">
              <view
                v-for="(value, idx) in series.values"
                :key="idx"
                class="trend-row__bar"
                :class="`trend-row__bar--${series.key}`"
                :style="{ height: seriesHeight(series.values, value) }"
              />
            </view>
            <text class="trend-row__total">
              {{ seriesTotal(series.values) }}
            </text>
          </view>
        </view>
        <view class="trend-days">
          <text v-for="item in loginTrend" :key="item.day">
            {{ item.day.slice(5) }}
          </text>
        </view>
      </view>
    </view>

    <wd-backtop :scroll-top="scrollTop" :top="80" />
  </view>
</template>

<style lang="scss" scoped>
.home-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 12px 16px;
  border-radius: var(--fa-radius-md, 12px);
  background: var(--wot-danger-surface, #FFF0EE);
  color: #B42318;
  font-size: 12px;
}

.wot-theme-dark .home-error {
  background: rgba(241, 70, 70, 0.18);
  color: #FFB4AC;
}

.home-error__action {
  font-weight: 500;
}

/* ===== 运营概览指标卡片（图标徽章 + 数据层级） ===== */
.stat-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  box-sizing: border-box;
  padding: 16px;
  border-radius: var(--fa-radius-lg, 16px);
  overflow: hidden;

  /* 图标徽章 */
  &__icon {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    border-radius: 10px;
    margin-bottom: 12px;
    box-shadow: 0 4rpx 12rpx rgba(0, 0, 0, 0.08);
  }

  /* 数字区域（直接输出数字，避免自定义组件在 MP 下渲染异常） */
  .stat-count {
    font-size: 40rpx;
    font-weight: 700;
    line-height: 1.2;
  }
}

/* ===== 轮播 Banner（渐变装饰 + 文字布局，其余布局全部走 UnoCSS 原子类） ===== */
.banner-slide {
  position: relative;
  width: 100%;
  height: 100%;
  /* box-sizing: border-box 让 padding 算入 height，避免 flex item 溢出 swiper-item 导致内容偏上 + 底部裁切（微信 swiper-item 高度固定 100% 与 H5 swiper-item 行为不同所致） */
  box-sizing: border-box;
  padding: 36rpx 40rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: #FFFFFF;
  overflow: hidden;

  /* 深色遮罩：保证白色标题/副标题在橙、绿、浅紫渐变上仍达到 WCAG AA */
  &__scrim {
    position: absolute;
    inset: 0;
    z-index: 0;
    background: rgba(15, 23, 42, 0.58);
    pointer-events: none;
  }

  /* 装饰圆环（极光浮动动效） */
  &::before {
    content: '';
    position: absolute;
    right: -80rpx;
    top: -80rpx;
    width: 300rpx;
    height: 300rpx;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.10);
    animation: banner-orbit 7s ease-in-out infinite;
  }

  &::after {
    content: '';
    position: absolute;
    right: 40rpx;
    bottom: -120rpx;
    width: 240rpx;
    height: 240rpx;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.08);
    animation: banner-orbit 9s ease-in-out infinite reverse;
  }

  /* 极光呼吸：装饰圆环缓慢浮动，增强 Banner 层次感（transform 动画，真机性能友好） */
  @keyframes banner-orbit {
    0%, 100% { transform: translateY(0) scale(1); }
    50% { transform: translateY(-14rpx) scale(1.06); }
  }

  /* 问候 Banner：品牌卡，跟随主题色（primary），与用户卡/图表主色换肤一致；下方 ticket/stats 为语义色保留 */
  &--greet { background: linear-gradient(135deg, var(--fa-brand-blue, #4F6BFF), var(--fa-brand-violet, #6D5BFF)); }
  &--ticket { background: linear-gradient(135deg, var(--wot-orange-6), var(--wot-orange-4)); }
  &--ticket-empty { background: linear-gradient(135deg, var(--wot-green-6), var(--wot-green-4)); }
  &--stats { background: linear-gradient(135deg, var(--wot-purple-6), var(--wot-purple-4)); }

  &__body {
    position: relative;
    z-index: 1;
    display: flex;
    flex-direction: column;
    flex: 1;
    min-width: 0;
  }

  &__tag {
    align-self: flex-start;
    margin-bottom: 20rpx;
  }

  &__title {
    font-size: 40rpx;
    font-weight: 700;
    line-height: 1.3;
    margin-bottom: 8rpx;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  &__subtitle {
    font-size: 24rpx;
    color: rgba(255, 255, 255, 0.95);
    margin-bottom: 8rpx;
  }

  &__desc {
    font-size: 24rpx;
    color: rgba(255, 255, 255, 0.95);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  &__cta {
    position: relative;
    z-index: 1;
    flex-shrink: 0;
    margin-left: 24rpx;
    display: flex;
    align-items: center;
    gap: 8rpx;
    padding: 16rpx 24rpx;
    border-radius: 9999rpx;
    background: rgba(15, 23, 42, 0.38);
    border: 2rpx solid rgba(255, 255, 255, 0.35);

    &-text {
      font-size: 24rpx;
      font-weight: 500;
      color: #FFFFFF;
      white-space: nowrap;
    }

    &-arrow {
      font-size: 28rpx;
      font-weight: 400;
      color: #FFFFFF;
      line-height: 1;
    }
  }
}

.banner-pause {
  position: absolute;
  right: 16rpx;
  top: 16rpx;
  z-index: 3;
  width: 44px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: rgba(15, 23, 42, 0.38);
}

.banner-dots {
  position: absolute;
  right: 24rpx;
  bottom: 16rpx;
  display: flex;
  align-items: center;
  gap: 8rpx;

  &__dot {
    width: 10rpx;
    height: 10rpx;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.45);
    transition: all 0.3s ease;

    &.is-active {
      width: 28rpx;
      border-radius: 9999rpx;
      background: #FFFFFF;
    }
  }
}

/* 纯 CSS 柱状图：不依赖原生 canvas，首屏即可完整渲染，也不会盖住 tabbar */
.trend-rows {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.trend-row {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.trend-row__label {
  width: 58px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
}

.trend-row__name {
  font-size: 11px;
  line-height: 1.3;
  color: var(--wot-text-secondary, #4B5563);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.trend-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
}

.trend-dot--login {
  background: var(--wot-primary-6, #4F6BFF);
}

.trend-dot--visitor {
  background: var(--wot-success-main, #10B981);
}

.trend-dot--new {
  background: var(--wot-warning-main, #F59E0B);
}

.trend-row__bars {
  flex: 1;
  min-width: 0;
  height: 32px;
  display: flex;
  align-items: flex-end;
  gap: 3px;
}

.trend-row__bar {
  flex: 1;
  min-height: 2px;
  border-radius: 2px 2px 1px 1px;
  transition: height 0.35s ease;
}

.trend-row__bar--login {
  background: linear-gradient(180deg, var(--wot-primary-6, #4F6BFF), var(--wot-primary-4, #A5B3FF));
}

.trend-row__bar--visitor {
  background: linear-gradient(180deg, var(--wot-success-main, #10B981), var(--wot-success-4, #6EE7B7));
}

.trend-row__bar--new {
  background: linear-gradient(180deg, var(--wot-warning-main, #F59E0B), var(--wot-warning-4, #FCD34D));
}

.trend-row__total {
  width: 34px;
  flex-shrink: 0;
  text-align: right;
  font-size: 10px;
  line-height: 1;
  color: var(--wot-text-auxiliary, #6B7280);
  font-variant-numeric: tabular-nums;
}

.trend-days {
  display: flex;
  gap: 3px;
  margin-top: 6px;
  padding-left: 68px;
  padding-right: 44px;
}

.trend-days text {
  flex: 1;
  min-width: 0;
  text-align: center;
  font-size: 9px;
  line-height: 1.4;
  color: var(--wot-text-auxiliary, #6B7280);
  white-space: nowrap;
}

/* AI Hero：AI 主入口 */
.ai-hero {
  position: relative;
  overflow: hidden;
  box-sizing: border-box;
  padding: 32rpx;
  border-radius: 32rpx;
  background: linear-gradient(135deg, #3346cf 0%, #5b5df0 56%, #7a63f6 100%);
  box-shadow: 0 16rpx 40rpx rgba(63, 81, 181, 0.22);
  color: #ffffff;

  &::before {
    content: '';
    position: absolute;
    top: -120rpx;
    right: -90rpx;
    width: 320rpx;
    height: 320rpx;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.12);
  }

  &::after {
    content: '';
    position: absolute;
    bottom: -160rpx;
    left: -60rpx;
    width: 280rpx;
    height: 280rpx;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.07);
  }

  &__greeting,
  &__date,
  &__question,
  &__ask,
  &__prompts,
  &__recent {
    position: relative;
    z-index: 1;
  }

  &__greeting {
    font-size: 32rpx;
    font-weight: 600;
    line-height: 1.4;
  }

  &__date {
    margin-top: 6rpx;
    font-size: 22rpx;
    color: rgba(255, 255, 255, 0.66);
  }

  &__question {
    margin-top: 22rpx;
    font-size: 28rpx;
    font-weight: 500;
  }

  &__ask {
    display: flex;
    align-items: center;
    gap: 12rpx;
    margin-top: 18rpx;
  }

  &__input {
    flex: 1;
    height: 76rpx;
    box-sizing: border-box;
    padding: 0 24rpx;
    border-radius: 20rpx;
    background: rgba(255, 255, 255, 0.16);
    color: #ffffff;
    font-size: 25rpx;
  }

  &__send {
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    height: 76rpx;
    padding: 0 26rpx;
    border-radius: 20rpx;
    background: #ffffff;
    color: #4b4bdb;
    font-size: 24rpx;
    font-weight: 600;
  }

  &__send.is-disabled {
    opacity: 0.55;
  }

  &__prompts {
    display: flex;
    flex-wrap: wrap;
    gap: 12rpx;
    margin-top: 20rpx;
  }

  &__prompt {
    padding: 10rpx 22rpx;
    border: 1px solid rgba(255, 255, 255, 0.22);
    border-radius: 999rpx;
    background: rgba(255, 255, 255, 0.12);
    font-size: 22rpx;
    line-height: 1.4;
  }

  &__prompt:active {
    background: rgba(255, 255, 255, 0.24);
  }

  &__recent {
    margin-top: 24rpx;
    padding-top: 18rpx;
    border-top: 1px solid rgba(255, 255, 255, 0.14);
  }

  &__recent-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 6rpx;
  }

  &__recent-title {
    font-size: 22rpx;
    color: rgba(255, 255, 255, 0.64);
  }

  &__recent-all {
    font-size: 22rpx;
    color: rgba(255, 255, 255, 0.9);
  }

  &__session {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10rpx 0;
  }

  &__session-title {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    font-size: 25rpx;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  &__session-arrow {
    flex-shrink: 0;
    margin-left: 12rpx;
    color: rgba(255, 255, 255, 0.6);
  }
}
</style>
