<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import {
  ArrowLeftRight, BookHeart, CalendarDays, Check, ChevronDown, CircleAlert, ClipboardList,
  ChefHat, HeartHandshake, HeartPulse, Leaf, LoaderCircle, MessageSquareHeart, PlaySquare, RefreshCw,
  Settings2, Sparkles, Type, UserRound, UsersRound, Utensils, Volume2, VolumeX,
} from 'lucide-vue-next'
import Sheet from './components/Sheet.vue'
import VideoPlayer from './components/VideoPlayer.vue'
import PersonalView from './views/PersonalView.vue'
import Daily from './views/Daily.vue'
import DailyNav from './components/DailyNav.vue'
import HealthHubView from './views/HealthHubView.vue'
import AssistantPanel from './views/AssistantPanel.vue'
import CareView from './views/CareView.vue'
import KitchenView from './views/KitchenView.vue'
import GovernanceView from './views/GovernanceView.vue'
import { errorMessage, getState, postAction, postSearch } from './lib/api'
import { speak, speechSupported, stopSpeech, watchSpeaking } from './lib/speech'
import {
  capabilityNames, clock, mealNames, relativeDay, roleNames, roleTags, shortDate, timeLeft,
} from './lib/format'
import type {
  Context, Meal, PersonalPage, Role, SearchResult, State, WriteAction,
} from './types'

const todayIso = new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Shanghai' })
function addDays(value: string, days: number): string {
  const date = new Date(value + 'T12:00:00')
  date.setDate(date.getDate() + days)
  return date.toLocaleDateString('en-CA', { timeZone: 'Asia/Shanghai' })
}

const params = new URLSearchParams(location.search)
const work = ref(params.has('work'))
const storedRole = (work.value && (params.get('role') || localStorage.getItem('kangning-role'))) as Role | null
const role = ref<Role>(storedRole && ['elder', 'family', 'care', 'kitchen', 'dietitian', 'admin'].includes(storedRole)
  ? storedRole : 'elder')
const resident = ref(Number(params.get('who') || localStorage.getItem('kangning-resident')) || 1)
const date = ref(params.get('date') || addDays(todayIso, 1))
const meal = ref<Meal>((params.get('meal') as Meal) || 'lunch')
const state = shallowRef<State>()
const busy = ref(false)
const loading = ref(true)
const error = ref('')
const toast = ref('')
const dialog = ref<'role' | 'resident' | ''>('')
const large = ref(localStorage.getItem('kangning-font') === 'large' || localStorage.getItem('daily-large') === 'true')
const speaking = ref(false)
const video = ref<{ id: string; auto: boolean } | null>(null)
let toastTimer: number | undefined
let speakingTimer: number | undefined
let stopWatch: (() => void) | undefined

const ctx = computed<Context>(() => ({
  role: role.value, resident: resident.value, date: date.value, meal: meal.value,
}))
const personal = computed(() => role.value === 'elder' || role.value === 'family')
const canSwitchResident = computed(() => role.value !== 'kitchen')
const currentResident = computed(() => state.value?.resident)
const activeVideo = computed(() => {
  if (!video.value || !state.value) return null
  return state.value.videos.find(item => item.id === video.value?.id)
    || state.value.video_prompts.find(item => item.video.id === video.value?.id)?.video
    || null
})
const selectedDateLabel = computed(() => state.value
  ? `${relativeDay(state.value.date, state.value.today)} · ${shortDate(state.value.date)}`
  : '')
