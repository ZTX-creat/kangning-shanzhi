<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'
import { X } from 'lucide-vue-next'

const props = withDefaults(defineProps<{
  title: string
  subtitle?: string
  wide?: boolean
  narrow?: boolean
  closable?: boolean
}>(), { subtitle: '', wide: false, narrow: false, closable: true })
const emit = defineEmits<{ close: [] }>()

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && props.closable) emit('close')
}
onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <div class="sheet-backdrop" role="presentation" @click.self="closable && emit('close')">
      <section class="sheet" :class="{ wide, narrow }" role="dialog" aria-modal="true"
        :aria-label="title">
        <header class="sheet-head">
          <div>
            <h2>{{ title }}</h2>
            <p v-if="subtitle">{{ subtitle }}</p>
          </div>
          <button v-if="closable" class="icon-btn" aria-label="关闭" @click="emit('close')">
            <X :size="20" />
          </button>
        </header>
        <div class="sheet-body">
          <slot />
        </div>
        <footer v-if="$slots.footer" class="sheet-foot">
          <slot name="footer" />
        </footer>
      </section>
    </div>
  </Teleport>
</template>
