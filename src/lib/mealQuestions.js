import {offset} from './daily'

const labels={breakfast:'早餐',lunch:'午餐',dinner:'晚餐'}
const states={submitted:'已提交',accepted:'已接单',preparing:'备餐中',ready:'待领取或出餐',delivering:'配送中',completed:'已完成'}
const names=row=>row.items.map(item=>item.dish?.name||item.name).join('、')

export function spokenMeals(raw){
  if(/昨天|明天|后天|吗|怎么|能否|能不能|想吃|[?？]/.test(raw))return []
  let key
  const rows={}
  for(const chunk of raw.split(/[，,、。；;]/).filter(Boolean)){
    const part=normalize(chunk).replace(/^我?(今天)?/,'')
    const label=Object.values(labels).find(v=>part.startsWith(v))
    if(label)key=Object.keys(labels).find(k=>labels[k]===label)
    if(!key)return []
    const food=part.slice(label?.length||0)
    const amount=food.match(/^(?:我)?(?:吃|喝)了?([一二两三四五1-5半])(?:个|碗|份|杯|块)(.{1,24})$/)
    const fraction=food.match(/^(.{1,24}?)(?:只)?(吃完了?|喝完了?|没吃|没喝|吃了?一半|喝了?一半|吃了?一点)$/)
    if(!amount&&!fraction)return []
    const name=amount?.[2]||fraction[1]
    const servings=amount?({一:1,二:2,两:2,三:3,四:4,五:5,半:.5}[amount[1]]||Number(amount[1])):
      fraction[2].includes('半')?.5:fraction[2].includes('一点')?.25:fraction[2].startsWith('没')?0:1
    rows[key]??={key,label:labels[key],items:[],status:''}
    rows[key].items.push({name,servings})
  }
  return Object.values(rows)
}

export function kitchenTerms(raw){
  return raw.replace(/^.*?(?:家里只有|家里有|家里的|冰箱里有|冰箱里的|我有)/,'')
    .replace(/能做什么.*$/,'').replace(/西红柿/g,'番茄').split(/[和、，,。；;\s]+/).filter(Boolean)
}
export function matchingRecipes(items,terms){
  const score=d=>terms.filter(t=>(d.name+(d.ingredients||'')).replace(/西红柿/g,'番茄').includes(t)).length
  return items.filter(d=>!terms.length||score(d)).sort((a,b)=>score(b)-score(a)).slice(0,10)
}

// Resolve read-only parts before changing any selection, and keep unhandled clauses visible.
export async function combined(raw,s,read,current,deck,active){
  const pieces=raw.replace(/(怎么样)(?=明天)/,'$1，').split(/(?:[，,。；;？?！!]|还有|顺便)+/).map(v=>v.trim()).filter(Boolean)
  if(pieces.length<2||pieces.length>10)return
  const kitchen=pieces.find(p=>/能做什么|家里只有/.test(p))
  const week=pieces.find(p=>/这星期|这周|最近七天/.test(p))
  const plan=pieces.find(p=>/明天.*安排|安排.*三餐|三顿.*元/.test(p))
  if(!kitchen&&!(week&&plan))return
  const results=[],other=[]
  let avoid='',cheap=''
  for(const p of pieces){
    if(p===kitchen){
      const terms=kitchenTerms(p)
      const list=await read(`/personal/recommendations/${s.id}?plan_date=${s.today}&meal_type=dinner`)
      const hits=matchingRecipes(list.items,terms).slice(0,3)
      results.push('晚餐菜谱 · '+(hits.length?hits.map(d=>d.name).join('、')+'。请核对还需补充的食材。':'暂无匹配，请核对食材。'))
    }else if(p===week){
      const summary=await answerTasks('最近七天吃得怎么样',s,read,current,null,null,active)
      results.push(summary.text)
    }else if(p===plan)results.push('三餐安排待核对，还未提交。')
    else if(/不想吃|不吃/.test(p))avoid=p
    else if(/便宜/.test(p))cheap=p
    else{
      const result=await lookup(p,s,read,current)
      if(result)results.push(result.title+'\n'+result.text)
      else other.push(p)
    }
  }
  if(!active())return
  const draft=plateAnswer(avoid+cheap,deck,current)
  if(draft)results.unshift(draft.title+'\n'+draft.text)
  else if(avoid||cheap)other.push(avoid+cheap)
  if(other.length)results.push('尚未处理 · '+other.join('，'))
  return {title:'逐项核对',text:results.join('\n\n'),kitchen,plan,canUndo:draft?.canUndo,button:draft?.button,page:draft?.page}
}

