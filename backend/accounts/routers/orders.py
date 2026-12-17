# -*- coding: utf-8 -*-
"""选餐订单：提交 / 查询 / 取消

三个关键点（方案 11.2、8.2）：
  1. 幂等：(elder_id, menu_date, meal_type) 唯一，重复提交是「覆盖」不是「新建」
  2. 二次校验：提交时重新跑一遍硬约束，不信任前端传来的任何东西
  3. 截止即锁定：已过 deadline 或菜单已锁，一律拒绝
"""
import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import (AuditLog, Dish, ElderlyProfile, Interaction, InteractionType,
                      MealOrder, MealType, Menu, MenuItem, MenuStatus, OrderItem,
                      OrderStatus, SourceType, User)
from ..services.access import ensure_read, roles_of
from ..services.combos import check_combo
from ..services.restrictions import check_dish, compile_for
from ..services.serialize import dish_dict
from ..services import care

router = APIRouter(prefix="/orders", tags=["选餐"])

MAX_DISHES_PER_MEAL = 5


class OrderIn(BaseModel):
    menu_date: dt.date
    meal_type: MealType
    dish_ids: list[int] = Field(min_length=1, max_length=MAX_DISHES_PER_MEAL)
    remark: str | None = Field(None, max_length=200)
    expected_revision: str | None = Field(None, max_length=50)
    expected_cents: int | None = Field(None, ge=0)
    expected_institution: int | None = None


def _order_dict(o: MealOrder) -> dict:
    return {
        "id": o.id,
        "revision": o.submitted_at.isoformat() if o.submitted_at else str(o.id),
        "elder_id": o.elder_id,
        "menu_date": o.menu_date.isoformat(),
        "meal_type": o.meal_type.value,
        "status": o.status.value,
        "submitted_at": o.submitted_at.isoformat(timespec="seconds") if o.submitted_at else None,
        "remark": o.remark,
        "items": [{"dish": dish_dict(i.dish), "qty": i.qty} for i in o.items],
    }


def _load_menu(db: Session, menu_date: dt.date, meal_type: MealType) -> Menu:
    m = db.scalar(select(Menu).where(Menu.menu_date == menu_date, Menu.meal_type == meal_type))
    if not m:
        raise HTTPException(404, "该日该餐没有菜单")
    return m


