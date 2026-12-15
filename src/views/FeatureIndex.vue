<script setup lang="ts">
import {computed,ref} from 'vue'
import {ChevronRight,Search} from 'lucide-vue-next'
const props=defineProps<{data:{links:[string,string][],bound:boolean,pending:number}}>()
const query=ref('')
const sections=[
  ['一日三餐',['calendar','menu','recipes','plans','service','orders','records']],
  ['健康与营养',['ask','health','nutrition-services','knowledge','lessons']],
  ['家人和机构',['family','messages','institutions','care','wishes']],
  ['个人中心',['favorites','likes','me']]
] as const
const synonyms:Record<string,string>={
  ask:'智能咨询 问答 人工智能',menu:'点餐 订餐 推荐',recipes:'食谱 自己做饭 推荐',
  records:'记一餐 吃了什么 摄入',service:'外卖 配送 取餐 助餐',orders:'退餐 取消 进度 取餐码',
  health:'忌口 审核 限制',family:'家属 授权 关联',messages:'申请 同意 拒绝',
  institutions:'养老院 入住',lessons:'视频',knowledge:'科普 文章',me:'退出 登录'
}
const groups=computed(()=>{
  const links=new Map(props.data.links)
  links.set('me','我的')
  if(props.data.bound)links.set('menu','院内选餐')
  const term=query.value.trim().toLowerCase()
  return sections.map(([title,keys])=>({title,items:keys.filter(k=>links.has(k)&&
    `${title} ${links.get(k)} ${synonyms[k]||''}`.toLowerCase().includes(term))
    .map(key=>({key,label:links.get(key)}))})).filter(group=>group.items.length)
})
</script>
<template>
  <section class="featureIndex">
    <h1>全部功能</h1>
    <label><Search/><input type="search" v-model="query" placeholder="搜索功能，如订餐、记一餐、过敏" aria-label="搜索功能"></label>
    <section v-for="g in groups" :key="g.title">
      <h2>{{g.title}}</h2>
      <div class="accountLinks">
        <a v-for="item in g.items" :key="item.key" :href="'#/'+item.key">
          {{item.label}}<strong v-if="item.key==='messages'&&data.pending">{{data.pending}} 条待处理</strong><ChevronRight/>
        </a>
      </div>
    </section>
    <p v-if="!groups.length">没有匹配的功能。<button @click="query=''">显示全部</button></p>
  </section>
</template>
<style scoped>
.featureIndex label{display:flex;align-items:center;gap:10px;padding:8px 14px;border:1px solid #9bb8aa;background:white;border-radius:8px}
.featureIndex input{flex:1;min-width:0;border:0;font:inherit;padding:6px 0}
.featureIndex h2{margin:24px 0 10px;font-size:21px}
.featureIndex a svg{flex:none}
</style>
