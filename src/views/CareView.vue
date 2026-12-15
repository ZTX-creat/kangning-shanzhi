<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  AlertTriangle, ArrowRight, BookOpen, CalendarDays, Check, ChevronRight, CircleAlert, ClipboardList,
  Clock3, FileText, HeartHandshake, History, LoaderCircle, MessageSquareHeart, Plus,
  RefreshCw, ShieldCheck, Sparkles, Stethoscope, UsersRound, Utensils, Wand2, X,
} from 'lucide-vue-next'
import AssessmentForm from './AssessmentForm.vue'
import CareEducationPane from './CareEducationPane.vue'
import CareCirclePanel from './CareCirclePanel.vue'
import DishCard from '../components/DishCard.vue'
import Sheet from '../components/Sheet.vue'
import TrayPanel from '../components/TrayPanel.vue'
import {
  capabilityNames, mealNames, nutrition, requestStatusNames, residentSummary, shortDate,
  sourceNames, timeLeft, statusNames,
} from '../lib/format'
import type {
  AdjustmentData, AlertRow, Context, MenuDish, Order, RequestData, Resident, State, WriteAction,
} from '../types'

const props = defineProps<{
  state: State
  ctx: Context
  busy: boolean
  write: WriteAction
  search: (text: string) => Promise<unknown>
  select: (patch: Partial<Context>) => Promise<void>
  notify: (text: string) => void
}>()
const emit = defineEmits<{ 'open-video': [id: string] }>()

const active = ref<'overview' | 'residents' | 'order' | 'coord' | 'education' | 'messages'>('overview')
const selected = ref<number[]>([])
const confirmOpen = ref(false)
const orderNote = ref('')
const intentNote = ref('')
const quotaConfirm = ref(false)
const assessmentOpen = ref(false)
const outreachRow = ref<AlertRow | null>(null)
const outreachStatus = ref('contacted')
const outreachNote = ref('')
const adjustmentOpen = ref(false)
const adjustmentReason = ref('老人临时换菜')
const specialOpen = ref(false)
const specialDiet = ref('low_salt')
const specialTexture = ref('soft')
const specialItems = ref<number[]>([])
const specialNote = ref('')
const quotaOpen = ref(false)
const quotaDiet = ref('diabetes')
const quotaNote = ref('每周一次中高升糖菜品，护理确认')
const familyReviewItem = ref<number | null>(null)
const videoPushOpen = ref(false)
const videoPushId = ref('')
const videoPushNote = ref('')

const residents = computed(() => props.state.residents)
const resident = computed(() => props.state.resident)
const capability = computed(() => resident.value.capability)
function capabilityLabel(value: unknown) {
  return capabilityNames[String(value)] || String(value || '')
}
const menuDishes = computed<MenuDish[]>(() => props.state.menu.dishes || [])
const dishMap = computed(() => new Map(menuDishes.value.map(dish => [dish.id, dish])))
const menuIds = computed(() => menuDishes.value.map(dish => dish.id))
const phase = computed(() => props.state.phase)
const canOrder = computed(() => phase.value.phase === 'open' && !resident.value.tube_feeding
  && !props.state.specials.some(item => item.resident === resident.value.id && item.meal === props.state.meal
    && item.date === props.state.date && !['delivered', 'cancelled'].includes(item.status)))
const existingOrder = computed(() => props.state.order)
const selectedDishes = computed(() => selected.value.map(id => dishMap.value.get(id)).filter((dish): dish is MenuDish => Boolean(dish)))
const totals = computed(() => nutrition(selectedDishes.value))
const selectedQuota = computed(() => selectedDishes.value.filter(dish => dish.my?.status === 'quota'))
const pendingOrders = computed(() => props.state.alerts?.pending_orders || [])
const alerts = computed(() => props.state.alerts)
const pendingRequests = computed(() => props.state.requests.filter(item => item.status === 'pending'))
const pendingAdjustments = computed(() => props.state.adjustments.filter(item => item.status === 'pending'))
const specials = computed(() => props.state.specials)
const currentSpecial = computed(() => specials.value.find(item => item.resident === resident.value.id
  && item.date === props.state.date && item.meal === props.state.meal && !['delivered', 'cancelled'].includes(item.status)))
const familyInputs = computed(() => props.state.family_inputs)
const pendingFamily = computed(() => familyInputs.value.filter(item => item.status === 'pending'))
const myths = computed(() => props.state.myths)
const videoOptions = computed(() => props.state.videos)
const dateChoices = computed(() => {
  const base = new Date(props.state.today + 'T12:00:00')
  return [0, 1, 2].map(offset => {
    const date = new Date(base)
    date.setDate(date.getDate() + offset)
    const value = date.toLocaleDateString('en-CA', { timeZone: 'Asia/Shanghai' })
    return { value, label: offset === 0 ? '今天' : offset === 1 ? '明天' : '后天' }
  })
})
const dietOptions = computed(() => props.state.assessments.diets || [])
const textureOptions = computed(() => props.state.assessments.textures || [])
const auditCounts = computed(() => {
  const counts = { allowed: 0, modified: 0, quota: 0, excluded: 0 }
  for (const dish of menuDishes.value) {
    const status = dish.my?.status
    if (status && status in counts) counts[status as keyof typeof counts] += 1
  }
  return counts
})
const quotaOptions = computed(() => Object.entries(props.state.settings?.quota || {})
  .filter(([, value]) => Number(value) > 0))

watch(() => props.state.order, order => syncOrder(order), { immediate: true })
watch(() => props.state.date, () => { selected.value = [] })
watch(() => props.state.resident.id, () => { selected.value = [] })
watch(() => props.state.specials, () => {
  if (currentSpecial.value?.diet && currentSpecial.value.diet !== 'enteral') {
    specialDiet.value = currentSpecial.value.diet
    specialTexture.value = currentSpecial.value.texture
  }
}, { immediate: true })

