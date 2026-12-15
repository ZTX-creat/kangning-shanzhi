<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  AlertTriangle, ArrowRight, Barcode, Check, ChefHat, ClipboardCheck, ClipboardList,
  Clock3, FileDown, History, ListChecks, LoaderCircle, MessageSquareHeart, PackageCheck,
  Printer, RefreshCw, ScanLine, ShieldCheck, Sparkles, TrendingUp, Utensils,
} from 'lucide-vue-next'
import { errorMessage, postAction } from '../lib/api'
import DishCard from '../components/DishCard.vue'
import Sheet from '../components/Sheet.vue'
import SupplyDesk from '../components/SupplyDesk.vue'
import {
  dietNames, mealNames, requestStatusNames, shortDate, statusNames, timeLeft,
} from '../lib/format'
import type { Context, MenuDish, Order, RequestData, Special, State, WriteAction } from '../types'

const props = defineProps<{
  state: State
  ctx: Context
  busy: boolean
  write: WriteAction
  select: (patch: Partial<Context>) => Promise<void>
  notify: (text: string) => void
}>()
const emit = defineEmits<{ 'open-video': [id: string] }>()

const active = ref<'menu' | 'requests' | 'specials' | 'demand' | 'orders'>('menu')
const draftItems = ref<number[]>([])
const preview = ref<Record<string, any> | null>(null)
const previewItems = ref<number[]>([])
const publishAck = ref(false)
const overrideReason = ref('')
const replyRequest = ref<RequestData | null>(null)
const replyStatus = ref<'accepted' | 'substituted' | 'rejected'>('substituted')
const replyText = ref('')
const replyAlternative = ref<number | null>(null)
const replyDate = ref('')
const replyAdd = ref(false)
const checkTarget = ref<Special | null>(null)
const checkCode = ref('')
const orderFilter = ref<'active' | 'all'>('active')
const orderSearch = ref('')
const advancing = ref<number | null>(null)

const phase = computed(() => props.state.phase)
const menu = computed(() => props.state.menu)
const demands = computed(() => props.state.demand)
const specials = computed(() => props.state.specials)
const slotSpecials = computed(() => specials.value.filter(item => item.date === props.state.date && item.meal === props.state.meal
  && !['delivered', 'cancelled'].includes(item.status)))
const requests = computed(() => props.state.requests)
const pendingRequests = computed(() => requests.value.filter(item => item.status === 'pending'))
const orders = computed(() => props.state.orders)
const openNotes = computed(() => props.state.notes.filter(note => note.status === 'open'))
const kpis = computed(() => props.state.kpis)
const mealCatalog = computed(() => props.state.catalog.filter(dish => dish.meals?.includes(props.state.meal)))
const previewWarnings = computed(() => preview.value?.warnings || [])
const highWarnings = computed(() => previewWarnings.value.filter((warning: { level: string }) => warning.level === 'high'))
const previewCurrent = computed(() => preview.value && previewItems.value.length === draftItems.value.length
  && previewItems.value.every(id => draftItems.value.includes(id)))
const dateChoices = computed(() => {
  const base = new Date(props.state.today + 'T12:00:00')
  return [0, 1, 2].map(offset => {
    const date = new Date(base)
    date.setDate(date.getDate() + offset)
    const value = date.toLocaleDateString('en-CA', { timeZone: 'Asia/Shanghai' })
    return { value, label: offset === 0 ? '今天' : offset === 1 ? '明天' : '后天' }
  })
})
const visibleOrders = computed(() => {
  let list = [...orders.value]
  if (orderFilter.value === 'active') list = list.filter(order => ['pending', 'confirmed', 'cooking', 'ready'].includes(order.status))
  if (orderSearch.value.trim()) {
    const query = orderSearch.value.trim()
    list = list.filter(order => order.name.includes(query) || order.room.includes(query)
      || order.dishes.some(item => (item.name || '').includes(query)))
  }
  return list.slice(0, 60)
})
const orderStats = computed(() => ({
  confirmed: orders.value.filter(order => order.status === 'confirmed').length,
  cooking: orders.value.filter(order => order.status === 'cooking').length,
  ready: orders.value.filter(order => order.status === 'ready').length,
  delivered: orders.value.filter(order => order.status === 'delivered').length,
}))

