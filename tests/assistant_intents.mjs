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
