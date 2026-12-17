import datetime as dt
import hashlib
import hmac
import secrets
import time
import json
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..db import get_db
from ..deps import get_current_user, require_roles
from ..models import (User, ElderlyProfile, Menu, MealType, MenuStatus, MealOrder, OrderStatus,
                      AuditLog, DictItem, UserAllergen, UserRestriction, Severity, RestrictionSource)
from ..dining_models import (DiningInstitution, DiningBinding, DiningPreference, DiningOffer,
                            DiningOrder, FamilyLink, HealthSubmission)
from ..services.dining import ensure_person, context
from ..services.serialize import dish_dict
from ..services.restrictions import compile_for, filter_menu
from .orders import OrderIn, _submit_core, _order_dict
from ..models import SourceType
from ...domain import slot_serve

router = APIRouter(prefix='/dining', tags=['居家与机构供餐'])
admin = require_roles('admin')
professional = require_roles('nurse', 'admin', 'dietitian')
staff = require_roles('caterer', 'admin')

class FamilyAccountIn(BaseModel):
    username:str=Field(min_length=3,max_length=64,pattern=r'^[a-zA-Z0-9_]+$')
    real_name:str=Field(min_length=1,max_length=64)
    password:str=Field(min_length=8,max_length=128)

@router.post('/family-accounts')
def family_account(body:FamilyAccountIn,db:Session=Depends(get_db),user:User=Depends(admin)):
    from ..models import Role
    from ..security import hash_password
    if db.scalar(select(User).where(User.username==body.username)):raise HTTPException(409,'账号已存在')
    role=db.scalar(select(Role).where(Role.code=='family'))
    row=User(username=body.username,real_name=body.real_name,password_hash=hash_password(body.password),roles=[role]);db.add(row);db.flush()
    audit(db,user,'family.account',row.id,{'username':row.username});db.commit();return {'id':row.id}

@router.get('/family-links')
def list_family_links(db:Session=Depends(get_db),user:User=Depends(admin)):
    return [{'user_id':x.user_id,'elder_id':x.elder_id,'username':db.get(User,x.user_id).username,'elder_name':db.get(ElderlyProfile,x.elder_id).user.real_name} for x in db.scalars(select(FamilyLink)).all()]

def audit(db, user, action, target, data):
    db.add(AuditLog(operator_id=user.id, action=action, target_type='dining', target_id=target, after_data=data))

class InstitutionIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    address: str = Field(min_length=3, max_length=250)
    delivery: bool = False
    community: bool = False
    active: bool = True

@router.get('/institutions')
def institutions(db: Session=Depends(get_db), user: User=Depends(get_current_user)):
    from ..supplier_models import SupplierAccount
    accounts={a.institution_id:a for a in db.scalars(select(SupplierAccount).where(SupplierAccount.status=='approved'))}
    return [{'contact':accounts[i.id].contact if i.id in accounts else '', 'hours':accounts[i.id].hours if i.id in accounts else '', 'delivery_area':accounts[i.id].delivery_area if i.id in accounts else '', 'id': i.id, 'name': i.name, 'address': i.address, 'delivery': i.delivery,
             'community': i.community, 'active': i.active} for i in db.scalars(select(DiningInstitution)).all()]

@router.post('/institutions')
def add_institution(body: InstitutionIn, db: Session=Depends(get_db), user: User=Depends(admin)):
    row = DiningInstitution(**body.model_dump()); db.add(row); db.flush()
    audit(db,user,'institution.create',row.id,body.model_dump()); db.commit()
    return {'id': row.id}

@router.put('/institutions/{institution_id}')
def edit_institution(institution_id: int, body: InstitutionIn, db: Session=Depends(get_db), user: User=Depends(admin)):
    row=db.get(DiningInstitution,institution_id)
    if not row: raise HTTPException(404,'机构不存在')
    for k,v in body.model_dump().items(): setattr(row,k,v)
    from ..supplier_models import SupplierAccount
    a=db.scalar(select(SupplierAccount).where(SupplierAccount.institution_id==institution_id))
    if a:
        a.name=row.name;a.address=row.address;a.delivery=row.delivery;a.community=row.community
    audit(db,user,'institution.update',row.id,body.model_dump()); db.commit(); return {'ok':True}

class BindingIn(BaseModel):
    institution_id: int | None = None

