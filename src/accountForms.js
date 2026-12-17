import {stopSpeech} from './lib/speech'
import './dining.css'
export function mountForms(S,logout,update,openAssistant){
const $app=document.getElementById('accountBody')
function esc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
let toastTimer = null;
function toast(msg, isErr) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = 'toast show' + (isErr ? ' err' : '');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.className = 'toast'; }, 2600);
}

async function req(path, opts) {
  const version=run
  opts = opts || {};
  const headers = { 'Content-Type': 'application/json' };
  if (S.token) headers['Authorization'] = 'Bearer ' + S.token;
  const res = await fetch(path, { method: opts.method || 'GET', headers, body: opts.body });
  if(version!==run)throw Error('页面已切换')
  let data = null;
  try { data = await res.json(); } catch (e) { /* 空响应 */ }
  if (res.status === 401) { logout(); throw new Error('登录已过期，请重新登录'); }
  if (!res.ok) {
    const d = data && data.detail;
    let msg = '请求失败（' + res.status + '）';
    if (typeof d === 'string') {
      msg = d;
    } else if (d && d.blocked) {
      msg = (d.message || '') + '：' + d.blocked.map(b => b.name + '（' + b.reasons[0] + '）').join('；');
    } else if (d && d.errors && d.errors.length) {
      // 组合约束这类错误，detail.errors 里才是能看懂的说明
      msg = (d.message ? d.message + '：' : '') + d.errors.join('；');
    } else if (d && d.message) {
      msg = d.message;
    }
    throw Object.assign(new Error(msg),{status:res.status});
  }
  return data;
}

const MEAL_CN = { breakfast: '早餐', lunch: '午餐', dinner: '晚餐' };
const CAT_CN = { staple: '主食', meat: '荤菜', vegetable: '素菜', soup: '汤羹', porridge: '粥类', egg: '蛋类', bean: '豆制品', dessert: '点心' };
const CAPS = { staple: 1, meat: 1, soup: 1, porridge: 1, egg: 1, bean: 1, dessert: 1 };
function capsFor(meal) {
  const c = Object.assign({}, CAPS);
  if (meal === 'breakfast') c.staple = 2;      // 早餐粥+面点很常见
  return c;
}
const CAT_CN2 = { meat: '荤菜', staple: '主食', soup: '汤羹', porridge: '粥类', egg: '蛋类', bean: '豆制品', dessert: '点心' };
const REST_CN = { low_sodium: '低钠', low_sugar: '低糖', low_fat: '低脂', low_purine: '低嘌呤',
                  low_potassium: '低钾', low_protein: '低蛋白', high_protein: '高蛋白',
                  diabetic: '糖尿病饮食', soft_texture: '软食', liquid: '流质' };
const ALG_CN = { fish: '鱼类', egg: '蛋类', peanut: '花生', soybean: '大豆', gluten: '麸质',
                 crustacean: '甲壳类', milk: '乳制品', nuts: '坚果', sesame: '芝麻' };
