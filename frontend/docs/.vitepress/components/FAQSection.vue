<template>
  <section id="faq" class="faq" aria-labelledby="faq-title">
    <div class="faq__inner">
      <header class="faq__head">
        <p class="faq__eyebrow">{{ copy.eyebrow }}</p>
        <h2 id="faq-title" class="faq__title">{{ copy.title }}</h2>
        <p class="faq__lead">{{ copy.lead }}</p>
      </header>

      <div class="faq__list">
        <details v-for="item in copy.items" :key="item.question" class="faq__item">
          <summary>
            <span>{{ item.question }}</span>
            <span class="faq__plus" aria-hidden="true">+</span>
          </summary>
          <p>{{ item.answer }}</p>
        </details>
      </div>

      <p class="faq__more">
        {{ copy.more }}
        <a :href="isEn ? '/en/guide/start' : '/guide/start'">{{ copy.link }} →</a>
      </p>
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
      eyebrow: 'FAQ',
      title: 'A few things worth knowing.',
      lead: 'Short answers before you clone, deploy or extend it.',
      items: [
        {
          question: 'Is this just another admin template?',
          answer: 'No. It ships the full delivery path: type-shared API and UI, AI-assisted CRUD generation, menu/button/data RBAC, and a deployable Web/H5/mini-program stack. You can start from a template, but you are not locked into a page marketplace.',
        },
        {
          question: 'Can I use it as a production starting point?',
          answer: 'Yes. The repository includes Docker Compose, PostgreSQL/Redis configuration, migrations, audit logs and permission boundaries. Read the deployment guide and treat it as a foundation to harden, not a finished product for every compliance regime.',
        },
        {
          question: 'What does the AI part actually do?',
          answer: 'It can turn a database table into a full-stack CRUD slice, and the AI module provides agents, teams and workflows. The code stays inspectable and owned by your repository; AI does not bypass your RBAC rules.',
        },
        {
          question: 'How hard is a second development pass?',
          answer: 'The backend uses FastAPI, SQLAlchemy 2.0 and Pydantic; the frontend uses Vue 3, TypeScript and Element Plus. Domain modules, handlers and shared types have explicit extension points, so you can replace a piece without forking the whole stack.',
        },
      ],
      more: 'Still deciding?',
      link: 'Read the five-minute setup',
    }
  : {
      eyebrow: '常见问题',
      title: '先把几个关键问题说清楚。',
      lead: '在你 clone、部署或二次开发之前，先看这几个答案。',
      items: [
        {
          question: '它和普通后台模板有什么区别？',
          answer: '普通模板给你页面；FastapiAdmin 给的是交付路径：前后端类型共享、AI 辅助生成 CRUD、菜单/按钮/数据三级权限，以及可部署的 Web/H5/小程序全栈。它不是页面市场，也不会把你锁在某个模板里。',
        },
        {
          question: '可以直接当生产项目起点吗？',
          answer: '可以。仓库包含 Docker Compose、PostgreSQL/Redis 配置、数据库迁移、操作审计和权限边界。建议把它当作需要继续加固的底座，而不是适用于所有合规场景的成品。',
        },
        {
          question: 'AI 部分具体能做什么？',
          answer: '它可以把数据库表生成全栈 CRUD，也提供 Agent、团队和 Workflow 编排。生成的代码归你的仓库所有、可审查；AI 执行不会绕过现有 RBAC。',
        },
        {
          question: '二次开发难度大吗？',
          answer: '后端是 FastAPI、SQLAlchemy 2.0、Pydantic；前端是 Vue 3、TypeScript、Element Plus。领域模块、handler 和共享类型都有明确扩展点，可以替换局部而不必 fork 整个栈。',
        },
      ],
      more: '还想继续了解？',
      link: '阅读 5 分钟快速开始',
    })
</script>

<style scoped>
.faq {
  padding: 3rem 1.5rem 4rem;
}

.faq__inner {
  max-width: 960px;
  margin: 0 auto;
}

.faq__head {
  max-width: 680px;
  margin-bottom: 1.75rem;
}

.faq__eyebrow {
  margin: 0 0 0.75rem;
  color: var(--vp-eyebrow-color);
  font-size: 0.76rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.faq__title {
  margin: 0;
  color: var(--vp-home-text-1);
  font-size: clamp(1.7rem, 3.4vw, 2.4rem);
  font-weight: 750;
  letter-spacing: -0.04em;
  line-height: 1.2;
}

.faq__lead {
  margin: 0.85rem 0 0;
  color: var(--vp-home-text-2);
  font-size: 0.95rem;
  line-height: 1.7;
}

.faq__list {
  overflow: hidden;
  background: var(--vp-home-card-bg);
  border: 1px solid var(--vp-home-card-border);
  border-radius: var(--vp-radius-lg);
}

.faq__item + .faq__item {
  border-top: 1px solid var(--vp-home-card-border);
}

.faq__item summary {
  display: flex;
  gap: 1rem;
  align-items: center;
  justify-content: space-between;
  padding: 1rem 1.25rem;
  color: var(--vp-home-text-1);
  font-size: 0.92rem;
  font-weight: 650;
  cursor: pointer;
  list-style: none;
}

.faq__item summary::-webkit-details-marker {
  display: none;
}

.faq__plus {
  flex: none;
  color: var(--vp-c-indigo);
  font-size: 1.2rem;
  font-weight: 400;
  transition: transform 0.2s ease;
}

.faq__item[open] .faq__plus {
  transform: rotate(45deg);
}

.faq__item p {
  max-width: 780px;
  margin: 0;
  padding: 0 1.25rem 1.15rem;
  color: var(--vp-home-text-2);
  font-size: 0.88rem;
  line-height: 1.75;
}

.faq__more {
  margin: 1rem 0 0;
  color: var(--vp-home-text-3);
  font-size: 0.84rem;
  text-align: center;
}

.faq__more a {
  color: var(--vp-c-indigo);
  font-weight: 650;
  text-decoration: none;
}

@media (max-width: 640px) {
  .faq {
    padding: 2rem 1rem 3rem;
  }
}
</style>
