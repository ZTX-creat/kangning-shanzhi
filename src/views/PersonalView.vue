<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  AlertTriangle, ArrowRight, CalendarDays, Check, ChevronRight, Clock3, Heart,
  Info, Leaf, LoaderCircle, MessageSquareHeart, Mic, PlaySquare, Plus, Send,
  ShieldCheck, Sparkles, Star, ThumbsDown, ThumbsUp, Utensils, UsersRound, Wand2, X,
} from 'lucide-vue-next'
import DishCard from '../components/DishCard.vue'
import Sheet from '../components/Sheet.vue'
import TrayPanel from '../components/TrayPanel.vue'
import { capabilityNames, mealNames, nutrientNames, nutrition, requestStatusNames, residentSummary, shortDate, statusNames, timeLeft } from '../lib/format'
import { voiceInput } from '../lib/speech'
import { category } from '../lib/daily'
import type {
  Context, Feedback, MenuDish, Order, PersonalPage, SearchMatch, SearchResult, State, WriteAction,
} from '../types'

const props = defineProps<{
  state: State
  ctx: Context
  page: PersonalPage
  busy: boolean
  write: WriteAction
  search: (text: string) => Promise<SearchResult | null>
  select: (patch: Partial<Context>) => Promise<void>
  notify: (text: string) => void
  speak: (text: string) => void
}>()
const emit = defineEmits<{ 'open-video': [id: string]; navigate: [page: PersonalPage] }>()

const resident = computed(() => props.state.resident)
const capability = computed(() => resident.value.capability)
const isProxy = computed(() => capability.value === 'proxy')
const isFamily = computed(() => props.state.role === 'family')
const requestSource = computed(() => isFamily.value ? 'family' : 'elder')
const canOrder = computed(() => !isProxy.value && !isFamily.value)
const menuDishes = computed<MenuDish[]>(() => props.state.menu.dishes || [])
const dishLookup = computed(() => new Map(menuDishes.value.map(dish => [dish.id, dish])))
const rankMap = computed(() => new Map(props.state.ranked.map((dish, index) => [dish.id, index])))
const rankScore = computed(() => new Map(props.state.ranked.map(dish => [dish.id, dish.score])))
const favorites = computed(() => new Set(props.state.favorites))
const pageTitle = computed(() => ({
  menu: '明日选餐', orders: '我的餐单', health: '健康知识', videos: '饮食小课堂',
  requests: '想吃的菜', profile: '膳食档案',
}[props.page]))
const phase = computed(() => props.state.phase)
const canEditCart = computed(() => phase.value.phase === 'open' && !isFamily.value)
const selected = ref<number[]>([])
const trayOpen = ref(false)
const filter = ref<'recommended' | 'all' | 'modified'>('recommended')
const searchOpen = ref(false)
const searchText = ref('')
const searchResult = ref<SearchResult | null>(null)
const searching = ref(false)
const listening = ref(false)
const detailDish = ref<MenuDish | null>(null)
const confirmOpen = ref(false)
const orderNote = ref('')
const feedbackOpen = ref(false)
const feedbackOrder = ref<Order | null>(null)
const feedbackDish = ref<number | null>(null)
const rating = ref(1)
const intake = ref(75)
const reason = ref('味道不错')
const feedbackNote = ref('')
const wishText = ref('')
const preferenceDraft = ref<string[]>([])
const familyText = ref('')
const familyTags = ref<string[]>([])
const trayKey = computed(() => `kangning-tray-${resident.value.id}-${props.state.date}-${props.state.meal}`)

const filterOptions = [
  { id: 'recommended', label: '推荐顺序' },
  { id: 'all', label: '全部菜品' },
  { id: 'modified', label: '需改良' },
] as const
const dateChoices = computed(() => {
  const base = new Date(props.state.today + 'T12:00:00')
  return [0, 1, 2].map(offset => {
    const date = new Date(base)
    date.setDate(date.getDate() + offset)
    const value = date.toLocaleDateString('en-CA', { timeZone: 'Asia/Shanghai' })
    return { value, label: offset === 0 ? '今天' : offset === 1 ? '明天' : '后天' }
  })
})
const group = ref('全部')
const groups = computed(() => ['全部', ...new Set(menuDishes.value.map(category))])
watch(groups, () => { if (!groups.value.includes(group.value)) group.value = '全部' })
const orderedDishes = computed(() => {
  let list = menuDishes.value.filter(d => group.value === '全部' || category(d) === group.value)
  if (filter.value === 'recommended') {
    list.sort((a, b) => {
      const ar = rankMap.value.get(a.id) ?? 999
      const br = rankMap.value.get(b.id) ?? 999
      return ar - br || a.id - b.id
    })
  } else {
    list.sort((a, b) => a.id - b.id)
  }
  if (filter.value === 'modified') list = list.filter(dish => dish.my?.status === 'modified' || dish.my?.status === 'quota')
  return list
})
const selectedDishes = computed(() => selected.value.map(id => dishLookup.value.get(id)).filter((dish): dish is MenuDish => Boolean(dish)))
const totals = computed(() => nutrition(selectedDishes.value))
const selectedNames = computed(() => selectedDishes.value.map(dish => dish.name).join('、'))
const existingOrder = computed(() => props.state.order)
const currentFeedback = computed(() => (order: Order, dishId: number) =>
  props.state.feedback.find(item => item.order_id === order.id && item.dish === dishId))
const orders = computed(() => props.state.orders.filter(order => order.resident === resident.value.id))
const deliveredOrders = computed(() => orders.value.filter(order => order.status === 'delivered'))
const ownRequests = computed(() => props.state.requests.filter(item => item.resident === resident.value.id))
const ownQuotas = computed(() => props.state.quotas.filter(item => item.resident === resident.value.id))
const familyInputs = computed(() => props.state.family_inputs)
const prompts = computed(() => props.state.video_prompts)
const videos = computed(() => props.state.videos)
const profileAssessments = computed(() => [
  { key: 'chewing', label: '咀嚼', value: resident.value.chewing ?? 0, max: 3 },
  { key: 'swallowing', label: '吞咽', value: resident.value.swallowing ?? 0, max: 4 },
  { key: 'digestion', label: '消化', value: resident.value.digestion ?? 0, max: 2 },
  { key: 'frailty', label: '虚弱', value: resident.value.frailty ?? 0, max: 3 },
  { key: 'severity', label: '病情', value: resident.value.severity ?? 0, max: 3 },
])
const canSubmit = computed(() => selected.value.length > 0 && !props.busy && canOrder.value && canEditCart.value)
const trayHint = computed(() => {
  if (isProxy.value) return '护理已为您建立偏好档案；您可以表达想吃的菜，护理会帮您确认。'
  if (isFamily.value) return '家属可提交老人口味与偏好，餐单由长者或护理确认。'
  if (phase.value.phase !== 'open') return '本餐已截止，修改请由护理发起配餐调整。'
  return `截止时间 ${shortDate(props.state.date)} ${props.state.meals.find(m => m.key === props.state.meal)?.cutoff}，之前可修改。`
})
const reasonOptions = ['味道不错', '太硬了', '太咸了', '太淡了', '凉了', '分量太多', '吃腻了', '不合口味']
const searchHints = ['想吃红烧肉', '想喝点汤', '有没有饺子', '想补维生素', '牙口不好想吃软一点的青菜']
const searchTierText = computed(() => {
  if (!searchResult.value) return ''
  if (searchResult.value.intent === 'nutrition') {
    return searchResult.value.tier === 3 ? '档案翻译 · 菜单缺口' : '档案翻译 · 已匹配菜品'
  }
  if (searchResult.value.intent === 'texture') return '菜单内有 · 可按质地改良'
  const first = searchResult.value.matches[0]?.evaluation.status
  if (first === 'excluded') return '不适合您 · 已给安全替代'
  if (first === 'quota') return '需护理确认弹性配额'
  const tier = searchResult.value.tier
  return tier === 1 ? '菜单内有 · 适合您' : tier === 2 ? '菜单内有 · 需质地改良/护理确认' : '菜单内没有 · 可发加菜请求'
})

