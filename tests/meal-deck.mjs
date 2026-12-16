import {chromium} from 'playwright-core'
import {resolve} from 'node:path'
import assert from 'node:assert/strict'

// Serve a built frontend with deterministic menus and an in-memory checkout.
const root=resolve(process.argv[2]||'dist')
const browser=await chromium.launch({channel:'chrome'})
try{
for(const [width,bound] of [[390,true],[320,false],[1280,true]]){
  const p=await browser.newPage({viewport:{width,height:844},hasTouch:true,isMobile:width<500})
  p.setDefaultTimeout(3500)
  const writes=[],errors=[]
  p.on('pageerror',e=>errors.push(String(e)))
  const items=['清蒸鱼','番茄炒蛋','炒青菜','西兰花','米饭','蛋花汤'].map((name,i)=>({
    name,id:i+1,category:['meat','egg','vegetable','vegetable','staple','soup'][i],
    unit_price:[8,5,2,3,1,2][i],image:`/dishes/${[1,6,7,10,14,12][i]}.webp`,
    reasons:i?[]:['近 7 天被选 12 次'],recommended:i===0
  }))
  const context={bound,active:bound,institution_name:bound?'康宁颐养院':''}
  const meals=['breakfast','lunch','dinner'].map(meal_type=>({meal_type,items,excluded:[],open:true,deadline:'2099-01-01T17:00:00'}))
  await p.route('**/*',r=>{
    const req=r.request(),path=new URL(req.url()).pathname
    if(path==='/'||/^\/(assets|dishes|art)\//.test(path))return r.fulfill({path:resolve(root,path==='/'?'index.html':path.slice(1))})
    if(path==='/api/health')return r.fulfill({json:{accounts:true}})
    if(path==='/auth/login')return r.fulfill({json:{user:{roles:['elder'],real_name:'张阿姨'},access_token:'fixture'}})
    if(req.method()!=='GET')writes.push([path,req.postDataJSON()])
    const json=path==='/dining/people'?[{id:1,name:'张阿姨',context}]:
      path.startsWith('/dining/menus/')?{meals,context}:path.startsWith('/personal/recommendations/')?{items}:
      path.startsWith('/personal/intake/')?{count:0,missing:[]}:[]
    return r.fulfill({json})
  })
  await p.addInitScript(()=>{
    localStorage.setItem('daily-simple','true')
    window.SpeechRecognition=class{
      start(){this.onresult({results:[[{transcript:'我不想吃鱼'}]]});this.onend()}
      abort(){}
    }
  })
  await p.goto('http://meal.test/')
  await p.fill('input[autocomplete=username]','test')
  await p.fill('input[type=password]','fixture')
  await p.click('.sign .primary')
  await p.click('.startMeal')
  await p.waitForSelector('.deck')
  const swipe=async dy=>{
    const photo=p.locator('.photo').first()
    await photo.scrollIntoViewIfNeeded()
    const box=await photo.boundingBox()
    const c=await p.context().newCDPSession(p)
    const send=(type,offset)=>c.send('Input.dispatchTouchEvent',{type,touchPoints:type==='touchEnd'?[]:[{x:box.x+30,y:box.y+box.height/2+offset}]})
    await send('touchStart',0)
    await send('touchMove',dy)
    await send('touchEnd',0)
    await c.detach()
  }
  await p.screenshot({path:`deck-${width}.png`,fullPage:true,animations:'disabled'})
  await p.click('.deck .manual')
  await p.waitForSelector('.recipes')
  await p.click('.mealSwitch button:first-child')
  await p.click('.deck .toolsRow button:last-child')
  await p.click('.deck [role=status] button')
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&Array.from(document.querySelectorAll('.photo img')).every(i=>i.naturalWidth)))
  await swipe(-68)
  await p.waitForSelector('[aria-label="换掉番茄炒蛋"]')
  await swipe(68)
  await p.click('[aria-label="换掉清蒸鱼"]')
  await p.click('.deck .option')
  await p.click('.deck .confirm')
  assert.equal(writes.length,0)
  await p.click('dialog[open] form .strong')
  await p.waitForURL('**/#/calendar')
  assert.equal(writes.length,1)
  assert.equal(writes[0][0],bound?'/dining/orders/1':'/personal/plans/1')
  assert.deepEqual(writes[0][1].dish_ids.sort(),[2,3,5,6])
  if(bound){
    meals.forEach(m=>m.deadline=new Date(Date.now()+4000).toISOString())
    await p.goto('http://meal.test/#/menu')
    await p.click('.deck .confirm')
    await p.waitForSelector('dialog[open] form .strong:disabled',{timeout:6500})
    assert.equal(writes.length,1)
  }
  assert.deepEqual(errors,[])
  console.log(width,'OK')
  await p.close()
}
}finally{await browser.close()}
