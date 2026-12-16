<script setup>
import {onMounted,ref} from 'vue'
const props=defineProps(['forms','pid','family'])
const rows=ref([]),busy=ref(false),history=ref([])
const levels={view:'日常关注',manage:'辅助管理',order:'代为选餐'}
onMounted(async()=>{
  try{
    if(!props.family)rows.value=await props.forms.read('/family/connections')
    history.value=await props.forms.read('/family/activity/'+props.pid)
  }
  catch(e){props.forms.toast(e.message,true)}
})
async function change(row,level){
  if(!confirm(`确认将${row.family_name}的权限改为“${levels[level]}”？`))return
  busy.value=true
  try{
    await props.forms.write(`/family/scope/${row.family_id}/${row.profile_id}`,{level})
    row.level=level
    props.forms.toast('权限已更新')
  }catch(e){props.forms.toast(e.message,true)}finally{busy.value=false}
}
</script>
<template>
  <details class="daily szMeals"><summary>家人协助记录</summary>
    <p v-for="(event,i) in history" :key="i">{{event.time.replace('T',' ')}} · {{event.name}} · {{event.action}}</p>
    <p v-if="!history.length">暂无协助记录</p>
  </details>
  <section v-if="rows.length" class="daily szMeals">
    <h2>家人能帮我做什么</h2>
    <p>日常关注可查看饮食与档案。辅助管理还可安排计划、记饮食、补充禁忌、申请绑定和设置模式。代为选餐还可设置助餐方式、订餐、改餐和退餐。</p>
    <div v-for="row in rows" :key="row.family_id">
      <b>{{row.family_name}} · {{row.relationship}} · {{levels[row.level]}}</b>
      <div class="chips"><button v-for="(name,key) in levels" :key="key" :aria-pressed="row.level===key" :disabled="busy||row.level===key" @click="change(row,key)">{{name}}</button></div>
    </div>
  </section>
</template>
