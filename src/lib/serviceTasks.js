import {normalize} from './mealQuestions'
import {offset} from './daily'
import {reminderDraft} from './assistantActions'

export const routes={
  home:'首页',all:'全部功能',menu:'院内选餐',recipes:'分类菜谱',service:'助餐服务',
  calendar:'三餐日历',plans:'膳食计划',orders:'订餐订单',records:'实际饮食记录',
  health:'健康档案',knowledge:'健康知识',lessons:'饮食小课堂','nutrition-services':'营养师服务',
  family:'家人协助',messages:'消息与授权',care:'关怀留言',institutions:'机构查询与绑定',
  wishes:'我的心愿',favorites:'我的收藏',likes:'我的点赞',me:'个人设置'
}
const names={早餐:'breakfast',午餐:'lunch',晚餐:'dinner'}
const card=(page,text)=>({title:routes[page],page,text,button:'查看'+routes[page]})
const actions=/^(?:请|帮我)?(?:告诉|给|联系|问问)(?:我)?(?:女儿|儿子|闺女|营养师)(?:说一声|留言|发消息|说|发个消息|留句话)?[，,：: ]+(.{1,300})$/
export const hasMessage=raw=>actions.test(raw)
export async function serviceTask(raw,s,forms,prior){
  const t=normalize(raw),id=s.id
  const read=forms.read
  const base={id,owner:s.owner,expires:Date.now()+180000}
  const person=s.people.find(p=>p.id===id)?.name
  const prepare=(action,text,change)=>({title:'请核对'+action,text:`${person}，${text}。请说“确认${action}”或“先不办”。`,task:{...base,action,change}})
  const personal=(action,text,change)=>({title:'请核对'+action,text:`${person}，${text}。请本人点击确认。`,task:{...base,action,personal:true,change}})
  const invite=t.match(/^(同意|拒绝)(.{1,12}?)的关联申请(?:仅限日常关注)?$/)
  if(invite){
    const items=(await read('/family/messages')).filter(r=>r.can_decide&&r.profile_id===id&&r.family_name===invite[2])
    if(items.length!==1||s.family)return card('messages','没有唯一匹配的待处理申请，请本人核对。')
    const row=items[0],approve=invite[1]==='同意'
    return personal('处理申请',`${invite[1]}${row.family_name}（${row.relationship}）的关联申请${approve?'，允许查看饮食情况，不能代订或修改':''}`,
      {type:'invite',row,body:{approve,level:'view'}})
  }
  const nutrition=t.match(/^(授权|解除授权)(.{1,20}?)营养师$/)
  if(nutrition||/^(我的营养师|哪位营养师负责我|我的营养师是谁)$/.test(t)){
    const url='/nutrition/services/'+id
    const {items,bound}=await read(url)
    const team=items.filter(p=>bound||p.status==='active')
    if(!nutrition)return card('nutrition-services',team.map(p=>p.name).join('、')||'暂未查到负责的营养师。')
    if(s.family||bound)return card('nutrition-services',bound?'由所属机构确认负责的营养师。':'请本人登录核对授权。')
    const agree=nutrition[1]==='授权'
    const rows=(agree?await read('/nutrition/directory'):team).filter(r=>r.name===nutrition[2])
    if(rows.length!==1||agree&&team.some(p=>p.id===rows[0].id))return card('nutrition-services','请核对营养师姓名和现有授权。')
    return personal('变更服务',`${nutrition[1]}${rows[0].name}营养师，${agree?'对方将能查看档案、核实健康信息、维护目标和限制并评估餐食':'对方将不能继续通过此授权查看档案'}`,
      {type:'nutrition',url,expert:rows[0].id,body:{agree}})
  }
  const bind=t.match(/^(?:申请|帮我申请)绑定(.{2,40}?)联系方式(?:是)?(\d{7,15})$/)
  if(bind||/^(撤销绑定申请|绑定申请进度|我的绑定申请)$/.test(t)){
    const url='/institutions/binding-requests/'+id
    const rows=await read(url)
    const waiting=rows.find(r=>r.status==='pending')
    if(t==='撤销绑定申请')return waiting?personal('撤销申请',`撤销${waiting.institution_name}待审核的绑定申请`,{type:'binding',url,remove:waiting.id}):card('institutions','没有待审核的申请。')
    if(!bind||waiting)return card('institutions',rows.map(r=>[r.institution_name,({pending:'待审核',cancelled:'已撤销',approved:'已通过',rejected:'未通过'})[r.status],r.review_note].filter(Boolean).join('，')).join('\n')||'没有绑定申请。')
    const matches=(await read('/institutions/directory?kind=nursing_home&q='+encodeURIComponent(bind[1]))).items.filter(r=>r.binding_open&&r.name===bind[1])
    if(matches.length!==1)return card('institutions','没有查到唯一开放申请的养老院。')
    return personal('申请绑定',`向${bind[1]}提交入住姓名和联系方式${bind[2]}，通过审核后将变更所属机构`,
      {type:'binding',url,body:{institution_id:matches[0].id,resident_name:person,contact:bind[2]}})
  }
  const access=t.match(/^(?:把|将)?(.{1,12}?)的权限(?:改为|设为|改成)(日常关注|辅助管理|代为选餐)$/)
  const revoke=t.match(/^(?:解除|撤销)(.{1,12}?)的授权$/)
  if(access||revoke){
    if(s.family)return card('family','须由长辈本人登录核对授权。')
    const who=(access||revoke)[1].replace(/^我/,'').replace('闺女','女儿')
    const rows=(await read('/family/connections')).filter(p=>p.profile_id===id&&[p.family_name,p.relationship].includes(who))
    if(rows.length!==1)return card('family','请在关联家人中核对姓名和关系。没有更改授权。')
    const row=rows[0],levels={日常关注:'view',辅助管理:'manage',代为选餐:'order'}
    const level=levels[access?.[2]]
    const detail={view:'仅查看已授权信息',manage:'可补充健康信息、管理计划和记录',order:'可辅助管理，还可订餐、改餐和退餐'}
    if(level===row.level)return card('family',row.family_name+'已是'+access[2])
    const action=revoke?'解除授权':'修改权限'
    return {title:'请本人核对'+action,text:`${person}，${row.relationship} ${row.family_name}，目前${detail[row.level]}。\n${revoke?'解除后将不能再协助您。':`改为${access[2]}，${detail[level]}。`}请本人点击确认。`,
      task:{...base,action,personal:true,change:{type:'access',row,level}}}
  }
  if(/^(?:我)?(?:今天|明天)(?:要)?(?:出门|不在家|出去吃饭)$/.test(t)){
    const day=offset(s.today,t.includes('明天')?1:0)
    const [orders,plans,notes]=await Promise.all([read(`/dining/orders/${id}?menu_date=${day}`),read(`/personal/plans/${id}?plan_date=${day}`),read(`/api/account/companion/notes/${id}`)])
    const meal=row=>Object.keys(names).find(k=>names[k]===row.meal_type)
    const current=orders.filter(o=>o.status!=='cancelled'&&o.fulfillment?.status!=='cancelled')
    const reminders=notes.tasks.filter(r=>!r.done&&r.due&&(r.daily||new Date(r.due).toDateString()===new Date(day+'T12:00:00').toDateString()))
    return {...card('calendar',`${day}，已订${current.map(meal).join('、')||'零餐'}，计划${plans.map(meal).join('、')||'零餐'}。提醒有${reminders.map(r=>r.text).join('、')||'零项'}。没有更改任何安排。`),day}
  }
  const record=t.match(/^(?:帮我)?(删除|修改|补记|补充|记录)(今天|昨天)?(早餐|午餐|晚餐)(?:的)?(?:饮食)?(?:记录)?(.*)$/)
  if(record&&(/记录|补记|补充/.test(t)||record[1]==='修改'&&record[4]&&!/订单|订餐/.test(record[4]))){
    const day=offset(s.today,record[2]==='昨天'?-1:0),meal=names[record[3]]
    const url='/personal/records/'+id
    const row=(await read(`${url}?record_date=${day}`)).find(r=>r.meal_type===meal)
    const remove=record[1]==='删除',edit=record[1]==='修改'
    if((remove||edit)&&!row)return card('records','没有查到这餐的饮食记录。')
    const items=[...row?.items||[]]
    const amount=record[4].match(/^(?:吃了)?(.{1,25}?)(?:改为|改成|吃了)?(一半|半|\d+(?:\.\d+)?|一|两|二|三|四|五)(?:份|碗|个|杯)?$/)
    const front=record[4].match(/^(?:吃了)?(半|一|两|二|三|四|五|\d+)(?:份|碗|个|杯)(.{1,25})$/)
    if(remove&&record[4]||!remove&&!amount&&!front)return card('records','请核对餐次和份量，例如“补记午餐一个苹果”或“修改午餐米饭半份”。')
    if(!remove){
      const name=front?.[2]||amount[1],count=front?.[1]||amount[2]
      const servings=({一半:.5,半:.5,一:1,两:2,二:2,三:3,四:4,五:5})[count]??Number(count)
      const hits=items.filter(i=>i.name===name)
      if(edit&&hits.length!==1)return card('records','没有找到唯一匹配的食物，请核对原记录。')
      if(edit)items[items.indexOf(hits[0])]={...hits[0],servings}
      else items.push({name,servings})
    }
    const body={record_date:day,meal_type:meal,items,expected_revision:row?.revision||'',create_only:!row,
      feeling:row?.feeling||'normal',note:row?.note||'按口述估算，每个或每碗暂记一份'}
    return prepare(remove?'删除记录':'记录',`${day}${record[3]}，${remove?'将删除':'核对整餐估算'}${items.map(i=>i.name+i.servings+'份').join('、')}`,{type:'record',url,body,remove,oldId:row?.id})
  }
  if(/^(查看|看看|我的)?(关联家属|家属权限|家人权限|家属授权情况)$/.test(t)){
    const rows=(await read('/family/connections')).filter(p=>p.profile_id===id)
    return card('family',rows.map(p=>`${p.family_name}，${p.relationship}，${p.status}，${({order:'代为选餐',manage:'辅助管理',view:'日常关注'})[p.level]}`).join('\n')||'当前没有关联家属。')
  }
  if(/^(我想|我要|查找|看看)?(送餐到家|社区就餐|社区吃饭)$/.test(t)&&!s.bound){
    const mode=t.includes('送餐')?'delivery':'community'
    const list=(await read('/dining/institutions')).filter(i=>i.active&&i[mode])
    return {...card('service',list.map(i=>[i.name,i.address,i.hours,i.delivery_area].filter(Boolean).join('，')).join('\n')||'暂时没有查到可用机构。'),mode}
  }
  if(/^(我想|请帮我)?(申请护理协助|申请特殊配餐|申请软食|申请用餐协助|今天送错菜了|饭一直没有送来|申请补餐)$/.test(t)){
    if(!s.bound)return card('institutions','请先核对所在机构。')
    const context=await read('/dining/context/'+id)
    if(!context.institution_id||!context.bound)return card('institutions','请重新核对所属机构。')
    return prepare('发送',`将向${context.institution_name}工作人员留言“${raw}”，需工作人员另行核实，未改变原安排`,
      {type:'message',url:`/api/account/letters/${id}/wishes`,body:{text:raw,expected_institution:context.institution_id},institution:context.institution_id})
  }
  if(/^(我的心愿|我的护理留言|护理申请)(处理了吗|进度|回复了吗)$/.test(t)&&s.bound){
    const rows=await read(`/api/account/letters/${id}/wishes`)
    return card('wishes',rows.map(r=>`${r.sent}，${r.text}，${r.reply||'暂未回复'}`).join('\n')||'暂无留言。')
  }
  const message=raw.match(actions)
  const incoming=t.match(/^(?:帮我看看|看看|我)?(女儿|儿子|闺女|营养师)(?:给我发了什么|有什么消息|的留言|的消息|回复我了吗|的回复)$/)
  if(message||incoming){
    const target=raw.match(/女儿|儿子|闺女|营养师/)[0].replace('闺女','女儿')
    const expert=target==='营养师'
    let url,recipient,rows
    if(expert){
      url='/api/account/companion/requests/'+id
      const result=await read(url)
      if(!incoming&&result.team.length!==1)return card('nutrition-services','请先核对服务中的营养师。尚未发送。')
      recipient=result.team[0]
      rows=result.rows
    }else{
      if(s.family)return card('care','请在家属留言中核对收件人。')
      const people=(await read('/family/connections')).filter(p=>p.profile_id===id&&p.relationship?.includes(target))
      if(people.length!==1)return card('family','没有找到唯一匹配的家人，请先核对关联对象。')
      recipient={id:people[0].family_id,name:people[0].family_name}
      url=`/api/account/letters/${id}/care?family=${recipient.id}`
      rows=await read(url)
    }
    if(incoming)return card(expert?'nutrition-services':'care',rows.slice(0,6).map(r=>expert?
      `${r.text}，${r.reply||r.status}`:`${r.author}，${r.text}`).join('\n')||'暂时没有留言。')
    const text=message[1].trim()
    return prepare('发送',`发给${target}${recipient.name}的内容为“${text}”`,{type:'message',url,expert,body:expert?{recipient:recipient.id,text}:{text}})
  }
  if(/^(我)?(今天|昨天|这个月|本月)(吃饭|订餐)?(一共|总共)?花了多少(钱)?$/.test(t)){
    const day=t.includes('昨天')?offset(s.today,-1):s.today
    const count=t.includes('月')?Number(day.slice(-2)):1
    const result=[]
    for(let n=0;n<count;n+=5)result.push(...(await Promise.all(Array.from({length:Math.min(5,count-n)},(_,i)=>
      read(`/dining/orders/${id}?menu_date=${offset(day,-n-i)}`)))).flat())
    const orders=result.filter(o=>o.status!=='cancelled'&&o.fulfillment?.status!=='cancelled')
    const known=orders.filter(o=>Number.isFinite(o.supplier_info?.total))
    return {...card('orders',`${offset(day,1-count)} 至 ${day}，有效订单${orders.length}餐，有金额的订单共${known.reduce((n,o)=>n+Math.round(o.supplier_info.total*100),0)/100}元。另有${orders.length-known.length}餐金额待核对。`),day}
  }
  const article=t.match(/^(?:请|帮我)?(?:读|念|朗读|找)(?:一下|一篇|一篇关于|一篇讲)?(.{0,25}?)(?:的)?(?:文章|健康知识)$/)
  if(article||prior?.article&&/^(换一篇|下一篇|再读一次)$/.test(t)){
    const term=article?article[1].replace(/^关于|^讲/,''):prior.article.term
    const list=(await read('/library/articles')).filter(a=>!term||a.title.includes(term)||a.body?.some(v=>v.includes(term)))
    if(!list.length)return card('knowledge','没有找到匹配的文章，请换个关键词。')
    const index=article?0:(prior.article.index+Number(t!=='再读一次'))%list.length
    const a=list[index]
    return {title:a.title,text:a.body.join('\n'),article:{index,term,id:a.id,title:a.title}}
  }
  if(prior?.article&&/^(帮我)?(取消)?(收藏|点赞)(这篇文章|起来)?$/.test(t)){
    const kind=t.includes('收藏')?'favorite':'like'
    const action=t.replace(/^帮我|这篇文章$|起来$/g,'')
    return prepare(action,`${action}《${prior.article.title}》`,{type:'mark',kind,key:prior.article.id,enabled:!t.includes('取消')})
  }
  if(/^(查看|看看)?我的(收藏|点赞)$/.test(t)){
    const fav=t.includes('收藏')
    const rows=await read('/library/marks?kind='+(fav?'favorite':'like'))
    return card(fav?'favorites':'likes',rows.map(r=>r.title).join('、')||'暂无内容。')
  }
  const plan=t.match(/^(?:帮我)?(保存|删除|取消|安排)(今天|明天|后天)?的?(早餐|午餐|晚餐)(?:居家|做饭|膳食)?计划$/)
  if(plan&&!s.bound){
    const day=offset(s.today,plan[2]==='明天'?1:plan[2]==='后天'?2:0)
    const meal=names[plan[3]],url='/personal/plans/'+id
    const old=(await read(url+'?plan_date='+day)).find(p=>p.meal_type===meal)
    const remove=/删除|取消/.test(plan[1])
    if(remove&&!old)return card('plans','没有查到这餐的计划。')
    const rows=remove?old.items:(await read(`/personal/recommendations/${id}?plan_date=${day}&meal_type=${meal}`)).items
    const dishes=remove?rows:[['staple','porridge'],['bean','meat','egg'],['vegetable'],['soup']].map(group=>rows.find(d=>d.eligible!==false&&group.includes(d.category))).filter(Boolean)
    if(!dishes.length)return card('plans','暂时没有适合的菜谱。')
    return prepare(remove?'删除计划':'保存计划',`${day}${plan[3]}，${remove?'删除':old?'替换已有':'新增'}居家计划，${dishes.map(d=>d.name).join('、')}，不会订餐`,{
      type:'plan',remove,oldId:old?.id,url,body:{plan_date:day,meal_type:meal,expected_revision:old?.revision||'',dish_ids:dishes.map(d=>d.id)}})
  }
  const change=t.match(/^(取消|删除|完成|推迟)(.{1,24}?)的?提醒(?:到(.+))?$/)
  if(change){
    const url='/api/account/companion/notes/'+id
    const n=await read(url)
    const found=n.tasks.filter(v=>!v.done&&v.text.includes(change[2]))
    if(found.length!==1)return {title:'请核对提醒',text:'没有找到唯一符合的提醒，请在清单核对。',tasks:true}
    const item=found[0],done=change[1]==='完成'
    if(change[3]){
      const draft=reminderDraft(raw.split('到').pop())
      if(!draft.date||draft.date<=new Date())return {title:'请补充时间',text:'请说完整时间，例如明天下午三点。',tasks:true}
      const tasks=n.tasks.map(v=>v===item?{...v,due:draft.date.toISOString()}:v)
      return prepare('修改提醒',`${item.text}改到${draft.date.toLocaleString()}`,{type:'notes',url,body:{...n,tasks}})
    }
    if(change[1]==='推迟')return {title:'请核对时间',text:'需要改到什么时候？',tasks:true}
    const next=new Date(item.due)
    if(done&&item.daily&&item.due)do{next.setDate(next.getDate()+1)}while(next<=new Date())
    const tasks=done?n.tasks.map(v=>v===item?(v.daily?{...v,due:next.toISOString()}:{...v,done:true}):v):n.tasks.filter(v=>v!==item)
    return prepare(done?'完成提醒':'删除提醒',`${change[1]}${item.daily?'每天重复的':''}提醒“${item.text}”`,{type:'notes',url,body:{...n,tasks}})
  }
}

