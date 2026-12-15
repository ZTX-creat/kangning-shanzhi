from fastapi import HTTPException
from sqlalchemy import select
from ..models import User,ElderlyProfile
from ..dining_models import DiningBinding,DiningInstitution
from ..institution_models import InstitutionDirectory
from ..nutrition_models import NutritionAccount,NutritionService,NutritionInstitution

def approved(db,user_id):
    a=db.get(NutritionAccount,user_id);u=db.get(User,user_id)
    return bool(a and a.status=='approved' and u and u.is_active and 'dietitian' in {r.code for r in u.roles})
def require_nutritionist(db,user):
    if not approved(db,user.id):raise HTTPException(403,'营养师资质审核通过后才可提供专业服务')
    return db.get(NutritionAccount,user.id)
def institution_ids(db,user_id):
    if not approved(db,user_id):return set()
    ids=set()
    for link in db.scalars(select(NutritionInstitution).where(NutritionInstitution.nutritionist_id==user_id,NutritionInstitution.status=='active')):
        i=db.get(DiningInstitution,link.institution_id);m=db.get(InstitutionDirectory,link.institution_id)
        if i and i.active and m and m.kind=='nursing_home':ids.add(i.id)
    return ids
def allowed_profile_ids(db,user_id):
    if not approved(db,user_id):return set()
    iids=institution_ids(db,user_id)
    bindings={b.elder_id:b.institution_id for b in db.scalars(select(DiningBinding))}
    direct={s.profile_id for s in db.scalars(select(NutritionService).where(NutritionService.nutritionist_id==user_id,NutritionService.status=='active')) if s.profile_id not in bindings}
    return direct|{pid for pid,iid in bindings.items() if iid in iids}
def ensure_scope(db,user,profile_id):
    require_nutritionist(db,user)
    if profile_id not in allowed_profile_ids(db,user.id):raise HTTPException(403,'该用户不在您的授权服务范围内')

def seed_knowledge(db):
    from ..routers.library import ARTICLES
    from ..nutrition_models import KnowledgeContent,ContentCategory
    from ..dining_models import DiningMigration
    from ..models import Role
    if not db.scalar(select(Role).where(Role.code=='dietitian')):
        db.add(Role(code='dietitian',name='营养师'));db.commit()
    if db.get(DiningMigration,'knowledge-library-v1'):return
    dish={'staple':'主食','meat':'荤菜','vegetable':'素菜','soup':'汤羹','porridge':'粥类','egg':'蛋类','bean':'豆制品','dessert':'点心'}
    for code,name in dish.items():db.add(ContentCategory(kind='dish',code=code,name=name))
    db.add(ContentCategory(kind='knowledge',code='daily',name='日常饮食'))
    db.add(ContentCategory(kind='lesson',code='usage',name='使用课堂'))
    for a in ARTICLES:
        if not db.get(KnowledgeContent,a['id']):db.add(KnowledgeContent(**a,category='usage' if a['kind']=='lesson' else 'daily',status='published'))
    db.add(DiningMigration(name='knowledge-library-v1'));db.commit()
