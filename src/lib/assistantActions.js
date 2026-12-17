import {lookup,normalize,plateAnswer,answerTasks} from './mealQuestions'

const meals={早餐:'breakfast',午餐:'lunch',晚餐:'dinner'}
const destination=(page,title,text)=>({page,title,text,button:'查看'+title})

export function splitTasks(raw){
  const match=raw.match(/^(.+?)(?:[，,。；;]\s*)?(?:顺便|另外|再)?((?:今天|明天|后天|每天)?(?:下午|上午|晚上|早上)?(?:[\d一二三四五六七八九十两]+点半?)?提醒我.+)$/)
  if(!match||!(/安排|订餐/.test(match[1])||new Set(normalize(match[1]).match(/早餐|午餐|晚餐/g)).size>=2))return
  const plan=match[1],day=plan.match(/明天|后天|今天/)?.[0]||''
  const reminder=(/明天|后天|今天|每天/.test(match[2])?'':day)+match[2]
  const guests=/两个人|两人|女儿回来|闺女回来/.test(plan)
  return {title:'分开核对，逐项确认',plan,reminder,guests,
    text:`三餐 · ${plan}\n提醒 · ${reminder}`+(guests?'\n家庭厨房 · 两人份晚餐':'')+'\n还没有下单或添加提醒。'}
}

export function reminderDraft(raw,now=new Date()){
  const daily=raw.includes('每天')
  const minutes=raw.match(/(\d+)分钟后?/)
  const clock=raw.match(/(上午|早上|中午|下午|晚上)?(\d{1,2}|十[一二]?|[一二两三四五六七八九])(?:点|[:：])(?:(半)|(\d{1,2})分?)?/)
  let date
  if(minutes)date=new Date(+now+Number(minutes[1])*60000)
  else if(clock){
    const [,period,h,half,m]=clock
    let hour=Number(h)||['零','一','二','三','四','五','六','七','八','九','十','十一','十二'].indexOf(h.replace('两','二'))
    if(period&&hour<12&&/下午|晚上|中午/.test(period))hour+=12
    if(hour>=0&&hour<=23&&Number(m||0)<60&&(period||hour>=13||clock[0].includes(':'))){
      date=new Date(now)
      date.setDate(date.getDate()+(raw.includes('后天')?2:raw.includes('明天')?1:0))
      date.setHours(hour,half?30:Number(m||0),0,0)
      if(daily&&date<=now)date.setDate(date.getDate()+1)
    }
  }
  const text=raw.replace(/^(帮我)?(设置|添加)?(计时|买菜清单|备忘)[：:]?/,'').replace('提醒我','')
    .replace(minutes?.[0]||clock?.[0]||'','').replace(/^(每天|今天|明天|后天)/,'').trim()
  return {date,daily,text:text||(minutes?'计时结束':'')}
}

export async function assist(raw,s,read,mealsView,current){
  const t=normalize(raw)
  if(/^(帮我看看|看看|我)?(有没有消息|有新消息吗|有消息吗|有哪些消息|有未读消息吗)$/.test(t)){
    const rows=(await read('/family/messages')).filter(r=>r.can_decide)
    return destination('messages','消息与授权',rows.length?`有${rows.length}条家属申请等待您确认。\n`+rows.map(r=>[r.family_name,r.relationship].filter(Boolean).join(' · ')).join('\n'):'没有待您确认的家属授权申请。')
  }
  if(/^(我的?)?(健康)?档案(审核了吗|通过了吗|审核进度|审核通过了吗)$/.test(t)){
    const rows=await read('/dining/health/'+s.id)
    const status={approved:'已确认',pending:'待核实',rejected:'未通过'}
    return destination('health','档案审核',rows.map(r=>[status[r.status]||'待核对',r.note,r.review_note].filter(Boolean).join('，')).join('\n')||'暂时没有补充审核记录。')
  }
  if(/^今天(还有|有)什么(事|事情|安排|提醒|待办)(吗)?$/.test(t)){
    const notes=await read('/api/account/companion/notes/'+s.id)
    const end=new Date(s.today+'T23:59:59.999')
    const rows=notes.tasks.filter(r=>!r.done&&(!r.due||Date.parse(r.due)<=+end))
    return {title:'今天和之前的待办',text:rows.map(r=>(r.due?new Date(r.due).toLocaleString():'未定时间')+' · '+r.text).join('\n')||'暂无待办提醒。',tasks:true}
  }
  if(/^(今天吃得怎么样|帮我看看营养报告|今天的营养报告)$/.test(t))return answerTasks('今天营养',s,read,current)
  if(t==='营养师给我设置了什么要求')return answerTasks('营养目标',s,read,current)
  if(/^(帮我看看我的健康档案|我的身体情况怎么样|帮我看看哪些东西需要注意)$/.test(t))return answerTasks('饮食限制',s,read,current)
  if(/^(我)?(今天|明天|后天)?(早餐|午餐|晚餐)?(不吃了|出去吃|不订了)$|^(帮我)?(退掉|取消|改一下|修改)(今天|明天|后天)?(的)?(早餐|午餐|晚餐|订单|订餐|这顿饭)$/.test(t)){
    const when=t.match(/明天|后天/)?.[0]||'今天'
    const found=await lookup(when+(t.match(/早餐|午餐|晚餐/)?.[0]||'')+'订单',s,read,current)
    return {...found,text:found.text+'\n原订单没有变化。请核对餐次，在订单中查看能否修改或取消。'}
  }
  if(/^(刚才记错了|我想修改饮食记录)$/.test(t))return destination('records','饮食记录','请选中要修改的那一餐。')
  if(/授权|不想让.*帮我订|以后让.*帮我安排/.test(t))return destination('family','家属授权','请核对家人和协助范围，当前授权没有改变。')
  if(/申请护理|特殊护理|护理安排/.test(t))return destination('care','护理安排','请核对护理需求和机构安排。')
  if(/^(我想|我要)?自己(挑|选菜)$/.test(t))return destination(s.bound||s.serviceHome?'menu':'recipes','可选菜品','您可以自己挑选搭配。')
  if(/^(我)?不想吃这个$/.test(t))return {title:'您想换掉哪一道？',text:mealsView?.deckRef?.describe().names||'请说出餐次和菜名。'}
  const order=t.match(/^(?:请|麻烦)?(?:帮我|给我|我想|我要)?(?:订|定|选|安排)(?:个|一份|一下|今天的?)?(早餐|午餐|晚餐)$/)||t.match(/^(早餐|午餐|晚餐)给我弄点饭$/)
  if(!order)return
  const key=meals[order[1]]
  if(!s.bound&&!s.serviceHome)return destination('service','助餐服务','当前为居家做饭，请先选择供餐机构和就餐方式。')
  if(!s.senior||s.page!=='home'||!mealsView||s.day!==s.today)return {...destination('menu','今日菜单','请核对可选菜品和截止时间。'),day:s.today,meal:key}
  if(current!==key)await mealsView.choose(key)
  if(mealsView.slot===key&&mealsView.deckRef)return plateAnswer('这份多少钱',mealsView.deckRef,key)
  const result=await lookup('今天'+order[1]+'订单',s,read,key)
  if(!result.text.includes('未查到有效订单'))return result
  const limit=await lookup('今天'+order[1]+'几点截止',s,read,key)
  return {...limit,text:limit.text+'\n当前没有可直接确认的餐盘，请核对菜单或联系工作人员。'}
}
