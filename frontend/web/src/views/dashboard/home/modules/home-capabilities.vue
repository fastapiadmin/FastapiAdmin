<template>
  <section class="home-capabilities">
    <div class="home-capabilities__head">
      <div>
        <span class="home-capabilities__eyebrow">WHAT'S INSIDE</span>
        <h2>不止是 CRUD 后台</h2>
      </div>
      <span class="home-capabilities__count">04 / CAPABILITIES</span>
    </div>

    <div class="home-capabilities__grid">
      <button
        v-for="item in items"
        :key="item.tag"
        type="button"
        class="cap-card"
        @click="go(item.path)"
      >
        <span class="cap-card__icon" :class="`cap-card__icon--${item.tone}`">
          <FaSvgIcon :icon="item.icon" />
        </span>
        <span class="cap-card__body">
          <span class="cap-card__tag">{{ item.tag }}</span>
          <strong>{{ item.title }}</strong>
          <small>{{ item.description }}</small>
        </span>
        <FaSvgIcon icon="ri:arrow-right-up-line" class="cap-card__arrow" />
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { useRouter } from "vue-router";

defineOptions({ name: "HomeCapabilities" });

const router = useRouter();

const items = [
  {
    tag: "ORCHESTRATION",
    title: "流程编排",
    description: "Vue Flow 画布、条件分支、运行日志与内置处理器。",
    icon: "ri:git-branch-line",
    tone: "green",
    path: "/task/workflow",
  },
  {
    tag: "AI CODEGEN",
    title: "AI 代码生成",
    description: "选表 → 字段配置 → 前后端代码，直接生成可运行模块。",
    icon: "ri:sparkling-line",
    tone: "violet",
    path: "/generator/gencode",
  },
  {
    tag: "AI TOOLS",
    title: "AI 助手",
    description: "会话记忆 + 只读工具调用，能查服务器、任务和 Redis。",
    icon: "ri:robot-2-line",
    tone: "blue",
    path: "/ai/chat",
  },
  {
    tag: "RBAC",
    title: "权限与审计",
    description: "菜单/按钮/数据三级权限，操作日志与登录审计开箱即用。",
    icon: "ri:shield-check-line",
    tone: "amber",
    path: "/system/role",
  },
];

function go(path: string) {
  void router.push(path);
}
</script>

<style scoped lang="scss">
.home-capabilities {
  padding: 2px 2px 0;
}

.home-capabilities__head {
  display: flex;
  gap: 16px;
  align-items: flex-end;
  justify-content: space-between;
  margin: 2px 2px 12px;
}

.home-capabilities__eyebrow {
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 9px;
  letter-spacing: 0.12em;
  color: var(--el-text-color-placeholder);
}

.home-capabilities h2 {
  margin: 5px 0 0;
  font-size: 18px;
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--el-text-color-primary);
}

.home-capabilities__count {
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 9px;
  letter-spacing: 0.08em;
  color: var(--el-text-color-placeholder);
}

.home-capabilities__grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.cap-card {
  position: relative;
  display: flex;
  gap: 11px;
  align-items: flex-start;
  min-width: 0;
  padding: 14px;
  color: inherit;
  text-align: left;
  cursor: pointer;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 11px;
  transition:
    border-color 0.18s ease,
    box-shadow 0.18s ease,
    transform 0.18s ease;
}

.cap-card:hover {
  transform: translateY(-2px);
  border-color: var(--el-color-primary-light-5);
  box-shadow: 0 8px 22px rgb(0 0 0 / 6%);
}

.cap-card__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 30px;
  height: 30px;
  font-size: 15px;
  color: var(--el-color-success);
  background: var(--el-color-success-light-9);
  border-radius: 8px;
}

.cap-card__icon--violet {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}

.cap-card__icon--blue {
  color: var(--el-color-info);
  background: var(--el-color-info-light-9);
}

.cap-card__icon--amber {
  color: var(--el-color-warning);
  background: var(--el-color-warning-light-9);
}

.cap-card__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  gap: 3px;
}

.cap-card__tag {
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 8px;
  letter-spacing: 0.08em;
  color: var(--el-text-color-placeholder);
}

.cap-card strong {
  font-size: 12px;
  font-weight: 650;
  color: var(--el-text-color-primary);
}

.cap-card small {
  display: -webkit-box;
  overflow: hidden;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--el-text-color-secondary);
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.cap-card__arrow {
  flex: none;
  margin-top: 1px;
  font-size: 13px;
  color: var(--el-text-color-placeholder);
  transition: color 0.18s ease;
}

.cap-card:hover .cap-card__arrow {
  color: var(--el-color-primary);
}

@media (width <= 1200px) {
  .home-capabilities__grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (width <= 640px) {
  .home-capabilities__grid {
    grid-template-columns: 1fr;
  }

  .home-capabilities__count {
    display: none;
  }
}
</style>
