<script setup>
import {reminderDraft} from '../lib/assistantActions'
import {computed,ref,onMounted,onUnmounted,watch} from 'vue'
import {speak,voiceInput,stopSpeech} from '../lib/speech'
import MealPlanner from './MealPlanner.vue'
import {kitchenTerms,matchingRecipes,spokenMeals} from '../lib/mealQuestions'
import {feedbackDraft,matchPortions,missingFood,labelCheck,timerMinutes} from '../lib/companionDay'
const journal=ref([])
const props=defineProps(['view','data','forms','meals','slot','dinner'])
const emit=defineEmits(['notes','page','write','close','dismiss'])
const s=computed(()=>props.data), api='/api/account/companion/', path=api+'notes/'+s.value.id
const person=computed(()=>s.value.people.find(p=>p.id===s.value.id))
const notes=ref({tasks:[]}),draft=ref({}),text=ref(''),due=ref(''),daily=ref(false)
const busy=ref(false),error=ref(''),notice=ref(''),planner=ref(),request=ref('')
const time=ref(Date.now()),image=ref(''),kind=ref('food'),words=ref('')
const people=ref([]),recipient=ref(),letter=ref(''),institution=ref(false)
const experts=ref([]),expert=ref(),requests=ref([])
const progress=ref([])
async function syncProgress(){
  try{
    const result=await props.forms.read(api+'family/'+s.value.id)
    if(Array.isArray(result))progress.value=result
  }catch{progress.value=[]}
}
watch(()=>props.data,syncProgress,{immediate:true})
function reply(row,content=''){
  if(!confirm(content?'确认向'+person.value.name+'发送回复？':'确认受理这条请求？'))return
  run(async ok=>{
    const result=await props.forms.write(api+'family/'+s.value.id+'/'+row.id,{reply:content})
    if(ok())progress.value=result
  })
}
const ingredients=ref(''),recipes=ref([]),dish=ref(),step=ref(0),count=ref(2),minutes=ref(5)
const current=computed(()=>notes.value.tasks.find(t=>!t.done&&t.due&&Date.parse(t.due)<=time.value))
const key='kitchen:'+s.value.owner+':'+s.value.id
const missing=computed(()=>missingFood(dish.value,ingredients.value))
const limits=ref()
const labelText=computed(()=>labelCheck(words.value,limits.value))
const timing=ref(false),handsFree=ref(false)
let voiceSession=0
function stopKitchen(){
  voiceSession++
  handsFree.value=false
  abort?.()
  abort=undefined
  stopSpeech()
}
function promptKitchen(message){
  const id=voiceSession
  speak(message,{onError:m=>{stopKitchen();error.value=m},onEnd:()=>{
    if(handsFree.value&&id===voiceSession&&props.view==='kitchen'&&!document.hidden)listen()
  }})
}
function visibility(){
  if(document.hidden&&props.view==='kitchen')stopKitchen()
}
const activeTimer=computed(()=>notes.value.tasks.find(t=>!t.done&&t.text.startsWith('厨房计时 · ')&&t.due))
const seconds=computed(()=>Math.max(0,Math.ceil((Date.parse(activeTimer.value?.due)-time.value)/1000)))
watch(seconds,(left,prev)=>{
  if(left===0&&prev>0&&props.view==='kitchen'){
    voiceSession++
    abort?.()
    promptKitchen('计时结束，请查看锅里的菜。')
  }
})
const steps=computed(()=>[dish.value?.ingredients,dish.value?.method].filter(Boolean).flatMap(v=>v.split(/[。；\n]/)).filter(Boolean))
let timer,abort,version=0
function update(n){
  if(!Array.isArray(n?.tasks))return
  notes.value=n
  emit('notes',n)
}
async function run(fn){
  if(busy.value)return
  const v=++version
  error.value=notice.value=''
  busy.value=true
  try{await fn(()=>v===version)}catch(e){if(v===version)error.value=e.message}
  finally{if(v===version)busy.value=false}
}
function reload(){
  return run(async ok=>{
    const n=await props.forms.read(path)
    if(ok()){update(n);draft.value={...notes.value}}
  })
}
onMounted(()=>{
  document.addEventListener('visibilitychange',visibility)
  reload()
  timer=setInterval(()=>{time.value=Date.now()},1000)
})
function reset(){
  version++
  busy.value=false
  if(props.view==='kitchen')stopKitchen()
  else abort?.()
  image.value=words.value=''
}
onUnmounted(()=>{reset();clearInterval(timer);document.removeEventListener('visibilitychange',visibility)})
async function save(change,after){
  return run(async ok=>{
    const n=await props.forms.write(path,{...notes.value,...change})
    if(!ok())return
    if(!Array.isArray(n?.tasks))throw Error('保存结果未核实，请重新加载')
    update(n)
    draft.value={...n}
    notice.value='已保存'
    after?.()
  })
}
function add(){
  if(!text.value.trim())return
  if(/提醒我|计时/.test(request.value)&&!due.value){error.value='请先选择具体提醒时间。';return}
  const task={text:text.value.trim(),done:false,due:due.value?new Date(due.value).toISOString():null,daily:!!due.value&&daily.value}
  if(task.due&&Date.parse(task.due)<=Date.now()){error.value='请选择以后的提醒时间';return}
  if(notes.value.tasks.some(t=>!t.done&&t.text===task.text&&t.due===task.due)){error.value='已有相同待办，请核对下方清单。';return}
  save({tasks:[task,...notes.value.tasks]},()=>{text.value=due.value=request.value='';daily.value=false})
}
function complete(t){
  const tasks=notes.value.tasks.map(item=>{
    if(item!==t)return item
    if(!item.daily)return {...item,done:!item.done}
    const next=new Date(item.due)
    do{next.setDate(next.getDate()+1)}while(+next<=Date.now())
    return {...item,due:next.toISOString()}
  })
  save({tasks})
}
function localTime(ms){
  const d=new Date(ms)
  return new Date(ms-d.getTimezoneOffset()*60000).toISOString().slice(0,16)
}
function start(view,raw='',mealOverride=''){
  reset()
  error.value=notice.value=''
  request.value=raw
  emit('page',view)
  if(view==='journal'){
    journal.value=[]
    run(async ok=>{
      const {id,today}=s.value
      const rows=spokenMeals(raw)
      if(!rows.length){
        const h=new Date().getHours()
        const feedback=feedbackDraft(raw,mealOverride||(h<11?'breakfast':h<17?'lunch':'dinner'))
        if(feedback)rows.push(feedback)
      }
      const [records,orders,plans]=await Promise.all([
        props.forms.read(`/personal/records/${id}?record_date=${today}`),
        props.forms.read(`/dining/orders/${id}?menu_date=${today}`),
        props.forms.read(`/personal/plans/${id}?plan_date=${today}`)])
      if(!ok())return
      journal.value=rows.map(row=>{
        const existing=records.find(r=>r.meal_type===row.key)
        if(existing)row.status='已有记录，已保留。请到饮食记录核对。'
        const meal=orders.find(o=>o.meal_type===row.key&&o.status!=='cancelled'&&o.fulfillment?.status!=='cancelled')||plans.find(p=>p.meal_type===row.key)
        matchPortions(row,meal)
        return row
      })
    })
  }
  if(view==='photo'){
    kind.value=/包装|上面写|字太小/.test(raw)?'label':'food'
    limits.value=s.value.constraints
    if(!limits.value)run(async ok=>{
      const result=await props.forms.read(`/personal/recommendations/${s.value.id}?plan_date=${s.value.today}&meal_type=dinner`)
      if(ok())limits.value=result.constraints
    })
  }
  if(view==='memory'){
    draft.value={...notes.value}
    if(raw){
      const field=/这几天|最近几天/.test(raw)?'temporary':'preferences'
      draft.value[field]=[draft.value[field],raw].filter(Boolean).join('，')
      draft.value.enabled=true
    }
  }
  if(view==='tasks'){
    const task=reminderDraft(raw)
    text.value=task.text
    due.value=task.date?localTime(task.date)+':'+String(task.date.getSeconds()).padStart(2,'0'):''
    daily.value=task.daily
  }
  if(view==='help'||view==='expert'){
    if(view==='help')syncProgress()
    institution.value=!!s.value.bound&&/工作人员|餐厅|补餐|院方|太硬/.test(raw)
    const live=props.data
    const row=live.rows?.find(r=>r.key===props.slot)
    const food=props.meals?.deckRef?.describe()?.names||row?.order||row?.plan
    const deadline=live.menus?.find(m=>m.meal_type===props.slot)?.deadline
    letter.value=[raw||'请帮我看看这一餐',live.day+({breakfast:'早餐',lunch:'午餐',dinner:'晚餐'}[props.slot]||''),food,deadline&&'截止 '+deadline.replace('T',' ').slice(0,16)].filter(Boolean).join('，')
    if(view==='expert')run(async ok=>{
      const result=await props.forms.read(api+'requests/'+s.value.id)
      if(ok()){
        experts.value=result.team
        requests.value=result.rows
        expert.value=result.team.length===1?result.team[0].id:undefined
      }
    })
    else if(!s.value.family)run(async ok=>{
      const list=(await props.forms.read('/family/connections')).filter(p=>p.profile_id===live.id)
      if(ok()){people.value=list;recipient.value=list.length===1?list[0].family_id:undefined}
    })
  }
  if(view==='kitchen'){
    const resume=/刚才|继续做菜|下一步|再说一遍|计时/.test(raw)
    ingredients.value=resume?'':raw
    timing.value=false
    if(props.dinner)count.value=2
    search(resume?raw:'')
  }
}
function review(row,role){
  const content=`${s.value.today}${row.label}，请帮忙复核：${row.review.join('，')}`
  start(role,content)
  institution.value=role==='help'
  letter.value=content
}
function saveJournal(row){
  if(row.status||!confirm(`确认保存${person.value.name}今天的${row.label}记录？\n只保存明确说过的份量，未提到的菜不会算作吃完。`))return
  run(async ok=>{
    const id=s.value.id,day=s.value.today
    const records=await props.forms.read(`/personal/records/${id}?record_date=${day}`)
    if(!ok())return
    if(records.some(r=>r.meal_type===row.key)){row.status='已有记录，请核对';return}
    await props.forms.write('/personal/records/'+id,{create_only:true,record_date:day,meal_type:row.key,items:row.items.map(({name,servings,dish_id})=>({name,servings,dish_id})),note:'按口述估算 · '+request.value})
    if(ok())row.status='已保存'
  })
}
defineExpose({start,reset,current,progress,reload,locked:computed(()=>planner.value?.busy)})
function send(){
  if(props.view==='expert'){
    const name=experts.value.find(x=>x.id===expert.value)?.name
    if(!name||!confirm('确认发送给营养师'+name+'？\n'+letter.value))return
    return run(async ok=>{
      const row=await props.forms.write(api+'requests/'+s.value.id,{text:letter.value,recipient:expert.value},'POST')
      if(ok()){requests.value.unshift(row);letter.value='';notice.value='已提交给营养师'}
    })
  }
  const target=institution.value?s.value.institution:s.value.family?person.value.name:people.value.find(p=>p.family_id===recipient.value)?.family_name
  if(!target||!confirm('确认发送给'+target+'？\n'+letter.value))return
  run(async ok=>{
    const channel=institution.value?'wishes':'care'
    const message=!s.value.family&&!institution.value?'【用餐协助】'+letter.value:letter.value
    await props.forms.write(`/api/account/letters/${s.value.id}/${channel}?family=${recipient.value||0}`,{text:message},'POST')
    if(channel==='care')await syncProgress()
    if(ok()){letter.value='';notice.value='已发送，可在留言中查看回复。'}
  })
}
function selectPhoto(e){
  const file=e.target.files?.[0]
  e.target.value=''
  if(!file)return
  image.value=words.value=''
  run(async ok=>{
    if(file.size>16000000)throw Error('请选择小于16 MB的照片')
    const bitmap=await createImageBitmap(file)
    const canvas=document.createElement('canvas'),scale=Math.min(1,1400/Math.max(bitmap.width,bitmap.height))
    canvas.width=Math.round(bitmap.width*scale)
    canvas.height=Math.round(bitmap.height*scale)
    canvas.getContext('2d').drawImage(bitmap,0,0,canvas.width,canvas.height)
    bitmap.close()
    if(ok())image.value=canvas.toDataURL('image/jpeg',.82)
  })
}
function recognize(local){
  if(!confirm(local?'在膳知服务器本地识别照片？不会转发到外部服务。':'将这张照片发送给已配置的外部识别服务？请避开人脸和私人信息。'))return
  run(async ok=>{
    const result=await props.forms.write(api+'photo/'+s.value.id,{local,kind:kind.value,image:image.value.split(',')[1]},'POST')
    if(ok()){
      words.value=result.text
      notice.value=kind.value==='food'?'可能有这些食材，请删掉认错的、补上遗漏的。':(local?'Windows 文字识别':'图片识别')+(result.truncated?' · 仅显示前500字':'')+' · 请核对数字和文字'
    }
  })
}
function record(){
  if(props.meals?.photoRecord(words.value))emit('close')
  else error.value='请在长辈首页选择今天尚未记录的餐次，再核对照片。已有记录请从饮食记录修改。'
}
function search(resume=''){
  run(async ok=>{
    dish.value=null
    recipes.value=[]
    const result=await props.forms.read(`/personal/recommendations/${s.value.id}?plan_date=${s.value.today}&meal_type=dinner`)
    if(!ok())return
    const terms=kitchenTerms(ingredients.value)
    recipes.value=matchingRecipes(result.items,terms)
    if(!recipes.value.length)notice.value='没有找到符合当前档案和食材的菜谱，请更换食材或查看健康档案。'
    if(!terms.length){
      const stored=localStorage.getItem(key)
      const saved=result.items.find(d=>String(d.id)===stored)
      const state=JSON.parse(localStorage.getItem(key+':state')||'{}')
      if(saved){
        choose(saved)
        if(state.id===saved.id&&state.day===s.value.today){
          ingredients.value=state.food
          count.value=state.count
          step.value=Math.max(0,Math.min(steps.value.length-1,state.step))
        }
        if(resume)control(resume)
      }else if(resume||stored)notice.value='没有可恢复的菜谱，请重新选择。'
    }else if(recipes.value.length){
      choose(recipes.value.find(d=>d.method)||recipes.value[0])
    }
  })
}
function choose(d){dish.value=d;step.value=0}
function rememberDish(){
  localStorage.setItem(key,String(dish.value.id))
  localStorage.setItem(key+':state',JSON.stringify({id:dish.value.id,day:s.value.today,count:count.value,food:ingredients.value,step:step.value}))
  notice.value='已记在本机，下次说“教我做刚才那个菜”就可以继续。'
}
function forget(){
  localStorage.removeItem(key)
  localStorage.removeItem(key+':state')
  emit('dismiss')
  notice.value='已清除本机厨房记忆'
}
function advance(n){
  if(!steps.value.length)return
  step.value=Math.max(0,Math.min(steps.value.length-1,step.value+n))
  if(localStorage.getItem(key)===String(dish.value.id))rememberDish()
  promptKitchen(steps.value[step.value])
}
function setTimer(){
  if(activeTimer.value){error.value='已有厨房计时，请先结束上一次计时。';return}
  if(!Number.isInteger(minutes.value)||minutes.value<1||minutes.value>240){error.value='请填写1至240的整数分钟';stopKitchen();return}
  const task={text:('厨房计时 · '+dish.value.name).slice(0,80),done:false,daily:false,due:new Date(Date.now()+minutes.value*60000).toISOString()}
  return save({tasks:[task,...notes.value.tasks]},()=>{timing.value=false;notice.value=`已开始计时${minutes.value}分钟`;promptKitchen(notice.value)})
}
function control(v){
  if(/停止|退出|别听了|结束语音/.test(v)){stopKitchen();notice.value='语音已停止';return}
  if(/取消计时|不要计时/.test(v)){timing.value=false;promptKitchen('未新建计时。');return}
  if(/计时/.test(v)||timing.value&&/分钟/.test(v)){
    const n=timerMinutes(v)
    if(n!=null)minutes.value=n
    timing.value=n==null?'duration':'confirm'
    const prompt=n==null?'要计时几分钟？':`计时${n}分钟，请说“确认开始”。`
    notice.value=prompt
    promptKitchen(prompt)
  }else if(/下一步/.test(v))advance(1)
  else if(/上一步/.test(v))advance(-1)
  else if(/再说|重复|刚才|继续做菜/.test(v))advance(0)
  else if(timing.value==='confirm'&&/^(确认|开始|确认开始)[。！]?$/.test(v))setTimer()
  else{stopKitchen();error.value='没听清，请再试一次'}
}
function listen(){
  stopSpeech()
  const id=++voiceSession
  abort?.()
  error.value=''
  notice.value='正在听，请说下一步、上一步、再说一遍或计时几分钟'
  abort=voiceInput(v=>{
    if(id!==voiceSession)return
    voiceSession++
    notice.value=''
    control(v)
  },m=>{if(id===voiceSession){stopKitchen();notice.value='';error.value=m}},()=>{
    if(id===voiceSession){handsFree.value=false;notice.value='语音已暂停，点一下可继续'}
  })
}
</script>
<template>
  <section v-if="['plan','photo','tasks','memory','help','kitchen','expert','journal'].includes(view)" class="toolsPanel">
    <p v-if="error" role="alert">{{error}}</p>
    <p v-if="notice||busy" role="status">{{busy?'请稍候…':notice}}</p>
    <MealPlanner v-if="view==='plan'" ref="planner" :data="data" :forms="forms" :notes="notes" :request="request"/>
    <fieldset v-else :disabled="busy">
      <template v-if="view==='journal'">
        <h1>{{person.name}} · 今天吃了多少</h1>
        <p>{{request}}</p>
        <p>按口述估算，每碗、每个暂记一份，请逐餐核对。</p>
        <article v-for="row in journal" :key="row.key">
          <label v-if="row.implicit&&row.status!=='已保存'">确认是哪一餐
            <select :value="row.key" @change="start('journal',request,$event.target.value)">
              <option value="breakfast">早餐</option><option value="lunch">午餐</option><option value="dinner">晚餐</option>
            </select>
          </label>
          <b>{{row.label}} {{row.status}}</b>
          <p v-if="row.taste?.length">喜欢的口味 · {{row.taste.join('，')}}</p>
          <p v-if="row.review?.length">建议复核 · {{row.review.join('，')}}</p>
          <p v-if="row.other?.length">仅作备注 · {{row.other.join('，')}}</p>
          <label v-for="item in row.items">{{item.name}}（份）{{item.unmatched?'未匹配到唯一菜品，请核对':''}}
            <input type="number" min="0" max="10" step="0.05" v-model="item.servings" :disabled="!!row.status">
          </label>
          <button v-if="row.items.length&&!row.status&&person.access!=='view'" :disabled="row.items.some(x=>typeof x.servings!=='number'||x.servings<0||x.servings>10)" @click="saveJournal(row)">保存{{row.label}}</button>
          <template v-if="person.access!=='view'">
            <button v-if="row.taste?.length" @click="start('memory',row.taste.join('，'))">核对并记住口味</button>
            <template v-if="row.review?.length">
              <button v-if="s.bound" @click="review(row,'help')">给餐厅反馈</button>
              <button @click="review(row,'expert')">请营养师复核</button>
            </template>
          </template>
        </article>
        <button @click="emit('close');forms.go('records',s.today)">核对已有饮食记录</button>
      </template>
      <template v-if="view==='memory'">
        <h1>膳知记住了什么</h1>
        <p>{{person.name}} · 仅当前账号使用。过敏和禁忌请在健康档案中维护。</p>
        <label><input type="checkbox" v-model="draft.enabled">使用我的偏好</label>
        <label>平常的口味和习惯<textarea rows="3" v-model="draft.preferences" maxlength="200"/></label>
        <label>临时偏好<input v-model="draft.temporary" maxlength="80"></label>
        <label v-if="draft.temporary">记到哪一天<input type="date" v-model="draft.until" :min="s.today"></label>
        <label v-if="!s.family"><input type="checkbox" v-model="draft.family_first">首页优先请家人安排</label>
        <button :disabled="!!draft.temporary&&!draft.until" @click="save(draft)">确认保存</button>
        <button @click="save({enabled:false,preferences:'',temporary:'',until:null})">清除口味记忆</button>
        <button @click="reload">重新载入</button>
      </template>
      <template v-if="view==='tasks'">
        <h1>提醒与买菜清单</h1>
        <p>{{notes.desktop?'膳知服务运行时，关闭网页仍会在本机提醒。请确保 Windows 通知已开启。':'提醒只在打开膳知时显示。'}}</p>
        <button v-if="!s.family" @click="save({desktop:!notes.desktop})">{{notes.desktop?'关闭桌面提醒':'开启 Windows 桌面提醒'}}</button>
        <p v-if="!s.family">供餐前10分钟、院内选餐截止前30分钟和计时结束时提醒。桌面通知不显示个人信息。</p>
        <label>要办的事<input v-model="text" maxlength="80" placeholder="买鸡蛋、准备午餐…"></label>
        <p v-if="request.includes('提醒我')&&!due">{{request}}，请选具体日期和时间。</p>
        <label>提醒时间{{/提醒我|计时/.test(request)?'':'（选填）'}}<input type="datetime-local" step="1" v-model="due"></label>
        <label v-if="due"><input type="checkbox" v-model="daily">每天重复</label>
        <button :disabled="!text.trim()" @click="add">确认添加</button>
        <article v-for="(t,i) in notes.tasks" :key="i">
          <b>{{t.done?'已办 · ':''}}{{t.text}}</b>
          <p v-if="t.due">{{t.daily?'每天 · ':''}}{{new Date(t.due).toLocaleString()}}</p>
          <button @click="complete(t)">{{t.done?'恢复':'完成'}}</button>
          <button @click="save({tasks:notes.tasks.filter(x=>x!==t)})">移除</button>
        </article>
        <button @click="reload">重新载入</button>
      </template>
      <template v-if="view==='expert'">
        <h1>营养师咨询</h1>
        <template v-if="experts.length&&person.access!=='view'">
          <select v-model="expert" aria-label="营养师">
            <option disabled :value="undefined">请选择营养师</option>
            <option v-for="p in experts" :key="p.id" :value="p.id">{{p.name}}</option>
          </select>
          <textarea v-model="letter" rows="4" maxlength="300" aria-label="咨询内容"/>
          <button :disabled="!letter.trim()||!expert" @click="send">核对并发送</button>
        </template>
        <p v-else-if="!busy">目前没有可咨询的营养师或授权不足。</p>
        <article v-for="r in requests" :key="r.id">
          <b>{{experts.find(p=>p.id===r.recipient)?.name||'原服务营养师'}} · {{r.status}}</b>
          <p>{{r.sent.replace('T',' ')}} · {{r.text}}</p>
          <p v-if="r.reply">营养师回复 · {{r.reply}}</p>
        </article>
      </template>
      <template v-if="view==='help'">
        <h1>请人帮忙</h1>
        <article v-for="r in progress" :key="r.id">
          <b>{{s.family?person.name:r.name}} · {{r.status}}</b>
          <p>{{r.text}}</p>
          <p v-if="r.reply">{{r.reply}}</p>
          <template v-if="s.family&&r.status!=='已回复'">
            <button v-if="r.status==='待受理'" @click="reply(r)">受理请求</button>
            <button v-if="person.access==='order'" @click="emit('close');forms.go('calendar')">帮{{person.name}}安排三餐</button>
            <textarea rows="2" maxlength="500" aria-label="给家人回复" v-model="r.draft"/>
            <button :disabled="!r.draft?.trim()" @click="reply(r,r.draft)">确认回复</button>
          </template>
        </article>
        <label v-if="s.bound"><input type="checkbox" v-model="institution">发给{{s.institution}}工作人员</label>
        <p v-if="institution">院方心愿 · {{s.institution}}</p>
        <p v-else-if="s.family">发给{{person.name}}</p>
        <select v-else-if="people.length" v-model="recipient" aria-label="选择家人">
          <option disabled :value="undefined">请选择家人</option>
          <option v-for="p in people" :key="p.family_id" :value="p.family_id">{{p.family_name}} · {{p.relationship}}</option>
        </select>
        <button v-else @click="emit('close');forms.go('family')">查看家人授权</button>
        <textarea rows="5" v-model="letter" maxlength="294" aria-label="留言内容"/>
        <button :disabled="!letter.trim()||(!s.family&&!institution&&!recipient)" @click="send">核对并发送</button>
        <button @click="emit('close');forms.go(institution?'wishes':'care')">查看留言和回复</button>
      </template>
      <template v-if="view==='photo'">
        <h1>拍照问我</h1>
        <select v-model="kind" aria-label="照片内容" @change="words=''">
          <option value="food">餐盘或冰箱食材</option><option value="label">食品包装和营养表</option>
          <option value="menu">纸质菜单</option><option value="notice">通知或文章</option>
        </select>
        <input type="file" accept="image/*" aria-label="拍照或选择图片" @change="selectPhoto">
        <img v-if="image" :src="image" alt="即将识别的照片">
        <button v-if="notes.ocr&&kind!=='food'" :disabled="!image" @click="recognize(true)">本地识别文字</button>
        <button v-if="notes.food_local&&kind==='food'" :disabled="!image" @click="recognize(true)">本地识别食材</button>
        <button v-if="notes.vision" :disabled="!image" @click="recognize(false)">使用外部识别服务</button>
        <p v-else-if="kind==='food'?!notes.food_local:!notes.ocr">图片识别服务未配置。可手动填写，或选择纸质菜单、通知识别文字。</p>
        <label>请核对文字，照片无法确认过敏原<textarea rows="5" v-model="words" maxlength="500"/></label>
        <template v-if="words.trim()">
          <button @click="speak(words,{onError:m=>error=m})">读给我听</button>
          <template v-if="kind==='label'">
            <p style="white-space:pre-line">{{labelText}}</p>
            <button @click="speak(labelText,{onError:m=>error=m})">听配料核对结果</button>
          </template>
          <button v-if="kind==='food'" @click="start('kitchen',words)">用这些食材找菜谱</button>
          <button v-if="kind==='food'&&s.senior" @click="record">核对饮食记录</button>
          <button @click="emit('write','请用简单的话解释以下文字，仅作阅读参考：'+words)">请膳知解释</button>
        </template>
      </template>
      <template v-if="view==='kitchen'">
        <h1>家庭厨房</h1>
        <button @click="start('photo')">拍下冰箱食材</button>
        <button v-if="dinner" @click="emit('dismiss')">结束晚饭提醒</button>
        <label>已有食材<input v-model="ingredients" placeholder="鸡蛋、白菜"></label>
        <button @click="search()">查找家常菜谱</button>
        <template v-if="dish">
          <h2>{{dish.name}}</h2>
          <img v-if="dish.image" :src="dish.image" :alt="dish.name">
          <p v-if="steps.length">{{step+1}} / {{steps.length}} · {{steps[step]}}</p>
          <p v-if="!dish.method">暂缺详细做法。</p>
          <template v-if="steps.length">
            <button :disabled="!step" @click="advance(-1)">上一步</button>
            <button @click="advance(0)">再说一遍</button>
            <button :disabled="step===steps.length-1" @click="advance(1)">下一步</button>
            <button @click="handsFree?stopKitchen():(handsFree=true,listen())">{{handsFree?'停止连续语音':'开启连续语音'}}</button>
            <button v-if="!handsFree" @click="listen">语音控制</button>
          </template>
          <template v-if="activeTimer">
            <p>{{activeTimer.text}} · {{seconds?`${Math.floor(seconds/60)}分${seconds%60}秒`:'时间到了'}}</p>
            <button @click="complete(activeTimer)">{{seconds?'取消计时':'知道了'}}</button>
          </template>
          <template v-else>
            <label>计时（分钟）<input type="number" min="1" max="240" v-model="minutes"></label>
            <button :disabled="!(minutes>=1&&minutes<=240)" @click="setTimer">确认开始计时</button>
          </template>
          <label>用餐人数<input type="number" min="1" max="20" v-model="count"></label>
          <p v-if="dish.nutrition?.serving_size_g&&count>0">按每人一份估算，成菜共 {{Math.round(count*dish.nutrition.serving_size_g)}} 克</p>
          <p v-if="dish.ingredients">{{missing.length?'还需核对或补买：'+missing.join('、'):'食材名称已匹配，请再核对用量。'}}</p>
          <button v-if="missing.length" @click="start('tasks','买菜清单：'+missing.join('、'))">核对买菜清单</button>
          <button :disabled="!Number.isInteger(count)||count<1||count>20" @click="rememberDish">记住这道菜</button>
          <button @click="forget">清除厨房记忆</button>
        </template>
        <button v-for="d in recipes" :key="d.id" @click="choose(d)">{{d.name}}</button>
      </template>
    </fieldset>
  </section>
</template>
<style scoped>
.toolsPanel fieldset{min-width:0;border:0;padding:0}
.toolsPanel label{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:14px 0;min-height:52px}
.toolsPanel input:not([type=checkbox]),.toolsPanel select{font:inherit;min-height:56px;width:100%;max-width:100%;min-width:0;box-sizing:border-box;border:1px solid #63816f;background:white;color:#163327;border-radius:6px;padding:6px}
.toolsPanel input[type=checkbox]{width:28px;height:28px}
.toolsPanel img{width:100%;max-height:360px;object-fit:contain}
.toolsPanel fieldset button{background:#e0eee5;width:100%;margin:10px 0;min-height:60px}
.toolsPanel fieldset button:first-of-type{background:#116344;color:white}
.toolsPanel article{padding:12px 0;border-top:1px solid #acc3b8}
</style>
