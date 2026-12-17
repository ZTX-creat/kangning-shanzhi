<script setup lang="js">
import {computed,ref,onMounted,onUnmounted,nextTick,watch} from 'vue'
import {mealAlert} from '../lib/companionDay'
import MealDeck from './MealDeck.vue'
import {Sunrise,Sun,Moon,CalendarDays,ChefHat,Store,Bike,Bot,BookOpen,ChevronLeft,ChevronRight,NotebookPen,ArrowRight,LayoutGrid,RefreshCw,Utensils,Building2,Search,Mic,X,Plus,Trash2,HeartPulse,ClipboardList} from 'lucide-vue-next'
import {offset,label} from '../lib/daily'
import {voiceInput,speak} from '../lib/speech'
const props=defineProps(['data','forms','large','voiceAction','familyFirst'])
defineEmits(['help','plan'])
const s=computed(()=>props.data)
const person=computed(()=>s.value.people.find(p=>p.id===s.value.id))
const home=s.value.page==='home', elderHome=home&&s.value.senior
const menu=s.value.page==='menu'||(elderHome&&(s.value.bound||s.value.serviceHome)), records=s.value.page==='records'
const calendar=s.value.page==='calendar', picker=!home&&(menu||s.value.page==='recipes')
const icons=[Sunrise,Sun,Moon]
const nutrients={energy_kcal:['能量','千卡'],protein_g:['蛋白质','克'],fat_g:['脂肪','克'],carb_g:['碳水','克'],sodium_mg:['钠','毫克']}
const feelings={like:'喜欢',normal:'一般',dislike:'不喜欢'}
const slot=ref(s.value.askMeal), turn=ref(0), group=ref(''), q=ref(''), busy=ref(false), error=ref('')
const simple=ref(localStorage.getItem('daily-simple')==='true')
const browse=ref(!s.value.manual&&(s.value.senior||simple.value))
const now=ref(Date.now())
const timer=menu||elderHome?setInterval(()=>now.value=Date.now(),1000):null
onUnmounted(()=>clearInterval(timer))
const row=computed(()=>s.value.rows.find(r=>r.key===slot.value))
const currentMenu=computed(()=>s.value.menus.find(m=>m.meal_type===slot.value))
const recipes=ref(null),loading=ref(false),editing=ref(false),deckRef=ref()
const list=computed(()=>menu?currentMenu.value?.items||[]:recipes.value??s.value.catalog)
const open=m=>m?.open&&Date.parse(m.deadline)>now.value
const canPick=computed(()=>s.value.day>=s.value.today&&(!menu||open(currentMenu.value))&&!s.value.warning)
const nextMeal=computed(()=>s.value.rows.find(r=>s.value.menus.some(m=>m.meal_type===r.key&&open(m)&&m.items.length)&&!r.order))
const deck=computed(()=>browse.value&&canPick.value&&list.value.length>0)
const arrangement=computed(()=>row.value.ordered||row.value.planned)
const served=computed(()=>row.value.ordered?.fulfillment)
const needsCheck=computed(()=>!!(s.value.warning||row.value.ordered?.hold||arrangement.value?.items.some(i=>i.eligible===false)))
const pickup=computed(()=>!needsCheck.value&&!row.value.actual&&served.value?.mode!=='delivery'&&served.value?.status!=='completed'&&row.value.ordered?.supplier_info?.pickup_code)
const serviceLine=computed(()=>[row.value.ordered?.serve_at?.slice(11,16),served.value?.institution,
  served.value&&({delivery:'送餐到家',community:'社区就餐'}[served.value.mode]||'院内用餐'),served.value?.address].filter(Boolean).join(' · '))
const summary=computed(()=>{
  const r=row.value
  if(r.ordered?.hold)return '供餐已暂停，请联系护理人员核对。'
  if(needsCheck.value)return '这餐需要重新核对，请联系工作人员。'
  if(r.actual)return '已记录本餐情况'
  if(!r.ordered)return '已保存计划，还没有下单。'
  if(served.value?.status==='completed')return (r.ordered.family_name?`家人${r.ordered.family_name}已帮您订好${r.label}，`:'')+'供餐已完成'
  if(served.value?.status==='delivering')return '正在配送，请留意送餐。'
  if(served.value?.status==='ready')return served.value.mode==='delivery'?'已备好，等待配送。':'餐食已备好，请前往领取。'
  return (r.ordered.family_name?`家人${r.ordered.family_name}已帮您订好`:'已订好')+r.label+'，不用重复订餐。'
})
const ctx=computed(()=>person.value.context)
const timeLeft=computed(()=>Math.ceil((Date.parse(currentMenu.value?.deadline)-now.value)/60000))
const complete=computed(()=>s.value.rows.every(r=>r.actual||r.order||r.plan))
const deadline=computed(()=>currentMenu.value?.deadline?.replace('T',' ').slice(currentMenu.value.deadline.startsWith(s.value.day)?11:5,16))
const phone=computed(()=>person.value.restaurant?.match(/[\d][\d -]{5,18}\d/)?.[0].replace(/\s/g,''))
const draftKey=computed(()=>`plate:${s.value.owner}:${s.value.id}:${s.value.day}:${slot.value}:${menu?ctx.value.institution_id:'home'}`)
const autonomous=ref(false),outside=ref(JSON.parse(localStorage.getItem('outside:'+s.value.owner)||'{}'))
const outsideKey=key=>[s.value.id,s.value.day,key].join('/')
function markOutside(value){
  outside.value=Object.fromEntries(Object.entries(outside.value).filter(([key])=>key.split('/')[1]>=s.value.today))
  outside.value[outsideKey(slot.value)]=value
  localStorage.setItem('outside:'+s.value.owner,JSON.stringify(outside.value))
}
const quick=ref(false),later=ref(false),changing=ref(false),contact=ref(false)
// Compare only the order being edited. Never replace a draft during a background check.
const conflict=ref(''),offline=ref(false)
let checking=false,watchTimer,disposed=false
const stamp=o=>JSON.stringify([o?.id,o?.revision,o?.hold,o?.special,o?.fulfillment?.status,o?.items?.map(i=>i.dish?.id??i.id)])
async function syncOrder(){
  if(disposed||document.hidden||checking||busy.value||!menu||!row.value||conflict.value)return
  const before=row.value,key=slot.value,day=s.value.day
  checking=true
  try{
    const orders=await props.forms.read(`/dining/orders/${s.value.id}?menu_date=${day}`)
    if(disposed||before!==row.value||busy.value||day!==s.value.day)return
    offline.value=false
    const fresh=orders.find(o=>o.meal_type===key&&o.status!=='cancelled')
    if(stamp(fresh)===stamp(before.ordered))return
    if(!editing.value&&!changing.value&&!quick.value&&!document.querySelector('dialog[open],.assistant-panel')&&elderHome){
      await props.forms.refresh()
    }else conflict.value=`${before.label}订单有变化，请先查看最新安排。您的选择还没有提交。`
  }catch{offline.value=true}
  finally{checking=false}
}
watch([slot,()=>s.value.rows],()=>{conflict.value=''})
async function reviewOrder(){
  modal.value?.close()
  changing.value=editing.value=quick.value=false
  if(!elderHome)return go('orders')
  await props.forms.refresh()
}
onMounted(()=>{
  if(!menu)return
  watchTimer=setInterval(syncOrder,12000)
  document.addEventListener('visibilitychange',syncOrder)
  window.addEventListener('online',syncOrder)
})
onUnmounted(()=>{
  disposed=true
  clearInterval(watchTimer)
  document.removeEventListener('visibilitychange',syncOrder)
  window.removeEventListener('online',syncOrder)
})
const feedback=[['全部吃完',1],['吃了一半',.5],['吃了一点',.25],['没有吃',0]]
const canChange=computed(()=>!row.value.actual&&!row.value.ordered?.hold&&!row.value.ordered?.special&&
  (!served.value||served.value.status==='submitted')&&canPick.value&&!!list.value.length&&!!row.value.order===menu)
