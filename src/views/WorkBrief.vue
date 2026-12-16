<script setup>
import {ref,onMounted,onUnmounted} from 'vue'
import {Bot,X,RefreshCw} from 'lucide-vue-next'
const props=defineProps(['role','token'])
const dialog=ref(),question=ref(''),busy=ref(false),result=ref({}),error=ref('')
const people=ref([]),profile=ref(null)
const inbox=ref([])
async function handle(row,reply=''){
  if(busy.value||!confirm(reply?'确认向'+row.name+'发送回复？':'确认受理？'))return
  busy.value=true
  try{
    const r=await fetch('/api/account/companion/inbox/'+row.id,{method:'PUT',headers:{Authorization:'Bearer '+props.token,'Content-Type':'application/json'},body:JSON.stringify({reply})})
    const data=await r.json()
    if(!r.ok)throw Error(data.detail)
    Object.assign(row,data)
  }catch(e){error.value=e.message}finally{busy.value=false}
}
const today=new Date()
const day=ref(new Date(+today-today.getTimezoneOffset()*60000).toISOString().slice(0,10))
const title={admin:'运营分析',supplier:'供餐安排',nutrition:'营养工作'}
async function query(text=''){
  if(busy.value)return
  busy.value=true
  error.value=''
  result.value={}
  try{
    const headers={Authorization:'Bearer '+props.token,'Content-Type':'application/json'}
    if(props.role==='nutrition'){
      inbox.value=[]
      const letters=await fetch('/api/account/companion/inbox',{headers})
      if(letters.ok)inbox.value=await letters.json()
      const list=await fetch('/nutrition/people',{headers})
      people.value=list.ok?await list.json():[]
    }
    const r=await fetch('/api/account/companion/brief',{method:'POST',headers,
      body:JSON.stringify({role:props.role,question:text,day:day.value,profile:profile.value})})
    const d=await r.json()
    if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:'暂时无法读取工作台')
    result.value=d
  }catch(e){error.value=e.message}finally{busy.value=false}
}
// The existing workbenches replace their header when changing tabs.
const launch=document.createElement('button')
launch.className='secondary'
launch.textContent='问膳知 AI'
launch.onclick=()=>{dialog.value.showModal();query()}
const observer=new MutationObserver(attach)
function attach(){
  const bar=document.querySelector('#accountBody .supplier-actions')
  if(bar&&!bar.contains(launch))bar.prepend(launch)
}
onMounted(()=>{attach();observer.observe(document.querySelector('#accountBody'),{subtree:true,childList:true})})
onUnmounted(()=>{observer.disconnect();launch.remove()})
</script>
<template>
  <dialog ref="dialog" aria-label="工作助手">
    <header><Bot/>{{title[role]}} · 膳知 AI<button aria-label="关闭" @click="dialog.close()"><X/></button></header>
    <label v-if="role==='nutrition'">服务对象
      <select v-model="profile" :disabled="busy" @change="query()">
        <option :value="null">全部授权对象</option>
        <option v-for="p in people" :key="p.id" :value="p.id">{{p.name}} · {{p.institution}}</option>
      </select>
    </label>
    <label v-if="role==='supplier'||profile">用餐日期 <input type="date" v-model="day" :disabled="busy" @change="query()"></label>
    <p role="status">{{busy?'正在核对工作台…':error||result.facts}}</p>
    <p v-if="result.answer"><b>{{result.source}}</b><br>{{result.answer}}</p>
    <label>想了解什么？<textarea v-model="question" rows="3" maxlength="300" placeholder="请整理今天的待办事项"/></label>
    <small>生成建议会向 DeepSeek 提交上方统计和问题，请勿填写个人资料。</small>
    <footer><button :disabled="busy" @click="query()"><RefreshCw :size="18"/>刷新</button>
    <button :disabled="busy||!question.trim()" @click="query(question)">生成建议</button></footer>
    <section v-if="role==='nutrition'">
      <h3>服务咨询 · {{inbox.filter(r=>!r.reply).length}} 条待回复</h3>
      <article v-for="r in inbox" :key="r.id">
        <b>{{r.name}} · {{r.status}}</b>
        <p>{{r.sent.replace('T',' ')}} {{r.text}}</p>
        <p v-if="r.reply">{{r.reply}}</p>
        <template v-else>
          <textarea v-model="r.draft" maxlength="500" aria-label="回复咨询"/>
          <footer>
            <button v-if="r.status==='待受理'" :disabled="busy" @click="handle(r)">受理</button>
            <button :disabled="busy||!r.draft?.trim()" @click="handle(r,r.draft)">确认回复</button>
          </footer>
        </template>
      </article>
    </section>
  </dialog>
</template>
<style scoped>
dialog{width:min(92%,510px);box-sizing:border-box;border:none;border-radius:8px;padding:22px;color:#17392c;font:18px/1.6 sans-serif}
dialog::backdrop{background:#102c2370}
header,footer,button{display:flex;align-items:center;gap:10px}
header{font-weight:bold;font-size:21px;margin-bottom:16px}
footer{margin-top:18px}
button{border:0;border-radius:6px;padding:12px;background:#e6f3ec;color:#14523d;cursor:pointer;font:inherit}
button:last-child{margin-left:auto;background:#126344;color:white}
p{white-space:pre-wrap;overflow-wrap:anywhere}
textarea,input{box-sizing:border-box;max-width:100%;font:inherit;padding:8px;border:1px solid #8da797;border-radius:5px}
textarea{width:100%;display:block}
</style>