watch(trayKey, restoreTray, { immediate: true })
watch([isFamily, isProxy], () => {
  if (isFamily.value || isProxy.value) {
    selected.value = []
    trayOpen.value = false
  }
})
watch(selected, () => {
  localStorage.setItem(trayKey.value, JSON.stringify(selected.value))
}, { deep: true })
watch(() => props.state.order, order => {
  if (isFamily.value || isProxy.value) {
    selected.value = []
    return
  }
  if (order && ['pending', 'confirmed'].includes(order.status)) {
    selected.value = order.items.map(item => item.dish).filter(id => dishLookup.value.has(id))
  }
}, { immediate: true })
watch(() => props.state.resident.id, () => {
  preferenceDraft.value = [...(props.state.resident.preferences || [])]
}, { immediate: true })
watch(() => props.state.resident.preferences, value => {
  preferenceDraft.value = [...(value || [])]
}, { immediate: true })

function restoreTray() {
  if (isProxy.value || isFamily.value) {
    selected.value = []
    return
  }
  const existing = props.state.order
  if (existing && ['pending', 'confirmed'].includes(existing.status)) {
    selected.value = existing.items.map(item => item.dish).filter(id => dishLookup.value.has(id))
    return
  }
  try {
    const stored = JSON.parse(localStorage.getItem(trayKey.value) || '[]')
    selected.value = Array.isArray(stored)
      ? stored.filter((id: number) => dishLookup.value.has(id) && dishLookup.value.get(id)?.my?.status !== 'excluded')
      : []
  } catch {
    selected.value = []
  }
}

function addDish(dish: MenuDish) {
  if (!canOrder.value) return props.notify('护理代选档案不能直接下单，请通过“想吃这个”表达')
  if (!canEditCart.value) return props.notify('本餐已截止，请由护理发起配餐调整')
  if (!['allowed', 'modified'].includes(dish.my?.status || '')) return props.notify('这道菜需要先处理安全或配额限制')
  if (selected.value.includes(dish.id)) return
  selected.value = [...selected.value, dish.id]
  props.notify(`已加入${dish.name}`)
}
function addDishById(id: number) {
  const dish = dishLookup.value.get(id)
  if (dish) addDish(dish)
}
function removeDish(id: number) {
  selected.value = selected.value.filter(item => item !== id)
}
function clearTray() {
  selected.value = []
  props.notify('已清空餐盘')
}
function autoPick() {
  if (!canOrder.value) return props.notify('护理代选档案请由护理陪同搭配')
  const chosen: number[] = []
  for (const category of ['主菜', '配菜', '主食', '汤羹']) {
    const dish = props.state.ranked.find(item => item.category === category && !chosen.includes(item.id))
    if (dish) chosen.push(dish.id)
  }
  if (!chosen.length) {
    for (const dish of menuDishes.value) {
      if (['allowed', 'modified'].includes(dish.my?.status || '') && !chosen.includes(dish.id)) chosen.push(dish.id)
      if (chosen.length >= 4) break
    }
  }
  selected.value = chosen
  props.notify('已按推荐和营养搭配放入餐盘，请确认')
}
function openConfirm() {
  if (!selected.value.length) return props.notify('请先选择菜品')
  if (isProxy.value) return props.notify('护理代选档案不能直接下单')
  if (isFamily.value) return props.notify('家属端只提交偏好，不直接下餐单')
  if (phase.value.phase !== 'open') return props.notify('本餐已截止，请由护理发起配餐调整')
  confirmOpen.value = true
}
async function submitOrder() {
  if (!canSubmit.value) return
  const textures = Object.fromEntries(selectedDishes.value.map(dish => [dish.id, dish.my?.texture]).filter((entry): entry is [number, string] => Boolean(entry[1])))
  const result = await props.write('/order', {
    date: props.state.date, meal: props.state.meal, items: selected.value,
    textures, note: orderNote.value,
  }, capability.value === 'assisted' ? '已发送护理确认' : '餐单已提交')
  if (result) {
    confirmOpen.value = false
    orderNote.value = ''
    selected.value = []
  }
}

function changeDate(value: string) {
  if (value !== props.state.date) props.select({ date: value })
}
function changeMeal(value: string) {
  if (value !== props.state.meal) props.select({ meal: value as Context['meal'] })
}

async function runSearch(text = searchText.value) {
  const query = text.trim()
  if (!query) return props.notify('请说出或输入想吃的菜')
  searchText.value = query
  searching.value = true
  try {
    const result = await props.search(query)
    if (result) {
      searchResult.value = result
      searchOpen.value = true
    }
  } finally {
    searching.value = false
  }
}
function startVoice() {
  if (listening.value) return
  const stop = voiceInput(
    text => { listening.value = false; runSearch(text) },
    message => { listening.value = false; props.notify(message) },
    () => { listening.value = false },
  )
  if (stop) listening.value = true
}
function addFromSearch(match: SearchMatch) {
  const dish = dishLookup.value.get(match.dish.id)
  if (dish) addDish(dish)
  searchOpen.value = false
}
function requestFromSearch(match: SearchMatch | null) {
  const draft = searchResult.value?.request
  if (!draft) {
    if (!match) return
    return props.write('/request', {
      date: props.state.date, meal: props.state.meal, text: `想吃${match.dish.name}`,
      desired: match.dish.name, category: match.dish.category,
      reason: match.evaluation.hard_reasons[0]?.detail || '菜单内没有或需要改良',
      alternatives: [], source: requestSource.value,
    }, '已提交给配餐端，会有人回复您')
  }
  props.write('/request', { ...draft, source: requestSource.value }, '已提交加菜请求，配餐端会回复').then(result => {
    if (result) searchOpen.value = false
  })
}
function requestQuota(match: SearchMatch) {
  props.write('/request', {
    date: props.state.date, meal: props.state.meal,
    text: `想申请弹性配额：${match.dish.name}`, desired: match.dish.name,
    category: match.dish.category, reason: '本人希望吃这道菜，请护理确认配额',
    alternatives: [], source: requestSource.value,
  }, '已提交护理确认，不会自动下单')
  searchOpen.value = false
}
function submitGapNote() {
  const text = searchResult.value?.gap_note
  if (!text) return
  props.write('/notes', {
    date: props.state.date, meal: props.state.meal, text,
  }, '已把菜单缺口交给营养师和配餐端').then(result => {
    if (result) searchOpen.value = false
  })
}
function wantDish(dish: MenuDish) {
  searchText.value = dish.name
  runSearch(dish.name)
}
function wantDetail() {
  const dish = detailDish.value
  detailDish.value = null
  if (dish) wantDish(dish)
}
function addDetail() {
  const dish = detailDish.value
  detailDish.value = null
  if (dish) addDish(dish)
}
function quotaDish(dish: MenuDish) {
  if (dish.my) {
    requestQuota({ dish, evaluation: dish.my, score: 0 })
  }
}
function toggleFavorite(id: number) {
  const active = !favorites.value.has(id)
  props.write('/favorite', { dish: id, active }, active ? '已收藏' : '已取消收藏')
}
function openFeedback(order: Order, dishId?: number) {
  feedbackOrder.value = order
  feedbackDish.value = dishId ?? order.items[0]?.dish ?? null
  const existing = dishId ? currentFeedback.value(order, dishId) : null
  rating.value = existing?.rating ?? 1
  intake.value = existing?.intake ?? 75
  reason.value = existing?.reason || '味道不错'
  feedbackNote.value = existing?.note || ''
  feedbackOpen.value = true
}
async function submitFeedback() {
  if (!feedbackOrder.value || !feedbackDish.value) return
  const result = await props.write('/feedback', {
    order_id: feedbackOrder.value.id, dish: feedbackDish.value,
    rating: rating.value, intake: intake.value, reason: reason.value, note: feedbackNote.value,
  }, '反馈已记录，谢谢您')
  if (result) feedbackOpen.value = false
}
function editOrder(order: Order) {
  selected.value = order.items.map(item => item.dish).filter(id => dishLookup.value.has(id))
  emit('navigate', 'menu')
}
async function cancelOrder(order: Order) {
  await props.write(`/orders/${order.id}/cancel`, {}, '餐单已取消')
}
function feedbackLabel(item: Feedback | undefined): string {
  if (!item) return ''
  const ratingText = item.rating > 0 ? '喜欢' : item.rating < 0 ? '不喜欢' : '一般'
  return `${ratingText} · 进食 ${item.intake}%${item.reason ? ` · ${item.reason}` : ''}`
}
function openVideo(id: string) {
  emit('open-video', id)
}
function submitWish() {
  const text = wishText.value.trim()
  if (!text) return props.notify('请写下想吃的菜')
  props.write('/request', {
    date: props.state.date, meal: props.state.meal, text, desired: text,
    category: '其他', reason: '长者主动表达想吃', alternatives: [], source: requestSource.value,
  }, '已提交，配餐端会回复您').then(result => {
    if (result) wishText.value = ''
  })
}
function togglePreference(tag: string) {
  preferenceDraft.value = preferenceDraft.value.includes(tag)
    ? preferenceDraft.value.filter(item => item !== tag)
    : [...preferenceDraft.value, tag]
}
function savePreferences() {
  props.write('/preferences', { preferences: preferenceDraft.value }, '偏好已更新')
}
function submitFamilyInput() {
  const text = familyText.value.trim()
  if (!text) return props.notify('请填写想告诉护理的信息')
  props.write('/family-input', {
    text, tags: familyTags.value,
    author: resident.value.family?.name || '', relation: resident.value.family?.relation || '',
  }, '已提交护理审核').then(result => {
    if (result) { familyText.value = ''; familyTags.value = [] }
  })
}
function toggleFamilyTag(tag: string) {
  familyTags.value = familyTags.value.includes(tag)
    ? familyTags.value.filter(item => item !== tag)
    : [...familyTags.value, tag]
}
function statusTone(status: string): string {
  if (status === 'delivered') return 'green'
  if (['cooking', 'ready'].includes(status)) return 'blue'
  if (['pending', 'confirmed'].includes(status)) return 'amber'
  return 'muted'
}
function orderStep(order: Order): { label: string; active: boolean; done: boolean }[] {
  const steps = [
    { key: 'confirmed', label: '待备餐' }, { key: 'cooking', label: '制作中' },
    { key: 'ready', label: '待配送' }, { key: 'delivered', label: '已送达' },
  ]
  const orderIndex = steps.findIndex(step => step.key === order.status)
  return steps.map((step, index) => ({
    label: step.label,
    active: step.key === order.status,
    done: order.status === 'delivered' ? index <= 3 : index < orderIndex,
  }))
}
function orderDishNames(order: Order): string {
  return order.dishes?.map(item => item.name).join('、') || ''
}
function mealTime(): string {
  return props.state.meals.find(item => item.key === props.state.meal)?.serve || ''
}
function dateLabel(): string {
  return shortDate(props.state.date)
}
function voiceSearch() {
  props.speak(searchOpen.value && searchResult.value
    ? `${searchResult.value.message}。${searchResult.value.one_liner}`
    : '请说出你想吃的菜，比如红烧肉、汤，或者说想补维生素。')
}
</script>