function syncOrder(order: Order | null) {
  if (order && ['pending', 'confirmed'].includes(order.status)) {
    selected.value = order.items.map(item => item.dish).filter(id => menuIds.value.includes(id))
  }
}
function changeDate(value: string) {
  if (value !== props.state.date) props.select({ date: value })
}
function changeMeal(value: string) {
  if (value !== props.state.meal) props.select({ meal: value as Context['meal'] })
}
function selectResident(id: number, tab: typeof active.value = active.value) {
  props.select({ resident: id })
  if (tab !== active.value) active.value = tab
}
function addDish(dish: MenuDish) {
  if (!canOrder.value) return props.notify('本餐已截止或已有特殊餐医嘱，请使用调整或特殊餐通道')
  if (!['allowed', 'modified'].includes(dish.my?.status || '')) return props.notify('这道菜需要先处理安全或配额限制')
  if (!selected.value.includes(dish.id)) selected.value = [...selected.value, dish.id]
}
function addDishById(id: number) {
  const dish = dishMap.value.get(id)
  if (dish) addDish(dish)
}
function removeDish(id: number) {
  selected.value = selected.value.filter(item => item !== id)
}
function clearTray() { selected.value = [] }
function autoPick() {
  const chosen: number[] = []
  for (const category of ['主菜', '配菜', '主食', '汤羹']) {
    const dish = props.state.ranked.find(item => item.category === category && !chosen.includes(item.id))
    if (dish) chosen.push(dish.id)
  }
  selected.value = chosen
}
function openConfirm() {
  if (!selected.value.length) return props.notify('请先选择菜品')
  if (phase.value.phase !== 'open') return startAdjustment()
  confirmOpen.value = true
}
async function submitOrder() {
  const textures = Object.fromEntries(selectedDishes.value.map(dish => [dish.id, dish.my?.texture]).filter((entry): entry is [number, string] => Boolean(entry[1])))
  const result = await props.write('/order', {
    date: props.state.date, meal: props.state.meal, items: selected.value, textures,
    note: orderNote.value, quota_confirm: quotaConfirm.value, intent_note: intentNote.value,
  }, capability.value === 'proxy' ? '已代选并记录意愿来源' : '餐单已提交')
  if (result) {
    confirmOpen.value = false
    orderNote.value = ''
    intentNote.value = ''
    quotaConfirm.value = false
  }
}
function startAdjustment() {
  if (!existingOrder.value) return props.notify('本餐还没有可调整的餐单')
  if (existingOrder.value.status !== 'confirmed') return props.notify('订单已开始制作，无法调整')
  if (!selected.value.length) return props.notify('请先选择替换后的菜品')
  adjustmentOpen.value = true
}
async function submitAdjustment() {
  if (!existingOrder.value) return
  const textures = Object.fromEntries(selectedDishes.value.map(dish => [dish.id, dish.my?.texture]).filter((entry): entry is [number, string] => Boolean(entry[1])))
  const result = await props.write('/adjustment', {
    order_id: existingOrder.value.id, items: selected.value, textures,
    reason: adjustmentReason.value,
  }, '调整请求已发给配餐端')
  if (result) adjustmentOpen.value = false
}
async function confirmPending(order: Order) {
  await props.write(`/orders/${order.id}/confirm`, {}, '已确认陪同选餐')
}
function openOutreach(row: AlertRow) {
  outreachRow.value = row
  outreachStatus.value = row.severity === 'overdue' ? 'contacted' : 'forgot'
  outreachNote.value = ''
}
async function submitOutreach() {
  if (!outreachRow.value) return
  const result = await props.write('/outreach', {
    date: props.state.date, meal: props.state.meal,
    status: outreachStatus.value, note: outreachNote.value,
  }, '催办记录已保存')
  if (result) outreachRow.value = null
}
async function saveAssessment(payload: Record<string, unknown>) {
  const result = await props.write('/profile', payload, '八维评估已保存')
  if (result) {
    assessmentOpen.value = false
    const cancelled = Array.isArray(result.cancelled) ? result.cancelled.length : 0
    if (cancelled) props.notify(`档案已更新，同时取消了 ${cancelled} 笔安全冲突餐单`)
  }
}
async function reviewFamily(id: number, status: 'accepted' | 'rejected') {
  const result = await props.write(`/family-input/${id}/review`, { status }, status === 'accepted' ? '已并入档案' : '已退回')
  if (result) familyReviewItem.value = null
}
function toggleSpecialItem(id: number) {
  specialItems.value = specialItems.value.includes(id)
    ? specialItems.value.filter(item => item !== id)
    : [...specialItems.value, id]
}
async function submitSpecial() {
  const items = specialDiet.value === 'enteral'
    ? []
    : specialItems.value.map(dish => ({ dish, texture: specialTexture.value }))
  if (specialDiet.value !== 'enteral' && !items.length) return props.notify('请为特殊餐选择菜品')
  const result = await props.write('/special', {
    date: props.state.date, meal: props.state.meal, diet: specialDiet.value,
    texture: specialDiet.value === 'enteral' ? 'liquid' : specialTexture.value,
    items, note: specialNote.value,
  }, '特殊餐医嘱已下达')
  if (result) specialOpen.value = false
}
function openSpecial() {
  specialOpen.value = true
  specialItems.value = []
  specialTexture.value = resident.value.texture || 'soft'
  specialDiet.value = resident.value.diet_orders?.[0] || 'low_salt'
  specialNote.value = ''
}
async function grantQuota() {
  const result = await props.write('/quota', {
    diet: quotaDiet.value, note: quotaNote.value, date: props.state.date,
  }, '弹性配额已授予')
  if (result) quotaOpen.value = false
}
async function pushVideo() {
  if (!videoPushId.value) return props.notify('请选择视频')
  const result = await props.write('/video/push', {
    video: videoPushId.value, trigger: 'care_push', note: videoPushNote.value,
  }, '已推送到长者端')
  if (result) videoPushOpen.value = false
}
function openVideo(id: string) { emit('open-video', id) }
function statusText(dish: MenuDish): string {
  if (dish.my?.status === 'allowed') return '可食'
  if (dish.my?.status === 'modified') return dish.my.modification ? `需${dish.my.texture_label}` : '需调整'
  if (dish.my?.status === 'quota') return '需配额'
  return '排除'
}
function dishReason(dish: MenuDish): string {
  return dish.my?.hard_reasons?.[0]?.detail || dish.my?.soft_reasons?.[0]?.detail || ''
}
function statusTone(status: string): string {
  if (status === 'allowed') return 'green'
  if (status === 'modified') return 'amber'
  if (status === 'quota') return 'purple'
  return 'coral'
}
function alertTone(severity: string): string {
  return severity === 'overdue' ? 'coral' : severity === 'urgent' ? 'amber' : 'muted'
}
function mealLabel(meal: string): string {
  return mealNames[meal as keyof typeof mealNames] || meal
}
function outreachLabel(row: AlertRow): string {
  if (!row.outreach) return '尚未联系'
  return `${row.outreach.status} · ${row.outreach.note}`
}
function openFamilyReview(id: number) { familyReviewItem.value = id }
</script>