def _submit_core(db: Session, elder: ElderlyProfile, body: OrderIn,
                 actor: User, source: SourceType, *, nursing=None) -> dict:
    """下单核心：时间窗 → 菜品校验 → 硬约束 → 组合约束 → 幂等写入
    本人提交与护理代选共用这一份逻辑，区别只在 source 与交互权重。
    """
    care.lock(db)
    menu = _load_menu(db, body.menu_date, body.meal_type)
    from ..services.dining import validate_order, save_fulfillment
    ctx = validate_order(db, elder.id, menu)
    from ..services.supplier import effective_menu, reserve_stock
    menu = effective_menu(db, menu, ctx["institution_id"])

    from ..dining_models import DiningOrder
    previous = db.scalar(select(MealOrder).where(MealOrder.elder_id == elder.id, MealOrder.menu_date == body.menu_date, MealOrder.meal_type == body.meal_type))
    fulfilled = db.get(DiningOrder, previous.id) if previous else None
    if body.expected_revision is not None:
        revision = '' if not previous or previous.status == OrderStatus.cancelled else (
            previous.submitted_at.isoformat() if previous.submitted_at else str(previous.id))
        if body.expected_revision != revision:
            raise HTTPException(409, "这餐已被修改，请刷新首页，核对最新安排后再操作")
    if previous and previous.status != OrderStatus.cancelled:
        existing = db.get(care.CareMeal, previous.id)
        if existing and (existing.hold or (existing.details["special"] and not nursing)):
            raise HTTPException(409, "本餐有特殊安排或已暂停，请联系护理人员")
        if nursing and (not fulfilled or fulfilled.institution_id != ctx["institution_id"]):
            raise HTTPException(409, "已有其他来源的餐单，请先核对")
    if fulfilled and fulfilled.status not in {"submitted", "cancelled"}:
        raise HTTPException(409, "已经开始备餐，不能覆盖选餐")

    # ---- 时间窗 ----
    if menu.status == MenuStatus.locked or menu.locked_at is not None:
        raise HTTPException(409, "该餐已截止，如需调整请联系护理人员")
    if menu.status != MenuStatus.published:
        raise HTTPException(409, "菜单尚未发布")
    if dt.datetime.now() >= menu.deadline_at:
        raise HTTPException(409, "已过选餐截止时间（%s）" % menu.deadline_at.strftime("%m-%d %H:%M"))

    # ---- 菜品必须在该菜单里、未下架、有货 ----
    items = {mi.dish_id: mi for mi in menu.items}
    dishes: list[Dish] = []
    for did in dict.fromkeys(body.dish_ids):          # 去重、保序
        mi = items.get(did)
        if mi is None or mi.removed_at is not None:
            raise HTTPException(400, "菜品 %d 不在本餐菜单中或已下架" % did)
        from ..supplier_models import SupplierOrderInfo
        old_stock = db.get(SupplierOrderInfo, previous.id) if previous else None
        held = sum(x["qty"] for x in old_stock.items if x["id"] == did) if old_stock and old_stock.stock_reserved and old_stock.supplier_menu_id == getattr(menu,"supplier_id",None) else 0
        if mi.remain is not None and mi.remain + held <= 0:
            raise HTTPException(409, "菜品「%s」已售罄" % mi.dish.name)
        dishes.append(mi.dish)

    # ---- 二次校验：硬约束 ----
    if body.expected_institution is not None and ctx["institution_id"] != body.expected_institution:
        raise HTTPException(409, "供餐机构已改变，请重新核对")
    if body.expected_cents is not None and (any(d.unit_price is None for d in dishes) or
            sum(round(d.unit_price * 100) for d in dishes) != body.expected_cents):
        raise HTTPException(409, "餐费已变化，请重新核对价格")
    c = compile_for(db, elder.id)
    blocked = []
    for d in dishes:
        ok, reasons = check_dish(c, d)
        if not ok:
            blocked.append({"dish_id": d.id, "name": d.name, "reasons": reasons})
    if blocked:
        raise HTTPException(400, detail={"message": "所选菜品违反饮食限制", "blocked": blocked})

    # ---- 组合约束：一餐不能两荤 ----
    combo = check_combo(dishes, body.meal_type.value)
    if combo:
        raise HTTPException(400, detail={"message": "搭配不合理", "errors": combo})

    # ---- 幂等写入 ----
    order = db.scalar(select(MealOrder).where(
        MealOrder.elder_id == elder.id,
        MealOrder.menu_date == body.menu_date,
        MealOrder.meal_type == body.meal_type))
    now = dt.datetime.now()
    rebooking = order is not None and order.status == OrderStatus.cancelled
    if order is None:
        order = MealOrder(elder_id=elder.id, menu_date=body.menu_date,
                          meal_type=body.meal_type, status=OrderStatus.submitted,
                          submitted_at=now, submitted_by=actor.id, source=source,
                          remark=body.remark)
        db.add(order)
        db.flush()
        action = "order.create"
    else:
        if order.status in (OrderStatus.locked,):
            raise HTTPException(409, "订单已锁定，需护理人员发起调整")
        for it in list(order.items):
            db.delete(it)
        db.flush()
        order.submitted_at = now
        order.submitted_by = actor.id
        order.source = source
        order.status = OrderStatus.submitted
        order.remark = body.remark
        action = "order.create" if rebooking else "order.update"

    for d in dishes:
        n = d.nutrition
        db.add(OrderItem(order_id=order.id, dish_id=d.id, qty=1,
                         snapshot_nutrition=None if n is None else {
                             "energy_kcal": float(n.energy_kcal or 0),
                             "sodium_mg": float(n.sodium_mg or 0),
                             "protein_g": float(n.protein_g or 0),
                             "fat_g": float(n.fat_g or 0),
                             "carb_g": float(n.carb_g or 0),
                             "is_estimated": bool(n.is_estimated),
                         }))
        db.add(Interaction(user_id=elder.user_id, dish_id=d.id,
                           type=InteractionType.order,
                           weight=3.0 if source == SourceType.self_ else 2.1,   # 代选降权
                           source=source,
                           menu_date=body.menu_date, meal_type=body.meal_type, ts=now))

    db.add(AuditLog(operator_id=actor.id, action=action, target_type="order",
                    target_id=order.id, after_data={"dish_ids": [d.id for d in dishes],
                                                    "source": source.value}))
    reserve_stock(db, order, menu, dishes, ctx)
    save_fulfillment(db, order, ctx)
    care.save(db, actor, order, ctx["institution_id"], nursing)
    db.commit()
    db.refresh(order)
    return _order_dict(order)