export function normalize(raw){
  return raw.replace(/[，。！？?!\s]/g,'').replace(/早饭|早上/g,'早餐').replace(/午饭|中午/g,'午餐')
    .replace(/晚饭|晚上/g,'晚餐').replace('今儿','今天').replace('吃啥','吃什么')
}

// Only handle narrowly scoped requests locally. Health and open questions go through the original assistant.
export async function lookup(raw,s,read,current){
  const text=normalize(raw).replace(/^(我刚才忘了|我想问一下|请帮我看看|帮我看看|麻烦查下|我想看一下|请问)/,'')
    .replace(/我订的什么|订了啥/g,'订了什么').replace(/订的饭花了多少钱/,'花了多少钱')
    .replace(/订饭了吗|订上了吗|订好没有/,'订好了吗').replace(/早晨/,'早餐').replace(/晌午/,'午餐')
    .replace(/^现在还能订(早餐|午餐|晚餐)吗$/,'$1还能订吗')
    .replace(/^(我)?刚才订了什么$/,'订了什么')
    .replace(/^(谁帮我订的饭|女儿帮我订好了吗|家人帮我订好了吗|我在哪里吃饭|我的特殊配餐安排好了吗)$/,'订单')
    .replace(/做好了吗$|送到哪[里儿]了$|到哪了$/,'配送进度')
    .replace(/取餐码是多少$/,'取餐码')
  const query=text.match(/^(?:帮我查一下|看看|查一下|我想知道)?我?(昨天|今天|明天|后天)?(?:的)?(早餐|午餐|晚餐|三餐|这顿饭?|我的饭|饭)?(?:的)?(吃什么|吃了什么|吃什么了|吃了多少|吃什么菜|订了什么|订好了吗|订了吗|我订饭了吗|订单|多少钱|花了多少钱|配送进度|送到了吗|几点截止|什么时候截止|还能订吗|取餐码|安排)$/)
  if(!query)return
  const [,when='今天',meal,ask]=query
  const day=offset(s.today,{'昨天':-1,'今天':0,'明天':1,'后天':2}[when])
  const deadline=/截止|还能订/.test(ask)
  const actual=/吃了/.test(ask)
  const plan=/吃什么|安排/.test(ask)
  const single=Object.keys(labels).find(k=>labels[k]===meal)||
    (meal?.startsWith('这顿')||(!meal&&deadline)?current:null)
  const orders=deadline||actual?[]:await read(`/dining/orders/${s.id}?menu_date=${day}`)
  const plans=plan?await read(`/personal/plans/${s.id}?plan_date=${day}`):[]
  const records=actual?await read(`/personal/records/${s.id}?record_date=${day}`):[]
  const menus=deadline?(await read(`/dining/menus/${s.id}?menu_date=${day}`)).meals:[]
  const lines=(single?[single]:Object.keys(labels)).map(key=>{
    const prefix=labels[key]+' · '
    if(deadline){
      const m=menus.find(x=>x.meal_type===key)
      if(!m?.deadline)return prefix+'暂无可查的截止时间'
      const end=Date.parse(m.deadline)
      const time=m.deadline.replace('T',' ').slice(0,16)
      return prefix+(!Number.isFinite(end)?'截止时间待核实':end<=Date.now()?`已截止（${time}）`:!m.open?'暂未开放':!m.items?.length?'暂无可选菜品':`${time} 截止`)
    }
    if(actual){
      const r=records.find(x=>x.meal_type===key)
      return prefix+(r?r.items.map(i=>`${i.name} ${i.servings}份`).join('、')+(r.note?`（${r.note}）`:''):'未记录')
    }
    const o=orders.find(x=>x.meal_type===key&&x.status!=='cancelled'&&x.fulfillment?.status!=='cancelled')
    const p=plans.find(x=>x.meal_type===key)
    if(!o)return prefix+(p?`计划做${names(p)}，未订餐`:'未查到有效订单')
    const info=o.supplier_info
    return prefix+[
      o.hold?'供餐已暂停，请联系工作人员':states[o.fulfillment?.status]||'已订餐',
      o.family_name&&`家人${o.family_name}代订`,o.care_meal,names(o),
      info?.total!=null?`${info.total}元`:'金额待核实',o.serve_at?.slice(11,16),o.fulfillment?.institution,
      o.fulfillment?.mode==='delivery'?'送餐到家':o.fulfillment?.address,
      ask==='取餐码'&&(info?.pickup_code?`取餐码 ${info.pickup_code}`:'暂无取餐码')
    ].filter(Boolean).join('，')
  })
  return {title:when+(actual?'饮食记录':deadline?'订餐时间':plan?'用餐安排':'订单'),text:lines.join('\n'),day,when,meal,ask,
    page:actual?'records':deadline||plan?'calendar':'orders',button:actual?'查看饮食记录':deadline||plan?'查看三餐':'查看订单'}
}

