from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from ..models import Base, User, ElderlyProfile
from ..dining_models import DiningBinding, FamilyLink
from ..db import get_db
from ..deps import get_current_user
from .care import institution, resident
from .dining import audit

router = APIRouter()


class Letter(Base):
    __tablename__ = "shanzhi_letter"
    id: Mapped[int] = mapped_column(primary_key=True)
    person: Mapped[int] = mapped_column(ForeignKey("elderly_profile.id"), index=True)
    institution: Mapped[int | None]
    family: Mapped[int | None]
    author: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    text: Mapped[str]
    sent: Mapped[datetime] = mapped_column(default=datetime.now)
    reply: Mapped[str] = mapped_column(default="")
    replied: Mapped[datetime | None]


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    expected_institution: int | None = None


def clean(body):
    text = body.text.strip()
    if not text:
        raise HTTPException(422, "请先填写内容")
    return text


def thread(db, user, pid, channel, family):
    profile = db.get(ElderlyProfile, pid)
    own = profile and profile.user_id == user.id
    if not own and not db.get(FamilyLink, (user.id, pid)):
        raise HTTPException(403, "请先获得本人授权")
    if channel == "wishes":
        binding = db.get(DiningBinding, pid)
        if not binding:
            raise HTTPException(403, "尚未绑定养老院")
        return binding.institution_id, None
    fid = family if own else user.id
    if not fid or not db.get(FamilyLink, (fid, pid)):
        raise HTTPException(403, "未找到已授权的家人")
    return None, fid


def summary(db, row):
    return dict(id=row.id, text=row.text, author=db.get(User, row.author).real_name,
                sent=row.sent.isoformat(timespec="minutes"), reply=row.reply,
                replied=row.replied.isoformat(timespec="minutes") if row.replied else "")


@router.get("/letters/{pid}/{channel}")
def letters(pid: int, channel: Literal["wishes", "care"], family: int = 0,
            db=Depends(get_db), user=Depends(get_current_user)):
    iid, fid = thread(db, user, pid, channel, family)
    result = db.scalars(select(Letter).where(Letter.person == pid, Letter.institution == iid,
        Letter.family == fid).order_by(Letter.id.desc()).limit(100))
    return [summary(db, row) for row in result]


@router.post("/letters/{pid}/{channel}")
def send(pid: int, channel: Literal["wishes", "care"], body: Text, family: int = 0,
         db=Depends(get_db), user=Depends(get_current_user)):
    from ..services.care import lock
    lock(db)
    iid, fid = thread(db, user, pid, channel, family)
    if body.expected_institution is not None and body.expected_institution != iid:
        raise HTTPException(409, "所属机构已更改，请重新核对收件人")
    row = Letter(person=pid, institution=iid, family=fid, text=clean(body), author=user.id)
    db.add(row)
    db.flush()
    audit(db, user, "letter.send", row.id, {"channel": channel})
    db.commit()
    return summary(db, row)


@router.get("/wishes")
def inbox(db=Depends(get_db), user=Depends(get_current_user)):
    iid = institution(db, user)
    rows = db.scalars(select(Letter).join(DiningBinding, DiningBinding.elder_id == Letter.person)
        .where(Letter.institution == iid, DiningBinding.institution_id == iid)
        .order_by(Letter.replied.is_not(None), Letter.id.desc()))
    return [dict(summary(db, r), name=db.get(ElderlyProfile, r.person).user.real_name) for r in rows]


@router.put("/wishes/{mid}")
def reply(mid: int, body: Text, db=Depends(get_db), user=Depends(get_current_user)):
    from ..services.care import lock
    lock(db)
    iid = institution(db, user)
    row = db.get(Letter, mid)
    if not row or row.institution != iid:
        raise HTTPException(404, "心愿不存在")
    resident(db, iid, row.person)
    if row.reply:
        raise HTTPException(409, "已回复，请刷新")
    row.reply, row.replied = clean(body), datetime.now()
    audit(db, user, "wish.reply", mid, {})
    db.commit()
    return summary(db, row)