function status(r){
  if(r.actual)return r.actual.items.every(i=>i.servings===0)?'没有吃':'已记录'
  if(r.ordered?.hold)return '已暂停'
  if(r.ordered?.special)return '特殊餐'
  if(r.order)return r.status==='已提交'?r.ordered.family_name?'家人已订':'已订好':r.status
  if(r.plan)return '有计划'
  if(outside.value[outsideKey(r.key)])return '自行安排'
  const m=s.value.menus.find(x=>x.meal_type===r.key)
  return !menu?'待安排':!m?'暂无菜单':!open(m)?'已截止':m.items.length?'待选择':'暂无可选'
}
function initial(){
  const r=s.value.rows.find(x=>x.key===slot.value)
  if(!menu)return
  const urgent=s.value.menus.filter(m=>!outside.value[outsideKey(m.meal_type)]&&open(m)&&m.items.length&&!s.value.rows.some(x=>x.key===m.meal_type&&(x.order||x.actual||x.plan)))
    .sort((a,b)=>Date.parse(a.deadline)-Date.parse(b.deadline))
  if(urgent.length&&(r?.order||r?.plan||!open(currentMenu.value)||!list.value.length||r?.actual||Date.parse(urgent[0].deadline)-now.value<=1800000))slot.value=urgent[0].meal_type
}
const alertMeal=computed(()=>mealAlert(s.value.rows,s.value.menus.filter(m=>!outside.value[outsideKey(m.meal_type)]),now.value))
const briefKey=`brief:${s.value.owner}:${s.value.id}`
const autoBrief=ref(localStorage.getItem(briefKey)==='yes')
watch(()=>alertMeal.value?.text,()=>{
  const alert=alertMeal.value
  if(!elderHome||!alert||!autoBrief.value||s.value.family||document.hidden||document.querySelector('dialog[open]')||window.speechSynthesis?.speaking)return
  const stamp=`${s.value.today}:${alert.slot}:${alert.text.includes('供餐')?'serve':'deadline'}`
  if(sessionStorage.getItem(briefKey+':alert')===stamp)return
  sessionStorage.setItem(briefKey+':alert',stamp)
  speak(alert.text)
})
function briefing(){
  const overview=s.value.rows.map(r=>`${r.label}${status(r)}`).join('，')
  const plate=deckRef.value?.describe()
  speak(`${person.value.name}，${s.value.greeting}。${overview}。`+(alertMeal.value?.text||'')+
    (plate?`给您搭配的${row.value.label}有${plate.names}，${plate.price}。看看喜欢吗？`:arrangement.value?[summary.value,row.value.order||row.value.plan,serviceLine.value].filter(Boolean).join('。'):''),{onError:m=>error.value=m})
}
function toggleBrief(){
  autoBrief.value=!autoBrief.value
  localStorage.setItem(briefKey,autoBrief.value?'yes':'no')
  if(autoBrief.value)briefing()
}
if(elderHome)initial()
let request=0
async function choose(key){
  if(busy.value)return
  const version=++request
  slot.value=key
  quick.value=later.value=changing.value=contact.value=editing.value=false
  error.value=''
  recipes.value=null
  loading.value=false
  if(!menu&&key!==s.value.askMeal){
    recipes.value=[]
    loading.value=true
    try{
      const result=await props.forms.read(`/personal/recommendations/${s.value.id}?plan_date=${s.value.day}&meal_type=${key}`)
      if(version===request){recipes.value=result.items;if(!result.items.length)error.value=result.message}
    }catch(e){if(version===request)error.value=e.message}
    finally{if(version===request)loading.value=false}
  }
}
function scene(cook){
  localStorage.setItem('cook:'+s.value.id,cook?'yes':'no')
  if(!cook&&!ctx.value.active)go('service')
  else props.forms.refresh()
}
function command(text){
  if(text.includes('今天吃什么')){
    speak(s.value.rows.map(r=>`${r.label}，${status(r)}，${r.record||r.order||r.plan||''}`).join('。'),{onError:alert})
  }else if(text.startsWith('帮我订')){
    const key={早:'breakfast',午:'lunch',晚:'dinner'}[text[3]]
    if(!menu&&!s.value.rows.find(r=>r.key===key)?.order)go(ctx.value.active?'menu':'service',s.value.day,key)
    else choose(key)
  }else if(text.includes('吃了一半')){
    if(arrangement.value&&!row.value.actual)estimate(feedback[1])
    else show('记一餐',slot.value)
  }else if(deckRef.value)deckRef.value.command(text)
  else props.forms.toast('请先选中要调整的餐次，已订餐食请点修改',true)
}
function prepareRecord(text){
  if(!elderHome||!arrangement.value||row.value.actual||s.value.day!==s.value.today)return
  const parts=text.split(/[，,、。；;]/).map(x=>x.trim()).filter(Boolean)
  const draft=new Map()
  const dishes=arrangement.value.items.map(i=>({...i,name:i.dish?.name||i.name}))
  for(const part of parts){
    const m=part.match(/^(.{1,16}?)(全吃完了?|吃完了?|吃光了?|吃了?一半|吃了?一点|没吃|没喝|喝了?一半|喝完了?)$/)
    if(!m)return
    const matches=dishes.filter(d=>d.name?.includes(m[1]))
    if(matches.length!==1||draft.has(matches[0].name))return
    const d=matches[0]
    const fraction=m[2].startsWith('没')?0:m[2].includes('一半')?.5:m[2].includes('一点')?.25:1
    draft.set(d.name,{name:d.name,dish_id:d.dish?.id||d.id,servings:Number(((d.qty??d.servings??1)*fraction).toFixed(2))})
  }
  if(!draft.size)return
  show('记一餐',slot.value)
  items.value=[...draft.values()]
  const missing=dishes.filter(d=>!draft.has(d.name)).map(d=>d.name)
  note.value='按口述估算'+(missing.length?'，未说明：'+missing.join('、'):'')
  return true
}
function photoRecord(text){
  if(!elderHome||row.value.actual||s.value.day!==s.value.today)return false
  const foods=text.split(/[，,、；;\n]/).map(v=>v.trim()).filter(Boolean)
  if(!foods.length||foods.length>20||foods.some(v=>v.length>50))return false
  show('记一餐',slot.value)
  items.value=foods.map(name=>({name,servings:1}))
  note.value='图片或手动输入 · 每项暂按一份估算，请核对实际食用份量'
  return true
}
function draftPortion(index){
  if(!elderHome||!arrangement.value||row.value.actual||s.value.day!==s.value.today||busy.value)return false
  estimate(feedback[index])
  return true
}
defineExpose({command,slot,deckRef,prepareRecord,photoRecord,choose,draftPortion,autoBrief})
function estimate([title,fraction]){
  show('记一餐',slot.value)
  items.value.forEach(i=>i.servings=Number((i.servings*fraction).toFixed(2)))
  note.value=`快速估算 · 按${row.value.order?'订单':'计划'}的${fraction*100}%计算 · ${title}`
}
const uncertain=ref(false)
async function verify(){
  if(busy.value)return
  busy.value=true
  try{
    const {id,day}=s.value
    const rows=await props.forms.read(menu?`/dining/orders/${id}?menu_date=${day}`:`/personal/plans/${id}?plan_date=${day}`)
    const found=rows.find(r=>r.meal_type===slot.value&&r.status!=='cancelled')
    const ids=found?.items.map(i=>i.dish?.id??i.id)||[]
    if(ids.length===selected.value.length&&ids.length&&selected.value.every(d=>ids.includes(d.id))&&!found.hold){
      sessionStorage.removeItem(draftKey.value)
      modal.value.close()
      props.forms.toast(menu?'已核实，已有相同菜品的订单':'已核实，计划已保存')
      changing.value=editing.value=false
      await props.forms.refresh()
    }else{
      error.value=found?'已有不同安排，请返回查看后再修改':'暂未查到这餐，请重新核对后提交'
      uncertain.value=!!found
      if(found&&menu)conflict.value='已有订单，请先查看最新安排。'
    }
  }catch{error.value='暂时无法核实，请联网后再查'}finally{busy.value=false}
}
function accept(dishes){
  if(!canPick.value)return
  proposed.value=dishes.map(d=>d.id)
  show(menu?'确认订餐':'保存计划',slot.value)
}
const groups=computed(()=>[...new Set(list.value.map(d=>d.category))])
const recommendedOnly=ref(false)
const recommended=computed(()=>list.value.filter(d=>d.recommended))
const filtered=computed(()=>list.value.filter(d=>(!recommendedOnly.value||d.recommended)&&(!group.value||group.value===d.category)&&
  [d.name,d.ingredients,...(d.reasons||[])].join(' ').includes(q.value.trim())))
