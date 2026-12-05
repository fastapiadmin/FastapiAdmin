<!-- 进度条卡片 -->
<template>
  <div class="fa-card h-32 flex flex-col justify-center px-5">
    <div
      class="mb-3.5 flex items-center"
      :style="{ justifyContent: icon ? 'space-between' : 'flex-start' }"
    >
      <div
        v-if="icon"
        class="size-11 flex items-center justify-center bg-g-300 text-xl rounded-lg"
        :class="iconStyle"
      >
        <FaSvgIcon :icon="icon" class="text-2xl"></FaSvgIcon>
      </div>
      <div>
        <FaCountTo
          class="mb-1 block text-2xl font-semibold"
          :target="percentage"
          :duration="2000"
          suffix="%"
          :style="{ textAlign: icon ? 'right' : 'left' }"
        />
        <p class="text-sm text-g-500">{{ title }}</p>
      </div>
    </div>
    <!-- 例外：ElProgress 无 track 背景属性，下面 class 仅改外层轨道色 -->
    <ElProgress
      :percentage="currentPercentage"
      :stroke-width="strokeWidth"
      :show-text="false"
      :color="color"
      class="[&_.el-progress-bar__outer]:bg-[rgb(240_240_240)]"
    />
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: "FaProgressCard" });

interface Props {
  /** 进度百分比 */
  percentage: number;
  /** 标题 */
  title: string;
  /** 颜色 */
  color?: string;
  /** 图标 */
  icon?: string;
  /** 图标样式 */
  iconStyle?: string;
  /** 进度条宽度 */
  strokeWidth?: number;
}

const props = withDefaults(defineProps<Props>(), {
  strokeWidth: 5,
  color: "#67C23A",
});

const animationDuration = 500;
const currentPercentage = ref(0);
let animFrameId: number | null = null;

const animateProgress = () => {
  const startTime = Date.now();
  const startValue = currentPercentage.value;
  const endValue = props.percentage;

  const animate = () => {
    const currentTime = Date.now();
    const elapsed = currentTime - startTime;
    const progress = Math.min(elapsed / animationDuration, 1);

    currentPercentage.value = startValue + (endValue - startValue) * progress;

    if (progress < 1) {
      animFrameId = requestAnimationFrame(animate);
    }
  };

  // 取消旧动画后启动新动画
  if (animFrameId !== null) cancelAnimationFrame(animFrameId);
  animFrameId = requestAnimationFrame(animate);
};

onMounted(() => {
  animateProgress();
});

onBeforeUnmount(() => {
  if (animFrameId !== null) {
    cancelAnimationFrame(animFrameId);
    animFrameId = null;
  }
});

// 当 percentage 属性变化时重新执行动画
watch(
  () => props.percentage,
  () => {
    animateProgress();
  }
);
</script>
