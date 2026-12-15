// Manual care-delivery regression. Run only against a disposable test database on port 8197.
// argv[2] is a local credentials file (not committed) with the same labeled lines described at the
// top of tests/account.mjs; argv[3] is an optional day offset (default 14). Screenshots are written
// to the working directory and are covered by the repository .gitignore.
import { readFile } from 'node:fs/promises'
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
const base='http://127.0.0.1:8197'
const lines=(await readFile(process.argv[2],'utf8')).split(/\r?\n/).filter(x=>/^(养老院用户|普通用户|家属|康宁颐养院\s|邻里暖心助餐中心\s|陈营养师\s|系统管理员\s)/.test(x))
async function call(path,body,method='GET',token='',status=200){
  const res=await fetch(base+path,{headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify(body),method})
  const d=await res.json()
  if(res.status!==status)throw Error(path+' '+res.status+' '+JSON.stringify(d.detail))
  return d
}
const accounts=await Promise.all(lines.map(async line=>{
  const [username,password]=line.trim().split(/\s+/).slice(-2)
  const {access_token}=await call('/auth/login',{username,password},'POST')
  return (path,body,method,status)=>call(path,body,method,access_token,status)
}))
const [elder,,,home,provider,,admin]=accounts
const {today}=await call('/api/health')
const day=new Date(Date.parse(today)+86400000*Number(process.argv[3]||14)).toISOString().slice(0,10)
const meal={meal_type:'lunch',menu_date:day}
const path=`/api/account/care?day=${day}&meal=lunch`
await provider(path,undefined,'GET',403)
const items=(await home('/supplier/products')).filter(x=>x.status==='active'&&x.allergen_checked).map(x=>({dish_id:x.id,capacity:50}))
await home('/supplier/menus',{...meal,items,deadline_at:day+'T09:00:00',published:true},'PUT')
const pid=(await elder('/orders/mine?menu_date='+day)).elder_id
const row=async()=>(await home(path)).rows.find(r=>r.id===pid)
const person=await row()
const dish=person.choices.find(c=>!c.reasons.length)
assert.ok(dish)
const payload={...meal,dish_ids:[dish.id],assistance:'护理代选',basis:'本人确认',diet:'个性化餐',texture:'原质地',instruction:'单独包装'}
const arrange='/api/account/care/resident/'+pid
await home(arrange,{...payload,instruction:''},'POST',422)
const {id}=await home(arrange,payload,'POST')
await home(arrange,payload,'POST',409)
const act=(action,extra={},status=200)=>home('/api/account/care/order/'+id,{action,...extra},'POST',status)
const step=(status,expected=200)=>home('/supplier/orders/'+id,{status},'PUT',expected)
await act('暂停',{reason:'核对要求'})
await step('accepted',409)
await act('恢复',{reason:'已确认'})
for(const status of ['accepted','preparing','ready'])await step(status)
await step('completed',409)
await admin('/dining/fulfillment/'+id,{status:'completed'},'PUT',409)
const {box,bedside}=await act('打印')
const change=await elder('/dining/health/'+pid,{note:'测试待审核风险'},'POST')
await act('交付',{box,bedside},409)
await admin('/dining/health-review/'+change.id,{approve:false,note:'测试说明已核对'},'PUT')
await act('交付',{box,bedside:'B000'},409)
assert.ok((await row()).history.some(x=>x.action==='核对失败'))
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'})
try{
  const page=await browser.newPage({viewport:{width:1366,height:860}})
  page.setDefaultTimeout(6000)
  const [username,password]=lines[3].trim().split(/\s+/).slice(-2)
  await page.goto(base)
  await page.locator('input[autocomplete=username]').fill(username)
  await page.locator('input[type=password]').fill(password)
  await page.getByText('登录',{exact:true}).click()
  await page.getByText('高级护理与特殊配餐',{exact:true}).click()
  await page.getByLabel('用餐日期').fill(day)
  await page.getByText('核对交付',{exact:true}).first().waitFor()
  await page.screenshot({path:'care-desktop.png'})
  await page.setViewportSize({width:390,height:844})
  await page.screenshot({path:'care-mobile.png'})
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
  await page.getByText('核对交付',{exact:true}).first().click()
  await page.getByLabel('餐盒码').fill(box)
  await page.getByLabel('床旁码').fill(bedside)
  await page.getByText('确认交付',{exact:true}).click()
  await page.getByText('双码已核对 · 已交付',{exact:true}).waitFor()
}finally{await browser.close()}
await act('交付',{box,bedside},409)
assert.equal((await row()).verified,true)
console.log('care flow passed')
