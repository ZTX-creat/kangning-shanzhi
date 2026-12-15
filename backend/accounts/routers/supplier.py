import datetime as dt,secrets
from collections import Counter
from decimal import Decimal
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import select,update,func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..db import get_db
from ..deps import get_current_user,require_roles
from ..models import User,Role,Dish,DishNutrition,DishAllergen,DictItem,Menu,MealType,MenuStatus,MealOrder,OrderItem,OrderStatus,ElderlyProfile
from ..dining_models import DiningInstitution,DiningOffer,DiningOrder
from ..institution_models import InstitutionDirectory
from ..supplier_models import SupplierAccount,SupplierMenu,SupplierMenuItem,SupplierProduct,SupplierOrderInfo
from ..security import hash_password
from ..services.supplier import owned_institution
from ..services import care
from ..services.serialize import dish_dict
from .dining import audit

router=APIRouter(prefix='/supplier',tags=['机构入驻与供餐'])
admin=require_roles('admin')
def account_dict(a):
    return {k:getattr(a,k) for k in ['user_id','institution_id','requested_institution_id','kind','name','address','contact','hours','delivery_area','credentials','delivery','community','status','review_note']}
class ProfileIn(BaseModel):
    name:str=Field(min_length=2,max_length=100)
    address:str=Field(min_length=3,max_length=250)
    contact:str=Field(min_length=3,max_length=80)
    hours:str=Field(min_length=2,max_length=100)
    delivery_area:str=Field(default='',max_length=250)
    credentials:str=Field(min_length=5,max_length=1000)
    delivery:bool=False
    community:bool=False
class RegisterIn(ProfileIn):
    username:str=Field(min_length=3,max_length=64,pattern=r'^[a-zA-Z0-9_]+$')
    password:str=Field(min_length=8,max_length=128)
    kind:Literal['nursing_home','meal_provider']
    existing_institution_id:int|None=None
def validate_profile(body,kind):
    if any(not getattr(body,k).strip() for k in ['name','address','contact','hours','credentials']):raise HTTPException(400,'请完整填写机构信息')
    if body.delivery and not body.delivery_area.strip():raise HTTPException(400,'请填写送餐范围')
    if kind=='meal_provider' and not body.delivery and not body.community:raise HTTPException(400,'供餐商家至少开放一种用餐方式')

@router.get('/public-institutions')
def public(db:Session=Depends(get_db)):
    return [{'id':i.id,'name':i.name,'kind':m.kind if m else 'meal_provider'} for i,m in db.execute(select(DiningInstitution,InstitutionDirectory).outerjoin(InstitutionDirectory,InstitutionDirectory.institution_id==DiningInstitution.id).where(DiningInstitution.active==True))]
@router.post('/register')
def register(body:RegisterIn,db:Session=Depends(get_db)):
    validate_profile(body,body.kind)
    if db.scalar(select(User).where(User.username==body.username)):raise HTTPException(409,'账号已存在')
    if body.existing_institution_id:
        inst=db.get(DiningInstitution,body.existing_institution_id);meta=db.get(InstitutionDirectory,body.existing_institution_id)
        if not inst or not inst.active or (meta and meta.kind!=body.kind):raise HTTPException(400,'请选择类型一致的已登记机构')
        if db.scalar(select(SupplierAccount).where(SupplierAccount.institution_id==inst.id)):raise HTTPException(409,'该机构已开通供餐账号')
        if inst.name!=body.name.strip():raise HTTPException(400,'机构名称应与登记名称一致')
    elif db.scalar(select(DiningInstitution).where(DiningInstitution.name==body.name.strip())):raise HTTPException(409,'机构已登记，请选择已有机构申请')
    if db.scalar(select(SupplierAccount).where(SupplierAccount.name==body.name.strip(),SupplierAccount.status.in_(['pending','approved']))):raise HTTPException(409,'该机构已有待审核或已通过申请')
    role=db.scalar(select(Role).where(Role.code=='institution'))
    if not role:role=Role(code='institution',name='供餐机构');db.add(role);db.flush()
    u=User(username=body.username,real_name=body.name.strip(),password_hash=hash_password(body.password),roles=[role]);db.add(u);db.flush()
    values={k:v.strip() if isinstance(v,str) else v for k,v in body.model_dump(exclude={'username','password','kind','existing_institution_id'}).items()}
    a=SupplierAccount(user_id=u.id,kind=body.kind,requested_institution_id=body.existing_institution_id,**values);db.add(a)
    try:db.commit()
    except IntegrityError:db.rollback();raise HTTPException(409,'账号或机构申请重复')
    return {'status':'pending','message':'申请已提交，请登录查看审核结果'}
