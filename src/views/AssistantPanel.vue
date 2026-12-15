<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import {
  Bot, ChevronRight, CircleAlert, LoaderCircle, Mic, MicOff, Send, Sparkles,
  Trash2, Volume2, X,
} from 'lucide-vue-next'
import {
  clearAssistant, errorMessage, getAssistantHistory, sendAssistant,
} from '../lib/api'
import { voiceInput } from '../lib/speech'
import type {
  AssistantCitation, AssistantMessage, Context, PersonalPage, State,
} from '../types'

const props = defineProps<{
  state?: State
  account?: {history:typeof getAssistantHistory; send:typeof sendAssistant; clear:typeof clearAssistant}
  inlineOnly?: boolean
  ctx: Context
  notify: (text: string) => void
  speak: (text: string) => void
}>()
const emit = defineEmits<{ navigate: [page: PersonalPage]; 'open-video': [id: string]; reference:[item:AssistantCitation] }>()

const open = ref(false)
const messages = ref<AssistantMessage[]>([])
const input = ref('')
const loading = ref(false)
const historyLoading = ref(false)
const loaded = ref(false)
const listening = ref(false)
const configured = ref(props.state?.assistant?.configured ?? false)
const mode = ref('')
const scroller = ref<HTMLElement | null>(null)
let stopVoice: (() => void) | undefined

const quickPrompts = [
  '明天有什么适合我的菜？',
  '我对鱼过敏，能吃清蒸鱼吗？',
  '想补钙吃什么？',
  '为什么这道菜被排除了？',
]
const canUse = computed(() => props.ctx.role !== 'kitchen')

async function scrollBottom() {
  await nextTick()
  if (scroller.value) scroller.value.scrollTop = scroller.value.scrollHeight
}

async function loadHistory() {
  if (loaded.value) return
  historyLoading.value = true
  try {
    const result = await (props.account?.history ?? getAssistantHistory)(props.ctx)
    messages.value = result.messages || []
    configured.value = result.configured
    loaded.value = true
    await scrollBottom()
  } catch (error) {
    props.notify(errorMessage(error))
  } finally {
    historyLoading.value = false
  }
}

onMounted(() => {
  if (props.inlineOnly) return
  const url = new URL(location.href)
  if (url.searchParams.get('assistant') !== '1') return
  url.searchParams.delete('assistant')
  history.replaceState(history.state, '', url)
  void openPanel()
})

async function openPanel() {
  open.value = true
  await loadHistory()
}
defineExpose({openPanel})
onUnmounted(()=>stopVoice?.())

async function send(text = input.value) {
  const content = text.trim()
  if (!content || loading.value || historyLoading.value) return
  input.value = ''
  messages.value.push({ sender: 'user', content, created_at: new Date().toISOString() })
  loading.value = true
  await scrollBottom()
  try {
    const result = await (props.account?.send ?? sendAssistant)(props.ctx, content)
    messages.value = result.history || messages.value
    configured.value = result.configured
    mode.value = result.mode
    await scrollBottom()
  } catch (error) {
    messages.value.pop()
    if (!input.value) input.value = content
    props.notify(errorMessage(error))
  } finally {
    loading.value = false
  }
}

async function clearChat() {
  if (!messages.value.length || loading.value) return
  loading.value = true
  try {
    await (props.account?.clear ?? clearAssistant)(props.ctx)
    messages.value = []
    mode.value = ''
    props.notify('对话已清空')
  } catch (error) {
    props.notify(errorMessage(error))
  } finally {
    loading.value = false
  }
}

function useQuick(text: string) {
  input.value = text
  send(text)
}

function toggleMic() {
  if (listening.value) {
    stopVoice?.()
    listening.value = false
    return
  }
  stopVoice = voiceInput(
    text => { input.value = text },
    message => props.notify(message),
    () => { listening.value = false },
  )
  listening.value = Boolean(stopVoice)
}

