// Manual daily-diet / letters regression. Requires the disposable account fixture on port 8197
// (argv[2], not committed) with labeled lines for 养老院用户 / 普通用户 / 家属 / 康宁颐养院 / 邻里暖心助餐中心.
// Screenshots are written to the working directory and are covered by the repository .gitignore.
import {readFile} from 'node:fs/promises'
import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
const base='http://127.0.0.1:8197'
const lines=(await readFile(process.argv[2],'utf8')).split(/\r?\n/).filter(x=>/^(养老院用户|普通用户|家属|康宁颐养院\s|邻里暖心助餐中心\s)/.test(x))
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'})
try{
  const clients=await Promise.all(lines.map(async line=>{
    const [username,password]=line.trim().split(/\s+/).slice(-2)
    const session=await fetch(base+'/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username,password})}).then(r=>r.json())
    return async(path,body,method='GET',status=200)=>{
      const response=await fetch(base+path,{method,headers:{'Content-Type':'application/json',Authorization:'Bearer '+session.access_token},body:JSON.stringify(body)})
      assert.equal(response.status,status,path)
      return response.json()
    }
  }))
  const [resident,self,family,home,provider]=clients
  const [{profile_id,family_id}]=await family('/family/connections')
  const [{id}]=await resident('/dining/people')
  const thread=`/api/account/letters/${profile_id}/care?family=${family_id}`
  const message=await family(thread,{text:'测试关怀'},'POST')
  assert.equal((await self(thread))[0].id,message.id)
  await resident(thread,undefined,'GET',403)
  const wish=await resident(`/api/account/letters/${id}/wishes`,{text:'测试心愿'},'POST')
  await provider('/api/account/wishes',undefined,'GET',403)
  assert.ok((await home('/api/account/wishes')).some(r=>r.id===wish.id))
  await home('/api/account/wishes/'+wish.id,{text:'收到'},'PUT')
  assert.equal((await resident(`/api/account/letters/${id}/wishes`))[0].reply,'收到')
  const page=await browser.newPage({viewport:{width:1366,height:860}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('response',r=>{if(r.status()>=400)errors.push(r.url())})
  page.setDefaultTimeout(6000)
  const [u,p]=lines[1].trim().split(/\s+/).slice(-2)
  await page.goto(base+'/?demo')
  await page.locator('[autocomplete=username]').fill(u)
  await page.locator('input[type=password]').fill(p)
  const click=t=>page.getByText(t,{exact:true}).first().click()
  await click('登录')
  await page.locator('.foodphoto img').first().waitFor()
  await page.waitForTimeout(300)
  await page.screenshot({path:'home.png'})
  assert.ok(await page.locator('.foodphoto img').first().evaluate(i=>i.naturalWidth>0))
  await page.setViewportSize({width:390,height:844})
  await click('三餐')
  await page.locator('.calendar').waitFor()
  await page.locator('.mealRow').nth(1).click()
  await page.locator('dialog').getByText('自己做饭').click()
  await page.locator('.szTray').waitFor()
  await page.screenshot({path:'picker.png'})
  if(!await page.getByText('已选 · 移除',{exact:true}).count())await click('加入这餐')
  await click('保存计划')
  await click('确认保存')
  await page.locator('.calendar .mealRow').nth(1).click()
  await page.locator('dialog .soft').click()
  await page.getByLabel('实际份数').first().fill('0.5')
  await click('保存实际饮食')
  await page.locator('.calendar').getByText(/0.5份/).waitFor()
  await page.locator('.szTotals b').first().waitFor()
  await page.evaluate(()=>location.hash='#/lessons')
  await page.locator('.accountLinks button').first().click()
  await page.locator('.video-shell').waitFor()
  await page.keyboard.press('Escape')
  await click('首页')
  await click('社区就餐')
  await page.waitForFunction(()=>document.querySelector('#serviceMode')?.value==='community')
  assert.deepEqual(errors,[])
  console.log('Shanzhi calendar, records, photos, dining, letters and wishes passed')
}finally{await browser.close()}
