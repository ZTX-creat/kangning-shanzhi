"""登记本地机构目录；仅对早期占位名称执行一次更名。"""
from sqlalchemy import select
from .models import Menu
from .dining_models import DiningInstitution,DiningMigration,DiningOrder,DiningOffer
from .institution_models import InstitutionDirectory
import datetime as dt

def seed_institutions(db):
    if db.get(DiningMigration,'institution-directory-v1'):return
    names={
        '颐膳示范养老院':('康宁颐养院','康宁路18号院内餐厅','nursing_home','提供住养照护及院内膳食服务。',True),
        '社区助餐演示点':('邻里暖心助餐中心','邻里路8号社区服务中心一楼','meal_provider','面向周边居民提供送餐到家和社区就餐服务。',False)
    }
    names.update({value[0]:value for value in list(names.values())})
    for i in db.scalars(select(DiningInstitution)).all():
        if i.name in names:
            old=i.name;name,address,kind,description,opened=names[old];i.name=name;i.address=address
            for order in db.scalars(select(DiningOrder).where(DiningOrder.institution_id==i.id,DiningOrder.institution_name==old)).all():order.institution_name=name
        else:kind='meal_provider';description='提供膳食与助餐服务。';opened=False
        if not db.get(InstitutionDirectory,i.id):db.add(InstitutionDirectory(institution_id=i.id,kind=kind,description=description,binding_open=opened))
        for menu in db.scalars(select(Menu).where(Menu.menu_date >= dt.date.today(), Menu.status == 'published')).all():
            if not db.get(DiningOffer,(menu.id,i.id)):db.add(DiningOffer(menu_id=menu.id,institution_id=i.id))
    extras=[
      ('松鹤康养中心','松鹤路26号康养中心餐厅',True,True,'nursing_home','提供康养住养服务，同时开放社区助餐与送餐。',True),
      ('颐和长者公寓','颐和街12号一层餐厅',False,True,'nursing_home','为入住用户提供院内用餐，并开放社区就餐服务。',True),
      ('悦邻社区食堂','悦邻街6号便民服务站',True,True,'meal_provider','提供日常三餐及周边送餐服务，无需入住绑定。',False)
    ]
    for name,address,delivery,community,kind,description,opened in extras:
        i=db.scalar(select(DiningInstitution).where(DiningInstitution.name==name))
        if not i:
            i=DiningInstitution(name=name,address=address,delivery=delivery,community=community);db.add(i);db.flush()
        if not db.get(InstitutionDirectory,i.id):db.add(InstitutionDirectory(institution_id=i.id,kind=kind,description=description,binding_open=opened))
        for menu in db.scalars(select(Menu).where(Menu.menu_date >= dt.date.today(),Menu.status == 'published')).all():
            if not db.get(DiningOffer,(menu.id,i.id)):db.add(DiningOffer(menu_id=menu.id,institution_id=i.id))
    db.add(DiningMigration(name='institution-directory-v1'));db.commit()
