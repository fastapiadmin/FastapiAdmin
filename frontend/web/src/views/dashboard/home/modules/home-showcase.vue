<template>
  <FaCarousel height="180px" :interval="6500" class="home-showcase">
    <ElCarouselItem v-for="slide in slides" :key="slide.key">
      <FaBasicBanner
        height="100%"
        :title="slide.title"
        :subtitle="slide.subtitle"
        title-color="#f4fff8"
        subtitle-color="rgb(220 255 234 / 68%)"
        :box-style="slide.boxStyle"
        :meteor-config="{ enabled: true, count: 12 }"
        :button-config="{
          show: true,
          text: slide.button,
          color: slide.buttonColor,
          textColor: slide.buttonTextColor,
          radius: '8px',
        }"
        :decoration="false"
        @click="go(slide.path)"
        @button-click="go(slide.path)"
      />
    </ElCarouselItem>
  </FaCarousel>
</template>

<script setup lang="ts">
import { useRouter } from "vue-router";

defineOptions({ name: "HomeShowcase" });

const router = useRouter();

const slides = [
  {
    key: "workflow",
    title: "把流程画出来，而不是写死在代码里",
    subtitle: "Vue Flow 画布 · 条件分支 · 内置处理器 · 执行日志",
    button: "打开流程编排",
    buttonColor: "#a8f8b4",
    buttonTextColor: "#0a211a",
    path: "/task/workflow",
    boxStyle: "!bg-[#0b2823]",
  },
  {
    key: "codegen",
    title: "一张表，生成可运行的前后端模块",
    subtitle: "字段配置 · 表单/列表 · API · 权限骨架一次生成",
    button: "打开代码生成",
    buttonColor: "#d5c8ff",
    buttonTextColor: "#1e1633",
    path: "/generator/gencode",
    boxStyle: "!bg-[#211b38]",
  },
  {
    key: "three-end",
    title: "Web、H5、小程序，一套业务模型",
    subtitle: "共享类型与权限契约，减少三端重复联调",
    button: "查看移动端",
    buttonColor: "#a8d4ff",
    buttonTextColor: "#0b203a",
    path: "/app/home",
    boxStyle: "!bg-[#0b203a]",
  },
];

function go(path: string) {
  if (path.startsWith("/app")) {
    window.open(`${window.location.origin}/app/#/home`, "_blank", "noopener,noreferrer");
    return;
  }
  void router.push(path);
}
</script>

<style scoped lang="scss">
.home-showcase {
  overflow: hidden;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 14px;
}

.home-showcase :deep(.el-carousel__container) {
  border-radius: 14px;
}

.home-showcase :deep(.el-carousel__indicators--horizontal) {
  bottom: 8px;
}

.home-showcase :deep(.el-carousel__indicator button) {
  background: rgb(255 255 255 / 34%);
}

@media (width <= 640px) {
  .home-showcase {
    height: 210px;
  }
}
</style>
