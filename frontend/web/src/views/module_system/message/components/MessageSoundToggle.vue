<template>
  <ElTooltip :content="label" placement="bottom">
    <ElButton
      text
      circle
      :size="size"
      :type="messageStore.soundEnabled ? 'primary' : 'info'"
      :aria-label="label"
      :aria-pressed="messageStore.soundEnabled"
      @click.stop="handleToggle"
    >
      <FaSvgIcon :icon="icon" class="message-sound-toggle__icon" />
    </ElButton>
  </ElTooltip>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";

import { useMessageStore } from "@stores";
import { playMessageSound } from "@utils/message-sound";

defineOptions({ name: "MessageSoundToggle" });

withDefaults(defineProps<{ size?: "small" | "default" }>(), { size: "default" });

const { t } = useI18n();
const messageStore = useMessageStore();

const label = computed(() =>
  t(messageStore.soundEnabled ? "messageCenter.soundDisable" : "messageCenter.soundEnable")
);

const icon = computed(() =>
  messageStore.soundEnabled ? "ri:volume-up-line" : "ri:volume-mute-line"
);

function handleToggle(): void {
  const enabled = messageStore.toggleSoundEnabled();
  if (enabled) playMessageSound();
}
</script>

<style scoped lang="scss">
.message-sound-toggle__icon {
  font-size: 16px;
}
</style>
