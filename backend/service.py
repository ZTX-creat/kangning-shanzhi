"""Application services: role-scoped state, safety-enforcing workflows and KPIs.

Routes stay thin; all safety-critical checks live here so they are exercised by
the API tests even when a different client calls the endpoints.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from datetime import date as Date, datetime, timedelta
from typing import Any, Iterable

from fastapi import HTTPException

from . import assistant, content_service, recommender, safety, storage
from .content import MYTHS, TRIGGER_LABELS, VIDEOS, VIDEO_BY_ID
from .domain import (
    ALLERGENS, ASSESSMENT_OPTIONS, CAPABILITIES, CATALOG, CATALOG_VERSION,
    CHEWING_LEVELS, DIET_KEYS, DIET_TYPES, DIGESTION_LEVELS, FRAILTY_LEVELS, MEALS,
    MEAL_ORDER, ORDER_SOURCES, ORDER_STATUSES, SEVERITY_LEVELS, SPECIAL_STATUSES,
    SWALLOWING_LEVELS, TABOOS, TEXTURES, TEXTURE_ORDER, care_unit, now, slot_cutoff,
    slot_phase, slot_serve, today,
)

ACTIVE_ORDER_STATUSES = ("pending", "confirmed", "cooking", "ready", "delivered")
ACTIVE_SPECIAL_STATUSES = ("confirmed", "cooking", "ready", "checked")
STAFF_ROLES = {"care", "kitchen", "dietitian", "admin"}
CLINICAL_ROLES = {"care", "dietitian", "admin"}
PERSONAL_ROLES = {"elder", "family"}
ALL_ROLES = {"elder", "family", "care", "kitchen", "dietitian", "admin"}


def require(condition: Any, message: str, status: int = 409) -> None:
    if not condition:
        raise HTTPException(status_code=status, detail=message)


def resident_or_404(db, resident_id: int) -> dict[str, Any]:
    resident = storage.get_resident(db, resident_id)
    require(resident, "找不到这位长者", 404)
    return resident


def menu_or_404(db, day: str, meal: str) -> dict[str, Any]:
    menu = storage.get_menu(db, day, meal)
    require(menu, "这个餐次还没有发布菜单", 409)
    require(menu.get("status") == "published", "菜单尚未发布", 409)
    return menu


def check_state_day(day: Date) -> None:
    delta = (day - today()).days
    require(-2 <= delta <= 7, "只能查看前两日至未来七日的餐次", 422)


def check_work_day(day: Date) -> None:
    delta = (day - today()).days
    require(0 <= delta <= 7, "请选择今天至未来七天的日期", 422)


def _labels(resident: dict[str, Any]) -> dict[str, Any]:
    return {
        "capability_label": CAPABILITIES.get(resident.get("capability"), {}).get("label", ""),
        "texture_label": TEXTURES.get(resident.get("texture"), {}).get("label", "管饲"),
        "diet_labels": [DIET_TYPES[d]["label"] for d in resident.get("diet_orders", []) if d in DIET_TYPES],
        "allergy_labels": list(resident.get("allergies", [])),
        "taboo_labels": list(resident.get("taboos", [])),
    }


def public_resident(resident: dict[str, Any], *, kitchen: bool = False) -> dict[str, Any]:
    data = {
        "id": resident["id"], "name": resident["name"], "nickname": resident.get("nickname", ""),
        "age": resident.get("age"), "sex": resident.get("sex"), "room": resident.get("room", ""),
        "care_unit": resident.get("care_unit") or care_unit(resident.get("room", "")),
        "capability": resident.get("capability", ""),
        "texture": resident.get("texture", ""),
        "status": resident.get("status", "在住"),
    }
    data.update(_labels(resident))
    if kitchen:
        data.update({
            "allergies": resident.get("allergies", []),
            "diet_orders": resident.get("diet_orders", []),
            "taboos": resident.get("taboos", []),
            "tube_feeding": resident.get("tube_feeding", False),
            "special_needed": bool(resident.get("tube_feeding")),
        })
    return data


def kitchen_dish(dish: dict[str, Any]) -> dict[str, Any]:
    """Kitchen needs preparation data, not the clinical diet rationale."""
    keys = ("id", "name", "category", "tags", "ingredients", "allergens", "texture",
            "textures", "texture_notes", "meals", "grams", "kcal", "protein", "fat",
            "carbs", "sodium", "sugar", "gi", "cost", "image")
    return {**{key: dish.get(key) for key in keys}, "texture_label": TEXTURES.get(dish.get("texture"), {}).get("label", "")}


def serialize_dish(dish: dict[str, Any], role: str) -> dict[str, Any]:
    return kitchen_dish(dish) if role == "kitchen" else dish


def _now_iso() -> str:
    return now().isoformat()


# ---------------------------------------------------------------------------
# Decorators
# ---------------------------------------------------------------------------

def decorate_order(order: dict[str, Any], residents: dict[int, dict[str, Any]],
                   *, kitchen: bool = False) -> dict[str, Any]:
    resident = residents.get(order.get("resident"), {})
    data = {
        **order,
        "name": resident.get("name", ""), "nickname": resident.get("nickname", ""),
        "room": resident.get("room", ""), "care_unit": resident.get("care_unit", ""),
        "source_label": ORDER_SOURCES.get(order.get("source"), {}).get("label", order.get("source", "")),
        "status_label": ORDER_STATUSES.get(order.get("status"), {}).get("label", order.get("status", "")),
        "dishes": [
            {
                "dish": item.get("dish"),
                "name": CATALOG.get(item.get("dish"), {}).get("name", ""),
                "texture": item.get("texture", ""),
                "texture_label": TEXTURES.get(item.get("texture", ""), {}).get("label", ""),
                "note": item.get("note", ""),
            }
            for item in order.get("items", [])
        ],
    }
    if kitchen:
        data.pop("intent", None)
        data.pop("quota_used", None)
        data.pop("created_by", None)
    return data


def decorate_special(special: dict[str, Any], residents: dict[int, dict[str, Any]],
                     *, kitchen: bool = False) -> dict[str, Any]:
    resident = residents.get(special.get("resident"), {})
    data = {
        **special,
        "name": resident.get("name", ""), "nickname": resident.get("nickname", ""),
        "room": resident.get("room", ""), "care_unit": resident.get("care_unit", ""),
        "diet_label": DIET_TYPES.get(special.get("diet"), {}).get("label", ""),
        "texture_label": TEXTURES.get(special.get("texture"), {}).get("label", ""),
        "status_label": SPECIAL_STATUSES.get(special.get("status"), {}).get("label", ""),
        "dishes": [
            {
                "dish": item.get("dish"), "name": CATALOG.get(item.get("dish"), {}).get("name", ""),
                "texture": item.get("texture", ""),
                "texture_label": TEXTURES.get(item.get("texture"), {}).get("label", ""),
                "note": item.get("note", ""),
            }
            for item in special.get("items", [])
        ],
    }
    if kitchen:
        data.pop("created_by", None)
    return data


def decorate_request(item: dict[str, Any], residents: dict[int, dict[str, Any]]) -> dict[str, Any]:
    resident = residents.get(item.get("resident"), {})
    return {
        **item, "name": resident.get("name", ""), "nickname": resident.get("nickname", ""),
        "room": resident.get("room", ""), "care_unit": resident.get("care_unit", ""),
        "alternative_dish_name": CATALOG.get(item.get("alternative_dish"), {}).get("name", ""),
        "alternative_names": [CATALOG[i]["name"] for i in item.get("alternatives", []) if i in CATALOG],
    }


def decorate_adjustment(item: dict[str, Any], residents: dict[int, dict[str, Any]],
                        orders: dict[int, dict[str, Any]]) -> dict[str, Any]:
    resident = residents.get(item.get("resident"), {})
    order = orders.get(item.get("order"), {})
    return {
        **item, "name": resident.get("name", ""), "room": resident.get("room", ""),
        "care_unit": resident.get("care_unit", ""),
        "order_status": order.get("status", ""),
        "current_items": [
            {"dish": entry.get("dish"), "name": CATALOG.get(entry.get("dish"), {}).get("name", ""),
             "texture": entry.get("texture", "")}
            for entry in order.get("items", [])
        ],
        "proposed_dishes": [
            {"dish": entry.get("dish"), "name": CATALOG.get(entry.get("dish"), {}).get("name", ""),
             "texture": entry.get("texture", "")}
            for entry in item.get("items", [])
        ],
    }


def decorate_family(item: dict[str, Any], residents: dict[int, dict[str, Any]]) -> dict[str, Any]:
    resident = residents.get(item.get("resident"), {})
    return {**item, "name": resident.get("name", ""), "nickname": resident.get("nickname", ""),
            "room": resident.get("room", ""), "care_unit": resident.get("care_unit", "")}


# ---------------------------------------------------------------------------
# Quotas / tokens / menu audit
# ---------------------------------------------------------------------------

def quota_map(db, residents: Iterable[dict[str, Any]], day: str) -> dict[int, dict[str, int]]:
    return {resident["id"]: storage.quota_available(db, resident["id"], day)
            for resident in residents}


def menu_token(db, day: str, meal: str, items: list[int]) -> str:
    residents = storage.get_residents(db)
    specials = storage.get_specials(db, day=day, meal=meal, statuses=ACTIVE_SPECIAL_STATUSES)
    settings = storage.get_settings(db)
    payload = {
        "date": day, "meal": meal, "items": sorted(items), "catalog": CATALOG_VERSION,
        "residents": [
            [r["id"], r.get("texture"), r.get("allergies"), r.get("diet_orders"),
             r.get("taboos"), r.get("chewing"), r.get("swallowing"), r.get("tube_feeding")]
            for r in residents
        ],
        "specials": [[s["resident"], s["diet"], s["texture"], s["items"]] for s in specials],
        "settings": settings.get("version", 1),
    }
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                     default=str).encode()).hexdigest()


def preview_menu(db, day: str, meal: str, items: list[int]) -> dict[str, Any]:
    require(items, "请至少选择一道菜", 422)
    require(len(set(items)) == len(items), "同一道菜请只选择一次", 422)
    for dish_id in items:
        require(dish_id in CATALOG, "存在未知菜品", 422)
        require(meal in CATALOG[dish_id]["meals"], f"{CATALOG[dish_id]['name']}不在{MEALS[meal]['label']}供应", 422)
    residents = storage.get_residents(db)
    specials = storage.get_specials(db, day=day, meal=meal, statuses=ACTIVE_SPECIAL_STATUSES)
    special_ids = {special["resident"] for special in specials}
    annotations = safety.menu_annotations(
        residents, items, special_residents=special_ids,
        quota_by_resident=quota_map(db, residents, day))
    token = menu_token(db, day, meal, items)
    return {
        "date": day, "meal": meal, "items": items, "token": token,
        "annotations": annotations, "warnings": annotations["warnings"],
        "coverage": annotations["coverage"],
    }


# ---------------------------------------------------------------------------
# Alerts / KPI / demand / video prompts
# ---------------------------------------------------------------------------

def _has_selected(db, resident_id: int, day: str, meal: str) -> bool:
    if storage.active_order(db, resident_id, day, meal):
        return True
    return bool(storage.get_specials(db, resident=resident_id, day=day, meal=meal,
                                     statuses=ACTIVE_SPECIAL_STATUSES + ("delivered",)))


def missed_streak(db, resident: dict[str, Any], day: Date, meal: str) -> int:
    count = 0
    cursor = day - timedelta(days=1)
    admitted = resident.get("admission_date")
    while count < 7:
        if admitted and cursor.isoformat() < admitted:
            break
        if _has_selected(db, resident["id"], cursor.isoformat(), meal):
            break
        count += 1
        cursor -= timedelta(days=1)
    return count


def build_alerts(db, residents: list[dict[str, Any]], day: str, meal: str,
                 phase: dict[str, Any]) -> dict[str, Any]:
    specials = storage.get_specials(db, day=day, meal=meal, statuses=ACTIVE_SPECIAL_STATUSES)
    special_by = {item["resident"]: item for item in specials}
    rows = []
    pending_orders = []
    for resident in residents:
        order = storage.active_order(db, resident["id"], day, meal)
        special = special_by.get(resident["id"])
        if resident.get("tube_feeding") and not special:
            rows.append({
                "resident": resident["id"], "name": resident.get("nickname") or resident["name"],
                "room": resident.get("room"), "unit": resident.get("care_unit"),
                "type": "special_missing", "severity": "high",
                "missed_streak": missed_streak(db, resident, Date.fromisoformat(day), meal),
                "outreach": None,
                "text": "管饲长者尚无本餐特殊餐医嘱", "order_status": "",
            })
            continue
        if order or special:
            if order and order["status"] == "pending":
                pending_orders.append(decorate_order(order, {r["id"]: r for r in residents}))
            continue
        streak = missed_streak(db, resident, Date.fromisoformat(day), meal)
        outreach = storage.get_outreach(db, resident=resident["id"], day=day, meal=meal)
        outreach = outreach[0] if outreach else None
        if phase["phase"] in {"locked", "served"}:
            severity = "overdue"
        elif 0 <= phase["minutes_left"] <= 120:
            severity = "urgent"
        else:
            severity = "open"
        rows.append({
            "resident": resident["id"], "name": resident.get("nickname") or resident["name"],
            "room": resident.get("room"), "unit": resident.get("care_unit"),
            "type": "unselected", "severity": severity, "missed_streak": streak,
            "outreach": outreach, "text": "本餐尚未选餐",
            "order_status": "",
        })
    units: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        units[row["unit"] or "未分区"].append(row)
    return {
        "date": day, "meal": meal, "phase": phase,
        "total": len(rows), "overdue": sum(1 for row in rows if row["severity"] == "overdue"),
        "urgent": sum(1 for row in rows if row["severity"] == "urgent"),
        "units": [{"unit": unit, "rows": sorted(items, key=lambda row: (
            {"overdue": 0, "high": 0, "urgent": 1, "open": 2}.get(row["severity"], 3), row["room"]))}
            for unit, items in units.items()],
        "pending_orders": pending_orders,
    }


def _recent_dishes(db, resident_id: int, days: int = 7) -> list[dict[str, Any]]:
    since = (now() - timedelta(days=days)).isoformat()
    orders = storage.get_orders(db, resident=resident_id, statuses=("delivered",))
    result = []
    for order in orders:
        if str(order.get("created_at", "")) < since:
            continue
        for item in order.get("items", []):
            dish = CATALOG.get(item.get("dish"))
            if dish:
                result.append(dish)
    return result


def _feedback_summary(db, resident_id: int | None = None) -> dict[str, Any]:
    feedback = storage.get_feedback(db, resident=resident_id)
    total = len(feedback)
    positive = sum(1 for item in feedback if item.get("rating") == 1)
    negative = sum(1 for item in feedback if item.get("rating") == -1)
    leftover = sum(float(item.get("leftover", 100 - item.get("intake", 100))) for item in feedback)
    return {
        "count": total, "positive": positive, "negative": negative,
        "leftover_rate": round(leftover / total, 1) if total else 0,
        "low_intake": sum(1 for item in feedback if int(item.get("intake", 100)) <= 25),
    }


def _special_errors(db) -> int:
    rows = storage.get_audit(db, limit=500)
    return sum(1 for row in rows if row.get("action") == "特殊餐核对失败")


def _safety_violations(db) -> list[dict[str, Any]]:
    residents = {r["id"]: r for r in storage.get_residents(db)}
    violations = []
    for order in storage.get_orders(db, statuses=("pending", "confirmed", "cooking", "ready")):
        resident = residents.get(order["resident"])
        if not resident:
            continue
        # An order that consumed an elastic quota is still safe: replay the same
        # quota allowance so the audit does not misclassify the authorised choice.
        quota = storage.quota_available(db, resident["id"], order.get("date"))
        for diet in order.get("quota_used") or []:
            quota[diet] = max(1, quota.get(diet, 0))
        for item in order.get("items", []):
            dish = CATALOG.get(item.get("dish"))
            if not dish:
                violations.append({"order": order["id"], "dish": item.get("dish"), "reason": "未知菜品"})
                continue
            result = safety.evaluate_dish(resident, dish, quota_available=quota)
            if result["status"] == "excluded":
                violations.append({"order": order["id"], "dish": dish["name"],
                                   "reason": result["hard_reasons"][0]["detail"] if result["hard_reasons"] else ""})
    return violations


def _model_scope(db, settings: dict[str, Any]) -> dict[str, Any]:
    model = settings.get("model", {})
    min_events = int(model.get("min_events", 5))
    positive: dict[int, set[int]] = defaultdict(set)
    for event in storage.get_events(db):
        if event.get("kind") in {"choose", "favorite"} and float(event.get("weight", 0)) > 0:
            source = str(event.get("source") or "")
            if source in {"", "elder"}:
                positive[event["resident"]].add(event["dish"])
    residents = storage.get_residents(db)
    eligible = [r for r in residents if r.get("capability") == "autonomous"
                and len(positive.get(r["id"], set())) >= min_events]
    return {
        "enabled": model.get("enabled", True), "ranker": model.get("ranker", "hybrid"),
        "min_events": min_events, "eligible": len(eligible),
        "autonomous": sum(1 for r in residents if r.get("capability") == "autonomous"),
        "cold": sum(1 for r in residents if r.get("capability") == "autonomous"
                    and len(positive.get(r["id"], set())) < min_events),
        "eligible_ids": [r["id"] for r in eligible],
    }


def build_kpis(db, residents: list[dict[str, Any]], day: str, meal: str,
               annotations: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
    orders = storage.get_orders(db)
    active_orders = [order for order in orders if order.get("status") != "cancelled"]
    feedback = storage.get_feedback(db)
    since = (now() - timedelta(days=7)).isoformat()
    recent_feedback = [item for item in feedback if str(item.get("created_at", "")) >= since]
    requests = storage.get_requests(db)
    specials = storage.get_specials(db)
    proxy = sum(1 for order in active_orders if order.get("source") == "care_proxy")
    leftover = sum(float(item.get("leftover", 100 - item.get("intake", 100))) for item in recent_feedback)
    resolved = [item for item in requests if item.get("status") != "pending" and item.get("resolved_at")]
    response_hours = []
    for item in resolved:
        try:
            created = datetime.fromisoformat(item["created_at"])
            ended = datetime.fromisoformat(item["resolved_at"])
            response_hours.append(max(0.0, (ended - created).total_seconds() / 3600))
        except (KeyError, ValueError):
            pass
    series = []
    for offset in range(6, -1, -1):
        target = (today() - timedelta(days=offset)).isoformat()
        day_orders = [order for order in active_orders if order.get("date") == target]
        day_feedback = [item for item in feedback if str(item.get("created_at", "")).startswith(target)]
        day_requests = [item for item in requests if str(item.get("created_at", "")).startswith(target)]
        series.append({
            "date": target, "orders": len(day_orders),
            "delivered": sum(1 for order in day_orders if order.get("status") == "delivered"),
            "feedback": len(day_feedback),
            "leftover_rate": round(sum(float(item.get("leftover", 0)) for item in day_feedback)
                                   / max(1, len(day_feedback)), 1),
            "requests": len(day_requests),
        })
    units = []
    for unit in settings.get("institution", {}).get("units", []):
        members = [r for r in residents if r.get("care_unit") == unit]
        selected = 0
        for resident in members:
            if storage.active_order(db, resident["id"], day, meal):
                selected += 1
            elif storage.get_specials(db, resident=resident["id"], day=day, meal=meal,
                                      statuses=ACTIVE_SPECIAL_STATUSES):
                selected += 1
        units.append({"unit": unit, "residents": len(members), "selected": selected,
                      "unselected": len(members) - selected})
    coverage = annotations.get("coverage", {})
    pending_requests = sum(1 for item in requests if item.get("status") == "pending")
    special_checked = sum(1 for special in specials if special.get("checked"))
    return {
        "orders": len(active_orders), "delivered": sum(1 for order in active_orders if order.get("status") == "delivered"),
        "pending_orders": sum(1 for order in active_orders if order.get("status") in {"pending", "confirmed", "cooking", "ready"}),
        "proxy_rate": round(proxy / len(active_orders) * 100, 1) if active_orders else 0,
        "leftover_rate": round(leftover / len(recent_feedback), 1) if recent_feedback else 0,
        "feedback_count": len(recent_feedback),
        "low_intake": sum(1 for item in recent_feedback if int(item.get("intake", 100)) <= 25),
        "special_total": len(specials), "special_checked": special_checked,
        "special_errors": _special_errors(db),
        "safety_violations": len(_safety_violations(db)),
        "requests_total": len(requests), "requests_pending": pending_requests,
        "request_response_rate": round(len(resolved) / len(requests) * 100, 1) if requests else 0,
        "request_sla_hours": round(sum(response_hours) / len(response_hours), 1) if response_hours else 0,
        "coverage": {
            "oral": coverage.get("oral", 0), "covered": coverage.get("covered", 0),
            "uncovered": len(coverage.get("uncovered", [])),
            "average_choices": coverage.get("average_choices", 0),
        },
        "model": _model_scope(db, settings),
        "units": units, "series": series,
    }


def build_demand(db, residents: dict[int, dict[str, Any]], day: str, meal: str) -> dict[str, Any]:
    orders = storage.get_orders(db, day=day, meal=meal,
                                statuses=("pending", "confirmed", "cooking", "ready", "delivered"))
    specials = storage.get_specials(db, day=day, meal=meal,
                                    statuses=("confirmed", "cooking", "ready", "checked", "delivered"))
    by_dish: dict[tuple[int, str], dict[str, Any]] = {}
    by_type: Counter = Counter()
    total = 0
    for order in orders:
        if order.get("status") == "pending":
            continue
        for item in order.get("items", []):
            dish_id, texture = item.get("dish"), item.get("texture", "regular")
            key = (dish_id, texture)
            if dish_id not in CATALOG:
                continue
            entry = by_dish.setdefault(key, {
                "dish": dish_id, "name": CATALOG[dish_id]["name"], "texture": texture,
                "texture_label": TEXTURES.get(texture, {}).get("label", ""),
                "count": 0, "ordinary": 0, "special": 0,
            })
            entry["count"] += 1
            entry["ordinary"] += 1
            total += 1
            by_type[TEXTURES.get(texture, {}).get("label", "普食")] += 1
    for special in specials:
        if special.get("status") == "cancelled":
            continue
        diet_label = DIET_TYPES.get(special.get("diet"), {}).get("label", "特殊餐")
        by_type[diet_label] += 1
        total += 1
        for item in special.get("items", []):
            dish_id, texture = item.get("dish"), item.get("texture", special.get("texture", "regular"))
            if dish_id not in CATALOG:
                continue
            key = (dish_id, texture)
            entry = by_dish.setdefault(key, {
                "dish": dish_id, "name": CATALOG[dish_id]["name"], "texture": texture,
                "texture_label": TEXTURES.get(texture, {}).get("label", ""),
                "count": 0, "ordinary": 0, "special": 0,
            })
            entry["count"] += 1
            entry["special"] += 1
    menu = storage.get_menu(db, day, meal)
    inventory = storage.get_inventory(db, day, meal)
    stock_by = {row["dish"]: row for row in inventory}
    needed: Counter = Counter()
    for order in orders:
        if order.get("status") == "pending":
            continue
        for item in order.get("items", []):
            needed[item.get("dish")] += 1
    for special in specials:
        for item in special.get("items", []):
            needed[item.get("dish")] += 1
    stock_rows = []
    for dish_id in (menu["items"] if menu else []):
        stock = stock_by.get(dish_id, {}).get("stock", 0)
        required = needed.get(dish_id, 0)
        stock_rows.append({
            "dish": dish_id, "name": CATALOG[dish_id]["name"], "stock": stock,
            "required": required, "shortfall": max(0, required - stock),
            "unit": stock_by.get(dish_id, {}).get("unit", "份"),
        })
    labels = [decorate_special(special, residents, kitchen=True) for special in specials
              if special.get("status") != "delivered"]
    return {
        "date": day, "meal": meal, "total_portions": total,
        "by_dish": sorted(by_dish.values(), key=lambda item: (-item["count"], item["name"])),
        "by_type": [{"type": key, "count": value} for key, value in by_type.most_common()],
        "inventory": stock_rows,
        "shortages": [row for row in stock_rows if row["shortfall"] > 0],
        "labels": labels,
        "feedback": _feedback_summary(db),
    }


def video_prompts(db, resident_id: int) -> list[dict[str, Any]]:
    events = storage.get_video_events(db, resident_id)
    by_video: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        by_video[event.get("video")].append(event)
    prompts = []
    seen = set()
    for video in VIDEOS:
        items = sorted(by_video.get(video["id"], []), key=lambda item: item.get("created_at", ""))
        if not items:
            continue
        latest = items[-1]
        if latest.get("action") in {"complete", "dismiss"}:
            continue
        if latest.get("action") == "push" and video["id"] not in seen:
            seen.add(video["id"])
            prompts.append({
                "video": video, "trigger": latest.get("trigger", "care_push"),
                "reason": TRIGGER_LABELS.get(latest.get("trigger", ""), "护理为您推送"),
                "source": latest.get("by", "care"), "pushed_at": latest.get("created_at", ""),
            })
    # Repeated rejection of green vegetables is itself a trigger.
    if "greens-for-teeth" not in seen:
        rejections = 0
        for event in storage.get_events(db, resident=resident_id):
            if event.get("kind") != "reject":
                continue
            dish = CATALOG.get(event.get("dish"))
            if dish and dish.get("flags", {}).get("vegetarian"):
                rejections += 1
        if rejections >= 3:
            video = VIDEO_BY_ID["greens-for-teeth"]
            prompts.append({
                "video": video, "trigger": "reject:蔬食",
                "reason": "连续换掉绿叶菜，可能是咬不动而不是不爱吃",
                "source": "event", "pushed_at": _now_iso(),
            })
    return prompts


def _push_video(db, resident_id: int, video_id: str, trigger: str, by: str = "elder") -> None:
    if not video_id or video_id not in VIDEO_BY_ID:
        return
    existing = storage.get_video_events(db, resident_id)
    active = [item for item in existing if item.get("video") == video_id]
    if active and active[-1].get("action") in {"push", "play"}:
        return
    if active and active[-1].get("action") in {"complete", "dismiss"}:
        return
    storage.add_video_event(db, {
        "resident": resident_id, "video": video_id, "trigger": trigger,
        "action": "push", "by": by,
    })


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

def build_state(db, *, role: str, resident_id: int, day: Date, meal: str) -> dict[str, Any]:
    require(role in ALL_ROLES, "未知角色", 422)
    require(meal in MEALS, "未知餐次", 422)
    check_state_day(day)
    residents = storage.get_residents(db)
    by_id = {resident["id"]: resident for resident in residents}
    resident = resident_or_404(db, resident_id)
    day_text = day.isoformat()
    phase = slot_phase(day, meal)
    menu = storage.get_menu(db, day_text, meal)
    items = menu["items"] if menu and menu.get("status") == "published" else []
    specials_slot = storage.get_specials(db, day=day_text, meal=meal, statuses=ACTIVE_SPECIAL_STATUSES)
    special_ids = {special["resident"] for special in specials_slot}
    quotas = quota_map(db, residents, day_text)
    annotations = safety.menu_annotations(
        residents, items, special_residents=special_ids,
        quota_by_resident=quotas)
    evals = annotations["evaluations"].get(resident_id, {})
    special_active = resident_id in special_ids
    settings = storage.get_settings(db)
    events = storage.get_events(db)
    feedback_all = storage.get_feedback(db)
    rules = storage.get_rules(db)
    favorites = storage.get_favorites(db, resident_id)

    candidates = [CATALOG[dish_id] for dish_id in items
                  if evals.get(dish_id, {}).get("status") in {"allowed", "modified"}
                  and not special_active]
    ranking = recommender.rank(
        resident, candidates, evaluations=evals, events=events, feedback=feedback_all,
        favorites=favorites, rules=rules, settings=settings)
    if special_active:
        ranking["model"] = {
            **ranking["model"], "mode": "special", "name": "特殊餐医嘱，不参与推荐",
            "cold": False, "eligible": False,
        }
        ranking["ranked"] = []

    kitchen = role == "kitchen"
    clinical = role in CLINICAL_ROLES
    personal = role in PERSONAL_ROLES

    selected_resident = (public_resident(resident, kitchen=True) if kitchen
                         else {**resident, **_labels(resident)})
    visible_residents = []
    for person in residents:
        if personal:
            visible_residents.append(public_resident(person))
        elif kitchen:
            visible_residents.append(public_resident(person, kitchen=True))
        else:
            visible_residents.append({**person, **_labels(person)})

    catalog = [serialize_dish(dish, role) for dish in CATALOG.values()]
    menu_payload = _menu_view(role, resident, menu, items, evals, annotations,
                              special_active, personal)
    excluded = []
    if personal or clinical:
        evals_by_id = annotations["evaluations"].get(resident_id, {})
        for dish_id in items:
            result = evals_by_id.get(dish_id)
            if result and result["status"] == "excluded":
                excluded.append({
                    "dish": serialize_dish(CATALOG[dish_id], role),
                    "evaluation": result,
                    "alternatives": safety.safe_alternatives(resident, CATALOG[dish_id], evals_by_id),
                })

    order = storage.active_order(db, resident_id, day_text, meal)
    if order:
        order = decorate_order(order, by_id, kitchen=kitchen)

    order_scope = None if kitchen else (resident_id if personal else None)
    orders = storage.get_orders(db, resident=order_scope) if not kitchen else storage.get_orders(db)
    orders = [decorate_order(item, by_id, kitchen=kitchen) for item in orders[:80]]

    special_scope = resident_id if personal else None
    specials = storage.get_specials(db, resident=special_scope)
    specials = [decorate_special(item, by_id, kitchen=kitchen) for item in specials[:60]]

    feedback = [] if kitchen else storage.get_feedback(db, resident=resident_id if personal else None)
    if kitchen:
        feedback = []
    favorites = favorites if (personal or clinical) else []

    requests_scope = resident_id if personal else None
    requests = storage.get_requests(db, resident=requests_scope)
    requests = [decorate_request(item, by_id) for item in requests[:60]]

    adjustments_scope = resident_id if personal else None
    raw_orders = {item["id"]: item for item in storage.get_orders(db)}
    adjustments = storage.get_adjustments(db, resident=adjustments_scope)
    adjustments = [decorate_adjustment(item, by_id, raw_orders) for item in adjustments[:60]]

    family_scope = resident_id if personal else None
    family_inputs = storage.get_family_inputs(db, resident=family_scope)
    family_inputs = [decorate_family(item, by_id) for item in family_inputs[:40]]

    alerts = build_alerts(db, residents, day_text, meal, phase) if role in {"care", "admin"} else None
    kpis = build_kpis(db, residents, day_text, meal, annotations, settings) if role in {"admin", "dietitian", "care", "kitchen"} else None
    demand = build_demand(db, by_id, day_text, meal) if role in {"kitchen", "admin"} else None
    prompts = video_prompts(db, resident_id) if role in {"elder", "family", "care", "admin"} else []
    notes = [item for item in storage.get_notes(db)] if role in {"care", "dietitian", "admin", "kitchen"} else []
    rules_payload = rules if role in {"dietitian", "admin"} else []
    audit = storage.get_audit(db) if role == "admin" else []
    experiment = _load_experiment() if role == "admin" else None

    stats = _stats(db, role, residents, resident_id, day_text, meal, alerts, demand,
                   requests, adjustments)
    response = {
        "today": today().isoformat(), "now": _now_iso(), "role": role,
        "date": day_text, "meal": meal, "phase": phase,
        "cutoff": phase,
        "institution": settings.get("institution", {}),
        "meals": [
            {"key": key, "label": MEALS[key]["label"], "serve": MEALS[key]["serve"].strftime("%H:%M"),
             "cutoff": MEALS[key]["cutoff"].strftime("%H:%M"),
             "cutoff_at": slot_cutoff(day, key).isoformat(),
             "serve_at": slot_serve(day, key).isoformat()}
            for key in MEAL_ORDER
        ],
        "resident": selected_resident,
        "residents": visible_residents,
        "catalog": catalog,
        "menu": menu_payload,
        "ranked": [dict(row, dish=serialize_dish(row, role)) for row in ranking["ranked"]]
        if not kitchen else [],
        "model": ranking["model"] if not kitchen else None,
        "excluded": excluded,
        "favorites": favorites,
        "order": order,
        "orders": orders,
        "specials": specials,
        "feedback": feedback,
        "feedback_summary": _feedback_summary(db, resident_id if personal else None),
        "requests": requests,
        "adjustments": adjustments,
        "family_inputs": family_inputs,
        "alerts": alerts,
        "outreach": [item for item in storage.get_outreach(db) if role in {"care", "admin"}] if role in {"care", "admin"} else [],
        "notes": notes,
        "rules": rules_payload,
        "videos": VIDEOS,
        "content": content_service.build_content_state(
            db, role=role, resident=resident, day=day),
        "assistant": assistant.config(),
        "care_messages_unread": (
            storage.care_unread_count(db, resident_id, f"{role}:{resident_id}")
            if role in {"elder", "family", "care", "admin"} else 0
        ),
        "video_prompts": prompts,
        "myths": MYTHS if role in {"care", "dietitian", "admin"} else [],
        "quotas": storage.get_quotas(db, resident_id),
        "quota_available": quotas.get(resident_id, {}),
        "settings": _settings_view(role, settings),
        "audit": audit,
        "experiment": experiment,
        "kpis": kpis,
        "demand": demand,
        "inventory": demand["inventory"] if demand else [],
        "labels": demand["labels"] if demand else [],
        "stats": stats,
        "assessments": ASSESSMENT_OPTIONS if role in {"care", "dietitian", "admin"} else {
            "textures": ASSESSMENT_OPTIONS["textures"], "diets": ASSESSMENT_OPTIONS["diets"],
        },
        "allergens": list(ALLERGENS), "tags": sorted({tag for d in CATALOG.values() for tag in d["tags"]}),
        "catalog_version": CATALOG_VERSION,
    }
    return response


def _menu_view(role: str, resident: dict[str, Any], menu: dict[str, Any] | None,
               items: list[int], evals: dict[int, dict[str, Any]],
               annotations: dict[str, Any], special_active: bool, personal: bool) -> dict[str, Any]:
    if not menu:
        return {"date": "", "meal": "", "status": "none", "items": [], "dishes": [],
                "coverage": None, "warnings": []}
    base = {
        "date": menu["date"], "meal": menu["meal"], "status": menu.get("status", ""),
        "published_at": menu.get("published_at", ""), "published_by": menu.get("published_by", ""),
        "version": menu.get("version", 1), "items": items,
    }
    if personal:
        dishes = []
        for dish_id in items:
            result = evals.get(dish_id)
            dishes.append({**CATALOG[dish_id], "my": result})
        choices = sum(1 for result in evals.values() if result["status"] in {"allowed", "modified"})
        base.update({
            "dishes": dishes,
            "coverage": {
                "choices": choices,
                "allowed": sum(1 for result in evals.values() if result["status"] == "allowed"),
                "modified": sum(1 for result in evals.values() if result["status"] == "modified"),
                "quota": sum(1 for result in evals.values() if result["status"] == "quota"),
                "excluded": sum(1 for result in evals.values() if result["status"] == "excluded"),
                "special": special_active,
            },
            "warnings": [],
        })
        return base
    dishes = annotations["dishes"]
    if role == "kitchen":
        dishes = [
            {**kitchen_dish(dish), "suitability": {
                key: dish["suitability"].get(key, 0)
                for key in ("allowed", "modified", "quota", "excluded", "eaters")
            }}
            for dish in dishes
        ]
        coverage = {
            "oral": annotations["coverage"]["oral"],
            "covered": annotations["coverage"]["covered"],
            "uncovered": len(annotations["coverage"]["uncovered"]),
            "average_choices": annotations["coverage"]["average_choices"],
        }
        warnings = _kitchen_warnings(annotations["warnings"])
    else:
        coverage = annotations["coverage"]
        warnings = annotations["warnings"]
    if role != "kitchen":
        dishes = [
            {**dish, "my": evals.get(dish["id"])}
            for dish in dishes
        ]
    base.update({"dishes": dishes, "coverage": coverage, "warnings": warnings,
                 "resident_rows": annotations.get("residents", []) if role != "kitchen" else []})
    return base


def _kitchen_warnings(warnings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for warning in warnings:
        count = len(warning.get("residents", []))
        if warning["code"] == "uncovered":
            text = f"{count} 位长者在本餐没有安全可选菜品，请与营养师确认"
        elif warning["code"] == "tube_no_special":
            text = f"{count} 位管饲长者尚无特殊餐医嘱"
        elif warning["code"] == "thin_choice":
            text = warning["text"]
        else:
            text = warning["text"]
        result.append({"code": warning["code"], "level": warning["level"], "text": text})
    return result


def _settings_view(role: str, settings: dict[str, Any]) -> dict[str, Any] | None:
    if role == "admin":
        return settings
    if role == "dietitian":
        return {"quota": settings.get("quota"), "model": settings.get("model"),
                "menu": settings.get("menu"), "institution": settings.get("institution")}
    if role == "kitchen":
        return {"menu": settings.get("menu"), "cutoffs": settings.get("cutoffs"),
                "institution": settings.get("institution")}
    if role == "care":
        return {"quota": settings.get("quota"), "institution": settings.get("institution")}
    return None


def _stats(db, role: str, residents: list[dict[str, Any]], resident_id: int,
           day: str, meal: str, alerts: dict[str, Any] | None,
           demand: dict[str, Any] | None, requests: list[dict[str, Any]],
           adjustments: list[dict[str, Any]]) -> dict[str, Any]:
    if role in PERSONAL_ROLES:
        orders = storage.get_orders(db, resident=resident_id)
        return {
            "orders": len(orders), "delivered": sum(1 for order in orders if order.get("status") == "delivered"),
            "pending": sum(1 for order in orders if order.get("status") in {"pending", "confirmed"}),
            "favorites": len(storage.get_favorites(db, resident_id)),
            "feedback": len(storage.get_feedback(db, resident=resident_id)),
            "requests": len(requests),
        }
    if role == "care":
        return {
            "residents": len(residents),
            "oral": sum(1 for resident in residents if not resident.get("tube_feeding")),
            "unselected": (alerts or {}).get("total", 0),
            "overdue": (alerts or {}).get("overdue", 0),
            "pending_requests": sum(1 for item in requests if item.get("status") == "pending"),
            "pending_adjustments": sum(1 for item in adjustments if item.get("status") == "pending"),
            "pending_orders": len((alerts or {}).get("pending_orders", [])),
        }
    if role == "kitchen":
        return {
            "portions": (demand or {}).get("total_portions", 0),
            "dishes": len((demand or {}).get("by_dish", [])),
            "specials": len((demand or {}).get("labels", [])),
            "shortages": len((demand or {}).get("shortages", [])),
            "pending_requests": sum(1 for item in requests if item.get("status") == "pending"),
        }
    if role == "dietitian":
        return {
            "residents": len(residents),
            "high_risk": sum(1 for resident in residents
                             if int(resident.get("frailty") or 0) >= 2 or resident.get("weight_loss")),
            "notes_open": sum(1 for item in storage.get_notes(db) if item.get("status") == "open"),
            "rules_draft": sum(1 for item in storage.get_rules(db) if item.get("status") == "draft"),
            "pending_requests": sum(1 for item in requests if item.get("status") == "pending"),
        }
    kpis = build_kpis(db, residents, day, meal, {
        "coverage": {"oral": sum(1 for r in residents if not r.get("tube_feeding")),
                     "covered": 0, "uncovered": [], "average_choices": 0}},
        storage.get_settings(db))
    return {
        "residents": len(residents), "orders": kpis["orders"], "delivered": kpis["delivered"],
        "leftover_rate": kpis["leftover_rate"], "proxy_rate": kpis["proxy_rate"],
        "special_errors": kpis["special_errors"], "requests_pending": kpis["requests_pending"],
        "safety_violations": kpis["safety_violations"],
    }


def _load_experiment() -> dict[str, Any] | None:
    from pathlib import Path
    path = Path(__file__).with_name("experiment_report.json")
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------

def _build_items(resident: dict[str, Any], dish_ids: list[int], textures: dict[int, str],
                 evals: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for dish_id in dish_ids:
        evaluation = evals.get(dish_id)
        require(evaluation, "菜品未在本餐供应，请刷新菜单")
        require(evaluation["status"] in {"allowed", "modified", "quota"},
                "存在不适合的菜品：" + (evaluation["hard_reasons"][0]["detail"]
                                         if evaluation["hard_reasons"] else "安全约束未通过"))
        chosen = textures.get(dish_id) or evaluation.get("texture")
        require(chosen in CATALOG[dish_id]["textures"],
                f"{CATALOG[dish_id]['name']}不支持所选质地", 422)
        require(TEXTURES[chosen]["order"] >= TEXTURES.get(resident.get("texture", "regular"), {}).get("order", 0),
                f"{CATALOG[dish_id]['name']}的质地低于档案要求", 422)
        result.append({
            "dish": dish_id, "texture": chosen,
            "note": (CATALOG[dish_id]["texture_notes"].get(chosen, "")
                     if chosen != CATALOG[dish_id]["texture"] else ""),
        })
    return result


def place_order(db, *, role: str, resident: dict[str, Any], day: Date, meal: str,
                dish_ids: list[int], textures: dict[int, str], note: str,
                quota_confirm: bool, intent_note: str = "") -> dict[str, Any]:
    check_work_day(day)
    phase = slot_phase(day, meal)
    require(phase["phase"] == "open", "本餐已截止，请由护理发起配餐调整", 409)
    require(len(set(dish_ids)) == len(dish_ids), "同一道菜请只选择一次", 422)
    require(1 <= len(dish_ids) <= 8, "每餐请选择 1 至 8 道菜", 422)
    menu = menu_or_404(db, day.isoformat(), meal)
    require(role in {"elder", "care", "admin"}, "当前角色不能直接下单", 403)
    if role == "elder":
        require(resident.get("capability") != "proxy", "此档案需由护理人员代选", 403)
        require(resident["capability"] in {"autonomous", "assisted"}, "档案能力类型无效", 409)
    special_active = bool(storage.get_specials(db, resident=resident["id"], day=day.isoformat(),
                                                meal=meal, statuses=ACTIVE_SPECIAL_STATUSES))
    require(not special_active, "本餐已有特殊餐医嘱，不能重复下普通餐", 409)
    evals = safety.evaluate_menu(
        resident, menu["items"], quota_available=storage.quota_available(db, resident["id"], day),
        special_active=special_active)
    for dish_id in dish_ids:
        require(dish_id in menu["items"], "菜品未在本餐供应，请刷新菜单")
    items = _build_items(resident, dish_ids, textures, evals)
    quota_diets = [evals[dish_id].get("quota_diet") for dish_id in dish_ids
                   if evals[dish_id].get("status") == "quota"]
    if quota_diets:
        require(role in {"care", "admin"} and quota_confirm,
                "弹性配额需护理确认并记录，请提交护理端处理", 409)
        for diet in set(quota_diets):
            require(storage.quota_available(db, resident["id"], day).get(diet, 0) > 0,
                    "弹性配额已用完", 409)
    existing = storage.active_order(db, resident["id"], day.isoformat(), meal)
    if existing:
        require(existing["status"] in {"pending", "confirmed"}, "这笔餐单已进入备餐流程，无法修改", 409)
    capability = resident["capability"]
    if role == "elder":
        source = "elder"
        status = "confirmed" if capability == "autonomous" else "pending"
        intent = {"expressed_by": "本人", "assisted_by": "", "proxy_reason": ""}
    else:
        if capability == "proxy":
            source, status = "care_proxy", "confirmed"
            intent = {"expressed_by": "护理观察/家属", "assisted_by": "护理人员",
                      "proxy_reason": "认知或表达受限，由护理代选"}
        elif capability == "assisted":
            source, status = "care_escort", "confirmed"
            intent = {"expressed_by": "本人（口头表达）", "assisted_by": "护理人员", "proxy_reason": ""}
        else:
            source, status = "care_confirm", "confirmed"
            intent = {"expressed_by": "本人", "assisted_by": "护理人员", "proxy_reason": ""}
    if intent_note:
        intent["note"] = intent_note[:120]
    order = {
        "resident": resident["id"], "date": day.isoformat(), "meal": meal,
        "items": items, "note": note[:120], "source": source, "status": status,
        "intent": intent, "quota_used": sorted(set(quota_diets)), "created_by": role,
        "created_at": _now_iso(), "updated_at": _now_iso(),
    }
    if existing:
        order["id"] = existing["id"]
        order["created_at"] = existing.get("created_at", order["created_at"])
        storage.save_order(db, order)
        order_id = existing["id"]
    else:
        order = storage.save_order(db, order)
        order_id = order["id"]
    for diet in sorted(set(quota_diets)):
        storage.consume_quota(db, resident["id"], diet, order_id, key=storage.week_key(day))
    if role == "elder" and capability == "autonomous":
        for item in items:
            storage.add_event(db, resident["id"], item["dish"], "choose", 2.0,
                              meta={"source": "elder", "context": "选餐"})
    storage.log(db, f"{role}:{resident['id']}", "提交餐单", {
        "order": order_id, "date": day.isoformat(), "meal": meal,
        "items": [item["dish"] for item in items], "source": source, "status": status,
    })
    return {"ok": True, "id": order_id, "status": status, "order": decorate_order(
        order, {resident["id"]: resident})}


def confirm_order(db, *, order_id: int, role: str, actor_resident: int) -> dict[str, Any]:
    require(role in {"care", "admin"}, "只有护理端可以确认陪同选餐", 403)
    order = storage.get_order(db, order_id)
    require(order, "找不到这笔餐单", 404)
    require(order["status"] == "pending", "这笔餐单不在待确认状态", 409)
    resident = resident_or_404(db, order["resident"])
    menu = menu_or_404(db, order["date"], order["meal"])
    evals = safety.evaluate_menu(
        resident, menu["items"], quota_available=storage.quota_available(db, resident["id"], order["date"]))
    for item in order["items"]:
        result = evals.get(item["dish"])
        require(result and result["status"] in {"allowed", "modified"},
                "餐单中有菜品已不适合当前档案，请重新选择")
    order["status"] = "confirmed"
    order["source"] = "care_confirm"
    order.setdefault("intent", {})
    order["intent"]["assisted_by"] = "护理人员"
    order["intent"]["confirmed_at"] = _now_iso()
    storage.save_order(db, order)
    storage.log(db, f"{role}:{actor_resident}", "确认陪同选餐", {"order": order_id})
    return {"ok": True, "order": decorate_order(order, {resident["id"]: resident})}


def cancel_order(db, *, order_id: int, role: str, actor_resident: int) -> dict[str, Any]:
    order = storage.get_order(db, order_id)
    require(order, "找不到这笔餐单", 404)
    require(role in {"elder", "care", "admin"}, "当前角色不能取消餐单", 403)
    if role == "elder":
        require(order["resident"] == actor_resident, "只能取消自己的餐单", 403)
    resident = resident_or_404(db, order["resident"])
    require(order["status"] in {"pending", "confirmed"}, "餐单已进入制作流程，无法取消", 409)
    check_work_day(Date.fromisoformat(order["date"]))
    require(slot_phase(Date.fromisoformat(order["date"]), order["meal"])["phase"] == "open",
            "本餐已截止，请走配餐调整通道", 409)
    order["status"] = "cancelled"
    order["cancelled_at"] = _now_iso()
    storage.save_order(db, order)
    if order.get("source") == "elder" and resident.get("capability") == "autonomous":
        for item in order.get("items", []):
            storage.add_event(db, resident["id"], item["dish"], "cancel", -1.0,
                              meta={"source": "elder", "context": "取消选餐"})
    storage.log(db, f"{role}:{actor_resident}", "取消餐单", {"order": order_id})
    return {"ok": True}


def advance_order(db, *, order_id: int, status: str, role: str, actor_resident: int) -> dict[str, Any]:
    require(role in {"kitchen", "admin"}, "只有配餐端可以推进出餐状态", 403)
    flow = {"confirmed": "cooking", "cooking": "ready", "ready": "delivered"}
    order = storage.get_order(db, order_id)
    require(order, "找不到这笔餐单", 404)
    require(flow.get(order["status"]) == status, "餐单状态已变化，请刷新后再操作", 409)
    order["status"] = status
    if status == "delivered":
        order["delivered_at"] = _now_iso()
    storage.save_order(db, order)
    storage.log(db, f"{role}:{actor_resident}", "推进餐单", {"order": order_id, "status": status})
    return {"ok": True, "status": status}


def record_feedback(db, *, role: str, actor_resident: int, order_id: int, dish_id: int,
                    rating: int, intake: int, reason: str, note: str) -> dict[str, Any]:
    require(role in {"elder", "care", "admin"}, "当前角色不能记录进食反馈", 403)
    order = storage.get_order(db, order_id)
    require(order, "找不到这笔餐单", 404)
    if role == "elder":
        require(order["resident"] == actor_resident, "只能反馈自己的餐单", 403)
        require(order["status"] == "delivered", "仅已送达的餐单可以反馈", 409)
    resident = resident_or_404(db, order["resident"])
    require(order["status"] == "delivered", "仅已送达的餐单可以反馈", 409)
    require(dish_id in [item["dish"] for item in order["items"]], "该菜品不在餐单内", 422)
    feedback = {
        "order_id": order_id, "resident": resident["id"], "dish": dish_id,
        "source": "elder" if role == "elder" else "care",
        "rating": rating, "intake": intake, "leftover": 100 - intake,
        "reason": reason[:80], "note": note[:120],
        "created_at": _now_iso(),
    }
    storage.save_feedback(db, feedback)
    if role == "elder" and resident.get("capability") == "autonomous":
        dish = CATALOG.get(dish_id, {})
        barrier_words = ("太硬", "咬不动", "嚼不动", "太咸", "太淡", "凉了", "分量", "太油", "没味道")
        if any(word in reason for word in barrier_words):
            storage.add_event(db, resident["id"], dish_id, "barrier", 0.0,
                              meta={"source": "elder", "reason": reason, "context": "质地/口味障碍"})
        elif "吃腻" in reason:
            storage.add_event(db, resident["id"], dish_id, "tired", 0.7,
                              meta={"source": "elder", "reason": reason})
        elif rating > 0:
            storage.add_event(db, resident["id"], dish_id, "rate", 4.0,
                              meta={"source": "elder", "reason": reason})
        elif rating < 0 or intake <= 25:
            storage.add_event(db, resident["id"], dish_id, "reject", -4.0,
                              meta={"source": "elder", "reason": reason})
        if dish.get("flags", {}).get("vegetarian"):
            recent = storage.get_feedback(db, resident=resident["id"], since=(now() - timedelta(days=7)).isoformat())
            veg_rejects = 0
            for item in recent:
                if item.get("rating") is not None and int(item.get("rating", 0)) <= 0 and \
                        CATALOG.get(item.get("dish"), {}).get("flags", {}).get("vegetarian"):
                    veg_rejects += 1
            if veg_rejects >= 3:
                _push_video(db, resident["id"], "greens-for-teeth", "reject:蔬食", "event")
    storage.log(db, f"{role}:{actor_resident}", "进食反馈", {
        "order": order_id, "dish": dish_id, "rating": rating, "intake": intake, "reason": reason,
    })
    return {"ok": True, "feedback": feedback, "video_prompts": video_prompts(db, resident["id"])}


# ---------------------------------------------------------------------------
# Profile and family input
# ---------------------------------------------------------------------------

def update_profile(db, *, resident: dict[str, Any], role: str, actor_resident: int,
                   changes: dict[str, Any]) -> dict[str, Any]:
    require(role in CLINICAL_ROLES, "只有护理/营养师可以修改膳食档案", 403)
    allowed = {
        "capability", "texture", "allergies", "diet_orders", "taboos", "chewing",
        "swallowing", "digestion", "frailty", "severity", "tube_feeding", "meds",
        "outdoor_minutes", "bowel", "appetite", "weight", "height", "preferences",
        "notes", "cognition", "mobility", "weight_loss", "anemia", "fever", "fluid_low",
    }
    changes = {key: value for key, value in changes.items() if key in allowed}
    require(changes, "请选择要修改的内容", 422)
    if "capability" in changes:
        require(changes["capability"] in CAPABILITIES, "未知能力类型", 422)
    if "texture" in changes:
        require(changes["texture"] in {*TEXTURES, "nil"}, "未知质地等级", 422)
    for key in ("chewing", "swallowing", "digestion", "frailty", "severity"):
        if key in changes:
            require(isinstance(changes[key], int) and 0 <= changes[key] <= 4, f"{key} 评估值无效", 422)
    if "allergies" in changes:
        require(isinstance(changes["allergies"], list), "过敏原格式无效", 422)
    if "diet_orders" in changes:
        require(set(changes["diet_orders"]).issubset(DIET_KEYS), "存在未知治疗饮食", 422)
    if "taboos" in changes:
        require(set(changes["taboos"]).issubset(TABOOS), "存在未知民族宗教禁忌", 422)
    merged = {**resident, **changes}
    if merged.get("tube_feeding") or merged.get("swallowing") == 4:
        merged["tube_feeding"] = True
        merged["texture"] = "nil"
        if "enteral" not in merged.get("diet_orders", []):
            merged["diet_orders"] = [*merged.get("diet_orders", []), "enteral"]
    else:
        if merged.get("texture") == "nil":
            merged["texture"] = "soft"
        if "enteral" in merged.get("diet_orders", []):
            merged["diet_orders"] = [diet for diet in merged["diet_orders"] if diet != "enteral"]
    merged["assessed_at"] = _now_iso()
    merged["assessed_by"] = f"{role}:{actor_resident}"
    merged["care_unit"] = care_unit(merged.get("room", ""))
    storage.save_resident(db, merged)
    cancelled = []
    for order in storage.get_orders(db, resident=resident["id"],
                                    statuses=("pending", "confirmed")):
        if any(safety.evaluate_dish(merged, CATALOG.get(item["dish"]))["status"] == "excluded"
               for item in order.get("items", []) if item.get("dish") in CATALOG):
            order["status"] = "cancelled"
            order["cancelled_at"] = _now_iso()
            order["cancel_reason"] = "档案变更导致安全冲突"
            storage.save_order(db, order)
            cancelled.append(order["id"])
    storage.log(db, f"{role}:{actor_resident}", "修改膳食档案", {
        "resident": resident["id"], "fields": sorted(changes), "cancelled": cancelled,
    })
    return {"ok": True, "resident": merged, "cancelled": cancelled}


def update_preferences(db, *, resident: dict[str, Any], role: str,
                       preferences: list[str]) -> dict[str, Any]:
    require(role in {"elder", "care", "dietitian", "admin"}, "当前角色不能修改偏好", 403)
    tags = {tag for dish in CATALOG.values() for tag in dish["tags"]}
    require(set(preferences).issubset(tags), "存在未知口味标签", 422)
    resident["preferences"] = list(dict.fromkeys(preferences))
    storage.save_resident(db, resident)
    storage.log(db, f"{role}:{resident['id']}", "更新口味偏好", {"preferences": preferences})
    return {"ok": True}


def add_family_input(db, *, resident: dict[str, Any], role: str, author: str,
                     relation: str, text: str, tags: list[str]) -> dict[str, Any]:
    require(role in {"family", "care", "admin"}, "当前角色不能提交家属信息", 403)
    require(text.strip(), "请填写家属提供的信息", 422)
    item = {
        "resident": resident["id"], "author": author[:30] or "家属",
        "relation": relation[:20] or "家属", "text": text[:300],
        "tags": tags[:8], "status": "pending", "channel": "家属端",
        "created_at": _now_iso(), "reviewed_by": "", "reviewed_at": "",
    }
    item = storage.add_family_input(db, item)
    storage.log(db, f"{role}:{resident['id']}", "提交家属偏好", {"family_input": item["id"]})
    return {"ok": True, "item": item}


def review_family_input(db, *, item_id: int, role: str, actor_resident: int,
                        status: str) -> dict[str, Any]:
    require(role in CLINICAL_ROLES, "只有护理/营养师可以审核家属偏好", 403)
    require(status in {"accepted", "rejected"}, "审核状态无效", 422)
    rows = [item for item in storage.get_family_inputs(db) if item.get("id") == item_id]
    require(rows, "找不到这条家属信息", 404)
    item = rows[0]
    if item.get("restriction"):
        require(item["status"] == "pending", "此条限制已审核")
        person = resident_or_404(db, item["resident"])
        person.get("pending_limits", {}).pop(str(item_id), None)
        if status == "accepted":
            field = item["restriction"]
            update_profile(db, resident=person, role=role, actor_resident=actor_resident,
                           changes={field: list(dict.fromkeys([*person[field], item["value"]]))})
        else:
            storage.save_resident(db, person)
    item["status"] = status
    item["reviewed_by"] = f"{role}:{actor_resident}"
    item["reviewed_at"] = _now_iso()
    storage.save_family_input(db, item)
    if status == "accepted" and not item.get("restriction"):
        resident = resident_or_404(db, item["resident"])
        tags = [tag for tag in item.get("tags", [])
                if tag in {t for dish in CATALOG.values() for t in dish["tags"]}]
        resident["preferences"] = list(dict.fromkeys([*resident.get("preferences", []), *tags]))
        storage.save_resident(db, resident)
    storage.log(db, f"{role}:{actor_resident}", "审核家属偏好", {
        "family_input": item_id, "status": status,
    })
    return {"ok": True, "item": item}


# ---------------------------------------------------------------------------
# Search and add-dish requests
# ---------------------------------------------------------------------------

def search(db, *, resident: dict[str, Any], role: str, text: str, day: Date,
           meal: str) -> dict[str, Any]:
    require(role in {"elder", "family", "care", "admin"}, "当前角色不能发起搜索", 403)
    check_state_day(day)
    menu = storage.get_menu(db, day.isoformat(), meal)
    items = menu["items"] if menu else []
    evals = safety.evaluate_menu(
        resident, items, quota_available=storage.quota_available(db, resident["id"], day))
    result = safety.assist_search(
        resident, text, meal=meal,
        date_label="明天" if day == today() + timedelta(days=1) else day.strftime("%m月%d日"),
        menu_ids=items, quota_available=storage.quota_available(db, resident["id"], day),
        recent_dishes=_recent_dishes(db, resident["id"]))
    result = _serialize_search(result, role)
    search_record = {
        "resident": resident["id"], "text": text[:120], "date": day.isoformat(), "meal": meal,
        "tier": result["tier"], "intent": result["intent"],
        "video": result.get("video"), "request": bool(result.get("request")),
        "summary": result.get("one_liner", "")[:160], "created_at": _now_iso(),
    }
    storage.add_search(db, search_record)
    if result.get("video"):
        _push_video(db, resident["id"], result["video"],
                    "nutrition" if result["intent"] == "nutrition" else "texture", "elder")
    return result


def _serialize_search(result: dict[str, Any], role: str) -> dict[str, Any]:
    data = dict(result)
    data["matches"] = [
        {**item, "dish": serialize_dish(item["dish"], role)}
        for item in result.get("matches", [])
    ]
    data["alternatives"] = [
        {**item, "dish": serialize_dish(item["dish"], role)}
        for item in result.get("alternatives", [])
    ]
    return data


def create_request(db, *, resident: dict[str, Any], role: str, desired: str, text: str,
                   category: str, day: Date, meal: str, reason: str,
                   alternatives: list[int], source: str) -> dict[str, Any]:
    require(role in {"elder", "family", "care", "admin"}, "当前角色不能提交加菜请求", 403)
    require(desired.strip(), "请填写想吃的菜", 422)
    check_state_day(day)
    item = {
        "resident": resident["id"], "date": day.isoformat(), "meal": meal,
        "text": (text or desired).strip()[:120], "desired": desired.strip()[:40],
        "category": category[:10] or "其他", "reason": reason[:160],
        "status": "pending", "reply": "", "alternative_dish": None,
        "alternative_date": "", "alternatives": [i for i in alternatives if i in CATALOG][:5],
        "source": source if source in {"search", "elder", "family", "care"} else role,
        "created_at": _now_iso(), "resolved_at": "", "handled_by": "",
    }
    item = storage.add_request(db, item)
    storage.log(db, f"{role}:{resident['id']}", "提交加菜请求", {"request": item["id"]})
    return {"ok": True, "request": item}


def reply_request(db, *, request_id: int, role: str, actor_resident: int,
                  status: str, reply: str, alternative_dish: int | None,
                  alternative_date: str, add_to_menu: bool) -> dict[str, Any]:
    require(role in {"kitchen", "admin", "dietitian"}, "只有配餐/营养师可以处理加菜请求", 403)
    require(status in {"accepted", "substituted", "rejected"}, "处理状态无效", 422)
    require(reply.strip(), "请给老人一个有理由的回复", 422)
    rows = [item for item in storage.get_requests(db) if item.get("id") == request_id]
    require(rows, "找不到这条加菜请求", 404)
    item = rows[0]
    if status == "substituted":
        require(alternative_dish in CATALOG, "替代菜品不存在", 422)
    if alternative_dish is not None:
        require(alternative_dish in CATALOG, "替代菜品不存在", 422)
    item.update({
        "status": status, "reply": reply[:200], "alternative_dish": alternative_dish,
        "alternative_date": alternative_date, "resolved_at": _now_iso(),
        "handled_by": f"{role}:{actor_resident}",
    })
    if add_to_menu and alternative_dish in CATALOG:
        target_day = alternative_date or item.get("date")
        menu = storage.get_menu(db, target_day, item.get("meal"))
        if menu and alternative_dish not in menu["items"]:
            menu["items"] = [*menu["items"], alternative_dish]
            menu["version"] = int(menu.get("version", 0)) + 1
            storage.save_menu(db, menu)
    storage.save_request(db, item)
    storage.log(db, f"{role}:{actor_resident}", "处理加菜请求", {
        "request": request_id, "status": status, "alternative": alternative_dish,
    })
    item["alternative_dish_name"] = CATALOG.get(alternative_dish or 0, {}).get("name", "")
    item["alternative_names"] = [CATALOG[i]["name"] for i in item.get("alternatives", []) if i in CATALOG]
    return {"ok": True, "request": item}


# ---------------------------------------------------------------------------
# Post-cutoff adjustments
# ---------------------------------------------------------------------------

def _impact(db, order: dict[str, Any], proposed: list[dict[str, Any]], day: str, meal: str) -> dict[str, Any]:
    current = Counter(item["dish"] for item in order.get("items", []))
    new = Counter(item["dish"] for item in proposed)
    delta = {str(dish): new[dish] - current[dish] for dish in set(current) | set(new)
             if new[dish] != current[dish]}
    inventory = {row["dish"]: row for row in storage.get_inventory(db, day, meal)}
    shortages = []
    for dish, change in delta.items():
        dish_id = int(dish)
        row = inventory.get(dish_id)
        if row and change > 0 and row.get("stock", 0) < change:
            shortages.append(CATALOG.get(dish_id, {}).get("name", str(dish_id)))
    return {"delta": delta, "stock": "库存充足" if not shortages else "缺货：" + "、".join(shortages),
            "schedule": "尚未开始制作" if order.get("status") == "confirmed" else "已进入制作，需配餐确认"}


def create_adjustment(db, *, resident: dict[str, Any], role: str, order_id: int,
                      dish_ids: list[int], textures: dict[int, str], reason: str) -> dict[str, Any]:
    require(role in {"care", "dietitian", "admin"}, "只有护理/营养师可以发起餐单调整", 403)
    order = storage.get_order(db, order_id)
    require(order, "找不到这笔餐单", 404)
    require(order["resident"] == resident["id"], "餐单与长者不匹配", 403)
    require(order["status"] == "confirmed", "餐单已开始制作，无法调整", 409)
    require(slot_phase(Date.fromisoformat(order["date"]), order["meal"])["phase"] in {"locked", "served"},
            "本餐尚未截止，可直接修改餐单", 409)
    require(len(set(dish_ids)) == len(dish_ids) and 1 <= len(dish_ids) <= 8, "餐单菜品数量无效", 422)
    menu = menu_or_404(db, order["date"], order["meal"])
    evals = safety.evaluate_menu(resident, menu["items"],
                                 quota_available=storage.quota_available(db, resident["id"], order["date"]))
    for dish_id in dish_ids:
        require(dish_id in menu["items"], "菜品未在本餐供应", 422)
    items = _build_items(resident, dish_ids, textures, evals)
    adjustment = {
        "order": order_id, "resident": resident["id"], "date": order["date"], "meal": order["meal"],
        "items": items, "previous_items": order.get("items", []), "reason": reason[:160],
        "status": "pending", "reply": "", "impact": _impact(db, order, items, order["date"], order["meal"]),
        "requested_by": f"{role}:{resident['id']}", "created_at": _now_iso(), "resolved_at": "",
    }
    adjustment = storage.add_adjustment(db, adjustment)
    storage.log(db, f"{role}:{resident['id']}", "发起餐单调整", {
        "adjustment": adjustment["id"], "order": order_id,
    })
    return {"ok": True, "adjustment": adjustment}


def decide_adjustment(db, *, adjustment_id: int, role: str, actor_resident: int,
                      status: str, reply: str) -> dict[str, Any]:
    require(role in {"kitchen", "admin"}, "只有配餐端可以处理调整", 403)
    require(status in {"accepted", "rejected"}, "处理状态无效", 422)
    require(reply.strip(), "请填写处理说明", 422)
    rows = [item for item in storage.get_adjustments(db) if item.get("id") == adjustment_id]
    require(rows, "找不到这条调整", 404)
    adjustment = rows[0]
    require(adjustment["status"] == "pending", "这条调整已处理", 409)
    order = storage.get_order(db, adjustment["order"])
    require(order, "原餐单不存在", 404)
    if status == "accepted":
        require(order["status"] == "confirmed", "餐单已开始制作，无法调整", 409)
        resident = resident_or_404(db, adjustment["resident"])
        order["items"] = adjustment["items"]
        storage.save_order(db, order)
        adjustment["status"] = "accepted"
    else:
        adjustment["status"] = "rejected"
    adjustment["reply"] = reply[:200]
    adjustment["resolved_at"] = _now_iso()
    adjustment["handled_by"] = f"{role}:{actor_resident}"
    storage.save_adjustment(db, adjustment)
    storage.log(db, f"{role}:{actor_resident}", "处理餐单调整", {
        "adjustment": adjustment_id, "status": adjustment["status"],
    })
    return {"ok": True, "adjustment": adjustment}


# ---------------------------------------------------------------------------
# Special meals
# ---------------------------------------------------------------------------

def create_special(db, *, resident: dict[str, Any], role: str, day: Date, meal: str,
                   diet: str, texture: str, items: list[dict[str, Any]], note: str) -> dict[str, Any]:
    require(role in {"care", "dietitian", "admin"}, "只有护理/营养师可以下特殊餐医嘱", 403)
    require(diet in DIET_TYPES, "未知特殊餐类型", 422)
    require(texture in TEXTURES, "未知质地等级", 422)
    check_work_day(day)
    cleaned = []
    if diet != "enteral":
        require(items, "特殊餐需要选择菜品", 422)
        evals = safety.evaluate_menu(resident, [item["dish"] for item in items])
        for item in items:
            dish = CATALOG.get(item.get("dish"))
            require(dish, "特殊餐菜品不存在", 422)
            require(item.get("texture") in dish["textures"], "菜品不支持所选质地", 422)
            result = evaluate_special_item(resident, dish, item["texture"])
            require(result["status"] in {"allowed", "modified", "quota"},
                    "特殊餐中有不适合的菜品：" + (result["hard_reasons"][0]["detail"]
                                                  if result["hard_reasons"] else "安全约束未通过"))
            cleaned.append({"dish": dish["id"], "texture": item["texture"],
                            "note": item.get("note", "")[:80]})
    label = safety.label_code(day.isoformat(), meal, resident["id"], diet, texture)
    special = {
        "resident": resident["id"], "date": day.isoformat(), "meal": meal, "diet": diet,
        "texture": texture, "items": cleaned, "note": note[:160], "status": "confirmed",
        "label": label, "checked": False, "checked_at": "", "created_at": _now_iso(),
        "created_by": f"{role}:{resident['id']}", "kitchen_note": "",
    }
    existing = storage.get_specials(db, resident=resident["id"], day=day.isoformat(), meal=meal,
                                    statuses=ACTIVE_SPECIAL_STATUSES + ("delivered",))
    require(not existing, "本餐已有特殊餐医嘱，请先取消原医嘱", 409)
    special = storage.save_special(db, special)
    for order in storage.get_orders(db, resident=resident["id"], day=day.isoformat(), meal=meal,
                                    statuses=("pending", "confirmed")):
        order["status"] = "cancelled"
        order["cancel_reason"] = "改为特殊餐医嘱"
        storage.save_order(db, order)
    storage.log(db, f"{role}:{resident['id']}", "下特殊餐医嘱", {
        "special": special["id"], "diet": diet, "texture": texture,
    })
    return {"ok": True, "special": special}


def evaluate_special_item(resident: dict[str, Any], dish: dict[str, Any], texture: str) -> dict[str, Any]:
    """Evaluate allergies/taboos/texture for a prescribed special meal."""
    clone = {**resident, "texture": texture, "diet_orders": []}
    return safety.evaluate_dish(clone, dish)


def advance_special(db, *, special_id: int, role: str, actor_resident: int,
                    status: str) -> dict[str, Any]:
    require(role in {"kitchen", "admin"}, "只有配餐端可以推进特殊餐", 403)
    flow = {"confirmed": "cooking", "cooking": "ready", "checked": "delivered"}
    rows = [item for item in storage.get_specials(db) if item.get("id") == special_id]
    require(rows, "找不到这份特殊餐", 404)
    special = rows[0]
    require(flow.get(special["status"]) == status,
            "请先完成核对（ready→checked）再送达" if special["status"] == "ready" else "特殊餐状态已变化", 409)
    special["status"] = status
    if status == "delivered":
        special["delivered_at"] = _now_iso()
    storage.save_special(db, special)
    storage.log(db, f"{role}:{actor_resident}", "推进特殊餐", {
        "special": special_id, "status": status,
    })
    return {"ok": True, "special": special}


def check_special(db, *, special_id: int, role: str, actor_resident: int,
                  code: str) -> dict[str, Any]:
    require(role in {"kitchen", "admin"}, "只有配餐端可以核对特殊餐标签", 403)
    rows = [item for item in storage.get_specials(db) if item.get("id") == special_id]
    require(rows, "找不到这份特殊餐", 404)
    special = rows[0]
    require(special["status"] in {"ready", "checked"}, "餐食尚未完成，暂不能核对", 409)
    if code.strip().upper() != str(special.get("label", "")).upper():
        special["check_errors"] = int(special.get("check_errors", 0)) + 1
        storage.save_special(db, special)
        storage.log(db, f"{role}:{actor_resident}", "特殊餐核对失败", {
            "special": special_id, "expected": special.get("label"), "got": code[:40],
        })
        # A failed scan must survive the request rollback: commit the audit and the
        # error counter before returning the safety stop to the caller.
        db.commit()
        require(False, "标签与餐食不匹配，请立即停止出餐并复核", 409)
    special["checked"] = True
    special["checked_at"] = _now_iso()
    special["status"] = "checked"
    storage.save_special(db, special)
    storage.log(db, f"{role}:{actor_resident}", "特殊餐核对", {
        "special": special_id, "label": special.get("label"), "result": "通过",
    })
    return {"ok": True, "special": special}


# ---------------------------------------------------------------------------
# Menu publication, outreach, quota, video, rules, notes, settings
# ---------------------------------------------------------------------------

def publish_menu(db, *, role: str, actor_resident: int, day: Date, meal: str,
                 items: list[int], token: str, acknowledge: bool,
                 override_reason: str) -> dict[str, Any]:
    require(role in {"kitchen", "dietitian", "admin"}, "当前角色不能发布菜单", 403)
    check_work_day(day)
    preview = preview_menu(db, day.isoformat(), meal, items)
    require(token == preview["token"], "菜单或长者档案已变化，请重新预览", 409)
    high = [warning for warning in preview["warnings"] if warning.get("level") == "high"]
    if high and not acknowledge:
        raise HTTPException(status_code=409, detail={
            "message": "菜单存在高风险警告，请确认后再发布",
            "warnings": high,
        })
    if high and not override_reason.strip():
        require(False, "存在高风险警告，请填写放行理由并留存记录", 422)
    menu = {
        "date": day.isoformat(), "meal": meal, "items": items,
        "status": "published", "published_at": _now_iso(),
        "published_by": f"{role}:{actor_resident}", "version": 1,
        "override_reason": override_reason[:200] if high else "",
    }
    existing = storage.get_menu(db, day.isoformat(), meal)
    if existing:
        menu["version"] = int(existing.get("version", 0)) + 1
    storage.save_menu(db, menu)
    storage.log(db, f"{role}:{actor_resident}", "发布菜单", {
        "date": day.isoformat(), "meal": meal, "items": items,
        "warnings": len(preview["warnings"]), "override": bool(high),
    })
    return {"ok": True, "menu": menu, "warnings": preview["warnings"],
            "coverage": preview["coverage"], "token": preview["token"]}


def suggest_menu(db, *, day: Date, meal: str) -> dict[str, Any]:
    check_work_day(day)
    residents = storage.get_residents(db)
    existing = storage.get_menu(db, day.isoformat(), meal)
    recent = storage.get_menus(db, day - timedelta(days=3), 3)
    recent_ids = [dish for menu in recent for dish in menu.get("items", [])]
    result = safety.suggest_menu(
        residents, meal=meal, existing=(existing or {}).get("items", []), recent=recent_ids)
    return {"ok": True, "items": result["items"],
            "annotations": result["annotations"], "notes": result["notes"]}


def record_outreach(db, *, resident: dict[str, Any], role: str, day: Date, meal: str,
                    status: str, note: str) -> dict[str, Any]:
    require(role in {"care", "admin"}, "只有护理端可以记录催办", 403)
    require(status in {"contacted", "refused", "ill", "forgot", "skip"}, "状态无效", 422)
    item = {"resident": resident["id"], "date": day.isoformat(), "meal": meal,
            "status": status, "note": note[:200], "by": f"{role}:{resident['id']}",
            "created_at": _now_iso()}
    item = storage.add_outreach(db, item)
    storage.log(db, f"{role}:{resident['id']}", "未选餐催办", {"outreach": item["id"], "status": status})
    return {"ok": True, "outreach": item}


def grant_quota(db, *, resident: dict[str, Any], role: str, diet: str, note: str,
                day: Date | None = None) -> dict[str, Any]:
    require(role in {"care", "dietitian", "admin"}, "只有护理/营养师可以授予弹性配额", 403)
    require(diet in safety.QUOTA_DIETS, "该饮食类型不支持弹性配额", 422)
    settings = storage.get_settings(db)
    weekly = int(settings.get("quota", {}).get(diet, 0))
    current = storage.quota_available(db, resident["id"], day).get(diet, 0)
    require(current < weekly, f"本周该饮食配额已用完（上限 {weekly} 次）", 409)
    item = storage.grant_quota(db, resident["id"], diet, granted_by=f"{role}:{resident['id']}",
                               note=note, day=day)
    storage.log(db, f"{role}:{resident['id']}", "弹性配额授予", {
        "quota": item["id"], "diet": diet, "week": item["week"]})
    return {"ok": True, "quota": item}


def video_event(db, *, resident: dict[str, Any], role: str, video_id: str,
                action: str, trigger: str) -> dict[str, Any]:
    require(role in {"elder", "family", "care", "admin"}, "当前角色不能记录视频事件", 403)
    require(video_id in VIDEO_BY_ID, "视频不存在", 404)
    require(action in {"play", "complete", "dismiss"}, "视频动作无效", 422)
    event = storage.add_video_event(db, {
        "resident": resident["id"], "video": video_id, "trigger": trigger[:40],
        "action": action, "by": role, "created_at": _now_iso(),
    })
    return {"ok": True, "event": event}


def push_video(db, *, resident: dict[str, Any], role: str, video_id: str,
               trigger: str, note: str) -> dict[str, Any]:
    require(role in {"care", "dietitian", "admin"}, "只有护理/营养师可以推送视频", 403)
    require(video_id in VIDEO_BY_ID, "视频不存在", 404)
    _push_video(db, resident["id"], video_id, trigger or "care_push", f"{role}:{resident['id']}")
    storage.log(db, f"{role}:{resident['id']}", "推送小课堂", {"video": video_id, "note": note})
    return {"ok": True, "prompts": video_prompts(db, resident["id"])}


def create_rule(db, *, role: str, actor_resident: int, kind: str, from_dish: int,
                to_dish: int, nutrient: str, rationale: str) -> dict[str, Any]:
    require(role in {"dietitian", "admin"}, "只有营养师可以维护替代规则", 403)
    require(kind in {"texture", "nutrition"}, "规则类型无效", 422)
    require(from_dish in CATALOG and to_dish in CATALOG, "规则菜品不存在", 422)
    require(rationale.strip(), "请填写临床理由", 422)
    rule = {
        "kind": kind, "from": from_dish, "to": to_dish, "nutrient": nutrient[:20],
        "rationale": rationale[:300], "status": "draft", "approved_by": "",
        "created_by": f"{role}:{actor_resident}", "created_at": _now_iso(),
    }
    rule = storage.add_rule(db, rule)
    storage.log(db, f"{role}:{actor_resident}", "新增替代规则", {"rule": rule["id"]})
    return {"ok": True, "rule": rule}


def decide_rule(db, *, rule_id: int, role: str, actor_resident: int, status: str) -> dict[str, Any]:
    require(role in {"dietitian", "admin"}, "只有营养师可以审核替代规则", 403)
    require(status in {"approved", "disabled"}, "规则状态无效", 422)
    rows = [item for item in storage.get_rules(db) if item.get("id") == rule_id]
    require(rows, "找不到这条规则", 404)
    rule = rows[0]
    rule["status"] = status
    rule["approved_by"] = f"{role}:{actor_resident}"
    rule["approved_at"] = _now_iso()
    storage.save_rule(db, rule)
    storage.log(db, f"{role}:{actor_resident}", "审核替代规则", {"rule": rule_id, "status": status})
    return {"ok": True, "rule": rule}


def create_note(db, *, role: str, actor_resident: int, day: Date, meal: str,
                text: str) -> dict[str, Any]:
    require(role in {"elder", "family", "care", "dietitian", "admin"},
            "当前角色不能创建营养备注", 403)
    require(text.strip(), "请填写备注内容", 422)
    note = storage.add_note(db, {
        "date": day.isoformat(), "meal": meal, "kind": "nutrition_gap",
        "text": text[:400], "status": "open", "created_by": f"{role}:{actor_resident}",
        "created_at": _now_iso(),
    })
    storage.log(db, f"{role}:{actor_resident}", "创建营养备注", {"note": note["id"]})
    return {"ok": True, "note": note}


def complete_note(db, *, note_id: int, role: str, actor_resident: int) -> dict[str, Any]:
    require(role in {"care", "dietitian", "admin"}, "当前角色不能处理营养备注", 403)
    rows = [item for item in storage.get_notes(db) if item.get("id") == note_id]
    require(rows, "找不到这条备注", 404)
    note = rows[0]
    note["status"] = "done"
    note["done_by"] = f"{role}:{actor_resident}"
    note["done_at"] = _now_iso()
    storage.save_note(db, note)
    storage.log(db, f"{role}:{actor_resident}", "完成营养备注", {"note": note_id})
    return {"ok": True, "note": note}


def update_settings(db, *, role: str, actor_resident: int, changes: dict[str, Any]) -> dict[str, Any]:
    require(role == "admin", "只有管理员可以修改系统设置", 403)
    if "model" in changes:
        model = changes["model"]
        require(isinstance(model, dict), "模型配置格式无效", 422)
        if "ranker" in model:
            require(model["ranker"] in {"hybrid", "itemcf", "usercf", "popular"}, "未知排序模型", 422)
        if "min_events" in model:
            require(isinstance(model["min_events"], int) and 1 <= model["min_events"] <= 20,
                    "最小行为数需在 1-20 之间", 422)
        model["updated_at"] = _now_iso()
        model["updated_by"] = f"admin:{actor_resident}"
    if "quota" in changes:
        quota = changes["quota"]
        require(isinstance(quota, dict), "配额配置格式无效", 422)
        for key, value in quota.items():
            require(key in DIET_TYPES and isinstance(value, int) and 0 <= value <= 7,
                    "配额配置无效", 422)
    if "menu" in changes:
        require(isinstance(changes["menu"], dict), "菜单配置格式无效", 422)
    settings = storage.save_settings(db, changes)
    storage.log(db, f"admin:{actor_resident}", "修改系统设置", {"keys": sorted(changes)})
    return {"ok": True, "settings": settings}
