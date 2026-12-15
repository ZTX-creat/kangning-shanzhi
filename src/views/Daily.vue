<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref, shallowRef } from 'vue'
import { LayoutGrid, Bot, PlaySquare, MessageSquareHeart, HeartHandshake, Leaf, Settings2, ClipboardList,
  BookOpen, CalendarDays, ChefHat, ChevronRight, ChevronLeft, CircleUserRound, Clock3, Heart,
  House, Mic, Moon, NotebookPen, Plus, RefreshCw, Search, Sun, Sunrise, Type, UsersRound, Volume2,
  VolumeX, Utensils, Bike, Store, Building2, ArrowRight, Check, ShieldCheck } from 'lucide-vue-next'
import Sheet from '../components/Sheet.vue'
import DailyNav from '../components/DailyNav.vue'
import AssistantPanel from './AssistantPanel.vue'
import { request, postAction, errorMessage, getState, getArticle } from '../lib/api'
import { speak, stopSpeech, voiceInput } from '../lib/speech'
import { mealNames, roleNames } from '../lib/format'
import { categories, category, combination, offset, label, meals, scopes } from '../lib/daily'
import type { Dashboard, Entry, Link, Recipe } from '../lib/daily'
import type { Meal, ArticleDetail, ArticleSummary, AssistantCitation, Context } from '../types'

const props = defineProps<{start:string;calendarDay:string}>()
const emit = defineEmits<{service:[href:string]}>()
const icons = [Sunrise, Sun, Moon]
const page = ref('首页'), modal = ref(''), day = ref(''), meal = ref<Meal>('lunch')
const actor = ref(Number(localStorage.getItem('daily-actor')) || -1)
const person = ref(actor.value), data = shallowRef<Dashboard>(), busy = ref(false)
const large = defineModel<boolean>('large',{required:true})
const speaking = ref(false)
const notice = ref(''), group = ref('全部'), query = ref(''), turn = ref(0)
const detail = ref<Recipe>(), chosen = ref<number[]>([]), swap = ref(-1)
const scene = ref('自做'), address = ref('春晖苑 1 号楼'), actual = ref(''), portion = ref('全部')
const other = ref(0), rights = ref<string[]>([]), limitType = ref('过敏'), limit = ref('')
const relation = ref('其他亲属')
const provider = ref('邻里暖心助餐中心')
function signIn(){ window.location.assign('/') }
const favorites = ref<number[]>([])
const today = computed(()=>data.value?.today || '')
const self = computed(()=>actor.value===person.value)
const name = computed(()=>data.value?.people[person.value] || '')
const title = computed(()=>`${name.value} · ${label(day.value)} · ${mealNames[meal.value]}`)
const home = computed(()=>person.value<0)
const resident = computed(()=>{
  const last = Number(localStorage.getItem('kangning-resident'))
  if (actor.value > 0) return actor.value
  return last > 0 && data.value?.people[last] ? last : 1
})
const services = [
  ['院内选餐',Utensils,'menu'], ['餐单与反馈',ClipboardList,'orders'],
  ['健康知识',BookOpen,'health'], ['养生菜谱',ChefHat,'health&tab=recipes'],
  ['收藏与历史',Heart,'health&tab=saved'], ['关怀留言',HeartHandshake,'health&tab=care'],
  ['小课堂',PlaySquare,'videos'], ['我的心愿',MessageSquareHeart,'requests'],
  ['膳食档案',CircleUserRound,'profile'], ['问膳知 AI',Bot,'menu&assistant=1'],
] as const
const workspaces = [
  ['elder',CircleUserRound],['family',UsersRound],['care',HeartHandshake],
  ['kitchen',ChefHat],['dietitian',Leaf],['admin',Settings2],
] as const
const time = computed(()=>Number(data.value?.now.slice(11,13)))
const greeting = computed(()=>time.value<6?'您好':time.value<11?'早上好':time.value<14?'中午好':time.value<18?'下午好':'晚上好')
const link = computed(()=>data.value?.links.find(l=>l.owner===person.value && l.helper===actor.value && l.status==='active'))
const can = (s:string)=>self.value || link.value?.scopes.includes(s)
const dish = (id:number)=>data.value!.recipes.find(r=>r.dish===id)!
const names = (ids:number[])=>ids.map(id=>dish(id).name).join('、')
const entries = computed(()=>data.value?.entries.filter(e=>!e.removed) || [])
const plans = computed(()=>entries.value.filter(e=>e.day===day.value && e.meal===meal.value))
const slot = (m:Meal, date=day.value)=>entries.value.filter(e=>e.day===date && e.meal===m)
function main(m:Meal, date=day.value) {
  const items = slot(m,date)
  return items.find(e=>e.kind==='record') || items.find(e=>['institution','order'].includes(e.kind)) || items[0]
}
function status(e?:Entry) {
  if (!e) return '待安排'
  if (e.kind==='record') return e.portion==='没吃'?'未进食':'已记录'
  return e.status || (e.kind==='order'?'已预订':'已计划')
}
function description(e?:Entry) {
  return e ? (e.kind==='record' ? [e.text,e.portion].filter(Boolean).join(' · ') : names(e.ids)||e.text) : '还没有安排'
}
const nextMeal = computed(()=>meals.find((m,i)=>time.value<[9,14,21][i] && !slot(m,today.value).some(e=>e.kind==='record')))
const focus = computed(()=>nextMeal.value || 'breakfast')
const focusDay = computed(()=>nextMeal.value?today.value:offset(today.value,1))
const assistantPanel = ref<InstanceType<typeof AssistantPanel>>()
const homeContext = computed<Context>(()=>({role:'elder',resident:actor.value,date:focusDay.value,meal:focus.value}))
const articles = ref<(ArticleSummary & {liked:boolean})[]>([])
const reading = ref<ArticleDetail & {liked?:boolean}>()
const markFilter=ref('全部')
async function mark(kind:'article'|'like') {
  const a=reading.value
  if(!a||busy.value) return
  const key=kind==='article'?'favorite':'liked'
  busy.value=true
  try {
    await postAction(`/daily/article/${a.id}?person=${actor.value}&kind=${kind}&active=${!a[key]}`,{})
    a[key]=!a[key]
  } catch(e) {notify(errorMessage(e))}
  finally {busy.value=false}
}
const keywords = ref('')
const matches = computed(()=>articles.value.filter(a=>(markFilter.value==='全部'||(markFilter.value==='已点赞'?a.liked:a.favorite))&&[a.title,a.summary,...a.tags].join(' ').includes(keywords.value.trim())))
async function knowledge(id?:number) {
  const context=homeContext.value
  close()
  try {
    const result = id ? await getArticle(id, context) : await request<typeof articles.value>(`/daily/knowledge?person=${context.resident}`)
    if(!self.value || context.resident!==actor.value || modal.value) return
    if(Array.isArray(result)) {
      articles.value=result
      markFilter.value='全部'
      keywords.value=''
      modal.value='健康知识'
    } else {
      reading.value=result
      modal.value='阅读文章'
    }
  } catch(e) { notify(errorMessage(e)) }
}
function askHome() {
  close()
  assistantPanel.value?.openPanel()
}
function openReference(item:AssistantCitation) {
  if(item.kind==='article') return knowledge(Number(item.id))
  detail.value=data.value?.recipes.find(d=>d.dish===Number(item.id))
  if(detail.value) modal.value='菜谱详情'
  else navigate('菜谱')
}
function speakReply(text:string) {
  stopSpeech()
  speak(text,{rate:.88,onError:notify})
}
const current = computed(()=>main(focus.value,focusDay.value))
const suggested = computed(()=>data.value?combination(data.value,focus.value,turn.value,favorites.value):[])
const feature = computed(()=>current.value ? current.value.ids : suggested.value)
const issues = computed(()=>entries.value.filter(e=>e.day>=today.value && (['plan','order'].includes(e.kind)||e.kind==='institution'&&data.value?.pending.length)
  && e.ids.some(id=>!data.value!.allowed.includes(id))))
