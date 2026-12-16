from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Query
from pydantic import BaseModel,Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..db import get_db
from ..deps import get_current_user,require_roles
from ..models import User,ElderlyProfile
from ..dining_models import DiningInstitution,DiningBinding,DiningPreference
from ..institution_models import InstitutionDirectory,InstitutionBindingRequest
from ..services.dining import ensure_person
from .dining import audit

router=APIRouter(prefix='/institutions',tags=['机构查询与绑定申请'])
admin=require_roles('admin')

def entry(db,i):
    meta=db.get(InstitutionDirectory,i.id)
    return {'id':i.id,'name':i.name,'address':i.address,'delivery':i.delivery,'community':i.community,
            'active':i.active,'kind':meta.kind if meta else 'meal_provider',
            'description':meta.description if meta else '',
            'binding_open':bool(i.active and meta and meta.binding_open and meta.kind=='nursing_home')}

@router.get('/directory')
def directory(q:str=Query('',max_length=100),kind:Literal['all','nursing_home','meal_provider']='all',db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    sql=select(DiningInstitution).where(DiningInstitution.active==True)
    if q.strip():sql=sql.where(DiningInstitution.name.contains(q.strip())|DiningInstitution.address.contains(q.strip()))
    rows=[entry(db,i) for i in db.scalars(sql.order_by(DiningInstitution.id)).all()]
    if kind!='all':rows=[x for x in rows if x['kind']==kind]
    return {'items':rows,'total':len(rows)}

@router.get('/directory/{institution_id}')
def detail(institution_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    i=db.get(DiningInstitution,institution_id)
    if not i or not i.active:raise HTTPException(404,'该机构未登记或已停止服务')
    return entry(db,i)

class DirectoryIn(BaseModel):
    kind:Literal['nursing_home','meal_provider']
    description:str=Field(default='',max_length=500)
    binding_open:bool=False

@router.put('/directory/{institution_id}')
def edit(institution_id:int,body:DirectoryIn,db:Session=Depends(get_db),user:User=Depends(admin)):
    if not db.get(DiningInstitution,institution_id):raise HTTPException(404,'机构未登记，请先新增机构')
    meta=db.get(InstitutionDirectory,institution_id)
    if not meta:meta=InstitutionDirectory(institution_id=institution_id);db.add(meta)
    meta.kind=body.kind;meta.description=body.description.strip();meta.binding_open=body.binding_open and body.kind=='nursing_home'
    audit(db,user,'institution.directory',institution_id,body.model_dump());db.commit();return {'ok':True}

def request_dict(db,r):
    i=db.get(DiningInstitution,r.institution_id);p=db.get(ElderlyProfile,r.profile_id)
    return {'id':r.id,'profile_id':r.profile_id,'profile_name':p.user.real_name if p else '',
            'institution_id':r.institution_id,'institution_name':i.name if i else '',
            'resident_name':r.resident_name,'contact':r.contact,'note':r.note,'status':r.status,
            'review_note':r.review_note,'created_at':r.created_at.isoformat()}

class RequestIn(BaseModel):
    institution_id:int
    resident_name:str=Field(min_length=1,max_length=80)
    contact:str=Field(min_length=1,max_length=80)
    note:str=Field(default='',max_length=500)

@router.post('/binding-requests/{profile_id}')
def request_binding(profile_id:int,body:RequestIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    ensure_person(db,user,profile_id,'manage')
    if not db.get(ElderlyProfile,profile_id):raise HTTPException(404,'用户档案不存在')
    inst=db.get(DiningInstitution,body.institution_id)
    if not inst or not entry(db,inst)['binding_open']:raise HTTPException(400,'该机构未登记、未开放养老院绑定或已停止服务')
    if not body.resident_name.strip() or not body.contact.strip():raise HTTPException(400,'请填写入住人姓名和联系方式')
    bound=db.get(DiningBinding,profile_id)
    if bound and bound.institution_id==inst.id:raise HTTPException(409,'已绑定该养老院，无需重复申请')
    if db.scalar(select(InstitutionBindingRequest).where(InstitutionBindingRequest.profile_id==profile_id,InstitutionBindingRequest.status=='pending')):raise HTTPException(409,'已有待审核的机构绑定申请，请等待处理或先撤销')
    row=InstitutionBindingRequest(profile_id=profile_id,institution_id=inst.id,previous_institution_id=bound.institution_id if bound else None,submitted_by=user.id,resident_name=body.resident_name.strip(),contact=body.contact.strip(),note=body.note.strip())
    db.add(row)
    try:db.flush()
    except IntegrityError:db.rollback();raise HTTPException(409,'已有待审核的绑定申请')
    audit(db,user,'institution.binding.request',row.id,{'profile_id':profile_id,'institution_id':inst.id});db.commit();return request_dict(db,row)

@router.get('/binding-requests/{profile_id}')
def history(profile_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    ensure_person(db,user,profile_id)
    return [request_dict(db,r) for r in db.scalars(select(InstitutionBindingRequest).where(InstitutionBindingRequest.profile_id==profile_id).order_by(InstitutionBindingRequest.id.desc())).all()]

@router.delete('/binding-requests/{profile_id}/{request_id}')
def cancel(profile_id:int,request_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    ensure_person(db,user,profile_id,'manage');r=db.get(InstitutionBindingRequest,request_id)
    if not r or r.profile_id!=profile_id:raise HTTPException(404,'申请不存在')
    if r.status!='pending':raise HTTPException(409,'申请已处理，不能撤销')
    r.status='cancelled';audit(db,user,'institution.binding.cancel',r.id,{});db.commit();return {'ok':True}

@router.get('/binding-reviews')
def reviews(db:Session=Depends(get_db),user:User=Depends(admin)):
    return [request_dict(db,r) for r in db.scalars(select(InstitutionBindingRequest).order_by(InstitutionBindingRequest.id.desc())).all()]

class ReviewIn(BaseModel):
    approve:bool
    note:str=Field(min_length=1,max_length=500)

@router.put('/binding-reviews/{request_id}')
def review(request_id:int,body:ReviewIn,db:Session=Depends(get_db),user:User=Depends(admin)):
    r=db.get(InstitutionBindingRequest,request_id)
    if not r:raise HTTPException(404,'申请不存在')
    if r.status!='pending':raise HTTPException(409,'申请已经处理')
    if not body.note.strip():raise HTTPException(400,'请填写核实依据或驳回原因')
    if body.approve:
        inst=db.get(DiningInstitution,r.institution_id)
        if not inst or not entry(db,inst)['binding_open']:raise HTTPException(409,'机构已停用或停止接受绑定')
        bound=db.get(DiningBinding,r.profile_id)
        if (bound.institution_id if bound else None)!=r.previous_institution_id:raise HTTPException(409,'绑定关系已变更，请驳回旧申请后重新提交')
        if bound:bound.institution_id=inst.id
        else:db.add(DiningBinding(elder_id=r.profile_id,institution_id=inst.id))
        preference=db.get(DiningPreference,r.profile_id)
        if preference:db.delete(preference)
    r.status='approved' if body.approve else 'rejected';r.reviewed_by=user.id;r.review_note=body.note.strip()
    audit(db,user,'institution.binding.review',r.id,{'approved':body.approve,'institution_id':r.institution_id,'note':body.note});db.commit();return {'ok':True}