const phaseLabel = computed(() => {
  const phase = state.value?.phase
  if (!phase) return ''
  if (phase.phase === 'open') return `距截止 ${timeLeft(phase.minutes_left)}`
  if (phase.phase === 'locked') return '已截止 · 可发起配餐调整'
  return '已过供餐时间'
})
const roleTabs = [
  { id: 'elder', icon: UserRound, desc: '语音优先、能力分层、单屏单菜' },
  { id: 'family', icon: UsersRound, desc: '提交偏好、查看餐单、协同表达' },
  { id: 'care', icon: HeartHandshake, desc: '八维档案、陪同代选、协同看板' },
  { id: 'kitchen', icon: ChefHat, desc: '菜单发布、特殊餐双标签、份数汇总' },
  { id: 'dietitian', icon: Leaf, desc: '营养分析、替代规则、弹性配额' },
  { id: 'admin', icon: Settings2, desc: '模型治理、安全指标、运营报表' },
] as const
const personalTabs = [
  { id: 'menu', label: '选餐', icon: Utensils },
  { id: 'orders', label: '餐单', icon: ClipboardList },
  { id: 'health', label: '健康', icon: HeartPulse },
  { id: 'videos', label: '小课堂', icon: PlaySquare },
  { id: 'requests', label: '心愿', icon: MessageSquareHeart },
  { id: 'profile', label: '档案', icon: BookHeart },
] as const

const page = ref<PersonalPage>(personalTabs.find(item => item.id === params.get('view'))?.id ?? 'menu')

async function notify(text: string) {
  toast.value = text
  window.clearTimeout(toastTimer)
  toastTimer = window.setTimeout(() => { toast.value = '' }, 4200)
}

async function load(context: Context = ctx.value) {
  loading.value = !state.value
  busy.value = true
  try {
    state.value = await getState(context)
    date.value = state.value.date
    meal.value = state.value.meal
    resident.value = state.value.resident.id
    error.value = ''
    localStorage.setItem('kangning-role', role.value)
    localStorage.setItem('kangning-resident', String(resident.value))
    if (role.value === 'elder') localStorage.setItem('daily-actor', String(resident.value))
    useLarge()
  } catch (e) {
    error.value = errorMessage(e)
    if (state.value) notify(error.value)
  } finally {
    busy.value = false
    loading.value = false
  }
}

async function select(patch: Partial<Context>) {
  if (busy.value) return
  const previousRole = role.value
  const previousResident = resident.value
  if (patch.role) role.value = patch.role
  if (patch.resident) resident.value = patch.resident
  if (patch.date) date.value = patch.date
  if (patch.meal) meal.value = patch.meal
  if (patch.role && patch.role !== previousRole) {
    page.value = 'menu'
    stopSpeech()
    toast.value = ''
    window.clearTimeout(toastTimer)
  }
  if (patch.resident && patch.resident !== previousResident && personal.value) page.value = 'menu'
  dialog.value = ''
  await load()
}

const write: WriteAction = async (path, body = {}, success) => {
  if (!state.value || busy.value) return null
  busy.value = true
  try {
    const result = await postAction(path, {
      ...body, role: role.value, resident: resident.value,
    })
    await load()
    if (success) notify(success)
    return result
  } catch (e) {
    notify(errorMessage(e))
    return null
  } finally {
    busy.value = false
  }
}

async function search(text: string): Promise<SearchResult | null> {
  if (!state.value) return null
  busy.value = true
  try {
    return await postSearch(text, ctx.value)
  } catch (e) {
    notify(errorMessage(e))
    return null
  } finally {
    busy.value = false
  }
}

function useLarge() {
  document.documentElement.classList.toggle('large-text', work.value && personal.value && large.value)
}
watch([large, personal], () => {
  localStorage.setItem('kangning-font', large.value ? 'large' : 'normal')
  localStorage.setItem('daily-large', String(large.value))
  useLarge()
})

function announce(text: string) {
  if (!speechSupported()) {
    notify('此浏览器暂不支持语音朗读')
    return
  }
  if (speaking.value) {
    stopSpeech()
    speaking.value = false
    return
  }
  const started = speak(text, {
    rate: 0.9,
    onEnd: () => { speaking.value = false },
    onError: message => { speaking.value = false; notify(message) },
  })
  speaking.value = started
}

