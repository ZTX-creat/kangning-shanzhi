<script setup>
import {computed,ref,onMounted,onUnmounted} from 'vue'
import {offset} from '../lib/daily'
import {normalize} from '../lib/mealQuestions'
const props=defineProps(['data','forms','notes','request'])
const s=props.data
const target=s.people.find(p=>p.id===s.id)
const request=normalize(props.request||'')
const needs=request.split(/(?=早餐|午餐|晚餐)/)
const usual=/照常安排|和平时一样|按平时/.test(request)
const menu=!!(s.bound||s.serviceHome||s.page==='menu')
const permitted=!s.family||target.access==='order'||(!menu&&target.access==='manage')
const rows=ref([]),busy=ref(false),error=ref(''),date=ref(offset(s.today,request.includes('后天')?2:request.includes('今天')||usual&&!request.includes('明天')?0:1))
const length=ref(/三天|3天/.test(request)?3:/周|七天|7天/.test(request)?7:1)
const budget=ref(props.request?.match(/(?:不超过|预算|不要超过)(\d+)元/)?.[1]||'')
const groups=[['staple','porridge'],['meat','egg','bean'],['vegetable'],['soup']]
const names={breakfast:'早餐',lunch:'午餐',dinner:'晚餐'}
const chosen=computed(()=>rows.value.filter(r=>r.chosen&&!r.status))
const cost=r=>r.picks.reduce((c,d)=>c+Math.round(Number(d.unit_price)*100),0)
const total=computed(()=>chosen.value.reduce((c,r)=>c+cost(r),0)/100)
let active=true
onUnmounted(()=>{active=false})
const url=day=>menu?`/dining/orders/${s.id}?menu_date=${day}`:`/personal/plans/${s.id}?plan_date=${day}`
const exists=(list,key)=>list.find(r=>r.meal_type===key&&r.status!=='cancelled')
async function generate(){
  if(busy.value||!date.value)return
  busy.value=true
  rows.value=[]
  error.value=''
  const recent=new Set()
  try{
    for(let i=0;i<length.value&&active;i++){
      const day=offset(date.value,i)
      const [orders,plans,info]=await Promise.all([
        props.forms.read(`/dining/orders/${s.id}?menu_date=${day}`),
        props.forms.read(`/personal/plans/${s.id}?plan_date=${day}`),
        menu?props.forms.read(`/dining/menus/${s.id}?menu_date=${day}`):null])
      for(const [key,label] of Object.entries(names)){
        if(!active)return
        const prev=exists(orders,key)||exists(plans,key)
        const row={key,label,day,chosen:false,place:info?.context?.institution_name,inst:info?.context?.institution_id}
        const phrase=needs.find(p=>p.startsWith(label))||''
        const away=/出去吃|外出|在外面吃|不在家吃|不订/.test(phrase)
        const guests=/多准备|回来吃|两人|两个人|女儿回来|闺女回来/.test(phrase)
        if(prev)row.status=(exists(orders,key)?'已订':'已有计划，未下单')+' · '+prev.items.map(i=>i.dish?.name||i.name).join('、')+
          (away||guests?'。原安排未修改，请单独核对。':'')
        else if(away)row.status='外出用餐，本次跳过'
        else if(guests)row.status='需要多人份，本次跳过。请在家庭厨房调整人数或联系餐厅。'
        else{
          const offer=menu?info.meals.find(m=>m.meal_type===key):await props.forms.read(`/personal/recommendations/${s.id}?plan_date=${day}&meal_type=${key}`)
          if(menu&&(!offer?.open||Date.parse(offer.deadline)<=Date.now()))row.status=offer?'已截止或未开放':'未发布菜单'
          else{
            const dislikes=phrase.match(/(?:不吃|不想吃)(.+)/)?.[1]
            const prefer=phrase.match(/(?:想喝|想吃|要有)(.+)/)?.[1]
            row.help=/帮我选|代订|让家人|让女儿/.test(phrase)
            const allowed=offer.items.filter(d=>d.eligible!==false&&d.remaining!==0&&(!menu||d.unit_price!=null)&&(!dislikes||!(d.name+d.ingredients).includes(dislikes)))
            const preferences=props.notes.enabled?[props.notes.preferences,props.notes.until>=day?props.notes.temporary:''].join(' '):''
            const score=d=>Number(recent.has(d.id))*4+(preferences.includes(d.name)?(/不喜欢|不吃/.test(preferences.split(d.name)[0].slice(-4))?6:-6):0)
            const wanted=d=>Number(!!prefer&&d.name.includes(prefer))
            row.pools=groups.map(group=>allowed.filter(d=>group.includes(d.category)).sort((a,b)=>
              wanted(b)-wanted(a)||(budget.value&&menu?a.unit_price-b.unit_price:score(a)-score(b)))).filter(g=>g.length)
            row.picks=row.pools.map(pool=>pool[0])
            row.picks.forEach(d=>recent.add(d.id))
            if(!row.picks.length)row.status=info?.message||offer.message||'暂无合适的搭配'
            else if(prefer&&!row.picks.some(wanted))row.helpText=`暂时没有找到“${prefer}”，以下替代搭配需要您核对。`
            else row.chosen=permitted&&length.value===1&&!row.help&&(!needs.some(p=>/^(早餐|午餐|晚餐)/.test(p))||!!phrase)
          }
        }
        rows.value.push(row)
      }
    }
  }catch(e){error.value=e.message}finally{busy.value=false}
}
onMounted(generate)
async function verify(r){
  try{
    const found=exists(await props.forms.read(url(r.day)),r.key)
    const ids=found?.items.map(i=>i.dish?.id??i.id)
    r.status=!found?'暂未查到，请重新生成后核对':ids.length===r.picks.length&&r.picks.every(d=>ids.includes(d.id))?'已核实安排':'已有不同安排，请查看三餐'
    r.unknown=false
  }catch{r.status='结果待核实，请勿重复提交';r.unknown=true}
}
async function submit(){
  if(busy.value||!permitted||!chosen.value.length)return
  if(!confirm(`为${target.name}${menu?'订':'保存'}以下${chosen.value.length}餐${menu?'，合计'+total.value+'元':'居家计划'}？\n`+
    chosen.value.map(r=>r.day+r.label+' '+r.picks.map(d=>d.name).join('、')).join('\n')))return
  busy.value=true
  for(const r of [...chosen.value]){
    if(!active)break
    const body={meal_type:r.key,expected_revision:'',dish_ids:r.picks.map(d=>d.id)}
    r.chosen=false
    try{
      if(menu)await props.forms.write('/dining/orders/'+s.id,{...body,menu_date:r.day,expected_cents:cost(r),expected_institution:r.inst},'POST')
      else await props.forms.write('/personal/plans/'+s.id,{...body,plan_date:r.day})
      await verify(r)
      if(r.unknown)break
    }catch(e){
      if(e instanceof TypeError){await verify(r);break}
      r.status='未提交成功 · '+e.message
    }
  }
  busy.value=false
}
defineExpose({busy})
</script>
<template>
  <h1>{{target.name}} · {{menu?'提前订餐':'居家三餐计划'}}</h1>
  <p v-if="usual">按平时的偏好搭配，已安排的餐次保持不变。</p>
  <fieldset :disabled="busy">
    <label>从哪天开始<input type="date" v-model="date" :min="s.today" @change="rows=[]"></label>
    <select v-model="length" aria-label="天数" @change="rows=[]"><option :value="1">一天</option><option :value="3">三天</option><option :value="7">一周</option></select>
    <label v-if="menu">所选餐费预算（元）<input type="number" min="0" v-model="budget" placeholder="不限"></label>
    <button @click="generate">重新搭配</button>
    <p v-if="!permitted">当前授权只允许查看此安排。</p>
    <p v-if="error" role="alert">{{error}}</p>
    <article v-for="r in rows" :key="r.day+r.key">
      <label><input v-if="!r.status" type="checkbox" v-model="r.chosen" :disabled="!permitted">{{r.day}} {{r.label}} {{r.place}}</label>
      <p v-if="r.status" role="status">{{r.status}}</p>
      <p v-else-if="r.help">留给家人选，未发出请求。</p>
      <p v-else-if="r.helpText">{{r.helpText}}</p>
      <button v-if="r.unknown" @click="verify(r)">核实这一餐</button>
      <template v-if="r.picks?.length">
        <select v-for="(pool,i) in r.pools" :key="i" :aria-label="r.label+'菜品'+(i+1)" v-model="r.picks[i]" :disabled="!!r.status">
          <option v-for="d in pool" :key="d.id" :value="d">{{d.name}}{{menu?' · '+d.unit_price+'元':''}}</option>
        </select>
        <b v-if="menu">{{cost(r)/100}} 元</b>
        <p v-if="r.picks.every(d=>d.nutrition?.energy_kcal!=null)">按每道一份估算 {{Math.round(r.picks.reduce((n,d)=>n+Number(d.nutrition.energy_kcal),0))}} 千卡</p>
      </template>
    </article>
    <p v-if="menu&&budget!==''&&total>Number(budget)">超过预算 {{(total-Number(budget)).toFixed(2)}} 元</p>
    <button class="submit" v-if="chosen.length" :disabled="!permitted||rows.some(r=>r.unknown)||menu&&budget!==''&&total>Number(budget)" @click="submit">
      核对{{chosen.length}}餐{{menu?' · 共'+total+'元':'居家计划'}}
    </button>
  </fieldset>
  <p v-if="busy" role="status">正在逐餐核对，请稍候…</p>
</template>
<style scoped>
fieldset{min-width:0;border:0;padding:0}
article{border-top:1px solid #b9d2c6;padding:14px 0}
label{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
select,input:not([type=checkbox]){width:100%;min-width:0;font:inherit;min-height:54px;border:1px solid #879d92;border-radius:6px;background:white;margin:6px 0}
input[type=checkbox]{width:28px;height:28px}
button.submit{background:#126344;color:white;width:100%}
</style>
