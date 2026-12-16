<script setup lang="ts">
import {ref,nextTick,onMounted,computed} from 'vue'
import {Volume2,Type,Bell,ChevronRight,RefreshCw,HeartPulse,House,Bot,UserRound,ChevronLeft} from 'lucide-vue-next'
import {offset} from './lib/daily'
import FamilyAccess from './views/FamilyAccess.vue'
import './senior.css'
import AssistantPanel from './views/AssistantPanel.vue'
import DailyNav from './components/DailyNav.vue'
import Meals from './views/Meals.vue'
import FeatureIndex from './views/FeatureIndex.vue'
import Letters from './views/Letters.vue'
import VideoPlayer from './components/VideoPlayer.vue'
import type { VideoData,AssistantCitation } from './types'
import {speak,stopSpeech,watchSpeaking} from './lib/speech'
import './care.css'
import './daily.css'
import './account.css'

const token=ref(sessionStorage.getItem('shanzhi')||'')
const username=ref(''),password=ref(''),error=ref(''),busy=ref(false),mode=ref('')
const large=ref(localStorage.getItem('daily-large')==='true'),reading=ref(false)
const nav:Record<string,string>={'首页':'home','三餐':'calendar','菜谱':'recipes','家人':'family','我的':'me'}
const active=computed(()=>['menu','recipes'].includes(data.value.page)?'菜谱':data.value.section==='food'?'三餐':Object.keys(nav).find(k=>nav[k]===data.value.section))
function navigate(key:string){location.hash='#/'+(key==='菜谱'&&data.value.bound?'menu':nav[key])}
const state=ref<any>({page:'home',people:[],rows:[],choices:[]})
const data=state
const person=computed(()=>state.value.people.find((p:any)=>p.id===state.value.id))
const senior=computed(()=>!!data.value.senior)
const meals=ref<any>()
const choosing=ref(false)
const action=ref('')
const speed=ref(localStorage.getItem('senior-speed')||'0.9')
function voiceSpeed(){
  localStorage.setItem('senior-speed',speed.value)
  speak('您好，我是膳知。',{onError:alert})
}
async function setDisplay(value:string){
  if(busy.value||!person.value)return
  const target=person.value
  if(data.value.family&&!confirm(`确认帮${target.name}设置${value==='senior'?'长辈':'标准'}模式？`))return
  busy.value=true
  try{
    await forms.write('/family/display/'+target.id,{mode:value})
    choosing.value=false
    if(data.value.family){forms.toast('已为'+target.name+'保存模式',false);await forms.refresh()}
    else await forms.go('home')
  }catch(e:any){forms.toast(e.message,true)}finally{busy.value=false}
}
function command(raw:string){
  const text=raw.replace(/[，。？！?!\s]/g,'')
  const s=data.value
  if(!senior.value)return false
  if(/^(这个怎么操作|怎么操作|怎么用)$/.test(text)){
    speak(s.page==='home'?'点早餐、午餐或晚餐查看安排。上下滑动图片可以换一份。点就吃这一份，再核对并提交。':'点击页面上的按钮办理。点左上角返回首页，点我的可以查看全部功能。',{onError:alert})
  }else if(/^(我想让孩子帮忙|家人帮忙|找家人)$/.test(text))forms.go('family')
  else if(/^(明天吃什么|明天的安排)$/.test(text))forms.go('calendar',offset(s.today,1),'breakfast')
  else if(/^(我要自己做饭|自己做饭)$/.test(text)){
    if(s.bound)forms.toast('院内用餐请在菜单选菜，可咨询膳知做法',false)
    else{localStorage.setItem('cook:'+s.id,'yes');forms.go('recipes',s.today,s.askMeal)}
  }else if(/^(我的饭订好了吗|我订饭了吗|查看订单)$/.test(text))forms.go('orders',s.today)
  else if(/^(我?今天吃什么|帮我订[早午晚][饭餐]|我?不想吃.{1,12}|我想吃清淡一点|今天吃了一半|换一份|上一份|就吃这一份)$/.test(text)){
    if(s.page==='home')meals.value?.command(text)
    else{action.value=text;forms.go('home')}
  }else return false
  return true
}
const assistant=ref<InstanceType<typeof AssistantPanel>>()
const video=ref<VideoData>()
let forms:ReturnType<typeof import('./accountForms').mountForms>
function logout(){
  stopSpeech()
  sessionStorage.removeItem('shanzhi')
  location.replace('/')
}
async function open(user:any,registration=''){
  const roles:string[]=user?.roles||[]
  mode.value=registration||(roles.includes('admin')?'admin':roles.includes('institution')?'supplier':roles.includes('dietitian')?'nutrition':'personal')
  await nextTick()
  if(mode.value==='personal'){
    const {mountForms}=await import('./accountForms')
    forms=mountForms({user,token:token.value},logout,(s:any)=>{
      if(state.value.id!==s.id||state.value.page!==s.page){
        video.value=undefined
        window.scrollTo(0,0)
      }
      state.value=s
      if(s.page==='home'&&s.id&&!s.family){
        choosing.value=person.value?.display===null
        if(action.value)nextTick(()=>{meals.value?.command(action.value);action.value=''})
      }
    },()=>nextTick(()=>assistant.value?.openPanel()))
    await forms.refresh()
  }else{
    const module=mode.value==='admin'?await import('./management'):mode.value==='supplier'?await import('./supplier'):await import('./nutrition')
    await module.mount(token.value,logout)
  }
}
async function auth(){
  busy.value=true
  error.value=''
  try{
    const resume=!!token.value
    const r=resume?await fetch('/auth/me',{headers:{Authorization:'Bearer '+token.value}}):
      await fetch('/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:username.value.trim(),password:password.value})})
    const d=await r.json()
    if(!r.ok){
      sessionStorage.removeItem('shanzhi')
      token.value=''
      throw Error(resume?'请重新登录':d.detail)
    }
    if(!resume){
      token.value=d.access_token
      sessionStorage.setItem('shanzhi',token.value)
      history.replaceState(null,'','/')
    }
    password.value=''
    await open(resume?d:d.user)
  }catch(e:any){error.value=e.message}
  finally{busy.value=false}
}
function toggle(){large.value=!large.value;localStorage.setItem('daily-large',String(large.value))}
function read(){reading.value?stopSpeech():speak(document.querySelector('main')?.innerText||'',{onError:alert})}
async function reference(item:AssistantCitation){
  if(item.kind==='article')return forms.article(item.id)
  if(item.kind==='video'){
    try{
      const rows=await forms.read('/api/account/classroom')
      video.value=rows.find((v:VideoData)=>v.id===item.id)
    }catch(e:any){forms.toast(e.message,true)}
    return
  }
  return forms.dish(item.id)
}
onMounted(()=>{watchSpeaking(v=>reading.value=v);if(token.value)auth()})
</script>

<template>
  <main v-if="!mode" class="sign">
    <form @submit.prevent="auth">
      <h1><img src="/art/mark.svg" alt="">膳知</h1>
      <label>账号<input autocomplete="username" required v-model="username"></label>
      <label>密码<input type="password" autocomplete="current-password" required v-model="password"></label>
      <p role="alert" v-if="error">{{error}}</p>
      <button class="primary" :disabled="busy">{{busy?'正在登录':'登录'}}</button>
      <div><button type="button" :disabled="busy" @click="open(null,'supplier')">机构入驻</button><button type="button" :disabled="busy" @click="open(null,'nutrition')">营养师注册</button></div>
    </form>
  </main>
  <div v-else :class="{unified:mode==='personal','large-font':large,senior}">
    <header v-if="mode==='personal'" class="daily daybar" :class="{big:large}">
      <div class="bound">
        <button class="wordmark" @click="navigate('首页')"><img src="/art/mark.svg" alt="">膳知</button>
        <nav v-if="senior" class="elderNav" aria-label="长辈导航">
          <button :aria-current="data.page==='home'?'page':undefined" @click="forms.go('home')"><House/>首页</button>
          <button @click="assistant?.openPanel()"><Bot/>问膳知</button>
          <button :aria-current="data.page==='me'?'page':undefined" @click="forms.go('me')"><UserRound/>我的</button>
        </nav>
        <DailyNav v-else :active="active" @navigate="navigate"/>
        <div class="tools"><button @click="toggle" :aria-pressed="large"><Type/>大字</button><button @click="read"><Volume2/>{{reading?'停止':'朗读'}}</button><button aria-label="消息与授权" title="消息与授权" @click="forms.go('messages')"><Bell/><b v-if="data.pending">{{data.pending}}</b></button></div>
      </div>
    </header>
    <main :class="{accountMain:mode==='personal'}">
      <template v-if="mode==='personal'">
        <button v-if="senior&&data.page!=='home'" class="elderBack" @click="forms.go('home')"><ChevronLeft/>返回首页</button>
        <section v-if="choosing&&person&&!data.family&&data.page==='home'" class="chooseMode">
          <h1>您想怎么使用膳知？</h1>
          <button :disabled="busy" @click="setDisplay('senior')">长辈模式 · 大图选餐</button>
          <button :disabled="busy" @click="setDisplay('standard')">标准模式 · 完整首页</button>
          <p>以后可在「我的」切换。</p>
        </section>
        <div class="context" v-if="data.name&&(data.family||data.page!=='home')">
          <label v-if="data.family&&person">正在协助
            <select :value="data.id" @change="forms.switchPerson(Number(($event.target as HTMLSelectElement).value))">
              <option v-for="p in data.people" :key="p.id" :value="p.id">{{p.name}}</option>
            </select>
          </label>
          <span v-else>{{data.name}}</span>
          <span>{{data.bound?data.institution:data.family?'家属协助':'居家饮食'}}</span>
          <a href="#/well"><HeartPulse :size="18"/>健康</a>
          <button v-if="['home','orders'].includes(data.page)" @click="forms.refresh()" title="刷新进度" aria-label="刷新进度"><RefreshCw/></button>
        </div>
        <p v-if="data.failure" role="alert">{{data.failure}} <button @click="forms.refresh()">重试</button> <button @click="logout">退出登录</button></p>
        <template v-else-if="person&&!(choosing&&!data.family&&data.page==='home')">
          <section v-if="data.page==='me'||(data.family&&data.page==='family')" class="accountLinks modeLinks">
            <template v-if="data.family">
              <b>{{person.name}} · {{person.access==='view'?'日常关注':person.access==='manage'?'辅助管理':'代为选餐'}}</b>
              <button v-if="person.access!=='view'" @click="setDisplay(person.display==='senior'?'standard':'senior')">帮{{person.name}}切换到{{person.display==='senior'?'标准':'长辈'}}模式</button>
            </template>
            <template v-else>
              <button @click="setDisplay(senior?'standard':'senior')">切换到{{senior?'标准':'长辈'}}模式</button>
              <label>朗读速度 <select v-model="speed" @change="voiceSpeed"><option value="0.7">慢一些</option><option value="0.9">正常</option><option value="1.1">快一些</option></select></label>
              <a href="#/orders">我的订单<ChevronRight/></a><a href="#/calendar">我的三餐<ChevronRight/></a>
              <a href="#/health">我的身体情况<ChevronRight/></a><a href="#/family">我的家人<ChevronRight/></a>
            </template>
          </section>
          <FamilyAccess v-if="data.page==='family'" :forms="forms" :key="data.id" :pid="data.id" :family="data.family"/>
          <section class="accountLinks" v-if="data.page==='lessons'">
            <h1>膳知小课堂</h1>
            <button v-for="v in data.videos" :key="v.id" class="primary" @click="video=v">{{v.title}} · {{v.duration}} 秒</button>
          </section>
          <Letters v-if="['care','wishes'].includes(data.page)" :key="data.page+data.id" :data="data" :forms="forms"/>
          <Meals ref="meals" v-if="['home','calendar','menu','recipes','records'].includes(data.page)" :key="[data.page,data.day,data.id,senior,data.serviceHome,data.page==='home'?'':data.askMeal].join('-')" :data="data" :forms="forms" :large="large" :voice-action="command"/>
          <FeatureIndex v-if="data.page==='all'" :key="data.id" :data="data"/>
          <div v-if="['food','well','me','family'].includes(data.page)" class="accountLinks">
            <a href="#/all" v-if="data.page==='me'">全部功能<ChevronRight/></a>
            <h1 v-if="['food','well','all'].includes(data.page)">{{data.page==='food'?'饮食安排':data.page==='all'?'全部功能':'健康服务'}}</h1>
            <a href="#/well" v-if="data.page==='me'">健康服务<ChevronRight/></a>
            <a v-for="[path,label] in data.links" :key="path" :href="'#/'+path">{{label}}<ChevronRight/></a>
          </div>
          <VideoPlayer v-if="video" :video="video" @close="video=undefined"/>
          <AssistantPanel ref="assistant" :key="data.id" :command="senior?command:undefined" :inline-only="senior||(!data.bound && !data.family)"
            :ctx="{role:data.family?'family':'elder',resident:data.id,date:data.askDay,meal:data.askMeal}"
            :account="forms.assistant" :notify="text=>forms.toast(text,false)" :speak="speak" @reference="reference"/>
        </template>
      </template>
      <div id="accountBody"></div>
    </main>
    <div id="toast" role="status"></div><div id="supplierToast" role="status"></div><div id="consoleToast" role="status"></div>
  </div>
</template>