const week=computed(()=>Array.from({length:7},(_,i)=>offset(s.value.day,i-3)))
const feature=computed(()=>{
  const pools=s.value.focus==='breakfast'?[['porridge','staple'],['egg','bean'],['vegetable']]:
    [['meat','egg','bean'],['vegetable'],['staple','porridge','soup']]
  const picks=pools.flatMap(types=>{
    const items=list.value.filter(d=>types.includes(d.category))
    return items.length?[items[turn.value%items.length]]:[]
  })
  if(!menu&&picks.length&&!picks.some(d=>d.image)){
    const alternative=list.value.find(d=>d.image&&picks.some(p=>p.category===d.category))
    if(alternative)picks[picks.findIndex(p=>p.category===alternative.category)]=alternative
  }
  return picks.length?picks:list.value.slice(0,1)
})
const images=computed(()=>feature.value.filter(d=>d.image))
const chosen=ref([])
const proposed=ref(null)
const selected=computed(()=>list.value.filter(d=>(proposed.value||chosen.value).includes(d.id)))
const modal=ref(), kind=ref(''), items=ref([]), feeling=ref('normal'), note=ref('')
const go=(page,day=s.value.day,key=slot.value,mode='')=>props.forms.go(page,day,key,mode)
function loadSelection(){
  const existing=menu?row.value.ordered:row.value.planned
  chosen.value=(existing?.items||[]).map(i=>i.dish?.id||i.id).filter(id=>list.value.some(d=>d.id===id))
}
function changeSlot(key){
  if(busy.value)return
  if(!menu)return go('recipes',s.value.day,key)
  slot.value=key
  recommendedOnly.value=false
  group.value=q.value=error.value=''
  loadSelection()
}
function toggle(d){
  chosen.value=chosen.value.includes(d.id)?chosen.value.filter(id=>id!==d.id):[...chosen.value,d.id]
}
function show(type,key){
  uncertain.value=false
  slot.value=key
  kind.value=type
  error.value=''
  if(type==='记一餐'){
    const r=row.value
    const source=r.actual||r.ordered||r.planned
    items.value=(source?.items||[]).map(i=>({name:i.dish?.name||i.name,
      dish_id:r.actual?i.dish_id:i.dish?.id||i.id,servings:i.servings??i.qty??1}))
    if(!items.value.length)items.value.push({name:'',servings:1})
    feeling.value=r.actual?.feeling||'normal'
    note.value=r.actual?.note||''
  }
  if(!modal.value.open)modal.value.showModal()
}
async function save(){
  if(busy.value||uncertain.value||conflict.value&&kind.value==='确认订餐')return
  if(kind.value!=='记一餐'&&!canPick.value){error.value='本餐已截止，请返回选择其他餐次';return}
  busy.value=true
  error.value=''
  const id=s.value.id, date=s.value.day, meal_type=slot.value
  try{
    if(kind.value==='记一餐'){
      await props.forms.write('/personal/records/'+id,{create_only:!row.value.actual,record_date:date,meal_type,items:items.value,feeling:feeling.value,note:note.value})
    }else if(menu){
      const expected_cents=selected.value.every(d=>d.unit_price!=null)?selected.value.reduce((n,d)=>n+Math.round(d.unit_price*100),0):undefined
      await props.forms.write('/dining/orders/'+id,{menu_date:date,meal_type,dish_ids:proposed.value||chosen.value,expected_cents,expected_institution:ctx.value.institution_id,expected_revision:row.value.ordered?.revision||''},'POST')
    }else{
      await props.forms.write('/personal/plans/'+id,{plan_date:date,meal_type,dish_ids:proposed.value||chosen.value,expected_revision:row.value.planned?.revision||''})
    }
    modal.value.close()
    props.forms.toast(kind.value==='记一餐'?'饮食已记录':menu?'已订好'+row.value.label:'已保存'+row.value.label+'计划')
    if(kind.value!=='记一餐')sessionStorage.removeItem(draftKey.value)
    if(elderHome){
      changing.value=quick.value=editing.value=false
      await props.forms.refresh()
    }else go('calendar')
  }catch(e){
    uncertain.value=e instanceof TypeError&&kind.value!=='记一餐'
    error.value=uncertain.value?'连接中断，可能已提交。请先核实结果。':e.message
  }finally{busy.value=false;if(error.value&&!uncertain.value)syncOrder()}
}
function compact(){
  simple.value=!simple.value
  localStorage.setItem('daily-simple',String(simple.value))
}
function listen(){voiceInput(text=>q.value=text,alert,()=>{})}
onMounted(()=>{
  if(elderHome&&autoBrief.value&&!s.value.family&&!document.hidden&&sessionStorage.getItem(briefKey)!==s.value.today){
    sessionStorage.setItem(briefKey,s.value.today)
    nextTick(briefing)
  }
  if(picker)loadSelection()
  if(records&&s.value.activeRecord&&s.value.day<=s.value.today)show('记一餐',s.value.activeRecord)
})
</script>

