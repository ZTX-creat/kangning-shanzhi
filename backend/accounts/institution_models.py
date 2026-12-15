from sqlalchemy import ForeignKey,String,Boolean,Index,text
from sqlalchemy.orm import Mapped,mapped_column
from .models import Base,TS

class InstitutionDirectory(Base,TS):
    __tablename__='institution_directory'
    institution_id:Mapped[int]=mapped_column(ForeignKey('dining_institution.id'),primary_key=True)
    kind:Mapped[str]=mapped_column(String(30),default='nursing_home')
    description:Mapped[str]=mapped_column(String(500),default='')
    binding_open:Mapped[bool]=mapped_column(Boolean,default=True)

class InstitutionBindingRequest(Base,TS):
    __tablename__='institution_binding_request'
    __table_args__=(Index('uq_binding_pending','profile_id',unique=True,sqlite_where=text("status = 'pending'"),postgresql_where=text("status = 'pending'")),)
    id:Mapped[int]=mapped_column(primary_key=True)
    profile_id:Mapped[int]=mapped_column(ForeignKey('elderly_profile.id'))
    institution_id:Mapped[int]=mapped_column(ForeignKey('dining_institution.id'))
    previous_institution_id:Mapped[int|None]=mapped_column(ForeignKey('dining_institution.id'))
    submitted_by:Mapped[int]=mapped_column(ForeignKey('app_user.id'))
    resident_name:Mapped[str]=mapped_column(String(80))
    contact:Mapped[str]=mapped_column(String(80))
    note:Mapped[str]=mapped_column(String(500),default='')
    status:Mapped[str]=mapped_column(String(20),default='pending')
    reviewed_by:Mapped[int|None]=mapped_column(ForeignKey('app_user.id'))
    review_note:Mapped[str|None]=mapped_column(String(500))
