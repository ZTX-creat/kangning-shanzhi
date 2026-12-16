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
  await p.waitForSelector('.chooseMode,.today,.greeting')
  if(await p.locator('.chooseMode').isVisible())await p.click('.chooseMode button:first-of-type')
  if(await p.locator('.greeting').isVisible()){
    await p.goto(url+'/#/me')
    await p.getByText('切换到长辈模式').click()
  }
  await p.waitForSelector('.today')
  await p.reload()
  await p.waitForSelector('.today')
  await p.screenshot({path:'live-today.png'})
  await p.click('.elderNav button:nth-child(2)')
  const talk=p.locator('dialog.talk[open]')
  await talk.getByText('更多问题').click()
  await talk.getByText('膳知记住了什么').click()
  await talk.locator('textarea').fill('喜欢青菜')
  await talk.getByText('确认保存').click()
  await talk.getByText('已保存',{exact:true}).waitFor()
  await talk.getByText('返回',{exact:true}).click()
  await talk.getByText('更多问题').click()
  await talk.getByText('提前安排三餐').click()
  await talk.locator('article').first().waitFor()
  await talk.locator('fieldset:not([disabled])').waitFor()
  await talk.getByText('关闭',{exact:true}).click()
  const next=p.getByText(/安排明天/).first()
  if(await next.isVisible())await next.click()
  else{
    if(await p.getByText('查看明天的餐食').isVisible())await p.getByText('查看明天的餐食').click()
    else{
      await p.click('.moreMeals summary')
      await p.getByText(/· 三餐日历/).click()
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
