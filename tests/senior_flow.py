"""Exercise the account routes on a disposable copy of the local demo."""
import datetime as dt
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from sqlalchemy import create_engine,select
from sqlalchemy.orm import Session
from fastapi import HTTPException
from backend.accounts import main
from backend.accounts.models import Base, User, Dish, Role
from backend.accounts.routers import dining, personal, nutrition, supplier, family
from backend.accounts.dining_models import FamilyLink
from backend.accounts.supplier_models import SupplierProduct

def forbidden(fn,*args):
    try:
        fn(*args)
    except HTTPException as e:
        assert e.status_code==403, e.detail
        return
    raise AssertionError('Missing permission check')

def run(db):
    def user(name):
        return db.scalars(select(User).filter_by(username=name)).one()
    elder,provider,expert=map(user,['zhang','kangning','yingyang'])
    pid=elder.elder.id
    helper=db.scalar(select(User).where(User.roles.any(Role.code=='family')))
    link=db.get(FamilyLink,(helper.id,pid))
    if not link:
        db.add(FamilyLink(elder_id=pid,user_id=helper.id))
        db.commit()
    def level(name):
        family.change_scope(helper.id,pid,family.ScopeIn(level=name),db,elder)
    day=dt.date.today()+dt.timedelta(days=20)
    mode=family.ModeIn(mode='senior')
    today=dt.date.today()
    level('view')
    forbidden(family.display,pid,mode,db,helper)
    record=personal.RecordIn(record_date=today,meal_type='lunch',items=[dict(name='测试',servings=0)],note='快速估算 · 没有吃')
    forbidden(personal.save_record,pid,record,db,helper)
    level('manage')
    pending=dining.health_submit(pid,dining.HealthIn(note='测试档案核对'),db,helper)
    assert dining.people(db,elder)[0]['review']
    nutrition.review_submission(pending['id'],nutrition.DecisionIn(approve=True,note='测试核对完成'),db,expert)
    family.display(pid,mode,db,helper)
    assert dining.people(db,elder)[0]['display']=='senior'
    personal.save_record(pid,record,db,helper)
    assessment=nutrition.assessment(pid,today,db,expert)
    lunch=next(r for r in assessment['analysis']['rows'] if r['meal']=='lunch' and r['source']=='actual')
    assert lunch['estimated'] and not any(lunch['totals'].values())
    iid=supplier.owned_institution(db,provider).institution_id
    products=db.scalars(select(Dish).join(SupplierProduct,SupplierProduct.dish_id==Dish.id)
        .where(SupplierProduct.institution_id==iid,Dish.status=='active')).all()
    supplier.save_menu(supplier.MenuIn(menu_date=day,meal_type='lunch',published=True,
        deadline_at=dt.datetime.combine(day,dt.time(11)),items=[dict(dish_id=d.id,capacity=10) for d in products[:50]]),db,provider)
    menu=dining.menus(pid,day,db,elder)['meals'][0]
    order=dining.OrderIn(menu_date=day,meal_type='lunch',dish_ids=[menu['items'][0]['id']],expected_revision='')
    forbidden(dining.submit,pid,order,db,helper)
    level('order')
    result=dining.submit(pid,order,db,helper)
    try:
        dining.submit(pid,order,db,elder)
        raise AssertionError('Concurrent order was overwritten')
    except HTTPException as error:
        assert error.status_code==409
        db.rollback()
    assert dining.my_orders(pid,day,db,elder)[0]['family_name']==helper.real_name
    assert any(e['action']=='代为订餐' for e in family.activity(pid,db,elder))
    for status in ['accepted','preparing','ready','completed']:
        supplier.progress(result['id'],supplier.ProgressIn(status=status),db,provider)
        assert dining.my_orders(pid,day,db,elder)[0]['fulfillment']['status']==status
    family.revoke(helper.id,pid,db,elder)
    forbidden(dining.my_orders,pid,day,db,helper)
    print('Family consent, meal, fulfillment and dietitian analysis passed')

if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'test.sqlite3'
        with closing(sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+'?mode=ro',uri=True)) as source, closing(sqlite3.connect(path)) as destination:
            source.backup(destination)
        engine=create_engine('sqlite:///'+path.as_posix())
        try:
            Base.metadata.create_all(engine)
            with Session(engine,autoflush=False) as db:
                run(db)
        finally:
            engine.dispose()
