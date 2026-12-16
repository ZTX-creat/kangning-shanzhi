import {chromium} from 'playwright-core'
import {resolve} from 'node:path'
import assert from 'node:assert/strict'
const root=resolve(process.argv[2])
const browser=await chromium.launch({channel:'chrome'})
try{
for(const width of [390,320,1280]){
  const p=await browser.newPage({viewport:{width,height:844},isMobile:width<500})
  p.setDefaultTimeout(4000)
  const errors=[]
  p.on('pageerror',e=>{errors.push(e.message);console.log(e.message)})
  const items=['清蒸鱼','番茄炒蛋','炒青菜','西兰花','米饭','冬瓜汤'].map((name,i)=>({
    name,id:i+1,category:['meat','egg','vegetable','vegetable','staple','soup'][i],
    unit_price:[8,5,2,3,1,2][i],image:`/dishes/${[1,6,7,10,14,12][i]}.webp`,
    nutrition:{energy_kcal:100+i,sodium_mg:200-i},reasons:i?[]:['根据您的口味推荐']
  }))
  const bound=width!==320
  const context={bound,active:bound,institution_name:bound?'康宁颐养院':'',address:'一楼餐厅'}
  const person={id:1,display:null,name:'张阿姨',context}
  const menus=['breakfast','lunch','dinner'].map(meal_type=>({meal_type,items,open:true,deadline:'2099-01-01T17:00:00'}))
  const orders=[],plans=[],records=[]
  let submits=0
  await p.route('**/*',r=>{
    const req=r.request(),path=new URL(req.url()).pathname
    const json=json=>r.fulfill({json})
    if(path==='/'||/^\/(assets|dishes|art)\//.test(path))return r.fulfill({path:resolve(root,path==='/'?'index.html':path.slice(1))})
    if(path==='/api/health')return json({accounts:true})
    if(path==='/auth/login')return json({user:{roles:['elder'],real_name:'张阿姨'},access_token:'fixture'})
    if(path==='/family/display/1')person.display=req.postDataJSON().mode
    if(path==='/dining/people')return json([person])
    if(path==='/dining/menus/1')return json({meals:menus,context})
    if(path.includes('/recommendations/'))return json({items})
    if(path.includes('/intake/'))return json({count:0,missing:[]})
    if(path.includes('/records/')){
      if(req.method()==='PUT')records.push(req.postDataJSON())
      return json(records)
    }
    if(path.includes('/orders/')||path.includes('/plans/')){
      if(req.method()!=='GET'){
        submits++
        const {meal_type,dish_ids}=req.postDataJSON()
        const chosen=items.filter(i=>dish_ids.includes(i.id))
        if(bound)orders.push({meal_type,items:chosen.map(dish=>({dish})),family_name:'小张',fulfillment:{status:'completed'}})
        else plans.push({meal_type,items:chosen})
        if(width===1280)return r.abort()
      }
      return json(path.includes('/orders/')?orders:plans)
    }
    if(path.includes('/ask/'))return json({configured:true,messages:[]})
    return json([])
  })
  await p.goto('http://senior.test/')
  await p.fill('input[autocomplete=username]','test')
  await p.fill('input[type=password]','test')
  await p.click('.sign .primary')
  await p.click('.chooseMode button:first-of-type')
  await p.waitForSelector('.today .deck')
  await p.click('.mealTabs button:nth-child(2)')
  await p.waitForSelector('.today .deck')
  await p.evaluate(()=>Promise.all(document.getAnimations().map(a=>a.finished)))
  await p.screenshot({path:`senior-${width}.png`})
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await p.click('.elderNav button:nth-child(2)')
  await p.waitForSelector('.quick-switch')
  for(const large of [false,true]){
    await p.locator('.unified').first().evaluate((el,on)=>el.classList.toggle('large-font',on),large)
    for(const more of [false,true]){
      const quick=p.locator('.assistant-quick')
      assert.equal(await quick.locator('button').count(),4)
      assert.equal(await quick.evaluate(el=>el.classList.contains('questions')),more)
      assert(await quick.evaluate(el=>[el,...el.children].every(b=>b.scrollWidth<=b.clientWidth+1 && b.clientHeight>=48)))
      assert(await p.locator('.assistant-compose').evaluate(el=>el.getBoundingClientRect().bottom<=innerHeight && el.scrollWidth<=el.clientWidth))
      if(large&&!more)await p.screenshot({path:`assistant-${width}.png`})
      await p.click('.quick-switch')
    }
  }
  await p.locator('.unified').first().evaluate(el=>el.classList.remove('large-font'))
  if(bound)await p.getByText('帮我订午饭',{exact:true}).click()
  else await p.locator('.assistant-head button').last().click()
  await p.click('button[aria-label="换掉清蒸鱼"]')
  await p.click('.deck .option')
  await p.click('.deck .confirm')
  assert.equal(submits,0)
  await p.click('dialog[open] form .strong')
  if(width===1280)await p.getByText('核实提交结果').click()
  await p.waitForSelector('.summaryDish')
  assert.equal(submits,1)
  if(bound){
    await p.getByText('家人小张已帮您订好午餐').waitFor()
    await p.getByText('没有吃',{exact:true}).click()
    await p.getByText('确认记录',{exact:true}).click()
    await p.getByText(/实际饮食 ·/).waitFor()
    assert(records[0].items.every(i=>i.servings===0))
    menus[2].open=false
    await p.click('.elderNav button:first-child')
    await p.waitForSelector('.mealTabs button:nth-child(3):has-text("已截止")')
    await p.click('.mealTabs button:nth-child(3)')
    await p.getByText('联系餐厅').click()
    assert.equal(await p.locator('.deck .confirm').count(),0)
  }
  await p.click('.elderNav button:last-child')
  await p.getByText('切换到标准模式').click()
  await p.waitForSelector('.greeting')
  assert.equal(person.display,'standard')
  assert.deepEqual(errors,[])
  console.log(width,'passed')
  await p.close()
}
}finally{await browser.close()}
