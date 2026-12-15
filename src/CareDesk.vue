<script setup lang="js">
import { computed, ref, watch } from 'vue'

const props=defineProps(['request','day','meals','statuses','categories'])
const emit=defineEmits(['date'])
const day=ref(props.day), meal=ref('lunch'), search=ref(''), filter=ref('全部')
const data=ref(null), busy=ref(false), error=ref(''), notice=ref('')
const current=ref(null), form=ref({}), action=ref(''), labels=ref(null)
const base='/api/account/care'
const groups={
  '全部':()=>true, '未选餐':r=>!r.order, '特殊配餐':r=>r.details?.special,
  '待核对':r=>r.details?.special && r.status==='ready', '需处理':r=>r.issues.length>0,
}
const rows=computed(()=>data.value?.rows||[])
const visible=computed(()=>rows.value.filter(r=>groups[filter.value](r)&&
  `${r.name} ${r.room}`.includes(search.value.trim())))
const next={submitted:['accepted','确认接单'],accepted:['preparing','开始备餐'],
  preparing:['ready','备餐完成'],ready:['completed','确认交付']}
const special=computed(()=>form.value.diet!=='普通餐'||form.value.texture!=='原质地')
const diets=['普通餐','低盐餐','控糖餐','低脂餐','过敏专餐','个性化餐']
const textures=['原质地','软食','碎食','泥糊食','流食']
let version=0
function close(){
  current.value=null
  labels.value=null
  error.value=''
}
async function load(){
  const id=++version
  close()
  data.value=null
  if(!day.value)return
  emit('date',day.value)
  try{
    const result=await props.request(`${base}?day=${day.value}&meal=${meal.value}`)
    if(id===version)data.value=result
  }catch(e){if(id===version)error.value=e.message}
}
watch([day,meal],()=>{notice.value='';load()},{immediate:true})
function start(r,type){
  notice.value=''
  error.value=''
  current.value=r
  action.value=type
  const d=r.details||{}
  form.value={assistance:d.assistance||'协助自选',basis:d.basis||'',diet:d.diet||'普通餐',
    texture:d.texture||'原质地',instruction:d.instruction||'',
    dish_ids:r.selected.filter(id=>r.choices.some(c=>c.id===id&&!c.reasons.length))}
}
async function save(r,type){
  if(busy.value)return
  busy.value=true
  error.value=notice.value=''
  try{
    if(type==='安排'){
      await props.request(`${base}/resident/${r.id}`,'POST',{...form.value,previous:r.order,
        menu_date:day.value,meal_type:meal.value})
    }else if(type==='进度'){
      await props.request(`/supplier/orders/${r.order}`,'PUT',{status:next[r.status][0]})
    }else{
      const {box,bedside,reason}=form.value
      const result=await props.request(`${base}/order/${r.order}`,'POST',{action:type,box,bedside,reason})
      if(type==='打印'){labels.value=result;return}
    }
    notice.value=r.name+' · '+(type==='进度'?next[r.status][1]:type)+'成功'
    await load()
  }catch(e){
    try{
      const detail=JSON.parse(e.message)
      error.value=[detail.message,...(detail.errors||[])].filter(Boolean).join(' · ')||'请核对填写内容'
    }catch{error.value=e.message}
  }finally{busy.value=false}
}
function print(){window.print()}
</script>