function citationAction(item: AssistantCitation) {
  if (props.inlineOnly || props.account) {
    open.value = false
    emit('reference',item)
    return
  }
  if (item.kind === 'video') {
    open.value = false
    emit('open-video', String(item.id))
    return
  }
  if (item.kind === 'article') {
    open.value = false
    emit('navigate', 'health')
    props.notify(`已切到健康专区：${item.title}`)
    return
  }
  open.value = false
  emit('navigate', 'menu')
}

function readAnswer(content: string) {
  props.speak(content)
}

function safetyLabel(flags?: string[]) {
  if (!flags?.length) return ''
  if (flags.includes('emergency')) return '急症提示'
  if (flags.includes('medication_refused')) return '用药问题转人工'
  if (flags.includes('blocked_excluded_dish') || flags.includes('blocked_allergen')) return '安全拦截'
  if (flags.includes('policy')) return '安全策略'
  if (flags.includes('fallback')) return '演示模式'
  return ''
}

function timeText(value?: string) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

watch(() => [props.ctx.resident, props.ctx.role], () => {
  loaded.value = false
  messages.value = []
  mode.value = ''
  if (open.value) loadHistory()
})
</script>

<template>
  <div v-if="canUse" class="assistant-root">
    <button v-if="!open && !inlineOnly" class="assistant-fab" aria-label="打开问膳知 AI 助手" @click="openPanel">
      <Bot :size="22" />
      <span>问膳知</span>
    </button>

    <section v-else-if="open" class="assistant-panel" role="dialog" aria-modal="true" aria-label="问膳知 AI 助手">
      <header class="assistant-head">
        <div class="assistant-title">
          <span class="assistant-avatar"><Bot :size="21" /></span>
          <div><b>问膳知{{inlineOnly?' · 居家':''}}</b><small>{{ configured ? 'DeepSeek · 饮食与健康知识' : '演示模式 · 本地检索' }}</small></div>
        </div>
        <div class="assistant-head-actions">
          <button class="icon-btn" aria-label="清空对话" title="清空对话" @click="clearChat"><Trash2 :size="16" /></button>
          <button class="icon-btn" aria-label="关闭问膳知" @click="open = false"><X :size="18" /></button>
        </div>
      </header>

      <div ref="scroller" class="assistant-messages" aria-live="polite">
        <div v-if="historyLoading" class="assistant-loading"><LoaderCircle class="spin" :size="18" />正在读取对话…</div>
        <div v-else-if="!messages.length" class="assistant-welcome">
          <Sparkles :size="24" />
          <b>可以问我明天吃什么、某道菜能不能吃，或查一篇健康知识。</b>
          <p>我不会替您下单、改医嘱或提供用药建议；安全规则由系统判定。</p>
        </div>
        <article v-for="(item, index) in messages" :key="item.id || index" class="assistant-message"
          :class="item.sender">
          <div class="assistant-bubble">
            <p v-if="item.sender === 'assistant'" class="assistant-answer">{{ item.content }}</p>
            <p v-else>{{ item.content }}</p>
            <div v-if="item.sender === 'assistant' && item.citations?.length" class="assistant-citations">
              <button v-for="cite in item.citations.slice(0, 6)" :key="cite.cite" class="assistant-cite"
                @click="citationAction(cite)">
                <span>{{ cite.cite }}</span>{{ cite.title }}<ChevronRight :size="12" />
              </button>
            </div>
            <div v-if="item.sender === 'assistant'" class="assistant-message-meta">
              <span v-if="safetyLabel(item.safety)" class="chip amber">{{ safetyLabel(item.safety) }}</span>
              <span v-if="item.mode === 'fallback'" class="tiny-text">演示检索</span>
              <span v-else-if="item.mode === 'deepseek'" class="tiny-text">DeepSeek</span>
              <span class="tiny-text">{{ timeText(item.created_at) }}</span>
              <button v-if="item.sender === 'assistant'" class="icon-btn tiny-icon" aria-label="朗读回答" @click="readAnswer(item.content)">
                <Volume2 :size="13" />
              </button>
            </div>
          </div>
        </article>
        <div v-if="loading" class="assistant-loading"><LoaderCircle class="spin" :size="18" />正在查菜单和安全规则…</div>
      </div>

      <div class="assistant-quick">
        <button v-for="prompt in quickPrompts" :key="prompt" :disabled="loading || historyLoading" @click="useQuick(prompt)">{{ prompt }}</button>
      </div>

      <div class="assistant-compose">
        <button class="assistant-mic" :class="{ active: listening }" :aria-pressed="listening"
          :aria-label="listening ? '停止语音输入' : '语音输入'" @click="toggleMic">
          <MicOff v-if="listening" :size="17" /><Mic v-else :size="17" />
        </button>
        <textarea v-model="input" rows="1" maxlength="600" placeholder="问：明天有什么适合我的菜？"
          aria-label="输入问题" @keydown.enter.exact.prevent="send()" />
        <button class="assistant-send" :disabled="loading || historyLoading || !input.trim()" aria-label="发送问题" @click="send()">
          <LoaderCircle v-if="loading" class="spin" :size="17" /><Send v-else :size="17" />
        </button>
      </div>
      <p class="assistant-disclaimer">AI 仅做查询、解释和转述；过敏、吞咽、宗教禁忌等由安全引擎判定。急症请直接呼叫护理/120。</p>
    </section>
  </div>
