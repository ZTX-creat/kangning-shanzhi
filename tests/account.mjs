// Manual portal regression (not part of one-click CI).
// Needs a disposable server at http://127.0.0.1:8197. Pass a local credentials file as argv[2]
// (not committed) and the portal base URL as argv[3]. The file must contain exactly one line for
// each label 养老院用户 / 普通用户 / 家属 / 康宁颐养院 / 邻里暖心助餐中心 / 陈营养师 / 系统管理员,
// with the label first and <username> <password> as the last two whitespace-separated fields.
import {readFile} from 'node:fs/promises'
import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
const lines=(await readFile(process.argv[2],'utf8')).split(/\r?\n/).filter(x=>/^(养老院用户|普通用户|家属|康宁颐养院\s|邻里暖心助餐中心\s|陈营养师\s|系统管理员\s)/.test(x))
assert.equal(lines.length,7)
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'})
const errors=[]
try{
for(const [i,line] of lines.entries()){
  const [u,p]=line.trim().split(/\s+/).slice(-2)
  const page=await browser.newPage({viewport:i===1||i>2?{width:1366,height:860}:{width:390,height:844}})
  page.setDefaultTimeout(4500)
  page.on('pageerror',e=>errors.push([i,e.message]))
  page.on('response',r=>{if(r.status()>=400) errors.push([i,new URL(r.url()).pathname,r.status()])})
  await page.goto(process.argv[3])
  await page.locator('input[autocomplete=username]').fill(u)
  await page.locator('input[type=password]').fill(p)
  await page.getByText('登录',{exact:true}).click()
  await page.waitForTimeout(550)
  console.log(i,(await page.locator('body').innerText()).slice(0,80),errors)
  if(i<3){
    await page.screenshot({path:`check${i}.png`})
    for(const hash of ['ask','knowledge','well','food','family','messages','health','records','orders','menu','institutions','nutrition-services','me',...(i?['service','recipes','plans']:[])]){
      await page.evaluate(hash=>location.hash='#/'+hash,hash)
      await page.waitForTimeout(170)
      if(hash==='ask'&&await page.locator('.consult').count()){
        await page.getByText('有哪些过敏和禁忌？').click()
        await page.waitForTimeout(300)
        if(!await page.locator('.consult [aria-live]').innerText())errors.push([i,'ask'])
      }
      if(await page.locator('[role=alert]').count())errors.push([i,hash,await page.locator('[role=alert]').innerText()])
      if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1))errors.push([i,hash,'overflow'])
    }
  }else{
    assert.ok(await page.locator('.supplier-nav').count())
    for(const b of await page.locator('.supplier-nav button').all()){
      await b.click()
      await page.waitForTimeout(150)
      const msg=await page.locator('#supplierToast,#consoleToast').allTextContents()
      if(msg.join(''))errors.push([i,msg])
    }
  }
  await page.close()
}
}finally{await browser.close();console.log(errors)}
assert.deepEqual(errors,[])