export async function answerTasks(raw,s,read,current,prior,deck,active){
  const words=normalize(raw)
  if(/^(还是)?刚才那(个|份)(好|吧)?$/.test(words)){
    if(!deck)return {title:'先看看餐盘',text:'请回到正在选的那一餐。订单没有变化。',page:'home',button:'回首页'}
    const message=deck.recall()
    const result=plateAnswer('这份多少钱',deck,current)
    return {...result,text:message+'\n'+result.text}
  }
  if(/^(我不弄了|算了|先不选了|我点错了|我好像点错了)$/.test(words)){
    return {title:'没有取消订单',text:'可以返回继续选餐。要查看或取消已订餐食，请先核对订单。',button:'查看订单',page:'orders',day:s.day||s.today,exit:true,canUndo:deck?.describe().canUndo}
  }
  if(/^(今天|今日|全天)(的)?(营养|营养汇总|营养怎么样|摄入情况)$/.test(words)){
    const info=await read(`/personal/intake/${s.id}?day=${s.today}`)
    const n=info.totals
    return {title:'今天的实际饮食 · 按记录估算',text:(info.count&&n?
      `可计算${info.count}项，能量${n.energy_kcal}千卡，蛋白质${n.protein_g}克，脂肪${n.fat_g}克，碳水${n.carb_g}克，钠${n.sodium_mg}毫克。`:
      '暂时没有可计算的饮食记录。')+(info.missing?.length?'缺少营养资料，未计入：'+info.missing.join('、'):''),
      page:'records',day:s.today,button:'查看记录'}
  }
  if(/^(我的)?(过敏信息|过敏和禁忌|饮食限制|营养目标)$/.test(words)){
    const p=(await read('/dining/people')).find(p=>p.id===s.id)
    const target=p?.targets
    const summary=words.includes('目标')?(target?`每日能量 ${target.energy_kcal??'待核对'} 千卡，蛋白质 ${target.protein_g??'待核对'} 克，钠 ${target.sodium_mg??'待核对'} 毫克`:'暂无目标'):
      [...(s.constraints?.allergens||[]),...(s.constraints?.must||[]),...(s.constraints?.should||[])].map(x=>x.name).join('、')
    return {title:'健康档案',text:summary||'当前页没有查到限制信息，请打开档案核实。',page:'health',button:'查看健康档案'}
  }
  if(deck&&/^(记住这一份|记住这份|我刚才选到哪里了|我刚才是不是点错了|刚才多少钱|还是刚才那个吧|为什么给我推荐这个)$/.test(words)){
    if(words.includes('记住'))deck.keep()
    return plateAnswer(words.includes('刚才那个')?'撤销换菜':words.includes('推荐')?'为什么推荐这份':'这份多少钱',deck,current)
  }
  if(deck&&(/^.{1,30}都要其他换一下$/.test(words)||/^[\u4e00-\u9fa5]{1,14}(留着|别动|不换|保留)(其他|其它|剩下的)(的)?(帮我)?(换换|换一下|换一换|重新搭配|帮我配)$/.test(words))){
    const change=deck.changeOthers(words)
    return {...plateAnswer('这份多少钱',deck,current),text:change+'。'+deck.describe().names}
  }
  if(/^(我)?(这星期|这个星期|最近一周|这周)吃[饭得的]?怎么样$/.test(words))raw='最近七天吃得怎么样'
  if(/^(?:我)?(?:这周|最近七天|最近7天|最近一周|这星期)(?:吃得怎么样|吃的怎么样|吃了什么|饮食回顾)$/.test(normalize(raw))){
    const days=Array.from({length:7},(_,i)=>offset(s.today,i-6))
    const records=await Promise.all(days.map(day=>read(`/personal/records/${s.id}?record_date=${day}`)))
    let count=0,empty=0
    const lines=records.map((rows,i)=>{
      const meals=Object.keys(labels).filter(key=>rows.some(r=>r.meal_type===key))
      count+=meals.length
      empty+=meals.filter(key=>{
        const items=rows.find(r=>r.meal_type===key).items
        return items?.length&&items.every(item=>item.servings===0)
      }).length
      return days[i].slice(5)+' · '+(meals.map(k=>labels[k]).join('、')||'未记录')
    })
    const eaten=records.flat().flatMap(r=>r.items||[]).filter(i=>i.servings>0)
    const dishes=new Map()
    for(const i of eaten)dishes.set(i.name,(dishes.get(i.name)||0)+1)
    const top=[...dishes].sort((a,b)=>b[1]-a[1]).slice(0,3).map(([name,n])=>`${name}${n}次`)
    const detail=top.length?`吃过${dishes.size}种有记录的食物，其中${top.join('、')}。`:'还没有记下吃过的食物。'
    const complete=days.filter((day,i)=>Object.keys(labels).every(key=>records[i].some(r=>r.meal_type===key&&r.items?.length)))
    const intakes=await Promise.all(complete.map(day=>read(`/personal/intake/${s.id}?day=${day}`).catch(()=>null)))
    const usable=intakes.filter(x=>x?.totals&&!x.missing?.length&&['energy_kcal','protein_g','sodium_mg'].every(k=>Number.isFinite(x.totals[k])))
    const mean=k=>Math.round(usable.reduce((n,x)=>n+x.totals[k],0)/usable.length)
    const nutrition=usable.length?`仅按三餐有记录且有营养资料的${usable.length}天估算，平均每天记录了${mean('energy_kcal')}千卡、蛋白质${mean('protein_g')}克、钠${mean('sodium_mg')}毫克。其余${7-usable.length}天资料不足，未计入。`:'三餐记录或营养资料还不全，暂不算日均摄入量。'
    return {title:'最近七天 · 含今天',text:`三餐共记录${count}顿，其中${empty}顿明确记录为没吃。${21-count}顿尚无记录，包含今天未到的餐次。\n${detail}没有记录的餐次不算作没吃。\n${nutrition}\n`+lines.join('\n'),
      day:s.today,page:'records',button:'查看饮食记录'}
  }
  const more=normalize(raw).match(/^(?:那|那么)?(昨天|今天|明天|后天)?(早餐|午餐|晚餐)?呢$/)
  if(more&&prior?.ask&&(more[1]||more[2])){
    return lookup(`${more[1]||prior.when}${more[2]||prior.meal||''}${prior.ask}`,s,read,current)
  }
  const parts=raw.split(/(?:[，,。；;？?！!]|还有|顺便|再帮我查)+/).map(p=>p.trim()).filter(Boolean)
  if(parts.length>1&&parts.length<=4){
    const results=await Promise.all(parts.map(p=>lookup(p,s,read,current)))
    if(!active())return
    if(results.every(Boolean))return {title:'查询结果',text:results.map(r=>`${r.title}\n${r.text}`).join('\n\n')}
    // Only change the draft after every additional request has been resolved.
    if(results.slice(1).every(Boolean)){
      const draft=plateAnswer(parts[0],deck,current)
      if(draft)return {...draft,text:[draft.text,...results.slice(1).map(r=>`${r.title}\n${r.text}`)].join('\n\n')}
    }
  }
  const found=await lookup(raw,s,read,current)
  if(active())return found||plateAnswer(raw,deck,current)
}