@router.post("/submit", summary="提交/修改选餐（截止前可反复调用）")
def submit(body: OrderIn, db: Session = Depends(get_db),
           user: User = Depends(get_current_user)):
    roles = {r.code for r in user.roles}
    if "elder" in roles and user.elder is None:
        raise HTTPException(403, "当前账号没有绑定老人档案")
    elder = user.elder if "elder" in roles else None
    if elder is None:
        raise HTTPException(400, "护理代选请使用 /orders/submit-for/{elder_id}")
    return _submit_core(db, elder, body, user, SourceType.self_)


@router.post("/submit-for/{elder_id}", summary="护理代选（截止前）")
def submit_for(elder_id: int, body: OrderIn, db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    if not (roles_of(user) & {"nurse", "admin"}):
        raise HTTPException(403, "仅护理人员或管理员可代选")
    elder = db.get(ElderlyProfile, elder_id)
    if not elder:
        raise HTTPException(404, "老人档案不存在")
    return _submit_core(db, elder, body, user, SourceType.nurse)


@router.get("/mine", summary="我的选餐（默认明天）")
def mine(menu_date: dt.date | None = Query(None),
         db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.elder is None:
        raise HTTPException(400, "当前账号没有老人档案")
    d = menu_date or (dt.date.today() + dt.timedelta(days=1))
    rows = db.scalars(select(MealOrder).where(MealOrder.elder_id == user.elder.id,
                                              MealOrder.menu_date == d)).all()
    by_meal = {o.meal_type: o for o in rows}
    return {
        "elder_id": user.elder.id,
        "menu_date": d.isoformat(),
        "meals": [{"meal_type": mt.value,
                   "order": _order_dict(by_meal[mt]) if mt in by_meal else None}
                  for mt in (MealType.breakfast, MealType.lunch, MealType.dinner)],
    }


@router.get("/elder/{elder_id}", summary="查看某老人某日选餐（护理端）")
def by_elder(elder_id: int, menu_date: dt.date | None = Query(None),
             db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ensure_read(user, elder_id)
    d = menu_date or (dt.date.today() + dt.timedelta(days=1))
    rows = db.scalars(select(MealOrder).where(MealOrder.elder_id == elder_id,
                                              MealOrder.menu_date == d)).all()
    by_meal = {o.meal_type: o for o in rows}
    return {"elder_id": elder_id, "menu_date": d.isoformat(),
            "meals": [{"meal_type": mt.value,
                       "order": _order_dict(by_meal[mt]) if mt in by_meal else None}
                      for mt in (MealType.breakfast, MealType.lunch, MealType.dinner)]}


@router.delete("/{order_id}", summary="取消选餐（截止前）")
def cancel(order_id: int, db: Session = Depends(get_db),
           user: User = Depends(get_current_user)):
    care.lock(db)
    o = db.get(MealOrder, order_id)
    if not o:
        raise HTTPException(404, "订单不存在")
    if user.elder is None or o.elder_id != user.elder.id:
        raise HTTPException(403, "只能取消自己的订单")
    sheet = db.get(care.CareMeal, o.id)
    if sheet and (sheet.hold or sheet.details.get("special")):
        raise HTTPException(409, "特殊餐或暂停供餐请联系护理人员调整")
    menu = _load_menu(db, o.menu_date, o.meal_type)
    from ..dining_models import DiningOrder
    from ..services.supplier import effective_menu
    current_fulfillment = db.get(DiningOrder, o.id)
    if current_fulfillment:menu = effective_menu(db, menu, current_fulfillment.institution_id)
    if menu.status == MenuStatus.locked or dt.datetime.now() >= menu.deadline_at:
        raise HTTPException(409, "已截止，不能自行取消")
    from ..dining_models import DiningOrder
    fulfillment = db.get(DiningOrder, o.id)
    if fulfillment and fulfillment.status not in {"submitted", "cancelled"}:
        raise HTTPException(409, "已开始备餐，不能取消")
    if fulfillment:
        fulfillment.status = "cancelled"
    from ..services.supplier import release_stock
    release_stock(db, o.id)
    o.status = OrderStatus.cancelled
    db.add(AuditLog(operator_id=user.id, action="order.cancel", target_type="order", target_id=o.id))
    db.commit()
    return {"ok": True, "id": order_id}