<template>
  <div class="daily szMeals" :class="{big:large,deckPage:deck}" :data-editing="editing||busy||loading||changing||quick">
    <p v-if="offline" role="status">暂时查不到最新订单，页面显示上次的安排。<button @click="syncOrder">重新核对</button></p>
    <p v-if="conflict" role="alert">{{conflict}} <button @click="reviewOrder">查看最新安排</button></p>
    <section v-if="elderHome" class="today">
      <div class="headline"><h1>{{person.name}}，{{s.greeting}}</h1><button class="listenDay" @click="briefing">听今日安排</button></div>
      <button v-if="alertMeal" class="guide full" role="status" @click="choose(alertMeal.slot)">{{alertMeal.text}}</button>
      <div class="mealTabs">
        <button v-for="(r,n) in s.rows" :key="r.key" :aria-pressed="slot===r.key" @click="choose(r.key)">
          <component :is="icons[n]"/>{{r.label}}<span>{{status(r)}}</span>
        </button>
      </div>
      <button v-if="person.review||s.warning" class="guide" @click="go('health')">健康信息待审核 · 查看进度<ChevronRight/></button>
      <p v-if="error&&!modal?.open" role="alert">{{error}}</p>
      <template v-if="(arrangement||row.actual)&&!changing">
        <h2>{{row.label}} · {{status(row)}}</h2>
        <div class="receipt" :class="{guide:needsCheck}" role="status">
          <strong>{{summary}}</strong>
          <p v-if="row.ordered?.special&&!row.ordered.hold">{{row.ordered.care_meal}} · 已安排特殊配餐，如需调整请联系工作人员。</p>
          <p v-if="serviceLine">{{serviceLine}}</p>
          <span v-if="row.ordered?.supplier_info?.total!=null">共 {{row.ordered.supplier_info.total}} 元</span>
          <div v-if="pickup" class="pickup">取餐码 <b>{{pickup}}</b></div>
        </div>
        <div class="dishGrid">
          <button class="summaryDish" v-for="i in arrangement?.items" :key="(i.dish||i).id" @click="forms.dish((i.dish||i).id)">
            <img v-if="(i.dish||i).image" :src="(i.dish||i).image" alt="">
            <span>{{i.eligible===false?'需重新核对：':''}}{{(i.dish||i).name}}</span>
          </button>
        </div>
        <template v-if="row.actual">
          <p>实际饮食 · {{row.actual.items.map(i=>i.name+' '+i.servings+'份').join('、')}}</p><p>{{row.actual.note}}</p>
          <button class="soft full" @click="show('记一餐',slot)">修改饮食记录</button>
        </template>
        <template v-else-if="!later&&(quick||served?.status==='completed'||(row.plan&&!row.order&&new Date().getHours()>={breakfast:9,lunch:14,dinner:19}[slot]))">
          <h2>{{row.label}}吃了多少？</h2>
          <div class="feedback"><button v-for="f in feedback" :key="f[0]" @click="estimate(f)">{{f[0]}}</button></div>
          <div class="inline between"><button @click="show('记一餐',slot)">分别记录</button><button @click="later=true;quick=false">稍后再说</button></div>
        </template>
        <button v-else-if="!row.ordered?.hold" class="soft full" @click="quick=true;later=false">记录吃了多少</button>
        <button v-if="row.order" class="full" :class="quick||served?.status==='completed'?'soft':'strong'" @click="go('orders')">{{served?.status==='delivering'?'查看配送':'查看订单'}}</button>
        <button v-if="row.plan&&!row.order&&menu&&canPick" class="strong full" @click="go('menu')">去选餐</button>
        <button v-if="canChange" @click="changing=true">修改这餐</button>
      </template>
      <p v-else-if="s.warning" class="guide">{{s.warning}}</p>
      <template v-else-if="outside[outsideKey(slot)]&&!arrangement">
        <h2>{{row.label}}自己安排</h2><p>仅在此设备标记，未提交订单。</p>
        <button class="soft full" @click="markOutside(false)">恢复选餐</button>
      </template>
      <template v-else-if="familyFirst&&!autonomous&&!changing">
        <h2>{{row.label}}还没有安排</h2>
        <button class="strong full" @click="$emit('help')">请家人帮我</button>
        <button @click="autonomous=true">我想自己选</button>
      </template>
      <p v-else-if="loading">正在查找菜谱…</p>
      <template v-else-if="deck">
        <div class="headline"><h2>{{menu?'这餐吃这些，好吗？':'这餐做这些，好吗？'}}</h2>
          <button v-if="changing" @click="changing=false">保留原安排</button></div>
        <p v-if="menu" :class="{guide:timeLeft<=30}">{{s.institution}} · {{ctx.mode==='community'?ctx.community_address:ctx.address}} · <span style="display:inline-block">{{timeLeft<=30?'还剩 '+timeLeft+' 分钟':deadline+' 截止'}}</span></p>
        <MealDeck ref="deckRef" :voice-action="voiceAction" :key="draftKey" :draft-key="draftKey" :targets="person.targets" :constraints="s.constraints" :slot="slot"
          :dishes="list" :meal="row.label" :menu="menu" :date="label(s.day)" :categories="s.categories"
          :existing="menu?row.order:row.plan" @editing="editing=true" @accept="accept" @detail="forms.dish($event)" @manual="go(menu?'menu':'recipes',s.day,slot,'manual')"/>
      </template>
      <template v-else>
        <h2>{{row.label}}{{menu && currentMenu && !open(currentMenu)?'选餐已截止':menu&&!currentMenu?'菜单还没有发布':'暂无合适的菜品'}}</h2>
        <p v-if="deadline">截止时间 {{deadline}}</p>
        <button v-if="menu" class="strong full" @click="contact=true">联系餐厅</button>
        <p v-if="contact">{{s.institution}} · {{ctx.community_address}} {{person.hours}}
          <a v-if="phone" :href="'tel:'+phone">{{person.restaurant}}</a><span v-else>{{person.restaurant||'暂无联系电话，请找工作人员咨询补餐。'}}</span>
        </p>
        <button v-if="nextMeal" class="soft full" @click="choose(nextMeal.key)">去选{{nextMeal.label}}</button>
        <button v-else-if="!s.tomorrow" @click="go(menu?'menu':'recipes',offset(s.day,1),'breakfast')">查看明天的餐食</button>
        <button v-if="s.bound" @click="go('wishes')">给机构留言</button>
      </template>
      <section v-if="!changing&&(complete||s.tomorrow&&!deck)">
        <h2>明天的安排</h2>
        <p v-for="r in s.tomorrow?.arranged" :key="r.key">{{r.label}} · {{r.text}}</p>
        <p v-if="s.tomorrow?.suggestion">{{s.tomorrow.label}}推荐菜 · {{s.tomorrow.suggestion}}</p>
        <button v-if="s.tomorrow?.suggestion" class="soft full" @click="go(menu?'menu':'recipes',offset(s.day,1),s.tomorrow.key)">安排明天{{s.tomorrow.label}}<ChevronRight/></button>
        <button v-else class="soft full" @click="go('calendar',offset(s.day,1),'breakfast')">查看明天的餐食<ChevronRight/></button>
      </section>
      <div class="extras">
        <button v-if="!familyFirst||autonomous||arrangement" @click="$emit('help')">请家人帮我</button>
        <button v-if="!row.order" @click="go('orders')">我的订单</button>
      </div>
      <details class="moreMeals">
        <summary>更多服务与设置</summary>
        <div class="extras">
        <button @click="go('calendar')">{{label(s.day)}} · 三餐日历</button>
        <button @click="$emit('plan')">提前安排三餐</button>
        <button v-if="!arrangement&&!row.actual&&!outside[outsideKey(slot)]" @click="markOutside(true)">这顿我自己安排</button>
        <button v-if="!s.bound" @click="scene(menu)">{{menu?'自己做饭':'机构助餐'}}</button>
        <button v-if="!s.bound" @click="go('service',s.day,slot,'delivery')">送餐到家</button>
        <button v-if="!s.bound" @click="go('service',s.day,slot,'community')">社区就餐</button>
        <button v-if="!s.family" :aria-pressed="autoBrief" @click="toggleBrief">{{autoBrief?'关闭自动播报':'开启自动播报'}}</button>
        <button v-if="!arrangement&&!row.actual" @click="show('记一餐',slot)">记一餐</button>
        <button @click="go('knowledge')">健康知识</button><button @click="go('all')">全部功能</button>
        </div>
      </details>
    </section>
    <template v-else>
    <div class="greeting">
      <h1>{{home?`${s.greeting}，${s.name}`:calendar?'三餐日历':records?'饮食记录':menu?(s.bound?'院内选餐':'机构菜单'):'家常菜谱'}}</h1>
      <div v-if="home" class="inline">
        <button @click="go('calendar')"><CalendarDays/>{{label(s.day)}}</button>
        <button @click="go('institutions')">{{s.bound?s.institution:'居家饮食'}}</button>
        <button class="soft" @click="go('all')"><LayoutGrid/>全部功能</button>
      </div>
      <div v-else class="inline datePick">
        <button aria-label="前一天" @click="go(s.page,offset(s.day,-1),null)"><ChevronLeft/></button>
        <input type="date" aria-label="用餐日期" :value="s.day" @change="$event.target.value&&go(s.page,$event.target.value,null)">
        <button aria-label="后一天" @click="go(s.page,offset(s.day,1),null)"><ChevronRight/></button>
        <button v-if="s.day!==s.today" @click="go(s.page,s.today,null)">今天</button>
      </div>
    </div>
    <div class="risk" v-if="s.warning||s.rows.some(r=>r.planned?.items.some(i=>!i.eligible))">
      {{s.warning||'已有计划中的菜品需要重新核对'}}<button @click="go('health')">查看档案</button>
    </div>
    <button v-if="home&&simple" class="strong startMeal" @click="go(s.bound?'menu':'recipes',s.featureDay,s.focus)">
      <Utensils/>{{s.featureDay!==s.day?label(s.featureDay):'今天'}} · {{s.mealLabel}}{{s.bound?'选餐':'搭配'}}<ChevronRight/>
    </button>
    <div v-if="!picker" :class="home&&!simple?'overview':'calendar'">
      <section v-if="home&&!simple" class="feature">
        <div v-if="images.length" class="foodphoto" :class="{single:images.length===1}">
          <img v-for="d in images" :key="d.id" :src="d.image" :alt="d.name">
        </div>
        <div v-else class="szEmpty"><Utensils/>{{s.bound?s.institution:'家常菜谱'}}</div>
        <div class="featureText">
          <div class="inline between">
            <b><Utensils/>{{s.bound?(feature.some(d=>d.recommended)?'院内推荐':'院内菜单'):'今日推荐'}} · {{s.featureDay!==s.day?label(s.featureDay):''}}{{s.mealLabel}}</b>
            <button v-if="feature.length&&list.length>feature.length" @click="turn++"><RefreshCw/>换一组</button>
          </div>
          <h2>{{feature.map(d=>d.name).join('、')||s.hint}}</h2>
          <div class="inline">
            <button class="strong" @click="go(s.bound?'menu':'recipes',s.featureDay,s.focus)">{{s.bound?'院内选餐':'挑选菜谱'}}<ArrowRight/></button>
            <button v-if="feature.length" @click="forms.dish(feature[0].id)"><BookOpen/>看详情</button>
            <button v-else-if="s.bound" @click="go('menu',offset(s.day,1))">看明天</button>
          </div>
        </div>
      </section>
      <section class="timeline">
        <div v-if="home" class="inline between"><h2>今日三餐</h2><button @click="go('calendar',offset(s.day,1))">看明天<ChevronRight/></button></div>
        <div class="week" v-else><button v-for="d in week" :key="d" :aria-pressed="d===s.day" @click="go(s.page,d,null)">{{d===s.today?'今天':label(d).slice(-1)}}<b>{{Number(d.slice(-2))}}</b></button></div>
        <button v-for="(r,i) in s.rows" :key="r.key" class="mealRow" :disabled="records&&s.day>s.today" @click="show(records?'记一餐':'用餐安排',r.key)">
          <span class="mealIcon" :class="r.key"><component :is="icons[i]"/></span>
          <span class="mealCopy"><b>{{r.label}}</b>
            <span v-if="!records&&r.plan">计划 · {{r.plan}}</span>
            <span v-if="!records&&r.order">{{r.status}} · {{r.order}}</span>
            <span v-if="r.actual">已吃 · {{r.actual.items.map(i=>`${i.name} ${i.servings}份`).join('、')}}</span>
            <small v-if="records&&r.actual">{{feelings[r.actual.feeling]}} {{r.actual.note}}</small>
            <span v-if="!r.actual&&(records||(!r.plan&&!r.order))">{{s.day<s.today||records?'暂无记录':'还没有安排'}}</span>
          </span>
          <strong>{{r.actual?records?'修改':'已记录':s.day<s.today?'补记':records?'记一餐':r.order||r.plan?'查看':'去安排'}}</strong><ChevronRight/>
        </button>
        <div class="inline">
          <button class="soft" v-if="!records&&s.day<=s.today" @click="go('records',s.day,null)"><NotebookPen/>记一餐</button>
          <button @click="go(home?'calendar':'orders')"><CalendarDays/>{{home?'三餐日历':'订餐订单'}}</button>
          <button v-if="!home&&!s.bound" @click="go('plans')">膳食计划</button>
        </div>
      </section>
    </div>
    <section v-if="home" class="quick">
      <button v-if="simple" @click="go(s.bound?'orders':'plans')"><ClipboardList/>{{s.bound?'我的订单':'我的计划'}}<ChevronRight/></button>
      <template v-if="!s.bound&&!simple">
        <button @click="go('recipes')"><ChefHat/>自己做饭<ChevronRight/></button>
        <button @click="go('service',s.day,slot,'delivery')"><Bike/>送餐到家<ChevronRight/></button>
        <button @click="go('service',s.day,slot,'community')"><Store/>社区就餐<ChevronRight/></button>
      </template>
      <button v-if="s.bound" @click="go('menu',offset(s.day,1))"><Building2/>明日选餐<ChevronRight/></button>
      <button @click="go('knowledge')"><BookOpen/>健康知识<ChevronRight/></button>
      <button @click="go('ask')"><Bot/>问膳知 AI<ChevronRight/></button>
    </section>
    <div class="partners" v-if="calendar||(home&&!simple)">
      <button @click="go('food')"><ClipboardList/>饮食安排</button>
      <button @click="go('orders')">订单进度<ChevronRight/></button>
      <button @click="go('well')"><HeartPulse/>健康服务</button>
      <button @click="go('care')">关怀留言<ChevronRight/></button>
      <button v-if="s.bound" @click="go('wishes')">我的心愿<ChevronRight/></button>
    </div>
    <button v-if="home" class="soft" :aria-pressed="simple" @click="compact"><LayoutGrid/>{{simple?'恢复完整首页':'简洁首页'}}</button>
    <section v-if="s.intake&&(s.intake.count||s.intake.missing.length)&&(!home||!simple)" class="szTotals">
      <h2>{{s.day===s.today?'今日':s.day}}实际摄入估算</h2>
      <div v-if="s.intake.count" class="inline between">
        <p v-for="([name,unit],field) in nutrients" :key="field">{{name}}　<b>{{s.intake.totals[field]}}</b> {{unit}}</p>
      </div>
      <p v-if="s.intake.missing.length">缺少营养数据，未计入 · {{s.intake.missing.join('、')}}</p>
    </section>
    <template v-if="picker">
      <div class="inline between">
        <div class="chips"><button v-for="r in s.rows" :key="r.key" :aria-pressed="slot===r.key" @click="changeSlot(r.key)">{{r.label}}</button></div>
        <button @click="go(menu?'orders':'plans')">{{menu?'订餐订单':'膳食计划'}}<ChevronRight/></button>
      </div>
      <p v-if="menu" class="deadline">{{person.context.institution_name||'尚未选择供餐机构'}} · {{open(currentMenu)?'截止 '+currentMenu.deadline.replace('T',' ').slice(currentMenu.deadline.startsWith(s.day)?11:0,16):currentMenu?'选餐已截止':'本餐暂无菜单'}}</p>
      <div v-if="menu&&!s.warning&&person.context.active&&(!open(currentMenu)||!list.length)" class="inline">
        <span v-if="open(currentMenu)">本餐暂无可选菜品</span>
        <button v-if="nextMeal" class="strong" @click="changeSlot(nextMeal.key)">去选{{nextMeal.label}}</button>
        <button class="soft" @click="go('menu',offset(s.day,1))">查看次日菜单<ChevronRight/></button>
      </div>
      <button v-if="menu&&!s.bound" class="soft" @click="go('service')">选择机构与就餐方式</button>
      <div v-if="canPick&&list.length&&!deck" class="chips mealSwitch">
        <button :aria-pressed="browse" @click="browse=true"><Utensils/>整餐推荐</button>
        <button :aria-pressed="!browse" @click="browse=false"><LayoutGrid/>自己选菜</button>
      </div>
      <MealDeck v-if="deck" :key="slot" :dishes="list" :meal="row.label" :menu="menu" :date="label(s.day)"
        :existing="menu?row.order:row.plan" :categories="s.categories" :slot="slot" :constraints="s.constraints" :targets="person.targets" :draft-key="s.senior?draftKey:undefined"
        @accept="accept" @detail="forms.dish($event)" @manual="browse=false"/>
      <template v-else>
      <div class="find"><Search/><input v-model="q" type="search" aria-label="搜索菜谱" placeholder="搜索菜名或食材"><button @click="listen" title="语音搜索"><Mic/></button></div>
      <div v-if="menu&&recommended.length" class="inline between szPicks">
        <b>为{{s.family?person.name:'您'}}推荐 · {{recommended.length}} 道</b>
        <button class="soft" :aria-pressed="recommendedOnly" @click="recommendedOnly=!recommendedOnly;group=q=''">{{recommendedOnly?'查看全部菜品':'只看推荐'}}</button>
      </div>
      <div class="chips"><button v-for="c in ['',...groups]" :key="c" :aria-pressed="group===c" @click="group=c">{{s.categories[c]||c||'全部'}}</button></div>
      </template>
      <details v-if="(menu?currentMenu?.excluded:s.excluded)?.length">
        <summary>查看不适合的菜品及原因</summary>
        <p v-for="d in menu?currentMenu.excluded:s.excluded" :key="d.name">{{d.name}} · {{d.reasons.join('、')}}</p>
      </details>
    </template>
    <template v-if="(picker&&!deck)||(home&&!simple&&!s.bound&&list.length)">
      <h2 v-if="home">家常菜谱</h2>
      <div class="recipes">
        <article v-for="d in home?list.filter(d=>d.image&&!feature.includes(d)).slice(0,4):filtered" :key="d.id">
          <button @click="forms.dish(d.id)">
            <span v-if="d.recommended" class="szPick">为您推荐</span>
            <img v-if="d.image" :src="d.image" :alt="d.name" loading="lazy">
            <span v-else class="szCategory"><ChefHat/>{{s.categories[d.category]}}</span>
            <b>{{d.name}}</b>
            <small>{{d.nutrition?.energy_kcal??'待核对'}} 千卡 {{menu?' · ¥'+d.unit_price:''}}</small>
            <small v-if="d.reasons?.length">{{d.reasons.join(' · ')}}</small>
            <small v-if="menu">剩余 {{d.remaining??'不限'}} 份</small>
          </button>
          <button v-if="picker" :aria-pressed="chosen.includes(d.id)" :disabled="!canPick||(chosen.length>=5&&!chosen.includes(d.id))" @click="toggle(d)">{{chosen.includes(d.id)?'已选 · 移除':'加入这餐'}}</button>
        </article>
      </div>
      <p v-if="picker&&!filtered.length">暂无符合条件的餐食</p>
      <div class="szTray inline between" v-if="picker&&list.length">
        <span>已选 {{chosen.length}} / 5　{{selected.map(i=>i.name).join('、')}}</span>
        <button class="strong" :disabled="!chosen.length||!canPick" @click="show(menu?'确认订餐':'保存计划',slot)">{{menu?'确认订餐':'保存计划'}}</button>
      </div>
    </template>
    </template>
    <dialog ref="modal" aria-labelledby="mealHeading" @close="proposed=null;error=''" @cancel="busy&&$event.preventDefault()">
      <div class="inline between"><h2 id="mealHeading">{{row.label}} · {{kind}}</h2><button aria-label="关闭" :disabled="busy" @click="modal.close()"><X/></button></div>
      <p>{{person.name}} · {{s.day}}</p>
      <div v-if="kind==='用餐安排'" class="list">
        <button v-if="row.order" @click="go('orders')">{{row.status}} · {{row.order}}<ChevronRight/></button>
        <button v-if="row.plan" @click="go('plans')">计划 · {{row.plan}}<ChevronRight/></button>
        <template v-if="s.day>=s.today">
          <button v-if="!s.bound" @click="go('recipes')"><ChefHat/>自己做饭</button>
          <button v-if="s.bound||person.context.active" @click="go('menu')"><Building2/>{{s.bound?'院内选餐':'机构菜单'}}</button>
          <button v-if="!s.bound" @click="go('service')"><Store/>送餐到家 · 社区就餐</button>
        </template>
        <button v-if="s.day<=s.today" class="soft" @click="show('记一餐',slot)"><NotebookPen/>{{row.actual?'修改饮食记录':'记一餐'}}</button>
      </div>
      <form v-else @submit.prevent="save">
        <template v-if="kind==='记一餐'">
          <p>实际吃了什么 · 份数</p>
          <p v-if="note.startsWith('快速估算')">{{note}}</p>
          <button v-if="note.startsWith('快速估算')" type="submit" :disabled="busy" class="strong">确认记录</button>
          <div class="szFood" v-for="(i,n) in items" :key="n">
            <input aria-label="食物名称" placeholder="食物名称" maxlength="80" v-model.trim="i.name" @input="i.dish_id=null" required>
            <input aria-label="实际份数" type="number" v-model.number="i.servings" min="0" step="0.01" max="10" required>
            <button type="button" aria-label="移除食物" :disabled="items.length===1" @click="items.splice(n,1)"><Trash2/></button>
          </div>
          <button type="button" :disabled="items.length>=20" @click="items.push({name:'',servings:1})"><Plus/>添加食物</button>
          <label>感受<select v-model="feeling"><option value="like">喜欢</option><option value="normal">一般</option><option value="dislike">不喜欢</option></select></label>
          <label>备注<input v-model="note" maxlength="1000"></label>
        </template>
        <template v-else>
          <p v-if="menu">{{person.context.institution_name}} · {{person.context.mode==='delivery'?'送餐到家':s.bound?'院内用餐':'社区就餐'}} · {{person.context.mode==='community'?person.context.community_address:person.context.address}}</p>
          <p v-for="d in selected" :key="d.id">{{d.name}}</p>
          <p v-if="menu">{{selected.some(d=>d.unit_price==null)?'金额待核对':'参考金额 ¥'+selected.reduce((a,d)=>a+Number(d.unit_price),0).toFixed(2)}}</p>
          <p v-if="menu?row.order:row.plan">确认后将替换本餐原有{{menu?'订单':'计划'}}：{{menu?row.order:row.plan}}</p>
          <p v-if="!canPick" role="alert">已停止选餐，请返回选择其他餐次。</p>
        </template>
        <p role="alert" v-if="error">{{error}}</p>
        <template v-if="conflict&&kind==='确认订餐'">
          <p role="alert">{{conflict}}</p>
          <button type="button" class="strong" @click="reviewOrder">查看最新安排</button>
        </template>
        <button v-else-if="uncertain" type="button" class="strong" :disabled="busy" @click="verify">核实提交结果</button>
        <button v-else-if="kind!=='记一餐'||!note.startsWith('快速估算')" class="strong" :disabled="busy||(kind!=='记一餐'&&!canPick)">{{busy?'保存中':kind==='记一餐'?'保存实际饮食':menu?'提交订单':'确认保存'}}</button>
      </form>
    </dialog>
  </div>