watch(() => menu.value.items, items => {
  draftItems.value = [...(items || [])]
  preview.value = null
}, { immediate: true })
watch(() => props.state.date + props.state.meal, () => {
  preview.value = null
  replyRequest.value = null
  checkTarget.value = null
})

function changeDate(value: string) {
  if (value !== props.state.date) props.select({ date: value })
}
function changeMeal(value: string) {
  if (value !== props.state.meal) props.select({ meal: value as Context['meal'] })
}
function toggleDish(id: number) {
  draftItems.value = draftItems.value.includes(id)
    ? draftItems.value.filter(item => item !== id)
    : [...draftItems.value, id]
  preview.value = null
}
async function suggest() {
  try {
    const result = await postAction<Record<string, any>>('/menu/suggest', {
      role: props.state.role, resident: props.state.resident.id,
      date: props.state.date, meal: props.state.meal,
    })
    if (result?.items) {
      draftItems.value = result.items as number[]
      preview.value = null
      props.notify('已生成安全覆盖优先的配餐建议，可继续调整')
    }
  } catch (error) {
    props.notify(errorMessage(error))
  }
}
async function runPreview() {
  if (!draftItems.value.length) return props.notify('请至少选择一道菜')
  try {
    const result = await postAction<Record<string, any>>('/menu/preview', {
      role: props.state.role, resident: props.state.resident.id,
      date: props.state.date, meal: props.state.meal, items: draftItems.value,
    })
    preview.value = result
    previewItems.value = [...draftItems.value]
    publishAck.value = false
    overrideReason.value = ''
  } catch (error) {
    props.notify(errorMessage(error))
  }
}
async function publish() {
  if (!previewCurrent.value || !preview.value) return props.notify('请先预览当前菜单')
  if (highWarnings.value.length && !publishAck.value) return props.notify('存在高风险警告，请勾选确认并填写放行理由')
  const result = await props.write('/menu/publish', {
    date: props.state.date, meal: props.state.meal, items: draftItems.value,
    token: preview.value.token, acknowledge: publishAck.value, override_reason: overrideReason.value,
  }, '菜单已发布')
  if (result) {
    preview.value = null
    publishAck.value = false
    overrideReason.value = ''
  }
}
function openReply(request: RequestData) {
  replyRequest.value = request
  replyStatus.value = request.status === 'pending' ? 'substituted' : 'accepted'
  replyText.value = request.reply || ''
  replyAlternative.value = request.alternative_dish || null
  replyDate.value = request.date
  replyAdd.value = false
}
function setReplyStatus(value: string) {
  if (value === 'accepted' || value === 'substituted' || value === 'rejected') {
    replyStatus.value = value
  }
}
async function submitReply() {
  if (!replyRequest.value) return
  if (!replyText.value.trim()) return props.notify('请给老人一个有理由的回复')
  if (replyStatus.value === 'substituted' && !replyAlternative.value) return props.notify('请选择替代菜品')
  const result = await props.write(`/requests/${replyRequest.value.id}/reply`, {
    status: replyStatus.value, reply: replyText.value,
    alternative_dish: replyAlternative.value, alternative_date: replyDate.value,
    add_to_menu: replyAdd.value,
  }, '已回复并同步给长者/护理')
  if (result) replyRequest.value = null
}
async function advanceOrder(order: Order) {
  const flow: Record<string, string> = { confirmed: 'cooking', cooking: 'ready', ready: 'delivered' }
  const next = flow[order.status]
  if (!next) return
  advancing.value = order.id
  try {
    await props.write(`/orders/${order.id}/advance`, { status: next },
      next === 'cooking' ? '已开始制作' : next === 'ready' ? '已完成制作，等待配送' : '已确认送达')
  } finally {
    advancing.value = null
  }
}
async function advanceSpecial(special: Special) {
  const flow: Record<string, string> = { confirmed: 'cooking', cooking: 'ready', checked: 'delivered' }
  if (special.status === 'ready') return openCheck(special)
  const next = flow[special.status]
  if (!next) return
  await props.write(`/specials/${special.id}/advance`, { status: next }, '特殊餐状态已推进')
}
function openCheck(special: Special) {
  checkTarget.value = special
  checkCode.value = ''
}
async function submitCheck() {
  if (!checkTarget.value) return
  const result = await props.write(`/specials/${checkTarget.value.id}/check`, {
    code: checkCode.value.trim(),
  }, '双标签核对通过')
  if (result) checkTarget.value = null
}
function printLabels() {
  window.print()
}
function typeTone(type: string): string {
  if (type.includes('糖尿病')) return 'blue'
  if (type.includes('低嘌呤')) return 'purple'
  if (type.includes('低盐')) return 'amber'
  if (type.includes('肠内')) return 'coral'
  return 'green'
}
function orderActions(order: Order): string {
  return { confirmed: '开始制作', cooking: '完成制作', ready: '确认送达' }[order.status] || ''
}
function specialAction(special: Special): string {
  return { confirmed: '开始制作', cooking: '完成制作', ready: '扫码核对', checked: '确认送达' }[special.status] || ''
}
function barcode(value: string): string {
  return value.split('').map(char => `<i style="width:${1 + (char.charCodeAt(0) % 4)}px"></i>`).join('')
}
</script>

