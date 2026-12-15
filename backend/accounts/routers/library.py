from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel
from sqlalchemy import ForeignKey,String,select
from sqlalchemy.orm import Mapped,mapped_column,Session
from ..models import Base,TS,User,Dish
from ..db import get_db
from ..deps import get_current_user
from ..services.serialize import dish_dict

class LibraryMark(Base,TS):
    __tablename__='library_mark'
    user_id:Mapped[int]=mapped_column(ForeignKey('app_user.id'),primary_key=True)
    target_type:Mapped[str]=mapped_column(String(16),primary_key=True)
    target_id:Mapped[str]=mapped_column(String(40),primary_key=True)
    kind:Mapped[str]=mapped_column(String(16),primary_key=True)

ARTICLES=[
 dict(id='variety',kind='knowledge',title='一餐搭配，从食物多样开始',summary='认识不同食物类别，搭配每日三餐。',body=['规划三餐时，可以关注主食、蔬菜和蛋白质食物等不同类别，避免总是重复少数食物。','在平台挑选食谱时，可切换主食、荤菜、素菜等分类，再结合自己的饮食限制安排。'],source='中国营养学会《中国居民膳食指南（2022）》',url='https://dg.cnsoc.org/article/04/D5ZFYyhzTgmHGvOsfS-1hg.html'),
 dict(id='regular',kind='knowledge',title='给三餐留出固定时间',summary='保持规律，留意每餐的实际感受。',body=['尽量保持稳定的进餐安排，避免一顿不吃、下一顿又吃得过多。','膳食计划用于提前安排；吃完后再记录实际食物、份量和感受。'],source='中国营养学会《规律进餐，足量饮水》',url='https://dg.cnsoc.org/article/04/wDCyy7cWSJCN6pwKHOo5Dw.html'),
 dict(id='labels',kind='knowledge',title='选购食品时，多看一眼标签',summary='查看配料、营养信息和保质期。',body=['选购包装食品时，可查看配料表、营养成分表、保存条件和保质期，不只依赖包装宣传。','有过敏或其他饮食限制时，还应核对相关成分；平台中的食谱标签也需结合个人档案判断。'],source='中国营养学会《会烹会选，会看标签》',url='https://dg.cnsoc.org/article/04/jqRp8FyyRYi2YDh3bSnLKw.html'),
 dict(id='lesson-plan',kind='lesson',title='两分钟学会安排三餐',summary='挑选食谱、加入计划，再查看当天安排。',body=['打开菜谱，先选择类别，再查看菜品详情。','选择日期和餐次，点击加入计划；到膳食计划中查看或调整。','机构用户从院内菜单选餐，提交后可在选餐订单中查看进度。'],source='膳知小课堂',url=''),
 dict(id='lesson-record',kind='lesson',title='把这一餐的感受记下来',summary='记录吃了什么、吃了多少和是否喜欢。',body=['打开饮食记录，选择实际用餐日期和餐次。','填写真正吃过的食物，并在备注中补充份量与感受。','计划和订单不会自动算作实际进食，记录请以真实情况为准。'],source='膳知小课堂',url='')
]
router=APIRouter(prefix='/library',tags=['知识课堂与个人收藏'])
additional_articles = lambda: ()
def resolve(db,typ,key):
    if typ=='dish':
        if not key.isdigit():raise HTTPException(404,'菜谱不存在')
        d=db.get(Dish,int(key))
        if not d or d.status!='active':raise HTTPException(404,'菜谱已停用或不存在')
        return dict(id=str(d.id),target_type='dish',title=d.name,summary='菜谱 · 查看营养与食材信息',dish=dish_dict(d))
    if key.startswith("care-"):
        for item in additional_articles():
            if item["id"] == key:
                return dict(item, target_type="article")
        raise HTTPException(404, "内容已下架或不存在")
    from ..nutrition_models import KnowledgeContent,ContentCategory
    from .governance import content_out
    a=db.get(KnowledgeContent,key)
    cat=db.get(ContentCategory,(a.kind,a.category)) if a else None
    if not a or a.status!='published' or not cat or not cat.active:raise HTTPException(404,'内容已下架或不存在')
    return dict(content_out(a),target_type='article')
@router.get('/articles')
def articles(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from .governance import published_contents
    return published_contents(db) + list(additional_articles())
@router.get('/marks')
def marks(kind:Literal['favorite','like']|None=None,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    sql=select(LibraryMark).where(LibraryMark.user_id==user.id)
    if kind:sql=sql.where(LibraryMark.kind==kind)
    out=[]
    for m in db.scalars(sql.order_by(LibraryMark.created_at.desc())):
        try:out.append(dict(resolve(db,m.target_type,m.target_id),mark_kind=m.kind))
        except HTTPException:continue
    return out
class MarkIn(BaseModel):enabled:bool
@router.put('/marks/{kind}/{target_type}/{target_id}')
def mark(kind:Literal['favorite','like'],target_type:Literal['dish','article'],target_id:str,body:MarkIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    resolve(db,target_type,target_id);key=(user.id,target_type,target_id,kind);row=db.get(LibraryMark,key)
    if body.enabled and not row:db.add(LibraryMark(user_id=user.id,target_type=target_type,target_id=target_id,kind=kind))
    elif not body.enabled and row:db.delete(row)
    db.commit();return {'enabled':body.enabled}
