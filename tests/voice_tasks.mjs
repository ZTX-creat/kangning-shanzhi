import {build} from 'esbuild'
import assert from 'node:assert/strict'
const bundle=await build({entryPoints:['src/lib/voiceTasks.js'],bundle:true,write:false,format:'esm'})
const {batchTask,execute,mealTask}=await import('data:text/javascript;base64,'+Buffer.from(bundle.outputFiles[0].text).toString('base64'))
const s={id:12,owner:8,today:'2026-12-31',people:[{id:12,name:'张阿姨'}],bound:true}
const place={institution:'测试',mode:'institution',address:'食堂'}
const items=['米饭','鱼','鸡蛋','面条','豆腐'].map((name,id)=>({id,name,category:['staple','meat','egg','staple','bean'][id],unit_price:[1,5,3,2,4][id]}))
const saved=[]
let offline=false,attempts=0
const forms={
  async read(path){
    if(offline)throw Error('断网')
    if(path.includes('plans'))return []
    if(path.includes('orders'))return saved.filter(r=>path.endsWith(r.day))
    return {context:{active:true},meals:['breakfast','lunch','dinner'].map(meal_type=>({items,meal_type,open:true}))}
  },
  async write(path,r){
    const food=r.dishes.map(id=>items[id])
    if(!r.confirmation)return {place,confirmation:'checked',total:food.reduce((n,i)=>n+i.unit_price,0),dishes:food.map(i=>i.name)}
    attempts++
    if(attempts===2)throw Object.assign(Error('售罄'),{status:409})
    const row={day:r.day,revision:'r'+attempts,meal_type:r.meal,items:food.map(dish=>({dish})),fulfillment:place}
    saved.push(row)
    if(attempts===3){offline=true;throw Error('断网')}
    return row
  }
}
const plan=await batchTask('帮我订未来三天的饭，每天别超过12元',s,forms)
assert.equal(plan.task.batch.length,9)
assert.match(plan.text,/36元/)
assert.equal((await batchTask('帮我订一星期的饭',s,forms)).task.batch.length,21)
assert.equal((await batchTask('帮我订明天的饭每天不超过11元',s,forms)).task,undefined)
const lunch=await mealTask('帮我订明天午饭',s,forms)
assert.equal((await mealTask('就这个',s,forms,null,lunch)).task.day,'2027-01-01')
const egg=await mealTask('不吃鱼，换成鸡蛋',s,forms,null,lunch)
assert.deepEqual(egg.task.dishes,[0,2])
assert.deepEqual((await mealTask('鸡蛋留着，其他换换',s,forms,null,egg)).task.dishes,[3,2])
assert.equal(attempts,0)
await assert.rejects(execute(plan.task,{...s,id:3},forms))
await assert.rejects(execute({...plan.task,expires:0},s,forms))
const partial=await execute(plan.task,s,forms)
assert.match(partial.text,/售罄/)
assert.match(partial.text,/未提交/)
assert.equal(attempts,3)
offline=false
const verified=await execute(partial.verify,s,forms,true)
assert.equal(verified.verify,null)
assert.equal(verified.text.match(/已核实订单/g).length,2)
assert.equal(attempts,3)
console.log('Budget, date, substitution, ownership, expiry, partial failure and read-only retry passed')