function dateKey(offset=0){const d=new Date();d.setDate(d.getDate()+offset);return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}
function greet(){let h=new Date().getHours();return h<11?'上午好':h<14?'中午好':h<18?'下午好':'晚上好'}
function iconDish(d){return {staple:'🍚',meat:'🍗',vegetable:'🥬',soup:'🥣',porridge:'🥣',egg:'🥚',bean:'🫘',dessert:'🥮'}[d.category]||'🍽️'}
function deadline(d){if(!d)return '截止时间待发布';const t=new Date(d);return t<=new Date()?'已截止，请联系护理人员':t.toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'})+' 截止'}
function $(s){return document.querySelector(s)}
function titleBlock(k,title,sub,action=''){return `<div class="page-heading"><div><div class="eyebrow">${k}</div><h1>${title}</h1><p>${sub}</p></div>${action}</div>`}
function pill(s,cls=''){return `<span class="care-tag ${cls}">${esc(s)}</span>`}
function modal(content){$('#careModal')?.remove();let e=document.createElement('div');e.id='careModal';e.className='modal-shade';e.innerHTML=`<section class="care-modal" role="dialog" aria-modal="true"><button class="modal-close" aria-label="关闭">×</button>${content}</section>`;document.body.append(e);e.querySelector('.modal-close').onclick=()=>e.remove();e.onclick=ev=>{if(ev.target===e)e.remove()};e.onkeydown=ev=>{if(ev.key==='Escape')e.remove()};e.querySelector('button')?.focus()}
const DINING={people:[],elder:null,context:null,date:dateKey(1)};
const MODE_CN={institution:'养老院内用餐',delivery:'送餐到家',community:'社区就餐'};
const STATUS_CN={accepted:'已接单',submitted:'已提交',preparing:'备餐中',ready:'待领取/出餐',delivering:'配送中',completed:'已完成',cancelled:'已取消'};
function diningCard(title,body){return `<section class="dining-card"><h2>${title}</h2>${body}</section>`}
function diningDate(){return `<label>用餐日期 <input id="diningDate" type="date" value="${DINING.date}"></label>`}
function bindDiningDate(){const e=$('#diningDate');if(e)e.onchange=()=>{if(e.value){DINING.date=e.value;diningRoute()}}}
async function diningService(){
 const ctx=DINING.context,insts=await req('/dining/institutions');
 if(ctx.bound){diningLayout(diningCard('养老院内选餐',`<p class="dining-badge">已由管理员确认绑定</p><h3>${esc(ctx.institution_name)}</h3><p>${esc(ctx.community_address)}</p><p>您的餐食由本养老院供应，选餐后纳入院内备餐汇总。需要变更入住关系，请联系管理员。</p><a class="dining-primary" href="#/menu">查看院内菜单</a>`),'service');return}
 const options=insts.filter(i=>i.active&&(i.delivery||i.community));
 diningLayout(diningCard('选择机构助餐',options.length?`<p>无需入住或绑定养老院，可按机构开放的服务选择就餐方式。</p><form id="serviceForm"><label>供餐机构<select id="serviceInstitution">${options.map(i=>`<option value="${i.id}" ${i.id===ctx.institution_id?'selected':''}>${esc(i.name)}</option>`).join('')}</select></label><p id="institutionAddress"></p><label>就餐方式<select id="serviceMode"></select></label><div id="deliveryFields"><label>收餐地址<input id="serviceAddress" maxlength="250" value="${esc(ctx.address||'')}" placeholder="小区、楼栋、门牌号"></label><label>联系人及电话<input id="serviceContact" maxlength="80" value="${esc(ctx.contact||'')}" placeholder="方便配送人员联系"></label></div><p id="communityHint"></p><button class="dining-primary">保存用餐方式</button></form>`:'<p>暂时没有开放送餐或社区就餐的机构，请联系工作人员。</p>'),'service');
 if(!options.length)return;
 const update=()=>{let i=options.find(i=>i.id===Number($('#serviceInstitution').value));$('#institutionAddress').textContent=['就餐点：'+i.address,i.hours?'供餐时间：'+i.hours:'',i.delivery_area?'送餐范围：'+i.delivery_area:''].filter(Boolean).join(' · ');$('#serviceMode').innerHTML=(i.delivery?'<option value="delivery">送餐到家</option>':'')+(i.community?'<option value="community">社区就餐</option>':'');if([...$('#serviceMode').options].some(o=>o.value===ctx.mode))$('#serviceMode').value=ctx.mode;modeUpdate()};
 const modeUpdate=()=>{const delivery=$('#serviceMode').value==='delivery';$('#deliveryFields').hidden=!delivery;$('#serviceAddress').required=delivery;$('#serviceContact').required=delivery;$('#communityHint').textContent=delivery?'请确认机构的服务范围，地址会随订单保存。':'请按菜单用餐安排前往上述社区就餐点，无需填写配送地址。'};
 $('#serviceInstitution').onchange=update;$('#serviceMode').onchange=modeUpdate;update();
 $('#serviceForm').onsubmit=async e=>{e.preventDefault();try{await req('/dining/preferences/'+DINING.elder,{method:'PUT',body:JSON.stringify({institution_id:Number($('#serviceInstitution').value),mode:$('#serviceMode').value,address:$('#serviceAddress').value.trim(),contact:$('#serviceContact').value.trim()})});toast('用餐方式已保存');location.hash='#/menu'}catch(e){toast(e.message,true)}};
}
async function diningMenu(){
 const data=await req(`/dining/menus/${DINING.elder}?menu_date=${DINING.date}`),ctx=data.context;
 diningLayout(`<div class="dining-section-head"><div><h2>${MODE_CN[ctx.mode]||'选择餐食'}</h2><p>${esc(ctx.institution_name||'请先选择机构助餐服务')} · ${esc(ctx.mode==='community'?ctx.community_address:ctx.address||'')}</p></div>${diningDate()}</div>${!ctx.active?'<div class="dining-card"><p>尚未开通可用的用餐服务。</p><a href="#/service">选择机构和就餐方式 →</a></div>':!data.meals.length?'<div class="dining-card">所选机构尚未发布当日菜单，请更换日期或联系机构。</div>':data.meals.map(m=>diningCard(MEAL_CN[m.meal_type],`<p>${deadline(m.deadline)} ${!m.open?'· 当前不可提交':''}</p><form data-meal="${m.meal_type}"><div class="recipe-category-tabs menu-category-tabs" aria-label="${MEAL_CN[m.meal_type]}菜品分类">${[['','全部'],...Object.entries(CAT_CN).filter(([c])=>m.items.some(d=>d.category===c))].map(([c,n])=>`<button type="button" data-menu-category="${c}" class="${c===''?'active':''}" aria-pressed="${c===''}">${n}<small>${m.items.filter(d=>!c||d.category===c).length}</small></button>`).join('')}</div><p class="menu-selection-count muted">已选 0 道 · 切换分类保留选择</p><div class="dining-dishes">${m.items.map(d=>`<label class="dining-dish" data-dish-category="${esc(d.category)}"><input type="checkbox" name="dish" value="${d.id}" ${!m.open?'disabled':''}><span class="dining-dish-icon">${iconDish(d)}</span><span><b>${esc(d.name)} ${d.recommended?'· 推荐':''}</b><small>${esc(CAT_CN[d.category]||d.category)} · ${d.nutrition?Math.round(d.nutrition.energy_kcal||0)+' 千卡/份':'营养信息待补充'} · ¥${Number(d.unit_price||0).toFixed(2)}${d.remaining!==null&&d.remaining!==undefined?' · 余'+d.remaining+'份':''}</small></span></label>`).join('')||'<p>暂无符合当前饮食限制的菜品，请联系专业人员。</p>'}</div><p>每餐最多选择5道，请合理搭配。提交时会再次校验过敏、禁忌、搭配和截止时间。</p><button class="dining-primary" ${!m.open||!m.items.length?'disabled':''}>确认${MEAL_CN[m.meal_type]}选餐</button></form>${m.excluded.length?`<details><summary>查看因饮食限制排除的菜品（${m.excluded.length}）</summary>${m.excluded.map(x=>`<p>${esc(x.name)}：${esc(x.reasons.join('；'))}</p>`).join('')}</details>`:''}`)).join('')}`,'menu');bindDiningDate();
 document.querySelectorAll('form[data-meal]').forEach(form=>{
  form.querySelectorAll('[data-menu-category]').forEach(b=>b.onclick=()=>{form.querySelectorAll('[data-menu-category]').forEach(x=>{x.classList.toggle('active',x===b);x.setAttribute('aria-pressed',String(x===b))});form.querySelectorAll('[data-dish-category]').forEach(x=>x.hidden=!!b.dataset.menuCategory&&x.dataset.dishCategory!==b.dataset.menuCategory)});
  form.querySelectorAll('input[name="dish"]').forEach(x=>x.onchange=()=>{form.querySelector('.menu-selection-count').textContent='已选 '+form.querySelectorAll('input[name="dish"]:checked').length+' 道 · 切换分类保留选择'});
 });
 document.querySelectorAll('[data-meal]').forEach(form=>form.onsubmit=async e=>{e.preventDefault();const ids=[...form.querySelectorAll('input:checked')].map(x=>Number(x.value));if(!ids.length||ids.length>5)return toast('请选择1至5道菜品',true);if(!confirm(`确认${DINING.date}${MEAL_CN[form.dataset.meal]}，${MODE_CN[ctx.mode]}？`))return;const b=form.querySelector('button');b.disabled=true;try{await req('/dining/orders/'+DINING.elder,{method:'POST',body:JSON.stringify({menu_date:DINING.date,meal_type:form.dataset.meal,dish_ids:ids})});toast('选餐已提交');location.hash='#/orders'}catch(e){toast(e.message,true)}finally{b.disabled=false}});
}
async function diningOrders(){
 const rows=await req(`/dining/orders/${DINING.elder}?menu_date=${DINING.date}`);
 diningLayout(`<div class="dining-section-head"><h2>助餐订单</h2>${diningDate()}</div>${rows.map(o=>diningCard(MEAL_CN[o.meal_type],`<p>${esc(o.items.map(i=>i.dish.name).join('、'))}</p><p>${o.fulfillment?esc(o.fulfillment.institution)+' · '+MODE_CN[o.fulfillment.mode]:'历史选餐记录'}</p>${o.fulfillment?`<p>${esc(o.fulfillment.address)} ${esc(o.fulfillment.contact||'')}</p>`:''}${o.supplier_info?`<p>订单参考金额：¥${o.supplier_info.total.toFixed(2)}</p>${o.supplier_info.pickup_code&&o.status!=='cancelled'?`<p>取餐码：<strong>${esc(o.supplier_info.pickup_code)}</strong> · 就餐时向机构出示</p>`:''}`:''}<span class="dining-badge">${o.status==='cancelled'?'已取消':STATUS_CN[o.fulfillment?.status]||'已提交'}</span>${o.status!=='cancelled'&&(!o.fulfillment||o.fulfillment.status==='submitted')?`<button class="dining-secondary" data-cancel="${o.id}">取消此餐</button>`:''}`)).join('')||'<div class="dining-card">当天暂无记录。<a href="#/menu">去选择餐食 →</a></div>'}`,'orders');bindDiningDate();
 document.querySelectorAll('[data-cancel]').forEach(b=>b.onclick=async()=>{if(!confirm('确认取消此餐？'))return;try{await req(`/dining/orders/${DINING.elder}/${b.dataset.cancel}`,{method:'DELETE'});toast('已取消');diningRoute()}catch(e){toast(e.message,true)}});
}
let pendingHealthNote
async function diningHealth(){
 const [history,alg,res,profile]=await Promise.all([req('/dining/health/'+DINING.elder),req('/dict/allergen'),req('/dict/restriction'),req('/dining/profile/'+DINING.elder)]);
 const choices=(list,name)=>list.map(x=>`<label class="dining-check"><input type="checkbox" name="${name}" value="${esc(x.code)}">${esc(x.name)}</label>`).join('');
 diningLayout(diningCard('已确认的饮食档案', '<p>过敏信息：'+esc((profile.allergens||[]).map(x=>ALG_CN[x.code]||x.code).join('、')||'暂无已记录项目')+'</p><p>饮食限制：'+esc((profile.restrictions||[]).map(x=>REST_CN[x.code]||x.code).join('、')||'暂无已记录项目')+'</p>')+diningCard('协助完善过敏与饮食禁忌',`<p>本人或授权家属可提交补充，专业人员核实后加入正式档案。待核实的项目会先保守筛除；有额外文字风险说明时暂缓选餐，待审核后恢复。</p><form id="healthForm"><h3>补充过敏信息</h3><div class="dining-checks">${choices(alg.items,'allergens')}</div><h3>补充饮食禁忌</h3><div class="dining-checks">${choices(res.items,'restrictions')}</div><label>其他情况或更正申请<textarea id="healthNote" maxlength="1000" placeholder="如既往反应、需核实的情况；不会直接删除已确认的限制"></textarea></label><button class="dining-primary">提交专业核实</button></form>`)+diningCard('补充与审核记录',history.map(h=>`<article class="dining-history"><span class="dining-badge">${{pending:'待核实',approved:'已确认',rejected:'未通过'}[h.status]}</span><p>${esc(h.allergens.map(c=>alg.items.find(i=>i.code===c)?.name||c).concat(h.restrictions.map(c=>res.items.find(i=>i.code===c)?.name||c)).join('、'))}</p><p>${esc(h.note)}</p><p>${esc(h.review_note||'')}</p></article>`).join('')||'<p>暂无补充记录</p>'),'health');
 $('#healthForm').onsubmit=async e=>{e.preventDefault();try{await req('/dining/health/'+DINING.elder,{method:'POST',body:JSON.stringify({allergens:[...e.target.querySelectorAll('[name=allergens]:checked')].map(x=>x.value),restrictions:[...e.target.querySelectorAll('[name=restrictions]:checked')].map(x=>x.value),note:$('#healthNote').value.trim()})});toast('已提交核实');diningRoute()}catch(e){toast(e.message,true)}};
}
const PERSONAL={day:dateKey(),meal:'lunch',query:'',category:''};
function personalDate(){return `<label>日期 <input id="personalDay" type="date" value="${PERSONAL.day}"></label>`}
function personalDateBind(){const e=$('#personalDay');if(e)e.onchange=()=>{if(e.value){PERSONAL.day=e.value;diningRoute()}}}
function personalName(){return DINING.people.find(p=>p.id===DINING.elder)?.name||S.user.real_name}
async function personalRecipes(){
 if(DINING.context.bound){location.hash='#/menu';return}
 const data=await req(`/personal/recommendations/${DINING.elder}?meal_type=${PERSONAL.meal}&plan_date=${PERSONAL.day}&q=${encodeURIComponent(PERSONAL.query)}`);
 const categories=Object.keys(CAT_CN).concat([...new Set(data.items.map(d=>d.category))].filter(c=>!CAT_CN[c]));
 const visible=data.items.filter(d=>!PERSONAL.category||d.category===PERSONAL.category);
 const recipeCard=d=>`<section class="panel personal-recipe"><div class="personal-food-icon">${iconDish(d)}</div><div class="panel-title"><h2>${esc(d.name)}</h2>${d.recommended?pill('为您优选'):''}</div><p class="muted">${esc(CAT_CN[d.category]||d.category)} · ${d.nutrition?Math.round(d.nutrition.energy_kcal||0)+' 千卡/份':'营养数据待补'}</p><p>${esc(d.reasons.join('；')||'已根据当前档案核对饮食限制，可按喜好选择。')}</p><button class="care-btn secondary" data-detail="${d.id}">查看详情</button><button class="care-btn" data-plan-add="${d.id}">加入${MEAL_CN[PERSONAL.meal]}计划</button></section>`;
 diningLayout(`${titleBlock('RECIPES FOR YOU','分类挑选食谱','面向中老年人的日常膳食，先选类别，再挑选适合自己的菜品。')}<section class="panel"><form id="recipeSearch" class="personal-toolbar"><label>菜名<input id="recipeQuery" value="${esc(PERSONAL.query)}" placeholder="例如：粥、鸡肉"></label><label>类别<select id="recipeCategory"><option value="">全部类别</option>${Object.entries(CAT_CN).map(([v,n])=>`<option value="${v}" ${PERSONAL.category===v?'selected':''}>${n}</option>`).join('')}</select></label><label>安排日期<input id="recipeDate" type="date" value="${PERSONAL.day}" min="${dateKey()}"></label><label>餐次<select id="recipeMeal">${Object.entries(MEAL_CN).map(([v,n])=>`<option value="${v}" ${PERSONAL.meal===v?'selected':''}>${n}</option>`).join('')}</select></label><button class="care-btn">查找食谱</button></form><p class="muted">${esc(data.message)}</p></section><section class="panel recipe-category-panel"><h2>选择菜谱分类</h2><div class="recipe-category-tabs" aria-label="菜谱分类">${[['','全部',data.items.length],...categories.map(c=>[c,CAT_CN[c]||c,data.items.filter(d=>d.category===c).length])].map(([c,n,count])=>`<button type="button" data-recipe-category="${esc(c)}" class="${PERSONAL.category===c?'active':''}" aria-pressed="${PERSONAL.category===c}">${esc(n)}<small>${count}</small></button>`).join('')}</div><p class="muted">当前显示 ${visible.length} 道 · 数量为已核对当前饮食限制的食谱。</p></section>${categories.filter(c=>visible.some(d=>d.category===c)).map(c=>`<section class="recipe-category-section"><div class="panel-title"><h2>${esc(CAT_CN[c]||c)}</h2><span class="muted">${visible.filter(d=>d.category===c).length} 道可选</span></div><div class="personal-recipe-grid">${visible.filter(d=>d.category===c).map(recipeCard).join('')}</div></section>`).join('')||'<section class="panel">该分类暂无符合条件的食谱，请选择其他分类或调整搜索。<button class="care-btn secondary" id="allRecipeCategories">查看全部分类</button></section>'}${data.excluded.length?`<section class="panel"><details><summary>查看因饮食限制排除的菜品（${data.excluded.length}）</summary>${data.excluded.map(x=>`<p>${esc(x.name)}：${esc(x.reasons.join('；'))}</p>`).join('')}</details></section>`:''}`,'recipes');
 $('#recipeSearch').onsubmit=e=>{e.preventDefault();PERSONAL.query=$('#recipeQuery').value.trim();PERSONAL.category=$('#recipeCategory').value;PERSONAL.day=$('#recipeDate').value||dateKey();PERSONAL.meal=$('#recipeMeal').value;personalRecipes().catch(e=>toast(e.message,true))};
 const chooseCategory=value=>{PERSONAL.query=$('#recipeQuery').value.trim();PERSONAL.day=$('#recipeDate').value||dateKey();PERSONAL.meal=$('#recipeMeal').value;PERSONAL.category=value;personalRecipes().catch(e=>toast(e.message,true))};
 document.querySelectorAll('[data-recipe-category]').forEach(b=>b.onclick=()=>chooseCategory(b.dataset.recipeCategory));
 $('#recipeCategory').onchange=e=>chooseCategory(e.target.value);
 if($('#allRecipeCategories'))$('#allRecipeCategories').onclick=()=>chooseCategory('');
 document.querySelectorAll('[data-detail]').forEach(b=>b.onclick=()=>libraryDish(b.dataset.detail));
 document.querySelectorAll('[data-plan-add]').forEach(b=>b.onclick=async()=>{b.disabled=true;try{const date=$('#recipeDate').value||PERSONAL.day,mt=$('#recipeMeal').value;const existing=await req(`/personal/plans/${DINING.elder}?plan_date=${date}`),old=existing.find(x=>x.meal_type===mt);const ids=[...new Set([...(old?.items.map(x=>x.id)||[]),Number(b.dataset.planAdd)])];await req('/personal/plans/'+DINING.elder,{method:'PUT',body:JSON.stringify({plan_date:date,meal_type:mt,dish_ids:ids})});PERSONAL.day=date;toast('已加入膳食计划，没有生成订餐订单')}catch(e){toast(e.message,true)}finally{b.disabled=false}});
}
async function personalPlans(){
 if(DINING.context.bound){location.hash='#/menu';return}
 const plans=await req(`/personal/plans/${DINING.elder}?plan_date=${PERSONAL.day}`);
 diningLayout(`${titleBlock('MY MEAL PLAN','我的膳食计划','安排自己或家人准备的餐食，和机构订餐分开保存。')}<div class="personal-toolbar">${personalDate()}<a class="care-btn secondary" href="#/recipes">挑选推荐食谱</a></div><div class="personal-meal-grid">${['breakfast','lunch','dinner'].map(mt=>{const p=plans.find(p=>p.meal_type===mt);return diningCard(MEAL_CN[mt],p?`${p.items.map(d=>`<div class="saved-dish"><span>${iconDish(d)} ${esc(d.name)} ${!d.eligible?pill('需重新核对','danger-tag'):''}</span><button data-remove-dish="${d.id}" data-meal="${mt}" class="text-btn" ${PERSONAL.day<dateKey()?'disabled':''}>移除</button></div>`).join('')}<p>按平台标准份量安排，实际吃了多少请单独记录。</p><button class="care-btn secondary" data-edit-plan="${mt}">继续调整</button>`:`<p>这餐还没有安排。</p><button class="care-btn secondary" data-edit-plan="${mt}">选择食谱</button>`)}).join('')}</div>`,'plans');personalDateBind();
 document.querySelectorAll('[data-edit-plan]').forEach(b=>b.onclick=()=>{PERSONAL.meal=b.dataset.editPlan;location.hash='#/recipes'});
 document.querySelectorAll('[data-remove-dish]').forEach(b=>b.onclick=async()=>{try{const p=plans.find(p=>p.meal_type===b.dataset.meal),ids=p.items.filter(d=>d.id!==Number(b.dataset.removeDish)).map(d=>d.id);if(ids.length)await req('/personal/plans/'+DINING.elder,{method:'PUT',body:JSON.stringify({plan_date:PERSONAL.day,meal_type:p.meal_type,dish_ids:ids})});else await req(`/personal/plans/${DINING.elder}/${p.id}`,{method:'DELETE'});await personalPlans()}catch(e){toast(e.message,true)}});
}
async function personalRecords(){
 const rows=await req(`/personal/records/${DINING.elder}?record_date=${PERSONAL.day}`);
 diningLayout(`${titleBlock('YOUR DINING JOURNAL','饮食记录','只记录实际吃过的食物，膳食计划和机构订单不会自动计作摄入。')}<div class="personal-toolbar">${personalDate()}<a class="care-btn secondary" href="#/orders">查看机构订餐记录</a></div><div class="personal-meal-grid">${['breakfast','lunch','dinner'].map(mt=>{const r=rows.find(r=>r.meal_type===mt);return diningCard(MEAL_CN[mt],r?`<p>${esc(r.items.map(i=>i.name+' × '+i.servings+'份').join('、'))}</p>${pill({like:'喜欢',normal:'一般',dislike:'不喜欢'}[r.feeling])}<p>${esc(r.note||'未填写补充感受')}</p><button class="care-btn secondary" data-record="${mt}" ${PERSONAL.day>dateKey()?'disabled':''}>修改饮食记录</button>`:`<p>这餐暂无实际饮食记录。</p><button class="care-btn" data-record="${mt}" ${PERSONAL.day>dateKey()?'disabled':''}>记录这餐吃了什么</button>`)}).join('')}</div>`,'records');personalDateBind();
 document.querySelectorAll('[data-record]').forEach(b=>b.onclick=()=>{const mt=b.dataset.record,r=rows.find(x=>x.meal_type===mt);modal(`<div class="eyebrow">记录实际饮食</div><h2>${PERSONAL.day} · ${MEAL_CN[mt]}</h2><form id="actualForm"><label>食物名称（用顿号或逗号分隔）<textarea id="actualFoods" maxlength="1600" required placeholder="例如：小米粥、鸡蛋、青菜">${esc(r?.items.map(i=>i.name).join('、')||'')}</textarea></label><label>整体感受<select id="actualFeeling"><option value="like">喜欢</option><option value="normal">一般</option><option value="dislike">不喜欢</option></select></label><label>份量与其他感受<textarea id="actualNote" maxlength="1000" placeholder="例如：粥半碗、份量刚好……">${esc(r?.note||'')}</textarea></label><p class="muted">自填食物暂不估算热量；请在备注中说明实际份量。</p><button class="care-btn">保存实际饮食</button></form>`);$('#actualFeeling').value=r?.feeling||'normal';$('#actualForm').onsubmit=async e=>{e.preventDefault();const names=$('#actualFoods').value.split(/[、,，\n]/).map(x=>x.trim()).filter(Boolean);try{await req('/personal/records/'+DINING.elder,{method:'PUT',body:JSON.stringify({record_date:PERSONAL.day,meal_type:mt,items:names.map(name=>({name,servings:1})),feeling:$('#actualFeeling').value,note:$('#actualNote').value.trim()})});$('#careModal').remove();toast('饮食记录已保存');await personalRecords()}catch(e){toast(e.message,true)}}});
}
async function personalProfile(){const p=await req('/dining/profile/'+DINING.elder);diningLayout(`${titleBlock('MY DAILY NUTRITION','我的饮食生活','面向中年与老年用户，按个人需求安排饮食，机构服务按绑定关系提供。')}<section class="profile-banner"><span class="profile-avatar">${esc(p.name.slice(-1))}</span><div><h2>${esc(p.name)}</h2><p>${DINING.context.bound?'已绑定 · '+esc(DINING.context.institution_name):'普通用户 · 未绑定养老院'}</p></div></section><div class="home-columns">${diningCard('健康与偏好','<p>核对过敏、禁忌和营养目标，补充信息由专业人员核实。</p><a href="#/health">查看健康档案 →</a>')}${diningCard('可选用餐服务',DINING.context.bound?'<p>在所属养老院提供的菜单中选餐。</p><a href="#/menu">查看院内菜单 →</a>':'<p>可以自行备餐，也可以按需选择机构送餐或社区就餐。</p><a href="#/service">查看机构助餐 →</a>')}</div><section class="panel settings-panel"><div><h2>使用设置</h2><p class="muted">右上角可切换大字模式，饮食小课堂支持语音播报。</p></div><button class="care-btn secondary" id="personalLogout">退出登录</button></section>`,'me');$('#personalLogout').onclick=()=>{logout();DINING.elder=null;diningRoute()}}
const INSTITUTIONS_UI={q:'',kind:'all'};
async function institutionDirectory(){
 const [data,history]=await Promise.all([req('/institutions/directory?q='+encodeURIComponent(INSTITUTIONS_UI.q)+'&kind='+INSTITUTIONS_UI.kind),req('/institutions/binding-requests/'+DINING.elder)]);
 const ctx=DINING.context;
 diningLayout(`${titleBlock('FIND YOUR INSTITUTION','机构查询与绑定','查询平台已登记的养老院和供餐机构；养老院绑定经核实后生效。')}<section class="panel"><div class="panel-title"><h2>当前绑定</h2>${pill(ctx.bound?'已绑定养老院':'未绑定养老院')}</div><p>${ctx.bound?esc(ctx.institution_name)+' · '+esc(ctx.community_address):'您目前是普通用户，可以继续使用膳食推荐和计划；不绑定也能按需选择机构助餐。'}</p></section><section class="panel"><form id="directorySearch" class="personal-toolbar"><label>机构名称或地址<input id="directoryQuery" value="${esc(INSTITUTIONS_UI.q)}" maxlength="100" placeholder="输入机构名称，如康宁、松鹤"></label><label>机构类型<select id="directoryKind"><option value="all">全部机构</option><option value="nursing_home">养老院 / 康养中心</option><option value="meal_provider">社区供餐机构</option></select></label><button class="care-btn">查询机构</button></form><p class="muted">共找到 ${data.total} 家已登记机构。仅开放入住绑定的养老机构可申请绑定，社区供餐机构可直接选择助餐服务。</p></section><div class="personal-recipe-grid">${data.items.map(i=>`<section class="panel institution-card"><span class="institution-symbol">${i.kind==='nursing_home'?'⌂':'♧'}</span><div class="panel-title"><h2>${esc(i.name)}</h2>${pill(i.kind==='nursing_home'?'养老机构':'供餐机构')}</div><p>${esc(i.address)}</p><p class="muted">${esc(i.description||'服务详情请联系机构工作人员。')}</p><div class="care-tags">${i.delivery?pill('送餐到家'):''}${i.community?pill('社区就餐'):''}${i.binding_open?pill('开放入住绑定'):''}</div><button class="care-btn secondary" data-institution-detail="${i.id}">查看详情</button> ${ctx.bound&&ctx.institution_id===i.id?'<span class="care-tag">已绑定本机构</span>':i.binding_open?`<button class="care-btn" data-institution-bind="${i.id}">申请绑定</button>`:'<a class="text-link" href="#/service">选择助餐 →</a>'}</section>`).join('')||'<section class="panel"><h2>未找到已登记机构</h2><p>请核对名称或清除筛选。平台未登记的机构不能绑定，可联系管理员登记。</p><button class="care-btn secondary" id="clearDirectory">查看全部机构</button></section>'}</div><section class="panel"><div class="panel-title"><h2>我的绑定申请</h2><button class="text-btn" id="refreshBinding">刷新结果</button></div>${history.map(r=>`<article class="dining-history"><div class="panel-title"><h3>${esc(r.institution_name)}</h3>${pill({pending:'待审核',approved:'已通过',rejected:'已驳回',cancelled:'已撤销'}[r.status])}</div><p>入住人：${esc(r.resident_name)} · ${esc(r.created_at.replace('T',' ').slice(0,16))}</p><p>${esc(r.note)}</p>${r.review_note?'<p>审核意见：'+esc(r.review_note)+'</p>':''}${r.status==='pending'?`<button class="care-btn secondary" data-cancel-binding="${r.id}">撤销申请</button>`:''}</article>`).join('')||'<p class="muted">暂无绑定申请。选择已登记养老机构后即可提交。</p>'}</section>`,'institutions');
 $('#directoryKind').value=INSTITUTIONS_UI.kind;
 $('#directorySearch').onsubmit=e=>{e.preventDefault();INSTITUTIONS_UI.q=$('#directoryQuery').value.trim();INSTITUTIONS_UI.kind=$('#directoryKind').value;institutionDirectory().catch(e=>toast(e.message,true))};
 if($('#clearDirectory'))$('#clearDirectory').onclick=()=>{INSTITUTIONS_UI.q='';INSTITUTIONS_UI.kind='all';institutionDirectory().catch(e=>toast(e.message,true))};
 $('#refreshBinding').onclick=()=>diningRoute();
 document.querySelectorAll('[data-institution-detail]').forEach(b=>b.onclick=()=>institutionDetail(Number(b.dataset.institutionDetail),false));
 document.querySelectorAll('[data-institution-bind]').forEach(b=>b.onclick=()=>institutionDetail(Number(b.dataset.institutionBind),true));
 document.querySelectorAll('[data-cancel-binding]').forEach(b=>b.onclick=async()=>{if(!confirm('确认撤销这条绑定申请？'))return;try{await req(`/institutions/binding-requests/${DINING.elder}/${b.dataset.cancelBinding}`,{method:'DELETE'});toast('申请已撤销');await institutionDirectory()}catch(e){toast(e.message,true)}});
}
async function institutionDetail(id,apply){try{
 const i=await req('/institutions/directory/'+id),same=DINING.context.bound&&DINING.context.institution_id===id;
 modal(`<div class="eyebrow">已登记机构</div><h2>${esc(i.name)}</h2><p>${esc(i.description)}</p><p>地址：${esc(i.address)}</p><p>可用服务：${[i.binding_open?'入住绑定':'',i.delivery?'送餐到家':'',i.community?'社区就餐':''].filter(Boolean).join('、')||'暂无开放服务'}</p>${i.binding_open&&!same?`<hr><h3>申请${DINING.context.bound?'变更':'养老院'}绑定</h3><p class="muted">请填写实际入住信息，由管理员核实；提交申请不会立即改变当前服务。只需订餐无需入住绑定。</p><form id="institutionBindForm"><label>入住人姓名<input id="bindingResident" required maxlength="80" value="${esc(personalName())}"></label><label>联系方式<input id="bindingContact" required maxlength="80" placeholder="本人或家属联系电话"></label><label>入住说明<textarea id="bindingNote" maxlength="500" placeholder="入住楼栋、房间或供核实的入住信息"></textarea></label><button class="care-btn">提交绑定申请</button></form>`:same?'<p class="care-note">您已绑定该养老院，可前往院内选餐。</p><a class="care-btn" href="#/menu" onclick="document.getElementById(\'careModal\').remove()">查看院内菜单</a>':'<p class="care-note">该机构未开放养老院入住绑定，可在“机构助餐”中查看其开放的供餐服务。</p><a href="#/service" class="care-btn" onclick="document.getElementById(\'careModal\').remove()">选择助餐服务</a>'}`);
 if($('#institutionBindForm'))$('#institutionBindForm').onsubmit=async e=>{e.preventDefault();const button=e.target.querySelector('button');button.disabled=true;try{await req('/institutions/binding-requests/'+DINING.elder,{method:'POST',body:JSON.stringify({institution_id:id,resident_name:$('#bindingResident').value.trim(),contact:$('#bindingContact').value.trim(),note:$('#bindingNote').value.trim()})});$('#careModal').remove();toast('申请已提交，核实通过后生效');await institutionDirectory()}catch(e){toast(e.message,true)}finally{button.disabled=false}};
 if(apply)$('#bindingContact')?.focus();
}catch(e){toast(e.message,true)}}

async function renderConnections(card,family){try{const rows=await req('/family/connections');if(!card.isConnected)return;card.innerHTML=`<div class="panel-title"><h2>${'关联家人'}</h2><a href="#/family">${'管理'} →</a></div>${rows.map(r=>`<article class="dining-history"><h3>${esc(family?r.name:r.family_name)} ${pill(r.status)}</h3><p>关系：${esc(r.relationship)}</p><p>所属机构：${esc(r.institution)}</p></article>`).join('')||'<p>暂无已授权关联，可前往管理页面添加。</p>'}`}catch(e){card.textContent=e.message}}
async function familyCenter(){
 const family=S.user.roles?.includes('family'),rows=await req('/family/connections');
 diningLayout(`${titleBlock('FAMILY CARE','关联家人','只有获得授权的家属可以查看和协助饮食服务。')}<section class="panel"><h2>${family?'已关联家人':'已授权家属'}</h2>${rows.map(r=>`<article class="dining-history"><div class="panel-title"><h3>${esc(family?r.name:r.family_name)}</h3>${pill(r.status)}</div><p>关系：${esc(r.relationship)}</p><p>所属机构：${esc(r.institution)}</p><p>可协助饮食安排、记录及健康信息补充。</p>${family?`<button class="care-btn" data-family-switch="${r.profile_id}">为这位家人提供协助</button>`:''} <button class="care-btn secondary" data-family-revoke="${r.family_id}:${r.profile_id}">解除授权</button></article>`).join('')||'<p>暂无已关联家人。申请经本人同意后才可访问其信息。</p>'}</section>${family?'<section class="panel"><h2>申请关联家人</h2><p>填写家人在本系统的用户账号；申请会发送到对方右上角的消息中，由本人确认。</p><form id="familyInviteForm"><label>家人账号<input id="familyTarget" required maxlength="64" placeholder="填写本人使用的账号"></label><label>您与家人的关系<select id="familyRelation"><option>子女</option><option>配偶</option><option>兄弟姐妹</option><option>其他亲属</option></select></label><p>同意后将开放上述饮食服务权限，本人可随时解除授权。</p><button class="care-btn">发送授权申请</button></form></section>':''}<section class="panel"><a href="#/messages">查看消息与授权申请 →</a></section>`,'family');
 if($('#familyInviteForm'))$('#familyInviteForm').onsubmit=async e=>{e.preventDefault();const b=e.target.querySelector('button');b.disabled=true;try{await req('/family/invitations',{method:'POST',body:JSON.stringify({username:$('#familyTarget').value.trim(),relationship:$('#familyRelation').value})});toast('申请已发送，请等待家人确认');location.hash='#/messages'}catch(e){toast(e.message,true)}finally{b.disabled=false}};
 document.querySelectorAll('[data-family-revoke]').forEach((b,i)=>{
   b.closest('article').querySelector('p:last-of-type').textContent=({view:'日常关注 · 可查看饮食和档案',manage:'辅助管理 · 可安排计划、记录饮食和补充档案',order:'代为选餐 · 可辅助管理及订餐、修改和退餐'})[rows[i].level]||'已授权'
 })
 document.querySelectorAll('[data-family-switch]').forEach(b=>b.onclick=()=>{DINING.elder=Number(b.dataset.familySwitch);location.hash='#/home'});
 document.querySelectorAll('[data-family-revoke]').forEach(b=>b.onclick=async()=>{if(!confirm('解除后，家属将不能继续访问该家人的信息。确定解除？'))return;try{await req('/family/connections/'+b.dataset.familyRevoke.replace(':','/'),{method:'DELETE'});toast('授权已解除');await diningRoute()}catch(e){toast(e.message,true)}});
}
async function familyMessages(){
  const rows=await req('/family/messages')
  const messages=rows.map(r=>`<article class="dining-history">
    <div class="panel-title"><h2>${r.can_decide?'家属授权申请':'家人关联消息'}</h2>${pill({pending:'待本人确认',configured:'已关联',approved:'已同意',rejected:'已拒绝',revoked:'已解除'}[r.status]||r.status)}</div>
    <p>${esc(r.family_name)} 申请以“${esc(r.relationship)}”身份关联 ${esc(r.name)}。</p>
    <p class="muted">${esc(r.created_at.replace('T',' ').slice(0,16))}</p>
    ${r.can_decide?`<p>日常关注可查看档案和饮食。辅助管理还可安排计划、记录饮食、申请机构绑定、设置模式和补充禁忌。代为选餐还可设置助餐、订餐、改餐及退餐。</p>
      <label>允许家人做什么<select><option value="view">日常关注</option><option value="manage">辅助管理</option><option value="order">代为选餐</option></select></label>
      <button class="care-btn" data-family-decide="${r.id}" data-agree="true">同意授权</button>
      <button class="care-btn secondary" data-family-decide="${r.id}" data-agree="false">拒绝申请</button>`:''}
    </article>`).join('')
  diningLayout(`${titleBlock('MESSAGES','消息与授权','请核对申请人的身份和关系。')}<section class="panel">${messages||'<h2>暂无授权消息</h2>'}</section><a href="#/family" class="care-btn secondary">查看关联与授权</a>`,'messages')
  document.querySelectorAll('[data-family-decide]').forEach(b=>b.onclick=async()=>{
    const select=b.closest('article').querySelector('select')
    const approve=b.dataset.agree==='true'
    if(approve&&!confirm('确认授权该家人进行'+select.selectedOptions[0].text+'？'))return
    b.disabled=true
    try{
      await req('/family/invitations/'+b.dataset.familyDecide,{method:'PUT',body:JSON.stringify({approve,level:select.value})})
      toast(approve?'已同意授权':'已拒绝申请')
      await diningRoute()
    }catch(e){toast(e.message,true)}finally{b.disabled=false}
  })
}

async function familyMy(){diningLayout(`${titleBlock('MY FAMILY CARE','我的','查看关联家人和个人设置。')}<section class="profile-banner"><span class="profile-avatar">${esc(S.user.real_name.slice(-1))}</span><div><h2>${esc(S.user.real_name)}</h2><p>家属账号 · 仅访问已获授权的家人</p></div></section><section class="panel"><h2>使用设置</h2><p>右上角可切换大字模式。</p><button class="care-btn secondary" id="familyLogout">退出登录</button></section>`,'me');$('#familyLogout').onclick=()=>{logout();DINING.elder=null;diningRoute()}}

async function libraryActions(type,id){
 const marks=await req('/library/marks');const box=document.createElement('div');box.className='family-actions library-mark-actions';
 ['favorite','like'].forEach(kind=>{let on=marks.some(m=>m.target_type===type&&String(m.id)===String(id)&&m.mark_kind===kind);const b=document.createElement('button');b.className='care-btn secondary';const update=()=>{b.textContent=kind==='favorite'?(on?'★ 已收藏':'☆ 收藏'):(on?'♥ 已点赞':'♡ 点赞');b.setAttribute('aria-pressed',String(on))};update();b.onclick=async()=>{b.disabled=true;try{await req(`/library/marks/${kind}/${type}/${id}`,{method:'PUT',body:JSON.stringify({enabled:!on})});on=!on;update()}catch(e){toast(e.message,true)}finally{b.disabled=false}};box.append(b)});
 const readingActions=document.querySelector('#careModal #librarySpeak')?.parentElement;
 if(readingActions){readingActions.classList.add('library-detail-actions');while(box.firstChild)readingActions.append(box.firstChild);return}
 document.querySelector('#careModal .modal-card, #careModal .care-modal-card')?.append(box);
 if(!box.isConnected)document.querySelector('#careModal')?.firstElementChild?.append(box);
}
async function libraryDish(id){
  try{
    const d=await req('/dishes/'+id)
    modal(`<h2>${esc(d.name)}</h2>
      ${d.image?`<img src="${esc(d.image)}" alt="${esc(d.name)}" style="width:100%;height:180px;object-fit:cover;border-radius:8px">`:''}
      <p>${esc(CAT_CN[d.category]||d.category)} · 质地等级 ${esc(d.texture_level||'待确认')}</p>
      ${d.ingredients?`<p>食材 · ${esc(d.ingredients)}</p>`:''}
      <p>每份能量 ${d.nutrition?.energy_kcal??'—'} 千卡 · 蛋白质 ${d.nutrition?.protein_g??'—'} 克</p>
      <p>过敏原 · ${esc(d.allergens.map(a=>ALG_CN[a.code]||a.code).join('、')||'未列出')}${d.allergen_checked?'':'（待核验）'}</p>
      ${d.method?`<h3>做法</h3><p>${esc(d.method)}</p>`:''}`)
    await libraryActions('dish',String(id))
  }catch(e){toast(e.message,true)}
}
async function libraryArticle(id){try{const rows=await req('/library/articles'),a=rows.find(a=>a.id===id);if(!a)return;modal(`<div class="eyebrow">${a.kind==='lesson'?'饮食小课堂':'饮食知识'}</div><h2>${esc(a.title)}</h2>${a.body.map(t=>`<p>${esc(t)}</p>`).join('')}<p class="muted">${esc(a.source)}</p>${a.url?`<a href="${esc(a.url)}" target="_blank" rel="noopener noreferrer">查看来源 ↗</a><p class="care-note">一般饮食知识，个人饮食限制以专业确认的档案为准。</p>`:''}<div class="family-actions"><button class="care-btn secondary" id="librarySpeak">▷ 朗读</button><button class="text-btn" id="libraryStop">停止</button></div>`);$('#librarySpeak').onclick=()=>{if(!window.speechSynthesis)return toast('当前浏览器不支持朗读',true);speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(a.title+'。'+a.body.join('。'));u.lang='zh-CN';u.rate=.85;speechSynthesis.speak(u)};$('#libraryStop').onclick=()=>window.speechSynthesis?.cancel();await libraryActions('article',id)}catch(e){toast(e.message,true)}}
async function libraryPage(page){const saved=['favorites','likes'].includes(page),kind=page==='favorites'?'favorite':'like';const data=await req(saved?'/library/marks?kind='+kind:'/library/articles');const rows=saved?data:data.filter(a=>a.kind===(page==='lessons'?'lesson':'knowledge'));const title={favorites:'我的收藏',likes:'我的点赞',lessons:'小课堂',knowledge:'饮食知识'}[page];diningLayout(`${titleBlock('DAILY READING',title,saved?'保存自己喜欢的菜谱与内容。':'读一读，也可以点开朗读。')}<div class="personal-recipe-grid">${rows.map(a=>`<section class="panel"><span class="care-tag">${a.target_type==='dish'?'菜谱':a.kind==='lesson'?'小课堂':'饮食知识'}</span><h2>${esc(a.title)}</h2><p class="muted">${esc(a.summary)}</p><button class="care-btn secondary" data-library-open="${esc(a.id)}" data-library-type="${a.target_type||'article'}">查看详情</button>${saved?` <button class="text-btn" data-library-remove="${esc(a.id)}" data-library-type="${a.target_type}">取消${kind==='favorite'?'收藏':'点赞'}</button>`:''}</section>`).join('')||`<section class="panel"><h2>暂无${page==='favorites'?'收藏':'点赞'}</h2><p>在菜谱或内容详情中点击收藏、点赞，即可在这里查看。</p><a href="#/knowledge">去看看饮食知识 →</a></section>`}</div>`,page);document.querySelectorAll('[data-library-open]').forEach(b=>b.onclick=()=>b.dataset.libraryType==='dish'?libraryDish(b.dataset.libraryOpen):libraryArticle(b.dataset.libraryOpen));document.querySelectorAll('[data-library-remove]').forEach(b=>b.onclick=async()=>{try{await req(`/library/marks/${kind}/${b.dataset.libraryType}/${b.dataset.libraryRemove}`,{method:'PUT',body:JSON.stringify({enabled:false})});await libraryPage(page)}catch(e){toast(e.message,true)}})}

async function libraryInlineMarks(){
 const targets=[...document.querySelectorAll('[data-detail], [data-library-open]')].map(b=>({button:b,type:b.hasAttribute('data-detail')?'dish':b.dataset.libraryType,id:b.dataset.detail||b.dataset.libraryOpen}));
 if(!targets.length)return;
 const groups=[];
 for(const t of targets){const card=t.button.closest('section.panel');if(!card||card.querySelector('.inline-mark-actions'))continue;const row=document.createElement('div');row.className='inline-mark-actions card-operation-row';const actionButtons=[...card.children].filter(el=>el.tagName==='BUTTON');if(actionButtons.length)actionButtons[0].before(row);else card.append(row);actionButtons.forEach(button=>row.append(button));groups.push({...t,row});}
 try{const marks=await req('/library/marks');for(const t of groups){if(!t.row.isConnected)continue;for(const kind of ['like','favorite']){const b=document.createElement('button');b.type='button';b.className='inline-mark-button';b.dataset.markKey=[kind,t.type,t.id].join(':');let on=marks.some(m=>m.mark_kind===kind&&m.target_type===t.type&&String(m.id)===String(t.id));const update=()=>{b.textContent=kind==='like'?(on?'♥ 已点赞':'♡ 点赞'):(on?'★ 已收藏':'☆ 收藏');b.classList.toggle('selected',on);b.setAttribute('aria-pressed',String(on))};update();b.onclick=async()=>{b.disabled=true;try{await req(`/library/marks/${kind}/${t.type}/${t.id}`,{method:'PUT',body:JSON.stringify({enabled:!on})});on=!on;update();toast(on?(kind==='like'?'已点赞':'已收藏'):(kind==='like'?'已取消点赞':'已取消收藏'))}catch(e){toast(e.message,true)}finally{b.disabled=false}};t.row.append(b)}}}catch(e){for(const t of groups)if(t.row.isConnected)t.row.innerHTML='<span class="muted">点赞与收藏暂时无法加载，请刷新重试。</span>'}
}

async function nutritionUserPage(){try{const own=S.user.elder_id===DINING.elder;const [directory,services]=await Promise.all([req('/nutrition/directory'),req('/nutrition/services/'+DINING.elder)]);const choices=[...directory,...services.items.filter(s=>s.status==='active'&&!directory.some(d=>d.id===s.id)).map(s=>({id:s.id,name:s.name,bio:'当前服务暂停，可解除已有授权。',unavailable:true}))];diningLayout(`${titleBlock('PROFESSIONAL SUPPORT','营养师服务',services.bound?'由所属养老院确认负责的营养师。':'基础膳食推荐无需绑定营养师，专业服务可按需授权。')}<a class="care-btn secondary subpage-back" href="#/me">← 返回我的</a>${services.bound?`<section class="panel"><h2>所属养老院营养师</h2>${services.items.map(s=>`<p>${esc(s.name)} ${pill('本院负责营养师')}</p>`).join('')||'<p>所属养老院暂未确认营养师，机构可在后台处理关联申请。</p>'}</section>`:`<section class="panel"><h2>选择营养师</h2><p>同意后，营养师可查看您的饮食档案，维护营养目标和限制，核实健康补充并评估餐食；可随时在此解除。</p>${!own?'<p class="care-note">家属可以查看服务关系，确认或解除授权请由本人登录完成。</p>':''}</section><div class="personal-recipe-grid">${choices.map(d=>{const active=services.items.some(s=>s.id===d.id&&s.status==='active');return `<section class="panel"><div class="panel-title"><h2>${esc(d.name)}</h2>${pill(d.unavailable?'服务暂停':active?'服务中':'资质已审核')}</div><p>${esc(d.bio||'提供专业饮食指导')}</p>${own?`<button class="care-btn ${active?'secondary':''}" data-nutrition-consent="${d.id}" data-agree="${!active}">${active?'解除服务授权':'确认授权服务'}</button>`:''}</section>`}).join('')||'<section class="panel"><h2>暂无可选择营养师</h2><p>已通过资质审核的营养师会显示在这里。</p></section>'}</div>`}`,'nutrition-services');document.querySelectorAll('[data-nutrition-consent]').forEach(b=>b.onclick=async()=>{const agree=b.dataset.agree==='true';if(!confirm(agree?'确认授权此营养师查看饮食档案并提供专业服务？':'解除后，该营养师将无法继续访问您的饮食档案。确认解除？'))return;try{await req(`/nutrition/services/${DINING.elder}/${b.dataset.nutritionConsent}`,{method:'PUT',body:JSON.stringify({agree})});toast(agree?'专业服务已授权':'服务授权已解除');await nutritionUserPage()}catch(e){toast(e.message,true)}})}catch(e){toast(e.message,true)}}


let run=0,current,recordKey,calendarDay='',scene=''
const family=S.user.roles.includes('family')
const pages={plans:personalPlans,
  orders:diningOrders,service:diningService,health:diningHealth,
  institutions:institutionDirectory,'nutrition-services':nutritionUserPage,
  family:familyCenter,messages:familyMessages,me:family?familyMy:personalProfile}
for(const page of ['favorites','likes','lessons','knowledge'])pages[page]=()=>libraryPage(page)
function diningLayout(html){
  $app.innerHTML=html
  libraryInlineMarks()
  for(const label of $app.querySelectorAll('.dining-dish')){
    const id=label.querySelector('input[name=dish]')?.value
    if(!id)continue
    const b=document.createElement('button')
    b.type='button'
    b.textContent='详情'
    b.onclick=e=>{e.preventDefault();libraryDish(id)}
    label.append(b)
  }
}
async function overview(s){
  const id=s.id,day=s.day
  PERSONAL.day=DINING.date=day
  PERSONAL.meal=s.askMeal
  s.serviceHome=s.page==='home'&&s.senior&&!s.bound&&DINING.context.active&&localStorage.getItem('cook:'+id)!=='yes'
  const [plans,orders,records,ideas,intake]=await Promise.all([
    req(`/personal/plans/${id}?plan_date=${day}`),
    req(`/dining/orders/${id}?menu_date=${day}`),
    req(`/personal/records/${id}?record_date=${day}`),
    s.bound||s.page==='menu'||s.serviceHome?req(`/dining/menus/${id}?menu_date=${day}`):
      req(`/personal/recommendations/${id}?plan_date=${day}&meal_type=${s.askMeal}`),
    day<=s.today&&!['menu','recipes'].includes(s.page)?req(`/personal/intake/${id}?day=${day}`):null
  ])
  s.intake=intake
  s.menus=ideas.meals||[]
  const available=m=>m.open&&m.items.length
  let suggestion=ideas.meals?ideas.meals.find(m=>available(m)&&m.meal_type===s.askMeal)||ideas.meals.find(available):ideas
  s.featureDay=day
  if(s.page==='home'&&!s.senior&&s.bound&&!suggestion&&!ideas.message&&ideas.context.active){
    const next=new Date(day+'T12:00:00')
    for(let i=1;i<=7;i++){
      next.setDate(next.getDate()+1)
      const date=[next.getFullYear(),String(next.getMonth()+1).padStart(2,'0'),String(next.getDate()).padStart(2,'0')].join('-')
      const future=await req(`/dining/menus/${id}?menu_date=${date}`)
      suggestion=['breakfast','lunch','dinner'].map(key=>future.meals.find(m=>m.meal_type===key&&available(m))).find(Boolean)
      if(suggestion){s.featureDay=date;break}
    }
  }
  s.catalog=suggestion?.items||[]
  s.focus=suggestion?.meal_type||s.askMeal
  s.constraints=ideas.constraints
  s.warning=ideas.message?.includes('待核实')||ideas.message?.includes('待审核')?ideas.message:''
  s.categories={...CAT_CN}
  s.excluded=suggestion?.excluded||[]
  s.mealLabel=MEAL_CN[suggestion?.meal_type||s.askMeal]
  s.choices=suggestion?.items.slice(0,3).map(x=>x.name)||[]
  s.hint=s.warning||(s.bound?'本日暂无可订餐食':'暂无合适的菜谱')
  const names=x=>x?.items.map(i=>(i.eligible===false?'需重新核对：':'')+(i.dish?.name||i.name)).join('、')
  s.rows=s.meals.map(([key,label])=>{
    const order=orders.find(x=>x.meal_type===key&&x.status!=='cancelled')
    return {key,label,order:names(order),status:STATUS_CN[order?.fulfillment?.status]||'已提交',
      ordered:order,planned:plans.find(x=>x.meal_type===key),actual:records.find(x=>x.meal_type===key),
      plan:names(plans.find(x=>x.meal_type===key)),record:names(records.find(x=>x.meal_type===key))}
  })
  if(s.senior&&s.page==='home'&&!s.warning){
    const served=s.bound||s.serviceHome
    if(s.rows.every(r=>r.order||r.plan||r.actual)||served&&!s.menus.some(available)){
      try{
        const tomorrow=dateKey(1)
        const [orders,plans,menu]=await Promise.all([
          req(`/dining/orders/${id}?menu_date=${tomorrow}`),
          req(`/personal/plans/${id}?plan_date=${tomorrow}`),
          served?req(`/dining/menus/${id}?menu_date=${tomorrow}`):null
        ])
        const arranged=s.meals.map(([key,label])=>{
          const order=orders.find(o=>o.meal_type===key&&o.status!=='cancelled')
          const plan=plans.find(p=>p.meal_type===key)
          return {key,label,text:order?'已订 '+names(order):plan?'已计划 '+names(plan):''}
        })
        const pending=arranged.find(r=>!r.text&&(!served||menu.meals.some(m=>m.meal_type===r.key&&available(m))))
        const pick=pending&&(served?menu.meals.find(m=>m.meal_type===pending.key):
          await req(`/personal/recommendations/${id}?plan_date=${tomorrow}&meal_type=${pending.key}`))
        s.tomorrow={arranged:arranged.filter(r=>r.text),key:pending?.key,label:pending?.label,
          suggestion:pick?.items?.[0]?.name}
      }catch{/* Tomorrow's preview must not block today's orders. */}
    }
  }
}
async function diningRoute(){
  const asking=location.hash==='#/ask'
  if(asking){
    history.replaceState(history.state,'','#/'+(current?.page||'home'))
    if(current?.id)return openAssistant()
  }
  const version=++run
  stopSpeech()
  $('#careModal')?.remove()
  $app.replaceChildren()
  const name=S.user.real_name
  let page=location.hash.slice(2)||'home'
  if(!Object.hasOwn(pages,page)&&!['home','calendar','food','well','ask','menu','recipes','records','all','wishes','care'].includes(page))page='home'
  try{
    const [people,categories,messages]=await Promise.all([req('/dining/people'),req('/governance/categories'),req('/family/messages')])
    if(version!==run)return
    for(const c of categories)if(c.kind==='dish'&&c.active)CAT_CN[c.code]=c.name
    DINING.people=people
    const person=people.find(p=>p.id===DINING.elder)||(!DINING.elder?people[0]:null)
    DINING.elder=person?.id||null
    DINING.context=person?.context||{bound:false}
    const {bound,institution_name}=DINING.context
    const food=[['calendar','三餐日历'],...(bound?[['menu','院内选餐']]:[['recipes','分类菜谱'],['plans','膳食计划'],['service','送餐到家 · 社区就餐'],['menu','机构菜单']]),['orders','订餐订单'],['records','实际饮食记录']]
    const well=[['ask','问膳知 AI'],['knowledge','健康知识'],['lessons','饮食小课堂'],['health','健康档案 · 过敏与禁忌'],['nutrition-services','营养师服务']]
    const links={food,well,me:[['institutions','机构查询与绑定'],['favorites','我的收藏'],['likes','我的点赞'],['messages','消息与授权']],family:family?[['food','为家人安排饮食'],['records','协助记录饮食'],['health','补充过敏与禁忌']]:[['messages','消息与授权']]}
    links.family.push(['care','关怀留言'])
    if(bound)links.family.push(['wishes','我的心愿'])
    links.all=[...food,...well,...links.me,['family','家人协助'],...links.family.filter(([id])=>['care','wishes'].includes(id))]
    const section=Object.hasOwn(links,page)?page:Object.keys(links).find(k=>links[k].some(x=>x[0]===page))||'home'
    if(page==='home'||!calendarDay)calendarDay=dateKey()
    if(page==='recipes'&&bound)page='menu'
    if(page==='calendar'||page==='home')DINING.date=PERSONAL.day=calendarDay
    if(page==='plans')calendarDay=DINING.date=PERSONAL.day
    if(page==='orders')calendarDay=PERSONAL.day=DINING.date
    const s={name,page,people,id:DINING.elder,bound,family,institution:institution_name,section,links:links[page],
      pending:messages.filter(m=>m.can_decide).length,meals:Object.entries(MEAL_CN),day:dateKey(),
      greeting:greet(),askDay:dateKey(),askMeal:new Date().getHours()<9?'breakfast':new Date().getHours()<14?'lunch':'dinner'}
    if(!person&&!['family','messages','me'].includes(page)){
      location.hash='#/family'
      return
    }
    s.today=dateKey()
    s.senior=!family&&person?.display==='senior'
    s.owner=S.user.id||S.user.username||name
    s.manual=scene==='manual'
    if(s.manual)scene=''
    if(page!=='home'){
      s.day=page==='menu'?DINING.date:page==='calendar'?calendarDay:PERSONAL.day
      s.askDay=s.day
      s.askMeal=PERSONAL.meal
    }
    s.activeRecord=recordKey
    recordKey=null
    if(['home','calendar','recipes','menu','records'].includes(page))await overview(s)
    if(page==='lessons')s.videos=await req('/api/account/classroom')
    if(version!==run)return
    current=s
    update(s)
    if(asking)openAssistant()
    if(Object.hasOwn(pages,page))await pages[page]()
    if(page==='orders'&&s.bound){
      const orders=await req(`/dining/orders/${s.id}?menu_date=${s.day}`)
      const special=orders.filter(o=>o.care_meal&&o.status!=='cancelled')
      const note=document.createElement('section')
      note.className='panel'
      note.innerHTML='<h2>护理安排与特殊配餐</h2>'+(special.map(o=>`<p>${MEAL_CN[o.meal_type]} · ${esc(o.care_meal)} · ${o.hold?'已暂停':o.special?'特殊餐':'护理协助'}</p>`).join('')||'<p>当天暂无护理配餐安排</p>')
      $app.prepend(note)
      for(const order of special)if(order.hold||order.special)$(`[data-cancel="${order.id}"]`)?.remove()
    }
    if(pendingHealthNote&&version===run){
      if(page==='health'&&pendingHealthNote.id===s.id&&$('#healthNote')){
        const field=$('#healthNote')
        field.value=pendingHealthNote.text
        field.focus()
        field.scrollIntoView({block:'center'})
      }
      pendingHealthNote=null
    }
    if(page==='health'&&$('#healthForm'))$('#healthForm').addEventListener('submit',event=>{
      if(!confirm('确认将过敏和禁忌信息提交给专业人员核实？')){
        event.preventDefault()
        event.stopImmediatePropagation()
      }
    },true)
    if(page==='service'&&$('#serviceForm'))$('#serviceForm').addEventListener('submit',()=>{
      localStorage.setItem('cook:'+s.id,'no')
    },true)
    if(page==='service'&&scene&&version===run&&$('#serviceMode')){
      const institution=$('#serviceInstitution')
      for(const option of Array.from(institution.options)){
        if(Array.from($('#serviceMode').options).some(o=>o.value===scene))break
        institution.value=option.value
        institution.onchange()
      }
      if(Array.from($('#serviceMode').options).some(o=>o.value===scene)){
        $('#serviceMode').value=scene
        $('#serviceMode').onchange()
      }else toast('当前没有提供此服务的机构',true)
      scene=''
    }
  }catch(e){
    if(version===run){
      if(current?.senior&&current.page===page&&current.id===DINING.elder&&e instanceof TypeError){
        toast('网络连接中断，保留当前页面，请联网后刷新',true)
      }else update({name,people:[],page,failure:e.message})
    }
  }
}
window.addEventListener('hashchange',diningRoute)
const refreshProgress=()=>{
  if(!document.hidden&&!$('#careModal')&&!$('.assistant-panel')&&!$('dialog[open]')&&!$('[data-editing=true]')&&['home','orders'].includes(current?.page)
    &&(location.hash.slice(2)||'home')===current.page)diningRoute()
}
window.addEventListener('focus',refreshProgress)
setInterval(refreshProgress,45000)
return {
  refresh:diningRoute,
  read:req,
  draftHealth(id,text){
    pendingHealthNote={id,text}
    this.go('health')
  },
  async write(path,body,method='PUT'){
    return req(path,{method,body:JSON.stringify(body)})
  },
  dish:libraryDish,
  go(page,day,meal,mode=''){
    if(day)calendarDay=PERSONAL.day=DINING.date=day
    if(meal)PERSONAL.meal=meal
    scene=mode
    recordKey=page==='records'?meal:null
    if(location.hash==='#/'+page)return diningRoute()
    location.hash='#/'+page
  },
  switchPerson(id){
    DINING.elder=id
    update({people:[]})
    if(location.hash==='#/home')diningRoute()
    else location.hash='#/home'
  },
  meal(key,arranged){
    PERSONAL.meal=key
    if(arranged)recordKey=key
    location.hash=arranged?'#/records':DINING.context.bound?'#/menu':'#/recipes'
  },
  toast,
  article:libraryArticle,
  assistant:{
    history:ctx=>req('/api/account/ask/'+ctx.resident),
    send:(ctx,message)=>req('/api/account/ask/'+ctx.resident,{method:'POST',body:JSON.stringify({message,day:ctx.date,meal:ctx.meal})}),
    clear:ctx=>req('/api/account/ask/'+ctx.resident,{method:'DELETE'})
  }
}
}