@router.put('/bindings/{elder_id}')
def bind_institution(elder_id:int, body:BindingIn, db:Session=Depends(get_db), user:User=Depends(admin)):
    if not db.get(ElderlyProfile,elder_id): raise HTTPException(404,'用户档案不存在')
    old=db.get(DiningBinding,elder_id)
    if body.institution_id:
        inst=db.get(DiningInstitution,body.institution_id)
        if not inst or not inst.active: raise HTTPException(400,'机构不可用')
        from ..institution_models import InstitutionDirectory
        meta = db.get(InstitutionDirectory, inst.id)
        if not meta or meta.kind != 'nursing_home' or not meta.binding_open:
            raise HTTPException(400, '请选择已登记且开放入住绑定的养老机构')
        if old: old.institution_id=inst.id
        else: db.add(DiningBinding(elder_id=elder_id,institution_id=inst.id))
    elif old: db.delete(old)
    pref=db.get(DiningPreference,elder_id)
    if pref: db.delete(pref)
    audit(db,user,'institution.bind',elder_id,body.model_dump());db.commit();return context(db,elder_id)

class FamilyIn(BaseModel):
    family_username: str
    elder_id: int

@router.post('/family-links')
def link_family(body:FamilyIn, db:Session=Depends(get_db), user:User=Depends(admin)):
    family=db.scalar(select(User).where(User.username==body.family_username))
    if not family or 'family' not in {r.code for r in family.roles}: raise HTTPException(400,'请输入有效家属账号')
    if not db.get(ElderlyProfile,body.elder_id): raise HTTPException(404,'用户档案不存在')
    if not db.get(FamilyLink,(family.id,body.elder_id)): db.add(FamilyLink(user_id=family.id,elder_id=body.elder_id))
    audit(db,user,'family.bind',body.elder_id,{'family_id':family.id});db.commit();return {'ok':True}

@router.delete('/family-links/{family_id}/{elder_id}')
def unlink_family(family_id:int,elder_id:int,db:Session=Depends(get_db),user:User=Depends(admin)):
    row=db.get(FamilyLink,(family_id,elder_id))
    if not row:raise HTTPException(404,'绑定不存在')
    db.delete(row);audit(db,user,'family.unbind',elder_id,{'family_id':family_id});db.commit();return {'ok':True}

