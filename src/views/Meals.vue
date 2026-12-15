<script setup lang="js">
import {computed,ref,onMounted} from 'vue'
import {Sunrise,Sun,Moon,CalendarDays,ChefHat,Store,Bike,Bot,BookOpen,ChevronLeft,ChevronRight,NotebookPen,ArrowRight,LayoutGrid,RefreshCw,Utensils,Building2,Search,Mic,X,Plus,Trash2,HeartPulse,ClipboardList} from 'lucide-vue-next'
import {offset,label} from '../lib/daily'
import {voiceInput} from '../lib/speech'
const props=defineProps(['data','forms','large'])
const s=computed(()=>props.data)
const person=computed(()=>s.value.people.find(p=>p.id===s.value.id))
const home=s.value.page==='home', menu=s.value.page==='menu', records=s.value.page==='records'
const calendar=s.value.page==='calendar', picker=menu||s.value.page==='recipes'
const icons=[Sunrise,Sun,Moon]
const nutrients={energy_kcal:['能量','千卡'],protein_g:['蛋白质','克'],fat_g:['脂肪','克'],carb_g:['碳水','克'],sodium_mg:['钠','毫克']}
const feelings={like:'喜欢',normal:'一般',dislike:'不喜欢'}
const slot=ref(s.value.askMeal), turn=ref(0), group=ref(''), q=ref(''), busy=ref(false), error=ref('')
const simple=ref(localStorage.getItem('daily-simple')==='true')
const row=computed(()=>s.value.rows.find(r=>r.key===slot.value))
const currentMenu=computed(()=>s.value.menus.find(m=>m.meal_type===slot.value))
const list=computed(()=>menu?currentMenu.value?.items||[]:s.value.catalog)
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
const selected=computed(()=>list.value.filter(d=>chosen.value.includes(d.id)))
const modal=ref(), kind=ref(''), items=ref([]), feeling=ref('normal'), note=ref('')
const go=(page,day=s.value.day,key=slot.value,mode='')=>props.forms.go(page,day,key,mode)
function loadSelection(){
  const existing=menu?row.value.ordered:row.value.planned
  chosen.value=(existing?.items||[]).map(i=>i.dish?.id||i.id).filter(id=>list.value.some(d=>d.id===id))
}
function changeSlot(key){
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
  slot.value=key
  kind.value=type
  error.value=''
  if(type==='记一餐'){
    const r=row.value
    const source=r.actual||r.ordered||r.planned
    items.value=(source?.items||[]).map(i=>({name:i.dish?.name||i.name,
      dish_id:r.actual?i.dish_id:i.dish?.id||i.id,servings:i.servings||1}))
    if(!items.value.length)items.value.push({name:'',servings:1})
    feeling.value=r.actual?.feeling||'normal'
    note.value=r.actual?.note||''
  }
  if(!modal.value.open)modal.value.showModal()
}
async function save(){
  if(busy.value)return
  busy.value=true
  error.value=''
  const id=s.value.id, date=s.value.day, meal_type=slot.value
  try{
    if(kind.value==='记一餐'){
      await props.forms.write('/personal/records/'+id,{record_date:date,meal_type,items:items.value,feeling:feeling.value,note:note.value})
    }else if(menu){
      await props.forms.write('/dining/orders/'+id,{menu_date:date,meal_type,dish_ids:chosen.value},'POST')
    }else{
      await props.forms.write('/personal/plans/'+id,{plan_date:date,meal_type,dish_ids:chosen.value})
    }
    modal.value.close()
    go('calendar')
  }catch(e){error.value=e.message}finally{busy.value=false}
}
function compact(){
  simple.value=!simple.value
  localStorage.setItem('daily-simple',String(simple.value))
}
function listen(){voiceInput(text=>q.value=text,alert,()=>{})}
onMounted(()=>{
  if(picker)loadSelection()
  if(records&&s.value.activeRecord&&s.value.day<=s.value.today)show('记一餐',s.value.activeRecord)
})
</script>