export function plateAnswer(raw,deck,slot){
  const text=normalize(raw).replace(/^帮我找个便宜/,'换个便宜').replace(/^随便整点别太贵$/,'便宜点')
    .replace(/^换回刚才那份$/,'换回来').replace(/^为什么推荐这个$/,'为什么推荐这份')
    .replace(/^(好|行|可以)?就(吃)?这(个|份|一份)了?$/,'这份多少钱')
  const wanted=text.match(/^(?:我想吃|给我换成|换成|算了还是|就那个红红的)(.{1,10}?)吧?$/)
  if(wanted&&deck?.prefer&&!/吗|怎么|什么|能不能|过敏|不舒服|禁忌/.test(text)){
    const message=deck.prefer(wanted[1].replace('西红柿','番茄'))
    const result=plateAnswer('这份多少钱',deck,slot)
    return {...result,text:message+'\n'+result.text}
  }
  const change=text.match(/^(?:我)?(?:今天)?(早餐|午餐|晚餐)?(?:我)?(?:不想吃|不吃|换掉)([\u4e00-\u9fa5]{1,6}?)(?:给我)?(?:换个|换一个|换一份)?(便宜点的?|便宜一点的?)?$/)
  const budget=text.match(/^(?:今天|这顿饭?|每顿|这份饭?)?(?:预算|别超过|不要超过|不超过)(\d{1,4})(?:元|块钱?)$/)
  const cheaper=/^(?:给我)?(?:换个|换一份|再)?便宜一?点的?$/.test(text)
  const undo=/^(换回来|换回去|撤销换菜|刚才换错了)$/.test(text)
  if(!change&&!budget&&!cheaper&&!undo&&!/^(这份饭?多少钱|这份有什么|整餐营养|这份营养怎么样|为什么推荐这份)$/.test(text))return
  if(/过敏|禁忌|医生|不适|难受|药|噎|疼|呼吸|胸痛|怎么办|可以吗/.test(text))return
  if(!deck||change?.[1]&&change[1]!==labels[slot])return {title:'先看看餐盘',text:'请在首页选中要调整的那一餐。已订的餐食请先查看能否修改。',page:'home',button:'回首页'}
  let result=''
  if(undo)result=deck.revert()
  else if(change||cheaper||budget)result=deck.adjust(change?.[2],cheaper||!!change?.[3],budget?Number(budget[1]):null)
  const d=deck.describe()
  return {title:labels[slot]+'餐盘 · 未提交',draft:true,photo:d.photo,canUndo:d.canUndo, text:[
    result,d.names,d.price,text.includes('营养')&&d.nutrition,
    text.includes('推荐')&&(d.reason||'这份餐暂无具体推荐理由')
  ].filter(Boolean).join('\n'),button:'返回餐盘核对'}
}