</template>
<style scoped>
.today .listenDay{background:transparent;text-decoration:underline;padding:0 6px}
.receipt{background:#e4f4ea;color:#124831;padding:12px 16px;border-radius:8px;overflow-wrap:anywhere}
.pickup{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.pickup b{font-size:1.6em}
.dishGrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:12px 0}
.today .dishGrid button{flex-direction:column;gap:0;margin:0;padding:0 0 6px;overflow:hidden;background:white;border:1px solid #bdd3c7}
.dishGrid img{width:100%;height:clamp(88px,13svh,160px);object-fit:cover}
.dishGrid span{padding:4px;white-space:normal;overflow-wrap:anywhere}
.moreMeals{margin-top:14px;border-top:1px solid #bdd3c7}
.moreMeals summary{padding:12px 0;cursor:pointer;font-weight:700}
.startMeal{width:100%;margin-bottom:16px}
.mealSwitch{margin:12px 0}
.daily .mealSwitch button{flex:1;min-height:52px;padding:4px;gap:4px}
@media(max-width:920px){
  .daily.szMeals.deckPage .greeting{margin:0 0 4px}
  .deadline{margin:4px 0}
  :global(.accountMain:has(.deckPage)){padding-top:2px}
  :global(.accountMain:has(.deckPage) .assistant-root:has(.assistant-fab)){position:static;text-align:center;margin:10px auto}
}
</style>
