<template>
  <section class="home-hero" aria-labelledby="home-hero-title">
    <div class="home-hero__glow home-hero__glow--one" aria-hidden="true" />
    <div class="home-hero__glow home-hero__glow--two" aria-hidden="true" />

    <div class="home-hero__meteors" aria-hidden="true">
      <span
        v-for="(meteor, index) in meteors"
        :key="index"
        class="home-hero__meteor"
        :style="{
          '--meteor-x': `${meteor.x}%`,
          '--meteor-delay': `${meteor.delay}s`,
          '--meteor-duration': `${meteor.duration}s`,
          '--meteor-size': `${meteor.size}px`,
        }"
      />
    </div>

    <div class="home-hero__content">
      <span class="home-hero__eyebrow">
        <span class="home-hero__eyebrow-dot" />
        FASTAPI + VUE 3 · AI-NATIVE ADMIN
      </span>

      <h1 id="home-hero-title" class="home-hero__title">
        把后台底座，<br />
        <em>变成产品力。</em>
      </h1>

      <p class="home-hero__subtitle">
        流程编排、AI 代码生成、RBAC
        与三端交付，一套代码完成。不是又一个后台模板，而是能直接交付业务的工程底座。
      </p>

      <div class="home-hero__actions">
        <ElButton class="home-hero__primary" size="large" @click="go('/task/workflow')">
          打开流程编排
          <FaSvgIcon icon="ri:arrow-right-line" class="ml-1.5" />
        </ElButton>
        <ElButton class="home-hero__secondary" size="large" @click="go('/generator/gencode')">
          生成一个模块
        </ElButton>
        <button type="button" class="home-hero__text-link" @click="go('/ai/chat')">
          和 AI 助手聊聊
          <FaSvgIcon icon="ri:arrow-up-right-line" />
        </button>
      </div>

      <div class="home-hero__meta">
        <span>三端同源</span>
        <i />
        <span>RBAC + 数据权限</span>
        <i />
        <span>Vue Flow 编排</span>
        <i />
        <span>AI 工具调用</span>
      </div>
    </div>

    <div class="home-hero__visual" aria-hidden="true">
      <div class="hero-flow">
        <div class="hero-flow__head">
          <span>ORCHESTRATION / LIVE</span>
          <span class="hero-flow__status"><i />运行中</span>
        </div>

        <div class="hero-flow__node hero-flow__node--trigger">
          <span class="hero-flow__icon"><FaSvgIcon icon="ri:play-circle-line" /></span>
          <div>
            <strong>触发器</strong>
            <small>每天 09:00 · Cron</small>
          </div>
          <span class="hero-flow__tag">TRIGGER</span>
        </div>
        <span class="hero-flow__connector"><i /></span>

        <div class="hero-flow__node">
          <span class="hero-flow__icon hero-flow__icon--violet">
            <FaSvgIcon icon="ri:sparkling-line" />
          </span>
          <div>
            <strong>AI 生成巡检字段</strong>
            <small>结构化输出 · JSON</small>
          </div>
          <span class="hero-flow__tag">AI</span>
        </div>
        <span class="hero-flow__connector"><i /></span>

        <div class="hero-flow__node hero-flow__node--branch">
          <span class="hero-flow__icon hero-flow__icon--amber">
            <FaSvgIcon icon="ri:git-branch-line" />
          </span>
          <div>
            <strong>条件分支</strong>
            <small>异常率 &gt; 5% ?</small>
          </div>
          <span class="hero-flow__tag">CONDITION</span>
        </div>
        <span class="hero-flow__connector"><i /></span>

        <div class="hero-flow__node hero-flow__node--success">
          <span class="hero-flow__icon hero-flow__icon--green">
            <FaSvgIcon icon="ri:rocket-line" />
          </span>
          <div>
            <strong>发布工单 + 通知</strong>
            <small>Webhook · 企业微信</small>
          </div>
          <span class="hero-flow__tag">ACTION</span>
        </div>

        <div class="hero-flow__foot">
          <span>5 节点 · 3 分支</span>
          <span>LAST RUN 08:12 · 1.2s</span>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { useRouter } from "vue-router";

defineOptions({ name: "HomeHero" });

const router = useRouter();

// 旧首页的流星雨效果只在暗色模式可见；这里固定放在深色 Hero 内，
// 保证任何主题下首屏都有同一套动效。
const meteors = Array.from({ length: 16 }, (_, index) => ({
  x: (index * 37 + 9) % 100,
  delay: Number((((index * 1.7) % 6) + 0.4).toFixed(2)),
  duration: 4 + (index % 5) * 0.75,
  size: index % 4 === 0 ? 2 : 1,
}));

function go(path: string) {
  void router.push(path);
}
</script>

