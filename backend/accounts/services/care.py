import secrets

from fastapi import HTTPException
from sqlalchemy import ForeignKey, JSON, select
from sqlalchemy.orm import Mapped, mapped_column

from ..models import Base, AuditLog, ElderlyProfile
from ..dining_models import DiningBinding, HealthSubmission
from .restrictions import check_dish, compile_for


def lock(db):
    # Keep SQLite checks and writes together, including pending health changes.
    conn = db.connection()
    if conn.dialect.name == "sqlite" and not conn.connection.driver_connection.in_transaction:
        conn.exec_driver_sql("BEGIN IMMEDIATE")


class CareMeal(Base):
    __tablename__ = "institution_care_meal"
    order_id: Mapped[int] = mapped_column(ForeignKey("meal_order.id"), primary_key=True)
    institution_id: Mapped[int]
    details: Mapped[dict] = mapped_column(JSON)
    box: Mapped[str]
    bedside: Mapped[str]
    hold: Mapped[str]
    verified: Mapped[bool]


def location(p):
    return " · ".join(label + str(value) for label, value in
                      (("房间 ", p.room_no), ("床位 ", p.bed_no)) if value)


def record(db, user, oid, action, data):
    db.add(AuditLog(operator_id=user.id, target_type="care_meal", target_id=oid,
                    action=action, after_data=data))


def save(db, user, order, iid, details):
    care = db.get(CareMeal, order.id)
    if not details:
        if care:
            db.delete(care)
        return
    if not care:
        care = CareMeal(order_id=order.id)
        db.add(care)
    care.institution_id = iid
    care.details = details
    care.box = "C" + secrets.token_hex(4).upper()
    care.bedside = "B" + secrets.token_hex(4).upper()
    care.hold = ""
    care.verified = False
    record(db, user, order.id, "护理选餐", {**details, "institution_id": iid})


def warnings(db, order, fulfillment, care):
    if fulfillment.mode != "institution" or fulfillment.status == "completed":
        return []
    binding = db.get(DiningBinding, order.elder_id)
    if not binding or binding.institution_id != fulfillment.institution_id:
        return ["院内绑定已变更，请联系护理人员"]
    reasons = []
    if care:
        if care.hold:
            reasons.append("暂停供餐：" + care.hold)
        if care.details["room"] != location(db.get(ElderlyProfile, order.elder_id)):
            reasons.append("房床已变更，需重新安排")
    if any(s.note.strip() for s in db.scalars(select(HealthSubmission).where(
            HealthSubmission.elder_id == order.elder_id, HealthSubmission.status == "pending"))):
        reasons.append("健康补充说明待审核")
    rules = compile_for(db, order.elder_id)
    for item in order.items:
        ok, why = check_dish(rules, item.dish)
        if not ok:
            reasons.append(item.dish.name + "：" + "、".join(why))
    return reasons


def guard(db, order, fulfillment, target, *, labels=False):
    care = db.get(CareMeal, order.id)
    issues = warnings(db, order, fulfillment, care)
    if issues:
        raise HTTPException(409, "；".join(issues))
    if care and care.details["special"] and target == "completed" and not labels:
        raise HTTPException(409, "请到特殊配餐核对餐盒码和床旁码后交付")
