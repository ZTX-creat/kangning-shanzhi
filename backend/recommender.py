"""Collaborative ranking strictly inside the safety-approved candidate set.

The ranking layer is intentionally subordinate: it only orders dishes that
already passed :mod:`backend.safety`. New residents, care-selected residents
and residents with insufficient evidence never receive collaborative scores.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from math import sqrt
from typing import Any, Iterable

from .domain import CATALOG, now

POSITIVE_KINDS = {"choose", "favorite", "rate"}
NEGATIVE_KINDS = {"reject", "tired", "cancel"}
OWN_SOURCES = {"", "elder", "self", "本人"}


def _stamp(event: dict[str, Any]) -> datetime | None:
    raw = event.get("created_at")
    if not raw:
        return None
    try:
        return datetime.fromisoformat(str(raw))
    except ValueError:
        return None


def _age_days(event: dict[str, Any], at: datetime) -> float:
    stamp = _stamp(event)
    if not stamp:
        return 0.0
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=at.tzinfo)
    return max(0.0, (at - stamp).total_seconds() / 86400)


def _cosine(left: dict[int, float], right: dict[int, float]) -> float:
    overlap = left.keys() & right.keys()
    if not overlap:
        return 0.0
    norm = sqrt(sum(value * value for value in left.values())
                * sum(value * value for value in right.values()))
    if not norm:
        return 0.0
    cosine = sum(left[item] * right[item] for item in overlap) / norm
    return max(0.0, cosine) * len(overlap) / (len(overlap) + 1)


def _normalize(values: dict[int, float]) -> dict[int, float]:
    peak = max([0.0, *values.values()])
    return {key: value / peak for key, value in values.items()} if peak else {}


def _own_events(events: Iterable[dict[str, Any]], resident: int) -> list[dict[str, Any]]:
    result = []
    for event in events:
        if event.get("resident") != resident or event.get("dish") is None:
            continue
        source = str(event.get("source") or "").strip()
        if source and source not in OWN_SOURCES:
            continue
        result.append(event)
    return result


def _matrices(events: Iterable[dict[str, Any]], at: datetime) -> tuple[
        dict[int, dict[int, float]], dict[int, dict[int, float]]]:
    """Return positive and negative (user,item) weights with time decay."""
    positive: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    negative: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    for event in events:
        resident, dish = event.get("resident"), event.get("dish")
        if resident is None or dish is None:
            continue
        source = str(event.get("source") or "").strip()
        if source and source not in OWN_SOURCES:
            continue
        kind = event.get("kind")
        weight = float(event.get("weight", 1.0))
        days = _age_days(event, at)
        if kind in POSITIVE_KINDS and weight > 0:
            positive[resident][dish] += weight * (0.5 ** (days / 45))
        elif kind in NEGATIVE_KINDS or weight < 0:
            factor = min(1.0, abs(weight) / 3.0)
            negative[resident][dish] -= factor * (0.5 ** (days / 12))
    return positive, negative


def _item_columns(positive: dict[int, dict[int, float]]) -> dict[int, dict[int, float]]:
    columns: dict[int, dict[int, float]] = defaultdict(dict)
    for resident, items in positive.items():
        for dish, weight in items.items():
            columns[dish][resident] = weight
    return columns


def _item_similarity(columns: dict[int, dict[int, float]], dish: int) -> dict[int, float]:
    return {other: _cosine(columns[dish], columns[other])
            for other in columns if other != dish}


def _content_score(resident: dict[str, Any], dish: dict[str, Any],
                   history_tags: set[str], at: datetime) -> tuple[float, list[str]]:
    preferences = set(resident.get("preferences", [])) | history_tags
    matches = sorted(preferences & set(dish.get("tags", [])))
    score = min(1.0, len(matches) / 2.0)
    reasons = list(matches)
    nutrition = 0.0
    if int(resident.get("frailty") or 0) >= 2 or resident.get("weight_loss"):
        nutrition += min(0.5, dish.get("protein", 0) / 24)
        nutrition += min(0.2, dish.get("kcal", 0) / 500)
    if resident.get("bowel") == "便秘":
        nutrition += min(0.3, dish.get("fiber", 0) / 5)
    if "diabetes" in resident.get("diet_orders", []):
        nutrition += 0.15 if dish.get("gi", 0) and dish.get("gi", 100) < 60 else 0
    if "renal" in resident.get("diet_orders", []):
        nutrition += 0.1 if dish.get("potassium", 0) < 300 else 0
    return min(1.0, score + nutrition * 0.5), reasons


def _satisfaction(feedback: Iterable[dict[str, Any]], resident: int) -> dict[int, float]:
    result: dict[int, float] = defaultdict(float)
    counts: dict[int, int] = defaultdict(int)
    for item in feedback:
        if item.get("resident") != resident:
            continue
        dish = item.get("dish")
        if dish is None:
            continue
        rating = float(item.get("rating", 0))
        intake = float(item.get("intake", 50)) / 100
        result[dish] += rating * 0.7 + (intake - 0.5) * 0.6
        counts[dish] += 1
    return {dish: max(-1.0, min(1.0, value / max(1, counts[dish])))
            for dish, value in result.items()}


def _reason(mode: str, matches: list[str], own_weight: float, negative: float,
            rule: dict[str, Any] | None, usercf: float, itemcf: float,
            popularity: float, content: float, satisfaction: float) -> str:
    if mode == "proxy":
        if rule:
            return "护理代选：营养相近替代，" + str(rule.get("rationale", ""))[:42]
        if satisfaction > 0.2:
            return "护理代选：这道菜过去进食情况较好"
        if matches:
            return "护理代选：符合偏好" + "、".join(matches[:2])
        return "护理代选：参考偏好档案与院内供餐记录"
    if mode == "assisted":
        if rule:
            return "陪同选餐：可用营养相近替代，" + str(rule.get("rationale", ""))[:36]
        if matches:
            return "陪同选餐：符合老人表达的偏好 " + "、".join(matches[:2])
        return "陪同选餐：请护理确认老人意愿后再下单"
    if mode in {"cold", "disabled", "special"}:
        if mode == "disabled":
            return "协同过滤已停用：按档案偏好和院内人气排序"
        if mode == "special":
            return "特殊饮食：请使用治疗餐医嘱下单"
        if matches:
            return "新入住：按档案偏好与院内人气推荐（" + "、".join(matches[:2]) + "）"
        return "新入住：先按护理档案和院内人气推荐，积累5次选餐后启用协同过滤"
    if negative < -0.05:
        return "您最近觉得这道菜吃腻了或评价较低，已降低顺序"
    if rule:
        return "营养相近替代：" + str(rule.get("rationale", ""))[:44]
    if own_weight > 0:
        return "您以前选过或喜欢过这道菜"
    if matches:
        return "符合您的偏好：" + "、".join(matches[:2])
    if usercf > itemcf + 0.02:
        return "与您口味相近的长者常选"
    if itemcf > 0.02:
        return "常和您喜欢的菜一起被选择"
    if popularity > 0.45:
        return "院内人气菜品"
    if content > 0.3:
        return "口味接近您的日常选择"
    return "换个口味，试试这道菜"


def rank(
    resident: dict[str, Any],
    candidates: Iterable[dict[str, Any]],
    *,
    evaluations: dict[int, dict[str, Any]] | None = None,
    events: Iterable[dict[str, Any]] = (),
    feedback: Iterable[dict[str, Any]] = (),
    favorites: Iterable[int] = (),
    rules: Iterable[dict[str, Any]] = (),
    settings: dict[str, Any] | None = None,
    at: datetime | None = None,
) -> dict[str, Any]:
    """Rank safe candidates for one resident.

    ``candidates`` must already be menu items. Any candidate whose evaluation is
    not allowed/modified is dropped defensively and counted as a violation.
    """
    at = at or now()
    settings = settings or {}
    model = settings.get("model", settings)
    candidates = [dish for dish in candidates if dish.get("id") in CATALOG]
    evaluations = evaluations or {}
    allowed: list[dict[str, Any]] = []
    dropped: list[int] = []
    for dish in candidates:
        result = evaluations.get(dish["id"])
        if result is None or result.get("status") not in {"allowed", "modified"}:
            dropped.append(dish["id"])
        else:
            allowed.append(dish)
    if not allowed:
        return {
            "ranked": [],
            "model": {
                "mode": "empty", "name": "没有可排序菜品", "events": 0, "cold": True,
                "eligible": False, "ranker": model.get("ranker", "hybrid"),
                "min_events": model.get("min_events", 5), "scope": "安全候选集为空",
                "candidates": 0, "excluded": len(candidates), "safety_violations": len(dropped),
            },
        }

    positive, negative = _matrices(events, at)
    own = positive.get(resident["id"], {})
    own_negative = negative.get(resident["id"], {})
    event_count = sum(1 for event in _own_events(events, resident["id"])
                      if event.get("kind") in POSITIVE_KINDS and float(event.get("weight", 0)) > 0)
    distinct_positive = len(own)
    favorites = set(favorites)
    capabilities = resident.get("capability", "autonomous")
    enabled = bool(model.get("enabled", True))
    min_events = int(model.get("min_events", 5))
    ranker = str(model.get("ranker", "hybrid"))
    if not enabled:
        mode = "disabled"
    elif capabilities == "proxy":
        mode = "proxy"
    elif capabilities == "assisted":
        mode = "assisted"
    elif resident.get("tube_feeding") or resident.get("texture") == "nil":
        mode = "special"
    elif distinct_positive < min_events:
        mode = "cold"
    else:
        mode = "hybrid"
    collaborative = mode == "hybrid"
    if ranker not in {"hybrid", "itemcf", "usercf", "popular"}:
        ranker = "hybrid"

    columns = _item_columns(positive)
    others = {key: value for key, value in positive.items() if key != resident["id"]}
    peers = {key: _cosine(own, value) for key, value in others.items()}
    history_tags = {tag for dish_id, weight in own.items() if weight > 0
                    for tag in CATALOG.get(dish_id, {}).get("tags", [])}
    history_tags = history_tags or set()
    approved_rules = [rule for rule in rules
                      if rule.get("status") == "approved" and rule.get("from") and rule.get("to")]
    rule_targets = {rule["to"]: rule for rule in approved_rules
                    if rule["from"] in own or rule["from"] in favorites}
    satisfaction = _satisfaction(feedback, resident["id"])

    popularity_raw: dict[int, float] = defaultdict(float)
    for user, items in positive.items():
        for dish, weight in items.items():
            popularity_raw[dish] += 1 + min(3.0, weight)
    popularity = _normalize(popularity_raw)

    rows = []
    for dish in allowed:
        dish_id = dish["id"]
        content, matches = _content_score(resident, dish, history_tags, at)
        itemcf = 0.0
        usercf = 0.0
        if collaborative:
            for liked, weight in own.items():
                if liked == dish_id or weight <= 0:
                    continue
                itemcf += max(0.0, weight) * _cosine(columns.get(liked, {}), columns.get(dish_id, {}))
            usercf = sum(peers[user] * positive[user].get(dish_id, 0)
                         for user in others)
            itemcf = min(1.0, itemcf / max(1.0, sum(max(0.0, w) for w in own.values())))
            usercf = min(1.0, usercf / max(1.0, sum(peers.values())))
        history = max(0.0, min(1.0, own.get(dish_id, 0) / 8))
        negative_score = min(0.0, own_negative.get(dish_id, 0))
        fatigue = max(0.0, min(1.0, -negative_score))
        rule = rule_targets.get(dish_id)
        rule_score = 1.0 if rule else 0.0
        satisfaction_score = max(-1.0, min(1.0, satisfaction.get(dish_id, 0)))

        if mode == "hybrid":
            if ranker == "itemcf":
                terms = {"content": 20 * content, "itemcf": 55 * itemcf,
                         "usercf": 0, "popularity": 8 * popularity.get(dish_id, 0),
                         "history": 10 * history, "nutrition": 0,
                         "rules": 5 * rule_score, "fatigue": -25 * fatigue}
            elif ranker == "usercf":
                terms = {"content": 20 * content, "itemcf": 0,
                         "usercf": 55 * usercf, "popularity": 8 * popularity.get(dish_id, 0),
                         "history": 10 * history, "nutrition": 0,
                         "rules": 5 * rule_score, "fatigue": -25 * fatigue}
            elif ranker == "popular":
                terms = {"content": 20 * content, "itemcf": 0, "usercf": 0,
                         "popularity": 55 * popularity.get(dish_id, 0),
                         "history": 10 * history, "nutrition": 0,
                         "rules": 5 * rule_score, "fatigue": -25 * fatigue}
            else:
                terms = {"content": 26 * content, "itemcf": 26 * itemcf,
                         "usercf": 18 * usercf, "popularity": 10 * popularity.get(dish_id, 0),
                         "history": 10 * history, "nutrition": 0,
                         "rules": 6 * rule_score, "fatigue": -25 * fatigue}
        elif mode in {"proxy", "assisted"}:
            terms = {"content": 40 * content, "itemcf": 0, "usercf": 0,
                     "popularity": 10 * popularity.get(dish_id, 0),
                     "history": 0, "nutrition": 0,
                     "rules": 12 * rule_score,
                     "satisfaction": 18 * satisfaction_score,
                     "fatigue": -15 * fatigue}
        else:
            terms = {"content": 55 * content, "itemcf": 0, "usercf": 0,
                     "popularity": 25 * popularity.get(dish_id, 0),
                     "history": 12 * history, "nutrition": 0,
                     "rules": 8 * rule_score, "fatigue": -20 * fatigue}
        terms = {key: round(value, 2) for key, value in terms.items()}
        score = round(max(0.0, min(100.0, sum(terms.values()))))
        reason = _reason(mode, matches, own.get(dish_id, 0), negative_score, rule,
                         usercf, itemcf, popularity.get(dish_id, 0), content,
                         satisfaction.get(dish_id, 0))
        if evaluations.get(dish_id, {}).get("status") == "modified":
            reason += f"；按档案做{evaluations[dish_id].get('texture_label', '质地')}处理"
        rows.append({
            **dish, "score": score, "reason": reason,
            "contributions": terms,
            "factors": {
                "content": round(content, 4), "itemcf": round(itemcf, 4),
                "usercf": round(usercf, 4), "popularity": round(popularity.get(dish_id, 0), 4),
                "history": round(history, 4), "fatigue": round(fatigue, 4),
                "rules": round(rule_score, 4),
            },
            "evaluation": evaluations.get(dish_id),
        })
    rows.sort(key=lambda row: (-row["score"], row["id"]))
    names = {
        "hybrid": "ItemCF + UserCF 混合排序",
        "cold": "偏好与院内人气（冷启动）",
        "proxy": "护理代选参考（不启用协同过滤）",
        "assisted": "陪同选餐参考（不启用协同过滤）",
        "disabled": "协同过滤已停用（规则排序）",
        "special": "特殊饮食，不参与推荐",
    }
    return {
        "ranked": rows,
        "model": {
            "mode": mode, "name": names.get(mode, mode), "events": distinct_positive,
            "event_count": event_count, "cold": mode == "cold",
            "eligible": collaborative, "ranker": ranker, "min_events": min_events,
            "scope": "仅完全自主且已积累偏好证据的长者" if collaborative else "安全候选集内的规则排序",
            "candidates": len(allowed), "excluded": len(dropped),
            "safety_violations": len(dropped),
        },
    }
