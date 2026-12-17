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
  Object.assign(items[1],{ingredients:'番茄、鸡蛋、葱',method:'番茄切块。鸡蛋炒熟。合炒。'})
  const context={bound,active:bound,institution_name:bound?'康宁颐养院':'',address:'一楼餐厅'}
  const person={id:1,display:null,name:'张阿姨',context}
  const menus=['breakfast','lunch','dinner'].map(meal_type=>({meal_type,items,open:true,deadline:'2099-01-01T17:00:00'}))
  const orders=[],plans=[],records=[]
  let submits=0
  let batch=false
  const saved=[]
  let notes={tasks:[],revision:0}
  await p.route('**/*',r=>{
    const req=r.request(),path=new URL(req.url()).pathname
    const json=json=>r.fulfill({json})
    if(path==='/'||/^\/(assets|dishes|art)\//.test(path))return r.fulfill({path:resolve(root,path==='/'?'index.html':path.slice(1))})
    if(path==='/api/health')return json({accounts:true})
    if(path.includes('/companion/notes/')){
      if(req.method()==='PUT')notes=req.postDataJSON()
      return json(notes)
    }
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
      if(batch){
        if(req.method()==='GET')return json(saved)
        const {meal_type,dish_ids}=req.postDataJSON()
        if(meal_type==='lunch')return r.fulfill({status:409,json:{detail:'餐费变动'}})
        saved.push({meal_type,items:items.filter(d=>dish_ids.includes(d.id))})
        if(meal_type==='dinner')return r.abort()
        return json({ok:true})
      }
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
    if(path.includes('/ask/'))return json({configured:true,messages:[],answer:'知识回答 '+req.postDataJSON()?.meal,mode:'deepseek'})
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
  if(width===390){
    await p.click('.deck .confirm')
    orders.push({meal_type:'lunch',revision:'family',family_name:'小张',items:[{dish:items[0]}],fulfillment:{status:'submitted'},supplier_info:{total:8,pickup_code:'036'}})
    await p.evaluate(()=>window.dispatchEvent(new Event('online')))
    await p.locator('dialog[open]').getByRole('button',{name:'查看最新安排'}).click()
    await p.locator('.pickup').getByText('036').waitFor()
    assert.equal(submits,0)
    orders.length=0
    await p.evaluate(()=>window.dispatchEvent(new Event('online')))
    await p.waitForSelector('.today .deck')
  }
  await p.evaluate(()=>Promise.all(document.getAnimations().map(a=>a.finished)))
  await p.screenshot({path:`senior-${width}.png`})
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  if(width===390)assert(await p.evaluate(()=>document.querySelector('.deck .confirm').getBoundingClientRect().bottom<=document.querySelector('.elderNav').getBoundingClientRect().top))
  await p.click('.elderNav button:nth-child(2)')
  const talk=p.locator('dialog.talk[open]')
  const click=label=>talk.getByRole('button',{name:label,exact:true}).click()
  const ask=async text=>{
    await click('打字问')
    await talk.locator('textarea').fill(text)
    await click('发送问题')
    await talk.locator('.response').waitFor()
  }
  for(const large of [false,true]){
    if(large)await click('切换大字')
    for(const more of [false,true]){
      if(more)await click('更多问题')
      assert(await talk.evaluate(el=>[el.querySelector('.body'),...el.querySelectorAll('button')].every(b=>b.scrollWidth<=b.clientWidth+1 && b.clientHeight>=46)))
      if(large&&!more)await p.screenshot({path:`assistant-${width}.png`})
      if(more)await click('返回')
    }
  }
  await click('切换大字')
  const say=async text=>{
    await click('打字问')
    await talk.locator('textarea').fill(text)
    await click('发送问题')
  }
  await ask('明天早上想喝粥，中午出去吃，晚上女儿回来，两个人吃饭，顺便提醒我下午三点买鸡蛋')
  await click('核对提醒')
  assert.match(await talk.locator('input[type=datetime-local]').inputValue(),/T15:00/)
  await click('返回')
  await click('核对三餐安排')
  await talk.getByText(/外出用餐/).waitFor()
  await click('返回')
  await click('返回')
  await say('帮我订三天的饭')
  await talk.locator('article').nth(8).waitFor()
  assert.equal(await talk.locator('article input:checked').count(),0)
  await click('返回')
  await say('明天中午我出去吃，早上想喝粥，晚上女儿回来吃饭，多准备一个人的饭')
  await talk.getByText(/外出用餐/).waitFor()
  await talk.getByText(/需要多人份/).waitFor()
  assert.equal(await talk.locator('article input:checked').count(),0)
  await click('返回')
  await ask('我不弄了')
  await talk.getByText('没有取消订单',{exact:true}).waitFor()
  await click('返回')
  await ask('鱼留着，其他帮我换换')
  assert.match(await talk.locator('.response').innerText(),/清蒸鱼.*西兰花/)
  await click('撤销换菜')
  await talk.getByText(/已恢复上次/).waitFor()
  await click('返回')
  await ask('我这星期吃得怎么样？明天的饭也帮我安排一下。')
  assert.match(await talk.locator('.response').innerText(),/三餐共记录.*[\s\S]*三餐安排待核对/)
  await click('核对三餐安排')
  await talk.getByText(/核对3餐/).waitFor()
  await click('返回')
  await say('今天鸡蛋挺好吃的，饭只吃了一半，青菜有点硬。')
  await talk.getByText(/建议复核 · 青菜有点硬/).waitFor()
  await talk.locator('select').selectOption('lunch')
  await talk.getByText('保存午餐').waitFor()
  assert.equal(await talk.locator('input[type=number]').inputValue(),'0.5')
  if(bound){
    await click('给餐厅反馈')
    assert.match(await talk.locator('textarea').inputValue(),/午餐.*青菜有点硬/)
    assert.doesNotMatch(await talk.locator('textarea').inputValue(),/鸡蛋/)
  }
  await click('返回')
  await say('你看看这些东西能做什么？')
  await talk.locator('textarea').fill('西红柿、鸡蛋')
  await click('用这些食材找菜谱')
  await talk.getByText('还需核对或补买：葱').waitFor()
  await click('记住这道菜')
  await click('下一步')
  await click('返回')
  await say('闺女快回来了，教我做刚才说的那个菜。')
  await talk.getByText(/2 \/ 4 · 番茄切块/).waitFor()
  await p.evaluate(()=>{
    const words=['下一步','再说一遍','帮我计时','三分钟','确认开始','停止']
    window.SpeechRecognition=class{
      start(){setTimeout(()=>this.onresult({results:[Object.assign([{transcript:words.shift()}],{isFinal:true})]}),30)}
      abort(){}
    }
    window.speechSynthesis.speak=u=>setTimeout(()=>u.onend?.(),10)
  })
  await click('开启连续语音')
  await talk.getByText('语音已停止').waitFor()
  await talk.getByText(/3 \/ 4 · 鸡蛋炒熟/).waitFor()
  assert(Math.abs(Date.parse(notes.tasks[0].due)-Date.now()-180000)<5000)
  await click('取消计时')
  await talk.getByText('已保存',{exact:true}).waitFor()
  await click('返回')
  await say('这上面写的什么？字太小了。')
  await talk.locator('textarea').fill('每100克 蛋白质8克 钠120毫克')
  await talk.getByText(/每100克 · 蛋白质8克，钠120毫克/).waitFor()
  await click('返回')
  assert.equal(submits,0)
  await click('打字问')
  await talk.locator('textarea').fill('早上喝了一碗粥，吃了一个鸡蛋，中午米饭只吃了一半，鱼吃完了')
  await click('发送问题')
  await talk.getByText('保存午餐').waitFor()
  assert.deepEqual(await talk.locator('input[type=number]').evaluateAll(nodes=>nodes.map(n=>n.value)),['1','1','0.5','1'])
  assert.equal(records.length,0)
  await click('返回')
  await click('拍照问我')
  await talk.getByText(/图片识别服务未配置/).waitFor()
  await talk.locator('textarea').fill('米饭、青菜')
  await click('核对饮食记录')
  await p.waitForSelector('dialog[open] .szFood')
  assert.equal(records.length,0)
  await p.keyboard.press('Escape')
  await p.click('.elderNav button:nth-child(2)')
  await click('拍照问我')
  await click('返回')
  await click('更多问题')
  await click('膳知记住了什么')
  await talk.locator('textarea').fill('喜欢白菜')
  await click('确认保存')
  await talk.getByText('已保存',{exact:true}).waitFor()
  assert.equal(notes.preferences,'喜欢白菜')
  await click('返回')
  await click('更多问题')
  await click('提醒与买菜清单')
  await talk.getByPlaceholder('买鸡蛋、准备午餐…').fill('买青菜')
  await click('确认添加')
  await talk.getByText('买青菜',{exact:true}).waitFor()
  await click('完成')
  await talk.getByText('已办 · 买青菜').waitFor()
  await click('返回')
  await click('更多问题')
  await click('提前安排三餐')
  await talk.getByText(/核对3餐/).waitFor()
  assert.equal(submits,0)
  batch=true
  p.once('dialog',d=>d.dismiss())
  await talk.getByText(/核对3餐/).click()
  assert.equal(saved.length,0)
  p.once('dialog',d=>d.accept())
  await talk.getByText(/核对3餐/).click()
  for(const meal of ['早餐','晚餐']){
    await talk.getByRole('article').filter({hasText:meal}).getByText('已核实安排',{exact:true}).waitFor()
  }
  await talk.getByText(/未提交成功.*餐费变动/).waitFor()
  assert.deepEqual(saved.map(x=>x.meal_type),['breakfast','dinner'])
  batch=false
  await click('返回')
  await click('我的饭订好了吗？')
  await talk.getByText(/未查到有效订单/).waitFor()
  await click('返回')
  await ask('最近七天吃得怎么样')
  assert.match(await talk.locator('.response').innerText(),/21顿尚无记录/)
  await click('返回')
  await ask('午餐几点截止，昨天晚餐多少钱')
  assert.match(await talk.locator('.response').innerText(),/17:00[\s\S]*昨天订单/)
  await click('返回')
  await ask('今天午餐几点截止')
  assert.match(await talk.locator('.response').innerText(),/17:00/)
  await click('继续打字问')
  await talk.locator('textarea').fill('那晚饭呢')
  await click('发送问题')
  await talk.getByText(/晚餐 · .*17:00/).waitFor()
  await click('返回')
  await p.evaluate(()=>{
    window.SpeechRecognition=class {
      start(){this.onresult({results:[Object.assign([{transcript:'今天吃了多少'}],{isFinal:true})]})}
      abort(){}
    }
    window.speechSynthesis.speak=()=>{}
  })
  await click('点一下，直接说')
  await talk.getByText(/午餐 · 未记录/).waitFor()
  await click('返回')
  await ask('想补钙吃什么？')
  assert.match(await talk.locator('.response').innerText(),/知识回答 lunch/)
  await click('返回')
  if(bound){
    await ask('今天中午不想吃鱼，给我换个便宜点的')
    assert.match(await talk.locator('.response').innerText(),/清蒸鱼换成番茄炒蛋/)
    await click('继续打字问')
    await talk.locator('textarea').fill('好，就这个。晚上女儿回来吃饭，你帮我想想做什么。')
    await click('发送问题')
    await click('核对这份餐')
    await p.waitForSelector('dialog[open] form .strong')
    assert.equal(submits,0)
    await p.keyboard.press('Escape')
    await p.click('.elderNav button:nth-child(2)')
    await ask('这份多少钱')
    await click('撤销换菜')
    await talk.getByText(/已恢复上次/).waitFor()
    await click('返回')
    await click('更多问题')
    await click('帮我订午饭')
    await talk.locator('.food').getByText('清蒸鱼').waitFor()
    await click('便宜一点')
    await click('撤销换菜')
    await click('核对这份餐')
    await p.waitForSelector('dialog[open] form .strong')
    assert.equal(submits,0)
    await p.keyboard.press('Escape')
  }else await click('关闭问膳知')
  await p.click('button[aria-label="换掉清蒸鱼"]')
  await p.click('.deck .option')
  await p.click('.deck .confirm')
  assert.equal(submits,0)
  await p.click('dialog[open] form .strong')
  if(width===1280)await p.getByText('核实提交结果').click()
  await p.waitForSelector('.summaryDish')
  assert.equal(submits,1)
  await p.click('.elderNav button:nth-child(2)')
  await click('今天吃什么？')
  await talk.getByText(bound?/家人小张代订/:/未订餐/).waitFor()
  await click('返回')
  await click('打字问')
  await talk.locator('textarea').fill('米饭吃了一半，汤没喝')
  await click('发送问题')
  await p.waitForSelector('dialog[open] .szFood')
  assert.deepEqual(await p.locator('dialog[open] input[type=number]').evaluateAll(els=>els.map(el=>el.value)),['0.5','0'])
  assert.equal(records.length,0)
  await p.keyboard.press('Escape')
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
