import datetime as dt
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import select,update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..db import get_db
from ..deps import get_current_user,require_roles
from ..security import hash_password
from ..models import User,Role,ElderlyProfile,HealthProfile,DictItem,UserAllergen,UserRestriction,Severity,RestrictionSource,Dish
from ..dining_models import DiningBinding,DiningInstitution,HealthSubmission
from ..institution_models import InstitutionDirectory
from ..supplier_models import SupplierAccount,SupplierProduct
from ..nutrition_models import NutritionAccount,NutritionInstitution,NutritionService,NutritionDishCheck
from ..services.nutrition import approved,require_nutritionist,allowed_profile_ids,institution_ids,ensure_scope
from ..services.serialize import elder_detail,dish_dict
from ..services.supplier import owned_institution
from .dining import audit

router=APIRouter(prefix='/nutrition',tags=['营养师服务与授权'])
admin=require_roles('admin')
class ApplicationIn(BaseModel):
    name:str=Field(min_length=1,max_length=64)
    contact:str=Field(min_length=3,max_length=80)
    qualification:str=Field(min_length=5,max_length=500)
    certificate_no:str=Field(min_length=3,max_length=100)
    bio:str=Field(default='',max_length=500)
class RegisterIn(ApplicationIn):
    username:str=Field(min_length=3,max_length=64,pattern=r'^[a-zA-Z0-9_]+$')
    password:str=Field(min_length=8,max_length=128)
def account_out(a):return {k:getattr(a,k) for k in ['user_id','name','contact','qualification','certificate_no','bio','status','review_note']}
def validate_fields(b):
    if any(not getattr(b,k).strip() for k in ['name','contact','qualification','certificate_no']):raise HTTPException(400,'请完整填写资质资料')
@router.post('/register')
def register(b:RegisterIn,db:Session=Depends(get_db)):
    validate_fields(b)
    if db.scalar(select(User).where(User.username==b.username)):raise HTTPException(409,'账号已存在')
    role=db.scalar(select(Role).where(Role.code=='dietitian'))
    if not role:role=Role(code='dietitian',name='营养师');db.add(role);db.flush()
    u=User(username=b.username,real_name=b.name.strip(),password_hash=hash_password(b.password),roles=[role]);db.add(u);db.flush()
    a=NutritionAccount(user_id=u.id,**{k:v.strip() for k,v in b.model_dump(exclude={'username','password'}).items()});db.add(a)
    try:db.commit()
    except IntegrityError:db.rollback();raise HTTPException(409,'账号已存在')
    return {'status':'pending'}
