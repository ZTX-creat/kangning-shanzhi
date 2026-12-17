import {offset} from './daily'
import {normalize} from './mealQuestions'
import {reminderDraft} from './assistantActions'
import {applyService} from './serviceTasks'

const slots={早餐:'breakfast',午餐:'lunch',晚餐:'dinner'}
const label=key=>Object.keys(slots).find(k=>slots[k]===key)
const active=o=>o.status!=='cancelled'&&o.fulfillment?.status!=='cancelled'
const orders=(id,day)=>`/dining/orders/${id}?menu_date=${day}`
const notes=id=>`/api/account/companion/notes/${id}`
const records=(id,day)=>`/personal/records/${id}?record_date=${day}`
const price=n=>n==null?'金额待核对':`${n}元`
const destination=(day,text)=>({title:'请核对餐食',text,page:'orders',day,button:'查看订单'})
const group=category=>[['staple','porridge'],['meat','bean','egg'],['vegetable'],['soup']].findIndex(g=>g.includes(category))
const mealTime=(t,s)=>offset(s.today,t.includes('后天')?2:t.includes('明天')?1:t.includes('昨天')?-1:0)
const cents=d=>Math.round(d.unit_price*100)
const same=(a,b)=>a.length===b.length&&a.every(i=>b.includes(i))

export async function review(forms,s,draft){
  const {day,meal,action,dishes,revision}=draft
  const request={day,meal,action,dishes,revision}
  const r=await forms.write('/dining/assistant/'+s.id,request,'POST')
  if(!r?.confirmation)throw Error('暂时无法核对，请使用原来的订餐页。')
  const where=[r.place.institution,({delivery:'送餐到家',community:'社区就餐',institution:'院内用餐'})[r.place.mode],
    r.place.address,r.place.mode==='delivery'&&r.place.contact].filter(Boolean).join('，')
  const before=action==='改餐'?`原餐 ${r.previous.join('、')}，${price(r.previous_total)}。\n`:''
  return {title:`请核对${action}`,text:`${r.name}，${day}${label(meal)}。${r.family?'原订单由家人'+r.family+'代订。':''}\n${before}${action==='退餐'?'将取消':''}${r.dishes.join('、')}，${price(r.total)}。\n${where}。\n请说“确认${action}”或“先不办”。`,
    food:draft.food,task:{...draft,id:s.id,owner:s.owner,request:{...request,confirmation:r.confirmation},review:r,expires:Date.now()+180000}}
}