const recipes = computed(()=>data.value?.recipes.filter(r=>
  (group.value==='全部' || category(r)===group.value || (group.value==='收藏' && favorites.value.includes(r.dish)))
  && [r.name,...r.ingredients,...r.tags].join(' ').includes(query.value.trim())) || [])
const order = computed(()=>plans.value.find(e=>e.kind==='order' || e.kind==='institution'))
const booking = computed(()=>['送餐到家','社区就餐'].includes(scene.value))
const total = computed(()=>chosen.value.length*6+(scene.value==='送餐到家'?3:0))
const week = computed(()=>Array.from({length:7},(_,i)=>offset(day.value,i-3)))
const simple = ref(localStorage.getItem('daily-simple')==='true')
const draftEntries = shallowRef<Entry[]>([])
const revision = (kind:string)=>draftEntries.value.find(e=>e.day===day.value && e.meal===meal.value && e.kind===kind)?.revision || 0
function toggleSimple() {
  simple.value=!simple.value
  localStorage.setItem('daily-simple',String(simple.value))
  navigate('首页')
}
let timer:number, refreshTimer:number, abortVoice:(()=>void)|undefined
function notify(msg:string) {
  notice.value=msg
  clearTimeout(timer)
  timer=window.setTimeout(()=>notice.value='',4000)
}
function toggleLarge() {
  large.value=!large.value
  localStorage.setItem('daily-large',String(large.value))
}
function close() {
  modal.value=''; abortVoice?.(); stopSpeech(); speaking.value=false
  if(page.value==='首页') day.value=today.value
}
function resetFilter() { group.value='全部'; query.value='' }
function navigate(tab:string) {
  close()
  page.value=tab
  day.value=today.value
  resetFilter()
  window.scrollTo(0,0)
}
async function load(a=actor.value,p=person.value) {
  if(busy.value) return
  busy.value=true
  try {
    const result=await request<Dashboard>(`/daily?actor=${a}&person=${p}`)
    const first=!data.value
    const changed=first || a!==actor.value || p!==person.value
    const local:number[]=JSON.parse(localStorage.getItem(`favorites-${a}`)||'[]')
    if(a>0 && a===p) {
      const state=await getState({resident:a,role:'elder',meal:'lunch',date:result.today})
      favorites.value=[...new Set([...local,...state.favorites])]
      localStorage.setItem('kangning-resident',String(a))
    } else favorites.value=local
    data.value=result
    actor.value=a
    person.value=p
    localStorage.setItem('daily-actor',String(a))
    if(changed) {
      chosen.value=[]; detail.value=undefined; actual.value=''; turn.value=0
      address.value='春晖苑 1 号楼'
      navigate(first?props.start:'首页')
      if(first && page.value==='三餐' && props.calendarDay) day.value=props.calendarDay
    } else if(page.value==='首页' && !modal.value) day.value=result.today
  } catch(e) {
    notify(errorMessage(e))
    if(p!==a) { data.value=undefined; close(); person.value=a }
  } finally { busy.value=false }
}
async function save(kind:string, body:Record<string,unknown>={}, msg='已保存') {
  if(busy.value) return
  busy.value=true
  try {
    await postAction('/daily',{actor:actor.value,person:person.value,kind,day:day.value,meal:meal.value,
      revision:revision(kind==='cancel'?'order':kind==='clear'?'plan':kind),...body})
    close()
    notify(msg)
    if(page.value==='首页') day.value=today.value
  } catch(e) { notify(errorMessage(e)); close() }
  finally { busy.value=false; await load() }
}
function openMeal(m:Meal,d=day.value) {
  draftEntries.value=data.value!.entries
  day.value=d; meal.value=m
  modal.value=slot(m).length || d<today.value?'本餐详情':'安排一餐'
}
function arrange(m:Meal,d=day.value,ids?:number[]) {
  draftEntries.value=data.value!.entries
  day.value=d; meal.value=m
  chosen.value=[...(ids || plans.value.find(e=>e.kind==='plan')?.ids || combination(data.value!,m,turn.value,favorites.value))]
    .filter(id=>data.value!.allowed.includes(id))
  modal.value='安排一餐'
}
function startScene(value:string) {
  scene.value=value
  if(!chosen.value.length) chosen.value=combination(data.value!,meal.value,turn.value,favorites.value)
  modal.value='确认搭配'
}
function selectDish(id:number) {
  if(chosen.value.includes(id)) return
  if(swap.value>=0) chosen.value.splice(swap.value,1,id)
  else if(chosen.value.length<8) chosen.value.push(id)
  else return notify('每餐最多选择八道菜')
  modal.value='确认搭配'
}
function record() {
  draftEntries.value=data.value!.entries
  const e=main(meal.value)
  actual.value=e?.kind==='record'?e.text:names(e?.ids||[])
  portion.value=e?.portion || '全部'
  modal.value='记一餐'
}
function institution(m:Meal=meal.value, d=day.value, view='menu') {
  if(!self.value || home.value) return
  emit('service',`/?work&role=elder&who=${person.value}&meal=${m}&date=${d}&view=${view}`)
}
function editLink(l:Link) {
  other.value=l.helper; rights.value=[...l.scopes]; modal.value='管理授权'
}
async function favorite(id:number) {
  if(busy.value) return
  if(actor.value>0 && self.value) {
    busy.value=true
    try {
      await postAction('/favorite',{role:'elder',resident:actor.value,dish:id,active:!favorites.value.includes(id)})
      favorites.value=favorites.value.includes(id)?favorites.value.filter(v=>v!==id):[...favorites.value,id]
      const key=`favorites-${actor.value}`
      localStorage.setItem(key,JSON.stringify(JSON.parse(localStorage.getItem(key)||'[]').filter((v:number)=>v!==id)))
    } catch(e) { notify(errorMessage(e)) }
    finally { busy.value=false }
    return
  }
  favorites.value=favorites.value.includes(id)?favorites.value.filter(v=>v!==id):[...favorites.value,id]
  localStorage.setItem(`favorites-${actor.value}`,JSON.stringify(favorites.value))
}
function listen() {
  abortVoice?.()
  abortVoice=voiceInput(text=>{if(modal.value==='记一餐') actual.value=text; else query.value=text},notify,()=>{})
}
function read() {
  if(speaking.value) { stopSpeech(); speaking.value=false; return }
  speaking.value=speak(document.querySelector<HTMLElement>('.sheet-body, .daily main')?.innerText || '',{
    rate:.88,onEnd:()=>speaking.value=false,onError:msg=>{speaking.value=false;notify(msg)}
  })
  if(!speaking.value) notify('当前设备暂时无法朗读')
}
function refresh() {
  if(!document.hidden && (!modal.value || !self.value || ['订餐订单','本餐详情','饮食限制记录'].includes(modal.value))) load()
}
onMounted(()=>{
  load()
  refreshTimer=window.setInterval(refresh,60000)
  window.addEventListener('focus',refresh)
})
onBeforeUnmount(()=>{clearInterval(refreshTimer);clearTimeout(timer);close();window.removeEventListener('focus',refresh)})
</script>

