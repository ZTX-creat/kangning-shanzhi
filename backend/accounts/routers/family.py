from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import select,ForeignKey,String,Index,text
from sqlalchemy.orm import Mapped,mapped_column,Session
from sqlalchemy.exc import IntegrityError
from ..models import Base,TS,User,ElderlyProfile
from ..db import get_db
from ..deps import get_current_user
from ..dining_models import FamilyLink,DiningBinding,DiningInstitution
from .dining import audit

class FamilyInvitation(Base,TS):
    __tablename__='family_invitation'
    id:Mapped[int]=mapped_column(primary_key=True)
    family_id:Mapped[int]=mapped_column(ForeignKey('app_user.id'))
    profile_id:Mapped[int]=mapped_column(ForeignKey('elderly_profile.id'))
    relationship:Mapped[str]=mapped_column(String(30))
    status:Mapped[str]=mapped_column(String(20),default='pending')
    __table_args__=(Index('uq_family_pending', 'family_id','profile_id',unique=True,sqlite_where=text("status = 'pending'")),)

router=APIRouter(prefix='/family',tags=['家人授权与消息'])
class InviteIn(BaseModel):
    username:str=Field(min_length=1,max_length=64)
    relationship:str=Field(min_length=1,max_length=30)
class DecideIn(BaseModel):
    approve:bool

def describe(db,r):
    p=db.get(ElderlyProfile,r.profile_id);f=db.get(User,r.family_id)
    return dict(id=r.id,profile_id=p.id,name=p.user.real_name,family_name=f.real_name,relationship=r.relationship,status=r.status,created_at=r.created_at.isoformat())

@router.post('/invitations')
def invite(body:InviteIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    if 'family' not in {r.code for r in user.roles}:raise HTTPException(403,'请使用家属账号')
    target=db.scalar(select(User).where(User.username==body.username.strip()))
    if not target or not target.elder or target.id==user.id:raise HTTPException(400,'请核对家人的用户账号')
    if not body.relationship.strip():raise HTTPException(400,'请填写与家人的关系')
    pid=target.elder.id
    if db.get(FamilyLink,(user.id,pid)):raise HTTPException(409,'已经关联该家人')
    row=FamilyInvitation(family_id=user.id,profile_id=pid,relationship=body.relationship.strip());db.add(row)
    try:db.flush()
    except IntegrityError:db.rollback();raise HTTPException(409,'已有待确认的申请')
    audit(db,user,'family.invite',pid,{'request_id':row.id});db.commit();return describe(db,row)

@router.get('/messages')
def messages(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    pid=user.elder.id if user.elder else -1
    rows=db.scalars(select(FamilyInvitation).where((FamilyInvitation.profile_id==pid)|(FamilyInvitation.family_id==user.id)).order_by(FamilyInvitation.id.desc())).all()
    return [dict(describe(db,r),can_decide=r.profile_id==pid and r.status=='pending') for r in rows]

@router.put('/invitations/{request_id}')
def decide(request_id:int,body:DecideIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    r=db.get(FamilyInvitation,request_id)
    if not r or not user.elder or r.profile_id!=user.elder.id:raise HTTPException(403,'仅被邀请本人可以确认授权')
    if r.status!='pending':raise HTTPException(409,'该申请已经处理')
    # Conditional update makes repeated acceptance/rejection deterministic.
    from sqlalchemy import update
    result=db.execute(update(FamilyInvitation).where(FamilyInvitation.id==r.id,FamilyInvitation.status=='pending').values(status='approved' if body.approve else 'rejected'))
    if not result.rowcount:raise HTTPException(409,'该申请已经处理')
    if body.approve and not db.get(FamilyLink,(r.family_id,r.profile_id)):db.add(FamilyLink(user_id=r.family_id,elder_id=r.profile_id))
    audit(db,user,'family.consent',r.profile_id,{'approve':body.approve,'family_id':r.family_id});db.commit();return {'ok':True}

@router.get('/connections')
def connections(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    family='family' in {r.code for r in user.roles};pid=user.elder.id if user.elder else -1
    links=db.scalars(select(FamilyLink).where(FamilyLink.user_id==user.id if family else FamilyLink.elder_id==pid)).all()
    out=[]
    for link in links:
        p=db.get(ElderlyProfile,link.elder_id);f=db.get(User,link.user_id)
        record=db.scalar(select(FamilyInvitation).where(FamilyInvitation.family_id==f.id,FamilyInvitation.profile_id==p.id,FamilyInvitation.status.in_(['approved','configured'])).order_by(FamilyInvitation.id.desc()))
        b=db.get(DiningBinding,p.id);inst=db.get(DiningInstitution,b.institution_id) if b else None
        out.append(dict(profile_id=p.id,family_id=f.id,name=p.user.real_name,family_name=f.real_name,relationship=record.relationship if record else '待补充',institution=inst.name if inst else '未绑定养老机构',status='已授权',source=('预设关联' if record.status=='configured' else '本人确认') if record else '已有管理员授权'))
    return out

@router.delete('/connections/{family_id}/{profile_id}')
def revoke(family_id:int,profile_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    if user.id!=family_id and (not user.elder or user.elder.id!=profile_id):raise HTTPException(403,'只能解除本人关联')
    link=db.get(FamilyLink,(family_id,profile_id))
    if not link:raise HTTPException(404,'关联不存在')
    db.delete(link)
    for r in db.scalars(select(FamilyInvitation).where(FamilyInvitation.family_id==family_id,FamilyInvitation.profile_id==profile_id,FamilyInvitation.status.in_(['approved','configured','pending']))):r.status='revoked'
    audit(db,user,'family.revoke',profile_id,{'family_id':family_id});db.commit();return {'ok':True}
