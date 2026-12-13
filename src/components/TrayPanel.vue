<script setup lang="ts">
import { computed } from 'vue'
import { ChefHat, ListChecks, Sparkles, Trash2, Wand2 } from 'lucide-vue-next'
import type { Dish, State } from '../types'
import { mealNames, nutrition } from '../lib/format'

const props = withDefaults(defineProps<{
  state: State
  ids: number[]
  role: string
  capability?: string
  busy?: boolean
  confirmLabel?: string
  showAuto?: boolean
  compact?: boolean
}>(), { capability: '', busy: false, confirmLabel: '确认选餐', showAuto: true, compact: false })
const emit = defineEmits<{
  remove: [id: number]
  clear: []
  confirm: []
  auto: []
}>()

const dishes = computed<Dish[]>(() => props.ids
  .map(id => props.state.catalog.find(d => d.id === id))
  .filter((dish): dish is Dish => Boolean(dish)))
const totals = computed(() => nutrition(dishes.value))
const selectedItems = computed(() => props.ids.map(id => {
  const dish = props.state.catalog.find(d => d.id === id)
  const evalItem = props.state.menu.dishes.find(d => d.id === id)?.my
  return {
    id,
    name: dish?.name || `菜品 ${id}`,
    texture: evalItem?.texture_label || '',
    note: evalItem?.modification?.note || '',
  }
}))
const warnings = computed(() => {
  const list: string[] = []
  if (!props.ids.length) return list
  if (totals.value.protein < 20) list.push('本餐蛋白质偏低，可加一份蒸蛋、豆腐或鱼')
  if (totals.value.sodium > 1100) list.push('本餐钠偏高，配餐将按少盐处理')
  const categories = dishes.value.map(d => d?.category)
  if (!categories.includes('主食')) list.push('还缺少主食')
  if (!categories.includes('配菜')) list.push('还缺少蔬菜')
  return list
})
const canConfirm = computed(() => props.ids.length > 0 && !props.busy)
const helper = computed(() => {
  if (props.capability === 'proxy') return '本档案由护理代选，您仍可表达想吃的菜'
  if (props.capability === 'assisted') return '提交后进入护理确认台，由护理陪同确认'
  if (props.role === 'family') return '家属端仅提交偏好，不直接下餐单'
  return '截止前可修改；截止后请护理发起配餐调整'
})
</script>

<template>
  <aside class="tray-panel" :class="{ compact }" aria-label="已选餐单">
    <header class="tray-head">
      <div>
        <span class="eyebrow">{{ mealNames[state.meal as keyof typeof mealNames] }} · 已选 {{ ids.length }} 道</span>
        <h3>我的餐盘</h3>
      </div>
      <span class="tray-badge"><ListChecks :size="16" />{{ ids.length }}</span>
    </header>

    <div v-if="!ids.length" class="tray-empty">
      <ChefHat :size="28" />
      <strong>还没有选菜</strong>
      <span>点“加入”把菜放进餐盘，或让系统帮您搭配。</span>
    </div>
    <ul v-else class="tray-list">
      <li v-for="item in selectedItems" :key="item.id">
        <div>
          <b>{{ item.name }}</b>
          <small v-if="item.texture || item.note">{{ item.texture }} {{ item.note ? `· ${item.note}` : '' }}</small>
        </div>
        <button class="icon-btn" :aria-label="`移除${item.name}`" :disabled="busy"
          @click="emit('remove', item.id)"><Trash2 :size="15" /></button>
      </li>
    </ul>

    <div v-if="ids.length" class="tray-nutrition">
      <span><b>{{ totals.kcal }}</b> kcal</span>
      <span><b>{{ totals.protein }}</b>g 蛋白</span>
      <span><b>{{ totals.sodium }}</b>mg 钠</span>
      <span><b>{{ totals.fiber }}</b>g 纤维</span>
    </div>

    <ul v-if="warnings.length" class="tray-warnings">
      <li v-for="text in warnings" :key="text">{{ text }}</li>
    </ul>

    <p class="tray-helper">{{ helper }}</p>

    <div class="tray-actions">
      <button v-if="showAuto" class="btn soft" :disabled="busy" @click="emit('auto')">
        <Wand2 :size="16" />帮我搭配
      </button>
      <button v-if="ids.length" class="btn ghost" :disabled="busy" @click="emit('clear')">清空</button>
      <button class="btn primary" :disabled="!canConfirm" @click="emit('confirm')">
        <Sparkles :size="16" />{{ confirmLabel }}
      </button>
    </div>
  </aside>
</template>

<style scoped>
.tray-panel {
  background: var(--surface); border: 1px solid var(--line); border-radius: 20px;
  box-shadow: var(--shadow); padding: 18px; position: sticky; top: 92px;
  display: flex; flex-direction: column; gap: 13px;
}
.tray-panel.compact { position: static; box-shadow: var(--shadow-sm); }
.tray-head { display: flex; justify-content: space-between; align-items: flex-start; }
.eyebrow { font-size: 11.5px; color: var(--muted); font-weight: 650; letter-spacing: .06em; }
.tray-head h3 { font-family: var(--font-display); font-size: 22px; margin-top: 2px; }
.tray-badge { display: inline-flex; align-items: center; gap: 5px; background: var(--green-soft); color: var(--green-deep); border-radius: 999px; padding: 5px 9px; font-weight: 700; font-size: 12.5px; }
.tray-empty { border: 1px dashed var(--line-strong); border-radius: 14px; padding: 20px; text-align: center; color: var(--muted); display: grid; justify-items: center; gap: 4px; background: var(--surface-2); }
.tray-empty strong { color: var(--ink); font-size: 14px; }
.tray-empty span { font-size: 12px; max-width: 240px; }
.tray-list { display: flex; flex-direction: column; gap: 4px; }
.tray-list li { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 8px 8px 8px 10px; border-radius: 10px; background: var(--surface-2); }
.tray-list b { font-size: 13.5px; }
.tray-list small { display: block; color: var(--muted); font-size: 11.5px; }
.tray-nutrition { display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px; padding: 10px; background: var(--green-soft); border-radius: 12px; color: var(--green-deep); font-size: 12px; }
.tray-nutrition b { font-size: 16px; }
.tray-warnings { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: #7b4e0d; background: var(--amber-soft); padding: 9px 11px; border-radius: 10px; }
.tray-warnings li::before { content: "· "; }
.tray-helper { font-size: 11.5px; color: var(--muted); line-height: 1.5; }
.tray-actions { display: grid; grid-template-columns: 1fr auto; gap: 7px; margin-top: auto; }
.tray-actions .btn.primary { grid-column: 1 / -1; }
.tray-actions .btn:only-child { grid-column: 1 / -1; }
@media (max-width: 1080px) {
  .tray-panel { position: static; }
}
</style>