<template>
  <div class="personal-view">
    <section v-if="page === 'menu'" class="hero personal-hero">
      <div class="hero-copy">
        <div class="hero-eyebrow"><CalendarDays :size="15" />{{ dateLabel() }} · {{ mealNames[state.meal as keyof typeof mealNames] }} {{ mealTime() }}</div>
        <h1>{{ resident.nickname }} · 院内选餐</h1>
        <p>{{ isProxy ? '护理已为您建立膳食档案。您可以告诉护理想吃什么，也可以看看明天的菜单。' :
          isFamily ? '这里是家属协同入口，可提交长者口味信息、查看餐单与护理回复。' :
          '请选择本餐菜品，需要帮助时可联系护理人员。' }}</p>
        <div class="hero-meta">
          <span class="chip">{{ resident.room }}</span>
          <span class="chip">{{ capabilityNames[resident.capability] || resident.capability }}</span>
          <span class="chip">{{ resident.texture_label }} · {{ resident.diet_labels?.join(' / ') || '无特殊治疗饮食' }}</span>
          <span class="chip" :class="phase.phase === 'open' ? 'green' : 'amber'">
            <Clock3 :size="13" />{{ phase.phase === 'open' ? `距截止 ${timeLeft(phase.minutes_left)}` : '本餐已截止' }}
          </span>
        </div>
        <div class="hero-actions">
          <button class="btn" @click="startVoice"><Mic :size="17" />{{ listening ? '正在听…' : '语音说想吃什么' }}</button>
          <button class="btn ghost" @click="searchOpen = true; searchResult = null"><Sparkles :size="17" />搜索菜品或营养需求</button>
          <button class="btn ghost" @click="emit('navigate', 'videos')">
            <PlaySquare :size="17" />小课堂
          </button>
        </div>
      </div>
      <div class="hero-art" aria-hidden="true">
        <div class="hero-plate">
          <Utensils :size="44" />
          <span v-if="isFamily">家属查看</span>
          <span v-else-if="isProxy">护理代选</span>
          <span v-else>{{ selected.length || existingOrder?.items.length || 0 }} 道已选</span>
        </div>
        <span class="hero-note">按档案过滤 · 仅展示安全候选</span>
      </div>
    </section>

    <template v-if="page === 'menu'">
      <div class="menu-toolbar panel">
        <div class="date-tabs segmented" role="group" aria-label="选择日期">
          <button v-for="day in dateChoices" :key="day.value" :aria-pressed="state.date === day.value"
            :disabled="busy" @click="changeDate(day.value)">{{ day.label }}</button>
        </div>
        <div class="meal-tabs segmented" role="group" aria-label="选择餐次">
          <button v-for="item in state.meals" :key="item.key" :aria-pressed="state.meal === item.key"
            :disabled="busy" @click="changeMeal(item.key)">{{ item.label }}</button>
        </div>
        <div class="menu-search">
          <Mic :size="16" />
          <input v-model="searchText" aria-label="搜索菜品" placeholder="想吃饺子、想喝汤、想补维生素…"
            @keyup.enter="runSearch()" />
          <button class="btn tiny soft" :disabled="searching" @click="runSearch()">
            <LoaderCircle v-if="searching" class="spin" :size="14" /><Send v-else :size="14" />搜索
          </button>
        </div>
        <div class="menu-toolbar-meta">
          <span class="chip green"><ShieldCheck :size="13" />{{ state.menu.coverage?.choices ?? 0 }} 道可选</span>
          <span v-if="state.menu.coverage?.modified" class="chip amber">{{ state.menu.coverage.modified }} 道需改良</span>
          <span v-if="state.menu.coverage?.quota" class="chip purple">{{ state.menu.coverage.quota }} 道需配额</span>
        </div>
      </div>

      <div v-if="isProxy" class="notice amber">
        <ShieldCheck :size="18" />本档案由护理代选。您仍然可以点“想吃这个”，护理会收到并帮您确认。
      </div>
      <div v-if="state.phase.phase !== 'open'" class="notice muted">
        <Clock3 :size="18" />本餐已截止。需要换菜请让护理发起“配餐调整”，配餐端会即时反馈能否调整。
      </div>

      <div v-if="prompts.length && !isFamily" class="video-prompt panel">
        <div class="prompt-icon"><PlaySquare :size="22" /></div>
        <div>
          <b>{{ prompts[0].video.title }}</b>
          <p>{{ prompts[0].reason }} · {{ prompts[0].video.duration }} 秒</p>
        </div>
        <button class="btn soft" @click="openVideo(prompts[0].video.id)">看小课堂</button>
      </div>

      <div class="personal-menu">
        <div class="menu-main">
          <div class="menu-section-head">
            <div>
              <span class="section-kicker">{{ state.menu.published_by ? '已发布菜单' : '菜单' }}</span>
              <h2>{{ dateLabel() }} {{ mealNames[state.meal as keyof typeof mealNames] }} · 共 {{ menuDishes.length }} 道</h2>
            </div>
            <div class="segmented">
              <button v-for="option in filterOptions" :key="option.id" :aria-pressed="filter === option.id"
                @click="filter = option.id">{{ option.label }}</button>
            </div>
          </div>
          <div class="row" style="margin-bottom:14px;flex-wrap:wrap">
            <button v-for="g in groups" :key="g" class="btn" :class="g===group?'primary':'soft'" @click="group=g">{{ g }}</button>
          </div>
          <div v-if="!menuDishes.length" class="empty">
            <strong>这个餐次还没有发布菜单</strong>
            <span>请稍后再来，或让护理确认配餐安排。</span>
          </div>
          <div v-else class="dish-grid">
            <DishCard v-for="dish in orderedDishes" :key="dish.id" :dish="dish" mode="personal"
              :selected="selected.includes(dish.id)" :favorite="favorites.has(dish.id)" :busy="busy"
              :readonly="isProxy || isFamily" :want-label="isFamily ? '提交偏好' : '想吃这个'"
              :audience="isFamily ? 'family' : 'self'" :show-favorite="!isFamily"
              @add="addDishById" @remove="removeDish"
              @favorite="toggleFavorite" @want="wantDish" @quota="quotaDish" @detail="detailDish = $event" />
          </div>
          <div class="menu-legend">
            <span><i class="dot green"></i>适合您</span>
            <span><i class="dot amber"></i>需质地改良</span>
            <span><i class="dot purple"></i>需护理确认配额</span>
            <span><i class="dot coral"></i>不适合，可表达想吃</span>
          </div>
        </div>

        <div class="menu-side">
          <TrayPanel v-if="canOrder" :state="state" :ids="selected" :role="state.role" :capability="capability"
            :busy="busy" :confirm-label="isProxy ? '请护理代选' : '确认选餐'"
            :show-auto="canOrder" @remove="removeDish" @clear="clearTray" @auto="autoPick"
            @confirm="openConfirm" />
          <div v-else class="side-card panel family-guide">
            <div class="panel-head"><div><span class="section-kicker">{{ isFamily ? '家属协同' : '护理代选档案' }}</span><h3 class="panel-title">不直接下餐单</h3></div></div>
            <p v-if="isFamily">您可以查看菜单、点“提交偏好”告诉护理想给长者吃什么；餐单由长者或护理确认。</p>
            <p v-else>本档案由护理代选。您可以查看菜单、点“想吃这个”表达意愿，护理会收到并帮您确认。</p>
            <button class="btn soft wide" @click="emit('navigate', 'profile')">{{ isFamily ? '去填写偏好' : '查看护理评估' }}</button>
          </div>
          <details class="side-card panel" open>
            <summary style="cursor:pointer;font-weight:600">推荐依据 · {{ state.model?.name }}</summary>
            <p class="small muted">{{ state.model?.scope }}</p>
            <div class="model-stats">
              <span><b>{{ state.model?.events ?? 0 }}</b> 次有效偏好</span>
              <span><b>{{ state.model?.candidates ?? 0 }}</b> 道安全候选</span>
              <span><b>{{ state.model?.safety_violations ?? 0 }}</b> 安全违规</span>
            </div>
            <p v-if="state.model?.cold" class="hint">新入住或偏好证据不足，先使用规则与院内人气；累计 5 次选餐/收藏后启用协同过滤。</p>
          </details>
          <div v-if="existingOrder" class="side-card panel order-mini">
            <span class="section-kicker">本餐已有餐单</span>
            <b>{{ existingOrder.status_label }}</b>
            <p class="small muted">{{ orderDishNames(existingOrder) }}</p>
            <button class="btn tiny" @click="emit('navigate', 'orders')">查看详情 <ChevronRight :size="14" /></button>
          </div>
        </div>
      </div>

      <div v-if="canOrder" class="mobile-tray">
        <button class="tray-fab" @click="trayOpen = true">
          <span class="tray-fab-count">{{ selected.length }}</span>
          <span>已选 {{ selected.length }} 道 · {{ totals.kcal }} kcal</span>
          <ArrowRight :size="18" />
        </button>
      </div>
    </template>

    <template v-else>
      <header class="page-head">
        <div>
          <span class="section-kicker">{{ capabilityNames[resident.capability] }}</span>
          <h1>{{ pageTitle }}</h1>
          <p>{{ residentSummary(resident) }} · {{ dateLabel() }} {{ mealNames[state.meal as keyof typeof mealNames] }}</p>
        </div>
        <div class="segmented" role="group" aria-label="切换日期餐次">
          <button v-for="day in dateChoices" :key="day.value" :aria-pressed="state.date === day.value"
            @click="changeDate(day.value)">{{ day.label }}</button>
          <button v-for="item in state.meals" :key="item.key" :aria-pressed="state.meal === item.key"
            @click="changeMeal(item.key)">{{ item.label }}</button>
        </div>
      </header>

      <section v-if="page === 'orders'" class="orders-page">
        <div class="order-summary panel">
          <div>
            <span class="section-kicker">{{ dateLabel() }} {{ mealNames[state.meal as keyof typeof mealNames] }}</span>
            <h2>{{ existingOrder ? existingOrder.status_label : '尚未订餐' }}</h2>
            <p>{{ existingOrder ? orderDishNames(existingOrder) : '可以在“选餐”里挑菜，或让护理代选。' }}</p>
          </div>
          <div class="row">
            <button v-if="canOrder && state.phase.phase === 'open'" class="btn primary" @click="emit('navigate', 'menu')">
              <Utensils :size="16" />{{ existingOrder ? '修改餐单' : '去选餐' }}
            </button>
            <button v-if="existingOrder && canOrder && state.phase.phase === 'open'" class="btn ghost" @click="cancelOrder(existingOrder)">
              取消餐单
            </button>
          </div>
        </div>
        <div v-if="!orders.length" class="empty"><strong>还没有历史餐单</strong><span>选餐后这里会记录状态与反馈。</span></div>
        <div v-for="order in orders" :key="order.id" class="order-card panel">
          <div class="order-card-head">
            <div>
              <span class="section-kicker">{{ shortDate(order.date) }} {{ mealNames[order.meal as keyof typeof mealNames] }}</span>
              <h3>{{ orderDishNames(order) }}</h3>
              <p class="small muted">{{ order.source_label }} · {{ order.note || '无备注' }}</p>
            </div>
            <span class="chip" :class="statusTone(order.status)">{{ order.status_label }}</span>
          </div>
          <ol v-if="order.status !== 'cancelled'" class="timeline">
            <li v-for="step in orderStep(order)" :key="step.label" :class="{ active: step.active, done: step.done }">
              <i></i><span>{{ step.label }}</span>
            </li>
          </ol>
          <div class="order-items">
            <div v-for="item in order.dishes" :key="item.dish" class="order-item">
              <div>
                <b>{{ item.name }}</b>
                <span class="small muted">{{ item.texture_label }} {{ item.note ? `· ${item.note}` : '' }}</span>
              </div>
              <div class="row">
                <span v-if="currentFeedback(order, item.dish)" class="chip green">{{ feedbackLabel(currentFeedback(order, item.dish)) }}</span>
                <button v-else-if="order.status === 'delivered'" class="btn tiny soft"
                  @click="openFeedback(order, item.dish)"><Star :size="14" />去反馈</button>
              </div>
            </div>
          </div>
          <div class="order-card-foot">
            <span class="muted small">{{ order.intent?.expressed_by ? `意愿来源：${order.intent.expressed_by}` : '' }}</span>
            <button v-if="order.status === 'delivered' && !state.feedback.some(f => f.order_id === order.id)"
              class="btn tiny" @click="openFeedback(order)">本餐整体反馈</button>
          </div>
        </div>
      </section>

      <section v-if="page === 'videos'" class="videos-page">
        <div v-if="prompts.length" class="prompt-row">
          <article v-for="prompt in prompts" :key="prompt.video.id" class="prompt-card">
            <span class="chip amber">{{ prompt.reason }}</span>
            <h3>{{ prompt.video.title }}</h3>
            <p>{{ prompt.video.summary }}</p>
            <div class="row">
              <button class="btn primary" @click="openVideo(prompt.video.id)"><PlaySquare :size="16" />播放 {{ prompt.video.duration }} 秒</button>
              <span class="tiny-text">{{ prompt.video.presenter }}</span>
            </div>
          </article>
        </div>
        <div class="video-grid">
          <article v-for="video in videos" :key="video.id" class="video-card">
            <div class="video-card-art" :class="video.tone">
              <PlaySquare :size="30" />
              <span>{{ video.duration }}s</span>
            </div>
            <div class="video-card-body">
              <span class="chip muted">{{ video.source_type === 'national' ? '权威存量' : '院内实拍' }}</span>
              <h3>{{ video.title }}</h3>
              <p>{{ video.summary }}</p>
              <div class="row between">
                <span class="tiny-text">{{ video.presenter }}</span>
                <button class="btn tiny soft" @click="openVideo(video.id)">播放</button>
              </div>
            </div>
          </article>
        </div>
      </section>

      <section v-if="page === 'requests'" class="requests-page">
        <div class="panel wish-form">
          <div class="panel-head">
            <div><span class="section-kicker">主动表达</span><h2 class="panel-title">想吃点什么？</h2>
              <p class="panel-sub">菜单上没有的、咬不动的、想换口味的，都可以说。配餐端会给出有理由的回复。</p>
            </div>
            <MessageSquareHeart :size="20" />
          </div>
          <div class="row">
            <input v-model="wishText" class="input" placeholder="例如：想吃手工饺子、想喝热汤" aria-label="想吃的菜" @keyup.enter="submitWish" />
            <button class="btn primary" :disabled="busy" @click="submitWish"><Send :size="16" />提交</button>
          </div>
        </div>
        <div v-if="!ownRequests.length" class="empty"><strong>还没有心愿记录</strong><span>说出想吃的菜，护理和配餐端会看到。</span></div>
        <div v-for="item in ownRequests" :key="item.id" class="request-card panel">
          <div class="request-head">
            <div>
              <span class="section-kicker">{{ item.category }} · {{ item.source === 'family' ? '家属提交' : '本人表达' }}</span>
              <h3>{{ item.desired }}</h3>
              <p class="small muted">{{ item.reason }}</p>
            </div>
            <span class="chip" :class="item.status === 'pending' ? 'amber' : item.status === 'rejected' ? 'muted' : 'green'">
              {{ requestStatusNames[item.status] }}
            </span>
          </div>
          <p v-if="item.reply" class="reply"><b>配餐回复：</b>{{ item.reply }}</p>
          <p v-if="item.alternative_dish_name" class="small muted">替代方案：{{ item.alternative_dish_name }}</p>
        </div>
        <div class="quota-card panel">
          <div class="panel-head"><div><span class="section-kicker">弹性配额</span><h3 class="panel-title">治疗饮食的可选空间</h3>
            <p class="panel-sub">配额不是绕过安全，而是营养师预设、护理确认并记录的一次弹性选择。</p></div><ShieldCheck :size="20" /></div>
          <div v-if="!ownQuotas.length" class="empty small">暂无配额记录</div>
          <div v-for="quota in ownQuotas" :key="quota.id" class="quota-row">
            <div><b>{{ quota.diet }}</b><span class="small muted">{{ quota.week }} · {{ quota.granted_by }}</span></div>
            <span class="chip" :class="quota.status === 'available' ? 'green' : 'muted'">{{ quota.status === 'available' ? '可用' : '已使用' }}</span>
          </div>
        </div>
      </section>

      <section v-if="page === 'profile'" class="profile-page">
        <div class="profile-grid">
          <div class="panel profile-card">
            <div class="row">
              <span class="avatar large">{{ resident.name?.[0] }}</span>
              <div><h2>{{ resident.name }}</h2><p class="muted">{{ resident.age }}岁 · {{ resident.room }} · {{ resident.care_unit }}</p></div>
            </div>
            <div class="profile-tags">
              <span class="chip">{{ capabilityNames[resident.capability] }}</span>
              <span class="chip amber">{{ resident.texture_label }}</span>
              <span v-for="diet in resident.diet_labels" :key="diet" class="chip blue">{{ diet }}</span>
              <span v-for="allergy in resident.allergies" :key="allergy" class="chip coral">过敏：{{ allergy }}</span>
              <span v-for="taboo in resident.taboos" :key="taboo" class="chip purple">{{ taboo }}</span>
            </div>
            <p v-if="resident.notes" class="care-note">{{ resident.notes }}</p>
            <div class="family-line"><span class="muted small">家属联系人</span><b>{{ resident.family?.relation }} {{ resident.family?.name }}</b></div>
            <button class="btn soft" @click="props.notify('已提醒护理；档案修改需护理/营养师确认')">
              <Heart :size="16" />联系护理修改档案
            </button>
          </div>
          <div class="panel">
            <div class="panel-head"><div><span class="section-kicker">八维评估摘要</span><h3 class="panel-title">护理评估</h3></div><ShieldCheck :size="18" /></div>
            <div class="assessment-bars">
              <div v-for="item in profileAssessments" :key="item.key" class="assessment-row">
                <span>{{ item.label }}</span>
                <div class="bar"><i :style="{ width: `${(item.value / item.max) * 100}%` }"></i></div>
                <b>{{ item.value }}/{{ item.max }}</b>
              </div>
            </div>
            <div class="divider"></div>
            <p class="hint">评估由护理人员维护；长者端只读。用药：{{ resident.meds?.join('、') || '未记录' }}；户外活动：{{ resident.outdoor_minutes ?? '—' }} 分钟/天。</p>
          </div>
          <div class="panel">
            <div class="panel-head"><div><span class="section-kicker">口味偏好</span><h3 class="panel-title">我喜欢</h3></div><Leaf :size="18" /></div>
            <div class="tag-picker">
              <button v-for="tag in state.tags" :key="tag" class="tag-choice"
                :class="{ active: preferenceDraft.includes(tag) }" :disabled="isFamily"
                @click="togglePreference(tag)">{{ tag }}</button>
            </div>
            <p v-if="isFamily" class="hint">家属请通过下方“告诉护理”提交偏好，由护理审核后并入档案。</p>
            <button v-else class="btn primary" :disabled="busy" @click="savePreferences">保存偏好</button>
          </div>
          <div class="panel">
            <div class="panel-head"><div><span class="section-kicker">家属协同</span><h3 class="panel-title">告诉护理</h3></div><UsersRound :size="18" /></div>
            <template v-if="isFamily">
              <textarea v-model="familyText" class="textarea" maxlength="300"
                placeholder="例如：妈妈爱吃软烂的南瓜和清蒸鱼，但怕鱼刺；最近胃口一般。"></textarea>
              <div class="tag-picker compact">
                <button v-for="tag in state.tags.slice(0, 12)" :key="tag" class="tag-choice"
                  :class="{ active: familyTags.includes(tag) }" @click="toggleFamilyTag(tag)">{{ tag }}</button>
              </div>
              <button class="btn primary" :disabled="busy" @click="submitFamilyInput"><Send :size="15" />提交护理审核</button>
            </template>
            <p v-else class="hint">家属可通过授权渠道提交“老人爱吃什么”，进入偏好档案前由护理审核。</p>
            <div v-for="item in familyInputs" :key="item.id" class="family-input">
              <div><b>{{ item.author }}</b><span class="chip" :class="item.status === 'accepted' ? 'green' : 'amber'">{{ item.status === 'accepted' ? '已并入档案' : '待审核' }}</span></div>
              <p>{{ item.text }}</p>
              <span class="tiny-text">{{ item.created_at?.slice(0, 10) }}</span>
            </div>
          </div>
        </div>
      </section>
    </template>

    <Teleport to="body">
      <div v-if="trayOpen && canOrder" class="sheet-backdrop" @click.self="trayOpen = false">
        <div class="sheet narrow" role="dialog" aria-modal="true" aria-label="餐盘">
          <header class="sheet-head"><div><h2>我的餐盘</h2><p>{{ dateLabel() }} {{ mealNames[state.meal as keyof typeof mealNames] }}</p></div>
            <button class="icon-btn" aria-label="关闭" @click="trayOpen = false"><X :size="20" /></button>
          </header>
          <div class="sheet-body">
            <TrayPanel :state="state" :ids="selected" :role="state.role" :capability="capability" :busy="busy"
              compact :confirm-label="isProxy ? '请护理代选' : '确认选餐'" :show-auto="canOrder"
              @remove="removeDish" @clear="clearTray" @auto="autoPick" @confirm="trayOpen = false; openConfirm()" />
          </div>
        </div>
      </div>
    </Teleport>

    <Sheet v-if="detailDish" :title="detailDish.name" :subtitle="`${detailDish.category} · ${detailDish.texture_label || ''}`"
      @close="detailDish = null">
      <div class="detail-layout">
        <img class="detail-image" :src="detailDish.image" :alt="detailDish.name" />
        <div class="stack">
          <div class="row">
            <span class="chip" :class="detailDish.my?.status === 'excluded' ? 'coral' : detailDish.my?.status === 'modified' ? 'amber' : 'green'">
              {{ detailDish.my?.status === 'excluded' ? '不适合您' : detailDish.my?.status === 'modified' ? `需做${detailDish.my.texture_label}` : '适合您' }}
            </span>
            <span v-if="detailDish.my?.hard_reasons?.[0]" class="small muted">{{ detailDish.my.hard_reasons[0].detail }}</span>
          </div>
          <div class="detail-nutrients">
            <span><b>{{ detailDish.kcal }}</b> kcal</span><span><b>{{ detailDish.protein }}</b>g 蛋白</span>
            <span><b>{{ detailDish.fat }}</b>g 脂肪</span><span><b>{{ detailDish.carbs }}</b>g 碳水</span>
            <span><b>{{ detailDish.sodium }}</b>mg 钠</span><span><b>{{ detailDish.fiber }}g</b> 纤维</span>
          </div>
          <p><b>食材：</b>{{ detailDish.ingredients.join('、') }}</p>
          <p><b>过敏原：</b>{{ detailDish.allergens.length ? detailDish.allergens.join('、') : '无已知过敏原' }}</p>
          <p><b>质地做法：</b>{{ detailDish.texture_notes?.[detailDish.my?.texture || detailDish.texture] || '按标准制作' }}</p>
          <p class="hint">营养值为示例估算，实际以配餐核实为准；过敏原和质地要求需护理/营养师复核。</p>
          <div class="row">
            <button v-if="detailDish.my?.status === 'excluded'" class="btn coral" @click="wantDetail">
              <MessageSquareHeart :size="16" />想吃这个
            </button>
            <button v-else-if="canOrder" class="btn primary" @click="addDetail">
              <Utensils :size="16" />加入餐盘
            </button>
          </div>
        </div>
      </div>
    </Sheet>

    <Sheet v-if="confirmOpen" title="确认选餐" :subtitle="`${dateLabel()} ${mealNames[state.meal as keyof typeof mealNames]} · ${trayHint}`"
      @close="confirmOpen = false">
      <div class="confirm-box">
        <div class="confirm-list">
          <div v-for="dish in selectedDishes" :key="dish.id" class="confirm-item">
            <span>{{ dish.name }}</span>
            <b>{{ dish.kcal }} kcal · 蛋白 {{ dish.protein }}g</b>
            <span class="chip muted">{{ dish.my?.texture_label || dish.texture_label }}</span>
          </div>
        </div>
        <div class="confirm-nutrition">
          <span><b>{{ totals.kcal }}</b> kcal</span><span><b>{{ totals.protein }}</b>g 蛋白</span>
          <span><b>{{ totals.sodium }}</b>mg 钠</span><span><b>{{ totals.fiber }}</b>g 纤维</span>
        </div>
        <label class="field"><span class="label">给配餐的备注（可选）</span>
          <textarea v-model="orderNote" class="textarea" maxlength="120" placeholder="例如：汤分装、少盐、鱼去刺"></textarea>
        </label>
        <p class="hint">{{ capability === 'assisted' ? '提交后进入护理确认台，由护理陪同老人确认意愿。' : '提交后仍可在截止前修改。' }}</p>
      </div>
      <template #footer>
        <button class="btn ghost" @click="confirmOpen = false">再看看</button>
        <button class="btn primary" :disabled="busy" @click="submitOrder">
          <Check :size="16" />{{ capability === 'assisted' ? '发送护理确认' : '提交餐单' }}
        </button>
      </template>
    </Sheet>

    <Sheet v-if="searchOpen" title="想吃什么，告诉膳知" subtitle="三档响应：直接可选 / 质地改良 / 加菜请求；不会绕过过敏与吞咽安全。"
      wide @close="searchOpen = false">
      <div class="search-sheet">
        <div class="search-sheet-bar">
          <Mic :size="18" />
          <input v-model="searchText" class="input" aria-label="搜索菜品或营养需求" placeholder="想吃饺子、想喝汤、想补维生素…" @keyup.enter="runSearch()" />
          <button class="btn soft" :disabled="searching" @click="runSearch()">
            <LoaderCircle v-if="searching" class="spin" :size="15" /><Send v-else :size="15" />搜索
          </button>
          <button class="btn ghost icon-only" aria-label="语音输入" @click="startVoice"><Mic :size="17" /></button>
        </div>
        <div class="search-hints">
          <button v-for="hint in searchHints" :key="hint" class="chip muted" @click="searchText = hint; runSearch()">{{ hint }}</button>
        </div>
        <div v-if="!searchResult" class="search-empty">
          <Sparkles :size="28" />
          <p>可以试着说“我想吃红烧肉”，或者“想补维生素但不知道吃什么”。</p>
        </div>
        <template v-else>
          <div class="search-answer">
            <span class="tier-badge" :class="`tier-${searchResult.tier}`">{{ searchTierText }}</span>
            <h3>{{ searchResult.title }}</h3>
            <p>{{ searchResult.message }}</p>
            <p class="one-liner">{{ searchResult.one_liner }}</p>
            <div class="row">
              <button v-if="searchResult.video" class="btn tiny soft" @click="openVideo(searchResult.video)">
                <PlaySquare :size="14" />看小课堂
              </button>
              <button v-if="searchResult.gap_note" class="btn tiny ghost" @click="submitGapNote">
                交给营养师
              </button>
              <button v-if="searchResult.quota" class="btn tiny amber" @click="requestQuota(searchResult.matches[0])">
                申请配额（剩余 {{ searchResult.quota.available }} 次）
              </button>
            </div>
          </div>

          <div v-if="searchResult.nutrition" class="nutrition-translation">
            <div v-for="gap in searchResult.nutrition.gaps.slice(0, 4)" :key="gap.nutrient" class="gap-card">
              <b>{{ nutrientNames[gap.nutrient] || gap.nutrient }}</b><span class="chip" :class="gap.risk === 'high' ? 'coral' : 'amber'">{{ gap.risk === 'high' ? '高风险' : '关注' }}</span>
              <p>{{ gap.evidence.join('；') }}</p>
            </div>
          </div>

          <div v-if="searchResult.matches.length" class="search-matches">
            <article v-for="match in searchResult.matches" :key="match.dish.id" class="search-match">
              <img :src="match.dish.image" :alt="match.dish.name" />
              <div class="search-match-body">
                <div class="row between">
                  <b>{{ match.dish.name }}</b>
                  <span class="chip" :class="match.evaluation.status === 'allowed' ? 'green' : match.evaluation.status === 'modified' ? 'amber' : match.evaluation.status === 'quota' ? 'purple' : 'coral'">
                    {{ match.evaluation.status === 'allowed' ? '可直接选' : match.evaluation.status === 'modified' ? (match.evaluation.modification ? `改良为${match.evaluation.texture_label}` : '需调整口味/份量') : match.evaluation.status === 'quota' ? '需配额' : '不适合' }}
                  </span>
                </div>
                <p class="small muted">{{ match.reason || match.evaluation.hard_reasons?.[0]?.detail || match.evaluation.soft_reasons?.[0]?.detail || '已按档案检查' }}</p>
                <div class="row">
                  <span class="tiny-text">{{ match.dish.kcal }} kcal · 蛋白 {{ match.dish.protein }}g</span>
                  <button v-if="['allowed', 'modified'].includes(match.evaluation.status) && canOrder"
                    class="btn tiny primary" @click="addFromSearch(match)">加入餐盘</button>
                  <button v-else-if="match.evaluation.status === 'quota'" class="btn tiny amber" @click="requestQuota(match)">申请配额</button>
                  <button v-else class="btn tiny coral" @click="requestFromSearch(match)">想吃这个</button>
                </div>
              </div>
            </article>
          </div>

          <div v-if="searchResult.alternatives.length" class="search-alts">
            <h4>更适合您的替代</h4>
            <div class="alt-grid">
              <button v-for="alt in searchResult.alternatives" :key="alt.dish.id" class="alt-card"
                :disabled="busy" @click="addFromSearch(alt)">
                <img :src="alt.dish.image" :alt="alt.dish.name" />
                <span><b>{{ alt.dish.name }}</b><small>{{ alt.evaluation.texture_label }} · {{ alt.dish.kcal }} kcal</small></span>
                <Plus :size="15" />
              </button>
            </div>
          </div>

          <div v-if="searchResult.request" class="request-draft">
            <div><b>菜单里没有这道菜</b><p>可以请配餐端安排，或回复替代方案。您的过敏与吞咽要求会一起发给配餐端。</p></div>
            <button class="btn primary" :disabled="busy" @click="requestFromSearch(null)">
              <Send :size="15" />发送加菜请求
            </button>
          </div>
          <p v-if="searchResult.nutrition?.gap_notes?.length" class="hint">
            {{ searchResult.nutrition.gap_notes.join('；') }}
          </p>
        </template>
      </div>
    </Sheet>

    <Sheet v-if="feedbackOpen && feedbackOrder" title="这餐吃得怎么样？" :subtitle="`${shortDate(feedbackOrder.date)} ${mealNames[feedbackOrder.meal as keyof typeof mealNames]} · ${orderDishNames(feedbackOrder)}`"
      @close="feedbackOpen = false">
      <div class="feedback-form">
        <label class="field"><span class="label">这道菜</span>
          <select v-model.number="feedbackDish" class="select">
            <option v-for="item in feedbackOrder.dishes" :key="item.dish" :value="item.dish">{{ item.name }}</option>
          </select>
        </label>
        <div class="rating-row" role="group" aria-label="口味评价">
          <button :aria-pressed="rating === 1" @click="rating = 1"><ThumbsUp :size="20" />喜欢</button>
          <button :aria-pressed="rating === 0" @click="rating = 0"><Info :size="20" />一般</button>
          <button :aria-pressed="rating === -1" @click="rating = -1"><ThumbsDown :size="20" />不喜欢</button>
        </div>
        <div class="field"><span class="label">吃了多少</span>
          <div class="intake-row">
            <button v-for="value in [0, 25, 50, 75, 100]" :key="value" class="chip"
              :class="{ 'chip solid': intake === value }" @click="intake = value">{{ value }}%</button>
          </div>
        </div>
        <div class="field"><span class="label">主要原因</span>
          <div class="reason-row">
            <button v-for="item in reasonOptions" :key="item" class="chip" :class="{ 'chip solid': reason === item }"
              @click="reason = item">{{ item }}</button>
          </div>
        </div>
        <label class="field"><span class="label">补充说明（可选）</span>
          <textarea v-model="feedbackNote" class="textarea" maxlength="120" placeholder="例如：菜有点凉、汤很好喝"></textarea>
        </label>
        <p class="hint">质地、温度、份量问题会进入照护改进，不会被当成“不喜欢这道菜”。</p>
      </div>
      <template #footer>
        <button class="btn ghost" @click="feedbackOpen = false">稍后再填</button>
        <button class="btn primary" :disabled="busy" @click="submitFeedback"><Check :size="16" />保存反馈</button>
      </template>
    </Sheet>
  </div>
