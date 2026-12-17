<script setup>
import {computed,ref,onUnmounted,watch} from 'vue'
import {ArrowUp,ArrowDown,Volume2,Mic,ChefHat,Repeat2,Undo2,Check,X} from 'lucide-vue-next'
import {speak,stopSpeech,voiceInput} from '../lib/speech'

const props=defineProps(['dishes','meal','menu','existing','categories','date','targets','constraints','slot','draftKey','voiceAction'])
const emit=defineEmits(['accept','detail','manual','editing'])
const index=ref(0), edits=ref({}), previous=ref(null), notice=ref(''), reverse=ref(false)
const dialog=ref(), replacing=ref(-1), listening=ref(false), reading=ref(false)
const groups=[['meat','bean','egg'],['vegetable'],['staple','porridge'],['soup']]
// Keep the server's order within each food group. Never fill gaps with excluded dishes.
const pools=computed(()=>{
  const rows=groups.map(types=>props.dishes.filter(d=>types.includes(d.category))).filter(a=>a.length)
  return rows.length?rows:[props.dishes]
})
const count=computed(()=>Math.max(...pools.value.map(a=>a.length)))
const fields={energy_kcal:['能量','千卡'],protein_g:['蛋白质','克'],fat_g:['脂肪','克'],carb_g:['碳水','克'],sodium_mg:['钠','毫克']}
const ratio=computed(()=>props.slot==='lunch'?.4:.3)
function total(rows,key){
  return rows.some(d=>d.nutrition?.[key]==null)?null:Number(rows.reduce((v,d)=>v+Number(d.nutrition[key]),0).toFixed(1))
}
function distance(rows){
  let penalty=0
  for(const k of ['energy_kcal','protein_g','sodium_mg']){
    const target=Number(props.targets?.[k])*ratio.value
    if(!target)continue
    const value=total(rows,k)
    penalty+=value===null?1:k==='sodium_mg'?Math.max(0,value/target-1):Math.abs(value/target-1)
  }
  return penalty
}
// Limit the search to nearby choices in the server's personalized order.
const suggested=computed(()=>{
  const options=pools.value
  const pivot=options.findIndex(a=>a.length===count.value)
  const rows=options.map(a=>a[index.value%a.length])
  if(props.targets)options.forEach((pool,i)=>{
    if(i===pivot)return
    let best=distance(rows)
    for(const [rank,d] of pool.slice(0,8).entries()){
      const score=distance(rows.map((v,j)=>i===j?d:v))+.08*rank
      if(score<best){rows[i]=d;best=score}
    }
  })
  return rows
})
const plate=computed(()=>edits.value[index.value]||suggested.value)
const totals=computed(()=>Object.fromEntries(Object.keys(fields).map(k=>[k,total(plate.value,k)])))
const issues=computed(()=>plate.value.flatMap(d=>(props.constraints?.limits||[]).filter(l=>d.nutrition?.[l.field]!=null&&d.nutrition[l.field]>l.max).map(l=>d.name+'超过单份'+l.name+'限制')))
const steps=computed(()=>pools.value.map((a,i)=>({a,i,category:a[0].category})).sort((a,b)=>Number(['staple','porridge'].includes(b.category))-Number(['staple','porridge'].includes(a.category))))
const step=ref(-1)
function guide(){
  quiet()
  emit('editing')
  step.value=0
  dialog.value.showModal()
}
function pick(d){
  const i=steps.value[step.value].i
  previous.value=plate.value
  edits.value[index.value]=plate.value.map((v,j)=>i===j?d:v)
  if(step.value+1===steps.value.length)finish()
  else{step.value++;dialog.value.scrollTop=0}
}
function finish(){
  dialog.value.close()
  step.value=-1
  accept()
}
function restore(){
  if(!props.draftKey)return
  const ids=sessionStorage.getItem(props.draftKey)?.split(',').map(Number)
  if(!ids||ids.length!==pools.value.length)return
  const rows=pools.value.map((a,i)=>a.find(d=>d.id===ids[i]))
  if(rows.every(Boolean)){
    edits.value[0]=rows
    notice.value='已保留上次选择，请核对'
  }
}
restore()
watch(plate,rows=>{
  if(props.draftKey&&rows.every(Boolean))sessionStorage.setItem(props.draftKey,rows.map(d=>d.id).join(','))
})
const names=computed(()=>plate.value.map(d=>d.name).join('、'))
const price=computed(()=>plate.value.every(d=>d.unit_price!=null)?
  '共 '+Number(plate.value.reduce((sum,d)=>sum+Number(d.unit_price),0).toFixed(2))+' 元':'金额待核对')
