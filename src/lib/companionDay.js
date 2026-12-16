import {kitchenTerms,normalize} from './mealQuestions'

const labels={breakfast:'早餐',lunch:'午餐',dinner:'晚餐'}
export function feedbackDraft(raw,slot){
  if(/昨天|明天|前天|[?？]|能不能|可以吗|想吃|不想|怎么|推荐|帮我|记住|为什么|哪种|什么|能吃/.test(raw))return
  const words=normalize(raw)
  const keys=Object.keys(labels).filter(k=>words.includes(labels[k]))
  if(keys.length>1)return
  const key=keys[0]||slot
  const row={key,label:labels[key],implicit:!keys.length,items:[],taste:[],review:[],other:[],status:''}
  for(const chunk of raw.split(/[，,。；;、！!\n]/).filter(Boolean)){
    const p=normalize(chunk).replace(/^(?:我)?(?:今天)?(?:早餐|午餐|晚餐)?(?:的)?/,'')
    const amount=p.match(/^(.{1,20}?)(?:只)?(吃了?一半|喝了?一半|吃了?一点|吃完了?|喝完了?|没吃|没喝)$/)
    if(amount)row.items.push({name:amount[1]==='饭'?'米饭':amount[1],servings:/半/.test(amount[2])?.5:/一点/.test(amount[2])?.25:/没/.test(amount[2])?0:1})
    else if(/太硬|有点硬|很硬|太咸|太辣|太油|难吃|不太?好吃|不好喝|不喜欢|咬不动|太凉/.test(p))row.review.push(p)
    else if(/好吃的?$|好喝的?$|喜欢$|味道不错$/.test(p))row.taste.push(p)
    else if(p)row.other.push(p)
  }
  if(row.label&&(row.taste.length||row.review.length))return row
}

export function matchPortions(row,meal){
  const foods=meal?.items||[]
  for(const item of row.items){
    const candidates=foods.filter(i=>(i.dish||i).name.includes(item.name))
    const exact=candidates.filter(i=>(i.dish||i).name===item.name)
    const matches=exact.length?exact:candidates
    if(matches.length!==1){item.unmatched=true;continue}
    const i=matches[0],d=i.dish||i
    Object.assign(item,{name:d.name,dish_id:d.id,servings:+(item.servings*(i.qty??i.servings??1)).toFixed(2)})
  }
}

export function missingFood(dish,raw){
  const have=new Set(kitchenTerms(raw))
  return [...new Set(kitchenTerms((dish?.ingredients||'').replace(/^.*?[:：]/,'')).filter(x=>!have.has(x)))]
}

export function labelCheck(words,limits){
  const text=words.replace(/\s/g,'')
  const names=[...(limits?.allergens||[]),...(limits?.must||[]),...(limits?.should||[])].map(x=>x.name)
  const groups=['乳制品 牛奶 乳粉 奶粉 乳清 酪蛋白','蛋类 鸡蛋 蛋清 蛋黄 蛋白粉','大豆 黄豆 豆腐 豆浆','花生 落花生','小麦 麸质 面粉','鱼类 鱼肉 鱼粉 鱼','甲壳类 虾 蟹','坚果 核桃 杏仁 腰果']
  const hits=new Set()
  for(const name of names){
    const term=name.replace(/过敏|避免|禁食|忌食|慎食|禁用/g,'')
    if(!term)continue
    if(text.includes(term))hits.add(term)
    for(const group of groups){
      const list=group.split(' ')
      if(list.some(x=>term.includes(x)||x.includes(term)))for(const word of list)if(text.includes(word))hits.add(word)
    }
  }
  const basis=text.match(/每(?:100|一|1)(?:克|毫升|[gG]|ml|份)/)?.[0]
  const values=text.match(/(?:能量|蛋白质|脂肪|碳水化合物|钠|糖)[:：]?\d+(?:\.\d+)?(?:千焦|千卡|毫克|克|mg|g|kJ|kcal)/gi)
  return [hits.size?'与档案可能相关：'+[...hits].join('、'):'没有识别到明确匹配，不能据此判断可以吃。',
    names.length?'请逐项核对：'+names.join('、'):'未读到个人限制，请核对健康档案。',
    values?.length?(basis||'计量单位待核实')+' · '+values.join('，'):'营养数字请对照包装原文核实。',
    '注意每份和每100克的区别。请再看配料表及“可能含有”提示。'].join('\n')
}

export function timerMinutes(raw){
  const m=raw.match(/(\d+|[一二两三四五六七八九十百零]+)分钟/)
  if(!m)return
  const v=m[1].replace(/两/g,'二')
  if(/^\d+$/.test(v))return Number(v)
  const number=x=>'零一二三四五六七八九'.indexOf(x)
  if(v.length===1&&v!=='十')return number(v)
  const parts=v.match(/^([一二三四五六七八九]?)十([一二三四五六七八九]?)$/)
  if(parts)return (number(parts[1])||1)*10+number(parts[2])
}

export function mealAlert(rows,menus,now){
  for(const r of rows||[]){
    const o=r.ordered
    if(o&&!r.actual&&!o.hold&&o.status!=='cancelled'&&!['cancelled','completed'].includes(o.fulfillment?.status)){
      const left=Math.ceil((Date.parse(o.serve_at)-now)/60000)
      const place=o.fulfillment?.mode==='delivery'?'送餐到家':o.fulfillment?.address||o.fulfillment?.institution
      if(left>0&&left<=10)return {slot:r.key,text:`${r.label}还有${left}分钟，${o.serve_at.slice(11,16)} 供餐${place?' · '+place:''}`}
    }
  }
  for(const m of menus||[]){
    const r=rows?.find(x=>x.key===m.meal_type)
    const left=Math.ceil((Date.parse(m.deadline)-now)/60000)
    if(r&&!r.ordered&&!r.actual&&!r.plan&&m.open&&m.items.length&&left>0&&left<=30)
      return {slot:r.key,text:`${r.label}还没订，距截止还有${left}分钟`}
  }
}