<template>
  <div class="kitchen-view">
    <header class="workhead">
      <div>
        <span class="section-kicker">配餐端 · 供应链与安全闭环</span>
        <h1><ChefHat :size="27" />配餐工作台</h1>
        <p>{{ shortDate(state.date) }} {{ mealNames[state.meal] }} · {{ phase.phase === 'open' ? `距截止 ${timeLeft(phase.minutes_left)}` : '已截止' }} · {{ state.institution.name }}</p>
      </div>
      <div class="workhead-actions">
        <SupplyDesk :date="state.date"/>
        <div class="segmented">
          <button v-for="day in dateChoices" :key="day.value" :aria-pressed="state.date === day.value"
            :disabled="busy" @click="changeDate(day.value)">{{ day.label }}</button>
          <button v-for="meal in state.meals" :key="meal.key" :aria-pressed="state.meal === meal.key"
            :disabled="busy" @click="changeMeal(meal.key)">{{ meal.label }}</button>
        </div>
        <button class="btn tiny ghost" :disabled="busy" @click="props.select({})"><RefreshCw :size="15" />刷新</button>
      </div>
    </header>

    <div class="kitchen-kpis">
      <div class="kpi tone-green"><span>本餐份数</span><b>{{ demands?.total_portions ?? 0 }}</b><small>{{ state.menu.items.length }} 道菜</small></div>
      <div class="kpi tone-blue"><span>特殊餐</span><b>{{ demands?.labels.length ?? 0 }}</b><small>双标签核对</small></div>
      <div class="kpi tone-amber"><span>待回加菜</span><b>{{ pendingRequests.length }}</b><small>需给有理由的回复</small></div>
      <div class="kpi tone-coral"><span>库存缺口</span><b>{{ demands?.shortages.length ?? 0 }}</b><small>按份数分层</small></div>
    </div>

    <div class="kitchen-shell">
      <nav class="kitchen-nav" aria-label="配餐工作台栏目">
        <button :aria-current="active === 'menu' ? 'page' : undefined" @click="active = 'menu'"><Utensils :size="17" />菜单发布</button>
        <button :aria-current="active === 'requests' ? 'page' : undefined" @click="active = 'requests'"><MessageSquareHeart :size="17" />加菜请求<small v-if="pendingRequests.length">{{ pendingRequests.length }}</small></button>
        <button :aria-current="active === 'specials' ? 'page' : undefined" @click="active = 'specials'"><ClipboardCheck :size="17" />特殊餐双标签</button>
        <button :aria-current="active === 'demand' ? 'page' : undefined" @click="active = 'demand'"><ListChecks :size="17" />份数汇总</button>
        <button :aria-current="active === 'orders' ? 'page' : undefined" @click="active = 'orders'"><ClipboardList :size="17" />出餐配送</button>
      </nav>

      <div class="kitchen-content">
        <template v-if="active === 'menu'">
          <section class="panel">
            <div class="panel-head">
              <div><span class="section-kicker">约束前置</span><h2 class="panel-title">发布 {{ shortDate(state.date) }} {{ mealNames[state.meal] }} 菜单</h2>
                <p class="panel-sub">系统自动标注每道菜在八维评估下的适配人群；发布前会检查“无人可选”和高风险警告。</p>
              </div>
              <div class="row">
                <button class="btn soft" :disabled="busy" @click="suggest"><Sparkles :size="16" />安全覆盖建议</button>
                <button class="btn primary" :disabled="busy || !previewCurrent" @click="publish"><ShieldCheck :size="16" />发布菜单</button>
              </div>
            </div>
            <div class="publish-strip">
              <div class="segmented">
                <button :aria-pressed="true">已选 {{ draftItems.length }} 道</button>
                <button @click="draftItems = menu.items">{{ menu.status === 'published' ? '恢复已发布菜单' : '恢复' }}</button>
                <button @click="draftItems = []">清空</button>
              </div>
              <button class="btn tiny" :disabled="busy || !draftItems.length" @click="runPreview">
                <LoaderCircle v-if="busy" class="spin" :size="14" /><ScanLine v-else :size="14" />预览适配与发布检查
              </button>
            </div>
            <div v-if="preview" class="preview-box">
              <div class="preview-head">
                <b>预览结果</b>
                <span class="chip" :class="highWarnings.length ? 'coral' : 'green'">{{ highWarnings.length ? `${highWarnings.length} 项高风险` : '无高风险警告' }}</span>
                <span class="tiny-text">经口 {{ preview.coverage?.oral }} 人 · 已覆盖 {{ preview.coverage?.covered }} 人 · 平均可选 {{ preview.coverage?.average_choices }} 道</span>
              </div>
              <div v-for="warning in previewWarnings" :key="warning.code + warning.text" class="warning-row" :class="warning.level">
                <AlertTriangle :size="15" />{{ warning.text }}
              </div>
              <div v-if="highWarnings.length" class="override-row">
                <label><input v-model="publishAck" type="checkbox" /> 我已核对高风险警告并承担放行责任</label>
                <input v-model="overrideReason" class="input" placeholder="放行理由（必填，写入审计）" />
              </div>
            </div>
            <div class="menu-editor">
              <button v-for="dish in mealCatalog" :key="dish.id" class="editor-dish"
                :class="{ active: draftItems.includes(dish.id) }" @click="toggleDish(dish.id)">
                <img :src="dish.image" :alt="dish.name" loading="lazy" />
                <span><b>{{ dish.name }}</b><small>{{ dish.category }} · {{ dish.texture_label }}</small></span>
                <Check v-if="draftItems.includes(dish.id)" :size="16" />
              </button>
            </div>
          </section>
          <section v-if="openNotes.length" class="panel nutrition-notes">
            <div class="panel-head"><div><span class="section-kicker">来自营养师/护理</span><h3 class="panel-title">菜单营养缺口备注</h3>
              <p class="panel-sub">按备注调整本周菜品或治疗餐安排，处理结果会回写营养师工作台。</p></div>
              <MessageSquareHeart :size="18" />
            </div>
            <div v-for="note in openNotes" :key="note.id" class="note-line">
              <div><b>{{ note.text }}</b><span class="tiny-text">{{ note.created_by }} · {{ note.date }} {{ mealNames[note.meal as keyof typeof mealNames] || note.meal }}</span></div>
              <span class="chip amber">待处理</span>
            </div>
          </section>
          <section class="panel">
            <div class="panel-head"><div><span class="section-kicker">已发布菜单的适配人群标注</span><h3 class="panel-title">当前菜单</h3></div>
              <span class="chip">{{ menu.status === 'published' ? '已发布' : '待发布' }}</span>
            </div>
            <div class="kitchen-dish-grid">
              <DishCard v-for="dish in menu.dishes" :key="dish.id" :dish="dish" mode="kitchen" @detail="() => {}" />
            </div>
          </section>
        </template>

        <template v-else-if="active === 'requests'">
          <section class="panel">
            <div class="panel-head"><div><span class="section-kicker">老人主动表达</span><h2 class="panel-title">加菜请求</h2>
              <p class="panel-sub">同意、给替代或说明原因。老人会收到有理由的回复，而不是被简单拒绝。</p></div>
              <span class="chip amber">{{ pendingRequests.length }} 条待处理</span>
            </div>
            <div v-if="!requests.length" class="empty"><strong>暂无加菜请求</strong><span>老人搜索“菜单里没有”的菜品时会出现在这里。</span></div>
            <div class="request-table">
              <div v-for="item in requests" :key="item.id" class="request-row">
                <div class="request-main">
                  <div class="row"><b>{{ item.desired }}</b><span class="chip" :class="item.status === 'pending' ? 'amber' : item.status === 'rejected' ? 'muted' : 'green'">{{ requestStatusNames[item.status] }}</span>
                    <span class="tiny-text">{{ item.name }} · {{ item.room }}</span>
                  </div>
                  <p class="small muted">{{ item.text }} · 原因：{{ item.reason }}</p>
                  <p v-if="item.reply" class="small">回复：{{ item.reply }} <span v-if="item.alternative_dish_name">（替代：{{ item.alternative_dish_name }}）</span></p>
                </div>
                <button class="btn tiny" :disabled="busy" @click="openReply(item)">{{ item.status === 'pending' ? '处理' : '查看/回复' }}</button>
              </div>
            </div>
          </section>
        </template>

        <template v-else-if="active === 'specials'">
          <section class="panel">
            <div class="panel-head"><div><span class="section-kicker">治疗餐独立流程</span><h2 class="panel-title">特殊餐与双标签</h2>
              <p class="panel-sub">软食/糊化/流食/糖尿病/低嘌呤等由护理下医嘱，按类型制作；出餐口扫码核对。</p></div>
              <button class="btn ghost" @click="printLabels"><Printer :size="16" />打印标签</button>
            </div>
            <div v-if="!slotSpecials.length" class="empty"><strong>本餐暂无特殊餐</strong><span>护理端下达特殊餐医嘱后会出现在这里。</span></div>
            <div class="label-grid">
              <article v-for="special in slotSpecials" :key="special.id" class="label-card">
                <div class="label-head"><span class="chip" :class="typeTone(special.diet_label)">{{ special.diet_label }}</span>
                  <span class="chip muted">{{ special.status_label }}</span>
                </div>
                <h3>{{ special.name }}</h3>
                <p>{{ special.room }} · {{ special.care_unit }} · {{ special.texture_label }}</p>
                <p v-if="special.note" class="small muted">{{ special.note }}</p>
                <div class="barcode" aria-hidden="true" v-html="barcode(special.label)"></div>
                <div class="label-code">{{ special.label }}</div>
                <div class="label-items">{{ special.dishes.map(d => d.name).join('、') || '肠内营养液' }}</div>
                <div class="label-actions">
                  <span class="chip" :class="special.checked ? 'green' : 'amber'">{{ special.checked ? '已核对' : '待核对' }}</span>
                  <button v-if="specialAction(special)" class="btn tiny soft" :disabled="busy" @click="advanceSpecial(special)">{{ specialAction(special) }}</button>
                </div>
              </article>
            </div>
          </section>
        </template>

        <template v-else-if="active === 'demand'">
          <section class="panel">
            <div class="panel-head"><div><span class="section-kicker">按餐食类型分层</span><h2 class="panel-title">份数与食材汇总</h2>
              <p class="panel-sub">普通餐、软食、细碎、糊化、流食、糖尿病、低嘌呤等分别汇总，采购备菜据此处理。</p></div>
              <button class="btn ghost" @click="printLabels"><FileDown :size="16" />打印汇总</button>
            </div>
            <div class="type-grid">
              <div v-for="item in demands?.by_type || []" :key="item.type" class="type-card">
                <span>{{ item.type }}</span><b>{{ item.count }}</b><small>份</small>
              </div>
            </div>
            <div class="grid-2" style="margin-top:14px">
              <div class="table-wrap"><table class="table"><thead><tr><th>菜品</th><th>质地</th><th class="num">普通</th><th class="num">特殊</th><th class="num">合计</th></tr></thead>
                <tbody><tr v-for="item in demands?.by_dish || []" :key="item.dish + item.texture">
                  <td>{{ item.name }}</td><td>{{ item.texture_label }}</td><td class="num">{{ item.ordinary }}</td><td class="num">{{ item.special }}</td><td class="num"><b>{{ item.count }}</b></td>
                </tr></tbody></table></div>
              <div>
                <div class="table-wrap"><table class="table"><thead><tr><th>食材库存</th><th class="num">库存</th><th class="num">需求</th><th class="num">差额</th></tr></thead>
                  <tbody><tr v-for="item in demands?.inventory || []" :key="item.dish" :class="{ 'short-row': item.shortfall }">
                    <td>{{ item.name }}</td><td class="num">{{ item.stock }}</td><td class="num">{{ item.required }}</td><td class="num">{{ item.shortfall ? `缺 ${item.shortfall}` : '充足' }}</td>
                  </tr></tbody></table></div>
                <div v-if="demands?.shortages.length" class="shortage-note"><AlertTriangle :size="16" />{{ demands.shortages.map(s => `${s.name}缺 ${s.shortfall}`).join('、') }}，请及时采购或调整。</div>
              </div>
            </div>
          </section>
        </template>

        <template v-else>
          <section class="panel">
            <div class="panel-head"><div><span class="section-kicker">出餐与配送</span><h2 class="panel-title">餐单流水</h2>
              <p class="panel-sub">推进状态会自动写入时间线；特殊餐必须扫码核对后才能送达。</p></div>
              <div class="row">
                <input v-model="orderSearch" class="input" style="max-width:190px" placeholder="搜索姓名/房号/菜名" />
                <div class="segmented"><button :aria-pressed="orderFilter === 'active'" @click="orderFilter = 'active'">进行中</button><button :aria-pressed="orderFilter === 'all'" @click="orderFilter = 'all'">全部</button></div>
              </div>
            </div>
            <div class="order-counts">
              <span>待备餐 <b>{{ orderStats.confirmed }}</b></span><span>制作中 <b>{{ orderStats.cooking }}</b></span>
              <span>待配送 <b>{{ orderStats.ready }}</b></span><span>已送达 <b>{{ orderStats.delivered }}</b></span>
            </div>
            <div class="table-wrap"><table class="table"><thead><tr><th>长者</th><th>菜品 / 质地</th><th>来源</th><th>状态</th><th>操作</th></tr></thead>
              <tbody><tr v-for="order in visibleOrders" :key="order.id">
                <td><b>{{ order.name }}</b><small class="muted">{{ order.room }}</small></td>
                <td>{{ order.dishes.map(d => `${d.name}（${d.texture_label}）`).join('、') }}<small v-if="order.note" class="muted">备注：{{ order.note }}</small></td>
                <td>{{ order.source_label }}</td>
                <td><span class="chip" :class="order.status === 'delivered' ? 'green' : order.status === 'pending' ? 'amber' : 'blue'">{{ order.status_label }}</span></td>
                <td><button v-if="orderActions(order)" class="btn tiny" :disabled="busy || advancing === order.id" @click="advanceOrder(order)">{{ orderActions(order) }}</button></td>
              </tr></tbody></table></div>
          </section>
        </template>
      </div>
    </div>

    <Sheet v-if="replyRequest" title="处理加菜请求" :subtitle="`${replyRequest.name} · 想吃${replyRequest.desired} · ${replyRequest.reason}`"
      @close="replyRequest = null">
      <div class="stack">
        <div class="field"><span class="label">处理结果</span>
          <div class="row">
            <button v-for="option in [{ value: 'accepted', label: '同意安排' }, { value: 'substituted', label: '给替代方案' }, { value: 'rejected', label: '本餐无法安排' }]"
              :key="option.value" class="chip" :class="{ 'chip solid': replyStatus === option.value }"
              @click="setReplyStatus(option.value)">{{ option.label }}</button>
          </div>
        </div>
        <label v-if="replyStatus === 'substituted'" class="field"><span class="label">替代菜品</span>
          <select v-model.number="replyAlternative" class="select"><option :value="null">请选择</option>
            <option v-for="dish in mealCatalog" :key="dish.id" :value="dish.id">{{ dish.name }}（{{ dish.texture_label }}）</option></select>
        </label>
        <div class="form-grid">
          <label class="field"><span class="label">可安排日期</span><input v-model="replyDate" class="input" type="date" /></label>
          <label v-if="replyStatus === 'substituted'" class="field checkbox-field"><span class="label">加入该日菜单</span>
            <span class="switch-line"><input v-model="replyAdd" type="checkbox" /> 同意后追加到菜单</span>
          </label>
        </div>
        <label class="field"><span class="label">给老人/护理的回复（必填）</span>
          <textarea v-model="replyText" class="textarea" maxlength="200" placeholder="例如：本周五安排饺子；明天先给您馄饨，已做软食版。"></textarea>
        </label>
      </div>
      <template #footer><button class="btn ghost" @click="replyRequest = null">取消</button><button class="btn primary" :disabled="busy" @click="submitReply">发送回复</button></template>
    </Sheet>

    <Sheet v-if="checkTarget" title="双标签扫码核对" :subtitle="`${checkTarget.name} · ${checkTarget.diet_label} · ${checkTarget.texture_label}`"
      narrow @close="checkTarget = null">
      <div class="scan-box">
        <ScanLine :size="30" />
        <p>请扫描或输入餐盒标签码</p>
        <input v-model="checkCode" class="input mono" :placeholder="checkTarget.label" aria-label="标签码" @keyup.enter="submitCheck" />
        <div class="label-preview"><span>{{ checkTarget.name }} · {{ checkTarget.diet_label }}</span><b class="mono">{{ checkTarget.label }}</b></div>
        <p class="hint">若标签与餐食不匹配，系统会记录“特殊餐核对失败”并阻止出餐。</p>
      </div>
      <template #footer><button class="btn ghost" @click="checkTarget = null">取消</button><button class="btn primary" :disabled="busy" @click="submitCheck"><Check :size="16" />核对通过</button></template>
    </Sheet>
  </div>
