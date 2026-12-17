import {routes} from './serviceTasks'

// Only permit local navigation and reversible edits. Submissions use dedicated workflows.
const safeButtons=/^(前一天|后一天|看明天|查看次日菜单|查看详情|看详情|三餐日历|实际饮食记录|订餐订单|膳食计划|整餐推荐|自己选菜|换一组|换一份|全部|主食|荤菜|素菜|汤羹|粥类|蛋类|豆制品|点心|早餐|午餐|晚餐|刷新进度|查看订单|查看档案|搜索|查询|清除筛选|明日选餐)$/
const visible=el=>el.getClientRects().length&&!el.disabled&&!el.closest('dialog,.talk,[hidden],[aria-hidden=true]')&&getComputedStyle(el).visibility==='visible'
const name=el=>(el.getAttribute('aria-label')||el.innerText||'').replace(/\s/g,'')
const fields={
  '搜索菜谱':'.find input[type=search]','搜索功能':'.featureIndex input[type=search]',
  '机构名称':'#directoryQuery','留言':'.consult textarea','心愿':'.consult textarea',
  '健康说明':'#healthNote','收餐地址':'#serviceAddress','联系人':'#serviceContact'
}
export function guide(text,s){
  const area=document.querySelector('main.accountMain')
  if(!area)return
  const page=routes[s.page]||'当前页面'
  const controls=[...area.querySelectorAll('button,a[href^="#/"]')].filter(visible)
  const describe=message=>({title:page,text:message})
  const keys=Object.keys(fields).filter(k=>area.querySelector(fields[k])&&visible(area.querySelector(fields[k])))
  if(/^(这里能做什么|当前页面有什么|我应该点哪里|这里有哪些按钮)$/.test(text)){
    const labels=[...new Set(controls.map(name).filter(n=>n.length&&n.length<24))]
    return describe([`您在${page}。`,labels.length?'可以选择'+labels.slice(0,12).join('、'):'',keys.length?'可以填写'+keys.join('、'):''].join('\n'))
  }
  if(/^(读一下当前页面|帮我读一下这个页面|朗读当前页面)$/.test(text)){
    const lines=[...area.querySelectorAll('h1,h2,h3,p,article strong')].filter(visible).map(el=>el.innerText).filter(Boolean)
    return describe(lines.slice(0,18).join('。')||page)
  }
  if(/^(往下看看|往下翻|下一页|上一页|往上翻|回到顶部)$/.test(text)){
    return {run:()=>text==='回到顶部'?window.scrollTo(0,0):window.scrollBy(0,window.innerHeight*(text.includes('上')?-.72:.72))}
  }
  const press=text.match(/^(?:点击|点一下|帮我点|按一下)(.+)$/)
  if(press){
    const hits=controls.filter(el=>name(el)===press[1])
    if(hits.length!==1)return describe(hits.length?'有多个同名选项，请再说具体一些。':'当前页没有找到这个选项。')
    const el=hits[0]
    if(safeButtons.test(press[1])||el.tagName==='A'&&routes[el.hash.slice(2)])return {run:()=>el.click()}
    return {run:()=>{el.scrollIntoView({block:'center'});el.focus();el.animate([{outline:'4px solid #b56400'},{outline:'4px solid transparent'}],{duration:2200,iterations:2})}}
  }
  const fill=text.match(/^(?:填写|输入)(搜索菜谱|搜索功能|机构名称|留言|心愿|健康说明|收餐地址|联系人)[：:]?(.+)$/)
  if(fill){
    if(!keys.includes(fill[1]))return describe('当前没有这个输入框。')
    const el=area.querySelector(fields[fill[1]])
    if(el.value||el.readOnly||el.maxLength>0&&fill[2].length>el.maxLength)return describe('已有内容或字数超出限制，请在页面上核对。')
    return {run:()=>{el.value=fill[2];el.dispatchEvent(new Event('input',{bubbles:true}));el.focus()}}
  }
}