export async function applyService(task,forms,verify){
  const c=task.change
  let issue=''
  if(!verify){
    try{
      if(c.type==='invite')await forms.write('/family/invitations/'+c.row.id,c.body)
      if(c.type==='nutrition')await forms.write(c.url+'/'+c.expert,c.body)
      if(c.type==='binding'){
        if(c.remove)await forms.write(c.url+'/'+c.remove,undefined,'DELETE')
        else c.receipt=(await forms.write(c.url,c.body,'POST')).id
      }
      if(c.type==='access'){
        const current=(await forms.read('/family/connections')).find(r=>r.profile_id===task.id&&r.family_id===c.row.family_id)
        if(!current||current.level!==c.row.level||current.family_name!==c.row.family_name||current.relationship!==c.row.relationship)
          return {title:'授权已变化',text:'请重新核对家人和协助范围。'}
        if(c.level)await forms.write(`/family/scope/${c.row.family_id}/${task.id}`,{level:c.level})
        else await forms.write(`/family/connections/${c.row.family_id}/${task.id}`,undefined,'DELETE')
      }
      if(c.type==='health'){
        const old=await forms.read(c.url)
        if(old.some(r=>r.note===c.body.note&&r.status==='pending'))return card('health','已有相同补充等待审核。')
        c.receipt=(await forms.write(c.url,c.body,'POST')).id
      }
      if(c.type==='message'){
        if(c.institution&&(await forms.read('/dining/context/'+task.id)).institution_id!==c.institution)return {title:'未发送',text:'机构已经变化，请重新核对。'}
        c.receipt=(await forms.write(c.url,c.body,'POST')).id
      }
      if(c.type==='notes')await forms.write(c.url,c.body)
      if(c.type==='mark')await forms.write(`/library/marks/${c.kind}/article/${encodeURIComponent(c.key)}`,{enabled:c.enabled})
      if(c.type==='plan'||c.type==='record'){
        if(c.remove)await forms.write(`${c.url}/${c.oldId}?expected_revision=${encodeURIComponent(c.body.expected_revision)}`,undefined,'DELETE')
        else await forms.write(c.url,c.body)
      }
    }catch(e){
      if(e.status>=400&&e.status<500)return {title:'未提交，请重新核对',text:e.message}
      issue=e.message
    }
  }
  try{
    let ok=false
    if(c.type==='invite'){
      ok=(await forms.read('/family/messages')).some(r=>r.id===c.row.id&&r.status===(c.body.approve?'approved':'rejected'))
    }
    if(c.type==='nutrition'){
      const services=await forms.read(c.url)
      ok=!services.bound&&services.items.some(r=>r.id===c.expert&&r.status==='active')===c.body.agree
    }
    if(c.type==='binding'){
      const row=(await forms.read(c.url)).find(r=>r.id===(c.remove||c.receipt))
      if(row&&!c.remove&&row.institution_id===c.body.institution_id)return card('institutions',`已核实${row.institution_name}的申请记录，可查询绑定申请进度。`)
      ok=c.remove&&row?.status==='cancelled'
    }
    if(c.type==='access'){
      const row=(await forms.read('/family/connections')).find(r=>r.profile_id===task.id&&r.family_id===c.row.family_id)
      ok=c.level?row?.level===c.level:!row
    }
    if(c.type==='health'){
      const row=(await forms.read(c.url)).find(r=>r.id===c.receipt&&r.note===c.body.note)
      if(row)return card('health','已核实送审记录。'+({pending:'等待专业人员审核。',approved:'已通过审核。',rejected:'未通过审核。'}[row.status]||'请查看审核状态。'))
    }
    if(c.type==='message'){
      const result=await forms.read(c.url)
      ok=c.receipt&&(c.expert?result.rows:result).some(r=>r.id===c.receipt&&r.text===c.body.text)
    }
    if(c.type==='notes'){
      const n=await forms.read(c.url)
      const values=rows=>JSON.stringify(rows.map(t=>[t.text,t.done,t.daily,t.due&&Date.parse(t.due)]))
      ok=n.revision===c.body.revision+1&&values(n.tasks)===values(c.body.tasks)
    }
    if(c.type==='mark')ok=(await forms.read('/library/marks?kind='+c.kind)).some(r=>r.target_type==='article'&&String(r.id)===String(c.key))===c.enabled
    if(c.type==='plan'){
      const row=(await forms.read(c.url+'?plan_date='+c.body.plan_date)).find(p=>p.meal_type===c.body.meal_type)
      ok=c.remove?!row:row&&row.items.length===c.body.dish_ids.length&&row.items.every(d=>c.body.dish_ids.includes(d.id))
    }
    if(c.type==='record'){
      const row=(await forms.read(c.url+'?record_date='+c.body.record_date)).find(r=>r.meal_type===c.body.meal_type)
      ok=c.remove?!row:row&&row.items.length===c.body.items.length&&row.items.every((d,i)=>d.name===c.body.items[i].name&&d.servings===c.body.items[i].servings)
    }
    if(ok)return {title:'已核实办理结果',text:task.action+'已完成。'}
  }catch(e){issue=issue||e.message}
  return {title:'办理结果待核对',text:(issue||'没有查到一致的结果。')+' 请先核对，勿重复办理。',verify:task}
}
