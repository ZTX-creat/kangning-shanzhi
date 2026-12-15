from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update

from ..db import get_db
from ..deps import get_current_user
from ..dining_models import DiningBinding, DiningOrder, DiningOffer
from ..models import (AuditLog, ElderlyProfile, MealOrder, MealType, Menu,
                      MenuStatus, OrderStatus, SourceType, User)
from ..services import care
from ..services.supplier import effective_menu, owned_institution, release_stock
from ..services.restrictions import compile_for, check_dish
from .orders import OrderIn, _submit_core
from .personal import unknown_risk

router = APIRouter(prefix="/care")


def institution(db, user):
    account = owned_institution(db, user)
    if account.kind != "nursing_home":
        raise HTTPException(403, "仅限所属养老院")
    return account.institution_id


def resident(db, iid, pid):
    link = db.get(DiningBinding, pid)
    if not link or link.institution_id != iid:
        raise HTTPException(404, "未找到本院住户")
    return db.get(ElderlyProfile, pid)


@router.get("")
def roster(day: date, meal: MealType, db=Depends(get_db), user=Depends(get_current_user)):
    iid = institution(db, user)
    menu = db.scalar(select(Menu).join(DiningOffer, DiningOffer.menu_id == Menu.id).where(
        DiningOffer.institution_id == iid, DiningOffer.active.is_(True),
        Menu.menu_date == day, Menu.meal_type == meal))
    menu = effective_menu(db, menu, iid) if menu else None
    published = bool(menu and menu.status == MenuStatus.published)
    opened = published and not menu.locked_at and datetime.now() < menu.deadline_at
    rows = []
    for p in db.scalars(select(ElderlyProfile).join(DiningBinding, DiningBinding.elder_id == ElderlyProfile.id)
                        .where(DiningBinding.institution_id == iid).order_by(ElderlyProfile.room_no, ElderlyProfile.id)):
        o = db.scalar(select(MealOrder).where(MealOrder.elder_id == p.id, MealOrder.menu_date == day,
                                             MealOrder.meal_type == meal, MealOrder.status != OrderStatus.cancelled))
        f = db.get(DiningOrder, o.id) if o else None
        outside = o and (not f or f.institution_id != iid or f.mode != "institution")
        if outside:
            o = f = None
        sheet = db.get(care.CareMeal, o.id) if o else None
        rules = compile_for(db, p.id)
        pending = unknown_risk(db, p.id)
        selected = [i.dish_id for i in o.items] if o else []
        choices = []
        for item in menu.items if published else []:
            _, reasons = check_dish(rules, item.dish)
            if item.removed_at:
                reasons.append("已下架")
            elif item.remain == 0 and item.dish_id not in selected:
                reasons.append("已售罄")
            choices.append(dict(id=item.dish_id, name=item.dish.name, category=item.dish.category,
                                reasons=reasons, texture=item.dish.texture_level))
        issues = care.warnings(db, o, f, sheet) if o else (
            ["已有其他来源餐单"] if outside else ["健康补充说明待审核"] if pending else [])
        history = []
        if sheet:
            for event in db.scalars(select(AuditLog).where(AuditLog.target_type == "care_meal",
                    AuditLog.target_id == o.id).order_by(AuditLog.id.desc()).limit(30)):
                data = event.after_data or {}
                if data.get("institution_id") == iid:
                    history.append(dict(time=event.created_at.strftime("%m-%d %H:%M"),
                        actor=db.get(User, event.operator_id).real_name, action=event.action,
                        note=data.get("reason") or data.get("kitchen", "")))
        rows.append(dict(id=p.id, name=p.user.real_name, room=care.location(p), rules=rules.summary(),
                         issues=issues, choices=choices, selected=selected, order=o.id if o else None,
                         status=f.status if f else "", dishes=[i.dish.name for i in o.items] if o else [],
                         editable=bool(opened and not outside and not pending and (not f or f.status == "submitted")
                                       and not (sheet and sheet.hold)),
                         details=sheet.details if sheet else None, held=bool(sheet and sheet.hold),
                         verified=bool(sheet and sheet.verified), history=history))
    return dict(rows=rows, deadline=menu.deadline_at.isoformat(timespec="minutes") if published else None,
                open=opened)


