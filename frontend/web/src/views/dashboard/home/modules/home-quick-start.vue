<template>
  <section class="fa-card home-quick">
    <div class="home-quick__head">
      <div>
        <h4>快速开始</h4>
        <p>从最值得体验的能力开始</p>
      </div>
      <span class="home-quick__hint">3 个入口</span>
    </div>

    <div class="home-quick__list">
      <button
        v-for="item in items"
        :key="item.title"
        type="button"
        class="home-quick__item"
        @click="go(item.path)"
      >
        <span class="home-quick__icon" :class="`is-${item.tone}`">
          <FaSvgIcon :icon="item.icon" />
        </span>
        <span class="home-quick__copy">
          <strong>{{ item.title }}</strong>
          <small>{{ item.description }}</small>
        </span>
        <FaSvgIcon icon="ri:arrow-right-up-line" class="home-quick__arrow" />
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { useRouter } from "vue-router";

defineOptions({ name: "HomeQuickStart" });

const router = useRouter();
const items = [
  {
    title: "打开流程编排",
    description: "用画布串起触发器、AI 与条件分支",
    icon: "ri:git-branch-line",
    tone: "primary",
    path: "/task/workflow",
  },
  {
    title: "生成一个模块",
    description: "选表、配字段，直接生成前后端代码",
    icon: "ri:sparkling-line",
    tone: "violet",
    path: "/generator/gencode",
  },
  {
    title: "和 AI 助手聊聊",
    description: "查询服务器、任务和 Redis，只读工具",
    icon: "ri:robot-2-line",
    tone: "info",
    path: "/ai/chat",
  },
];

function go(path: string) {
  void router.push(path);
}
</script>

<style scoped lang="scss">
.home-quick {
  padding: 14px 16px;
}

.home-quick__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  padding-bottom: 8px;
}

.home-quick__head h4 {
  margin: 0;
  font-size: 13px;
  font-weight: 650;
  color: var(--el-text-color-primary);
}

.home-quick__head p {
  margin: 2px 0 0;
  font-size: 10px;
  color: var(--el-text-color-placeholder);
}

.home-quick__hint {
  font-family: var(--fa-font-mono, ui-monospace, monospace);
  font-size: 8.5px;
  color: var(--el-text-color-placeholder);
}

.home-quick__list {
  display: flex;
  flex-direction: column;
}

.home-quick__item {
  display: flex;
  gap: 9px;
  align-items: center;
  padding: 8px 4px;
  color: inherit;
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: 0;
  border-radius: 8px;
}

.home-quick__item:hover {
  background: var(--fa-surface-2);
}

.home-quick__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 28px;
  height: 28px;
  font-size: 14px;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border-radius: 8px;
}

.home-quick__icon.is-violet {
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, var(--fa-surface));
}

.home-quick__icon.is-info {
  color: var(--el-color-info);
  background: var(--el-color-info-light-9);
}

.home-quick__copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  gap: 1px;
}

.home-quick__copy strong,
.home-quick__copy small {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.home-quick__copy strong {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.home-quick__copy small {
  font-size: 9.5px;
  color: var(--el-text-color-placeholder);
}

.home-quick__arrow {
  flex: none;
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

.home-quick__item:hover .home-quick__arrow {
  color: var(--el-color-primary);
}
</style>
