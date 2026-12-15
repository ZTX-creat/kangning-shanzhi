from sqlalchemy import ForeignKey,String,Boolean,JSON,Integer
from sqlalchemy.orm import Mapped,mapped_column
from .models import Base,TS

class NutritionAccount(Base,TS):
    __tablename__='nutrition_account'
    user_id:Mapped[int]=mapped_column(ForeignKey('app_user.id'),primary_key=True)
    name:Mapped[str]=mapped_column(String(64))
    contact:Mapped[str]=mapped_column(String(80))
    qualification:Mapped[str]=mapped_column(String(500))
    certificate_no:Mapped[str]=mapped_column(String(100))
    bio:Mapped[str]=mapped_column(String(500),default='')
    status:Mapped[str]=mapped_column(String(20),default='pending')
    review_note:Mapped[str]=mapped_column(String(500),default='')

class NutritionInstitution(Base,TS):
    __tablename__='nutrition_institution'
    nutritionist_id:Mapped[int]=mapped_column(ForeignKey('app_user.id'),primary_key=True)
    institution_id:Mapped[int]=mapped_column(ForeignKey('dining_institution.id'),primary_key=True)
    status:Mapped[str]=mapped_column(String(20),default='pending')
    note:Mapped[str]=mapped_column(String(500),default='')
    review_note:Mapped[str]=mapped_column(String(500),default='')

class NutritionService(Base,TS):
    __tablename__='nutrition_service'
    nutritionist_id:Mapped[int]=mapped_column(ForeignKey('app_user.id'),primary_key=True)
    profile_id:Mapped[int]=mapped_column(ForeignKey('elderly_profile.id'),primary_key=True)
    status:Mapped[str]=mapped_column(String(20),default='active')

class NutritionDishCheck(Base,TS):
    __tablename__='nutrition_dish_check'
    id:Mapped[int]=mapped_column(primary_key=True)
    nutritionist_id:Mapped[int]=mapped_column(ForeignKey('app_user.id'))
    dish_id:Mapped[int]=mapped_column(ForeignKey('dish.id'))
    status:Mapped[str]=mapped_column(String(20))
    note:Mapped[str]=mapped_column(String(1000))

class KnowledgeContent(Base,TS):
    __tablename__='knowledge_content'
    id:Mapped[str]=mapped_column(String(40),primary_key=True)
    kind:Mapped[str]=mapped_column(String(20))
    category:Mapped[str]=mapped_column(String(32))
    title:Mapped[str]=mapped_column(String(100))
    summary:Mapped[str]=mapped_column(String(300))
    body:Mapped[list]=mapped_column(JSON)
    source:Mapped[str]=mapped_column(String(200),default='')
    url:Mapped[str]=mapped_column(String(500),default='')
    author_id:Mapped[int|None]=mapped_column(ForeignKey('app_user.id'))
    status:Mapped[str]=mapped_column(String(20),default='draft')
    review_note:Mapped[str]=mapped_column(String(500),default='')

class ContentCategory(Base):
    __tablename__='content_category'
    kind:Mapped[str]=mapped_column(String(20),primary_key=True)
    code:Mapped[str]=mapped_column(String(32),primary_key=True)
    name:Mapped[str]=mapped_column(String(40))
    active:Mapped[bool]=mapped_column(Boolean,default=True)