@router.get('/me')
def me(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    a=db.get(NutritionAccount,user.id)
    if not a:raise HTTPException(403,'请使用营养师注册账号')
    return account_out(a)
@router.put('/application')
def update_application(b:ApplicationIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    a=db.get(NutritionAccount,user.id)
    if not a:raise HTTPException(403,'营养师账号不存在')
    validate_fields(b)
    for k,v in b.model_dump().items():setattr(a,k,v.strip())
    a.status='pending';a.review_note='';user.real_name=a.name
    audit(db,user,'nutrition.application',user.id,{'status':'pending'});db.commit();return account_out(a)
@router.get('/applications')
def applications(db:Session=Depends(get_db),user:User=Depends(admin)):
    return [dict(account_out(a),username=db.get(User,a.user_id).username) for a in db.scalars(select(NutritionAccount).order_by(NutritionAccount.created_at.desc()))]
class DecisionIn(BaseModel):
    approve:bool
    note:str=Field(min_length=1,max_length=500)
@router.put('/applications/{user_id}')
def review_application(user_id:int,b:DecisionIn,db:Session=Depends(get_db),user:User=Depends(admin)):
    if not b.note.strip():raise HTTPException(400,'请填写审核意见')
    r=db.execute(update(NutritionAccount).where(NutritionAccount.user_id==user_id,NutritionAccount.status=='pending').values(status='approved' if b.approve else 'rejected',review_note=b.note.strip()))
    if not r.rowcount:raise HTTPException(409,'申请已处理或不存在')
    audit(db,user,'nutrition.qualification.review',user_id,{'approved':b.approve,'note':b.note});db.commit();return {'ok':True}
@router.get('/directory')
def directory(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return [dict(id=a.user_id,name=a.name,bio=a.bio,qualification_status='已通过资质审核') for a in db.scalars(select(NutritionAccount).where(NutritionAccount.status=='approved')) if approved(db,a.user_id)]
@router.get('/services/{profile_id}')
def services(profile_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from ..services.dining import ensure_person
    ensure_person(db,user,profile_id);binding=db.get(DiningBinding,profile_id)
    if binding:
        rows=db.scalars(select(NutritionInstitution).where(NutritionInstitution.institution_id==binding.institution_id,NutritionInstitution.status=='active')).all()
        return dict(bound=True,items=[dict(id=r.nutritionist_id,name=db.get(NutritionAccount,r.nutritionist_id).name,status='active',source='所属养老院') for r in rows if approved(db,r.nutritionist_id)])
    return dict(bound=False,items=[dict(id=r.nutritionist_id,name=db.get(NutritionAccount,r.nutritionist_id).name,status=r.status,available=approved(db,r.nutritionist_id),source='本人授权') for r in db.scalars(select(NutritionService).where(NutritionService.profile_id==profile_id))])
class ConsentIn(BaseModel):agree:bool
@router.put('/services/{profile_id}/{nutritionist_id}')
def consent(profile_id:int,nutritionist_id:int,b:ConsentIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    if not user.elder or user.elder.id!=profile_id:raise HTTPException(403,'仅本人可以确认或解除营养服务授权')
    if db.get(DiningBinding,profile_id):raise HTTPException(409,'已绑定养老院，由所属机构确认负责的营养师')
    if b.agree and not approved(db,nutritionist_id):raise HTTPException(400,'营养师当前不可提供服务')
    a=db.get(NutritionAccount,nutritionist_id)
    if not a:raise HTTPException(404,'营养师不存在')
    row=db.get(NutritionService,(nutritionist_id,profile_id))
    if not row:row=NutritionService(nutritionist_id=nutritionist_id,profile_id=profile_id);db.add(row)
    row.status='active' if b.agree else 'revoked'
    audit(db,user,'nutrition.consent',profile_id,{'nutritionist_id':nutritionist_id,'agree':b.agree});db.commit();return {'status':row.status}

class JoinIn(BaseModel):
    institution_id:int
    note:str=Field(min_length=1,max_length=500)
@router.post('/institution-requests')
def join(b:JoinIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    require_nutritionist(db,user);inst=db.get(DiningInstitution,b.institution_id);meta=db.get(InstitutionDirectory,b.institution_id)
    if not inst or not inst.active or not meta or meta.kind!='nursing_home':raise HTTPException(400,'请选择已登记养老机构')
    if not b.note.strip():raise HTTPException(400,'请填写服务说明')
    r=db.get(NutritionInstitution,(user.id,inst.id))
    if r and r.status in {'active','pending'}:raise HTTPException(409,'已有服务关系或待确认申请')
    if not r:r=NutritionInstitution(nutritionist_id=user.id,institution_id=inst.id);db.add(r)
    r.status='pending';r.note=b.note.strip();r.review_note='';audit(db,user,'nutrition.institution.request',inst.id,{});db.commit();return {'status':'pending'}
def join_out(db,r):return dict(nutritionist_id=r.nutritionist_id,name=db.get(NutritionAccount,r.nutritionist_id).name,institution_id=r.institution_id,institution_name=db.get(DiningInstitution,r.institution_id).name,status=r.status,note=r.note,review_note=r.review_note)
@router.get('/institution-requests')
def joins(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    a=db.get(NutritionAccount,user.id)
    if a:rows=db.scalars(select(NutritionInstitution).where(NutritionInstitution.nutritionist_id==user.id)).all()
    else:
        supplier=owned_institution(db,user)
        rows=db.scalars(select(NutritionInstitution).where(NutritionInstitution.institution_id==supplier.institution_id)).all()
    return [join_out(db,r) for r in rows]
@router.put('/institution-requests/{nutritionist_id}')
def decide_join(nutritionist_id:int,b:DecisionIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    supplier=owned_institution(db,user)
    if supplier.kind!='nursing_home':raise HTTPException(403,'仅养老院确认本院营养师')
    if not b.note.strip():raise HTTPException(400,'请填写确认依据或解除原因')
    r=db.get(NutritionInstitution,(nutritionist_id,supplier.institution_id))
    if not r or r.status not in {'pending','active'} or (r.status=='active' and b.approve):raise HTTPException(409,'申请已处理或不存在')
    if b.approve and not approved(db,nutritionist_id):raise HTTPException(409,'营养师资质当前不可用')
    old=r.status;status='active' if b.approve else ('revoked' if old=='active' else 'rejected')
    claim=db.execute(update(NutritionInstitution).where(NutritionInstitution.nutritionist_id==nutritionist_id,NutritionInstitution.institution_id==supplier.institution_id,NutritionInstitution.status==old).values(status=status,review_note=b.note.strip()))
    if not claim.rowcount:raise HTTPException(409,'状态已改变，请刷新')
    audit(db,user,'nutrition.institution.confirm',supplier.institution_id,{'nutritionist_id':nutritionist_id,'status':status});db.commit();return {'status':status}

@router.get('/people')
def people(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    require_nutritionist(db,user);ids=allowed_profile_ids(db,user.id);out=[]
    for p in db.scalars(select(ElderlyProfile).where(ElderlyProfile.id.in_(ids))):
        if not p.user.is_active:continue
        b=db.get(DiningBinding,p.id);out.append(dict(id=p.id,name=p.user.real_name,institution=db.get(DiningInstitution,b.institution_id).name if b else '普通用户 · 本人授权'))
    return out
@router.get('/people/{profile_id}')
def person(profile_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    ensure_scope(db,user,profile_id);return elder_detail(db.get(ElderlyProfile,profile_id))
class TargetsIn(BaseModel):
    target_energy_kcal:float=Field(gt=0,le=10000)
    target_protein_g:float=Field(gt=0,le=500)
    target_sodium_mg:float=Field(gt=0,le=20000)
    note:str=Field(min_length=1,max_length=1000)
@router.put('/people/{profile_id}/targets')
def targets(profile_id:int,b:TargetsIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    ensure_scope(db,user,profile_id)
    if not b.note.strip():raise HTTPException(400,'请填写制定依据')
    p=db.get(ElderlyProfile,profile_id);h=p.health or HealthProfile(elder_id=profile_id);db.add(h)
    before={k:getattr(h,k) for k in ['target_energy_kcal','target_protein_g','target_sodium_mg']}
    for k,v in b.model_dump(exclude={'note'}).items():setattr(h,k,v)
    h.nutrition_note=b.note;h.updated_by=user.id;audit(db,user,'nutrition.targets',profile_id,{'before':{k:float(v) if v is not None else None for k,v in before.items()},'note':b.note});db.commit();return {'ok':True}
class ConstraintsIn(BaseModel):
    allergens:list[str]=Field(default_factory=list,max_length=30)
    restrictions:list[str]=Field(default_factory=list,max_length=30)
    note:str=Field(min_length=1,max_length=1000)
@router.put('/people/{profile_id}/constraints')
def constraints(profile_id:int,b:ConstraintsIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    ensure_scope(db,user,profile_id)
    if not b.note.strip():raise HTTPException(400,'请填写专业核验依据')
    for kind,values in [('allergen',b.allergens),('restriction',b.restrictions)]:
        known=set(db.scalars(select(DictItem.code).where(DictItem.dict_type==kind,DictItem.is_active==True)))
        if not set(values)<=known:raise HTTPException(400,'存在无效的过敏或限制项目')
    olda=list(db.scalars(select(UserAllergen).where(UserAllergen.elder_id==profile_id)));oldr=list(db.scalars(select(UserRestriction).where(UserRestriction.elder_id==profile_id)))
    for a in olda:a.is_active=a.allergen_code in b.allergens
    for code in set(b.allergens):
        a=next((a for a in olda if a.allergen_code==code),None)
        if not a:a=UserAllergen(elder_id=profile_id,allergen_code=code);db.add(a)
        a.is_active=True;a.severity=Severity.must;a.confirmed_by=user.id
    for r in oldr:r.is_active=False
    for code in set(b.restrictions):db.add(UserRestriction(elder_id=profile_id,restriction_code=code,source=RestrictionSource.dietitian,severity=Severity.must,confirmed_by=user.id,note=b.note))
    audit(db,user,'nutrition.constraints',profile_id,b.model_dump());db.commit();return {'ok':True}
@router.get('/submissions')
def submissions(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    require_nutritionist(db,user);ids=allowed_profile_ids(db,user.id)
    return [dict(id=s.id,profile_id=s.elder_id,name=db.get(ElderlyProfile,s.elder_id).user.real_name,allergens=s.allergens,restrictions=s.restrictions,note=s.note,status=s.status,review_note=s.review_note) for s in db.scalars(select(HealthSubmission).where(HealthSubmission.elder_id.in_(ids)).order_by(HealthSubmission.id.desc()))]
@router.put('/submissions/{submission_id}')
def review_submission(submission_id:int,b:DecisionIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    s=db.get(HealthSubmission,submission_id)
    if not s:raise HTTPException(404,'补充记录不存在')
    ensure_scope(db,user,s.elder_id)
    from .dining import review,ReviewIn
    return review(submission_id,ReviewIn(approve=b.approve,note=b.note),db,user)
@router.get('/assessment/{profile_id}')
def assessment(profile_id:int,menu_date:dt.date,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    ensure_scope(db,user,profile_id)
    from .dining import menus
    from .personal import recommendations, unknown_risk
    from ..services.meal_analysis import analyze
    analysis = analyze(db, profile_id, menu_date)
    if unknown_risk(db,profile_id):
        return dict(mode='institution', meals=[], analysis=analysis, note='健康说明待核实，暂缓推荐。下方仅统计已有记录。')
    result=menus(profile_id,menu_date,db,user)
    if not result['context']['active']:
        r=recommendations(profile_id,meal_type='lunch',plan_date=menu_date,q='',category='',db=db,user=user)
        return dict(mode='personal',items=r['items'],excluded=r['excluded'],analysis=analysis,note='居家食谱按当前档案筛选。')
    return dict(mode='institution',meals=result['meals'],analysis=analysis,note='机构菜单按当前档案筛选，已售罄菜品不在候选中。')
@router.get('/dishes')
def dishes(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    require_nutritionist(db,user);iids=institution_ids(db,user.id);owners={p.dish_id:p.institution_id for p in db.scalars(select(SupplierProduct))};out=[]
    for d in db.scalars(select(Dish).where(Dish.status=='active')):
        if d.id in owners and owners[d.id] not in iids:continue
        last=db.scalar(select(NutritionDishCheck).where(NutritionDishCheck.dish_id==d.id).order_by(NutritionDishCheck.id.desc()))
        out.append(dict(dish_dict(d),institution=db.get(DiningInstitution,owners[d.id]).name if d.id in owners else '平台食谱',check_status=last.status if last else 'unchecked',check_note=last.note if last else ''))
    return out
class DishCheckIn(BaseModel):
    status:Literal['verified','needs_revision']
    note:str=Field(min_length=1,max_length=1000)
@router.post('/dishes/{dish_id}/checks')
def dish_check(dish_id:int,b:DishCheckIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    require_nutritionist(db,user);p=db.get(SupplierProduct,dish_id);d=db.get(Dish,dish_id)
    if not d or (p and p.institution_id not in institution_ids(db,user.id)):raise HTTPException(403,'不在您的菜品核对范围内')
    if not b.note.strip():raise HTTPException(400,'请填写核对依据')
    if b.status=='verified' and (not d.allergen_checked or d.texture_level is None or not d.nutrition or any(getattr(d.nutrition,k) is None for k in ['energy_kcal','protein_g','fat_g','carb_g','sugar_g','sodium_mg'])):raise HTTPException(400,'信息不完整，不能标记已核对')
    db.add(NutritionDishCheck(nutritionist_id=user.id,dish_id=dish_id,status=b.status,note=b.note));audit(db,user,'nutrition.dish.check',dish_id,b.model_dump());db.commit();return {'ok':True}