function readPage() {
  const s = state.value
  if (!s) return
  if (speaking.value) {
    announce('')
    return
  }
  const day = `${relativeDay(s.date, s.today)}${mealNames[s.meal]}`
  const content: Record<PersonalPage, string> = {
    menu: s.ranked.length
      ? `${day}，为您推荐${s.ranked.slice(0, 6).map(d => d.name).join('、')}。`
      : `${day}，暂无适合的推荐菜品。`,
    orders: s.order
      ? `您已订${s.order.dishes.map(d => d.name).join('、')}，状态${s.order.status_label}。`
      : '您还没有订这一餐。',
    health: s.content.stats.published
      ? `健康专区有${s.content.stats.published}篇已审核知识，${s.content.stats.recipes}道菜谱可查做法和安全适配。`
      : '健康专区暂时没有已审核内容。',
    videos: s.video_prompts.length
      ? `护理为您推荐${s.video_prompts[0].video.title}。`
      : '小课堂里有营养和吞咽照护的短视频。',
    requests: s.requests.length ? `您有${s.requests.length}条想吃的菜记录。` : '还没有心愿记录。',
    profile: `${s.resident.nickname}，${capabilityNames[s.resident.capability] || ''}，质地等级${s.resident.texture_label || ''}。偏好${s.resident.preferences?.join('、') || '未填写'}。`,
  }
  announce(content[page.value])
}

function openVideo(id: string, auto = false) {
  video.value = { id, auto }
}
function closeVideo() {
  video.value = null
}
async function completeVideo(id: string) {
  video.value = null
  await write('/video', { video: id, action: 'complete', trigger: 'player' }, '已记录观看')
}

