<template>
  <div class="fa-no-permission">
    <FaEmptyState fill show-detail :title="title" :description="description" :size="80" actions>
      <ElButton type="primary" @click="goHome">返回首页</ElButton>
    </FaEmptyState>
  </div>
</template>

<script setup lang="ts">
import { useCommon } from "@/hooks/core/useCommon";

withDefaults(
  defineProps<{
    title?: string;
    description?: string;
  }>(),
  {
    title: "暂无访问权限",
    description: "当前账号没有访问该页面的权限，请联系管理员分配权限。",
  }
);

const router = useRouter();
const { homePath } = useCommon();

function goHome() {
  router.push(homePath.value || "/");
}
</script>

<style scoped lang="scss">
.fa-no-permission {
  display: flex;
  flex: 1;
  align-items: center;
  justify-content: center;
  min-height: 360px;
  padding: 32px;
}
</style>