<template>
  <div class="care-work">
    <div class="supplier-section-title">
      <h2>高级护理与特殊配餐</h2>
      <input v-model="day" type="date" aria-label="用餐日期" :disabled="busy">
    </div>
    <div class="supplier-actions">
      <button v-for="(name,key) in meals" :key="key" :class="{secondary:meal!==key}" :disabled="busy" @click="meal=key">{{name}}</button>
      <button class="secondary" :disabled="busy" @click="load">刷新</button>
      <strong v-if="data">{{!data.deadline?'本餐菜单尚未发布':(data.open?'选餐截止 ':'已截止 ')+data.deadline.replace('T',' ')}}</strong>
    </div>
    <p v-if="notice" role="status">{{notice}}</p>
    <p v-if="error&&!current" role="alert">{{error}}</p>
    <template v-if="data">
      <div class="care-filters">
        <button v-for="(test,name) in groups" :key="name" :aria-pressed="filter===name"
          class="secondary" @click="filter=name">{{name}} <b>{{rows.filter(test).length}}</b></button>
        <input v-model="search" type="search" placeholder="搜索姓名或房床" aria-label="搜索姓名或房床">
      </div>
      <p v-if="!visible.length">{{rows.length?'没有符合条件的住户':'暂无本院绑定住户'}}</p>
      <article v-for="r in visible" :key="r.id" class="care-row" :class="{priority:r.details?.special}">
        <div class="supplier-section-title">
          <h3>{{r.name}} <small>{{r.room||'房床未登记'}}</small></h3>
          <b>{{r.held?'已暂停':r.verified?'双码已核对 · 已交付':statuses[r.status]||'未选餐'}}</b>
        </div>
        <p v-if="r.order">#{{r.order}}　{{r.dishes.join('、')}}</p>
        <strong v-if="r.details">{{r.details.kitchen}}</strong>
        <p v-if="r.details">{{r.details.assistance}} · {{r.details.basis}}</p>
        <p v-if="r.rules.allergens.length" class="care-risk">过敏　{{r.rules.allergens.map(x=>x.name).join('、')}}</p>
        <p v-if="r.rules.must.length">禁忌与限制　{{r.rules.must.map(x=>x.name).join('、')}}</p>
        <p v-if="r.rules.texture_cap!=null">质地上限　{{r.rules.texture_cap}} 级</p>
        <p v-for="issue in r.issues" :key="issue" class="care-risk">{{issue}}</p>
        <div class="supplier-actions">
          <button v-if="r.editable" :disabled="busy" @click="start(r,'安排')">{{r.order?'调整餐单':'协助选餐 / 特殊餐'}}</button>
          <template v-if="r.details&&next[r.status]">
            <template v-if="!r.issues.length">
              <template v-if="r.status==='ready'&&r.details.special">
                <button :disabled="busy" @click="start(r,'打印');save(r,'打印')">打印双标签</button>
                <button :disabled="busy" @click="start(r,'交付')">核对交付</button>
              </template>
              <button v-else :disabled="busy" @click="save(r,'进度')">{{next[r.status][1]}}</button>
            </template>
            <button class="secondary" :disabled="busy" @click="start(r,r.held?'恢复':'暂停')">{{r.held?'恢复':'暂停'}}供餐</button>
            <button v-if="['submitted','accepted'].includes(r.status)" class="secondary" :disabled="busy" @click="start(r,'撤餐')">撤餐</button>
          </template>
        </div>
        <details v-if="r.history.length"><summary>护理记录 · {{r.history.length}}</summary>
          <p v-for="(log,i) in r.history" :key="i">{{log.time}}　{{log.actor}} · {{log.action}}　{{log.note}}</p>
        </details>
      </article>
    </template>
    <div v-if="current" class="care-shade" @keydown.esc="!busy&&close()">
      <form role="dialog" aria-modal="true" :aria-label="action" @submit.prevent="save(current,action)">
        <h3>{{current.name}}　{{current.room}} · {{action==='安排'?'护理选餐':action}}</h3>
        <p>{{day}}　{{meals[meal]}}</p>
        <template v-if="action==='安排'">
          <div class="supplier-fields">
            <label>协助方式<select v-model="form.assistance"><option>协助自选</option><option>护理代选</option></select></label>
            <label>意愿来源或代选依据<input v-model.trim="form.basis" required maxlength="100" placeholder="如本人当面确认"></label>
            <label>配餐类型<select v-model="form.diet"><option v-for="d in diets" :key="d">{{d}}</option></select></label>
            <label>加工质地<select v-model="form.texture"><option v-for="t in textures" :key="t">{{t}}</option></select></label>
          </div>
          <label>后厨制作要求{{special?'（必填）':''}}<input v-model.trim="form.instruction" :required="special" maxlength="160" placeholder="填写经专业人员确认的要求"></label>
          <h4>本餐菜单 · 已选 {{form.dish_ids.length}} / 5</h4>
          <p class="care-risk" v-if="current.rules.allergens.length">过敏　{{current.rules.allergens.map(x=>x.name).join('、')}}</p>
          <label v-for="c in current.choices" :key="c.id" class="care-choice">
            <input type="checkbox" v-model="form.dish_ids" :value="c.id"
              :disabled="!!c.reasons.length||(form.dish_ids.length>=5&&!form.dish_ids.includes(c.id))">
            {{categories[c.category]||c.category}} · {{c.name}}　{{c.texture!=null?`质地 ${c.texture} 级`:''}}
            <span class="care-risk">{{c.reasons.join('、')}}</span>
          </label>
          <p v-if="!current.choices.some(c=>!c.reasons.length)">暂无可选菜品，请联系后厨核对菜单。</p>
          <label v-if="current.order"><input type="checkbox" required>确认替换原餐单（{{current.dishes.join('、')}}）</label>
        </template>
        <template v-else-if="action==='交付'">
          <p>{{current.dishes.join('、')}} · {{current.details.kitchen}}</p>
          <label>餐盒码<input required autocomplete="off" v-model="form.box" maxlength="32"></label>
          <label>床旁码<input required autocomplete="off" v-model="form.bedside" maxlength="32"></label>
        </template>
        <template v-else-if="action==='打印'">
          <div v-if="labels" class="care-labels">
            <section v-for="(code,name) in {'餐盒':labels.box,'床旁':labels.bedside}" :key="name">
              <h3>{{name}} · {{labels.name}}　{{labels.room}}</h3>
              {{day}}　{{meals[meal]}}　#{{current.order}}
              <p v-if="name==='餐盒'">{{labels.dishes.join('、')}}<br>{{labels.kitchen}}</p>
              <b>{{code}}</b>
            </section>
          </div>
        </template>
        <label v-else>{{action}}原因<input required maxlength="120" v-model.trim="form.reason"></label>
        <p v-if="error" role="alert">{{error}}</p>
        <div class="supplier-actions">
          <button type="button" class="secondary" :disabled="busy" @click="close">关闭</button>
          <button v-if="action==='打印'" type="button" :disabled="!labels" @click="print">打印标签</button>
          <button v-else :disabled="busy||(action==='安排'&&!form.dish_ids.length)">确认{{action}}</button>
        </div>
      </form>
    </div>
  </div>