class Arrange(OrderIn):
    previous: int | None = None
    assistance: Literal["协助自选", "护理代选"]
    basis: str = Field(max_length=100)
    diet: Literal["普通餐", "低盐餐", "控糖餐", "低脂餐", "过敏专餐", "个性化餐"]
    texture: Literal["原质地", "软食", "碎食", "泥糊食", "流食"]
    instruction: str = Field(max_length=160)


@router.post("/resident/{pid}")
def arrange(pid: int, body: Arrange, db=Depends(get_db), user=Depends(get_current_user)):
    care.lock(db)
    iid = institution(db, user)
    p = resident(db, iid, pid)
    existing = db.scalar(select(MealOrder.id).where(MealOrder.elder_id == pid,
        MealOrder.menu_date == body.menu_date, MealOrder.meal_type == body.meal_type,
        MealOrder.status != OrderStatus.cancelled))
    if existing != body.previous:
        raise HTTPException(409, "餐单已经变更，请刷新核对")
    special = body.diet != "普通餐" or body.texture != "原质地"
    if not body.basis.strip() or (special and not body.instruction.strip()):
        raise HTTPException(422, "请注明意愿来源，特殊餐还需填写已确认的配餐要求")
    kitchen = " · ".join(filter(None, ["特殊配餐" if special else body.assistance,
                                      body.diet, body.texture, body.instruction.strip()]))
    details = dict(assistance=body.assistance, basis=body.basis.strip(), special=special,
                   room=care.location(p), diet=body.diet, texture=body.texture,
                   instruction=body.instruction.strip(), kitchen=kitchen)
    body.remark = kitchen
    return _submit_core(db, p, body, user, SourceType.nurse, nursing=details)


class Action(BaseModel):
    action: Literal["暂停", "恢复", "撤餐", "打印", "交付"]
    reason: str = Field("", max_length=120)
    box: str = Field("", max_length=32)
    bedside: str = Field("", max_length=32)


@router.post("/order/{oid}")
def handle(oid: int, body: Action, db=Depends(get_db), user=Depends(get_current_user)):
    care.lock(db)
    iid = institution(db, user)
    f, o, sheet = db.get(DiningOrder, oid), db.get(MealOrder, oid), db.get(care.CareMeal, oid)
    if not f or not sheet or f.institution_id != iid or sheet.institution_id != iid or f.mode != "institution":
        raise HTTPException(404, "未找到本院护理餐")
    p = resident(db, iid, o.elder_id)
    if f.status in {"completed", "cancelled"} or o.status == OrderStatus.cancelled:
        raise HTTPException(409, "餐单已结束")
    data = dict(institution_id=iid, reason=body.reason.strip())
    result = {"ok": True}
    if body.action in {"暂停", "恢复", "撤餐"}:
        if not data["reason"]:
            raise HTTPException(422, "请填写处理原因")
        if body.action == "撤餐":
            if f.status not in {"submitted", "accepted"}:
                raise HTTPException(409, "已开始制作，请暂停并联系后厨")
            release_stock(db, oid)
            f.status = "cancelled"
            o.status = OrderStatus.cancelled
        else:
            if bool(sheet.hold) == (body.action == "暂停"):
                raise HTTPException(409, "暂停状态已变更，请刷新")
            sheet.hold = body.reason.strip() if body.action == "暂停" else ""
    else:
        if not sheet.details["special"] or f.status != "ready":
            raise HTTPException(409, "仅限备餐完成的特殊餐")
        care.guard(db, o, f, "completed", labels=True)
        if body.action == "打印":
            result.update(box=sheet.box, bedside=sheet.bedside, name=p.user.real_name,
                          room=care.location(p), kitchen=sheet.details["kitchen"],
                          dishes=[i.dish.name for i in o.items])
        else:
            if (body.box.strip().upper(), body.bedside.strip().upper()) != (sheet.box, sheet.bedside):
                care.record(db, user, oid, "核对失败", data)
                db.commit()
                raise HTTPException(409, "餐盒码或床旁码不匹配，已拦截交付")
            if not db.execute(update(DiningOrder).where(DiningOrder.order_id == oid,
                    DiningOrder.status == "ready").values(status="completed")).rowcount:
                raise HTTPException(409, "餐单状态已变化")
            sheet.verified = True
    care.record(db, user, oid, body.action, data)
    db.commit()
    return result