</template>

<style scoped>
.kitchen-view { display: flex; flex-direction: column; gap: 16px; }
.workhead { display: flex; justify-content: space-between; gap: 16px; align-items: flex-end; flex-wrap: wrap; }
.workhead h1 { display: flex; align-items: center; gap: 9px; font-family: var(--font-display); font-size: 30px; margin-top: 2px; }
.workhead p { color: var(--muted); font-size: 13px; margin-top: 3px; }
.workhead-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.kitchen-kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
.kitchen-shell { display: grid; grid-template-columns: 180px minmax(0, 1fr); gap: 15px; align-items: start; }
.kitchen-nav { background: var(--surface); border: 1px solid var(--line); border-radius: 15px; padding: 7px; display: flex; flex-direction: column; gap: 3px; position: sticky; top: 92px; }
.kitchen-nav button { border: 0; background: none; border-radius: 9px; padding: 10px; display: flex; align-items: center; gap: 8px; text-align: left; color: var(--muted); font-size: 12.5px; font-weight: 650; }
.kitchen-nav button:hover { background: var(--surface-2); color: var(--ink); }
.kitchen-nav button[aria-current="page"] { background: var(--green-soft); color: var(--green-deep); }
.kitchen-nav small { margin-left: auto; background: var(--coral-soft); color: #8c352c; border-radius: 99px; padding: 1px 6px; font-size: 10px; }
.kitchen-content { min-width: 0; display: flex; flex-direction: column; gap: 14px; }
.publish-strip { display: flex; justify-content: space-between; gap: 10px; align-items: center; flex-wrap: wrap; margin-bottom: 12px; }
.preview-box { background: var(--surface-2); border: 1px solid var(--line); border-radius: 12px; padding: 11px; display: flex; flex-direction: column; gap: 7px; margin-bottom: 12px; }
.preview-head { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.warning-row { display: flex; gap: 6px; align-items: flex-start; font-size: 12px; border-radius: 8px; padding: 7px 9px; background: var(--amber-soft); color: #6b4a16; }
.warning-row.high { background: var(--coral-soft); color: #7d332b; }
.override-row { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; font-size: 12px; background: #fff; border-radius: 9px; padding: 8px; }
.override-row input[type="text"], .override-row .input { flex: 1; min-width: 220px; }
.menu-editor { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 7px; }
.editor-dish { display: flex; align-items: center; gap: 8px; border: 1px solid var(--line); background: var(--surface); border-radius: 10px; padding: 6px; text-align: left; }
.editor-dish:hover { border-color: var(--line-strong); }
.editor-dish.active { border-color: var(--green); background: var(--green-soft); }
.editor-dish img { width: 46px; height: 46px; border-radius: 7px; object-fit: cover; }
.editor-dish span { display: flex; flex-direction: column; flex: 1; min-width: 0; }
.editor-dish b { font-size: 12px; }
.editor-dish small { color: var(--muted); font-size: 10px; }
.editor-dish svg { color: var(--green); }
.kitchen-dish-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 10px; }
.note-line { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; padding: 9px 0; border-top: 1px dashed var(--line); }
.note-line:first-of-type { border-top: 0; }
.note-line b { font-size: 13px; font-weight: 500; display: block; }
.note-line .tiny-text { display: block; margin-top: 3px; }
.request-row { display: flex; justify-content: space-between; gap: 12px; padding: 10px 0; border-top: 1px dashed var(--line); align-items: flex-start; }
.request-row:first-of-type { border-top: 0; }
.request-main { flex: 1; }
.request-main p { margin: 3px 0; }
.label-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 11px; }
.label-card { border: 1px solid var(--line); border-radius: 13px; padding: 13px; background: var(--surface); display: flex; flex-direction: column; gap: 5px; }
.label-head { display: flex; justify-content: space-between; align-items: center; gap: 6px; }
.label-card h3 { font-family: var(--font-display); font-size: 22px; }
.label-card p { color: var(--muted); font-size: 11.5px; }
.barcode { display: flex; align-items: stretch; gap: 1px; height: 38px; margin: 6px 0 1px; }
.barcode :deep(i) { display: block; background: var(--ink); }
.label-code { font-family: ui-monospace, Consolas, monospace; font-size: 11px; letter-spacing: .08em; color: var(--muted); }
.label-items { font-size: 11.5px; min-height: 32px; }
.label-actions { display: flex; justify-content: space-between; align-items: center; gap: 7px; margin-top: 3px; }
.type-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 8px; }
.type-card { background: var(--surface-2); border-radius: 11px; padding: 11px; }
.type-card span { display: block; color: var(--muted); font-size: 11.5px; }
.type-card b { font-size: 25px; margin-right: 3px; }
.type-card small { color: var(--muted); }
.short-row td { color: var(--coral); }
.shortage-note { display: flex; gap: 7px; align-items: center; background: var(--coral-soft); color: #7d332b; border-radius: 9px; padding: 9px 11px; font-size: 12px; margin-top: 8px; }
.order-counts { display: flex; gap: 14px; flex-wrap: wrap; margin-bottom: 10px; color: var(--muted); font-size: 12.5px; }
.order-counts b { color: var(--ink); font-size: 16px; margin-left: 3px; }
.table td small { display: block; font-size: 10.5px; }
.scan-box { display: flex; flex-direction: column; gap: 9px; align-items: stretch; text-align: center; }
.scan-box > svg { margin-inline: auto; color: var(--green); }
.label-preview { background: var(--surface-2); border-radius: 9px; padding: 10px; display: flex; flex-direction: column; gap: 2px; }
.scan-box .hint { text-align: left; }
.switch-line { display: flex; align-items: center; gap: 7px; font-size: 12px; min-height: 40px; }
@media (max-width: 1100px) {
  .kitchen-shell { grid-template-columns: 1fr; }
  .kitchen-nav { position: static; flex-direction: row; overflow-x: auto; }
  .kitchen-nav button { white-space: nowrap; }
  .kitchen-nav small { margin-left: 2px; }
  .kitchen-kpis { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 760px) {
  .workhead h1 { font-size: 24px; }
  .kitchen-kpis { grid-template-columns: repeat(2, 1fr); }
  .menu-editor { grid-template-columns: repeat(2, 1fr); }
  .label-grid { grid-template-columns: 1fr; }
  .request-row { flex-direction: column; }
}
</style>
