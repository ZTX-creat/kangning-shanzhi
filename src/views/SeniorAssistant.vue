<script setup>
import {computed,nextTick,onUnmounted,ref,watch} from 'vue'
import {feedbackDraft} from '../lib/companionDay'
import {ChevronLeft,ChevronRight,History,Mic,Keyboard,Volume2,Square,Send,Trash2,Utensils,ClipboardList,Undo2} from 'lucide-vue-next'
import {voiceInput,speak,stopSpeech} from '../lib/speech'
import {answerTasks,normalize,combined,spokenMeals} from '../lib/mealQuestions'
import {Camera,Bell} from 'lucide-vue-next'
import AssistantTools from './AssistantTools.vue'

const props=defineProps(['data','meals','forms','command','large','extra'])
const emit=defineEmits(['reference','toggle','notes'])
const tools=ref(),continuous=ref(false)
const shortcuts={memory:'膳知记住了什么',tasks:'提醒与买菜清单',kitchen:'家庭厨房',plan:'提前安排三餐',help:'请人帮忙',expert:'营养师咨询与回复'}
const dialog=ref(), body=ref(), field=ref()
const view=ref('start'), input=ref(''), preview=ref(''), error=ref('')
const listening=ref(false),reading=ref(false),busy=ref(false)
const history=ref([]),answer=ref(), question=ref('')
const slot=computed(()=>props.meals?.slot||props.data.askMeal)
const ctx=computed(()=>({role:'elder',resident:props.data.id,date:props.data.askDay,meal:slot.value}))
const person=computed(()=>props.data.people.find(p=>p.id===props.data.id)?.name)
const dinnerKey=`dinner:${props.data.owner}:${props.data.id}`
const dinner=ref(localStorage.getItem(dinnerKey)===props.data.today)
function setDinner(on){
  dinner.value=on
  if(on)localStorage.setItem(dinnerKey,props.data.today)
  else localStorage.removeItem(dinnerKey)
}
watch(()=>props.data.today,()=>setDinner(false))
function checkPlate(){
  const deck=props.meals?.deckRef
  if(!deck||answer.value.plate!==JSON.stringify([props.data.day,slot.value,deck.describe().names,deck.describe().price])){
    error.value='餐盘有变化，请回首页重新核对。'
    return
  }
  close()
  deck.command('就吃这一份')
}
const groups=[
  ['查三餐',['帮我订午饭','今天午餐几点截止','昨天午餐花了多少钱','明天吃什么','今天吃了多少','今天吃了一半','最近七天吃得怎么样']],
  ['看餐盘',['这份多少钱','这份营养怎么样','为什么推荐这份','换个便宜点的','我不想吃鱼','撤销换菜']],
  ['找服务',['这个怎么操作','找家人','我要自己做饭','查看健康档案','打开健康知识','我想看健康视频']],
  ['问知识',['明天有什么适合我的菜？','我对鱼过敏，能吃清蒸鱼吗？','想补钙吃什么？','为什么这道菜被排除了？']]
]
let abort,session=0,recording=0
function quiet(){
  recording++
  abort?.()
  abort=undefined
  listening.value=reading.value=false
  stopSpeech()
}
function page(next){
  if(tools.value?.locked)return
  if(next==='start')tools.value?.reset()
  quiet()
  view.value=next
  error.value=''
  nextTick(()=>{
    if(body.value)body.value.scrollTop=0
    if(next==='write')field.value?.focus()
  })
}
function close(){
  if(tools.value?.locked)return
  continuous.value=false
  tools.value?.reset()
  ++session
  quiet()
  busy.value=false
  dialog.value?.close()
}
function openPanel(target,text){
  if(dialog.value?.open)return
  answer.value=null
  page('start')
  dialog.value.showModal()
  if(target==='question')ask(text)
  else if(target)tools.value.start(target)
}
defineExpose({openPanel})
onUnmounted(close)
function read(text,resume=false){
  if(reading.value){quiet();return}
  quiet()
  reading.value=true
  speak(text,{onEnd:()=>{
    reading.value=false
    if(resume&&continuous.value&&dialog.value?.open&&!document.hidden){page('start');listen()}
  },onError:m=>{reading.value=false;error.value=m}})
}
function listen(){
  if(listening.value){
    const words=preview.value
    quiet()
    if(words){input.value=words;page('write')}
    else error.value='没有听到声音，请再说一次。'
    return
  }
  quiet()
  const id=recording
  preview.value=error.value=''
  listening.value=true
  abort=voiceInput(text=>{
    if(recording!==id)return
    preview.value=text
    ask(text,true)
  },message=>{if(id===recording)error.value=message},()=>{
    if(id!==recording)return
    listening.value=false
    if(!error.value)error.value='没听清，您可以再说一次。'
  },text=>{if(id===recording)preview.value=text})
  if(!abort)listening.value=false
}
async function run(fn){
  if(busy.value)return
  const id=++session
  busy.value=true
  error.value=''
  try{await fn(()=>id===session)}
  catch(e){if(id===session)error.value=e.message||'暂时无法查询，请稍后再试。'}
  finally{if(id===session)busy.value=false}
}
function records(){
  page('history')
  history.value=[]
  run(async active=>{
    const r=await props.forms.assistant.history(ctx.value)
    if(active())history.value=r.messages
  })
}
function clear(){
  if(!confirm('确认清空您的膳知对话记录吗？'))return
  run(async active=>{
    await props.forms.assistant.clear(ctx.value)
    if(active()){history.value=[];answer.value=null}
  })
}
function reference(item){close();emit('reference',item)}
function follow(){
  const {page:target,day}=answer.value
  close()
  if(target)props.forms.go(target,day)
}
function ask(raw,spoken=false){
  const text=raw.trim()
  if(!text||busy.value)return
  quiet()
  const clean=normalize(text)
  const sensitive=!/^(我的)?(过敏信息|过敏和禁忌)$/.test(clean)&&/过敏|禁忌|医生|不适|难受|药|噎|疼|呼吸|胸痛|胸口痛|昏倒|晕倒|意识|抽搐|窒息|喘不|出血|叫不醒|肿|中风|无力|说话不清|误服/.test(text)
  if(/^(停止|等一下|别说了|结束对话)$/.test(clean)){close();return}
  if(!sensitive&&/^(刚才说的什么|你刚才说什么|再说一遍|再读一遍)$/.test(clean)&&answer.value?.text){
    page('answer')
    read(answer.value.text)
    return
  }
  if(!sensitive&&/^(好|行|可以)?就(吃)?这(个|份|一份)/.test(clean)&&/晚餐|女儿|闺女/.test(clean)){
    const deck=props.meals?.deckRef?.describe()
    setDinner(true)
    question.value=text
    input.value=''
    answer.value={title:deck?'先核对这餐':'准备晚饭',plate:deck&&JSON.stringify([props.data.day,slot.value,deck.names,deck.price]),
      text:(deck?`${deck.names}，${deck.price}。还未提交，请先确认。`:'没有可提交的餐盘。')+'晚饭先按两人准备，您可以拍下冰箱里的食材，也可以直接告诉我。',dinner:true}
    page('answer')
    if(spoken)read(answer.value.text)
    return
  }
  const target=sensitive||text.startsWith('请用简单的话解释以下文字')?'':spokenMeals(text).length||feedbackDraft(text,slot.value)?'journal':/^(膳知记住了什么|记住(?!这一份|这份)|我一直|这几天|最近几天)/.test(clean)?'memory':
    /拍照|识别图片|这些东西能做什么|上面写的什么|包装上|字太小了.*读/.test(clean)?'photo':
    /刚才.*(菜|做法)|继续做菜|下一步|再说一遍|帮我计时/.test(clean)?'kitchen':
    /提醒我|计时|备忘|买菜清单|今天的日程/.test(clean)?'tasks':
    /安排.*三餐|安排.*一周|提前订餐|三顿.*元|明天的?(饭|三餐).*安排|安排.*明天|照常安排|和平时一样|按平时/.test(clean)||
      (/明天|今天/.test(clean)&&new Set(clean.match(/早餐|午餐|晚餐/g)).size>=2&&/出去吃|外出|想喝|想吃|回来吃|多准备/.test(clean))?'plan':
    /咨询营养师|找营养师|营养师回复|菜太硬/.test(clean)?'expert':
    /请家人帮我|联系工作人员|申请补餐|让女儿帮/.test(clean)?'help':
    /能做什么|家里只有|家庭厨房|教我做/.test(clean)?'kitchen':''
  const mixed=!sensitive&&(/[，,。；？?！!]/.test(text)&&/不吃|不想吃|昨天|便宜/.test(text)&&/能做什么|家里只有/.test(text)||/这星期|这周|最近七天/.test(text)&&target==='plan')
  if(target&&!mixed){
    input.value=''
    tools.value.start(target,/^(膳知记住了什么|今天的日程|家庭厨房|买菜清单)$/.test(clean)?'':text)
    return
  }
  run(async active=>{
    const s=props.data
    const query=s.family?text.replace(/^(?:我)?(?:妈妈|爸爸|父亲|母亲|他|她)/,''):text
    let result=mixed?await combined(query,s,props.forms.read,slot.value,props.meals?.deckRef,active):null
    if(!active())return
    if(!result&&mixed){tools.value.start(target,text);return}
    if(!result&&!sensitive)result=await answerTasks(query,s,props.forms.read,slot.value,answer.value,props.meals?.deckRef,active)
    if(!active())return
    if(!result&&!sensitive&&props.meals?.prepareRecord(text)){input.value='';close();return}
    if(!result&&/^(我不会弄|这个怎么操作|怎么用|怎么操作)$/.test(clean)){
      result={title:'我带您操作',text:s.page==='home'?'先点早餐、午餐或晚餐。喜欢当前搭配，就点“就吃这一份”，再核对日期和价格。已经订好的饭可以点“查看订单”。':'点“返回”回到刚才的页面。也可以从“我的”进入全部功能。',button:'返回刚才的页面'}
    }
    const health=sensitive
    if(!result&&!health&&props.command(text)){input.value='';close();return}
    if(!result&&!health&&/订单|取餐码|送到|配送|退餐|取消订|订好了|订过|代订|花了多少钱/.test(text)){
      result={title:'请核对订单',text:'没能确定您要查哪一顿。可以在订单页选择日期查看，本次没有修改订单。',button:'查看订单',page:'orders',day:s.today}
    }
    if(!result){
      const r=await props.forms.assistant.send(ctx.value,text)
      if(!active())return
      result={title:r.mode==='deepseek'?'膳知 AI · DeepSeek':r.mode==='fallback'?'本地资料':'膳知提示',text:r.answer,citations:r.citations}
      if(/过敏|禁忌|医嘱/.test(text))Object.assign(result,{page:'health',button:'核对健康档案'})
    }
    question.value=text
    input.value=''
    answer.value=result
    page('answer')
    if(spoken)read(result.title+'。'+result.text,!sensitive)
  })
}
</script>