<template>
  <div class="daily szMeals" :class="{big:large}">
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
      <button v-if="simple" @click="go(s.bound?'menu':'recipes',s.featureDay,s.focus)"><Utensils/>{{s.bound?'院内选餐':'挑选菜谱'}}{{s.featureDay!==s.day?' · '+label(s.featureDay):''}}<ChevronRight/></button>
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
      <p v-if="menu">{{person.context.institution_name||'尚未选择供餐机构'}} · {{currentMenu?.open?'截止 '+currentMenu.deadline.replace('T',' ').slice(0,16):currentMenu?'选餐已截止':'本餐暂无菜单'}}</p>
      <button v-if="menu&&!s.bound" class="soft" @click="go('service')">选择机构与就餐方式</button>
      <div class="find"><Search/><input v-model="q" type="search" aria-label="搜索菜谱" placeholder="搜索菜名或食材"><button @click="listen" title="语音搜索"><Mic/></button></div>
      <div v-if="menu&&recommended.length" class="inline between szPicks">
        <b>为{{s.family?person.name:'您'}}推荐 · {{recommended.length}} 道</b>
        <button class="soft" :aria-pressed="recommendedOnly" @click="recommendedOnly=!recommendedOnly;group=q=''">{{recommendedOnly?'查看全部菜品':'只看推荐'}}</button>
      </div>
      <button v-if="menu&&!currentMenu" class="soft" @click="go('menu',offset(s.day,1))">查看次日菜单<ChevronRight/></button>
      <div class="chips"><button v-for="c in ['',...groups]" :key="c" :aria-pressed="group===c" @click="group=c">{{s.categories[c]||c||'全部'}}</button></div>
      <details v-if="(menu?currentMenu?.excluded:s.excluded)?.length">
        <summary>查看不适合的菜品及原因</summary>
        <p v-for="d in menu?currentMenu.excluded:s.excluded" :key="d.name">{{d.name}} · {{d.reasons.join('、')}}</p>
      </details>
    </template>
    <template v-if="picker||(home&&!simple&&!s.bound&&list.length)">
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
          <button v-if="picker" :aria-pressed="chosen.includes(d.id)" :disabled="(menu&&!currentMenu?.open)||s.day<s.today||(chosen.length>=5&&!chosen.includes(d.id))" @click="toggle(d)">{{chosen.includes(d.id)?'已选 · 移除':'加入这餐'}}</button>
        </article>
      </div>
      <p v-if="picker&&!filtered.length">暂无符合条件的餐食</p>
      <div class="szTray inline between" v-if="picker&&list.length">
        <span>已选 {{chosen.length}} / 5　{{selected.map(i=>i.name).join('、')}}</span>
        <button class="strong" :disabled="!chosen.length||(menu&&!currentMenu?.open)||s.day<s.today" @click="show(menu?'确认订餐':'保存计划',slot)">{{menu?'确认订餐':'保存计划'}}</button>
      </div>
    </template>
    <dialog ref="modal" aria-labelledby="mealHeading" @cancel="busy&&$event.preventDefault()">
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
          <div class="szFood" v-for="(i,n) in items" :key="n">
            <input aria-label="食物名称" placeholder="食物名称" maxlength="80" v-model.trim="i.name" @input="i.dish_id=null" required>
            <input aria-label="实际份数" type="number" v-model.number="i.servings" min="0.01" step="0.01" max="10" required>
            <button type="button" aria-label="移除食物" :disabled="items.length===1" @click="items.splice(n,1)"><Trash2/></button>
          </div>
          <button type="button" :disabled="items.length>=20" @click="items.push({name:'',servings:1})"><Plus/>添加食物</button>
          <label>感受<select v-model="feeling"><option value="like">喜欢</option><option value="normal">一般</option><option value="dislike">不喜欢</option></select></label>
          <label>备注<input v-model="note" maxlength="1000"></label>
        </template>
        <template v-else>
          <p v-if="menu">{{person.context.institution_name}} · {{person.context.mode==='delivery'?'送餐到家':s.bound?'院内用餐':'社区就餐'}} · {{person.context.mode==='community'?person.context.community_address:person.context.address}}</p>
          <p v-for="d in selected" :key="d.id">{{d.name}}</p>
          <p v-if="menu">参考金额 ¥{{selected.reduce((a,d)=>a+d.unit_price,0).toFixed(2)}}</p>
          <p v-if="menu?row.order:row.plan">确认后将替换本餐原有{{menu?'订单':'计划'}}</p>
        </template>
        <p role="alert" v-if="error">{{error}}</p>
        <button class="strong" :disabled="busy">{{busy?'保存中':kind==='记一餐'?'保存实际饮食':menu?'提交订单':'确认保存'}}</button>
      </form>
    </dialog>
  </div>
</template>