</template>

<style scoped>
.unified .assistant-root {
  --ink:#202b24; --ink-soft:#39493f; --muted:#6b7770; --surface:#fffdf8; --surface-2:#faf7f0;
  --line:#e1dacb; --line-strong:#cfc5b2; --green:#2f6b4f; --green-deep:#1f4c37;
  --green-soft:#e7f0e8; --amber-soft:#fbf0d8; --coral-soft:#f8e5e1;
  font-size:14px;
}
.unified .assistant-root p {margin:0}
.unified .assistant-root button {cursor:pointer}
.unified .assistant-root .icon-btn {border:0;background:transparent;display:grid;place-items:center;color:var(--muted);border-radius:50%}
.assistant-head-actions .icon-btn {width:36px;height:36px}
.unified .tiny-text {font-size:11.5px;color:var(--muted)}
.unified .chip.amber {background:var(--amber-soft);color:#7b4e0d;font-size:12px;padding:3px 6px;border-radius:10px}
.unified .assistant-compose textarea {min-width:0}
.unified .assistant-panel {max-height:calc(100dvh - 36px)}
.unified .spin {animation:rotate 1s linear infinite}
@keyframes rotate {to {transform:rotate(360deg)}}
.assistant-root { position: fixed; right: 22px; bottom: 22px; z-index: 80; }
.assistant-fab { display: inline-flex; align-items: center; gap: 7px; border: 0; border-radius: 999px; padding: 13px 17px; background: var(--green-deep); color: #fff; box-shadow: 0 10px 28px rgba(32,72,51,.28); font-weight: 750; font-size: 13px; }
.assistant-fab:hover { background: var(--green); transform: translateY(-1px); }
.assistant-panel { width: min(430px, calc(100vw - 28px)); height: min(680px, calc(100vh - 36px)); background: var(--surface); border: 1px solid var(--line); border-radius: 20px; box-shadow: 0 24px 70px rgba(20,35,26,.25); display: flex; flex-direction: column; overflow: hidden; }
.assistant-head { display: flex; justify-content: space-between; gap: 10px; align-items: center; padding: 13px 14px; border-bottom: 1px solid var(--line); background: linear-gradient(135deg, #f5f2e9, #edf4ec); }
.assistant-title { display: flex; align-items: center; gap: 9px; min-width: 0; }
.assistant-avatar { width: 36px; height: 36px; border-radius: 11px; background: var(--green-soft); color: var(--green-deep); display: grid; place-items: center; }
.assistant-title b { display: block; font-size: 14px; }
.assistant-title small { display: block; color: var(--muted); font-size: 10px; margin-top: 1px; }
.assistant-head-actions { display: flex; gap: 2px; }
.assistant-messages { flex: 1; overflow-y: auto; padding: 14px; display: flex; flex-direction: column; gap: 10px; background: #fcfaf4; }
.assistant-welcome { border: 1px dashed var(--line-strong); border-radius: 13px; padding: 14px; color: var(--muted); display: flex; flex-direction: column; gap: 6px; font-size: 12px; }
.assistant-welcome b { color: var(--ink); font-size: 13px; line-height: 1.5; }
.assistant-welcome p { font-size: 11px; }
.assistant-message { display: flex; }
.assistant-message.user { justify-content: flex-end; }
.assistant-bubble { max-width: 88%; border-radius: 14px; padding: 9px 11px; background: #fff; border: 1px solid var(--line); box-shadow: 0 2px 8px rgba(30,45,35,.04); }
.assistant-message.user .assistant-bubble { background: var(--green-deep); color: #fff; border-color: var(--green-deep); }
.assistant-bubble p { font-size: 13px; line-height: 1.6; white-space: pre-wrap; word-break: break-word; }
.assistant-answer { color: var(--ink); }
.assistant-citations { display: flex; flex-direction: column; gap: 3px; margin-top: 7px; }
.assistant-cite { border: 1px solid var(--line); background: var(--surface-2); border-radius: 7px; padding: 4px 6px; display: flex; align-items: center; gap: 4px; font-size: 10.5px; text-align: left; color: var(--ink-soft); }
.assistant-cite span { color: var(--green-deep); font-weight: 750; }
.assistant-message-meta { display: flex; align-items: center; gap: 5px; margin-top: 5px; flex-wrap: wrap; }
.assistant-message.user .assistant-message-meta { color: rgba(255,255,255,.7); }
.tiny-icon { width: 22px; height: 22px; padding: 0; }
.assistant-loading { display: flex; align-items: center; gap: 6px; color: var(--muted); font-size: 11px; padding: 4px; }
.assistant-quick { display: flex; gap: 5px; padding: 7px 12px 0; overflow-x: auto; background: var(--surface); }
.assistant-quick button { white-space: nowrap; border: 1px solid var(--line); background: var(--surface-2); color: var(--muted); border-radius: 99px; padding: 5px 8px; font-size: 10.5px; }
.assistant-quick button:hover { color: var(--green-deep); border-color: var(--green); }
.assistant-compose { display: flex; align-items: flex-end; gap: 5px; padding: 8px 12px; background: var(--surface); border-top: 1px solid var(--line); }
.assistant-compose textarea { flex: 1; min-height: 38px; max-height: 100px; resize: none; border: 1px solid var(--line); border-radius: 11px; padding: 9px 10px; font: inherit; font-size: 12.5px; outline: none; background: #fff; }
.assistant-compose textarea:focus { border-color: var(--green); box-shadow: 0 0 0 3px var(--green-soft); }
.assistant-mic, .assistant-send { width: 37px; height: 37px; border-radius: 10px; border: 1px solid var(--line); display: grid; place-items: center; flex: 0 0 auto; }
.assistant-mic { background: var(--surface-2); color: var(--muted); }
.assistant-mic.active { background: var(--coral-soft); color: #8c352c; border-color: #e5b9b0; }
.assistant-send { background: var(--green-deep); color: #fff; border-color: var(--green-deep); }
.assistant-send:disabled { opacity: .45; }
.assistant-disclaimer { background: var(--amber-soft); color: #7b5b2d; font-size: 9.5px; line-height: 1.45; padding: 5px 12px 8px; }
@media (max-width: 640px) {
  .assistant-root { right: 12px; bottom: 12px; }
  .assistant-fab { padding: 11px 14px; }
  .assistant-panel { width: calc(100vw - 20px); height: min(720px, calc(100vh - 20px)); border-radius: 14px; }
  .assistant-bubble p { font-size: 12.5px; }
}
</style>