@router.get('/people')
def people(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    roles={r.code for r in user.roles}
    elders=db.scalars(select(ElderlyProfile)).all()
    ids={x.elder_id for x in db.scalars(select(FamilyLink).where(FamilyLink.user_id==user.id)).all()} if 'family' in roles else set()
    if 'dietitian' in roles:
        from ..services.nutrition import allowed_profile_ids
        ids |= allowed_profile_ids(db,user.id)
    if not roles & {'admin','nurse'}:
        elders=[e for e in elders if e.id in ids or (user.elder and e.id==user.elder.id)]
    from ..dining_models import DisplayPreference
    from ..services.dining import scope
    from ..supplier_models import SupplierAccount
    out=[]
    for e in elders:
        ctx=context(db,e.id)
        provider=db.scalar(select(SupplierAccount).filter_by(institution_id=ctx['institution_id'],status='approved')) if ctx['institution_id'] else None
        pref=db.get(DisplayPreference,e.id)
        pending=db.scalar(select(HealthSubmission.id).filter_by(elder_id=e.id,status='pending'))
        targets={k:getattr(e.health,'target_'+k,None) for k in ('energy_kcal','protein_g','sodium_mg')}
        out.append(dict(id=e.id,name=e.user.real_name,context=ctx,targets=targets,
                        display=pref.mode if pref else None,review=bool(pending),
                        access=scope(db,user.id,e.id) if 'family' in roles else 'order',
                        hours=provider.hours if provider else '',restaurant=provider.contact if provider else ''))
    return out

@router.get('/context/{elder_id}')
def get_context(elder_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    ensure_person(db,user,elder_id);return context(db,elder_id)

@router.get('/profile/{elder_id}')
def profile(elder_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from ..services.serialize import elder_detail
    ensure_person(db,user,elder_id)
    row=db.get(ElderlyProfile,elder_id)
    if not row:raise HTTPException(404,'用户档案不存在')
    return elder_detail(row)

class PreferenceIn(BaseModel):
    institution_id:int
    mode:Literal['delivery','community']
    address:str=Field(default='',max_length=250)
    contact:str=Field(default='',max_length=80)

@router.put('/preferences/{elder_id}')
def preference(elder_id:int,body:PreferenceIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    ensure_person(db,user,elder_id,'order')
    if db.get(DiningBinding,elder_id):raise HTTPException(409,'已绑定养老院，只能使用院内选餐；绑定关系由管理员维护')
    inst=db.get(DiningInstitution,body.institution_id)
    if not inst or not inst.active or not getattr(inst,body.mode):raise HTTPException(400,'该机构不支持所选就餐方式')
    if body.mode=='delivery' and (not body.address.strip() or not body.contact.strip()):raise HTTPException(400,'送餐需填写收餐地址和联系人')
    row=db.get(DiningPreference,elder_id)
    if not row:row=DiningPreference(elder_id=elder_id);db.add(row)
    for k,v in body.model_dump().items():setattr(row,k,v.strip() if isinstance(v,str) else v)
    audit(db,user,'dining.preference',elder_id,{'mode':body.mode,'institution_id':inst.id});db.commit();return context(db,elder_id)

@router.get('/menus/{elder_id}')
def menus(elder_id:int,menu_date:dt.date,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    ensure_person(db,user,elder_id);ctx=context(db,elder_id)
    if not ctx['active']:return {'context':ctx,'meals':[]}
    ms=db.scalars(select(Menu).join(DiningOffer,DiningOffer.menu_id==Menu.id).where(
        DiningOffer.institution_id==ctx['institution_id'],DiningOffer.active==True,
        Menu.menu_date==menu_date)).all()
    constraints=compile_for(db,elder_id);result=[]
    from .personal import unknown_risk
    if unknown_risk(db,elder_id):
        return dict(context=ctx,meals=[],constraints=constraints.summary(),message="健康补充说明待审核，暂缓选餐")
    from ..services.supplier import effective_menu
    for m in ms:
        m=effective_menu(db,m,ctx["institution_id"])
        if m.status==MenuStatus.draft:continue
        candidates=[i.dish for i in m.items if not i.removed_at and (i.remain is None or i.remain>0)]
        allowed,excluded=filter_menu(candidates,constraints)
        from ..services.ranker import rank
        from .recommend import _reasons
        ranked,meta=rank(db,db.get(ElderlyProfile,elder_id),allowed,constraints,menu_date,m.meal_type.value,top_k=max(1,len(allowed))) if allowed else ([],{})
        reasons = {r['dish'].id: [text.replace('老人','用户') for text in
                   _reasons(r, constraints, meta, meta['weights'])[:2]] or ['已按档案筛选，综合排序靠前']
                   for r in ranked[:3]}
        recommended_ids={r['dish'].id for r in ranked[:3]}
        ordered=[r['dish'] for r in ranked]
        ranked_ids={d.id for d in ordered}
        ordered.extend(d for d in allowed if d.id not in ranked_ids)
        result.append({'id':m.id,'meal_type':m.meal_type.value,'date':m.menu_date.isoformat(),
            'deadline':m.deadline_at.isoformat(),'open':m.status==MenuStatus.published and not m.locked_at and m.deadline_at>dt.datetime.now(),
            'items':[dict(dish_dict(d),recommended=d.id in recommended_ids,reasons=reasons.get(d.id,[]),remaining=next((i.remain for i in m.items if i.dish_id==d.id),None)) for d in ordered],
            'excluded':[{'name':x['dish'].name,'reasons':x['reasons']} for x in excluded]})
    return {'context':ctx,'meals':result,'constraints':constraints.summary()}

@router.post('/orders/{elder_id}')
def submit(elder_id:int,body:OrderIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from ..services.care import lock
    lock(db)
    ensure_person(db,user,elder_id,'order')
    elder=db.get(ElderlyProfile,elder_id)
    if not elder:raise HTTPException(404,'用户档案不存在')
    source=SourceType.self_ if elder.user_id==user.id else SourceType.nurse
    return _submit_core(db,elder,body,user,source)

@router.get('/orders/{elder_id}')
def my_orders(elder_id:int,menu_date:dt.date,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    ensure_person(db,user,elder_id)
    rows=db.scalars(select(MealOrder).where(MealOrder.elder_id==elder_id,MealOrder.menu_date==menu_date)).all()
    out=[]
    for o in rows:
        x=_order_dict(o);f=db.get(DiningOrder,o.id)
        x['serve_at']=slot_serve(o.menu_date,o.meal_type.value).isoformat()
        from ..services.care import CareMeal
        care=db.get(CareMeal,o.id)
        actor=db.get(User,o.submitted_by) if o.submitted_by else None
        if actor and 'family' in {r.code for r in actor.roles}:
            x['family_name']=actor.real_name
        x['special']=bool(care and care.details.get('special'))
        x['care_meal']=' · '.join([care.details['diet'],care.details['texture']]) if care else ''
        x['hold']=bool(care and care.hold)
        x['fulfillment']={'institution':f.institution_name,'mode':f.mode,'address':f.address,'contact':f.contact,'status':f.status} if f else None
        from ..supplier_models import SupplierOrderInfo
        info=db.get(SupplierOrderInfo,o.id)
        x['supplier_info']={'total':float(info.total),'items':info.items,'pickup_code':info.pickup_code} if info else None
        out.append(x)
    return out

@router.delete('/orders/{elder_id}/{order_id}')
def cancel(elder_id:int,order_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from ..services.care import lock
    lock(db)
    ensure_person(db,user,elder_id,'order');o=db.get(MealOrder,order_id)
    if not o or o.elder_id!=elder_id:raise HTTPException(404,'订单不存在')
    from ..services.care import CareMeal
    sheet=db.get(CareMeal,o.id)
    if sheet and (sheet.hold or sheet.details.get('special')):
        raise HTTPException(409,'特殊餐或暂停供餐请联系护理人员调整')
    m=db.scalar(select(Menu).where(Menu.menu_date==o.menu_date,Menu.meal_type==o.meal_type));f=db.get(DiningOrder,order_id)
    from ..services.supplier import effective_menu
    if m and f:m=effective_menu(db,m,f.institution_id)
    if not m or m.deadline_at<=dt.datetime.now() or m.status!=MenuStatus.published or m.locked_at or o.status==OrderStatus.locked or (f and f.status not in {'submitted','cancelled'}):raise HTTPException(409,'已截止或开始备餐，请联系工作人员调整')
    from ..services.supplier import release_stock
    release_stock(db,o.id)
    o.status=OrderStatus.cancelled
    if f:f.status='cancelled'
    audit(db,user,'dining.cancel',order_id,{});db.commit();return {'ok':True}

_review_key=secrets.token_bytes(32)

class MealReview(BaseModel):
    day: dt.date
    meal: MealType
    action: Literal['订餐','改餐','退餐']
    dishes: list[int] = Field(default_factory=list,max_length=5)
    revision: str = Field(default='',max_length=50)
    confirmation: str = Field(default='',max_length=90)


@router.post('/assistant/{elder_id}')
def review_meal(elder_id:int,body:MealReview,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    """Rebuild the exact review under the same write lock as the order operation."""
    from ..services.care import lock
    from ..services.combos import check_combo
    from ..services.dining import validate_order
    from .orders import _load_menu
    if body.confirmation:
        lock(db)
    ensure_person(db,user,elder_id,'order')
    elder=db.get(ElderlyProfile,elder_id)
    last=next((o for o in my_orders(elder_id,body.day,db,user) if o['meal_type']==body.meal.value),None)
    old=last if last and last['status']!='cancelled' else None
    if (old is None)!=(body.action=='订餐') or body.revision!=(old['revision'] if old else ''):
        raise HTTPException(409,'订单已变化，请核对最新安排')
    if old and (old['special'] or old['hold'] or old['status']=='locked' or
                (old['fulfillment'] or {}).get('status')!='submitted'):
        raise HTTPException(409,'本餐已经锁定、开始配餐或有特殊安排，请联系工作人员')
    menu=_load_menu(db,body.day,body.meal)
    if body.action=='退餐':
        from ..services.supplier import effective_menu
        menu=effective_menu(db,menu,db.get(DiningOrder,old['id']).institution_id)
        if menu.deadline_at<=dt.datetime.now() or menu.status!=MenuStatus.published or menu.locked_at:
            raise HTTPException(409,'已截止，请联系工作人员')
        rows=[i['dish'] for i in old['items']]
        total=(old['supplier_info'] or {}).get('total')
        place=old['fulfillment']
        limits=None
    else:
        ctx=validate_order(db,elder_id,menu)
        offers=menus(elder_id,body.day,db,user)
        offer=next((m for m in offers['meals'] if m['meal_type']==body.meal.value),None)
        if not offer or not offer['open']:
            raise HTTPException(409,offers.get('message') or '菜单未开放或已截止')
        pool={d['id']:d for d in offer['items']}
        if (not body.dishes or len(set(body.dishes))!=len(body.dishes) or
                any(i not in pool or pool[i].get('unit_price') is None for i in body.dishes)):
            raise HTTPException(409,'菜品、库存、价格或饮食限制有变化，请重新选餐')
        rows=[pool[i] for i in body.dishes]
        from ..models import Dish
        errors=check_combo([db.get(Dish,i) for i in body.dishes],body.meal.value)
        if errors:
            raise HTTPException(409,'，'.join(errors))
        total=sum(round(d['unit_price']*100) for d in rows)/100
        limits=offers['constraints']
        place=dict(institution=ctx['institution_name'],mode=ctx['mode'],contact=ctx['contact'],
                   address=ctx['community_address'] if ctx['mode']=='community' else ctx['address'])
    review=dict(action=body.action,day=body.day,meal=body.meal.value,name=elder.user.real_name,
                dishes=[d['name'] for d in rows],total=total,place=place,
                previous=[i['dish']['name'] for i in old['items']] if old else [],
                previous_total=(old['supplier_info'] or {}).get('total') if old else None,
                family=old.get('family_name') if old else None)
    expires=body.confirmation.partition('.')[0] if body.confirmation else str(int(time.time())+180)
    if not expires.isascii() or not expires.isdecimal() or int(expires)<=time.time():
        raise HTTPException(409,'核对已过期，请重新确认')
    snapshot=[expires,user.id,elder_id,review,body.revision,limits,last and last['revision'],
              [(d['id'],d.get('unit_price')) for d in rows],
              None if body.action=='退餐' else ctx['institution_id']]
    digest=expires+'.'+hmac.new(_review_key,json.dumps(snapshot,sort_keys=True,default=str).encode(),hashlib.sha256).hexdigest()
    if not body.confirmation:
        return dict(**review,confirmation=digest)
    if not hmac.compare_digest(digest.encode(),body.confirmation.encode()):
        raise HTTPException(409,'餐食、档案、费用或用餐信息已变，请重新核对')
    if body.action=='退餐':
        return cancel(elder_id,old['id'],db,user)
    order=OrderIn(menu_date=body.day,meal_type=body.meal,dish_ids=body.dishes,
                  expected_revision=body.revision,expected_institution=ctx['institution_id'],
                  expected_cents=round(total*100),remark=old['remark'] if old else None)
    return submit(elder_id,order,db,user)

@router.get('/fulfillment')
def fulfillment(menu_date:dt.date,db:Session=Depends(get_db),user:User=Depends(staff)):
    rows=db.execute(select(DiningOrder,MealOrder).join(MealOrder,MealOrder.id==DiningOrder.order_id).where(MealOrder.menu_date==menu_date,MealOrder.status!=OrderStatus.cancelled)).all()
    return [{'order_id':o.id,'elder':db.get(ElderlyProfile,o.elder_id).user.real_name,'meal':o.meal_type.value,'institution':f.institution_name,'mode':f.mode,'address':f.address,'contact':f.contact,'status':f.status,'dishes':[i.dish.name for i in o.items]} for f,o in rows]

class StatusIn(BaseModel):
    status:Literal['preparing','ready','delivering','completed']

@router.put('/fulfillment/{order_id}')
def update_fulfillment(order_id:int,body:StatusIn,db:Session=Depends(get_db),user:User=Depends(staff)):
    from ..services.care import lock
    lock(db)
    f=db.get(DiningOrder,order_id);o=db.get(MealOrder,order_id)
    if not f or not o or o.status==OrderStatus.cancelled:raise HTTPException(404,'有效供餐订单不存在')
    from ..services.care import guard
    guard(db,o,f,body.status)
    allowed={'submitted':{'preparing'},'preparing':{'ready'},'ready':{'delivering'} if f.mode=='delivery' else {'completed'},'delivering':{'completed'}}
    if body.status not in allowed.get(f.status,set()):raise HTTPException(409,'不允许跳过或回退供餐状态')
    f.status=body.status;audit(db,user,'dining.fulfillment',order_id,body.model_dump());db.commit();return {'ok':True}

class OfferIn(BaseModel):
    menu_id:int
    institution_id:int
    active:bool=True

@router.get('/offers')
def offers(db:Session=Depends(get_db),user:User=Depends(staff)):
    return [{'menu_id':x.menu_id,'institution_id':x.institution_id,'active':x.active} for x in db.scalars(select(DiningOffer)).all()]

@router.put('/offers')
def offer(body:OfferIn,db:Session=Depends(get_db),user:User=Depends(staff)):
    if not db.get(Menu,body.menu_id) or not db.get(DiningInstitution,body.institution_id):raise HTTPException(404,'菜单或机构不存在')
    row=db.get(DiningOffer,(body.menu_id,body.institution_id))
    if not row:row=DiningOffer(menu_id=body.menu_id,institution_id=body.institution_id);db.add(row)
    row.active=body.active;audit(db,user,'dining.offer',body.menu_id,body.model_dump());db.commit();return {'ok':True}

class HealthIn(BaseModel):
    allergens:list[str]=Field(default_factory=list,max_length=20)
    restrictions:list[str]=Field(default_factory=list,max_length=20)
    note:str=Field(default='',max_length=1000)

@router.post('/health/{elder_id}')
def health_submit(elder_id:int,body:HealthIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    ensure_person(db,user,elder_id,'manage')
    for kind,values in [('allergen',body.allergens),('restriction',body.restrictions)]:
        known=set(db.scalars(select(DictItem.code).where(DictItem.dict_type==kind,DictItem.is_active==True)).all())
        if not set(values)<=known:raise HTTPException(400,'请选择有效的过敏或禁忌项目')
    if not body.allergens and not body.restrictions and not body.note.strip():raise HTTPException(400,'请填写补充内容')
    row=HealthSubmission(elder_id=elder_id,submitted_by=user.id,**body.model_dump());db.add(row);db.flush()
    audit(db,user,'health.submit',row.id,{'elder_id':elder_id});db.commit();return {'id':row.id,'status':row.status}

@router.get('/health/{elder_id}')
def health_history(elder_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    ensure_person(db,user,elder_id)
    return [{'id':x.id,'allergens':x.allergens,'restrictions':x.restrictions,'note':x.note,'status':x.status,'review_note':x.review_note} for x in db.scalars(select(HealthSubmission).where(HealthSubmission.elder_id==elder_id).order_by(HealthSubmission.id.desc())).all()]

class ReviewIn(BaseModel):
    approve:bool
    note:str=Field(min_length=1,max_length=500)

@router.put('/health-review/{submission_id}')
def review(submission_id:int,body:ReviewIn,db:Session=Depends(get_db),user:User=Depends(professional)):
    row=db.get(HealthSubmission,submission_id)
    if not row:raise HTTPException(404,'申请不存在')
    if 'dietitian' in {r.code for r in user.roles} and 'admin' not in {r.code for r in user.roles}:
        from ..services.nutrition import ensure_scope
        ensure_scope(db,user,row.elder_id)
    if not body.note.strip():raise HTTPException(400,'请填写核实依据')
    if row.status!='pending':raise HTTPException(409,'申请已处理')
    if body.approve:
        for code in set(row.allergens):
            a=db.scalar(select(UserAllergen).where(UserAllergen.elder_id==row.elder_id,UserAllergen.allergen_code==code))
            if a:a.is_active=True;a.severity=Severity.must;a.confirmed_by=user.id
            else:db.add(UserAllergen(elder_id=row.elder_id,allergen_code=code,severity=Severity.must,confirmed_by=user.id))
        for code in set(row.restrictions):
            r=db.scalar(select(UserRestriction).where(UserRestriction.elder_id==row.elder_id,UserRestriction.restriction_code==code,UserRestriction.is_active==True))
            if not r:db.add(UserRestriction(elder_id=row.elder_id,restriction_code=code,source=RestrictionSource.dietitian,severity=Severity.must,confirmed_by=user.id,note=body.note))
    row.status='approved' if body.approve else 'rejected';row.reviewed_by=user.id;row.review_note=body.note
    audit(db,user,'health.review',row.id,{'approved':body.approve,'note':body.note});db.commit();return {'ok':True}