<template>
  <div class="care-view">
    <header class="workhead">
      <div>
        <span class="section-kicker">护理端 · 核心操作中枢</span>
        <h1><HeartHandshake :size="27" />护理工作台</h1>
        <p>{{ resident.nickname }} · {{ resident.room }} · {{ capabilityNames[resident.capability] }} · {{ resident.texture_label }}</p>
      </div>
      <div class="workhead-actions">
        <div class="segmented">
          <button v-for="day in dateChoices" :key="day.value" :aria-pressed="state.date === day.value"
            :disabled="busy" @click="changeDate(day.value)">{{ day.label }}</button>
          <button v-for="meal in state.meals" :key="meal.key" :aria-pressed="state.meal === meal.key"
            :disabled="busy" @click="changeMeal(meal.key)">{{ meal.label }}</button>
        </div>
        <span class="chip" :class="phase.phase === 'open' ? 'green' : 'amber'">
          <Clock3 :size="13" />{{ phase.phase === 'open' ? `距截止 ${timeLeft(phase.minutes_left)}` : '已截止' }}
        </span>
        <button class="btn tiny ghost" :disabled="busy" @click="props.select({})"><RefreshCw :size="15" />刷新</button>
      </div>
    </header>

    <div class="care-shell">
      <nav class="care-nav" aria-label="护理工作台栏目">
        <button :aria-current="active === 'overview' ? 'page' : undefined" @click="active = 'overview'">
          <ClipboardList :size="17" />协同总览
          <small v-if="alerts?.total">{{ alerts.total }}</small>
        </button>
        <button :aria-current="active === 'residents' ? 'page' : undefined" @click="active = 'residents'">
          <UsersRound :size="17" />档案与评估
          <small v-if="pendingFamily.length">{{ pendingFamily.length }}</small>
        </button>
        <button :aria-current="active === 'order' ? 'page' : undefined" @click="active = 'order'">
          <Utensils :size="17" />陪同 / 代选
        </button>
        <button :aria-current="active === 'coord' ? 'page' : undefined" @click="active = 'coord'">
          <HeartHandshake :size="17" />协同通道
          <small v-if="pendingRequests.length + pendingAdjustments.length">{{ pendingRequests.length + pendingAdjustments.length }}</small>
        </button>
        <button :aria-current="active === 'education' ? 'page' : undefined" @click="active = 'education'">
          <BookOpen :size="17" />健康教育
          <small v-if="state.content.assignments.filter(item => item.status === 'assigned').length">
            {{ state.content.assignments.filter(item => item.status === 'assigned').length }}
          </small>
        </button>
        <button :aria-current="active === 'messages' ? 'page' : undefined" @click="active = 'messages'">
          <MessageSquareHeart :size="17" />关怀留言
          <small v-if="state.care_messages_unread">{{ state.care_messages_unread }}</small>
        </button>
      </nav>

      <div class="care-content">
        <template v-if="active === 'overview'">
          <div class="kpi-grid">
            <div class="kpi tone-amber"><span>未选餐</span><b>{{ alerts?.total ?? 0 }}</b><small>其中已截止 {{ alerts?.overdue ?? 0 }}</small></div>
            <div class="kpi tone-blue"><span>待确认陪同</span><b>{{ pendingOrders.length }}</b><small>老人表达后由护理确认</small></div>
            <div class="kpi tone-green"><span>待处理加菜</span><b>{{ pendingRequests.length }}</b><small>配餐端回复后同步</small></div>
            <div class="kpi tone-coral"><span>待处理调整</span><b>{{ pendingAdjustments.length }}</b><small>截止后换菜协同</small></div>
          </div>

          <section class="panel">
            <div class="panel-head">
              <div><span class="section-kicker">截止前 2 小时进入催办 · 按护理单元</span>
                <h2 class="panel-title">未选餐与异常看板</h2>
                <p class="panel-sub">连续两次未选餐会提示“忘记选 / 拒绝进食 / 身体不适”，护理可记录联系结果。</p>
              </div>
              <span class="chip amber">{{ shortDate(state.date) }} {{ mealLabel(state.meal) }}</span>
            </div>
            <div v-if="!alerts?.total" class="empty"><strong>本餐所有长者都已安排</strong><span>可以继续检查待确认陪同选餐。</span></div>
            <div v-for="unit in alerts?.units || []" :key="unit.unit" class="alert-unit">
              <div class="alert-unit-head"><b>{{ unit.unit }}</b><span class="chip muted">{{ unit.rows.length }} 人</span></div>
              <div v-for="row in unit.rows" :key="row.resident" class="alert-row">
                <div class="alert-person">
                  <span class="avatar small">{{ row.name[0] }}</span>
                  <div><b>{{ row.name }}</b><small>{{ row.room }} · {{ row.type === 'special_missing' ? '管饲待下医嘱' : '未选餐' }}
                    <span v-if="row.missed_streak"> · 连续 {{ row.missed_streak }} 次</span></small></div>
                </div>
                <div class="alert-meta">
                  <span class="chip" :class="alertTone(row.severity)">{{ row.severity === 'overdue' ? '已截止' : row.severity === 'urgent' ? '临近截止' : '待选餐' }}</span>
                  <span class="tiny-text">{{ row.outreach ? `已联系：${row.outreach.note}` : '尚未联系家属/长者' }}</span>
                </div>
                <div class="row">
                  <button class="btn tiny" @click="openOutreach(row)">记录联系</button>
                  <button class="btn tiny soft" @click="selectResident(row.resident, 'order')">去代选</button>
                  <button class="btn tiny ghost" @click="selectResident(row.resident, 'residents')">档案</button>
                </div>
              </div>
            </div>
          </section>

          <div class="grid-2">
            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">意愿证据</span><h3 class="panel-title">待确认的陪同选餐</h3></div><MessageSquareHeart :size="18" /></div>
              <div v-if="!pendingOrders.length" class="empty small">暂无待确认</div>
              <div v-for="order in pendingOrders" :key="order.id" class="pending-order">
                <div><b>{{ order.name }}</b> <span class="chip amber">待护理确认</span>
                  <p class="small muted">{{ order.dishes.map(d => d.name).join('、') }}</p>
                  <span class="tiny-text">表达来源：{{ order.intent?.expressed_by || '长者口头表达' }}</span>
                </div>
                <button class="btn tiny primary" :disabled="busy" @click="confirmPending(order)">确认</button>
              </div>
            </section>
            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">安全与营养</span><h3 class="panel-title">本餐菜单覆盖</h3></div><ShieldCheck :size="18" /></div>
              <div class="metric-line"><span>经口长者</span><b>{{ state.kpis?.coverage.oral ?? 0 }}</b></div>
              <div class="metric-line"><span>至少一道可选</span><b>{{ state.kpis?.coverage.covered ?? 0 }}</b></div>
              <div class="metric-line"><span>平均可选菜</span><b>{{ state.kpis?.coverage.average_choices ?? 0 }}</b></div>
              <div class="metric-line"><span>硬约束违反</span><b class="green">{{ state.kpis?.safety_violations ?? 0 }}</b></div>
              <div class="bar" style="margin-top:10px"><i :style="{ width: `${Math.min(100, ((state.kpis?.coverage.covered || 0) / Math.max(1, state.kpis?.coverage.oral || 1)) * 100)}%` }"></i></div>
            </section>
          </div>
        </template>

        <template v-else-if="active === 'residents'">
          <div class="resident-layout">
            <aside class="resident-list panel">
              <div class="panel-head"><div><span class="section-kicker">在住 {{ residents.length }} 人</span><h3 class="panel-title">长者名单</h3></div></div>
              <button v-for="person in residents" :key="person.id" class="resident-row"
                :class="{ active: person.id === resident.id }" @click="selectResident(person.id)">
                <span class="avatar small">{{ person.name[0] }}</span>
                <span class="resident-row-copy">
                  <b>{{ person.nickname }}</b>
                  <small>{{ person.room }} · {{ capabilityNames[person.capability] }}</small>
                </span>
                <span class="chip" :class="person.tube_feeding ? 'purple' : person.capability === 'proxy' ? 'amber' : 'muted'">
                  {{ person.tube_feeding ? '管饲' : person.texture_label }}
                </span>
              </button>
            </aside>

            <div class="resident-detail">
              <section class="panel">
                <div class="panel-head">
                  <div>
                    <span class="section-kicker">{{ resident.care_unit }} · {{ resident.room }}</span>
                    <h2 class="panel-title">{{ resident.name }} <span class="chip">{{ resident.age }}岁</span></h2>
                    <p class="panel-sub">{{ resident.notes }}</p>
                  </div>
                  <div class="row">
                    <button class="btn soft" @click="assessmentOpen = true"><Stethoscope :size="16" />编辑八维档案</button>
                    <button v-if="quotaOptions.length" class="btn ghost" @click="quotaOpen = true">授予弹性配额</button>
                  </div>
                </div>
                <div class="profile-tags">
                  <span class="chip green">{{ capabilityNames[resident.capability] }}</span>
                  <span class="chip amber">{{ resident.texture_label }}</span>
                  <span v-for="diet in resident.diet_labels" :key="diet" class="chip blue">{{ diet }}</span>
                  <span v-for="allergy in resident.allergies" :key="allergy" class="chip coral">过敏：{{ allergy }}</span>
                  <span v-for="taboo in resident.taboos" :key="taboo" class="chip purple">{{ taboo }}</span>
                </div>
                <div class="metric-grid">
                  <div><span>咀嚼</span><b>{{ resident.chewing ?? 0 }}/3</b></div>
                  <div><span>吞咽</span><b>{{ resident.swallowing ?? 0 }}/4</b></div>
                  <div><span>消化</span><b>{{ resident.digestion ?? 0 }}/2</b></div>
                  <div><span>虚弱</span><b>{{ resident.frailty ?? 0 }}/3</b></div>
                  <div><span>病情</span><b>{{ resident.severity ?? 0 }}/3</b></div>
                  <div><span>户外</span><b>{{ resident.outdoor_minutes ?? '—' }}分</b></div>
                </div>
                <p v-if="resident.meds?.length" class="hint">用药：{{ resident.meds.join('、') }}；排便：{{ resident.bowel || '—' }}；食欲：{{ resident.appetite || '—' }}。</p>
              </section>

              <section class="panel">
                <div class="panel-head"><div><span class="section-kicker">逐道审计</span><h3 class="panel-title">本餐为什么这道菜被排除</h3></div>
                  <span class="row"><span class="chip green">可食 {{ auditCounts.allowed }}</span><span class="chip amber">改良 {{ auditCounts.modified }}</span><span class="chip coral">排除 {{ auditCounts.excluded }}</span></span>
                </div>
                <div class="audit-list">
                  <div v-for="dish in menuDishes" :key="dish.id" class="audit-row">
                    <div class="audit-name"><b>{{ dish.name }}</b><span class="small muted">{{ dish.category }} · {{ dish.texture_label || '' }}</span></div>
                    <span class="chip" :class="statusTone(dish.my?.status || 'excluded')">{{ statusText(dish) }}</span>
                    <span class="audit-reason">{{ dishReason(dish) || '安全' }}</span>
                  </div>
                </div>
              </section>

              <section class="panel">
                <div class="panel-head"><div><span class="section-kicker">推荐与偏好</span><h3 class="panel-title">为 {{ resident.nickname }} 排序</h3></div>
                  <span class="chip">{{ state.model?.name }}</span>
                </div>
                <ol class="rank-list">
                  <li v-for="(dish, index) in state.ranked.slice(0, 6)" :key="dish.id">
                    <span class="rank-no">{{ index + 1 }}</span>
                    <div><b>{{ dish.name }}</b><p class="small muted">{{ dish.reason }}</p></div>
                    <span class="chip green">{{ dish.score }}</span>
                  </li>
                </ol>
                <p v-if="state.model?.cold" class="hint">该长者偏好证据不足，协同过滤未启用；先按档案与院内人气。</p>
              </section>

              <section class="panel">
                <div class="panel-head"><div><span class="section-kicker">家属协同</span><h3 class="panel-title">家属提交的信息</h3></div><MessageSquareHeart :size="18" /></div>
                <div v-if="!familyInputs.length" class="empty small">暂无家属提交</div>
                <div v-for="item in familyInputs" :key="item.id" class="family-review">
                  <div><b>{{ item.author }}（{{ item.relation }}）</b><span class="chip" :class="item.status === 'accepted' ? 'green' : item.status === 'rejected' ? 'muted' : 'amber'">{{ item.status === 'accepted' ? '已并入' : item.status === 'rejected' ? '已退回' : '待审核' }}</span></div>
                  <p>{{ item.text }}</p>
                  <div class="row">
                    <span class="tiny-text">{{ item.tags.join('、') }}</span>
                    <template v-if="item.status === 'pending'">
                      <button class="btn tiny soft" :disabled="busy" @click="reviewFamily(item.id, 'accepted')">{{item.restriction?'核实并加入饮食限制':'接受并并入偏好'}}</button>
                      <button class="btn tiny ghost" :disabled="busy" @click="reviewFamily(item.id, 'rejected')">退回</button>
                    </template>
                  </div>
                </div>
              </section>
            </div>
          </div>
        </template>

        <template v-else-if="active === 'order'">
          <div class="order-head panel">
            <div>
              <span class="section-kicker">{{ state.date }} {{ mealLabel(state.meal) }} · {{ phase.phase === 'open' ? '可修改' : '已截止，走调整通道' }}</span>
              <h2 class="panel-title">{{ resident.nickname }} · {{ capabilityNames[resident.capability] }}</h2>
              <p class="panel-sub">安全候选 {{ auditCounts.allowed + auditCounts.modified }} 道；排除 {{ auditCounts.excluded }} 道。护理代选会记录意愿来源。</p>
            </div>
            <div class="row">
              <span v-if="currentSpecial" class="chip purple">特殊餐：{{ currentSpecial.diet_label }} · {{ currentSpecial.texture_label }}</span>
              <button class="btn soft" :disabled="busy" @click="openSpecial"><Plus :size="16" />下特殊餐医嘱</button>
              <button v-if="existingOrder && phase.phase !== 'open'" class="btn amber" :disabled="busy" @click="startAdjustment">
                <History :size="15" />发起配餐调整
              </button>
            </div>
          </div>
          <div class="care-order-layout">
            <div class="care-dish-grid">
              <DishCard v-for="dish in menuDishes" :key="dish.id" :dish="dish" mode="personal"
                :selected="selected.includes(dish.id)" :favorite="false" :busy="busy"
                :readonly="!canOrder" @add="addDishById" @remove="removeDish" @detail="() => {}"
                @want="dish => props.notify('请先与长者确认意愿，再在下方选择安全替代')"
                @quota="dish => props.notify('该菜需要弹性配额，请先在档案页授予配额')" />
            </div>
            <TrayPanel :state="state" :ids="selected" :role="state.role" :capability="capability"
              :busy="busy" :confirm-label="phase.phase === 'open' ? (capability === 'proxy' ? '护理代选确认' : '陪同确认') : '发起调整'"
              @remove="removeDish" @clear="clearTray" @auto="autoPick" @confirm="openConfirm" />
          </div>
        </template>

        <template v-else-if="active === 'coord'">
          <div class="coord-grid">
            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">加菜请求</span><h3 class="panel-title">配餐端处理状态</h3></div><MessageSquareHeart :size="18" /></div>
              <div v-if="!state.requests.length" class="empty small">暂无加菜请求</div>
              <div v-for="item in state.requests" :key="item.id" class="coord-row">
                <div><b>{{ item.name }}</b><span class="chip" :class="item.status === 'pending' ? 'amber' : item.status === 'rejected' ? 'muted' : 'green'">{{ requestStatusNames[item.status] }}</span>
                  <p class="small muted">想吃：{{ item.desired }} · {{ item.category }}</p><p v-if="item.reply" class="small">配餐回复：{{ item.reply }}</p></div>
                <span class="tiny-text">{{ item.created_at?.slice(5, 16) }}</span>
              </div>
            </section>

            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">截止后协同</span><h3 class="panel-title">餐单调整请求</h3></div><History :size="18" /></div>
              <div v-if="!state.adjustments.length" class="empty small">暂无调整</div>
              <div v-for="item in state.adjustments" :key="item.id" class="coord-row">
                <div><b>{{ item.name }} · {{ item.status === 'pending' ? '待配餐决定' : item.status === 'accepted' ? '已接受' : '已拒绝' }}</b>
                  <p class="small muted">{{ item.reason }}</p>
                  <p class="small">{{ item.impact?.stock }} · {{ item.impact?.schedule }}</p>
                  <p v-if="item.reply" class="small">配餐回复：{{ item.reply }}</p>
                </div>
                <span class="chip" :class="item.status === 'pending' ? 'amber' : item.status === 'accepted' ? 'green' : 'muted'">{{ item.status }}</span>
              </div>
            </section>

            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">特殊餐</span><h3 class="panel-title">医嘱与双标签</h3></div><ShieldCheck :size="18" /></div>
              <div v-if="!specials.length" class="empty small">暂无特殊餐</div>
              <div v-for="item in specials.slice(0, 8)" :key="item.id" class="coord-row">
                <div><b>{{ item.name }} · {{ item.diet_label }}</b>
                  <p class="small muted">{{ item.texture_label }} · {{ item.label }} · {{ item.status_label }}</p>
                  <p class="tiny-text">{{ item.checked ? `已核对 ${item.checked_at?.slice(5, 16)}` : '待核对' }}</p>
                </div>
                <span class="chip" :class="item.checked ? 'green' : 'amber'">{{ item.checked ? '已核对' : '待核对' }}</span>
              </div>
            </section>

            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">认知误区 / 照护教育</span><h3 class="panel-title">一键推送小课堂</h3></div><Sparkles :size="18" /></div>
              <div class="myth-list">
                <button v-for="myth in myths" :key="myth.id" class="myth-row" @click="videoPushId = myth.video; videoPushOpen = true">
                  <span><b>{{ myth.label }}</b><small>{{ myth.note }}</small></span><ArrowRight :size="15" />
                </button>
              </div>
              <button class="btn soft wide" style="margin-top:10px" @click="videoPushOpen = true"><Plus :size="15" />选择其他视频</button>
            </section>
          </div>
        </template>
        <CareEducationPane v-else-if="active === 'education'" :state="state" :ctx="ctx"
          :busy="busy" :write="write" :notify="notify" />
        <CareCirclePanel v-else :state="state" :ctx="ctx" :notify="notify" />
      </div>
    </div>

    <Sheet v-if="confirmOpen" title="确认陪同 / 代选" :subtitle="`${resident.nickname} · ${state.date} ${mealLabel(state.meal)} · ${capabilityLabel(capability)}`"
      @close="confirmOpen = false">
      <div class="stack">
        <div v-for="dish in selectedDishes" :key="dish.id" class="confirm-line">
          <span>{{ dish.name }}</span><span class="chip muted">{{ dish.my?.texture_label }}</span>
        </div>
        <div class="confirm-nutrition"><span><b>{{ totals.kcal }}</b> kcal</span><span><b>{{ totals.protein }}</b>g 蛋白</span><span><b>{{ totals.sodium }}</b>mg 钠</span></div>
        <label class="field"><span class="label">意愿来源 / 陪同说明</span>
          <textarea v-model="intentNote" class="textarea" maxlength="120" placeholder="例如：老人说想吃鱼；护理陪同确认"></textarea>
        </label>
        <label class="field"><span class="label">配餐备注</span>
          <textarea v-model="orderNote" class="textarea" maxlength="120" placeholder="例如：少盐、鱼去刺、汤分装"></textarea>
        </label>
        <label v-if="selectedQuota.length" class="quota-check">
          <input v-model="quotaConfirm" type="checkbox" />
          <span>使用弹性配额（{{ selectedQuota.map(d => d.name).join('、') }}），已向长者说明并记录</span>
        </label>
      </div>
      <template #footer>
        <button class="btn ghost" @click="confirmOpen = false">取消</button>
        <button class="btn primary" :disabled="busy || (selectedQuota.length > 0 && !quotaConfirm)" @click="submitOrder">
          <Check :size="16" />确认下单
        </button>
      </template>
    </Sheet>

    <Sheet v-if="adjustmentOpen" title="发起配餐调整" subtitle="已截止餐次只能走护理—配餐协同通道；配餐端会即时反馈能否调整。"
      @close="adjustmentOpen = false">
      <div class="stack">
        <p class="small muted">当前餐单：{{ existingOrder?.dishes.map(d => d.name).join('、') }}</p>
        <p class="small">替换为：{{ selectedDishes.map(d => d.name).join('、') }}</p>
        <label class="field"><span class="label">调整原因</span>
          <textarea v-model="adjustmentReason" class="textarea" maxlength="160"></textarea>
        </label>
        <p class="hint">系统会同时计算份数、库存与排程影响，并保留记录。</p>
      </div>
      <template #footer>
        <button class="btn ghost" @click="adjustmentOpen = false">取消</button>
        <button class="btn primary" :disabled="busy" @click="submitAdjustment">提交调整请求</button>
      </template>
    </Sheet>

    <Sheet v-if="assessmentOpen" title="编辑八维膳食档案" :subtitle="`${resident.name} · ${resident.room} · 修改会触发未备餐餐单安全复核`"
      wide @close="assessmentOpen = false">
      <AssessmentForm :resident="resident" :options="state.assessments" :allergens="state.allergens"
        :tags="state.tags" :busy="busy" @save="saveAssessment" />
    </Sheet>

    <Sheet v-if="outreachRow" title="记录未选餐联系" :subtitle="`${outreachRow.name} · ${outreachRow.room} · 连续未选 ${outreachRow.missed_streak} 次`"
      @close="outreachRow = null">
      <div class="stack">
        <div class="field"><span class="label">联系结果</span>
          <div class="row">
            <button v-for="option in [{ value: 'contacted', label: '已联系' }, { value: 'forgot', label: '忘记选' }, { value: 'refused', label: '拒绝进食' }, { value: 'ill', label: '身体不适' }, { value: 'skip', label: '本餐跳过' }]"
              :key="option.value" class="chip" :class="{ 'chip solid': outreachStatus === option.value }"
              @click="outreachStatus = option.value">{{ option.label }}</button>
          </div>
        </div>
        <label class="field"><span class="label">备注</span>
          <textarea v-model="outreachNote" class="textarea" maxlength="200" placeholder="例如：老人说没胃口，已通知家属晚些送粥"></textarea>
        </label>
      </div>
      <template #footer><button class="btn ghost" @click="outreachRow = null">取消</button><button class="btn primary" :disabled="busy" @click="submitOutreach">保存记录</button></template>
    </Sheet>

    <Sheet v-if="specialOpen" title="下特殊餐医嘱" :subtitle="`${resident.nickname} · ${state.date} ${mealLabel(state.meal)} · 不经协同过滤，配餐端按医嘱制作并双标签核对`"
      wide @close="specialOpen = false">
      <div class="stack">
        <div class="form-grid">
          <label class="field"><span class="label">特殊餐类型</span>
            <select v-model="specialDiet" class="select">
              <option v-for="diet in dietOptions" :key="diet.value" :value="diet.value">{{ diet.label }}</option>
            </select>
          </label>
          <label class="field"><span class="label">质地</span>
            <select v-model="specialTexture" class="select" :disabled="specialDiet === 'enteral'">
              <option v-for="texture in textureOptions.filter(t => t.value !== 'regular' || specialDiet !== 'enteral')" :key="texture.value" :value="texture.value">
                {{ texture.label }}（IDDSI {{ texture.iddsi }}）
              </option>
            </select>
          </label>
        </div>
        <template v-if="specialDiet !== 'enteral'">
          <span class="label">选择菜品（{{ specialItems.length }}）</span>
          <div class="special-picks">
            <button v-for="dish in menuDishes" :key="dish.id" class="special-pick"
              :class="{ active: specialItems.includes(dish.id) }" @click="toggleSpecialItem(dish.id)">
              <span>{{ dish.name }}</span><small>{{ dish.category }}</small><Check v-if="specialItems.includes(dish.id)" :size="15" />
            </button>
          </div>
        </template>
        <p v-else class="notice muted">管饲不需要经口菜品；标签将打印“姓名 + 肠内营养”并由配餐端核对。</p>
        <label class="field"><span class="label">医嘱备注</span><textarea v-model="specialNote" class="textarea" maxlength="160" placeholder="例如：低盐软食，鱼去刺，汤菜单独盛放"></textarea></label>
      </div>
      <template #footer><button class="btn ghost" @click="specialOpen = false">取消</button><button class="btn primary" :disabled="busy" @click="submitSpecial">下达医嘱</button></template>
    </Sheet>

    <Sheet v-if="quotaOpen" title="授予弹性配额" :subtitle="`${resident.nickname} · ${state.date} 所在周 · 营养师预设上限内，由护理确认并记录`"
      @close="quotaOpen = false">
      <div class="stack">
        <label class="field"><span class="label">饮食类型</span>
          <select v-model="quotaDiet" class="select"><option v-for="[diet, limit] in quotaOptions" :key="diet" :value="diet">{{ diet }}（本周上限 {{ limit }} 次）</option></select>
        </label>
        <label class="field"><span class="label">说明</span><input v-model="quotaNote" class="input" maxlength="120" /></label>
        <p class="hint">配额只用于治疗饮食的中高限制菜品，不能绕过过敏、吞咽或宗教禁忌。</p>
      </div>
      <template #footer><button class="btn ghost" @click="quotaOpen = false">取消</button><button class="btn primary" :disabled="busy" @click="grantQuota">确认授予</button></template>
    </Sheet>

    <Sheet v-if="videoPushOpen" title="推送饮食小课堂" :subtitle="`${resident.nickname} · 90 秒内 · 大字幕 · 事件驱动解释层`"
      @close="videoPushOpen = false">
      <div class="stack">
        <label class="field"><span class="label">选择视频</span>
          <select v-model="videoPushId" class="select">
            <option value="">请选择</option>
            <option v-for="video in videoOptions" :key="video.id" :value="video.id">{{ video.title }}（{{ video.duration }}秒）</option>
          </select>
        </label>
        <label class="field"><span class="label">推送原因</span><input v-model="videoPushNote" class="input" maxlength="120" placeholder="例如：老人认为只吃粥养胃" /></label>
        <p class="hint">视频播完会自动回到选餐界面，观看记录会写回档案。</p>
      </div>
      <template #footer><button class="btn ghost" @click="videoPushOpen = false">取消</button><button class="btn primary" :disabled="busy" @click="pushVideo">推送到长者端</button></template>
    </Sheet>
  </div>