<template>
  <div class="daily" :class="{big:large}">
    <header class="daybar"><div class="bound">
      <button class="wordmark" @click="navigate('首页')"><img src="/art/mark.svg" alt="">膳知</button>
      <DailyNav :active="page" @navigate="navigate"/>
      <div class="tools">
        <button :aria-pressed="large" @click="toggleLarge"><Type/>大字</button>
        <button @click="read"><component :is="speaking?VolumeX:Volume2"/>{{speaking?'停止':'朗读'}}</button>
        <button class="avatarBtn" aria-label="切换演示身份" @click="modal='切换演示身份'">{{ data?.people[actor]?.[0] }}</button>
      </div>
    </div></header>
    <main class="bound" v-if="data">
      <div v-if="!self" class="assist">正在协助 {{name}} <button @click="load(actor,actor)">返回本人</button></div>
      <div v-if="issues.length" class="risk">
        <button @click="openMeal(issues[0].meal,issues[0].day)">有 {{issues.length}} 项安排与当前限制冲突，查看并处理 <ChevronRight/></button>
      </div>
      <div class="greeting">
        <h1>{{page==='首页'?`${greeting}，${self?name:data.people[actor]}`:page==='三餐'?'三餐日历':page==='家人'?'家人协助':page==='我的'?name:'家常菜谱'}}</h1>
        <div v-if="page==='首页'" class="inline shortcuts">
          <button @click="navigate('三餐')"><CalendarDays/>{{label(today)}}</button>
          <template v-if="self">
            <button @click="modal='切换演示身份'"><component :is="home?House:Building2"/>{{home?'居家':'院内'}} · {{name}}</button>
            <button class="soft" @click="modal='全部功能'"><LayoutGrid/>全部功能</button>
          </template>
        </div>
        <button v-if="page==='家人'" class="strong" @click="other=0;relation='其他亲属';modal='申请协助'"><Plus/>添加家人</button>
        <button v-if="page==='三餐'" @click="day=today">回到今天</button>
      </div>
      <div v-if="page==='首页' || page==='三餐'" :class="page==='首页'?'overview':'calendar'">
        <section v-if="page==='首页'" class="feature">
          <div v-if="feature.length" class="foodphoto" :class="{single:feature.length===1}">
            <img v-for="id in feature.slice(0,3)" :key="id" :src="dish(id).image" :alt="dish(id).name">
          </div>
          <img v-else class="fallback" src="/art/mark.svg" alt="">
          <div class="featureText">
            <div class="inline between">
              <b><Utensils/>{{nextMeal?'今日':'明日'}}{{mealNames[focus]}}{{current?' · '+status(current):home?'推荐':'安排'}}</b>
              <button v-if="!current && feature.length" @click="turn++"><RefreshCw/>换一组</button>
            </div>
            <h2>{{names(feature) || current?.text || '查看院内用餐安排'}}</h2>
            <div class="inline">
              <button v-if="current" class="strong" @click="openMeal(focus,focusDay)">查看{{mealNames[focus]}}<ArrowRight/></button>
              <button v-else class="strong" @click="arrange(focus,focusDay,feature)">安排{{mealNames[focus]}}<ArrowRight/></button>
              <button v-if="feature.length" @click="detail=dish(feature[0]);modal='菜谱详情'"><BookOpen/>看做法</button>
            </div>
          </div>
        </section>
        <section class="timeline">
          <div v-if="page==='首页'" class="inline between"><h2>今日三餐</h2><button @click="navigate('三餐');day=offset(today,1)">看明天<ChevronRight/></button></div>
          <template v-else>
            <div class="inline between"><button aria-label="前一天" :disabled="day<=offset(today,-365)" @click="day=offset(day,-1)"><ChevronLeft/></button>
              <input type="date" aria-label="选择日期" v-model="day" :min="offset(today,-365)" :max="offset(today,7)" @change="day=day||today">
              <button aria-label="后一天" :disabled="day>=offset(today,7)" @click="day=offset(day,1)"><ChevronRight/></button></div>
            <div class="week"><button v-for="d in week" :key="d" :aria-pressed="d===day" :disabled="d>offset(today,7)||d<offset(today,-365)" @click="day=d">
              {{d===today?'今天':label(d).slice(-1)}}<b>{{Number(d.slice(-2))}}</b>
            </button></div>
          </template>
          <button class="mealRow" v-for="(m,i) in meals" :key="m" @click="main(m)||day<today?openMeal(m):arrange(m)">
            <span class="mealIcon" :class="m"><component :is="icons[i]"/></span>
            <span class="mealCopy"><b>{{mealNames[m]}} <small>{{main(m)?.scene}}</small></b>
              <span>{{!main(m)&&day<today?'暂无记录':description(main(m))}}</span>
              <small v-if="main(m)?.actor && main(m)?.actor!==person">{{data.people[main(m)!.actor]}} 协助</small>
            </span>
            <strong>{{main(m)?status(main(m)):day<today?'补记':'去安排'}}</strong><ChevronRight/>
          </button>
          <div class="inline" v-if="day<=today && can('record')">
            <button class="soft" @click="meal=focus;modal='选择记录餐次'"><NotebookPen/>记一餐</button>
            <button v-if="page==='首页'" @click="navigate('三餐')"><CalendarDays/>三餐日历</button>
          </div>
        </section>
      </div>
      <section class="quick" v-if="page==='首页'">
        <template v-if="home && !simple">
          <button v-for="[text,icon] in ([['自己做饭',ChefHat],['送餐到家',Bike],['社区就餐',Store]] as const)" :key="text"
            @click="arrange(focus,focusDay); if((text==='自己做饭'?can('plan'):can('order')&&!order)) startScene(text==='自己做饭'?'自做':text)">
            <component :is="icon"/>{{text}}<ChevronRight/>
          </button>
        </template>
        <button v-else-if="!home&&self" @click="institution('lunch',offset(today,1))"><Building2/>明日院内选餐<ChevronRight/></button>
        <template v-if="home&&self">
          <button @click="knowledge()"><BookOpen/>健康知识<ChevronRight/></button>
          <button @click="askHome"><Bot/>问膳知 AI<ChevronRight/></button>
        </template>
        <template v-else-if="!home&&self&&!simple">
          <button @click="institution('lunch',today,'health')"><BookOpen/>健康知识<ChevronRight/></button>
          <button @click="institution('lunch',offset(today,1),'menu&assistant=1')"><Bot/>问膳知 AI<ChevronRight/></button>
        </template>
        <button @click="navigate('家人')"><UsersRound/>家人协助<ChevronRight/></button>
      </section>
      <div v-if="page==='首页'&&self&&!simple" class="partners">
        <button @click="modal='订餐订单'"><ClipboardList/>订单进度<ChevronRight/></button>
        <button @click="signIn"><CircleUserRound/>登录膳知<ChevronRight/></button>
      </div>
      <template v-if="page==='菜谱'||(page==='首页'&&!simple&&data.allowed.length)">
        <div v-if="page==='首页'" class="inline between"><h2>家常菜谱</h2><button @click="navigate('菜谱')">全部菜谱<ChevronRight/></button></div>
        <template v-else>
          <div class="find"><Search/><input v-model="query" placeholder="搜索菜名、食材或口味" aria-label="搜索菜谱"><button @click="listen" title="语音搜索"><Mic/></button></div>
          <div class="chips"><button v-for="g in categories" :key="g" :aria-pressed="group===g" @click="group=g">{{g}}</button></div>
        </template>
        <div class="recipes">
          <button v-for="r in (page==='首页'?recipes.filter(r=>data!.allowed.includes(r.dish)&&!feature.includes(r.dish)).slice(0,4):recipes)" :key="r.dish" @click="detail=r;modal='菜谱详情'">
            <img :src="r.image" :alt="r.name" loading="lazy"><b>{{r.name}}</b>
            <small><Clock3/>{{r.prep_minutes}} 分钟 · {{data.allowed.includes(r.dish)?category(r):'仅供查阅'}}</small>
          </button>
        </div>
        <p v-if="!recipes.length">暂无符合条件的菜谱 <button @click="resetFilter">查看全部</button></p>
      </template>
      <section v-if="page==='家人'" class="list">
        <h2>我在帮谁</h2>
        <div v-for="l in data.links.filter(l=>l.helper===actor)" :key="l.owner" class="item">
          <h3>{{data.people[l.owner]}} · {{l.owner<0?'居家':'院内'}}</h3>
          <p>{{l.status==='active'?'已授权 · 查看三餐 '+l.scopes.map(s=>scopes[s]).join('、'):l.status==='pending'?'等待本人确认':'授权已结束'}}</p>
          <button v-if="l.status==='active'" class="strong" @click="load(actor,l.owner)">协助{{data.people[l.owner]}}<ArrowRight/></button>
          <button v-if="l.status!=='revoked'&&self" @click="other=l.owner;modal='确认解除关联'">{{l.status==='pending'?'撤回申请':'解除关联'}}</button>
        </div>
        <p v-if="!data.links.some(l=>l.helper===actor)">暂未关联家人</p>
        <h2>谁在帮我</h2>
        <div class="item" v-for="l in data.links.filter(l=>l.owner===actor && l.status!=='revoked')" :key="l.helper">
          <h3>{{data.people[l.helper]}} · {{l.relation}}</h3>
          <button @click="editLink(l)">{{l.status==='pending'?'处理申请':'管理授权'}}<ChevronRight/></button>
        </div>
        <p v-if="!data.links.some(l=>l.owner===actor&&l.status!=='revoked')">暂无协助人</p>
        <button @click="modal='切换演示身份'">切换演示身份<ChevronRight/></button>
      </section>
      <section v-if="page==='我的'" class="list">
        <h2>{{home?'居家生活':'院内生活'}} · {{self?'本人':'协助中'}}</h2>
        <button @click="modal='订餐订单'"><Utensils/>订餐订单<ChevronRight/></button>
        <button @click="navigate('菜谱');group='收藏'"><Heart/>我的收藏<ChevronRight/></button>
        <button @click="navigate('家人')"><UsersRound/>家人协助<ChevronRight/></button>
        <button :aria-pressed="simple" @click="toggleSimple"><House/>{{simple?'恢复完整首页':'使用简洁首页'}}</button>
        <h2>饮食限制</h2>
        <p>过敏信息 · {{data.allergies.join('、')||'未填写'}}</p>
        <p>饮食禁忌 · {{data.taboos.join('、')||'未填写'}}</p>
        <p v-if="data.pending.length">待护理核实 · {{data.pending.join('、')}}</p>
        <button @click="modal='饮食限制记录'"><ClipboardList/>补充与审核记录<ChevronRight/></button>
        <button v-if="can('limit')" @click="limit='';modal='补充饮食限制'"><ShieldCheck/>补充过敏与禁忌</button>
        <button v-if="!home&&self" @click="institution('lunch',offset(today,1))"><Building2/>院内选餐与护理服务<ChevronRight/></button>
        <button @click="modal='切换演示身份'"><CircleUserRound/>切换演示身份</button>
        <button v-if="self" @click="modal='全部功能'"><LayoutGrid/>全部功能<ChevronRight/></button>
        <button v-if="self" @click="signIn"><CircleUserRound/>登录膳知<ChevronRight/></button>
      </section>
      <footer>膳知 · 本地演示　<a href="/credits/photos" target="_blank">图片来源</a></footer>
    </main>
    <main class="bound" v-else><button @click="load(actor,actor)">{{busy?'正在准备三餐…':'重新加载'}}</button></main>
    <Sheet v-if="modal && data" :title="modal" :subtitle="['安排一餐','本餐详情','确认搭配','记一餐','挑选菜品'].includes(modal)?title:''" @close="close">
      <div class="daily forms" :class="{big:large}">
        <template v-if="modal==='确认解除关联'">
          <p>结束与{{data.people[other]}}的协助关系后，将无法再查看或修改对方的三餐。</p>
          <button class="strong" @click="save('leave',{person:other},'关联已解除')">确认解除关联</button>
        </template>
        <template v-if="modal==='饮食限制记录'">
          <h3>{{name}}</h3>
          <template v-if="home">
            <p v-for="e in entries.filter(e=>e.kind==='limit')" :key="e.meal">{{e.limit_type}} · {{e.text}} · 已生效<br>{{data.people[e.actor]}} · {{e.updated?.slice(0,10)}}</p>
            <p v-if="!entries.some(e=>e.kind==='limit')">暂无补充记录</p>
          </template>
          <template v-else>
            <p v-for="(r,i) in data.reviews" :key="i">{{r.value}} · {{r.status==='accepted'?'已通过':r.status==='rejected'?'未通过':'待核实'}}<br>{{r.author}} · {{r.time?.slice(0,10)}}</p>
            <p v-if="!data.reviews.length">暂无审核记录</p>
          </template>
        </template>
        <template v-if="modal==='健康知识'">
          <div class="find"><Search/><input v-model="keywords" placeholder="搜索文章或主题" aria-label="搜索健康知识"></div>
          <div class="chips"><button v-for="filter in ['全部','已点赞','已收藏']" :key="filter" :aria-pressed="markFilter===filter" @click="markFilter=filter">{{filter}}</button></div>
          <button class="homeArticle" v-for="a in matches" :key="a.id" @click="knowledge(a.id)">
            <b>{{a.title}}</b><small>{{a.category_label}} · {{a.read_minutes}} 分钟</small>
          </button>
          <p v-if="!matches.length">未找到相关文章</p>
        </template>
        <template v-if="modal==='阅读文章'&&reading">
          <div class="inline between"><button @click="knowledge()"><ChevronLeft/>健康知识</button>
            <button @click="read"><Volume2/>{{speaking?'停止':'朗读'}}</button></div>
          <h2>{{reading.title}}</h2>
          <div class="chips">
            <button :aria-pressed="reading.liked" @click="mark('like')"><Heart/>{{reading.liked?'已点赞':'点赞'}}</button>
            <button :aria-pressed="reading.favorite" @click="mark('article')"><BookOpen/>{{reading.favorite?'已收藏':'收藏文章'}}</button>
          </div>
          <small>{{reading.source}} · {{reading.read_minutes}} 分钟</small>
          <template v-for="(block,i) in reading.blocks" :key="i">
            <h3 v-if="block.type==='h'">{{block.text}}</h3>
            <ul v-else-if="block.type==='list'"><li v-for="line in block.items" :key="line">{{line}}</li></ul>
            <p v-else>{{block.text}}</p>
          </template>
          <small>{{reading.disclaimer}}</small>
        </template>
        <template v-if="modal==='全部功能' && self">
          <button class="soft" @click="signIn"><CircleUserRound/>登录膳知<ChevronRight/></button>
          <template v-if="home">
            <h3>居家服务 · {{name}}</h3>
            <div class="serviceLinks">
              <button class="soft" @click="knowledge()"><BookOpen/>健康知识</button>
              <button class="soft" @click="askHome"><Bot/>问膳知 AI</button>
            </div>
          </template>
          <h3>院内服务 · {{data.people[resident]}}</h3>
          <small v-if="home">进入院内服务将切换为{{data.people[resident]}}的演示身份。居家记录单独保留。</small>
          <div class="serviceLinks">
            <a v-for="[title,icon,view] in services" :key="view" :href="`/?work&role=elder&who=${resident}&view=${view}`" @click.prevent="emit('service',`/?work&role=elder&who=${resident}&view=${view}`)">
              <component :is="icon"/>{{home&&['健康知识','问膳知 AI'].includes(title)?'院内 · ':''}}{{title}}
            </a>
          </div>
          <h3>角色工作台 · 本地演示</h3>
          <div class="serviceLinks">
            <a v-for="[role,icon] in workspaces" :key="role" :href="`/?work&role=${role}&who=${resident}`" @click.prevent="emit('service',`/?work&role=${role}&who=${resident}`)">
              <component :is="icon"/>{{roleNames[role]}}
            </a>
          </div>
        </template>
        <template v-if="modal==='切换演示身份'||modal==='申请协助'">
          <p>本地演示，身份切换无需登录。仅使用示例资料。</p>
          <button v-for="(n,id) in data.people" :key="id" v-show="modal==='切换演示身份'||Number(id)!==actor"
            :aria-pressed="Number(id)===(modal==='申请协助'?other:actor)" @click="modal==='申请协助'?other=Number(id):load(Number(id),Number(id)).then(close)">
            {{n}} · {{Number(id)>0?'院内':Number(id)===-1?'中年 · 居家':'长者 · 居家'}}
          </button>
          <label v-if="modal==='申请协助' && other">我是对方的<select v-model="relation"><option v-for="r in ['子女','配偶','父母','其他亲属']" :key="r">{{r}}</option></select></label>
          <button v-if="modal==='申请协助' && other" class="strong" @click="save('invite',{person:other,relation},'申请已发送，等待本人确认')">申请协助{{data.people[other]}}</button>
        </template>
        <template v-if="modal==='管理授权'">
          <h3>允许{{data.people[other]}}查看三餐、订单和饮食限制</h3>
          <label v-for="(text,key) in scopes" :key="key" v-show="actor<0||['plan','record','limit'].includes(key)">
            <input type="checkbox" v-model="rights" :value="key">{{text}}
          </label>
          <button class="strong" @click="save('grant',{person:other,scopes:rights},'授权已更新')">确认授权</button>
          <button @click="save('revoke',{person:other},'授权已结束')">拒绝或撤销授权</button>
        </template>
        <template v-if="modal==='补充饮食限制'">
          <p>{{name}} · {{home?'新增后立即影响推荐和订餐':'提交护理核实，审核期间暂停相关菜品推荐'}}</p>
          <select v-model="limitType" @change="limit=''"><option>过敏</option><option>禁忌</option></select>
          <select v-model="limit"><option value="">请选择</option><option v-for="item in limitType==='过敏'?data.allergens:data.options" :key="item">{{item}}</option></select>
          <button class="strong" :disabled="!limit" @click="save('limit',{limit_type:limitType,text:limit})">确认补充</button>
        </template>
        <button v-if="modal==='订餐订单'||(modal==='本餐详情'&&order)" :disabled="busy" @click="load()">
          <RefreshCw/>{{busy?'更新中…':'刷新进度'}}
        </button>
        <template v-if="modal==='订餐订单'">
          <button v-for="e in entries.filter(e=>['institution','order'].includes(e.kind))" :key="e.day+e.meal" @click="openMeal(e.meal,e.day)">
            {{e.day}} {{mealNames[e.meal]}} · {{e.scene}} · {{status(e)}}<ChevronRight/>
          </button>
          <p v-if="!entries.some(e=>['institution','order'].includes(e.kind))">暂无订单</p>
        </template>
        <template v-if="modal==='本餐详情'">
          <article v-for="e in plans" :key="e.kind">
            <h3>{{status(e)}}　{{e.scene}}</h3>
            <p>{{description(e)}}</p>
            <small v-if="e.actor">{{data.people[e.actor]}}{{e.actor===person?'本人':'协助'}}</small>
            <template v-if="e.kind==='order'">
              <p>{{e.provider || '邻里暖心助餐中心'}} · {{e.text}} · 合计 ¥{{e.total}}</p>
              <b v-if="e.code&&e.status!=='已取餐'">取餐码　{{e.code}}</b>
              <p>更新于 {{e.updated?.slice(0,16).replace('T',' ')}} · 本地模拟</p>
              <button v-if="can('cancel')&&day>=today&&(!e.status||e.status==='已预订')" @click="modal='确认取消预订'">取消预订</button>
            </template>
            <button v-if="e.kind==='institution'&&self&&day>=offset(today,-2)" @click="institution(meal,day,'orders')">院内餐单与反馈</button>
            <button v-if="e.kind==='plan'&&can('plan')&&day>=today" @click="modal='确认清除计划'">清除计划</button>
          </article>
          <button v-if="day>=today&&(can('plan')||(!order&&can('order')))" class="soft" @click="arrange(meal)">调整安排</button>
          <button v-if="day<=today&&can('record')" class="strong" @click="record">记录实际饮食</button>
          <p v-if="!plans.length">这顿饭还没有记录</p>
        </template>
        <button v-if="modal==='确认取消预订'||modal==='确认清除计划'" class="strong" @click="save(modal==='确认取消预订'?'cancel':'clear',{},'已更新安排')">{{title}} · {{modal}}</button>
        <template v-if="modal==='安排一餐'">
          <button v-if="!home&&self" class="strong" @click="institution()"><Building2/>院内选餐</button>
          <button v-if="can('plan') && data.allowed.length" @click="startScene('自做')"><ChefHat/>自行安排</button>
          <template v-if="home&&can('order')&&!order">
            <button @click="startScene('送餐到家')"><Bike/>送餐到家 · 演示</button>
            <button @click="startScene('社区就餐')"><Store/>社区就餐 · 演示</button>
          </template>
          <p v-if="!home&&!data.allowed.length">本餐请通过院内护理流程安排。</p>
          <p v-if="!self&&!can('plan')&&!can('order')">尚未获得安排权限</p>
          <button v-if="day<=today&&can('record')" @click="record"><NotebookPen/>记录实际饮食</button>
        </template>
        <template v-if="modal==='确认搭配'">
          <div class="chips" v-if="!booking"><button v-for="v in ['自做','家人做','外出']" :key="v" :aria-pressed="scene===v" @click="scene=v">{{v}}</button></div>
          <template v-else>
            <h3>{{scene}} · 模拟服务</h3>
            <label>助餐机构<select v-model="provider"><option v-for="(_,key) in data.providers" :key="key">{{key}}</option></select></label>
            <p>每道 ¥6，{{scene==='送餐到家'?'配送费 ¥3':data.providers[provider]+'到店用餐'}}。接单前可取消。不扣款，无实际供餐。</p>
            <select v-if="scene==='送餐到家'" v-model="address" aria-label="演示地址"><option>春晖苑 1 号楼</option><option>幸福里 2 号楼</option></select>
          </template>
          <div v-for="(id,i) in chosen" :key="id" class="pick">
            <img :src="dish(id).image" alt=""><b>{{dish(id).name}}</b>
            <button @click="swap=i;modal='挑选菜品'">换一道</button><button @click="chosen.splice(i,1)">移除</button>
          </div>
          <button v-if="chosen.length<8" @click="swap=-1;modal='挑选菜品'"><Plus/>添加菜品</button>
          <button @click="modal='安排一餐'">更换用餐方式</button>
          <button class="strong" :disabled="!chosen.length||busy" @click="save(booking?'order':'plan',{ids:chosen,scene,provider,text:scene==='送餐到家'?address:''},booking?'已模拟预订':'已保存膳食计划')">{{booking?`确认模拟预订 ¥${total}`:'保存膳食计划'}}</button>
        </template>
        <template v-if="modal==='挑选菜品'">
          <button @click="modal='确认搭配'"><ChevronLeft/>返回搭配</button>
          <template v-for="g in categories.slice(1,-1)" :key="g">
            <h3>{{g}}</h3>
            <button class="pick" v-for="r in data.recipes.filter(r=>category(r)===g&&data!.allowed.includes(r.dish))" :key="r.dish" :disabled="chosen.includes(r.dish)" @click="selectDish(r.dish)"><img :src="r.image" alt="">{{r.name}}<Check v-if="chosen.includes(r.dish)"/></button>
          </template>
        </template>
        <template v-if="modal==='选择记录餐次'||modal==='加入计划'">
          <input v-if="modal==='加入计划'" type="date" v-model="day" :min="today" :max="offset(today,7)" aria-label="计划日期">
          <button v-for="m in meals" :key="m" :disabled="!day" @click="meal=m; if(modal==='加入计划'&&detail){arrange(m,day,[...new Set([...(slot(m).find(e=>e.kind==='plan')?.ids||[]),detail.dish])]);startScene('自做')}else record()">
            {{mealNames[m]}} · {{status(main(m))}}
          </button>
        </template>
        <template v-if="modal==='记一餐'">
          <div class="find" v-if="portion!=='没吃'"><input v-model="actual" placeholder="实际吃了什么" maxlength="100"><button title="语音录入" @click="listen"><Mic/></button></div>
          <div class="chips"><button v-for="v in ['全部','大半','一半','少量','没吃','不确定']" :key="v" :aria-pressed="portion===v" @click="portion=v">{{v}}</button></div>
          <button class="strong" :disabled="busy||(!actual.trim()&&portion!=='没吃')" @click="save('record',{text:actual,portion},'已记录实际饮食')">确认记录</button>
        </template>
        <template v-if="modal==='菜谱详情'&&detail">
          <img class="recipeCover" :src="detail.image" :alt="detail.name">
          <div class="inline between"><h2>{{detail.name}}</h2><button @click="favorite(detail.dish)"><Heart :fill="favorites.includes(detail.dish)?'currentColor':'none'"/>收藏</button></div>
          <p>{{detail.ingredients.join('、')}}</p>
          <p v-if="detail.allergens.length">含{{detail.allergens.join('、')}}</p>
          <p v-for="step in detail.steps.slice(1,home?2:undefined)" :key="step">{{step}}</p>
          <button v-if="can('plan')&&data.allowed.includes(detail.dish)" class="strong" @click="day=focusDay;modal='加入计划'">加入计划</button>
          <p v-else>仅供查阅，请核对饮食限制和安排权限。</p>
        </template>
      </div>
    </Sheet>
    <div v-if="notice" role="status" class="dayNotice">{{notice}}</div>
  </div>
  <AssistantPanel v-if="data&&home&&self" :key="actor" ref="assistantPanel" inline-only
    :ctx="homeContext" :notify="notify" :speak="speakReply" @reference="openReference"/>
</template>