</template>

<style scoped>
.personal-view { display: flex; flex-direction: column; gap: 16px; }
.personal-hero { display: grid; grid-template-columns: minmax(0, 1fr) 220px; gap: 16px; align-items: center; }
.hero-eyebrow { display: inline-flex; gap: 6px; align-items: center; font-size: 12px; color: rgba(249,244,232,.72); letter-spacing: .04em; }
.hero-art { position: relative; display: grid; place-items: center; }
.hero-plate { width: 160px; height: 160px; border-radius: 50%; border: 1px solid rgba(255,255,255,.25); display: grid; place-items: center; gap: 6px; color: #f4eddc; background: radial-gradient(circle, rgba(255,255,255,.16), transparent 68%); }
.hero-plate span { font-size: 11.5px; color: rgba(249,244,232,.72); }
.hero-note { position: absolute; bottom: -2px; font-size: 10.5px; color: rgba(249,244,232,.55); letter-spacing: .06em; }
.menu-toolbar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; padding: 12px 14px; }
.menu-search { display: flex; align-items: center; gap: 8px; border: 1px solid var(--line-strong); border-radius: 999px; padding: 4px 5px 4px 12px; background: var(--surface); flex: 1; min-width: 240px; }
.menu-search input { border: 0; outline: 0; flex: 1; min-width: 120px; background: transparent; font-size: 13.5px; }
.menu-toolbar-meta { display: flex; gap: 5px; flex-wrap: wrap; }
.notice { display: flex; gap: 9px; align-items: center; padding: 11px 14px; border-radius: 12px; font-size: 13px; }
.notice.amber { background: var(--amber-soft); color: #7b4e0d; }
.notice.muted { background: var(--surface-2); color: var(--muted); border: 1px solid var(--line); }
.video-prompt { display: flex; align-items: center; gap: 13px; padding: 13px 15px; }
.video-prompt p { color: var(--muted); font-size: 12px; margin-top: 2px; }
.video-prompt .btn { margin-left: auto; }
.prompt-icon { width: 42px; height: 42px; border-radius: 12px; background: var(--amber-soft); color: #7b4e0d; display: grid; place-items: center; flex: 0 0 auto; }
.personal-menu { display: grid; grid-template-columns: minmax(0, 1fr) 320px; gap: 16px; align-items: start; }
.menu-main { min-width: 0; }
.menu-section-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 12px; margin: 2px 0 12px; flex-wrap: wrap; }
.section-kicker { text-transform: uppercase; letter-spacing: .12em; font-size: 10.5px; color: var(--muted); font-weight: 700; }
.menu-section-head h2 { font-family: var(--font-display); font-size: 22px; margin-top: 2px; }
.dish-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(215px, 1fr)); gap: 12px; }
.menu-side { display: flex; flex-direction: column; gap: 12px; position: sticky; top: 92px; }
.side-card { padding: 16px; }
.family-guide p { color: var(--muted); font-size: 12.5px; line-height: 1.6; margin: 8px 0 12px; }
.model-stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; margin: 10px 0; }
.model-stats span { font-size: 10.5px; color: var(--muted); }
.model-stats b { display: block; font-size: 17px; color: var(--ink); }
.order-mini { display: flex; flex-direction: column; gap: 5px; }
.order-mini p { margin-bottom: 4px; }
.menu-legend { display: flex; gap: 12px; flex-wrap: wrap; margin-top: 13px; color: var(--muted); font-size: 11.5px; }
.menu-legend span { display: inline-flex; align-items: center; gap: 5px; }
.dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
.dot.green { background: var(--green); } .dot.amber { background: var(--amber); }
.dot.purple { background: var(--purple); } .dot.coral { background: var(--coral); }
.mobile-tray { display: none; }