<style scoped lang="scss">
.home-hero {
  position: relative;
  isolation: isolate;
  display: grid;
  grid-template-columns: minmax(0, 1.08fr) minmax(360px, 0.92fr);
  gap: 28px;
  align-items: center;
  overflow: hidden;
  padding: 38px 40px;
  color: #f3fff8;
  background:
    radial-gradient(circle at 84% 12%, rgb(89 255 180 / 18%), transparent 34%),
    radial-gradient(circle at 12% 92%, rgb(84 163 255 / 13%), transparent 38%),
    linear-gradient(135deg, #081b18 0%, #0b2823 54%, #0a1f1d 100%);
  border: 1px solid rgb(137 255 197 / 16%);
  border-radius: 20px;
  box-shadow: 0 18px 50px rgb(3 20 15 / 18%);
}

.home-hero__glow {
  position: absolute;
  z-index: -1;
  border-radius: 999px;
  filter: blur(12px);
  opacity: 0.55;
  pointer-events: none;
}

.home-hero__glow--one {
  top: -90px;
  right: 14%;
  width: 260px;
  height: 260px;
  background: rgb(103 255 180 / 20%);
}

.home-hero__glow--two {
  bottom: -140px;
  left: 12%;
  width: 320px;
  height: 320px;
  background: rgb(78 148 255 / 16%);
}

.home-hero__meteors {
  position: absolute;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  pointer-events: none;
}

.home-hero__meteor {
  position: absolute;
  top: -80px;
  left: var(--meteor-x);
  width: var(--meteor-size);
  height: 70px;
  background: linear-gradient(
    to bottom,
    rgb(198 255 220 / 78%),
    rgb(168 248 180 / 18%),
    transparent
  );
  border-radius: 99px;
  opacity: 0;
  transform: rotate(-45deg);
  animation: hero-meteor-fall var(--meteor-duration) linear infinite;
  animation-delay: var(--meteor-delay);
}

.home-hero__content {
  position: relative;
  z-index: 1;
  max-width: 680px;
}

.home-hero__eyebrow {
  display: inline-flex;
  gap: 8px;
  align-items: center;
  padding: 6px 10px;
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 10px;
  letter-spacing: 0.14em;
  color: rgb(192 255 220 / 72%);
  background: rgb(255 255 255 / 6%);
  border: 1px solid rgb(168 255 210 / 18%);
  border-radius: 999px;
}

.home-hero__eyebrow-dot {
  width: 6px;
  height: 6px;
  background: #8dffb8;
  border-radius: 50%;
  box-shadow: 0 0 0 4px rgb(141 255 184 / 13%);
}

.home-hero__title {
  margin: 20px 0 14px;
  font-size: clamp(30px, 3.2vw, 46px);
  font-weight: 700;
  line-height: 1.12;
  letter-spacing: -0.035em;
  color: #f6fff9;
}

.home-hero__title em {
  font-style: normal;
  color: #a8f8b4;
}

.home-hero__subtitle {
  max-width: 560px;
  margin: 0;
  font-size: 13.5px;
  line-height: 1.85;
  color: rgb(220 255 234 / 68%);
}

.home-hero__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-top: 24px;
}

.home-hero__actions :deep(.el-button) {
  height: 40px;
  padding: 0 18px;
  font-size: 12.5px;
  font-weight: 600;
  border-radius: 9px;
}

.home-hero__primary {
  color: #0a211a !important;
  background: #a8f8b4 !important;
  border-color: #a8f8b4 !important;
}

.home-hero__primary:hover {
  background: #c3ffcd !important;
  border-color: #c3ffcd !important;
}

.home-hero__secondary {
  color: #e8fff0 !important;
  background: rgb(255 255 255 / 7%) !important;
  border-color: rgb(198 255 220 / 24%) !important;
}

.home-hero__secondary:hover {
  background: rgb(255 255 255 / 12%) !important;
}

.home-hero__text-link {
  display: inline-flex;
  gap: 4px;
  align-items: center;
  padding: 0 4px;
  font-size: 12px;
  color: rgb(210 255 225 / 72%);
  cursor: pointer;
  background: transparent;
  border: 0;
}

.home-hero__text-link:hover {
  color: #b9ffca;
}

.home-hero__text-link svg {
  font-size: 13px;
}

.home-hero__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 9px;
  align-items: center;
  margin-top: 24px;
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 9.5px;
  letter-spacing: 0.04em;
  color: rgb(196 255 216 / 52%);
}

.home-hero__meta i {
  width: 3px;
  height: 3px;
  background: rgb(168 255 196 / 42%);
  border-radius: 50%;
}

.home-hero__visual {
  position: relative;
  z-index: 1;
  min-width: 0;
}

