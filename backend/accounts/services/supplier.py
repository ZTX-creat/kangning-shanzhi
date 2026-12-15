import datetime as dt,secrets
from types import SimpleNamespace
from fastapi import HTTPException
from sqlalchemy import select,update
from ..models import MenuStatus,Dish,MealOrder,OrderStatus
from ..supplier_models import SupplierAccount,SupplierMenu,SupplierMenuItem,SupplierOrderInfo

def effective_menu(db,menu,institution_id):
    managed=db.scalar(select(SupplierAccount).where(SupplierAccount.institution_id==institution_id,SupplierAccount.status=='approved'))
    if not managed:return menu
    sm=db.scalar(select(SupplierMenu).where(SupplierMenu.institution_id==institution_id,SupplierMenu.menu_id==menu.id))
    items=[]
    if sm:
        for item in db.scalars(select(SupplierMenuItem).where(SupplierMenuItem.menu_id==sm.id)):
            dish=db.get(Dish,item.dish_id)
            items.append(SimpleNamespace(dish=dish,dish_id=dish.id,remain=item.remain,removed_at=None if dish.status=='active' else dt.datetime.now()))
    return SimpleNamespace(id=menu.id,menu_date=menu.menu_date,meal_type=menu.meal_type,
        status=MenuStatus.published if sm and sm.published else MenuStatus.draft,
        deadline_at=sm.deadline_at if sm else menu.deadline_at,locked_at=None,items=items,supplier_id=sm.id if sm else None)

def release_stock(db,order_id):
    info=db.get(SupplierOrderInfo,order_id)
    if not info or not info.stock_reserved:return
    for item in info.items:
        db.execute(update(SupplierMenuItem).where(SupplierMenuItem.menu_id==info.supplier_menu_id,SupplierMenuItem.dish_id==item['id']).values(remain=SupplierMenuItem.remain+item['qty']))
    info.stock_reserved=False;db.flush()

def reserve_stock(db,order,menu,dishes,ctx):
    release_stock(db,order.id)
    info=db.get(SupplierOrderInfo,order.id)
    if not getattr(menu,'supplier_id',None):
        return
    for d in dishes:
        result=db.execute(update(SupplierMenuItem).where(SupplierMenuItem.menu_id==menu.supplier_id,SupplierMenuItem.dish_id==d.id,SupplierMenuItem.remain>=1).values(remain=SupplierMenuItem.remain-1))
        if not result.rowcount:raise HTTPException(409,'菜品已售罄，请重新选择')
    from ..services.restrictions import compile_for
    if not info:info=SupplierOrderInfo(order_id=order.id,supplier_menu_id=menu.supplier_id,items=[],requirements=[],total=0,pickup_code="");db.add(info)
    info.supplier_menu_id=menu.supplier_id
    info.items=[dict(id=d.id,name=d.name,price=float(d.unit_price or 0),qty=1) for d in dishes]
    info.total=round(sum(i['price']*i['qty'] for i in info.items),2)
    c=compile_for(db,order.elder_id)
    info.requirements=['避开过敏原：'+c.allergen_names.get(x,x) for x in c.allergen_codes]+[c.names.get(x,x) for x in c.must_codes]
    if c.texture_cap is not None:info.requirements.append('质地不高于 '+str(c.texture_cap)+' 级')
    info.pickup_code=str(secrets.randbelow(900000)+100000) if ctx['mode']=='community' else ''
    info.stock_reserved=True

def owned_institution(db,user):
    a=db.get(SupplierAccount,user.id)
    if not a or a.status!='approved' or not a.institution_id:raise HTTPException(403,'机构审核通过后才可使用供餐功能')
    from ..dining_models import DiningInstitution
    inst=db.get(DiningInstitution,a.institution_id)
    if not inst or not inst.active:raise HTTPException(403,'机构已停用')
    return a
