import datetime as dt
from sqlalchemy import ForeignKey,String,Boolean,DateTime,Integer,JSON,Numeric,UniqueConstraint
from sqlalchemy.orm import Mapped,mapped_column
from .models import Base,TS

class SupplierAccount(Base,TS):
    __tablename__='supplier_account'
    user_id:Mapped[int]=mapped_column(ForeignKey('app_user.id'),primary_key=True)
    institution_id:Mapped[int|None]=mapped_column(ForeignKey('dining_institution.id'),unique=True)
    requested_institution_id:Mapped[int|None]=mapped_column(ForeignKey('dining_institution.id'))
    kind:Mapped[str]=mapped_column(String(20))
    name:Mapped[str]=mapped_column(String(100))
    address:Mapped[str]=mapped_column(String(250))
    contact:Mapped[str]=mapped_column(String(80))
    hours:Mapped[str]=mapped_column(String(100))
    delivery_area:Mapped[str]=mapped_column(String(250),default='')
    credentials:Mapped[str]=mapped_column(String(1000))
    delivery:Mapped[bool]=mapped_column(Boolean,default=False)
    community:Mapped[bool]=mapped_column(Boolean,default=False)
    status:Mapped[str]=mapped_column(String(20),default='pending')
    review_note:Mapped[str]=mapped_column(String(500),default='')

class SupplierMenu(Base,TS):
    __tablename__='supplier_menu'
    id:Mapped[int]=mapped_column(primary_key=True)
    institution_id:Mapped[int]=mapped_column(ForeignKey('dining_institution.id'))
    menu_id:Mapped[int]=mapped_column(ForeignKey('menu.id'))
    deadline_at:Mapped[dt.datetime]=mapped_column(DateTime)
    published:Mapped[bool]=mapped_column(Boolean,default=False)
    __table_args__=(UniqueConstraint('institution_id','menu_id'),)

class SupplierMenuItem(Base):
    __tablename__='supplier_menu_item'
    menu_id:Mapped[int]=mapped_column(ForeignKey('supplier_menu.id'),primary_key=True)
    dish_id:Mapped[int]=mapped_column(ForeignKey('dish.id'),primary_key=True)
    capacity:Mapped[int]=mapped_column(Integer)
    remain:Mapped[int]=mapped_column(Integer)

class SupplierProduct(Base):
    __tablename__='supplier_product'
    dish_id:Mapped[int]=mapped_column(ForeignKey('dish.id'),primary_key=True)
    institution_id:Mapped[int]=mapped_column(ForeignKey('dining_institution.id'),index=True)
    ingredients:Mapped[str]=mapped_column(String(500),default='')

class SupplierOrderInfo(Base):
    __tablename__='supplier_order_info'
    order_id:Mapped[int]=mapped_column(ForeignKey('meal_order.id'),primary_key=True)
    supplier_menu_id:Mapped[int]=mapped_column(ForeignKey('supplier_menu.id'))
    items:Mapped[list]=mapped_column(JSON)
    requirements:Mapped[list]=mapped_column(JSON)
    total:Mapped[float]=mapped_column(Numeric(10,2))
    pickup_code:Mapped[str]=mapped_column(String(6),default='')
    stock_reserved:Mapped[bool]=mapped_column(Boolean,default=True)