.hero-flow {
  width: min(100%, 390px);
  margin-left: auto;
  padding: 16px;
  background: rgb(7 28 23 / 72%);
  border: 1px solid rgb(151 255 197 / 16%);
  border-radius: 14px;
  box-shadow: 0 20px 50px rgb(0 0 0 / 24%);
  backdrop-filter: blur(8px);
}

.hero-flow__head,
.hero-flow__foot {
  display: flex;
  gap: 10px;
  align-items: center;
  justify-content: space-between;
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 8.5px;
  letter-spacing: 0.08em;
  color: rgb(196 255 216 / 46%);
}

.hero-flow__head {
  padding: 1px 2px 12px;
}

.hero-flow__foot {
  padding: 12px 2px 1px;
  border-top: 1px solid rgb(165 255 202 / 10%);
}

.hero-flow__status {
  display: inline-flex;
  gap: 5px;
  align-items: center;
  color: #a8f8b4;
}

.hero-flow__status i {
  width: 5px;
  height: 5px;
  background: currentcolor;
  border-radius: 50%;
  animation: hero-pulse 2s ease-in-out infinite;
}

.hero-flow__node {
  display: flex;
  gap: 9px;
  align-items: center;
  min-width: 0;
  padding: 9px 10px;
  background: rgb(255 255 255 / 5%);
  border: 1px solid rgb(170 255 205 / 13%);
  border-radius: 9px;
}

.hero-flow__node--trigger {
  border-color: rgb(168 248 180 / 26%);
}

.hero-flow__node--success {
  background: rgb(130 255 172 / 6%);
  border-color: rgb(168 248 180 / 20%);
}

.hero-flow__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 27px;
  height: 27px;
  font-size: 14px;
  color: #9ef7b2;
  background: rgb(129 255 170 / 9%);
  border-radius: 7px;
}

.hero-flow__icon--violet {
  color: #cabcff;
  background: rgb(178 158 255 / 10%);
}

.hero-flow__icon--amber {
  color: #ffd18a;
  background: rgb(255 190 92 / 10%);
}

.hero-flow__icon--green {
  color: #a8f8b4;
  background: rgb(129 255 170 / 10%);
}

.hero-flow__node > div {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  gap: 2px;
}

.hero-flow__node strong {
  overflow: hidden;
  font-size: 10.5px;
  font-weight: 600;
  color: rgb(243 255 248 / 92%);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.hero-flow__node small {
  overflow: hidden;
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 8.5px;
  color: rgb(196 255 216 / 42%);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.hero-flow__tag {
  flex: none;
  padding: 3px 5px;
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 7.5px;
  letter-spacing: 0.06em;
  color: rgb(196 255 216 / 48%);
  background: rgb(255 255 255 / 4%);
  border: 1px solid rgb(170 255 205 / 10%);
  border-radius: 4px;
}

.hero-flow__connector {
  position: relative;
  display: block;
  width: 1px;
  height: 17px;
  margin-left: 23px;
  background: linear-gradient(rgb(168 248 180 / 28%), rgb(168 248 180 / 8%));
}

.hero-flow__connector i {
  position: absolute;
  bottom: -1px;
  left: 50%;
  width: 5px;
  height: 5px;
  background: #a8f8b4;
  border-radius: 50%;
  transform: translateX(-50%);
  box-shadow: 0 0 8px rgb(168 248 180 / 60%);
}

@keyframes hero-meteor-fall {
  0% {
    opacity: 0;
    transform: translate(0, -80px) rotate(-45deg);
  }

  8% {
    opacity: 0.85;
  }

  82% {
    opacity: 0.35;
  }

  100% {
    opacity: 0;
    transform: translate(420px, 390px) rotate(-45deg);
  }
}

@keyframes hero-pulse {
  0%,
  100% {
    opacity: 1;
    transform: scale(1);
  }

  50% {
    opacity: 0.45;
    transform: scale(0.8);
  }
}

@media (prefers-reduced-motion: reduce) {
  .hero-flow__status i,
  .home-hero__meteor {
    animation: none;
  }

  .home-hero__meteor {
    display: none;
  }
}

@media (width <= 1100px) {
  .home-hero {
    grid-template-columns: 1fr;
    gap: 24px;
  }

  .hero-flow {
    width: 100%;
    margin: 0;
  }
}

@media (width <= 640px) {
  .home-hero {
    padding: 26px 20px;
    border-radius: 14px;
  }

  .home-hero__actions {
    align-items: stretch;
  }

  .home-hero__actions :deep(.el-button) {
    flex: 1;
    min-width: 0;
  }

  .home-hero__text-link {
    width: 100%;
    padding-top: 4px;
  }

  .home-hero__meta {
    gap: 7px;
    line-height: 1.8;
  }
}
</style>
