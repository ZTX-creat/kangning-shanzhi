"""普通用户膳食推荐/计划/实际饮食记录，与机构供餐订单分离。"""
import datetime as dt
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Query
from pydantic import BaseModel,Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..db import get_db
from ..deps import get_current_user
from ..models import User,ElderlyProfile,Dish
from ..personal_models import PersonalMealPlan,PersonalFoodRecord
from ..dining_models import DiningBinding,HealthSubmission
from ..services.dining import ensure_person
from ..services.restrictions import compile_for,filter_menu,check_dish
from ..services.serialize import dish_dict
from ..services.ranker import rank
from .recommend import _reasons
from .dining import audit

router=APIRouter(prefix='/personal',tags=['个性化膳食生活'])
Meal=Literal['breakfast','lunch','dinner']

def person(db,user,profile_id):
    ensure_person(db,user,profile_id)
    p=db.get(ElderlyProfile,profile_id)
    if not p:raise HTTPException(404,'用户档案不存在')
    return p

def unknown_risk(db,pid):
    rows=db.scalars(select(HealthSubmission).where(HealthSubmission.elder_id==pid,HealthSubmission.status=='pending')).all()
    return any(r.note.strip() for r in rows)

@router.get('/recommendations/{profile_id}')
def recommendations(profile_id:int,meal_type:Meal='lunch',plan_date:dt.date|None=None,q:str=Query('',max_length=80),category:str=Query('',max_length=32),db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    p=person(db,user,profile_id)
    constraints=compile_for(db,profile_id)
    from ..supplier_models import SupplierProduct
    sql=select(Dish).where(Dish.status=='active',~Dish.id.in_(select(SupplierProduct.dish_id)))
    if q:sql=sql.where(Dish.name.contains(q))
    if category:sql=sql.where(Dish.category==category)
    candidates=db.scalars(sql).all()
    allowed,excluded=filter_menu(candidates,constraints)
    if unknown_risk(db,profile_id):return {'items':[],'excluded':[],'constraints':constraints.summary(),'message':'有待核实的健康补充说明，请专业人员确认后再获取个性化食谱。'}
    selected,meta=rank(db,p,allowed,constraints,plan_date or dt.date.today(),meal_type,top_k=3)
    prioritized=[s['dish'] for s in selected]
    ids={d.id for d in prioritized}
    ordered=prioritized+[d for d in allowed if d.id not in ids]
    reasons={s['dish'].id:[reason.replace('老人','用户') for reason in _reasons(s,constraints,meta,meta['weights'])] for s in selected}
    return {'items':[dict(dish_dict(d),recommended=d.id in ids,reasons=reasons.get(d.id,[])) for d in ordered],
            'excluded':[{'id':x['dish'].id,'name':x['dish'].name,'reasons':x['reasons']} for x in excluded],
            'constraints':constraints.summary(),'message':'先核对过敏与饮食限制，再结合历史偏好、营养与菜品搭配排序。'}

class PlanIn(BaseModel):
    expected_revision:str|None=Field(None,max_length=50)
    plan_date:dt.date
    meal_type:Meal
    dish_ids:list[int]=Field(min_length=1,max_length=5)

def plan_dict(db,row):
    c=compile_for(db,row.profile_id)
    dishes=[]
    for did in row.dish_ids:
        d=db.get(Dish,did)
        if d:
            ok,reasons=check_dish(c,d)
            dishes.append(dict(dish_dict(d),eligible=ok and d.status=='active' and not unknown_risk(db,row.profile_id),warnings=reasons))
    return {'id':row.id,'revision':row.updated_at.isoformat(),'plan_date':row.plan_date.isoformat(),'meal_type':row.meal_type,'items':dishes}

@router.get('/plans/{profile_id}')
def plans(profile_id:int,plan_date:dt.date,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    person(db,user,profile_id)
    rows=db.scalars(select(PersonalMealPlan).where(PersonalMealPlan.profile_id==profile_id,PersonalMealPlan.plan_date==plan_date)).all()
    return [plan_dict(db,r) for r in rows]

@router.put('/plans/{profile_id}')
def save_plan(profile_id:int,body:PlanIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from ..services.care import lock
    lock(db)
    ensure_person(db,user,profile_id,'manage')
    if body.plan_date<dt.date.today():raise HTTPException(400,'不能修改过去日期的膳食计划')
    if db.get(DiningBinding,profile_id):raise HTTPException(409,'已绑定养老院，请通过院内选餐安排机构餐食')
    if unknown_risk(db,profile_id):raise HTTPException(409,'请先处理待核实的健康补充说明')
    constraints=compile_for(db,profile_id)
    from ..services.combos import check_combo
    chosen=[]
    for did in set(body.dish_ids):
        d=db.get(Dish,did)
        if not d or d.status!='active':raise HTTPException(400,'所选食谱不存在或已停用')
        ok,reasons=check_dish(constraints,d)
        if not ok:raise HTTPException(400,'所选食谱不符合饮食限制：'+d.name+'，'+'；'.join(reasons))
        chosen.append(d)
    errors=check_combo(chosen,body.meal_type)
    if errors:raise HTTPException(400,'；'.join(errors))
    row=db.scalar(select(PersonalMealPlan).where(PersonalMealPlan.profile_id==profile_id,PersonalMealPlan.plan_date==body.plan_date,PersonalMealPlan.meal_type==body.meal_type))
    if body.expected_revision is not None and body.expected_revision!=(row.updated_at.isoformat() if row else ''):
        raise HTTPException(409,'计划已被修改，请刷新首页，核对后再操作')
    if not row:row=PersonalMealPlan(profile_id=profile_id,plan_date=body.plan_date,meal_type=body.meal_type);db.add(row)
    row.dish_ids=list(dict.fromkeys(body.dish_ids));row.updated_by=user.id
    audit(db,user,'personal.plan',profile_id,{'date':str(body.plan_date),'meal':body.meal_type,'dish_ids':row.dish_ids});db.commit();db.refresh(row)
    return plan_dict(db,row)

@router.delete('/plans/{profile_id}/{plan_id}')
def delete_plan(profile_id:int,plan_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user),expected_revision:str|None=None):
    from ..services.care import lock
    lock(db)
    ensure_person(db,user,profile_id,'manage');row=db.get(PersonalMealPlan,plan_id)
    if not row or row.profile_id!=profile_id:raise HTTPException(404,'计划不存在')
    if expected_revision is not None and expected_revision!=row.updated_at.isoformat():
        raise HTTPException(409,'计划发生变化，请重新核对')
    if row.plan_date<dt.date.today():raise HTTPException(409,'历史计划不可删除')
    db.delete(row);audit(db,user,'personal.plan.delete',plan_id,{});db.commit();return {'ok':True}

class FoodItem(BaseModel):
    name:str=Field(min_length=1,max_length=80)
    dish_id:int|None=None
    servings:float=Field(default=1,ge=0,le=10)


@router.get("/intake/{profile_id}")
def intake(profile_id:int, day:dt.date, db:Session=Depends(get_db), user:User=Depends(get_current_user)):
    person(db,user,profile_id)
    from ..models import DishNutrition
    fields = ("energy_kcal","protein_g","fat_g","carb_g","sodium_mg")
    totals = {field:0.0 for field in fields}
    missing = []
    count = 0
    for record in db.scalars(select(PersonalFoodRecord).where(
            PersonalFoodRecord.profile_id==profile_id, PersonalFoodRecord.record_date==day)):
        for item in record.items:
            if item['servings']==0:continue
            n = db.get(DishNutrition,item["dish_id"]) if item.get("dish_id") else None
            if not n or any(getattr(n,field) is None for field in fields):
                missing.append(item["name"])
                continue
            count += 1
            for field in fields:
                totals[field] += float(getattr(n,field))*item["servings"]
    return dict(count=count, missing=missing, totals={k:round(v,1) for k,v in totals.items()})

class RecordIn(BaseModel):
    expected_revision:str|None=Field(None,max_length=50)
    create_only:bool=False
    record_date:dt.date
    meal_type:Meal
    items:list[FoodItem]=Field(min_length=1,max_length=20)
    note:str=Field(default='',max_length=1000)
    feeling:Literal['like','normal','dislike']='normal'

@router.get('/records/{profile_id}')
def records(profile_id:int,record_date:dt.date,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    person(db,user,profile_id)
    return [{'id':r.id,'revision':r.updated_at.isoformat(),'record_date':r.record_date.isoformat(),'meal_type':r.meal_type,'items':r.items,'note':r.note,'feeling':r.feeling} for r in db.scalars(select(PersonalFoodRecord).where(PersonalFoodRecord.profile_id==profile_id,PersonalFoodRecord.record_date==record_date)).all()]

@router.delete('/records/{profile_id}/{record_id}')
def delete_record(profile_id:int,record_id:int,expected_revision:str,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from ..services.care import lock
    lock(db)
    ensure_person(db,user,profile_id,'manage')
    row=db.get(PersonalFoodRecord,record_id)
    if not row or row.profile_id!=profile_id:raise HTTPException(404,'记录不存在')
    if row.updated_at.isoformat()!=expected_revision:raise HTTPException(409,'记录已更新，请重新核对')
    db.delete(row)
    audit(db,user,'personal.food_record.delete',profile_id,{'record':record_id})
    db.commit()
    return {'ok':True}

@router.put('/records/{profile_id}')
def save_record(profile_id:int,body:RecordIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from ..services.care import lock
    lock(db)
    ensure_person(db,user,profile_id,'manage')
    if body.record_date>dt.date.today():raise HTTPException(400,'不能记录未来的实际饮食')
    row=db.scalar(select(PersonalFoodRecord).where(PersonalFoodRecord.profile_id==profile_id,PersonalFoodRecord.record_date==body.record_date,PersonalFoodRecord.meal_type==body.meal_type))
    if row and body.create_only:
        raise HTTPException(409,'这餐已有记录，原记录已保留，请先核对。')
    if body.expected_revision is not None and body.expected_revision!=(row.updated_at.isoformat() if row else ''):
        raise HTTPException(409,'记录已变化，请重新核对。')
    if not row:row=PersonalFoodRecord(profile_id=profile_id,record_date=body.record_date,meal_type=body.meal_type);db.add(row)
    items=[]
    for item in body.items:
        name=item.name.strip()
        if not name:raise HTTPException(400,'食物名称不能为空')
        if item.dish_id:
            dish=db.get(Dish,item.dish_id)
            if not dish:raise HTTPException(400,'食谱不存在')
            name=dish.name
        items.append({'name':name,'dish_id':item.dish_id,'servings':item.servings})
    row.items=items;row.note=body.note.strip();row.feeling=body.feeling;row.updated_by=user.id
    audit(db,user,'personal.food_record',profile_id,{'date':str(body.record_date),'meal':body.meal_type});db.commit();return {'ok':True}
