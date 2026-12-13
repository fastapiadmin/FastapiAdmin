<template>
  <section class="hero-metrics" :aria-label="isEn ? 'FastapiAdmin at a glance' : 'FastapiAdmin 核心指标'">
    <div class="hero-metrics__inner">
      <div v-for="metric in metrics" :key="metric.label" class="hero-metrics__item">
        <strong>{{ metric.value }}</strong>
        <span>{{ metric.label }}</span>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useData } from 'vitepress'

const { lang } = useData()
const isEn = computed(() => lang.value === 'en')

const metrics = computed(() => isEn.value
  ? [
      { value: '200+', label: 'REST endpoints' },
      { value: '3', label: 'clients, one repo' },
      { value: '3 levels', label: 'RBAC control' },
      { value: '1 command', label: 'to go live' },
    ]
  : [
      { value: '200+', label: 'REST 接口' },
      { value: '3 端', label: 'Web / H5 / 小程序' },
      { value: '3 级', label: '菜单 / 按钮 / 数据权限' },
      { value: '1 条', label: 'Docker 命令上线' },
    ])
</script>

<style scoped>
.hero-metrics {
  padding: 0 1.5rem;
}

.hero-metrics__inner {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  max-width: 960px;
  margin: 0 auto;
  overflow: hidden;
  background: var(--vp-home-card-bg);
  border: 1px solid var(--vp-home-card-border);
  border-radius: var(--vp-radius-lg);
  backdrop-filter: blur(12px);
}

.hero-metrics__item {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  align-items: center;
  padding: 1rem 0.75rem;
  text-align: center;
}

.hero-metrics__item + .hero-metrics__item {
  border-left: 1px solid var(--vp-home-card-border);
}

.hero-metrics__item strong {
  color: var(--vp-home-text-1);
  font-size: clamp(1.1rem, 2.5vw, 1.45rem);
  font-weight: 750;
  letter-spacing: -0.03em;
  line-height: 1.2;
}

.hero-metrics__item span {
  color: var(--vp-home-text-3);
  font-size: 0.76rem;
  line-height: 1.45;
}

@media (max-width: 640px) {
  .hero-metrics__inner {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .hero-metrics__item:nth-child(3) {
    border-left: none;
  }

  .hero-metrics__item:nth-child(n + 3) {
    border-top: 1px solid var(--vp-home-card-border);
  }
}
</style>
