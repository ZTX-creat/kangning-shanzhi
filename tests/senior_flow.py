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
from backend import companion, unified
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
    if sys.platform=='win32':
        from PIL import Image,ImageDraw,ImageFont
        import base64,io
        sample=Image.new('RGB',(800,220),'white')
        ImageDraw.Draw(sample).text((40,50),'午餐  番茄炒蛋  12元',fill='black',font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',58))
        stream=io.BytesIO()
        sample.save(stream,'JPEG')
        photo=companion.Photo(kind='menu',image=base64.b64encode(stream.getvalue()).decode())
        result=companion.photo(pid,photo,db,elder)
        assert '番茄炒蛋' in result['text'] and '12元' in result['text'],result
    message=companion.Message(recipient=expert.id,text="请帮我核对餐食")
    forbidden(companion.submit_request,pid,message,db,helper)
    db.rollback()
    letter=companion.submit_request(pid,message,db,elder)
    assert any(row['id']==letter['id'] for row in companion.inbox(db,expert))
    companion.handle(letter['id'],companion.Reply(),db,expert)
    assert companion.requests(pid,db,elder)['rows'][0]['status']=='处理中'
    companion.handle(letter['id'],companion.Reply(reply='已核对'),db,expert)
    assert companion.requests(pid,db,elder)['rows'][0]['reply']=='已核对'
    manager=db.scalar(select(User).where(User.roles.any(Role.code=='admin')))
    for role,actor in [('supplier',provider),('nutrition',expert),('admin',manager)]:
        request=companion.Brief(role=role,day=today,profile=pid if role=='nutrition' else None)
        assert companion.brief(request,db,actor)['facts']
        forbidden(companion.brief,request,db,elder)
    note=companion.Notes(enabled=True,preferences='喜欢米饭',tasks=[{'text':'买青菜'}])
    note.revision=companion.notes(pid,db,elder)['revision']
    saved=companion.save(pid,note,db,elder)
    assert saved['tasks'][0]['text']=='买青菜'
    assert companion.notes(pid,db,helper)['preferences']!='喜欢米饭'
    try:
        companion.save(pid,note,db,elder)
        raise AssertionError('stale notes accepted')
    except HTTPException as e:
        assert e.status_code==409
        db.rollback()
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
    try:
        personal.save_record(pid,record.model_copy(update={'create_only':True,'note':'冲突'}),db,elder)
        raise AssertionError('existing record overwritten')
    except HTTPException as e:
        assert e.status_code==409
        db.rollback()
    assessment=nutrition.assessment(pid,today,db,expert)
    lunch=next(r for r in assessment['analysis']['rows'] if r['meal']=='lunch' and r['source']=='actual')
    assert lunch['estimated'] and not any(lunch['totals'].values())
    iid=supplier.owned_institution(db,provider).institution_id
    products=db.scalars(select(Dish).join(SupplierProduct,SupplierProduct.dish_id==Dish.id)
        .where(SupplierProduct.institution_id==iid,Dish.status=='active')).all()
    supplier.save_menu(supplier.MenuIn(menu_date=day,meal_type='lunch',published=True,
        deadline_at=dt.datetime.combine(day,dt.time(11)),items=[dict(dish_id=d.id,capacity=10) for d in products[:50]]),db,provider)
    menu=dining.menus(pid,day,db,elder)['meals'][0]
    from backend.meal_alerts import due
    book=db.get(companion.Notebook,(elder.id,pid))
    def alerts(hour,minute):
        return [kind for kind,_ in due(db,book,dt.datetime.combine(day,dt.time(hour,minute)))]
    assert 'deadline' in alerts(10,30)
    order=dining.OrderIn(menu_date=day,meal_type='lunch',dish_ids=[menu['items'][0]['id']],expected_revision='')
    forbidden(dining.submit,pid,order,db,helper)
    preview=dining.MealReview(day=day,meal='lunch',action='订餐',dishes=order.dish_ids)
    forbidden(dining.review_meal,pid,preview,db,helper)
    from unittest.mock import patch
    with patch.object(companion.assistant,'config',return_value={'configured':True}),patch.object(companion.assistant,'_call_deepseek',return_value=('["确认订餐"]','test')):
        assert not companion.interpret(pid,companion.IntentInput(text='订午餐'),db,elder)['suggestions']
    def confirmed(body):
        token=dining.review_meal(pid,body,db,elder)['confirmation']
        return body.model_copy(update={'confirmation':token})
    def conflict(body):
        try:
            dining.review_meal(pid,body,db,elder)
            raise AssertionError('Outdated confirmation accepted')
        except HTTPException as e:
            assert e.status_code==409,e.detail
            db.rollback()
    accepted=confirmed(preview)
    with patch.object(dining.time,'time',return_value=9999999999):
        conflict(accepted)
    created=dining.review_meal(pid,accepted,db,elder)
    conflict(accepted)
    cancel=confirmed(dining.MealReview(day=day,meal='lunch',action='退餐',revision=created['revision']))
    dining.review_meal(pid,cancel,db,elder)
    conflict(accepted)
    conflict(cancel)
    stale=confirmed(preview)
    level('order')
    from backend.accounts.routers import messages
    req=messages.send(pid,'care',messages.Text(text='【用餐协助】请选午餐'),helper.id,db,elder)
    assert companion.family_progress(pid,db,helper)[0]['id']==req['id']
    companion.family_reply(pid,req['id'],companion.Reply(),db,helper)
    assert companion.family_progress(pid,db,elder)[0]['status']=='处理中'
    companion.family_reply(pid,req['id'],companion.Reply(reply='请查看订单'),db,helper)
    assert any(r['reply']=='请查看订单' for r in companion.family_progress(pid,db,elder))
    try:
        dining.submit(pid,order.model_copy(update={'expected_cents':99999999}),db,helper)
        raise AssertionError('price change accepted')
    except HTTPException as e:
        assert e.status_code==409
        db.rollback()
    result=dining.submit(pid,order,db,helper)
    conflict(stale)
    print('AI permission, expiry, repeated confirmation, concurrent booking and cancellation checks passed')
    assert 'deadline' not in alerts(10,30)
    assert 'meal' not in alerts(11,19)
    assert 'meal' in alerts(11,20)
    assert 'meal' not in alerts(11,30)
    from backend.accounts.services.care import CareMeal
    from backend.accounts.models import MealOrder, OrderStatus
    care=db.get(CareMeal,result['id'])
    if care:
        care.hold='测试暂停'
        db.flush()
        assert 'meal' not in alerts(11,20)
        db.rollback()
    db.get(MealOrder,result['id']).status=OrderStatus.cancelled
    db.flush()
    assert 'meal' not in alerts(11,20)
    db.rollback()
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
    assert 'meal' not in alerts(11,20)
    forbidden(companion.family_progress,pid,db,helper)
    forbidden(companion.notes,pid,db,helper)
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
