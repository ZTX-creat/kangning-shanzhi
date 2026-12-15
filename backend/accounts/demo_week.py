"""Refresh local demonstration data explicitly with python -m backend.accounts.demo_week."""
import datetime as dt
import secrets
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import main
from .models import User, Role, ElderlyProfile, HealthProfile, Dish, MealOrder
from .security import hash_password
from .nutrition_models import NutritionAccount
from .supplier_models import SupplierProduct
from .routers import dining, supplier, personal, nutrition


def populate(db):
    today = dt.date.today()
    def account(login):
        return db.scalars(select(User).filter_by(username=login)).one()

    sites = [account('kangning'), account('nuanxin')]
    resident = account('zhang')
    if [u.real_name for u in sites+[resident]] != ['康宁颐养院','邻里暖心助餐中心','张阿姨']:
        raise RuntimeError('仅支持本地演示库')
    count = 0
    for site in sites:
        iid = supplier.owned_institution(db, site).institution_id
        products = db.scalars(select(Dish).join(SupplierProduct, SupplierProduct.dish_id==Dish.id)
                              .where(SupplierProduct.institution_id==iid, Dish.status=='active',
                                     Dish.allergen_checked==True).order_by(Dish.id)).all()
        for offset in range(8):
            day = today + dt.timedelta(days=offset)
            existing = {m['meal_type'] for m in supplier.menus(day,db,site)}
            for meal,hour in [('breakfast',8),('lunch',11),('dinner',17)]:
                deadline = dt.datetime.combine(day,dt.time(hour))
                if meal in existing or deadline<=dt.datetime.now():
                    continue
                items = [dict(dish_id=d.id,capacity=100) for d in products
                         if d.category not in ({'meat','soup'} if meal=='breakfast' else set())
                         and (d.category!='vegetable' or (d.id+offset+hour)%4)]
                supplier.save_menu(supplier.MenuIn(menu_date=day,meal_type=meal,
                    deadline_at=deadline,published=True,items=items),db,site)
                count += 1
    print('new menus',count)
    people = []
    for index,name in enumerate(['居家','长者','配餐'],2):
        expert = account(f'yingyang{index:02}')
        if db.get(NutritionAccount,expert.id).certificate_no != f'DEMO-SZ-{index:02}':
            raise RuntimeError('演示营养师身份不匹配')
        login = f'sz_sample_{index}'
        u = db.scalar(select(User).filter_by(username=login))
        if not u:
            u = User(username=login, real_name=f'演示·{name}{index}号',
                     password_hash=hash_password(secrets.token_urlsafe(24)),
                     roles=[db.scalar(select(Role).filter_by(code='elder'))])
            u.elder = ElderlyProfile(remark='shanzhi-demo-week',health=HealthProfile(
                target_energy_kcal=1800,target_protein_g=65,target_sodium_mg=2000))
            db.add(u)
            db.flush()
            nutrition.consent(u.elder.id,expert.id,nutrition.ConsentIn(agree=True),db,u)
            dining.health_submit(u.elder.id,dining.HealthIn(allergens=['peanut'],
                note='演示资料，请核对花生过敏记录' if index==4 else ''),db,u)
        if not u.elder or u.elder.remark!='shanzhi-demo-week':
            raise RuntimeError('演示档案标识不匹配')
        people.append(u)
        pid = u.elder.id
        if not personal.plans(pid,today,db,u):
            rows = personal.recommendations(pid,'lunch',today,'','',db,u)['items']
            if rows:
                ids = list({d['category']:d['id'] for d in rows[:6]}.values())[:3]
                personal.save_plan(pid,personal.PlanIn(plan_date=today,meal_type='lunch',dish_ids=ids),db,u)
        if not personal.records(pid,today,db,u):
            foods = db.scalars(select(Dish).where(Dish.name.in_(['小米粥','南瓜蒸蛋']),
                ~Dish.id.in_(select(SupplierProduct.dish_id)),Dish.status=='active')).all()
            picks = list({d.name:d for d in foods}.values())
            personal.save_record(pid,personal.RecordIn(record_date=today,meal_type='breakfast',
                items=[dict(name=d.name,dish_id=d.id,servings=1 if i==0 else 0.5) for i,d in enumerate(picks)],
                feeling='like',note='演示记录'),db,u)
    for idx,(u,site,meal) in enumerate([(resident,sites[0],'lunch'),(people[0],sites[1],'dinner'),
                                         (people[1],sites[1],'lunch')]):
        pid = u.elder.id
        if idx and not dining.context(db,pid)['active']:
            dining.preference(pid,dining.PreferenceIn(institution_id=supplier.owned_institution(db,site).institution_id,
                mode='community' if idx==1 else 'delivery',address='演示社区 2 号楼',contact='演示联系人'),db,u)
        day=today+dt.timedelta(days=1)
        if db.scalar(select(MealOrder).filter_by(elder_id=pid,menu_date=day,meal_type=meal)):
            continue
        menus=dining.menus(pid,day,db,u)['meals']
        menu=next((m for m in menus if m['meal_type']==meal and m['open']),None)
        if not menu:
            continue
        selected={}
        for item in menu['items']:
            selected.setdefault(item['category'],item['id'])
        ids=list(selected.values())[:3]
        if ids:
            order=dining.submit(pid,dining.OrderIn(menu_date=day,meal_type=meal,dish_ids=ids,
                                remark='膳知演示订单'),db,u)
            print('demo order',order['id'])


if __name__=='__main__':
    with main.engine.connect() as conn:
        conn.exec_driver_sql('BEGIN IMMEDIATE')
        with Session(bind=conn,join_transaction_mode='create_savepoint',autoflush=False) as session:
            populate(session)
        conn.commit()