.page-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 14px; flex-wrap: wrap; margin: 2px 0 4px; }
.page-head h1 { font-family: var(--font-display); font-size: 28px; margin-top: 2px; }
.page-head p { color: var(--muted); font-size: 13px; margin-top: 3px; }
.orders-page, .videos-page, .requests-page, .profile-page { display: flex; flex-direction: column; gap: 14px; }
.order-summary { display: flex; justify-content: space-between; gap: 18px; align-items: center; flex-wrap: wrap; }
.order-summary h2 { font-family: var(--font-display); font-size: 26px; margin: 2px 0 3px; }
.order-summary p { color: var(--muted); font-size: 13px; }
.order-card { padding: 17px; }
.order-card-head { display: flex; justify-content: space-between; gap: 14px; align-items: flex-start; flex-wrap: wrap; }
.order-card-head h3 { font-size: 18px; margin: 3px 0; }
.timeline { display: flex; gap: 0; margin: 14px 0 4px; }
.timeline li { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 5px; color: var(--muted-2); font-size: 11px; position: relative; }
.timeline li::before { content: ""; position: absolute; top: 6px; left: -50%; width: 100%; height: 1px; background: var(--line); }
.timeline li:first-child::before { display: none; }
.timeline i { width: 12px; height: 12px; border-radius: 50%; background: var(--line-strong); position: relative; z-index: 1; }
.timeline li.done i, .timeline li.active i { background: var(--green); }
.timeline li.active { color: var(--green-deep); font-weight: 700; }
.timeline li.done::before { background: var(--green); }
.order-items { border-top: 1px solid var(--line); margin-top: 10px; padding-top: 6px; }
.order-item { display: flex; justify-content: space-between; gap: 10px; padding: 7px 0; border-bottom: 1px dashed var(--line); font-size: 13px; flex-wrap: wrap; }
.order-item:last-child { border-bottom: 0; }
.order-item b { font-weight: 650; }
.order-item .small { margin-left: 7px; }
.order-card-foot { display: flex; justify-content: space-between; gap: 10px; margin-top: 8px; align-items: center; flex-wrap: wrap; }
.wish-form { display: flex; flex-direction: column; gap: 12px; }
.reply { background: var(--green-soft); color: var(--green-deep); border-radius: 10px; padding: 9px 11px; font-size: 13px; margin-top: 8px; }
.request-card { padding: 15px; }
.request-head { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; }
.request-head h3 { font-size: 18px; margin: 3px 0; }
.quota-card { padding: 16px; }
.quota-row { display: flex; justify-content: space-between; align-items: center; gap: 10px; border-top: 1px dashed var(--line); padding: 8px 0; }
.quota-row:first-of-type { border-top: 0; }
.quota-row b { font-size: 13.5px; }
.quota-row .small { margin-left: 8px; }
.profile-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.profile-card { display: flex; flex-direction: column; gap: 13px; }
.profile-card h2 { font-family: var(--font-display); font-size: 24px; }
.profile-tags { display: flex; flex-wrap: wrap; gap: 5px; }
.care-note { padding: 10px 12px; border-radius: 10px; background: var(--amber-soft); color: #6b4a16; font-size: 12.5px; }
.family-line { display: flex; flex-direction: column; gap: 1px; border-top: 1px solid var(--line); padding-top: 10px; }
.assessment-bars { display: flex; flex-direction: column; gap: 9px; }
.assessment-row { display: grid; grid-template-columns: 54px 1fr 40px; align-items: center; gap: 8px; font-size: 12px; }
.assessment-row b { text-align: right; font-size: 11.5px; color: var(--muted); }
.tag-picker { display: flex; flex-wrap: wrap; gap: 5px; margin-bottom: 10px; }
.tag-picker.compact { margin-top: 8px; }
.tag-choice { border: 1px solid var(--line); background: var(--surface); border-radius: 999px; padding: 4px 9px; font-size: 12px; color: var(--muted); }
.tag-choice:hover { border-color: var(--line-strong); }
.tag-choice.active { background: var(--green-soft); border-color: transparent; color: var(--green-deep); font-weight: 650; }
.family-input { border-top: 1px dashed var(--line); padding-top: 9px; margin-top: 10px; font-size: 12.5px; }
.family-input > div { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.family-input p { color: var(--muted); margin: 4px 0; }
.prompt-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; }
.prompt-card { background: linear-gradient(135deg, #fff7e7, #f7ead3); border: 1px solid #ead9b8; border-radius: 16px; padding: 16px; display: flex; flex-direction: column; gap: 7px; }
.prompt-card h3 { font-family: var(--font-display); font-size: 19px; }
.prompt-card p { color: #6b5a3d; font-size: 12.5px; flex: 1; }
.video-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 12px; }
.video-card { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; overflow: hidden; display: flex; flex-direction: column; }
.video-card-art { aspect-ratio: 16 / 8; display: flex; justify-content: space-between; align-items: flex-end; padding: 14px; color: var(--green-deep); background: linear-gradient(135deg, #dcebdc, #c9ddcc); }
.video-card-art.amber { background: linear-gradient(135deg, #f5e9d2, #ecd6ad); color: #7b4e0d; }
.video-card-art.blue { background: linear-gradient(135deg, #dce9f0, #c7dce7); color: #28536b; }
.video-card-art.coral { background: linear-gradient(135deg, #f3e0da, #eccfc4); color: #8c352c; }
.video-card-art span { font-size: 11px; background: rgba(255,255,255,.55); padding: 2px 7px; border-radius: 99px; }
.video-card-body { padding: 12px 13px; display: flex; flex-direction: column; gap: 6px; }
.video-card-body h3 { font-size: 16px; }
.video-card-body p { color: var(--muted); font-size: 12px; flex: 1; }
.detail-layout { display: grid; grid-template-columns: 240px 1fr; gap: 16px; }
.detail-image { border-radius: 14px; aspect-ratio: 4/3; object-fit: cover; width: 100%; }
.detail-nutrients { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; background: var(--surface-2); padding: 10px; border-radius: 10px; font-size: 11.5px; color: var(--muted); }
.detail-nutrients b { color: var(--ink); }
.confirm-box { display: flex; flex-direction: column; gap: 13px; }
.confirm-list { display: flex; flex-direction: column; gap: 5px; }
.confirm-item { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 8px 10px; background: var(--surface-2); border-radius: 9px; font-size: 13px; }
.confirm-item b { font-size: 11.5px; color: var(--muted); font-weight: 500; }
.confirm-nutrition { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; background: var(--green-soft); color: var(--green-deep); border-radius: 10px; padding: 10px; font-size: 11.5px; }
.confirm-nutrition b { display: block; font-size: 16px; }
.search-sheet { display: flex; flex-direction: column; gap: 14px; }
.search-sheet-bar { display: flex; gap: 7px; align-items: center; }
.search-sheet-bar input { flex: 1; }
.search-hints { display: flex; gap: 5px; flex-wrap: wrap; }
.search-hints .chip { cursor: pointer; border: 0; }
.search-empty { padding: 26px; text-align: center; color: var(--muted); display: grid; justify-items: center; gap: 8px; background: var(--surface-2); border-radius: 14px; }
.search-answer { background: var(--green-soft); border-radius: 14px; padding: 15px; display: flex; flex-direction: column; gap: 5px; }
.search-answer h3 { font-family: var(--font-display); font-size: 21px; }
.search-answer p { color: var(--ink-soft); font-size: 13px; }
.search-answer .one-liner { font-weight: 650; color: var(--green-deep); }
.tier-badge { display: inline-flex; align-self: flex-start; padding: 3px 9px; border-radius: 99px; font-size: 11px; font-weight: 700; background: var(--surface); color: var(--muted); }
.tier-badge.tier-1 { color: var(--green-deep); }
.tier-badge.tier-2 { color: #7b4e0d; background: var(--amber-soft); }
.tier-badge.tier-3 { color: #8c352c; background: var(--coral-soft); }
.nutrition-translation { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 8px; }
.gap-card { border: 1px solid var(--line); border-radius: 11px; padding: 10px; font-size: 12px; display: flex; flex-direction: column; gap: 3px; }
.gap-card p { color: var(--muted); }
.search-matches { display: flex; flex-direction: column; gap: 8px; }
.search-match { display: flex; gap: 11px; border: 1px solid var(--line); border-radius: 13px; padding: 9px; background: var(--surface); }
.search-match img { width: 82px; height: 82px; object-fit: cover; border-radius: 9px; flex: 0 0 auto; }
.search-match-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 5px; }
.search-match-body b { font-size: 14.5px; }
.search-match-body p { line-height: 1.4; }
.search-alts h4 { font-size: 13px; margin-bottom: 7px; }
.alt-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 7px; }
.alt-card { display: flex; align-items: center; gap: 8px; border: 1px solid var(--line); background: var(--surface); border-radius: 10px; padding: 6px; text-align: left; }
.alt-card:hover { border-color: var(--green); }
.alt-card img { width: 42px; height: 42px; border-radius: 7px; object-fit: cover; }
.alt-card span { display: flex; flex-direction: column; flex: 1; min-width: 0; }
.alt-card b { font-size: 12.5px; }
.alt-card small { color: var(--muted); font-size: 10.5px; }
.request-draft { display: flex; justify-content: space-between; align-items: center; gap: 12px; background: var(--amber-soft); border-radius: 12px; padding: 12px; flex-wrap: wrap; }
.request-draft p { color: #6b4a16; font-size: 12px; margin-top: 2px; }
.feedback-form { display: flex; flex-direction: column; gap: 14px; }
.rating-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 7px; }
.rating-row button { border: 1px solid var(--line); background: var(--surface); border-radius: 11px; padding: 11px; display: flex; flex-direction: column; align-items: center; gap: 3px; color: var(--muted); }
.rating-row button[aria-pressed="true"] { border-color: var(--green); background: var(--green-soft); color: var(--green-deep); font-weight: 700; }
.intake-row, .reason-row { display: flex; gap: 5px; flex-wrap: wrap; }
.intake-row .chip, .reason-row .chip { border: 1px solid var(--line); background: var(--surface); cursor: pointer; }
.intake-row .chip.solid, .reason-row .chip.solid { background: var(--green); color: #fff; border-color: var(--green); }
@media (max-width: 1080px) {
  .personal-hero { grid-template-columns: 1fr; }
  .hero-art { display: none; }
  .personal-menu { grid-template-columns: 1fr; }
  .menu-side { display: none; }
  .mobile-tray { display: block; position: sticky; bottom: 12px; z-index: 20; }
  .tray-fab { width: 100%; border: 1px solid rgba(255,255,255,.3); border-radius: 16px; background: var(--green-deep); color: #fff; padding: 12px 14px; display: flex; align-items: center; gap: 9px; box-shadow: var(--shadow-lg); font-weight: 650; }
  .tray-fab-count { width: 26px; height: 26px; display: grid; place-items: center; background: rgba(255,255,255,.18); border-radius: 50%; font-size: 12px; }
  .tray-fab span:nth-child(2) { flex: 1; text-align: left; }
}
@media (max-width: 760px) {
  .menu-toolbar { padding: 10px; }
  .menu-search { order: 5; width: 100%; flex-basis: 100%; }
  .menu-toolbar-meta { display: none; }
  .dish-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; }
  .profile-grid, .detail-layout { grid-template-columns: 1fr; }
  .detail-image { max-height: 220px; }
  .search-match img { width: 64px; height: 64px; }
  .timeline { gap: 0; }
  .timeline li { font-size: 9.5px; }
}
@media (max-width: 430px) {
  .dish-grid { grid-template-columns: 1fr; }
  .personal-hero { padding: 20px; }
  .hero-actions { flex-direction: column; align-items: stretch; }
  .hero-actions .btn { width: 100%; }
  .confirm-nutrition { grid-template-columns: repeat(2, 1fr); }
}
</style>
