<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {RefreshCw,Store} from 'lucide-vue-next'
import Sheet from './Sheet.vue'
import {request,postAction,errorMessage} from '../lib/api'
import {mealNames} from '../lib/format'
import type {Meal} from '../types'

type Row={person:number;name:string;meal:Meal;scene:string;address:string;dishes:string[];revision:number;status:string;next:string;verify:boolean}
const props=defineProps<{date:string}>()
const open=ref(false), day=ref(props.date), provider=ref('邻里暖心助餐中心')
const rows=ref<Row[]>([]), busy=ref(false), error=ref('')
const codes=ref<Record<string,string>>({})
const counts=computed(()=>{
  const result:Record<string,number>={}
  for(const row of rows.value) for(const d of row.dishes) result[d]=(result[d]||0)+1
  return result
})
function key(r:Row){return `${r.person}-${r.meal}`}
async function load(row?:Row) {
  if(!day.value||busy.value) return
  busy.value=true
  error.value=''
  const scope={day:day.value,provider:provider.value,role:'kitchen'}
  try {
    if(row) await postAction('/daily/supply',{...scope,person:row.person,meal:row.meal,revision:row.revision,code:codes.value[key(row)]||''})
    rows.value=await request<Row[]>('/daily/supply?'+new URLSearchParams(scope))
    codes.value={}
  } catch(e) {error.value=errorMessage(e)}
  finally {busy.value=false}
}
watch([open,day,provider],()=>{
  rows.value=[]
  codes.value={}
  if(open.value) load()
})
</script>
<template>
  <button class="btn primary" @click="day=date;open=true"><Store :size="18"/>居家助餐订单</button>
  <Sheet v-if="open" title="居家助餐订单" subtitle="膳知本地模拟供餐" @close="open=false">
    <div class="supply">
      <div class="row">
        <select v-model="provider" aria-label="供餐机构" :disabled="busy"><option>邻里暖心助餐中心</option><option>幸福里助餐站</option></select>
        <input type="date" v-model="day" aria-label="供餐日期" :disabled="busy">
        <button class="btn" :disabled="busy" @click="load()"><RefreshCw :size="16"/>刷新</button>
      </div>
      <p v-if="error" role="alert">{{error}}</p>
      <p v-if="busy">正在更新订单…</p>
      <p v-else-if="!rows.length&&!error">该日期暂无订单</p>
      <p v-if="rows.length">共 {{rows.length}} 单 · <span v-for="(n,d) in counts" :key="d">{{d}} {{n}} 份　</span></p>
      <article v-for="r in rows" :key="key(r)">
        <b>{{r.name}} · {{mealNames[r.meal]}} · {{r.status}}</b>
        <p>{{r.dishes.join('、')}}</p>
        <p>{{r.scene}} · {{r.address}}</p>
        <div class="row" v-if="r.next">
          <input v-if="r.next==='已取餐'&&r.verify" v-model="codes[key(r)]" inputmode="numeric" maxlength="6" placeholder="六位取餐码" aria-label="取餐码">
          <button class="btn primary" :disabled="busy" @click="load(r)">确认{{r.next}}</button>
        </div>
      </article>
    </div>
  </Sheet>
</template>
<style scoped>
.supply,.supply article {display:grid;gap:12px}
.supply article {padding:14px 0;border-top:1px solid var(--line)}
.supply .row {flex-wrap:wrap}
.supply input,.supply select {max-width:100%;min-height:44px}
.supply [role=alert] {color:#a62b19}
</style>
