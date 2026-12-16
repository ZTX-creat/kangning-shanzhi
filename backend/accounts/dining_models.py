"""机构绑定、供餐方式及家属健康补充；新增表，不改写既有健康档案。"""
from datetime import datetime
from sqlalchemy import ForeignKey, String, Boolean, Integer, JSON, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from .models import Base, TS

class DiningInstitution(Base, TS):
    __tablename__ = 'dining_institution'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    address: Mapped[str] = mapped_column(String(250))
    delivery: Mapped[bool] = mapped_column(Boolean, default=False)
    community: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class DiningBinding(Base, TS):
    __tablename__ = 'dining_binding'
    elder_id: Mapped[int] = mapped_column(ForeignKey('elderly_profile.id'), primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('dining_institution.id'))

class DiningPreference(Base, TS):
    __tablename__ = 'dining_preference'
    elder_id: Mapped[int] = mapped_column(ForeignKey('elderly_profile.id'), primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('dining_institution.id'))
    mode: Mapped[str] = mapped_column(String(20))
    address: Mapped[str | None] = mapped_column(String(250))
    contact: Mapped[str | None] = mapped_column(String(80))

class DiningOffer(Base, TS):
    __tablename__ = 'dining_offer'
    menu_id: Mapped[int] = mapped_column(ForeignKey('menu.id'), primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('dining_institution.id'), primary_key=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class DiningOrder(Base):
    __tablename__ = 'dining_order'
    order_id: Mapped[int] = mapped_column(ForeignKey('meal_order.id'), primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('dining_institution.id'))
    mode: Mapped[str] = mapped_column(String(20))
    address: Mapped[str] = mapped_column(String(250))
    contact: Mapped[str | None] = mapped_column(String(80))
    institution_name: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20), default='submitted')

class FamilyLink(Base, TS):
    __tablename__ = 'family_link'
    user_id: Mapped[int] = mapped_column(ForeignKey('app_user.id'), primary_key=True)
    elder_id: Mapped[int] = mapped_column(ForeignKey('elderly_profile.id'), primary_key=True)

class FamilyScope(Base, TS):
    __tablename__ = 'family_scope'
    user_id: Mapped[int] = mapped_column(ForeignKey('app_user.id'), primary_key=True)
    elder_id: Mapped[int] = mapped_column(ForeignKey('elderly_profile.id'), primary_key=True)
    level: Mapped[str] = mapped_column(String(12))

class DisplayPreference(Base, TS):
    __tablename__ = 'display_preference'
    elder_id: Mapped[int] = mapped_column(ForeignKey('elderly_profile.id'), primary_key=True)
    mode: Mapped[str] = mapped_column(String(12))

class HealthSubmission(Base, TS):
    __tablename__ = 'health_submission'
    id: Mapped[int] = mapped_column(primary_key=True)
    elder_id: Mapped[int] = mapped_column(ForeignKey('elderly_profile.id'))
    submitted_by: Mapped[int] = mapped_column(ForeignKey('app_user.id'))
    allergens: Mapped[list] = mapped_column(JSON)
    restrictions: Mapped[list] = mapped_column(JSON)
    note: Mapped[str] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(20), default='pending')
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey('app_user.id'))
    review_note: Mapped[str | None] = mapped_column(String(500))

class DiningMigration(Base):
    __tablename__ = 'dining_migration'
    name: Mapped[str] = mapped_column(String(60), primary_key=True)
