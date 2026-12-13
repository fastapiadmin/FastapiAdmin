<template>
  <section id="why" class="why" aria-labelledby="why-title">
    <div class="why__inner">
      <header class="why__head">
        <p class="why__eyebrow">{{ copy.eyebrow }}</p>
        <h2 id="why-title" class="why__title">{{ copy.title }}</h2>
        <p class="why__lead">{{ copy.lead }}</p>
      </header>

      <div class="why__compare">
        <div class="why__compare-head" aria-hidden="true">
          <span>{{ copy.dimension }}</span>
          <span>{{ copy.template }}</span>
          <span class="why__brand">{{ copy.fastapiadmin }}</span>
        </div>
        <div v-for="row in copy.rows" :key="row.dimension" class="why__row">
          <span class="why__dimension">{{ row.dimension }}</span>
          <span class="why__old">{{ row.template }}</span>
          <span class="why__new">
            <span class="why__check" aria-hidden="true">✓</span>
            {{ row.fastapiadmin }}
          </span>
        </div>
      </div>

      <div class="why__footer">
        <p>{{ copy.note }}</p>
        <a :href="isEn ? '/en/guide/why' : '/guide/why'" class="why__link">
          {{ copy.link }}
          <span aria-hidden="true">→</span>
        </a>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useData } from 'vitepress'

const { lang } = useData()
const isEn = computed(() => lang.value === 'en')

const copy = computed(() => isEn.value
  ? {
      eyebrow: 'WHY FASTAPIADMIN',
      title: 'Not another admin template.',
      lead: 'A template gives you pages. FastapiAdmin gives you the delivery path: generate the CRUD, wire the permissions, connect the AI, and ship the same stack to web, H5 and mini programs.',
      dimension: 'What you need',
      template: 'Typical template',
      fastapiadmin: 'FastapiAdmin',
      rows: [
        { dimension: 'CRUD delivery', template: 'Hand-write controller, service, model and page', fastapiadmin: 'Pick a table, generate the full stack' },
        { dimension: 'Permissions', template: 'Menu-level login checks', fastapiadmin: 'Menu, button and data-level RBAC' },
        { dimension: 'AI capability', template: 'A chat box bolted onto the UI', fastapiadmin: 'Agent, team and workflow orchestration' },
        { dimension: 'Client coverage', template: 'A single web admin', fastapiadmin: 'Web, H5 and mini programs from one repo' },
        { dimension: 'Go live', template: 'A long deployment checklist', fastapiadmin: 'One Docker Compose command' },
      ],
      note: 'Open source, type-shared, and designed to be extended — not locked behind a template marketplace.',
      link: 'Read the full rationale',
    }
  : {
      eyebrow: '为什么是 FastapiAdmin',
      title: '不是又一个后台模板。',
      lead: '普通模板给你页面；FastapiAdmin 给你一条交付路径：生成 CRUD、接好权限、接入 AI，再把同一套能力交付到 Web、H5 和小程序。',
      dimension: '你需要的能力',
      template: '普通后台模板',
      fastapiadmin: 'FastapiAdmin',
      rows: [
        { dimension: 'CRUD 交付', template: '手写 Controller、Service、Model 和页面', fastapiadmin: '选一张表，生成全栈 CRUD' },
        { dimension: '权限', template: '只做菜单级登录校验', fastapiadmin: '菜单、按钮、数据三级 RBAC' },
        { dimension: 'AI 能力', template: '在界面里外挂一个聊天框', fastapiadmin: 'Agent、团队与 Workflow 可编排' },
        { dimension: '端覆盖', template: '只有一套 Web 后台', fastapiadmin: 'Web、H5、小程序同仓库交付' },
        { dimension: '上线', template: '一长串部署清单', fastapiadmin: 'Docker Compose 一条命令' },
      ],
      note: '开源、类型共享、为二次开发而设计，而不是被模板市场锁死。',
      link: '查看完整选型理由',
    })
</script>

<style scoped>
.why {
  position: relative;
  scroll-margin-top: calc(var(--vp-nav-height) + 1rem);
  padding: 3rem 1.5rem 4rem;
}

.why__inner {
  max-width: 1152px;
  margin: 0 auto;
}

.why__head {
  max-width: 760px;
  margin-bottom: 2rem;
}

.why__eyebrow {
  margin: 0 0 0.75rem;
  color: var(--vp-eyebrow-color);
  font-size: 0.76rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.why__title {
  margin: 0;
  color: var(--vp-home-text-1);
  font-size: clamp(1.85rem, 3.6vw, 2.65rem);
  font-weight: 750;
  letter-spacing: -0.04em;
  line-height: 1.16;
}

.why__lead {
  max-width: 680px;
  margin: 1rem 0 0;
  color: var(--vp-home-text-2);
  font-size: 0.98rem;
  line-height: 1.75;
}

.why__compare {
  overflow: hidden;
  background: var(--vp-home-card-bg);
  border: 1px solid var(--vp-home-card-border);
  border-radius: var(--vp-radius-lg);
}

.why__compare-head,
.why__row {
  display: grid;
  grid-template-columns: minmax(120px, 0.7fr) minmax(0, 1fr) minmax(0, 1.15fr);
  gap: 1rem;
  align-items: center;
  padding: 0.95rem 1.25rem;
}

.why__compare-head {
  color: var(--vp-home-text-3);
  font-size: 0.74rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  background: color-mix(in srgb, var(--vp-home-text-3) 6%, transparent);
}

.why__brand {
  color: var(--vp-c-indigo);
}

.why__row {
  border-top: 1px solid var(--vp-home-card-border);
  font-size: 0.88rem;
  line-height: 1.55;
}

.why__dimension {
  color: var(--vp-home-text-3);
  font-size: 0.8rem;
  font-weight: 600;
}

.why__old {
  color: var(--vp-home-text-3);
}

.why__new {
  display: flex;
  gap: 0.5rem;
  align-items: flex-start;
  color: var(--vp-home-text-1);
  font-weight: 600;
}

.why__check {
  display: inline-grid;
  flex: 0 0 auto;
  width: 1.1rem;
  height: 1.1rem;
  margin-top: 0.15rem;
  color: #fff;
  font-size: 0.65rem;
  background: var(--vp-brand-gradient);
  border-radius: 50%;
  place-items: center;
}

.why__footer {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem 1.5rem;
  align-items: center;
  justify-content: space-between;
  padding-top: 1.25rem;
}

.why__footer p {
  margin: 0;
  color: var(--vp-home-text-3);
  font-size: 0.82rem;
}

.why__link {
  color: var(--vp-c-indigo);
  font-size: 0.86rem;
  font-weight: 650;
  text-decoration: none;
}

.why__link:hover span {
  margin-left: 2px;
}

@media (max-width: 720px) {
  .why {
    padding: 2rem 1rem 3rem;
  }

  .why__compare-head {
    display: none;
  }

  .why__row {
    grid-template-columns: 1fr;
    gap: 0.35rem;
    padding: 0.9rem 1rem;
  }

  .why__dimension {
    margin-top: 0.4rem;
    font-size: 0.72rem;
  }

  .why__old {
    font-size: 0.8rem;
  }

  .why__old::before {
    content: '模板：';
    color: var(--vp-home-text-3);
  }
}
</style>