export async function batchTask(raw,s,forms){
  const t=normalize(raw)
  const match=t.match(/^(?:请|麻烦)?(?:帮我|给我)?(?:订|安排)(?:未来|接下来)?(今天|明天|后天|三天|3天|一周|一个?星期|七天|7天)(?:一整天|一天)?的?(?:三餐|饭|餐食)?(?:每天(?:别超过|不超过|预算)(\d+)(?:元|块钱?))?$/)
  if(!match)return
  const count=/周|星期|七天|7天/.test(t)?7:/三天|3天/.test(t)?3:1
  const start=t.includes('今天')?0:t.includes('后天')?2:1
  const limit=match[2]?Number(match[2])*100:Infinity
  const tasks=[],lines=[]
  let total=0
  const recent=new Set()
  const menu=s.bound||s.serviceHome
  for(let i=0;i<count;i++){
    const day=offset(s.today,start+i)
    const [ordersForDay,plans,offers]=await Promise.all([forms.read(orders(s.id,day)),forms.read(`/personal/plans/${s.id}?plan_date=${day}`),menu?forms.read(`/dining/menus/${s.id}?menu_date=${day}`):null])
    let dayTotal=0
    const dayTasks=[],summary=[]
    for(const [name,meal] of Object.entries(slots)){
      const prev=ordersForDay.find(o=>active(o)&&o.meal_type===meal)
      if(prev||plans.some(p=>p.meal_type===meal)){
        if(prev)dayTotal+=prev.supplier_info?.total==null?Infinity:Math.round(prev.supplier_info.total*100)
        summary.push(name+'已有安排，保留')
        continue
      }
      const offer=menu?offers.meals.find(m=>m.meal_type===meal):await forms.read(`/personal/recommendations/${s.id}?plan_date=${day}&meal_type=${meal}`)
      if(!offer||menu&&!offer.open){summary.push(name+'未开放');continue}
      const list=offer.items.filter(d=>d.eligible!==false&&d.remaining!==0&&(!menu||d.unit_price!=null))
      if(menu&&Number.isFinite(limit))list.sort((a,b)=>cents(a)-cents(b))
      else list.sort((a,b)=>Number(recent.has(a.id))-Number(recent.has(b.id)))
      const food=[0,1,2,3].map(k=>list.find(d=>group(d.category)===k)).filter(Boolean)
      if(!food.length){summary.push(name+'暂无合适搭配');continue}
      const dishes=food.map(d=>d.id)
      if(menu){
        try{
          const {task}=await review(forms,s,{day,meal,action:'订餐',revision:'',dishes})
          dayTasks.push(task)
          dayTotal+=Math.round(task.review.total*100)
          summary.push(name+task.review.dishes.join('、')+'，'+price(task.review.total))
        }catch(e){summary.push(`${name}跳过，${e.message}`);continue}
      }else{
        dayTasks.push({id:s.id,owner:s.owner,day,meal,action:'保存计划',expires:Date.now()+180000,
          change:{type:'plan',url:'/personal/plans/'+s.id,body:{plan_date:day,meal_type:meal,dish_ids:dishes,expected_revision:''}}})
        summary.push(name+food.map(d=>d.name).join('、'))
      }
      dishes.forEach(id=>recent.add(id))
    }
    if(dayTotal>limit){lines.push(day+' 当日费用超过预算或无法核实，整天跳过。');continue}
    lines.push(day+' '+summary.join('；'))
    tasks.push(...dayTasks)
    if(menu)total+=dayTasks.reduce((n,t)=>n+Math.round(t.review.total*100),0)
  }
  if(!tasks.length)return {title:'没有新增安排',text:lines.join('\n'),page:'calendar',button:'查看三餐'}
  const place=tasks[0].review?.place
  if(menu&&tasks.some(t=>JSON.stringify(t.review.place)!==JSON.stringify(place)))throw Error('供餐地点发生变化，请重新核对。')
  const action=menu?'批量订餐':'批量计划'
  const head=[s.people.find(p=>p.id===s.id)?.name,place?.institution,place?.address,place?.contact,menu?`新增${tasks.length}餐共${total/100}元`:`保存${tasks.length}餐居家计划，不会下单`].filter(Boolean).join('，')
  return {title:'请逐餐核对',text:[head,...lines,`请说“确认${action}”或“先不办”。`].join('\n'),
    task:{action,id:s.id,owner:s.owner,expires:tasks[0].expires,batch:tasks}}
}

function adjust(t,items,original){
  const avoid=t.match(/(?:不想吃|不吃|不要(?!超过)|换掉)(.{1,8}?)(?:给我换个便宜点的|换成.+)?$/)?.[1]
  const keep=t.match(/^(.{1,10}?)留着其他换换$/)?.[1]
  const want=t.match(/(?:换成|我想吃|还是|改成|想喝)(.{1,10}?)吧?$/)?.[1]
  const cheap=/便宜|太贵|省钱|贵了/.test(t)
  const budget=t.match(/(?:超过|预算)(\d+)(?:元|块)/)?.[1]
  const next=keep||/换一份|换一套|换个汤|换个菜/.test(t)
  const light=/清淡|少盐/.test(t)
  if(!want&&!avoid&&!cheap&&!budget&&!next&&!light)return
  const match=(d,word)=>word&&(d.name+' '+(d.ingredients||'')).includes(word)
  const selected=want&&items.find(d=>d.name.includes(want))
  if(keep&&!original.some(d=>match(d,keep)))return {error:'没找到想保留的菜，请说完整菜名。'}
  if(selected&&avoid&&(match(selected,avoid)||original.some(d=>match(d,avoid)&&group(d.category)!==group(selected.category))))return {error:'没有找到合适的替换，请重新核对。'}
  if(want&&!selected||avoid&&!original.some(d=>match(d,avoid)))return {error:'没找到对应的菜品，原安排不变。请说完整菜名。'}
  const rows=original.map(d=>{
    if(match(d,keep))return d
    if(selected)return group(selected.category)===group(d.category)?selected:d
    if(avoid&&!match(d,avoid)||t.includes('换个汤')&&d.category!=='soup')return d
    const pool=items.filter(x=>group(x.category)===group(d.category)&&!match(x,avoid)&&(!next||x.id!==d.id))
    if(cheap||budget)pool.sort((a,b)=>cents(a)-cents(b))
    if(light)pool.sort((a,b)=>(a.nutrition?.sodium_mg??Infinity)-(b.nutrition?.sodium_mg??Infinity))
    return pool[0]||(!avoid&&d)
  })
  if(selected&&!rows.includes(selected)&&rows.length<5)rows.push(selected)
  const sum=a=>a.reduce((n,d)=>n+cents(d),0)
  if(rows.some(d=>!d)||next&&same(rows.map(d=>d.id),original.map(d=>d.id))||budget&&sum(rows)>Number(budget)*100||cheap&&sum(rows)>=sum(original))
    return {error:'暂时没有符合要求的替换，原安排不变。'}
  return {rows}
}