const reason=computed(()=>plate.value.find(d=>d.reasons?.length))
const alternatives=computed(()=>pools.value[replacing.value]?.filter(d=>d.id!==plate.value[replacing.value]?.id)||[])
let abort
function quiet(){
  abort?.()
  abort=undefined
  listening.value=false
  if(reading.value)stopSpeech()
  reading.value=false
}
onUnmounted(quiet)
let lastIndex=null
function recall(){
  if(lastIndex===null)return '还没有浏览其他搭配。'
  const target=lastIndex
  move(target-index.value)
  return '已回到刚才那份，请核对。'
}
function move(by){
  quiet()
  emit('editing')
  if(count.value===1){notice.value='本餐只有这一份搭配，可以自己选菜';return}
  if(index.value+by<0){notice.value='已经是第一份了';return}
  reverse.value=by<0
  lastIndex=index.value
  index.value=(index.value+by)%count.value
  previous.value=null
  notice.value=''
}
function replace(i,d){
  previous.value=plate.value
  edits.value[index.value]=plate.value.map((old,j)=>j===i?d:old)
  notice.value='已换成'+d.name
  dialog.value.close()
}
function undo(){
  edits.value[index.value]=previous.value
  previous.value=null
  notice.value=''
}
function swap(i){
  quiet()
  step.value=-1
  replacing.value=i
  dialog.value.showModal()
}
function read(){
  if(reading.value){quiet();return}
  quiet()
  reading.value=true
  speak([props.date,props.meal,names.value,props.menu?price.value:'居家计划',props.existing?'本餐已有安排，确认后将替换':''].join('。'),{
    onEnd:()=>reading.value=false,onError:msg=>{reading.value=false;notice.value=msg}
  })
}
function accept(){
  quiet()
  if(issues.value.length){notice.value=issues.value.join('、');return}
  emit('accept',plate.value)
}
function command(words){
  emit('editing')
  const text=words.replace(/[，。！？\s]/g,'')
  if(/^(还是)?刚才那(个|份)(好|吧)?$/.test(text)){notice.value=recall();return}
  if(/^(上一份|上一个)$/.test(text))return move(-1)
  if(/^(换一个|换一份|下一份|再换一份|下一个)$/.test(text))return move(1)
  if(/^(就吃这个|就吃这份|就吃这一份|就做这个)$/.test(text))return accept()
  if(/^(读一下|听一听)$/.test(text))return read()
  const avoid=text.match(/^(?:我)?(?:不吃|不想吃|换掉)(.+)$/)?.[1]
  if(avoid){
    const match=d=>`${d.name} ${d.ingredients||''}`.includes(avoid)
    const next=plate.value.map((d,i)=>match(d)?pools.value[i].find(other=>!match(other)):d)
    if(next.includes(undefined)){notice.value='没有找到合适的替换菜，可以自己选菜';return}
    if(!plate.value.some(match)){notice.value='菜名和食材里没找到“'+avoid+'”，请核对食材';return}
    previous.value=plate.value
    edits.value[index.value]=next
    notice.value='已按菜名和食材换菜，请核对'
    return
  }
  if(/清淡/.test(text)){
    const score=d=>Number(d.nutrition.sodium_mg)
    const next=plate.value.map((d,i)=>d.nutrition?.sodium_mg==null?d:
      pools.value[i].reduce((best,other)=>other.nutrition?.sodium_mg!=null&&score(other)<score(best)?other:best,d))
    if(next.every((d,i)=>d===plate.value[i])){notice.value='没有找到标注钠含量更低的同类菜';return}
    previous.value=plate.value
    edits.value[index.value]=next
    notice.value='已换成每份钠含量更低的菜'
    return
  }
  notice.value='没听明白，可以说“换一份”或“上一份”'
}
function listen(){
  emit('editing')
  if(listening.value){quiet();return}
  quiet()
  notice.value=''
  listening.value=true
  abort=voiceInput(t=>{
    if(!listening.value)return
    listening.value=false
    if(!props.voiceAction?.(t))command(t)
  },msg=>{notice.value=msg;listening.value=false},()=>listening.value=false)
}
let start,blockUntil=0
function down(e){
  if(!e.isPrimary||e.button!==0||count.value<2){start=null;return}
  start={x:e.clientX,y:e.clientY,id:e.pointerId}
  e.target.setPointerCapture(e.pointerId)
}
function up(e){
  if(!start||start.id!==e.pointerId)return
  const dy=e.clientY-start.y,dx=e.clientX-start.x
  start=null
  if(Math.hypot(dx,dy)>12)blockUntil=performance.now()+350
  if(Math.abs(dy)>48&&Math.abs(dy)>Math.abs(dx)*1.4)move(dy<0?1:-1)
}
function detail(e,id){
  if(e.detail&&performance.now()<blockUntil)return
  quiet()
  emit('detail',id)
}
function adjust(avoid, cheaper, budget){
  const amount=d=>d.unit_price==null?NaN:Math.round(Number(d.unit_price)*100)
  const sum=rows=>rows.reduce((n,d)=>n+amount(d),0)
  const old=plate.value
  const match=d=>avoid&&`${d.name} ${d.ingredients||''}`.includes(avoid)
  if(avoid&&!old.some(match))return `餐盘里没找到“${avoid}”，请核对食材。`
  if((cheaper||budget!=null)&&(!props.menu||!Number.isFinite(sum(old))))return '当前餐盘没有完整价格，无法比较。'
  const next=old.map((d,i)=>{
    if(avoid&&!match(d))return d
    const pool=pools.value[i].filter(v=>!match(v)&&v.eligible!==false)
    if(!cheaper&&budget==null)return pool[0]
    return pool.filter(v=>Number.isFinite(amount(v))).sort((a,b)=>amount(a)-amount(b))[0]
  })
  if(next.some(d=>!d))return '没有找到合适的同类替换，原餐盘已保留。'
  if(budget!=null&&sum(next)>Math.round(budget*100))return '没有找到预算内的搭配，原餐盘已保留。'
  if(cheaper&&sum(next)>=sum(old))return '没有找到更便宜的搭配，原餐盘已保留。'
  if(next.every((d,i)=>d.id===old[i].id))return '当前搭配已符合预算。'
  emit('editing')
  previous.value=old
  edits.value[index.value]=next
  notice.value='已调整餐盘，请核对。尚未提交。'
  return next.flatMap((d,i)=>d.id===old[i].id?[]:[`${old[i].name}换成${d.name}`]).join('，')+
    (props.menu&&Number.isFinite(sum(old))&&Number.isFinite(sum(next))?`。原来${sum(old)/100}元，现在${sum(next)/100}元`:'')
}
function describe(){
  return {names:names.value,price:props.menu?price.value:'居家计划', photo:plate.value.find(d=>d.image)?.image,canUndo:!!previous.value,
    reason:reason.value?.reasons?.join('。'),nutrition:Object.entries(fields).map(([k,[label,unit]])=>
      `${label}${totals.value[k]==null?'待核对':totals.value[k]+unit}`).join('，')}
}
function revert(){
  if(!previous.value)return '没有可以撤销的换菜操作。'
  undo()
  return '已恢复上次换菜前的餐盘。'
}
const pinned=ref([]),locked=ref([])
function keep(){
  if(!pinned.value.some(v=>v.names===names.value))
    pinned.value.push({names:names.value,price:price.value,rows:plate.value})
  notice.value='已留在本次对比中'
}
function use(rows){
  previous.value=plate.value
  edits.value[index.value]=rows
  emit('editing')
  notice.value='已更新餐盘，尚未提交'
}
function changeOthers(words){
  let matches=words?plate.value.filter(d=>words.includes(d.name)).map(d=>d.id):locked.value
  const keepName=words?.match(/^(?:把)?(.+?)(?:留着|别动|不换|保留)/)?.[1]
  if(keepName){
    const options=plate.value.filter(d=>d.name.includes(keepName)||d.ingredients?.includes(keepName))
    const exact=options.find(d=>d.name===keepName)
    if(!exact&&options.length!==1)return '没有确定您想保留哪道菜，请说完整菜名。'
    matches=[(exact||options[0]).id]
  }
  if(!matches.length)return '请先选中要保留的菜'
  const old=price.value
  const rows=plate.value.map((d,i)=>matches.includes(d.id)?d:pools.value[i].find(x=>x.id!==d.id&&x.eligible!==false)||d)
  if(rows.every((d,i)=>d===plate.value[i]))return '其他菜暂无合适替换'
  use(rows)
  return props.menu?`原来${old}，现在${price.value}`:'已调整居家计划草稿'
}
function prefer(term){
  const matches=d=>d.eligible!==false&&d.remaining!==0&&d.name.includes(term)
  if(plate.value.some(matches))return '当前餐盘已经有您想吃的菜。'
  const index=pools.value.findIndex(pool=>pool.some(matches))
  if(index<0)return `这餐暂时没有找到可选的“${term}”，原餐盘已保留。`
  const rows=[...plate.value],old=rows[index]
  rows[index]=pools.value[index].find(matches)
  use(rows)
  return `${old.name}换成${rows[index].name}，其他菜不变。`
}
defineExpose({command,adjust,describe,revert,recall,changeOthers,keep,pinned,plate,prefer})
watch(()=>props.dishes,()=>{
  lastIndex=null
  pinned.value=[]
  locked.value=[]
  index.value=0
  edits.value={}
  previous.value=null
  restore()
  dialog.value?.close()
})
</script>

