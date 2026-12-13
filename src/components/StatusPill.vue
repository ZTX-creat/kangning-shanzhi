<script setup lang="ts">
defineProps<{
  text: string
  tone?: 'green' | 'amber' | 'coral' | 'blue' | 'purple' | 'muted'
  dot?: boolean
}>()
</script>

<template>
  <span class="chip" :class="tone || 'muted'">
    <i v-if="dot" class="dot" aria-hidden="true"></i>{{ text }}
  </span>
</template>

<style scoped>
.dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; opacity: .8; }
</style>