export async function mealTask(raw,s,forms,current,prior,deck){
  const t=normalize(raw)
  const key=slots[t.match(/早餐|午餐|晚餐/)?.[0]]
  const day=mealTime(t,s)
  const cancel=/^(?:帮我|请|我要|我)?(?:今天|明天|后天)?(?:把)?(?:早餐|午餐|晚餐)?(?:取消|退掉|退餐|不吃了|不订了|取消掉)(?:今天|明天|后天)?的?(?:早餐|午餐|晚餐)?(?:订单|订餐)?了?$/.test(t)
  const edit=/^(?:我想|帮我|我要)?(?:修改|改一下|改改)(?:今天|明天|后天)?的?(?:早餐|午餐|晚餐)(?:订单)?$/.test(t)
  const book=/^(?:请|麻烦)?(?:我想|帮我|给我|我要)?(?:订|定|选|安排)(?:个|一份|一下)?(?:今天|明天|后天)?的?(早餐|午餐|晚餐)(?:别太贵|不要超过\d+元|别超过\d+块钱?)?$/.test(t)
  const check=/^(?:好|行|可以)?(?:就吃这份|就这一份|就吃这一份|核对这份餐|确认订餐|就这个|核对订餐)$/.test(t)
  const existing=prior?.task?.request||prior?.editing
  if(check&&existing)return prior
  if(check&&deck&&s.day===s.today&&(s.bound||s.serviceHome)&&!existing){
    return review(forms,s,{day:s.day,meal:current,action:'订餐',revision:'',dishes:deck.plate.map(d=>d.id),food:deck.plate})
  }
  if(!cancel&&!edit&&!book&&!existing)return
  if(!key&&(cancel||edit))return {title:'您想调整哪一餐？',text:'请说日期和餐次，例如“取消明天午饭”。目前没有变更。'}
  if(book&&s.day===day&&current===key&&deck&&(s.bound||s.serviceHome)&&!/(贵|超过)/.test(t))return
  const follow=existing&&!cancel&&!edit&&!book
  if(follow&&(!/^(?:换|还是|我想吃|我不吃|不吃|我不想吃|不想吃|改成|便宜|清淡|撤销|刚才那份|这份|为什么推荐|多少钱|贵了|别超过|不要超过|预算|给我换|这顿饭营养|.{1,10}留着其他换换)/.test(t)||key||existing.action==='退餐'))return
  const date=follow?existing.day:day,meal=follow?existing.meal:key
  const order=(await forms.read(orders(s.id,date))).find(o=>o.meal_type===meal&&active(o))
  if(follow&&(order?.revision||'')!==existing.revision)return destination(date,'这餐已经变化，请先核对新订单。')
  if((cancel||edit)&&!order)return destination(date,`${date}${label(meal)}没有有效订单。`)
  if(book&&order)return destination(date,`${date}${label(meal)}已经订过${order.items.map(i=>i.dish.name).join('、')}，不用重复订餐。`)
  const base={day:date,meal,action:cancel?'退餐':order?'改餐':'订餐',revision:order?.revision||''}
  if(cancel)return review(forms,s,{...base,dishes:[]})
  if(order&&(order.special||order.hold||order.fulfillment?.status!=='submitted'))return destination(date,'这餐需要联系工作人员调整。')
  const data=await forms.read(`/dining/menus/${s.id}?menu_date=${date}`)
  if(!data.context?.active)return {title:'请先选择供餐方式',text:'当前没有可用的供餐机构。',page:'service',button:'选择机构'}
  const menu=data.meals.find(m=>m.meal_type===meal)
  const pool=menu?.items.filter(d=>d.remaining!==0&&d.eligible!==false&&d.unit_price!=null)||[]
  if(!menu?.open||!pool.length)return destination(date,data.message||'本餐已截止、尚未开放或没有可选菜品。')
  const ids=follow?existing.dishes:order?.items.map(i=>i.dish.id)
  const original=ids?ids.map(id=>pool.find(d=>d.id===id)):[0,1,2,3].map(i=>pool.find(d=>group(d.category)===i)).filter(Boolean)
  if(!original.length||original.some(d=>!d))return destination(date,'原菜品已无法全部选用，请重新核对。')
  const draft={...base,dishes:original.map(d=>d.id)}
  const summary=original.map(d=>d.name).join('、')
  if(follow&&order&&/还是原来那份/.test(t))return destination(date,'保留原订单，没有改餐。')
  if(edit)return {title:'想换哪道菜？',editing:draft,text:`${date}${label(meal)}，原餐是${summary}。可以说“换成鸡蛋”或“换个便宜点的”。`}
  if(follow&&/营养|多少钱|为什么推荐/.test(t)){
    const n=original.map(d=>d.nutrition?.energy_kcal)
    const extra=t.includes('营养')?(n.every(Number.isFinite)?`共约${Math.round(n.reduce((a,b)=>a+b,0))}千卡`:'能量资料不全'):
      t.includes('推荐')?original.flatMap(d=>d.reasons||[]).join('。'):''
    return {...prior,text:[extra,prior.text].filter(Boolean).join('\n')}
  }
  const undo=/撤销|刚才那份/.test(t)
  const changed=undo&&prior.task?.previous?{rows:prior.task.previous.map(id=>pool.find(d=>d.id===id))}:adjust(t,pool,original)
  if(changed?.error||follow&&!changed||changed?.rows?.some(d=>!d))return {title:'请再说一次',editing:draft,text:changed?.error||'没有更改，请说想换的菜名。'}
  const food=changed?.rows||original
  if(order&&same(food.map(d=>d.id),order.items.map(i=>i.dish.id)))return {title:'保持原餐',text:summary+'。没有修改订单。',editing:draft}
  return review(forms,s,{...base,food,dishes:food.map(d=>d.id),previous:changed?draft.dishes:null})
}

