<template>
  <ElScrollbar ref="messagesContainer" class="chat-messages">
    <div class="messages-list">
      <FaMessageItem
        v-for="message in messages"
        :key="message.id"
        :message="message"
        @toggle-fold="handleToggleFold(message)"
        @feedback="handleFeedback(message, $event)"
      />
    </div>
    <div v-if="error" class="error-banner">
      <ElAlert :title="error" type="error" :closable="true" show-icon @close="handleErrorClose" />
    </div>
  </ElScrollbar>
</template>

<script setup lang="ts">
import FaMessageItem from "./FaMessageItem.vue";
import type { ChatMessage } from "../types";

interface Props {
  messages: ChatMessage[];
  error: string;
}

interface Emits {
  (e: "error-close"): void;
  (e: "feedback", message: ChatMessage, rating: "up" | "down"): void;
}

const props = defineProps<Props>();
const emit = defineEmits<Emits>();

const messagesContainer = ref<InstanceType<typeof ElScrollbar>>();

const scrollToBottom = () => {
  nextTick(() => {
    const wrap = messagesContainer.value?.wrapRef;
    if (wrap) wrap.scrollTop = wrap.scrollHeight;
  });
};

watch(
  () => props.messages,
  () => {
    scrollToBottom();
  },
  { deep: true }
);

const handleToggleFold = (message: ChatMessage) => {
  message.collapsed = !message.collapsed;
};

const handleFeedback = (message: ChatMessage, rating: "up" | "down") => {
  emit("feedback", message, rating);
};

const handleErrorClose = () => {
  emit("error-close");
};

defineExpose({
  scrollToBottom,
});
</script>

<style lang="scss" scoped>
.chat-messages {
  /* 与 index chat-main 同底，避免 disabled 灰 + page 色打架 */
  background: transparent;

  .messages-list {
    max-width: 960px;
    padding: 24px;
    margin: 0 auto;
  }

  .error-banner {
    position: fixed;
    bottom: 140px;
    left: 50%;
    z-index: 1000;
    padding: 0 24px;
    transform: translateX(-50%);
  }
}
</style>