<template>
  <section class="deck" :aria-label="meal+'搭配'">
    <div class="toolsRow">
      <b aria-live="polite">{{meal}} · {{index+1}} / {{count}}</b>
      <button @click="read"><Volume2/>{{reading?'停止':'听一听'}}</button>
      <button @click="listen" :aria-pressed="listening"><Mic/>{{listening?'在听':'说一说'}}</button>
    </div>
    <p class="already" v-if="existing">本餐已{{menu?'订':'安排'}} · {{existing}}</p>
    <div class="plates" :class="{reverse}" :key="index">
      <div v-for="(d,i) in plate" :key="d.id" class="dish">
        <button class="photo" :class="{swipe:count>1}" :aria-label="d.name+'详情'"
          @pointerdown="down" @pointerup="up" @pointercancel="start=null" @click="detail($event,d.id)">
          <img v-if="d.image" :src="d.image" alt="" draggable="false">
          <span v-else><ChefHat/>{{categories[d.category]||'菜品'}}</span>
        </button>
        <div class="caption"><b>{{d.name}}</b>
          <button :aria-label="'换掉'+d.name" @click="swap(i)"><Repeat2/>换</button>
        </div>
      </div>
    </div>
    <p role="alert" v-if="issues.length">{{issues.join('、')}}</p>
    <button class="strong confirm" :disabled="!!issues.length" @click="accept"><Check/>{{existing?'修改这餐':menu?'就吃这一份':'加入三餐计划'}}<span v-if="menu">{{price}}</span></button>
    <div class="toolsRow" v-if="count>1">
      <button @click="move(-1)" :disabled="index===0"><ArrowDown/>上一份</button>
      <button @click="move(1)"><ArrowUp/>{{index===count-1?'回第一份':'换一份'}}</button>
    </div>
    <div role="status" class="toolsRow" v-if="notice||previous">{{notice}}<button v-if="previous" @click="undo"><Undo2/>撤销</button></div>
    <button v-if="!menu" class="soft full" @click="step=-2;dialog.showModal()">查看做法</button>
    <details>
      <summary>保留喜欢的菜 · 对比套餐</summary>
      <label v-for="d in plate" :key="d.id" style="display:flex;align-items:center"><input type="checkbox" v-model="locked" :value="d.id">{{d.name}}</label>
      <button @click="notice=changeOthers()">仅换没勾选的菜</button>
      <button @click="keep">记住这一份</button>
      <button class="soft full" v-for="v in pinned" :key="v.names" @click="use(v.rows)">{{v.names}} {{menu?v.price:''}} · 选这份</button>
    </details>
    <details>
      <summary>整餐营养 · {{totals.energy_kcal==null?'数据待补充':totals.energy_kcal+' 千卡'}}</summary>
      <p v-for="([name,unit],k) in fields" :key="k">{{name}} {{totals[k]==null?'缺数据':totals[k]+unit}}
        <span v-if="totals[k]!=null&&targets?.[k]>0"> · 占每日目标 {{Math.round(totals[k]*100/targets[k])}}%</span>
      </p>
      <p>按每道菜一份估算。档案限制按单份核对。</p>
    </details>
    <p v-if="reason">{{reason.name}} · {{reason.reasons[0]}}</p>
    <button class="manual" @click="quiet();emit('manual')">自己选菜</button>
    <button class="manual" @click="guide">一步步选菜</button>
    <dialog ref="dialog" aria-label="换一道菜">
      <template v-if="step===-2">
        <h2>这餐怎么做</h2>
        <section v-for="d in plate" :key="d.id"><h3>{{d.name}}</h3><p>{{d.ingredients}}</p><p>{{d.method||'暂未收录做法'}}</p></section>
        <button class="manual" @click="dialog.close()">返回</button>
      </template>
      <template v-else-if="step>=0">
        <h2>第 {{step+1}} 步 · 选{{categories[steps[step].category]||'菜品'}}</h2>
        <div class="toolsRow"><button @click="dialog.close()">返回</button><button class="strong" @click="finish">剩下帮我选</button></div>
        <button v-for="d in steps[step].a" :key="d.id" class="option" @click="pick(d)">
          <img v-if="d.image" :src="d.image" alt="">{{d.name}}<span v-if="menu">{{d.unit_price}} 元</span>
        </button>
      </template>
      <template v-else>
      <div class="toolsRow"><h2>{{plate[replacing]?.name}}换成什么？</h2><button aria-label="关闭" @click="dialog.close()"><X/></button></div>
      <p v-if="!alternatives.length">按本餐供应和饮食限制筛选后，没有其他同类菜可换。</p>
      <button v-for="d in alternatives" :key="d.id" class="option" @click="replace(replacing,d)">
        <img v-if="d.image" :src="d.image" alt="">{{d.name}}<span v-if="menu">{{d.unit_price}} 元</span>
      </button>
      <button class="manual" @click="dialog.close()">不换了</button>
      </template>
    </dialog>
  </section>