function go(next: PersonalPage) {
  stopSpeech()
  page.value = next
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function messageFrom(errorValue: unknown): string {
  return errorMessage(errorValue)
}

const dailyStart = ref('首页')
const calendarDay = ref('')
function dailyPage(tab: string) {
  if (busy.value) return
  stopSpeech()
  dialog.value = ''
  video.value = null
  toast.value = ''
  dailyStart.value = tab
  calendarDay.value = tab === '三餐' ? date.value : ''
  work.value = false
  state.value = undefined
  history.replaceState(null, '', '/')
  useLarge()
  window.scrollTo(0,0)
}

async function enterService(href: string) {
  if (busy.value) return
  const target = new URL(href, location.origin)
  const query = target.searchParams
  history.pushState(null, '', target)
  work.value = true
  role.value = roleTabs.find(t=>t.id===query.get('role'))?.id ?? 'elder'
  resident.value = Number(query.get('who')) || 1
  date.value = query.get('date') || addDays(todayIso,1)
  meal.value = (query.get('meal') as Meal) || 'lunch'
  page.value = personalTabs.find(t=>t.id===query.get('view'))?.id ?? 'menu'
  window.scrollTo(0,0)
  await load()
}
function restoreRoute() { location.reload() }
onMounted(() => {
  if (work.value) load()
  window.addEventListener('popstate',restoreRoute)
  stopWatch = watchSpeaking(value => { speaking.value = value })
})
onBeforeUnmount(() => {
  window.removeEventListener('popstate',restoreRoute)
  window.clearTimeout(toastTimer)
  stopWatch?.()
  window.clearInterval(speakingTimer)
  stopSpeech()
})
</script>

<template>
  <Daily v-if="!work" :start="dailyStart" :calendar-day="calendarDay" v-model:large="large" @service="enterService"/>
  <template v-else>
  <a class="skip-link" href="#main">跳到主要内容</a>
  <div class="app" :class="{integrated:role==='elder'}">
    <header class="topbar">
      <div class="wrap topbar-inner">
        <a href="/" class="brand" aria-label="膳知首页" style="text-decoration:none" @click.prevent="dailyPage('首页')">
          <img src="/art/mark.svg" alt="" width="40" height="40" />
          <span>膳知<small>康宁颐养院 · 膳食协同</small></span>
        </a>

        <DailyNav v-if="role==='elder'" @navigate="dailyPage"/>
        <nav v-if="personal" class="topnav" aria-label="院内服务">
          <button v-for="tab in personalTabs" :key="tab.id" :aria-current="page === tab.id ? 'page' : undefined"
            @click="go(tab.id)">
            <component :is="tab.icon" :size="17" />{{ tab.label }}
            <span v-if="tab.id === 'videos' && state?.video_prompts.length" class="nav-dot" aria-hidden="true"></span>
          </button>
        </nav>
        <div v-else class="staff-caption">
          <component :is="roleTabs.find(t => t.id === role)?.icon" :size="18" />
          {{ roleNames[role] }} · {{ roleTags[role] }}
        </div>

        <div class="top-actions" v-if="state">
          <template v-if="personal">
            <button class="top-tool" :aria-pressed="large" title="切换大字模式" @click="large = !large">
              <Type :size="18" /><span>大字</span>
            </button>
            <button class="top-tool" :aria-pressed="speaking" title="朗读当前页面" @click="readPage">
              <component :is="speaking ? VolumeX : Volume2" :size="18" /><span>{{ speaking ? '停止' : '朗读' }}</span>
            </button>
          </template>
          <button v-if="canSwitchResident" class="resident-switch" title="切换长者" aria-label="切换长者"
            @click="dialog = 'resident'">
            <span class="avatar">{{ currentResident?.name?.[0] || '长' }}</span>
            <span class="resident-copy">
              <b>{{ currentResident?.nickname || currentResident?.name }}</b>
              <small>{{ currentResident?.room }} · {{ currentResident?.texture_label }}</small>
            </span>
            <ChevronDown :size="14" />
          </button>
          <button class="role-switch" title="切换演示角色" aria-label="切换角色" @click="dialog = 'role'">
            <ArrowLeftRight :size="15" /><span>{{ roleNames[role] }}</span>
          </button>
        </div>
      </div>
    </header>

    <main id="main" class="wrap page-main">
      <div v-if="error" class="service-error" role="alert">
        <CircleAlert :size="18" />{{ error }}
        <button class="btn tiny" :disabled="busy" @click="load()"><RefreshCw :size="14" />重试</button>
      </div>

      <template v-if="state">
        <HealthHubView v-if="personal && page === 'health'" :state="state" :ctx="ctx" :busy="busy"
          :write="write" :notify="notify" :speak="announce"
          @open-video="openVideo" @navigate="go" />
        <PersonalView v-else-if="personal" :state="state" :ctx="ctx" :page="page" :busy="busy"
          :write="write" :search="search" :select="select" :notify="notify" :speak="announce"
          @open-video="openVideo" @navigate="go" />
        <CareView v-else-if="role === 'care'" :state="state" :ctx="ctx" :busy="busy"
          :write="write" :search="search" :select="select" :notify="notify" @open-video="openVideo" />
        <KitchenView v-else-if="role === 'kitchen'" :state="state" :ctx="ctx" :busy="busy"
          :write="write" :select="select" :notify="notify" @open-video="openVideo" />
        <GovernanceView v-else :state="state" :ctx="ctx" :busy="busy" :write="write"
          :select="select" :notify="notify" @open-video="openVideo" />
      </template>

      <div v-else-if="loading" class="loading-screen">
        <LoaderCircle class="spin" :size="34" />
        <strong>正在准备明日餐单…</strong>
        <span>档案、过敏原与吞咽质地正在同步</span>
      </div>
      <div v-else class="empty">
        <strong>暂时无法读取餐单</strong>
        <span>{{ error || '请稍后重试' }}</span>
        <button class="btn primary" style="margin-top:12px" @click="load()"><RefreshCw :size="16" />重新读取</button>
      </div>
    </main>

    <footer class="app-footer wrap">
      <div class="row">
        <span>膳知 · 康宁颐养院智慧膳食与照护协同</span>
        <span class="chip muted">演示数据</span>
        <span class="chip muted">非临床产品</span>
      </div>
      <div class="row">
        <span v-if="state">{{ selectedDateLabel }} {{ mealNames[state.meal] }} · {{ phaseLabel }}</span>
        <a href="/credits/photos" target="_blank" rel="noopener">图片来源</a>
        <a href="/api/health" target="_blank" rel="noopener">服务状态</a>
      </div>
    </footer>
  </div>

  <Sheet v-if="dialog === 'role'" title="切换演示角色" subtitle="本地演示不做身份认证；每个角色看到的工作台与权限不同。" @close="dialog = ''">
    <div class="role-grid">
      <button v-for="item in roleTabs" :key="item.id" :class="{ active: role === item.id }"
        :aria-pressed="role === item.id" :disabled="busy" @click="select({ role: item.id })">
        <component :is="item.icon" :size="24" />
        <span><b>{{ roleNames[item.id] }}</b><small>{{ item.desc }}</small></span>
        <Check v-if="role === item.id" :size="18" />
      </button>
    </div>
  </Sheet>

  <Sheet v-if="dialog === 'resident'" title="切换长者" subtitle="查看该长者的档案、餐单与协同记录。" @close="dialog = ''">
    <div class="resident-grid">
      <button v-for="person in state?.residents || []" :key="person.id" :class="{ active: person.id === resident }"
        :aria-pressed="person.id === resident" :disabled="busy" @click="select({ resident: person.id })">
        <span class="avatar">{{ person.name?.[0] }}</span>
        <span><b>{{ person.nickname }}</b><small>{{ person.room }} · {{ person.capability_label }}</small></span>
        <Check v-if="person.id === resident" :size="18" />
      </button>
    </div>
  </Sheet>

  <VideoPlayer v-if="activeVideo" :key="activeVideo.id" :video="activeVideo"
    @close="closeVideo" @complete="completeVideo(activeVideo!.id)" />

  <AssistantPanel v-if="state && role !== 'kitchen'" :state="state" :ctx="ctx"
    :notify="notify" :speak="announce" @navigate="go" @open-video="openVideo" />

  <Transition name="toast">
    <div v-if="toast" class="toast" role="status"><Sparkles :size="16" />{{ toast }}</div>
  </Transition>
  </template>
</template>

<style scoped>
.brand span { display: flex; flex-direction: column; line-height: 1.0; }
.brand small { margin-top: 4px; }
.staff-caption { display: inline-flex; align-items: center; gap: 8px; color: var(--muted); font-size: 13px; font-weight: 600; padding-left: 8px; border-left: 1px solid var(--line); }
.resident-copy { display: flex; flex-direction: column; align-items: flex-start; line-height: 1.15; }
.resident-copy b { font-size: 13px; }
.resident-copy small { font-size: 10.5px; color: var(--muted); }
.nav-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--coral); display: inline-block; }
.role-grid, .resident-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; }
.role-grid button, .resident-grid button {
  display: flex; align-items: center; gap: 11px; text-align: left; border: 1px solid var(--line);
  background: var(--surface); border-radius: 13px; padding: 12px; color: var(--ink);
}
.role-grid button:hover, .resident-grid button:hover { border-color: var(--line-strong); background: var(--surface-2); }
.role-grid button.active, .resident-grid button.active { border-color: var(--green); background: var(--green-soft); }
.role-grid button > span, .resident-grid button > span:not(.avatar) { display: flex; flex-direction: column; gap: 2px; flex: 1; }
.role-grid b, .resident-grid b { font-size: 13.5px; }
.role-grid small, .resident-grid small { color: var(--muted); font-size: 11px; line-height: 1.35; }
.role-grid svg:last-child, .resident-grid svg:last-child { color: var(--green); flex: 0 0 auto; }
@media (max-width: 820px) {
  .staff-caption { display: none; }
  .role-grid, .resident-grid { grid-template-columns: 1fr; }
  .resident-copy { display: none; }
}
</style>
