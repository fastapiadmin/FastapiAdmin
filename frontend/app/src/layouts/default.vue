<script lang="ts" setup>
const { enabled: watermarkEnabled, content: watermarkContent, color: watermarkColor } = useWatermark()
</script>

<script lang="ts">
export default {
  options: {
    addGlobalClass: true,
    virtualHost: true,
    styleIsolation: 'shared',
  },
}
</script>

<template>
  <slot />
  <PrivacyPopup />
  <wd-watermark
    v-if="watermarkEnabled"
    :content="watermarkContent"
    :color="watermarkColor"
    :width="130"
    :height="140"
    :opacity="0.08"
    layout="grid"
  />
</template>