</template>

<style scoped>
.deck{max-width:680px;margin:auto;font-size:max(20px,1em);line-height:1.4}
.toolsRow,.caption{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:4px}
.daily .deck button{min-height:48px;gap:5px;padding:6px}
.deck p{margin:10px 0;color:#3d584c}
.deck .already{background:#fff1d7;color:#713a0a;padding:10px;border-radius:8px}
.plates{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:6px 0}
.dish{border:1px solid var(--stroke);border-radius:8px;overflow:hidden;background:white}
.dish:only-child{grid-column:1/-1}
.daily .deck .photo{width:100%;padding:0;border-radius:0;background:#e0eee6;user-select:none;height:clamp(94px,17svh,185px)}
.photo.swipe{touch-action:pan-x pinch-zoom;cursor:grab}
.photo img{width:100%;height:100%;object-fit:cover;pointer-events:none}
.photo:focus-visible{outline-offset:-5px;outline:4px solid #e98b29}
.caption{padding-left:8px;min-height:50px}
.caption b{flex:1;min-width:3em}
.daily .caption button{min-width:48px}
.daily .deck .confirm{min-height:62px;width:100%;font-size:1.1em;margin:8px 0;gap:10px;flex-wrap:wrap}
.manual,.option{width:100%}
.daily .deck .option{border-bottom:1px solid var(--stroke);justify-content:start;text-align:left;min-height:68px;gap:12px}
.option img{width:68px;height:58px;object-fit:cover;border-radius:6px}
.option span{margin-left:auto;white-space:nowrap}
@media(max-width:480px){
  .caption svg{display:none}
  .plates{gap:6px}
  .deck .toolsRow button{padding-inline:2px}
  .daily .deck .photo{height:clamp(92px,calc(50svh - 326px),148px)}
}
@media(prefers-reduced-motion:no-preference){
  .plates{animation:slide .2s ease-out}
  .reverse{--shift:-28px}
  @keyframes slide{from{transform:translateY(var(--shift,28px));opacity:.6}}
}
</style>
