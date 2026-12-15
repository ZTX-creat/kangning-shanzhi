"""一次性兼容旧库：旧版全是机构档案，显式关联默认机构。新增长者默认居家。"""
from sqlalchemy import select
from .models import ElderlyProfile, Role, Menu
from .dining_models import DiningInstitution, DiningBinding, DiningOffer, DiningMigration

def seed_dining(db):
    if not db.scalar(select(Role).where(Role.code=='family')):
        db.add(Role(code='family',name='家属',description='仅访问管理员授权绑定的长者'))
    if not db.get(DiningMigration,'legacy-institution-v1'):
        inst=DiningInstitution(name='康宁颐养院',address='康宁路18号院内餐厅',delivery=False,community=False)
        db.add(inst);db.flush()
        for elder in db.scalars(select(ElderlyProfile)).all():
            db.add(DiningBinding(elder_id=elder.id,institution_id=inst.id))
        for menu in db.scalars(select(Menu)).all():
            db.add(DiningOffer(menu_id=menu.id,institution_id=inst.id))
        db.add(DiningMigration(name='legacy-institution-v1'))
    db.commit()