</template>

<style>
.care-work{line-height:1.6;overflow-wrap:anywhere}
.care-work .supplier-section-title input,.care-work .care-filters input{max-width:210px}
.care-filters{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0}
.care-filters button b{margin-left:10px}
.care-filters button[aria-pressed=true]{background:#d9eddf;border-color:#345e4b;color:#16492e}
.care-row{padding:18px 22px;background:white;border:1px solid #dce4da;border-radius:8px;margin-bottom:12px}
.care-row.priority{border-left:5px solid #c28224}
.care-row p,.care-work h3{margin:6px 0}
.care-row small{display:inline-block;font-weight:400;margin-left:8px}
.care-work .care-risk,.care-work [role=alert]{color:#a3331b;font-weight:600}
.care-shade{position:fixed;inset:0;background:#142a2377;display:grid;place-items:center;padding:12px;z-index:200}
.care-shade form{background:white;border-radius:8px;width:min(640px,100%);min-width:0;max-height:92dvh;overflow:auto;padding:22px}
.care-choice{padding:9px;background:#f4f7f3;border-radius:6px;cursor:pointer}
.care-labels section{border:1px dashed;padding:12px;margin:12px 0;break-inside:avoid}
.care-labels b{font:700 24px monospace}
@media(max-width:600px){.care-shade .supplier-fields{grid-template-columns:1fr}.care-row{padding:12px}.care-work .supplier-section-title{flex-wrap:wrap}}
@media print{
  body:has(.care-labels) :is(.supplier-header,.supplier-nav,.care-work> :not(.care-shade),.care-shade form> :not(.care-labels)){display:none!important}
  body:has(.care-labels) :is(.supplier-shell,.care-shade,.care-shade form){position:static;display:block;background:white;max-height:none;overflow:visible;padding:0}
}
</style>