export async function dailyTask(raw,s,forms,current){
  const t=normalize(raw)
  const person=s.people.find(p=>p.id===s.id)?.name
  const base={id:s.id,owner:s.owner,expires:Date.now()+180000}
  if(/提醒我/.test(raw)&&!/[，,。；;].+/.test(raw)){
    const draft=reminderDraft(raw.replace(/[。！]$/,'')) 
    if(!draft.date||!draft.text||draft.date<=new Date())return
    const n=await forms.read(notes(s.id))
    const item={text:draft.text,done:false,daily:draft.daily,due:draft.date.toISOString()}
    if(n.tasks.some(r=>!r.done&&r.text===item.text&&Date.parse(r.due)===+draft.date))return {title:'已有相同提醒',text:item.text,tasks:true}
    return {title:'请核对提醒',text:`${person}，${draft.date.toLocaleString()}，${item.daily?'每天':''}${item.text}。请说“确认提醒”或“先不办”。`,
      task:{...base,action:'提醒',body:{...n,tasks:[item,...n.tasks]}}}
  }
  const match=t.match(/^(?:我)?(?:今天|昨天)?(早餐|午餐|晚餐)?(?:我)?(?:只)?(吃完了|吃了一半|吃了一点|没有吃)$/)
  if(!match)return
  const meal=slots[match[1]]||current,day=mealTime(t,s)
  if(!label(meal)||!match[1]&&(s.day!==s.today||t.includes('昨天')))return
  const rows=await forms.read(records(s.id,day))
  if(rows.some(r=>r.meal_type===meal))return {title:'已有饮食记录',text:'请先核对原记录。',button:'查看记录',page:'records',day}
  const order=(await forms.read(orders(s.id,day))).find(o=>o.meal_type===meal&&active(o))
  const source=order||(await forms.read(`/personal/plans/${s.id}?plan_date=${day}`)).find(o=>o.meal_type===meal)
  if(!source)return {title:'吃了哪些菜？',text:'没有查到这餐的安排，请说出食物和份量。'}
  const fraction={吃完了:1,吃了一半:.5,吃了一点:.25,没有吃:0}[match[2]]
  const items=source.items.map(i=>({name:i.dish?.name||i.name,dish_id:i.dish?.id||i.id,servings:(i.qty??i.servings??1)*fraction}))
  const note=`口述估算 · 按${order?'订单':'计划'}的${fraction*100}%计算`
  return {title:'核对实际饮食',text:`${person}，${day}${label(meal)}，${note}。${items.map(i=>i.name+i.servings+'份').join('、')}。请说“确认记录”或“先不办”。`,
    task:{...base,action:'记录',day,meal,body:{create_only:true,record_date:day,meal_type:meal,items,note}}}
}

