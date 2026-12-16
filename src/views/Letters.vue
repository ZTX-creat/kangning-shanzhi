<script setup lang="js">
import {ref,computed,onMounted} from 'vue'
const {data,forms}=defineProps(['data','forms'])
const wish=data.page==='wishes'
const people=ref([]),fid=ref(0),text=ref(''),rows=ref([]),busy=ref(false),error=ref('')
const path=computed(()=>`/api/account/letters/${data.id}/${data.page}?family=${fid.value}`)
async function refresh(first=false){
  busy.value=true
  error.value=text.value=''
  rows.value=[]
  try{
    if(first&&!wish&&!data.family){
      people.value=await forms.read('/family/connections')
      fid.value=people.value[0]?.family_id||0
    }
    if(wish||data.family||fid.value)rows.value=await forms.read(path.value)
  }catch(e){error.value=e.message}finally{busy.value=false}
}
async function send(){
  busy.value=true
  error.value=''
  try{
    rows.value.unshift(await forms.write(path.value,{text:text.value},'POST'))
    text.value=''
  }catch(e){error.value=e.message}finally{busy.value=false}
}
onMounted(()=>refresh(true))
</script>
<template>
  <section class="consult">
    <h1>{{wish?'我的心愿':'关怀留言'}}</h1>
    <p v-if="wish">发送至{{data.institution}}</p>
    <label v-else-if="!data.family&&people.length">家人
      <select v-model="fid" @change="refresh()" :disabled="busy">
        <option v-for="p in people" :key="p.family_id" :value="p.family_id">{{p.family_name}} · {{p.relationship}}</option>
      </select>
    </label>
    <form v-if="wish||data.family||fid" @submit.prevent="send">
      <textarea v-model.trim="text" required maxlength="300" :aria-label="wish?'心愿':'留言'" :placeholder="wish?'想吃什么，或有什么用餐建议？':'给家人留句话'"></textarea>
      <button class="primary" :disabled="busy||!text">发送</button>
      <button type="button" :disabled="busy" @click="refresh()">刷新</button>
    </form>
    <p v-else-if="!busy">暂无已授权家人，<a href="#/family">查看家人协助</a></p>
    <p v-if="error" role="alert">{{error}}</p>
    <article class="dining-card" v-for="r in rows" :key="r.id">
      <strong>{{r.author}} · {{r.sent.replace('T',' ')}}</strong><p>{{r.text}}</p>
      <p v-if="wish">{{r.reply?'院方回复 · '+r.reply:'待院方回复'}}</p>
      <p v-else-if="r.reply">家人回复 · {{r.reply}}</p>
    </article>
  </section>
</template>
