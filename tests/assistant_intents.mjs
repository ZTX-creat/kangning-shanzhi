import {build} from 'esbuild'
import assert from 'node:assert/strict'
const bundle=await build({entryPoints:['src/lib/mealQuestions.js'],bundle:true,write:false,format:'esm'})
const {lookup,answerTasks,combined}=await import('data:text/javascript;base64,'+Buffer.from(bundle.outputFiles[0].text).toString('base64'))
const s={today:'2026-12-31',id:99}
let count=0
for(const [when,date] of Object.entries({昨天:'2026-12-30',今天:s.today,明天:'2027-01-01',后天:'2027-01-02'})){
  for(const [i,meal] of ['早餐','午餐','晚餐','早饭','中午','晚上'].entries()){
    const key=['breakfast','lunch','dinner'][i%3]
    for(const prefix of ['','请问','帮我看看']){
      for(const [q,expected] of Object.entries({'订好了吗':'备餐中','花了多少钱':'12元','吃了多少':'米饭 0.5份','取餐码':'ABC','几点截止':'已截止','安排':'备餐中','配送进度':'备餐中','还能订吗':'已截止'})){
        const read=async path=>{
          assert(path.includes('/99?')&&path.endsWith(date))
          if(path.includes('/menus/'))return {meals:[{meal_type:key,deadline:'2000-12-31T10:30:00'}]}
          if(path.includes('/records/'))return [{meal_type:key,items:[{name:'米饭',servings:.5}]}]
          if(path.includes('/plans/'))return []
          return [{meal_type:key,items:[],supplier_info:{total:12,pickup_code:'ABC'},fulfillment:{status:'preparing'}}]
        }
        const phrase=prefix+when+meal+q+'？'
        const result=await lookup(phrase,s,read,key)
        assert(result?.text.includes(expected)&&result.day===date,phrase)
        count++
      }
    }
  }
}
for(const raw of ['我不想吃鱼，我对鱼过敏','胸痛','取消所有订单','帮我开药','改成女儿代订','午饭是几点的']){
  const r=await answerTasks(raw,s,async()=>[],null,null,{adjust(){throw Error('unsafe edit')}},()=>true)
  assert.equal(r,undefined)
}
console.log(count,'query variations and 6 ambiguous or sensitive phrases passed')
const mixed=await combined('今天不想吃鱼，给我换个便宜点的，晚上女儿回来陪我吃饭，帮我看看家里的鸡蛋和白菜能做什么。还有，我昨天中午订的饭花了多少钱？',s,async path=>{
  if(path.includes('recommendations'))return {items:[{name:'白菜炒鸡蛋'}]}
  assert(path.endsWith('2026-12-30'))
  return [{meal_type:'lunch',items:[],supplier_info:{total:13}}]
},'lunch',{adjust:(avoid,cheap)=>{assert.equal(avoid,'鱼');assert(cheap);return '换成豆腐'},describe:()=>({names:'豆腐'})},()=>true)
assert.match(mixed.text,/换成豆腐[\s\S]+白菜炒鸡蛋[\s\S]+13元/)
for(const q of ['谁帮我订的饭','我的饭做好了吗','我的饭送到哪里了','我在哪里吃饭','我的取餐码是多少','我刚才订了什么','女儿帮我订饭了吗']){
  const result=await lookup(q,s,async()=>[{meal_type:'lunch',family_name:'小张',items:[],supplier_info:{pickup_code:'123'}}],'lunch')
  assert.match(result?.text,/小张代订/,q)
  if(q.includes('取餐码'))assert.match(result.text,/123/)
}
const actions=await build({entryPoints:['src/lib/assistantActions.js'],bundle:true,write:false,format:'esm'})
const {reminderDraft,splitTasks}=await import('data:text/javascript;base64,'+Buffer.from(actions.outputFiles[0].text).toString('base64'))
const now=new Date(2026,11,31,16)
const tasks=splitTasks('明天早上想喝粥，中午出去吃，晚上女儿回来，两个人吃饭，顺便提醒我下午三点半买鸡蛋')
assert.equal(tasks.reminder,'明天提醒我下午三点半买鸡蛋')
assert.deepEqual(reminderDraft(tasks.reminder,now),{text:'买鸡蛋',daily:false,date:new Date(2027,0,1,15,30)})
assert.equal(reminderDraft('提醒我下午买鸡蛋',now).date,undefined)
assert.equal(reminderDraft('每天上午八点提醒我吃饭',now).date.getDate(),1)
console.log('Order aliases, mixed tasks and reminder dates passed')
