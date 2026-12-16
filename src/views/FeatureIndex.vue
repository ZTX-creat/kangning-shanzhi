<script setup lang="ts">
import {computed,ref,onUnmounted} from 'vue'
import {ChevronRight,Search,Mic,Star} from 'lucide-vue-next'
import {voiceInput} from '../lib/speech'
const props=defineProps<{data:{links:[string,string][],bound:boolean,pending:number,id:number,owner:string}}>()
const key='pins:'+props.data.owner+':'+props.data.id
const pins=ref((localStorage.getItem(key)||'').split(',').filter(Boolean))
function pin(id:string){
  pins.value=pins.value.includes(id)?pins.value.filter(k=>k!==id):[...pins.value,id]
  localStorage.setItem(key,pins.value.join(','))
}
let stop:(()=>void)|undefined
function listen(){stop?.();stop=voiceInput(t=>query.value=t.replace(/[。？！]/g,''),alert,()=>{})}
onUnmounted(()=>stop?.())
const query=ref('')
const sections=[
  ['我要吃饭',['menu','recipes','service']],
  ['我的三餐',['calendar','plans','orders','records']],
  ['我的健康',['ask','health','nutrition-services','knowledge','lessons']],
  ['家人帮忙',['family','messages','care']],
  ['养老服务',['institutions','nursing','wishes']],
  ['使用设置',['favorites','likes','me']]
] as const
const synonyms:Record<string,string>={
  ask:'智能咨询 问答 人工智能',menu:'点餐 订餐 推荐',recipes:'食谱 自己做饭 推荐',
  records:'记一餐 吃了什么 摄入',service:'外卖 配送 取餐 助餐',orders:'退餐 取消 进度 取餐码',
  health:'忌口 审核 限制',family:'家属 授权 关联',messages:'申请 同意 拒绝',
  institutions:'养老院 入住',lessons:'视频',knowledge:'科普 文章',me:'退出 登录 字体 语音 模式切换'
}
const groups=computed(()=>{
  const links=new Map(props.data.links)
  links.set('me','我的')
  if(props.data.bound){links.set('menu','院内选餐');links.set('nursing','护理安排与特殊配餐')}
  const term=query.value.trim().toLowerCase()
  const all:[string,readonly string[]][]=[['我的常用',pins.value],...sections.map(([t,k]):[string,readonly string[]]=>[t,k])]
  return all.map(([title,keys])=>({title,items:keys.filter(k=>links.has(k)&&
    `${title} ${links.get(k)} ${synonyms[k]||''}`.toLowerCase().includes(term))
    .map(key=>({key,label:links.get(key)}))})).filter(group=>group.items.length)
})
</script>
<template>
  <section class="featureIndex">
    <h1>全部功能</h1>
    <label><Search/><input type="search" v-model="query" placeholder="搜索功能" aria-label="搜索功能"><button title="语音查找" aria-label="语音查找" @click="listen"><Mic/></button></label>
    <section v-for="g in groups" :key="g.title">
      <h2>{{g.title}}</h2>
      <div class="accountLinks">
        <div class="pinRow" v-for="item in g.items" :key="item.key"><a :href="'#/'+(item.key==='nursing'?'orders':item.key)">
          {{item.label}}<strong v-if="item.key==='messages'&&data.pending">{{data.pending}} 条待处理</strong><ChevronRight/>
        </a><button :aria-pressed="pins.includes(item.key)" :title="pins.includes(item.key)?'取消常用':'固定到常用'" @click="pin(item.key)"><Star :fill="pins.includes(item.key)?'currentColor':'none'"/></button></div>
      </div>
    </section>
    <p v-if="!groups.length">没有匹配的功能。<button @click="query=''">显示全部</button></p>
  </section>
</template>
<style scoped>
.pinRow{display:flex;align-items:center}.pinRow a{flex:1}.featureIndex button{border:0;background:transparent;color:#126046;min-width:48px;min-height:48px;cursor:pointer}
.featureIndex label{display:flex;align-items:center;gap:10px;padding:8px 14px;border:1px solid #9bb8aa;background:white;border-radius:8px}
.featureIndex input{flex:1;min-width:0;border:0;font:inherit;padding:6px 0}
.featureIndex h2{margin:24px 0 10px;font-size:21px}
.featureIndex a svg{flex:none}
</style>