@router.get('/me')
def me(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    a=db.get(SupplierAccount,user.id)
    if not a:raise HTTPException(403,'请使用机构注册账号')
    return account_dict(a)
@router.put('/profile')
def profile(body:ProfileIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    a=db.get(SupplierAccount,user.id)
    if not a:raise HTTPException(403,'机构账号不存在')
    validate_profile(body,a.kind)
    if a.status=='approved' and body.name.strip()!=a.name:raise HTTPException(409,'机构名称变更请联系管理员核验')
    for k,v in body.model_dump().items():setattr(a,k,v.strip() if isinstance(v,str) else v)
    if a.status=='approved':
        inst=db.get(DiningInstitution,a.institution_id);inst.address=a.address;inst.delivery=a.delivery;inst.community=a.community
    elif a.status=='rejected':a.status='pending';a.review_note=''
    audit(db,user,'supplier.profile',user.id,{'status':a.status});db.commit();return account_dict(a)
@router.get('/applications')
def applications(db:Session=Depends(get_db),user:User=Depends(admin)):
    return [dict(account_dict(a),username=db.get(User,a.user_id).username) for a in db.scalars(select(SupplierAccount).order_by(SupplierAccount.created_at.desc()))]
class ReviewIn(BaseModel):
    approve:bool
    note:str=Field(min_length=1,max_length=500)
@router.put('/applications/{user_id}')
def review(user_id:int,body:ReviewIn,db:Session=Depends(get_db),user:User=Depends(admin)):
    a=db.get(SupplierAccount,user_id)
    if not a or a.status!='pending':raise HTTPException(409,'没有待审核申请')
    if not body.note.strip():raise HTTPException(400,'请填写审核意见')
    claim=db.execute(update(SupplierAccount).where(SupplierAccount.user_id==user_id,SupplierAccount.status=='pending').values(status='processing'))
    if not claim.rowcount:raise HTTPException(409,'申请已被处理，请刷新')
    if body.approve:
        inst=db.get(DiningInstitution,a.requested_institution_id) if a.requested_institution_id else None
        if a.requested_institution_id and (not inst or not inst.active):raise HTTPException(409,'申请机构已不可用')
        if inst and a.name!=inst.name:raise HTTPException(409,'机构名称与登记资料不一致，请核对')
        if inst and db.scalar(select(SupplierAccount).where(SupplierAccount.institution_id==inst.id)):raise HTTPException(409,'该机构已开通账号')
        if not inst:
            if db.scalar(select(DiningInstitution).where(DiningInstitution.name==a.name)):raise HTTPException(409,'同名机构已登记，请核对申请')
            inst=DiningInstitution(name=a.name,address=a.address,delivery=a.delivery,community=a.community,active=True);db.add(inst);db.flush()
        else:inst.address=a.address;inst.delivery=a.delivery;inst.community=a.community
        meta=db.get(InstitutionDirectory,inst.id)
        if meta and meta.kind!=a.kind:raise HTTPException(409,'机构类型已发生变化，请核对')
        if not meta:db.add(InstitutionDirectory(institution_id=inst.id,kind=a.kind,description='提供院内膳食服务' if a.kind=='nursing_home' else '提供社区就餐与送餐服务',binding_open=a.kind=='nursing_home'))
        a.institution_id=inst.id
    a.status='approved' if body.approve else 'rejected';a.review_note=body.note.strip()
    audit(db,user,'supplier.review',user_id,{'approved':body.approve,'note':body.note});db.commit();return account_dict(a)

class NutritionIn(BaseModel):
    energy_kcal:float|None=Field(None,ge=0,le=10000)
    protein_g:float|None=Field(None,ge=0,le=1000)
    fat_g:float|None=Field(None,ge=0,le=1000)
    carb_g:float|None=Field(None,ge=0,le=1000)
    sugar_g:float|None=Field(None,ge=0,le=1000)
    sodium_mg:float|None=Field(None,ge=0,le=100000)
    purine_mg:float|None=Field(None,ge=0,le=100000)
    potassium_mg:float|None=Field(None,ge=0,le=100000)
class ProductIn(BaseModel):
    name:str=Field(min_length=1,max_length=64)
    category:Literal['staple','meat','vegetable','soup','porridge','egg','bean','dessert']
    unit_price:Decimal=Field(ge=0,le=10000,decimal_places=2)
    ingredients:str=Field(min_length=1,max_length=500)
    texture_level:int=Field(ge=3,le=7)
    allergens:list[str]=Field(default_factory=list,max_length=30)
    allergen_checked:bool=False
    nutrition:NutritionIn
    status:Literal['active','inactive']='active'
    is_spicy:bool=False
    is_vegetarian:bool=False
    is_halal:bool=False
def product_out(db,d):
    p=db.get(SupplierProduct,d.id);return dict(dish_dict(d),ingredients=p.ingredients)
@router.get('/templates')
def templates(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    owned_institution(db,user)
    return [dict(dish_dict(d),ingredients=d.description or '') for d in db.scalars(select(Dish).where(Dish.status=='active',~Dish.id.in_(select(SupplierProduct.dish_id))))]
@router.get('/products')
def products(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    a=owned_institution(db,user)
    return [product_out(db,d) for d in db.scalars(select(Dish).join(SupplierProduct,SupplierProduct.dish_id==Dish.id).where(SupplierProduct.institution_id==a.institution_id))]
def save_product(db,user,body,did=None):
    a=owned_institution(db,user);p=db.get(SupplierProduct,did) if did else None
    if did and (not p or p.institution_id!=a.institution_id):raise HTTPException(404,'菜品不存在')
    if did and db.scalar(select(OrderItem).join(MealOrder,MealOrder.id==OrderItem.order_id).where(OrderItem.dish_id==did,MealOrder.status!=OrderStatus.cancelled)):
        raise HTTPException(409,'菜品已有订单，请新增菜品版本；可单独下架以停止新选餐')
    if not body.name.strip() or not body.ingredients.strip():raise HTTPException(400,'请填写菜名和食材')
    known=set(db.scalars(select(DictItem.code).where(DictItem.dict_type=='allergen',DictItem.is_active==True)))
    if not set(body.allergens)<=known:raise HTTPException(400,'过敏原项目无效')
    d=db.get(Dish,did) if did else Dish();db.add(d)
    for k,v in body.model_dump(exclude={'ingredients','allergens','nutrition'}).items():setattr(d,k,v.strip() if isinstance(v,str) else v)
    d.description=body.ingredients.strip();db.flush()
    if not p:p=SupplierProduct(dish_id=d.id,institution_id=a.institution_id);db.add(p)
    p.ingredients=body.ingredients.strip()
    n=d.nutrition
    if not n:n=DishNutrition(dish_id=d.id,data_source='institution',is_estimated=True);db.add(n)
    for k,v in body.nutrition.model_dump().items():setattr(n,k,v)
    for old in list(d.allergens):db.delete(old)
    db.flush()
    for code in set(body.allergens):db.add(DishAllergen(dish_id=d.id,allergen_code=code))
    if did:
        for sm in db.scalars(select(SupplierMenu).join(SupplierMenuItem,SupplierMenuItem.menu_id==SupplierMenu.id).where(SupplierMenuItem.dish_id==did,SupplierMenu.institution_id==a.institution_id)):
            sm.published=False
            offer=db.get(DiningOffer,(sm.menu_id,a.institution_id))
            if offer:offer.active=False
    audit(db,user,'supplier.product',d.id,{'institution_id':a.institution_id});db.commit();db.refresh(d);db.expire(d,['allergens','nutrition']);return product_out(db,d)
@router.post('/products')
def add_product(body:ProductIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):return save_product(db,user,body)
@router.put('/products/{dish_id}')
def edit_product(dish_id:int,body:ProductIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):return save_product(db,user,body,dish_id)
class ActiveIn(BaseModel):active:bool
@router.put('/products/{dish_id}/status')
def product_status(dish_id:int,body:ActiveIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    a=owned_institution(db,user);p=db.get(SupplierProduct,dish_id)
    if not p or p.institution_id!=a.institution_id:raise HTTPException(404,'菜品不存在')
    db.get(Dish,dish_id).status='active' if body.active else 'inactive';audit(db,user,'supplier.product.status',dish_id,body.model_dump());db.commit();return {'ok':True}

class MenuItemIn(BaseModel):
    dish_id:int
    capacity:int=Field(ge=1,le=10000)
class MenuIn(BaseModel):
    menu_date:dt.date
    meal_type:MealType
    deadline_at:dt.datetime
    published:bool=False
    items:list[MenuItemIn]=Field(min_length=1,max_length=60)
@router.get('/menus')
def menus(menu_date:dt.date,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    a=owned_institution(db,user);out=[]
    for sm,m in db.execute(select(SupplierMenu,Menu).join(Menu,Menu.id==SupplierMenu.menu_id).where(SupplierMenu.institution_id==a.institution_id,Menu.menu_date==menu_date)):
        out.append(dict(id=sm.id,menu_date=str(m.menu_date),meal_type=m.meal_type.value,deadline_at=sm.deadline_at.isoformat(),published=sm.published,items=[dict(dish_id=i.dish_id,name=db.get(Dish,i.dish_id).name,capacity=i.capacity,remain=i.remain) for i in db.scalars(select(SupplierMenuItem).where(SupplierMenuItem.menu_id==sm.id))]))
    return out
@router.put('/menus')
def save_menu(body:MenuIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    a=owned_institution(db,user)
    if body.menu_date<dt.date.today() or body.deadline_at.tzinfo or body.deadline_at<=dt.datetime.now() or body.deadline_at.date()>body.menu_date:raise HTTPException(400,'请选择有效日期和截止时间，截止不能晚于用餐日')
    ids=[i.dish_id for i in body.items]
    if len(ids)!=len(set(ids)):raise HTTPException(400,'菜品不能重复')
    for item in body.items:
        p=db.get(SupplierProduct,item.dish_id);d=db.get(Dish,item.dish_id)
        if not p or p.institution_id!=a.institution_id or d.status!='active':raise HTTPException(400,'只能选择本机构已上架菜品')
        if body.published and (not d.allergen_checked or not d.nutrition or any(getattr(d.nutrition,f) is None for f in ['energy_kcal','protein_g','fat_g','carb_g','sugar_g','sodium_mg'])):raise HTTPException(400,'发布前请补齐营养信息并核验过敏原：'+d.name)
    m=db.scalar(select(Menu).where(Menu.menu_date==body.menu_date,Menu.meal_type==body.meal_type))
    if not m:m=Menu(menu_date=body.menu_date,meal_type=body.meal_type,deadline_at=body.deadline_at,status=MenuStatus.published);db.add(m);db.flush()
    sm=db.scalar(select(SupplierMenu).where(SupplierMenu.institution_id==a.institution_id,SupplierMenu.menu_id==m.id))
    if not sm:sm=SupplierMenu(institution_id=a.institution_id,menu_id=m.id,deadline_at=body.deadline_at);db.add(sm);db.flush()
    existing=list(db.scalars(select(SupplierMenuItem).where(SupplierMenuItem.menu_id==sm.id)))
    if db.scalar(select(SupplierOrderInfo).join(MealOrder,MealOrder.id==SupplierOrderInfo.order_id).where(SupplierOrderInfo.supplier_menu_id==sm.id,MealOrder.status!=OrderStatus.cancelled)):
        raise HTTPException(409,'此菜单已有订单，保留菜单内容；需要停售可下架菜品')
    for item in existing:db.delete(item)
    db.flush()
    for item in body.items:db.add(SupplierMenuItem(menu_id=sm.id,dish_id=item.dish_id,capacity=item.capacity,remain=item.capacity))
    sm.deadline_at=body.deadline_at;sm.published=body.published
    offer=db.get(DiningOffer,(m.id,a.institution_id))
    if not offer:offer=DiningOffer(menu_id=m.id,institution_id=a.institution_id);db.add(offer)
    offer.active=body.published
    audit(db,user,'supplier.menu',sm.id,{'published':body.published});db.commit();return {'ok':True,'id':sm.id}

def order_rows(db,iid,day):
    return db.execute(select(DiningOrder,MealOrder).join(MealOrder,MealOrder.id==DiningOrder.order_id).where(DiningOrder.institution_id==iid,MealOrder.menu_date==day,MealOrder.status!=OrderStatus.cancelled)).all()
@router.get('/orders')
def orders(menu_date:dt.date,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    a=owned_institution(db,user);out=[]
    for f,o in order_rows(db,a.institution_id,menu_date):
        p=db.get(ElderlyProfile,o.elder_id);info=db.get(SupplierOrderInfo,o.id)
        requirements=list(info.requirements) if info else []
        if not info:
            from ..services.restrictions import compile_for
            c=compile_for(db,o.elder_id);requirements=['避开过敏原：'+c.allergen_names.get(x,x) for x in c.allergen_codes]+[c.names.get(x,x) for x in c.must_codes]
        sheet=db.get(care.CareMeal,o.id)
        if sheet:
            requirements.append(sheet.details["kitchen"])
        requirements.extend(care.warnings(db,o,f,sheet))
        out.append(dict(id=o.id,name=p.user.real_name,meal_type=o.meal_type.value,mode=f.mode,status=f.status,address=f.address,contact=f.contact,
            items=info.items if info else [dict(name=i.dish.name,qty=i.qty,price=None) for i in o.items],total=float(info.total) if info else None,requirements=requirements,room=p.room_no if f.mode=='institution' else None))
    return out
class ProgressIn(BaseModel):
    status:Literal['accepted','preparing','ready','delivering','completed']
    pickup_code:str=Field(default='',max_length=6)
@router.put('/orders/{order_id}')
def progress(order_id:int,body:ProgressIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    care.lock(db)
    a=owned_institution(db,user);f=db.get(DiningOrder,order_id);o=db.get(MealOrder,order_id)
    if not f or f.institution_id!=a.institution_id or not o or o.status==OrderStatus.cancelled:raise HTTPException(404,'订单不存在')
    allowed={'submitted':{'accepted'},'accepted':{'preparing'},'preparing':{'ready'},'ready':{'delivering'} if f.mode=='delivery' else {'completed'},'delivering':{'completed'}}
    if body.status not in allowed.get(f.status,set()):raise HTTPException(409,'不能跳过或回退订单状态')
    care.guard(db,o,f,body.status)
    info=db.get(SupplierOrderInfo,o.id)
    if body.status=='completed' and f.mode=='community' and info and not secrets.compare_digest(body.pickup_code,info.pickup_code):raise HTTPException(400,'请核对用户出示的取餐码')
    previous=f.status
    result=db.execute(update(DiningOrder).where(DiningOrder.order_id==o.id,DiningOrder.status==previous).values(status=body.status))
    if not result.rowcount:raise HTTPException(409,'订单状态已更新，请刷新')
    audit(db,user,'supplier.progress',o.id,body.model_dump(exclude={'pickup_code'}));db.commit();return {'ok':True}
@router.get('/statistics')
def statistics(menu_date:dt.date,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    a=owned_institution(db,user);rows=order_rows(db,a.institution_id,menu_date);dishes=Counter();meals=Counter();statuses=Counter();amount=0;priced=0
    for f,o in rows:
        meals[o.meal_type.value]+=1;statuses[f.status]+=1;info=db.get(SupplierOrderInfo,o.id)
        for i in (info.items if info else [dict(name=i.dish.name,qty=i.qty) for i in o.items]):dishes[i['name']]+=i['qty']
        if info:amount+=float(info.total);priced+=1
    return dict(total_orders=len(rows),completed=statuses['completed'],meals=meals,statuses=statuses,dishes=[dict(name=k,quantity=v) for k,v in dishes.most_common()],order_amount=round(amount,2),priced_orders=priced)
