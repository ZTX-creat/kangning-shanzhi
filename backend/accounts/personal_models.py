from datetime import date
from sqlalchemy import ForeignKey, Date, String, JSON, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .models import Base, TS

class PersonalMealPlan(Base, TS):
    __tablename__='personal_meal_plan'
    __table_args__=(UniqueConstraint('profile_id','plan_date','meal_type',name='uq_personal_plan_meal'),)
    id:Mapped[int]=mapped_column(primary_key=True)
    profile_id:Mapped[int]=mapped_column(ForeignKey('elderly_profile.id'))
    plan_date:Mapped[date]=mapped_column(Date)
    meal_type:Mapped[str]=mapped_column(String(20))
    dish_ids:Mapped[list]=mapped_column(JSON)
    updated_by:Mapped[int]=mapped_column(ForeignKey('app_user.id'))

class PersonalFoodRecord(Base, TS):
    __tablename__='personal_food_record'
    __table_args__=(UniqueConstraint('profile_id','record_date','meal_type',name='uq_personal_record_meal'),)
    id:Mapped[int]=mapped_column(primary_key=True)
    profile_id:Mapped[int]=mapped_column(ForeignKey('elderly_profile.id'))
    record_date:Mapped[date]=mapped_column(Date)
    meal_type:Mapped[str]=mapped_column(String(20))
    items:Mapped[list]=mapped_column(JSON)
    note:Mapped[str]=mapped_column(String(1000),default='')
    feeling:Mapped[str]=mapped_column(String(20),default='normal')
    updated_by:Mapped[int]=mapped_column(ForeignKey('app_user.id'))