</template>

<style scoped>
.care-view { display: flex; flex-direction: column; gap: 16px; }
.workhead { display: flex; justify-content: space-between; gap: 16px; align-items: flex-end; flex-wrap: wrap; }
.workhead h1 { display: flex; align-items: center; gap: 9px; font-family: var(--font-display); font-size: 30px; margin-top: 2px; }
.workhead p { color: var(--muted); font-size: 13px; margin-top: 3px; }
.workhead-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.care-shell { display: grid; grid-template-columns: 190px minmax(0, 1fr); gap: 16px; align-items: start; }
.care-nav { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 7px; display: flex; flex-direction: column; gap: 3px; position: sticky; top: 92px; }
.care-nav button { border: 0; background: none; border-radius: 10px; padding: 10px 11px; display: flex; align-items: center; gap: 8px; text-align: left; color: var(--muted); font-size: 13px; font-weight: 650; }
.care-nav button:hover { background: var(--surface-2); color: var(--ink); }
.care-nav button[aria-current="page"] { background: var(--green-soft); color: var(--green-deep); }
.care-nav small { margin-left: auto; background: var(--coral-soft); color: #8c352c; border-radius: 99px; padding: 1px 6px; font-size: 10.5px; }
.care-content { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
.alert-unit { border: 1px solid var(--line); border-radius: 12px; overflow: hidden; margin-top: 9px; }
.alert-unit-head { display: flex; justify-content: space-between; align-items: center; padding: 8px 11px; background: var(--surface-2); }
.alert-row { display: grid; grid-template-columns: minmax(160px, 1fr) minmax(180px, 1.2fr) auto; gap: 12px; align-items: center; padding: 10px 11px; border-top: 1px solid var(--line); }
.alert-person { display: flex; align-items: center; gap: 8px; }
.alert-person b { font-size: 13.5px; }
.alert-person small { display: block; color: var(--muted); font-size: 11px; }
.alert-meta { display: flex; flex-direction: column; gap: 3px; }
.pending-order { display: flex; justify-content: space-between; gap: 12px; align-items: center; padding: 10px 0; border-top: 1px dashed var(--line); }
.pending-order:first-of-type { border-top: 0; }
.pending-order p { margin: 3px 0; }
.resident-layout { display: grid; grid-template-columns: 250px minmax(0, 1fr); gap: 14px; align-items: start; }
.resident-list { padding: 9px; position: sticky; top: 92px; max-height: calc(100vh - 120px); overflow: auto; }
.resident-row { width: 100%; border: 0; background: none; display: flex; align-items: center; gap: 8px; text-align: left; padding: 8px; border-radius: 10px; }
.resident-row:hover { background: var(--surface-2); }
.resident-row.active { background: var(--green-soft); }
.resident-row-copy { display: flex; flex-direction: column; min-width: 0; flex: 1; }
.resident-row-copy b { font-size: 13px; }
.resident-row-copy small { color: var(--muted); font-size: 10.5px; }
.resident-row .chip { font-size: 10px; padding: 2px 6px; }
.resident-detail { display: flex; flex-direction: column; gap: 13px; min-width: 0; }
.profile-tags { display: flex; flex-wrap: wrap; gap: 5px; margin: 8px 0; }
.metric-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 7px; margin-top: 9px; }
.metric-grid div { background: var(--surface-2); border-radius: 9px; padding: 7px 8px; }
.metric-grid span { display: block; color: var(--muted); font-size: 10.5px; }
.metric-grid b { font-size: 15px; }
.audit-list { display: flex; flex-direction: column; }
.audit-row { display: grid; grid-template-columns: minmax(150px, 1.1fr) 80px minmax(180px, 1.8fr); gap: 10px; align-items: center; padding: 7px 0; border-bottom: 1px dashed var(--line); font-size: 12.5px; }
.audit-row:last-child { border-bottom: 0; }
.audit-reason { color: var(--muted); font-size: 11.5px; }
.audit-name { display: flex; flex-direction: column; gap: 1px; }
.rank-list li { display: flex; align-items: center; gap: 9px; padding: 8px 0; border-bottom: 1px dashed var(--line); }
.rank-list li:last-child { border-bottom: 0; }
.rank-no { width: 24px; height: 24px; display: grid; place-items: center; border-radius: 50%; background: var(--surface-2); font-size: 11px; color: var(--muted); }
.rank-list li > div { flex: 1; }
.family-review { border-top: 1px dashed var(--line); padding: 9px 0; }
.family-review:first-of-type { border-top: 0; }
.family-review > div { display: flex; justify-content: space-between; gap: 8px; align-items: center; }
.family-review p { color: var(--muted); font-size: 12.5px; margin: 4px 0; }
.order-head { display: flex; justify-content: space-between; gap: 14px; align-items: center; flex-wrap: wrap; }
.care-order-layout { display: grid; grid-template-columns: minmax(0, 1fr) 310px; gap: 14px; align-items: start; }
.care-dish-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 10px; }
.coord-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 13px; }
.coord-row { display: flex; justify-content: space-between; gap: 10px; padding: 8px 0; border-top: 1px dashed var(--line); font-size: 12.5px; }
.coord-row:first-of-type { border-top: 0; }
.coord-row p { margin: 3px 0; }
.myth-list { display: flex; flex-direction: column; gap: 3px; }
.myth-row { border: 0; border-radius: 9px; background: var(--surface-2); padding: 8px 9px; display: flex; align-items: center; justify-content: space-between; gap: 8px; text-align: left; }
.myth-row:hover { background: var(--green-soft); }
.myth-row b { font-size: 12.5px; display: block; }
.myth-row small { color: var(--muted); font-size: 10.5px; }
.confirm-line { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 7px 9px; background: var(--surface-2); border-radius: 8px; font-size: 13px; }
.confirm-nutrition { display: flex; gap: 14px; background: var(--green-soft); color: var(--green-deep); padding: 9px 11px; border-radius: 9px; font-size: 12px; }
.quota-check { display: flex; gap: 8px; align-items: flex-start; background: var(--amber-soft); color: #6b4a16; padding: 10px; border-radius: 9px; font-size: 12.5px; }
.quota-check input { margin-top: 3px; accent-color: var(--amber); }
.special-picks { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 5px; }
.special-pick { border: 1px solid var(--line); background: var(--surface); border-radius: 9px; padding: 7px 9px; display: flex; align-items: center; gap: 7px; text-align: left; }
.special-pick span { flex: 1; font-size: 12px; }
.special-pick small { color: var(--muted); font-size: 10px; }
.special-pick.active { border-color: var(--green); background: var(--green-soft); }
@media (max-width: 1100px) {
  .care-shell { grid-template-columns: 1fr; }
  .care-nav { position: static; flex-direction: row; overflow-x: auto; }
  .care-nav button { white-space: nowrap; }
  .care-nav small { margin-left: 2px; }
  .resident-layout { grid-template-columns: 1fr; }
  .resident-list { position: static; max-height: 260px; }
  .care-order-layout { grid-template-columns: 1fr; }
  .coord-grid { grid-template-columns: 1fr; }
}
@media (max-width: 760px) {
  .workhead h1 { font-size: 24px; }
  .alert-row { grid-template-columns: 1fr; gap: 6px; }
  .metric-grid { grid-template-columns: repeat(3, 1fr); }
  .audit-row { grid-template-columns: 1fr auto; }
  .audit-reason { grid-column: 1 / -1; }
}
</style>