export async function execute(task,s,forms,verifyOnly=false){
  const {id,day,meal,action,request,body}=task
  if(task.owner!==s.owner||id!==s.id||!verifyOnly&&Date.now()>task.expires)throw Error('核对信息已过期，请重新提出需求。')
  if(task.batch){
    const lines=[]
    let unknown=false
    for(const item of task.batch){
      const prefix=item.day+label(item.meal)
      if(item.result&&!item.result.verify){lines.push(prefix+' '+item.result.title+' '+item.result.text);continue}
      if(unknown&&!verifyOnly||verifyOnly&&!item.result){lines.push(prefix+' 未提交');continue}
      try{
        item.result=await execute(item,s,forms,verifyOnly)
        if(item.result.verify)unknown=true
        lines.push(prefix+' '+item.result.title+' '+item.result.text)
      }catch(e){lines.push(prefix+' '+e.message)}
    }
    return {title:'逐餐办理结果',text:lines.join('\n'),verify:unknown?task:null,page:'calendar',button:'查看三餐'}
  }
  if(task.change)return applyService(task,forms,verifyOnly)
  let receipt,issue=''
  if(!verifyOnly){
    try{
      receipt=request?await forms.write('/dining/assistant/'+id,request,'POST'):
        await forms.write(action==='提醒'?notes(id):'/personal/records/'+id,body)
    }catch(e){
      if(e.status>=400&&e.status<500)return {title:'未提交，请重新核对',text:e.message,...(request?{page:'orders',day,button:'查看订单'}:{})}
      issue=e.message
    }
  }
  try{
    if(request){
      const rows=await forms.read(orders(id,day))
      const o=rows.find(r=>r.meal_type===meal)
      const found=action==='退餐'?o?.status==='cancelled'&&o.revision===request.revision:
        o&&active(o)&&!o.hold&&o.revision!==request.revision&&(!receipt||o.revision===receipt.revision)&&
        same(request.dishes,o.items.map(i=>i.dish.id))&&o.fulfillment?.address===task.review.place.address&&
        o.fulfillment.mode===task.review.place.mode&&o.fulfillment.institution===task.review.place.institution
      if(found)return {title:action==='退餐'?'已核实退餐':'已核实订单',text:`${day}${label(meal)}，${action==='退餐'?'已取消':o.items.map(i=>i.dish.name).join('、')+'，'+price(o.supplier_info?.total??task.review.total)+'，'+o.fulfillment.address}。`,page:'orders',button:'查看订单',day}
    }else if(action==='提醒'){
      const fresh=await forms.read(notes(id)),item=body.tasks[0]
      if(fresh.revision>body.revision&&fresh.tasks.some(t=>!t.done&&t.text===item.text&&t.daily===item.daily&&Date.parse(t.due)===Date.parse(item.due)))
        return {title:'已核实提醒',text:new Date(item.due).toLocaleString()+'，'+item.text,tasks:true}
    }else{
      const row=(await forms.read(records(id,day))).find(r=>r.meal_type===meal)
      if(row&&row.note===body.note&&row.items.length===body.items.length&&body.items.every((i,k)=>i.name===row.items[k].name&&i.servings===row.items[k].servings))
        return {title:'已核实饮食记录',text:`${day}${label(meal)}，${body.note}`,page:'records',button:'查看记录',day}
    }
  }catch(e){issue=issue||e.message}
  return {title:'未核实办理结果',text:(issue||'暂未查到一致的结果。')+' 请先核对，勿重复提交。',verify:task}
}