<template>
  <Teleport to="#task-alert">
    <button v-if="dinner&&data.page==='home'" class="assistState" @click="openPanel('kitchen')">{{data.rows?.find(r=>r.key==='lunch')?.order?'午餐已订好 · ':''}}继续准备两人晚饭<ChevronRight/></button>
    <button v-if="data.page==='home'&&tools?.progress?.length" class="assistState" @click="openPanel('help')">
      {{data.family?person:tools.progress[0].name}} · 用餐协助{{tools.progress[0].status}}<ChevronRight/>
    </button>
    <button v-if="tools?.current" class="due" @click="openPanel('tasks')"><Bell/>到时间了 · {{tools.current.text}}</button>
  </Teleport>
  <dialog ref="dialog" class="talk" :class="{big:large}" aria-label="问膳知" @cancel.prevent="close">
    <div class="shell">
      <header class="assistant-head">
        <button @click="view==='start'||busy?close():page('start')"><ChevronLeft/>返回</button>
        <b>问膳知</b>
        <button aria-label="切换大字" :aria-pressed="large" @click="emit('toggle')">大字</button>
        <button @click="close" aria-label="关闭问膳知">关闭</button>
      </header>
      <div ref="body" class="body" :aria-busy="busy">
        <p v-if="data.family">正在协助 · {{person}}</p>
        <AssistantTools ref="tools" :view="view" :data="data" :forms="forms" :meals="meals" :slot="slot" :dinner="dinner" @dismiss="setDinner(false)" @notes="emit('notes',$event)" @page="page" @close="close" @write="input=$event;page('write')"/>
        <p v-if="error" role="alert">{{error}}</p>
        <p v-if="busy" role="status">正在查询，请稍候…</p>
        <template v-else-if="view==='start'">
          <div class="welcome">
            <img src="/art/mark.svg" alt="">
            <h1>{{ listening?'我在听，您慢慢说':`${person||'您'}，您好！` }}</h1>
            <p aria-live="polite">{{listening?preview||'正在听您说话':'今天想问点什么？'}}</p>
            <button class="micro" :class="{on:listening}" @click="listen">
              <span><Square v-if="listening" :size="40"/><Mic v-else :size="52"/></span>
              {{listening?'停止并核对':'点一下，直接说'}}
            </button>
            <button v-if="listening" @click="quiet();continuous=false">取消录音</button>
            <div v-else class="pair">
              <button @click="page('write')"><Keyboard/>打字问</button>
              <button @click="tools.start('photo')"><Camera/>拍照问我</button>
            </div>
          </div>
          <div v-if="!listening" class="list">
            <button @click="ask('我今天吃什么')"><Utensils/>今天吃什么？<ChevronRight/></button>
            <button @click="ask('我的饭订好了吗')"><ClipboardList/>我的饭订好了吗？<ChevronRight/></button>
            <button class="more" @click="page('more')">更多问题<ChevronRight/></button>
          </div>
        </template>
        <template v-else-if="view==='write'">
          <h1>您想问什么？</h1>
          <textarea ref="field" v-model="input" maxlength="600" rows="4" aria-label="输入问题" @keydown.enter.exact.prevent="!$event.isComposing&&ask(input)"/>
          <button class="primary" :disabled="!input.trim()" @click="ask(input)"><Send/>发送问题</button>
        </template>
        <template v-else-if="view==='more'">
          <div class="list">
            <button @click="records"><History/>问答记录</button>
            <button @click="continuous=true;page('start');listen()"><Mic/>连续语音对话</button>
            <button v-for="(name,key) in shortcuts" :key="key" @click="tools.start(key)">{{name}}<ChevronRight/></button>
          </div>
          <section v-for="[title,items] in groups" :key="title" class="list">
            <h2>{{title}}</h2>
            <button v-for="item in items" :key="item" @click="ask(item)">{{item}}<ChevronRight/></button>
          </section>
        </template>
        <template v-else-if="view==='answer'">
          <p class="query">{{question}}</p>
          <h1>{{answer.title}}</h1>
          <img v-if="answer.photo" class="dish" :src="answer.photo" alt="餐盘中的一道菜">
          <p class="response" aria-live="polite">{{answer.text}}</p>
          <button v-if="answer.plate" class="primary" @click="checkPlate">核对这份餐</button>
          <button v-if="answer.exit" @click="close">退出对话，保留原安排</button>
          <button v-if="answer.dinner" @click="tools.start('photo')">拍下冰箱食材</button>
          <button v-if="answer.dinner" @click="tools.start('kitchen')">准备晚饭</button>
          <button v-if="answer.kitchen" @click="tools.start('kitchen',answer.kitchen)">去厨房看做法</button>
          <button v-if="answer.plan" class="primary" @click="tools.start('plan',answer.plan)">核对三餐安排</button>
          <button v-if="continuous" @click="continuous=false;quiet()">结束连续语音</button>
          <button v-if="answer.button" class="primary" @click="follow">{{answer.button}}</button>
          <button v-if="answer.canUndo&&meals?.deckRef" @click="ask('撤销换菜')"><Undo2/>撤销换菜</button>
          <div class="pair">
            <button @click="read(answer.text)"><Volume2/>{{reading?'停止':'听回答'}}</button>
            <button @click="page('start');listen()"><Mic/>接着说</button>
          </div>
          <button @click="page('write')"><Keyboard/>继续打字问</button>
          <div class="list">
            <button v-for="c in answer.citations" :key="c.cite" @click="reference(c)">{{c.title}}<ChevronRight/></button>
          </div>
        </template>
        <template v-else-if="view==='history'">
          <h1>问答记录</h1>
          <p v-if="!history.length&&!error">暂时没有问答记录</p>
          <article v-for="(msg,i) in history.slice().reverse()" :key="i">
            <b>{{msg.sender==='user'?'我':'膳知'}} · {{msg.created_at?.slice(0,10)}}</b>
            <p>{{msg.content}}</p>
            <button @click="read(msg.content)"><Volume2/>{{reading?'停止':'朗读'}}</button>
            <button v-for="c in msg.citations" :key="c.cite" @click="reference(c)">{{c.title}}<ChevronRight/></button>
          </article>
          <button v-if="history.length" @click="clear"><Trash2/>清空对话</button>
        </template>
      </div>
    </div>
  </dialog>
