import {chromium} from 'playwright-core'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'chrome'})
try{
  const p=await browser.newPage({viewport:{width:390,height:844},isMobile:true})
  p.setDefaultTimeout(7000)
  p.on('pageerror',e=>console.log(e.message))
  const url='http://127.0.0.1:'+process.argv[2]
  assert.notEqual(process.argv[2],'8174')
  await p.goto(url)
  await p.fill('[autocomplete=username]','zhang')
  await p.fill('[type=password]',readFileSync(0,'utf8'))
  await p.click('.sign .primary')
  await p.click('.chooseMode button:first-of-type')
  await p.waitForSelector('.today')
  await p.reload()
  await p.waitForSelector('.today')
  await p.screenshot({path:'live-today.png'})
  const next=p.getByText(/安排明天/).first()
  if(await next.isVisible())await next.click()
  else{
    if(await p.getByText('查看明天的餐食').isVisible())await p.getByText('查看明天的餐食').click()
    else{
      await p.click('.today .headline button')
      await p.click('[aria-label="后一天"]')
    }
    await p.click('.mealRow')
    await p.locator('dialog[open]').getByText('院内选餐').click()
  }
  await p.waitForSelector('.deck .confirm')
  await p.screenshot({path:'live-next.png'})
  await p.getByText('一步步选菜').click()
  await p.click('dialog[open] .option')
  if(await p.getByText('剩下帮我选').isVisible())await p.getByText('剩下帮我选').click()
  const sent=p.waitForResponse(r=>r.url().includes('/dining/orders/')&&r.request().method()==='POST')
  await p.getByText('提交订单',{exact:true}).click()
  const result=await sent
  assert(result.ok(),await result.text())
  await p.waitForSelector('.mealRow:has-text("已提交")')
  console.log('Mode saved, tomorrow menu, guided selection, confirmation and calendar passed')
}finally{await browser.close()}
