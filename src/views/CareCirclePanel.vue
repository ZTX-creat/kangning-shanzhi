<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { LoaderCircle, Lock, MessageSquareHeart, RefreshCw, Send } from 'lucide-vue-next'
import { errorMessage, getCareMessages, sendCareMessage } from '../lib/api'
import type { CareMessage, Context, State } from '../types'

const props = defineProps<{
  state: State
  ctx: Context
  notify: (text: string) => void
}>()

const messages = ref<CareMessage[]>([])
const input = ref('')
const loading = ref(false)
const loadingMessages = ref(false)
const notice = ref('仅长者、家属、护理和管理员可见；不是公开分享墙。')

function roleLabel(role: string) {
  return { elder: '长者', family: '家属', care: '护理', admin: '院方' }[role] || role
}
function timeText(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleString('zh-CN', {
    month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
  })
}
async function load(showToast = false) {
  loadingMessages.value = true
  try {
    const result = await getCareMessages(props.ctx)
    messages.value = result.messages || []
    notice.value = result.notice || notice.value
    if (showToast) props.notify('留言已刷新')
  } catch (error) {
    props.notify(errorMessage(error))
  } finally {
    loadingMessages.value = false
  }
}
async function send() {
  const text = input.value.trim()
  if (!text || loading.value) return
  loading.value = true
  try {
    await sendCareMessage(props.ctx, text)
    input.value = ''
    await load()
  } catch (error) {
    props.notify(errorMessage(error))
  } finally {
    loading.value = false
  }
}
onMounted(() => load())
watch(() => [props.ctx.resident, props.ctx.role], () => load())
</script>

<template>
  <section class="care-circle">
    <header class="care-circle-head">
      <div>
        <span class="section-kicker">私密关怀 · 仅相关角色可见</span>
        <h2>家人与护理的留言</h2>
        <p>{{ notice }}</p>
      </div>
      <button class="btn tiny ghost" :disabled="loadingMessages" @click="load(true)">
        <LoaderCircle v-if="loadingMessages" class="spin" :size="14" /><RefreshCw v-else :size="14" />刷新
      </button>
    </header>

    <div class="care-thread">
      <div v-if="loadingMessages && !messages.length" class="empty small">
        <LoaderCircle class="spin" :size="18" />正在读取留言…
      </div>
      <div v-else-if="!messages.length" class="empty small">
        <MessageSquareHeart :size="24" />
        <strong>还没有留言</strong>
        <span>家属可以留一句关心，护理可以回复今天的进食情况。</span>
      </div>
      <article v-for="item in messages" :key="item.id" class="care-message" :class="{ mine: item.mine }">
        <div class="care-message-meta">
          <b>{{ item.author_name }}</b>
          <span class="chip muted">{{ roleLabel(item.author_role) }}</span>
          <span class="tiny-text">{{ timeText(item.created_at) }}</span>
        </div>
        <p>{{ item.text }}</p>
      </article>
    </div>

    <div class="care-compose">
      <Lock :size="14" />
      <textarea v-model="input" rows="2" maxlength="300" placeholder="留一句关心，或回复今天的进食情况…"
        aria-label="输入私密关怀留言" @keydown.enter.exact.prevent="send" />
      <button class="btn primary" :disabled="loading || !input.trim()" @click="send">
        <LoaderCircle v-if="loading" class="spin" :size="15" /><Send v-else :size="15" />发送
      </button>
    </div>
    <p class="care-privacy"><Lock :size="12" />不会出现在公开分享墙；不包含用药建议和临床结论。</p>
  </section>
</template>

<style scoped>
.care-circle { display: flex; flex-direction: column; gap: 12px; }
.care-circle-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 12px; flex-wrap: wrap; }
.care-circle-head h2 { font-family: var(--font-display); font-size: 25px; margin-top: 2px; }
.care-circle-head p { color: var(--muted); font-size: 12px; margin-top: 3px; }
.care-thread { min-height: 240px; max-height: 55vh; overflow-y: auto; display: flex; flex-direction: column; gap: 9px; padding: 13px; background: var(--surface); border: 1px solid var(--line); border-radius: 15px; }
.care-message { align-self: flex-start; max-width: 82%; background: var(--surface-2); border: 1px solid var(--line); border-radius: 12px 12px 12px 3px; padding: 8px 10px; }
.care-message.mine { align-self: flex-end; background: var(--green-soft); border-color: #cddfd1; border-radius: 12px 12px 3px 12px; }
.care-message-meta { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
.care-message-meta b { font-size: 12px; }
.care-message p { font-size: 13px; line-height: 1.55; margin-top: 4px; white-space: pre-wrap; }
.care-compose { display: flex; align-items: flex-end; gap: 7px; background: var(--surface); border: 1px solid var(--line); border-radius: 13px; padding: 8px 9px; }
.care-compose > svg { color: var(--muted); margin-bottom: 9px; flex: 0 0 auto; }
.care-compose textarea { flex: 1; border: 0; outline: 0; resize: none; font: inherit; font-size: 13px; line-height: 1.5; background: transparent; min-height: 40px; max-height: 100px; }
.care-privacy { color: var(--muted); font-size: 10px; display: flex; align-items: center; gap: 4px; }
@media (max-width: 640px) { .care-message { max-width: 92%; } .care-circle-head h2 { font-size: 22px; } }
</style>
