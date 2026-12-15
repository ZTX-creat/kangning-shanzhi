// Only run on a disposable copy of the local demo database.
import {readFile} from 'node:fs/promises'
import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
const base='http://127.0.0.1:8197'
const creds=(await readFile(process.argv[2],'utf8')).split(/\r?\n/).filter(x=>/^(养老院用户|康宁颐养院\s|陈营养师\s)/.test(x)).map(x=>x.trim().split(/\s+/).slice(-2))
async function api(path,body,method='GET',token=''){
  const res=await fetch(base+path,{method,headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify(body)})
  if(!res.ok)throw Error(path+' '+res.status+' '+await res.text())
  return res.json()
}
const [elder,site,expert]=await Promise.all(creds.map(async ([username,password])=>{
  const {access_token}=await api('/auth/login',{username,password},'POST')
  return (path,b,m)=>api(path,b,m,access_token)
}))
const pid=(await elder('/dining/people'))[0].id
const {today}=await api('/api/health')
const day=new Date(Date.parse(today)+86400000*Number(process.argv[3]||3)).toISOString().slice(0,10)
const health='/dining/health/'+pid
const submission=await elder(health,{allergens:['egg'],note:'演示核实'},'POST')
const query=`/nutrition/assessment/${pid}?menu_date=${day}`
assert.match((await expert(query)).note,/待核实/)
assert.ok((await expert('/nutrition/submissions')).some(s=>s.id===submission.id&&s.status==='pending'))
await expert('/nutrition/submissions/'+submission.id,{approve:true,note:'已核实演示资料'},'PUT')
assert.equal((await elder(health)).find(s=>s.id===submission.id).review_note,'已核实演示资料')
const menu=(await elder(`/dining/menus/${pid}?menu_date=${day}`)).meals.find(m=>m.meal_type==='lunch')
assert.ok(menu.excluded.some(x=>x.reasons.join('').includes('蛋类')))
const picks=menu.items.filter(x=>x.recommended)
assert.ok(picks.length>=2&&picks.every(x=>x.reasons.length))
const orders='/dining/orders/'+pid
const order=await elder(orders,{menu_date:day,meal_type:'lunch',dish_ids:picks.map(x=>x.id)},'POST')
const row=(await expert(query)).analysis.rows.find(r=>r.source==='order'&&r.meal==='lunch')
assert.ok(Math.abs(row.totals.energy_kcal-picks.reduce((s,d)=>s+d.nutrition.energy_kcal,0))<0.01)
assert.ok((await site('/supplier/orders?menu_date='+day)).find(x=>x.id===order.id).requirements.join('').includes('蛋类'))
for(const status of ['accepted','preparing','ready','completed']){
  await site('/supplier/orders/'+order.id,{status},'PUT')
  assert.equal((await elder(orders+'?menu_date='+day)).find(x=>x.id===order.id).fulfillment.status,status)
}
await elder('/personal/records/'+pid,{record_date:today,meal_type:'breakfast',items:[{name:picks[0].name,dish_id:picks[0].id,servings:0.5}]},'PUT')
await elder('/personal/records/'+pid,{record_date:today,meal_type:'lunch',items:[{name:'未匹配食物'}]},'PUT')
const rows=(await expert(`/nutrition/assessment/${pid}?menu_date=${today}`)).analysis.rows
assert.equal(rows.find(x=>x.meal==='breakfast'&&x.source==='actual').totals.energy_kcal,picks[0].nutrition.energy_kcal/2)
assert.equal(rows.find(x=>x.meal==='lunch'&&x.source==='actual').totals.energy_kcal,null)
console.log('health, order, nutrition, fulfillment, records passed')
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'})
try{
  for(const i of [0,2]){
    const page=await browser.newPage({viewport:{width:i?1366:390,height:844}})
    page.setDefaultTimeout(6000)
    page.on('pageerror',e=>console.log(e.message))
    await page.goto(base)
    await page.locator('[autocomplete=username]').fill(creds[i][0])
    await page.locator('[type=password]').fill(creds[i][1])
    const click=text=>page.getByText(text,{exact:true}).first().click()
    await click('登录')
    if(!i){
      await click('全部功能')
      await page.getByLabel('搜索功能').fill('订餐')
      await click('院内选餐')
      await page.getByLabel('用餐日期').fill(day)
      await click('只看推荐')
      await page.locator('.szPick').first().waitFor()
      assert.equal(await page.locator('.szPick').count(),await page.locator('.recipes article').count())
    }else{
      await click('评估菜单适配')
      await page.locator('#assessmentForm select').selectOption(String(pid))
      await page.locator('#assessmentForm input').fill(day)
      await page.getByText('占每日目标',{exact:true}).first().waitFor()
    }
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    console.log('UI passed',i)
  }
}finally{await browser.close()}