</template>

<style scoped>
.assistState{display:flex;align-items:center;justify-content:space-between;background:#e2f2e8;color:#154c36;border:0;width:100%;min-height:56px;padding:10px 16px;font:inherit;cursor:pointer}
.due{display:flex;gap:10px;align-items:center;min-height:60px;border:0;background:#ffedaf;color:#674109;font:inherit;overflow-wrap:anywhere;width:100%}
.talk{position:fixed;inset:0;margin:0;padding:0;border:0;width:100%;max-width:none;height:100dvh;max-height:none;background:#f6faf7;color:#163327;font-size:20px;line-height:1.55;overflow:hidden;overflow-wrap:anywhere}
.talk.big{font-size:24px}
:global(body:has(dialog.talk[open])){overflow:hidden}
.shell{display:flex;flex-direction:column;height:100%;max-width:680px;margin:auto}
.talk .assistant-head,.pair{display:flex;align-items:center;justify-content:space-between;gap:6px}
.talk .assistant-head{padding:calc(6px + env(safe-area-inset-top)) 12px 6px;border-bottom:1px solid #d4e3da;background:white;flex-wrap:wrap}
.talk .assistant-head b{margin-right:auto}
.body{overflow:auto;overscroll-behavior:contain;padding:16px 18px calc(24px + env(safe-area-inset-bottom));flex:1}
.talk button{font:inherit;min-height:56px;display:flex;align-items:center;justify-content:center;gap:7px;border:none;background:transparent;color:#135e43;padding:8px;cursor:pointer;border-radius:8px;max-width:100%;white-space:normal}
.talk button svg{flex:none}
.talk .assistant-head button{padding:4px;min-height:48px}
.talk button:active{background:#d2ebdd}
.talk button:focus-visible{outline:3px solid #955812}
.talk button:disabled{opacity:.5}
.talk h1,.talk h2{font-size:1.25em;line-height:1.35;margin:12px 0}
.talk p{white-space:pre-wrap;margin:6px 0 14px}
.talk [role=alert]{color:#8a360a}
.welcome{text-align:center;padding:clamp(0px,3vh,32px) 0 14px}
.welcome img{width:46px;height:46px}
.welcome p,.query{color:#456554}
.talk .micro{margin:14px auto;flex-direction:column;gap:14px;font-weight:700}
.micro span{width:114px;height:114px;border-radius:50%;background:#116344;color:white;display:grid;place-items:center;box-shadow:0 0 0 9px #dfefe6}
.micro.on span{background:#a23e26;box-shadow:0 0 0 9px #f8e3dc}
.pair{flex-wrap:wrap;margin:10px 0;gap:10px}
.pair button{background:#e4f1e9;flex:1 1 126px;padding:10px 3px}
.talk .list button,.talk .primary{width:100%;background:white;min-height:64px;padding:12px;margin:10px 0;border:1px solid #cbded2;text-align:left;justify-content:flex-start}
.list button svg:last-child{margin-left:auto}
.talk .list .more{justify-content:center;background:none;border:none}
.talk .list .more svg{margin:0}
.talk .primary{background:#116344;color:white;justify-content:center;font-weight:bold}
.talk textarea{box-sizing:border-box;width:100%;font:inherit;border:2px solid #57816e;border-radius:8px;padding:12px;resize:vertical}
.response,article{background:white;border:1px solid #dae7df;border-radius:8px;padding:16px;line-height:1.8;margin-bottom:14px}
.dish{display:block;width:100%;height:160px;object-fit:cover;border-radius:8px}
@media(max-height:660px){.welcome{padding:0}.welcome img{display:none}.talk .micro{margin:6px auto}}
@media(max-width:360px){.talk .assistant-head{padding-inline:4px;gap:2px}.body{padding-inline:12px}.talk .list button{padding-inline:8px}}
</style>
