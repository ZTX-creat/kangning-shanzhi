import uuid
from typing import Literal
from urllib.parse import urlsplit
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import select,func
from sqlalchemy.orm import Session
from ..db import get_db
from ..deps import get_current_user,require_roles
from ..models import User,Dish,MealOrder
from ..nutrition_models import KnowledgeContent,ContentCategory,NutritionAccount
from ..supplier_models import SupplierAccount
from ..services.nutrition import require_nutritionist
from .dining import audit

router=APIRouter(prefix='/governance',tags=['内容与平台治理']);admin=require_roles('admin')
def content_out(c):return {k:getattr(c,k) for k in ['id','kind','category','title','summary','body','source','url','author_id','status','review_note']}
def published_contents(db):
    return [content_out(c) for c in db.scalars(select(KnowledgeContent).where(KnowledgeContent.status=='published').order_by(KnowledgeContent.created_at.desc())) if (db.get(ContentCategory,(c.kind,c.category)) and db.get(ContentCategory,(c.kind,c.category)).active)]
@router.get('/categories')
def categories(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return [dict(kind=c.kind,code=c.code,name=c.name,active=c.active) for c in db.scalars(select(ContentCategory))]
class CategoryIn(BaseModel):
    kind:Literal['dish','knowledge','lesson']
    code:str=Field(min_length=1,max_length=32,pattern=r'^[a-z][a-z0-9_]*$')
    name:str=Field(min_length=1,max_length=40)
    active:bool=True
@router.put('/categories')
def category(b:CategoryIn,db:Session=Depends(get_db),user:User=Depends(admin)):
    if not b.name.strip():raise HTTPException(400,'请填写分类名称')
    if b.kind=='dish' and b.code not in {'staple','meat','vegetable','soup','porridge','egg','bean','dessert'}:raise HTTPException(400,'菜谱分类代码需使用现有八类，名称可修改')
    if b.kind=='dish' and not b.active and db.scalar(select(Dish).where(Dish.category==b.code,Dish.status=='active')):raise HTTPException(409,'该分类仍有上架菜品，请先整理菜品')
    row=db.get(ContentCategory,(b.kind,b.code))
    if not row:row=ContentCategory(kind=b.kind,code=b.code);db.add(row)
    row.name=b.name.strip();row.active=b.active;audit(db,user,'category.update',0,b.model_dump());db.commit();return {'ok':True}
class ContentIn(BaseModel):
    kind:Literal['knowledge','lesson']
    category:str=Field(min_length=1,max_length=32)
    title:str=Field(min_length=1,max_length=100)
    summary:str=Field(min_length=1,max_length=300)
    body:list[str]=Field(min_length=1,max_length=30)
    source:str=Field(default='',max_length=200)
    url:str=Field(default='',max_length=500)
    submit:bool=False
def save_content(db,user,b,content_id=None):
    require_nutritionist(db,user)
    cat=db.get(ContentCategory,(b.kind,b.category))
    if not cat or not cat.active:raise HTTPException(400,'请选择有效内容分类')
    if not b.title.strip() or not b.summary.strip() or any(not x.strip() or len(x)>3000 for x in b.body):raise HTTPException(400,'请填写标题、简介和完整正文，每段不超过3000字')
    if b.kind=='knowledge' and (not b.source.strip() or not b.url.strip()):raise HTTPException(400,'饮食知识需标注来源和原文链接')
    if b.url and (urlsplit(b.url).scheme not in {'https','http'} or not urlsplit(b.url).netloc):raise HTTPException(400,'来源链接格式不正确')
    c=db.get(KnowledgeContent,content_id) if content_id else None
    if content_id and (not c or (c.author_id is not None and c.author_id!=user.id)):raise HTTPException(403,'只能维护本人撰写或尚未分配的内容')
    if not c:c=KnowledgeContent(id=uuid.uuid4().hex);db.add(c)
    for k,v in b.model_dump(exclude={'submit'}).items():setattr(c,k,v.strip() if isinstance(v,str) else v)
    c.body=[x.strip() for x in b.body];c.author_id=user.id;c.status='pending' if b.submit else 'draft';c.review_note=''
    audit(db,user,'content.submit' if b.submit else 'content.draft',0,{'content_id':c.id});db.commit();return content_out(c)
@router.get('/my-content')
def my_content(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    require_nutritionist(db,user)
    return [content_out(c) for c in db.scalars(select(KnowledgeContent).where((KnowledgeContent.author_id==user.id)|(KnowledgeContent.author_id==None)).order_by(KnowledgeContent.created_at.desc()))]
@router.post('/content')
def create(b:ContentIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):return save_content(db,user,b)
@router.put('/content/{content_id}')
def edit(content_id:str,b:ContentIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):return save_content(db,user,b,content_id)
@router.get('/content')
def all_content(db:Session=Depends(get_db),user:User=Depends(admin)):
    return [dict(content_out(c),author=db.get(User,c.author_id).real_name if c.author_id else '平台已有内容') for c in db.scalars(select(KnowledgeContent).order_by(KnowledgeContent.created_at.desc()))]
class ContentReviewIn(BaseModel):
    action:Literal['publish','reject','hide']
    note:str=Field(min_length=1,max_length=500)
@router.put('/content/{content_id}/review')
def review(content_id:str,b:ContentReviewIn,db:Session=Depends(get_db),user:User=Depends(admin)):
    c=db.get(KnowledgeContent,content_id)
    if not c:raise HTTPException(404,'内容不存在')
    if not b.note.strip():raise HTTPException(400,'请填写处理原因')
    if b.action in {'publish','reject'} and c.status!='pending':raise HTTPException(409,'仅待审核内容可通过或驳回')
    if b.action=='publish':
        from ..services.nutrition import approved
        if c.author_id and not approved(db,c.author_id):raise HTTPException(409,'作者资质不可用，不能发布')
        cat=db.get(ContentCategory,(c.kind,c.category))
        if not cat or not cat.active:raise HTTPException(409,'分类已停用')
    c.status={'publish':'published','reject':'rejected','hide':'hidden'}[b.action];c.review_note=b.note.strip()
    audit(db,user,'content.'+b.action,0,{'content_id':content_id,'note':b.note});db.commit();return {'ok':True}
@router.get('/dashboard')
def dashboard(db:Session=Depends(get_db),user:User=Depends(admin)):
    count=lambda model:db.scalar(select(func.count()).select_from(model))
    return dict(users=count(User),orders=count(MealOrder),supplier_pending=db.scalar(select(func.count()).select_from(SupplierAccount).where(SupplierAccount.status=='pending')),nutrition_pending=db.scalar(select(func.count()).select_from(NutritionAccount).where(NutritionAccount.status=='pending')),content_pending=db.scalar(select(func.count()).select_from(KnowledgeContent).where(KnowledgeContent.status=='pending')))
