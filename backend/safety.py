"""Clinical safety filter, menu audit, nutrition translation and search.

The hard-constraint layer is deliberately fail-closed: missing allergy,
texture or diet data excludes a dish instead of guessing. Collaborative
ranking is never allowed to see a dish that fails this module.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import datetime
from typing import Any, Iterable

from .domain import (
    ALLERGENS,
    CATALOG,
    CATEGORIES,
    CATEGORY_TARGETS,
    DIET_TYPES,
    MEALS,
    NUTRIENTS,
    RISK_LABELS,
    TABOOS,
    TEXTURES,
    TEXTURE_ORDER,
    dish_nutrient,
    target_nutrition,
)

QUOTA_DIETS = {"diabetes", "low_salt", "low_purine"}
DIET_SUGGESTIONS = {
    "diabetes": "定量主食，先吃菜和蛋白，再吃主食",
    "low_purine": "避免浓肉汤与内脏，选择蛋、奶、蔬菜与适量瘦肉",
    "low_salt": "少用酱油、咸菜与加工肉，用葱姜、番茄、香菇提鲜",
    "renal": "按医嘱控制钾、磷与蛋白质量，不自行使用低钠盐",
    "low_fat": "去皮去肥油，优先蒸、炖、煮",
    "enteral": "管饲由护理按医嘱执行，不参与经口选餐",
}


def _reason(dimension: str, detail: str, hard: bool) -> dict[str, Any]:
    return {"dimension": dimension, "detail": detail, "hard": hard}


def _ingredient_text(dish: dict[str, Any]) -> str:
    return " ".join(str(item) for item in dish.get("ingredients", []))


def _dish_allergens(dish: dict[str, Any]) -> list[str] | None:
    declared = dish.get("allergens")
    if not isinstance(declared, list):
        return None
    return declared


def _dish_textures(dish: dict[str, Any]) -> list[str]:
    raw = dish.get("textures")
    if not isinstance(raw, list) or not raw:
        return []
    return [level for level in raw if level in TEXTURES]


def _resident_ready(resident: dict[str, Any], dish: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    if not isinstance(resident.get("allergies"), list):
        problems.append("过敏原档案缺失")
    if resident.get("texture") not in {*TEXTURES, "nil"}:
        problems.append("质地等级缺失")
    if not isinstance(resident.get("diet_orders", []), list):
        problems.append("治疗饮食记录缺失")
    if not isinstance(resident.get("taboos", []), list):
        problems.append("民族宗教禁忌记录缺失")
    if _dish_allergens(dish) is None:
        problems.append("菜品过敏原数据缺失")
    if not _dish_textures(dish):
        problems.append("菜品质地数据缺失")
    return problems


def choose_texture(resident: dict[str, Any], dish: dict[str, Any]) -> tuple[str | None, str | None]:
    """Choose the least-modified texture that meets the resident's requirement.

    Chewing/swallowing restrictions can force a softer preparation even when the
    recorded requirement is regular (for example a regular diet with mild
    chewing difficulty should still get de-boned fish).
    """
    required = resident.get("texture") or "regular"
    if required == "nil":
        return None, "管饲，不经口进食"
    if required not in TEXTURES:
        return None, "未录入有效的质地等级"
    required_order = TEXTURES[required]["order"]
    achievable = [level for level in _dish_textures(dish)
                  if TEXTURES[level]["order"] >= required_order]
    if not achievable:
        labels = "、".join(TEXTURES[level]["label"] for level in _dish_textures(dish))
        return None, f"需要{TEXTURES[required]['label']}，该菜品仅支持{labels or '未知质地'}"
    hazards: set[str] = set()
    if int(resident.get("chewing") or 0) >= 1:
        hazards |= {"bones", "hard", "nuts"}
    if int(resident.get("chewing") or 0) >= 2:
        hazards |= {"fibrous"}
    if int(resident.get("swallowing") or 0) >= 1:
        hazards |= {"mixed", "sticky"}
    risk_map = dish.get("texture_risks") or {}
    safer = [level for level in achievable
             if not (set(risk_map.get(level, dish.get("risks") or [])) & hazards)]
    chosen = min(safer or achievable, key=lambda level: TEXTURES[level]["order"])
    return chosen, None


def diet_status(dish: dict[str, Any], diet: str) -> str:
    """Return ok / caution / avoid for one therapeutic diet."""
    overrides = dish.get("diet_overrides") or {}
    if diet in overrides:
        return overrides[diet]
    if diet == "enteral":
        return "avoid"
    if diet == "diabetes":
        if float(dish.get("sugar", 0)) >= 12 or float(dish.get("gi", 0)) >= 75:
            return "avoid"
        if float(dish.get("gi", 0)) >= 60 or float(dish.get("sugar", 0)) >= 7:
            return "caution"
        return "ok"
    if diet == "low_purine":
        purine = float(dish.get("purine", 0))
        return "avoid" if purine >= 150 else "caution" if purine >= 100 else "ok"
    if diet == "low_salt":
        sodium = float(dish.get("sodium", 0))
        return "avoid" if sodium >= 500 else "caution" if sodium >= 300 else "ok"
    if diet == "renal":
        potassium, phosphorus, sodium = (float(dish.get(x, 0)) for x in
                                         ("potassium", "phosphorus", "sodium"))
        if potassium >= 500 or phosphorus >= 250 or sodium >= 500:
            return "avoid"
        if potassium >= 400 or phosphorus >= 200 or sodium >= 400:
            return "caution"
        return "ok"
    if diet == "low_fat":
        fat = float(dish.get("fat", 0))
        return "avoid" if fat >= 18 else "caution" if fat >= 12 else "ok"
    return "ok"


def _taboo_reasons(resident: dict[str, Any], dish: dict[str, Any]) -> list[dict[str, Any]]:
    reasons: list[dict[str, Any]] = []
    flags = dish.get("flags") or {}
    ingredients = _ingredient_text(dish)
    for taboo in resident.get("taboos") or []:
        detail = None
        if taboo == "清真":
            if flags.get("pork"):
                detail = "含猪肉，不符合清真禁忌"
            elif flags.get("alcohol") or any(word in ingredients for word in ("料酒", "黄酒", "啤酒")):
                detail = "含料酒/酒精，不符合清真禁忌"
            elif flags.get("beef") or flags.get("poultry") or flags.get("fish"):
                reasons.append(_reason("taboo", "清真肉类需确认清真供应链，请配餐端复核", False))
        elif taboo == "素食":
            if not flags.get("vegetarian"):
                detail = "含肉禽鱼，不符合素食要求"
        elif taboo == "纯素":
            if not flags.get("vegan"):
                detail = "含蛋奶或动物性食材，不符合纯素要求"
        elif taboo == "不吃猪肉" and flags.get("pork"):
            detail = "含猪肉"
        elif taboo == "不吃牛肉" and flags.get("beef"):
            detail = "含牛肉"
        elif taboo == "不吃海鲜" and (flags.get("fish") or flags.get("shellfish")):
            detail = "含鱼类或海鲜"
        elif taboo == "不吃鱼" and flags.get("fish"):
            detail = "含鱼类"
        elif taboo == "不吃鸡蛋" and flags.get("egg"):
            detail = "含鸡蛋"
        elif taboo == "不吃牛奶" and flags.get("dairy"):
            detail = "含牛奶/乳制品"
        elif taboo == "不吃花生" and ("花生" in ingredients or "花生" in (dish.get("allergens") or [])):
            detail = "含花生"
        elif taboo == "不吃坚果" and flags.get("nuts"):
            detail = "含坚果"
        elif taboo == "不吃香菜" and "香菜" in ingredients:
            detail = "含香菜"
        elif taboo == "不吃葱蒜" and any(word in ingredients for word in ("葱", "蒜")):
            detail = "含葱蒜"
        if detail:
            reasons.append(_reason("taboo", detail, True))
    return reasons


def evaluate_dish(
    resident: dict[str, Any],
    dish: dict[str, Any],
    *,
    quota_available: dict[str, int] | None = None,
    special_active: bool = False,
) -> dict[str, Any]:
    """Evaluate one dish for one resident. Never returns a hard-unsafe dish as safe."""
    if not isinstance(dish, dict) or "id" not in dish:
        return {
            "dish": None, "status": "excluded", "safe": False, "texture": None,
            "texture_label": "", "texture_note": "", "requires_quota": False,
            "quota_diet": None, "reasons": [_reason("data", "菜品数据缺失，按安全默认排除", True)],
            "modification": None, "warnings": [],
        }
    reasons: list[dict[str, Any]] = []
    missing = _resident_ready(resident, dish)
    if missing:
        reasons.append(_reason("data", "；".join(sorted(set(missing))) + "，按安全默认排除", True))

    if resident.get("tube_feeding") or resident.get("texture") == "nil":
        reasons.append(_reason("tube", "管饲/不能经口，普通菜品不适用", True))
    if special_active:
        reasons.append(_reason("special", "本餐已有特殊餐医嘱，普通菜品不适用", True))

    pending = set(resident.get("pending_limits", {}).values())
    if pending:
        resident = {**resident,
                    "allergies": [*(resident.get("allergies") or []), *pending.intersection(ALLERGENS)],
                    "taboos": [*(resident.get("taboos") or []), *pending.difference(ALLERGENS)]}
    allergens = _dish_allergens(dish) or []
    for allergen in sorted(set(resident.get("allergies") or []) & set(allergens),
                           key=lambda x: ALLERGENS.index(x) if x in ALLERGENS else 99):
        reasons.append(_reason("allergy", f"含过敏原：{allergen}", True))

    reasons.extend(_taboo_reasons(resident, dish))

    chosen, texture_error = choose_texture(resident, dish)
    risks = list((dish.get("texture_risks") or {}).get(chosen or "", dish.get("risks") or []))
    if texture_error:
        reasons.append(_reason("texture", texture_error, True))
    else:
        level = TEXTURES.get(chosen or "", {})
        if chosen and chosen != dish.get("texture"):
            reasons.append(_reason(
                "texture",
                f"需做{level.get('label', chosen)}改良（IDDSI {level.get('iddsi', '-')}）："
                f"{(dish.get('texture_notes') or {}).get(chosen, '按标准制作')}",
                False,
            ))
        swallowing = int(resident.get("swallowing") or 0)
        chewing = int(resident.get("chewing") or 0)
        if swallowing >= 2 and set(risks) & {"mixed", "sticky"}:
            names = "、".join(RISK_LABELS[r] for r in sorted(set(risks) & {"mixed", "sticky"}))
            reasons.append(_reason("texture", f"吞咽受限，{names}有呛咳风险", True))
        elif swallowing == 1 and set(risks) & {"mixed", "sticky"}:
            reasons.append(_reason("texture", "混合/粘稠质地，建议护理观察下慢食", False))
        if chewing >= 2 and set(risks) & {"hard", "bones", "fibrous", "nuts"}:
            names = "、".join(RISK_LABELS[r] for r in sorted(set(risks) & {"hard", "bones", "fibrous", "nuts"}))
            reasons.append(_reason("texture", f"咀嚼受限，{names}无法安全处理", True))
        elif chewing == 1 and set(risks) & {"hard", "bones", "nuts"}:
            names = "、".join(RISK_LABELS[r] for r in sorted(set(risks) & {"hard", "bones", "nuts"}))
            reasons.append(_reason("texture", f"轻度咀嚼受限，{names}需去骨/切小", True))
        elif chewing == 1 and "fibrous" in risks:
            reasons.append(_reason("texture", "粗纤维较难嚼，建议切碎煮软", False))

    digestion = int(resident.get("digestion") or 0)
    fat = float(dish.get("fat", 0))
    if digestion >= 2 and (fat >= 18 or "spicy" in risks or "fried" in risks):
        reasons.append(_reason("digestion", "消化功能明显受限，菜品油脂偏高或刺激", True))
    elif digestion == 1 and fat >= 25:
        reasons.append(_reason("digestion", "油脂偏高，建议少量并观察消化情况", False))

    quota = quota_available or {}
    active_diets = [diet for diet in (resident.get("diet_orders") or []) if diet in DIET_TYPES]
    diet_hard = False
    quota_candidates: list[str] = []
    for diet in active_diets:
        status = diet_status(dish, diet)
        label = DIET_TYPES[diet]["label"]
        if status == "avoid":
            if diet in QUOTA_DIETS and int(quota.get(diet, 0)) > 0:
                quota_candidates.append(diet)
                reasons.append(_reason(
                    "diet",
                    f"{label}通常避免，可申请本周弹性配额（剩余 {quota[diet]} 次），需护理确认并记录",
                    False,
                ))
            else:
                diet_hard = True
                suffix = "本周弹性配额已用完" if diet in QUOTA_DIETS else "该饮食限制为硬约束"
                reasons.append(_reason("diet", f"{label}限制：{suffix}", True))
        elif status == "caution":
            reasons.append(_reason(
                "diet",
                f"{label}：建议调整份量或做法（{DIET_SUGGESTIONS.get(diet, '按营养师方案')}）",
                False,
            ))
    if diet_hard:
        reasons.append(_reason("diet", "治疗饮食硬约束未通过", True))

    hard = any(item["hard"] for item in reasons)
    requires_quota = bool(quota_candidates) and not hard
    if hard:
        status = "excluded"
    elif requires_quota:
        status = "quota"
    elif any(not item["hard"] for item in reasons):
        status = "modified"
    else:
        status = "allowed"
    modification = None
    if chosen and chosen != dish.get("texture") and status in {"allowed", "modified", "quota"}:
        modification = {
            "texture": chosen,
            "texture_label": TEXTURES.get(chosen, {}).get("label", chosen),
            "iddsi": TEXTURES.get(chosen, {}).get("iddsi"),
            "note": (dish.get("texture_notes") or {}).get(chosen, ""),
            "diet": quota_candidates[0] if quota_candidates else None,
        }
    return {
        "dish": dish.get("id"),
        "status": status,
        "safe": not hard,
        "texture": chosen,
        "texture_label": TEXTURES.get(chosen or "", {}).get("label", ""),
        "texture_iddsi": TEXTURES.get(chosen or "", {}).get("iddsi"),
        "texture_note": (dish.get("texture_notes") or {}).get(chosen or "", ""),
        "requires_quota": requires_quota,
        "quota_diet": quota_candidates[0] if quota_candidates else None,
        "reasons": reasons,
        "hard_reasons": [item for item in reasons if item["hard"]],
        "soft_reasons": [item for item in reasons if not item["hard"]],
        "modification": modification,
        "warnings": [item["detail"] for item in reasons if item["dimension"] == "taboo" and not item["hard"]],
        "risks": risks,
    }


def evaluate_menu(
    resident: dict[str, Any],
    dish_ids: Iterable[int],
    *,
    quota_available: dict[str, int] | None = None,
    special_active: bool = False,
) -> dict[int, dict[str, Any]]:
    return {
        dish_id: evaluate_dish(resident, CATALOG[dish_id], quota_available=quota_available,
                               special_active=special_active)
        for dish_id in dish_ids if dish_id in CATALOG
    }


def menu_annotations(
    residents: list[dict[str, Any]],
    dish_ids: list[int],
    *,
    special_residents: set[int] | None = None,
    quota_by_resident: dict[int, dict[str, int]] | None = None,
) -> dict[str, Any]:
    """Audit a menu for every resident and produce publish warnings."""
    special_residents = special_residents or set()
    quota_by_resident = quota_by_resident or {}
    dish_ids = [dish_id for dish_id in dish_ids if dish_id in CATALOG]
    evaluations: dict[int, dict[int, dict[str, Any]]] = {}
    dish_counts: dict[int, Counter] = {dish_id: Counter() for dish_id in dish_ids}
    reason_counts: dict[int, Counter] = {dish_id: Counter() for dish_id in dish_ids}
    resident_rows: list[dict[str, Any]] = []
    for resident in residents:
        is_tube = bool(resident.get("tube_feeding")) or resident.get("texture") == "nil"
        evals = evaluate_menu(
            resident, dish_ids,
            quota_available=quota_by_resident.get(resident["id"], {}),
            special_active=resident["id"] in special_residents,
        )
        evaluations[resident["id"]] = evals
        allowed, modified, quota, excluded = [], [], [], []
        for dish_id, result in evals.items():
            status = result["status"]
            dish_counts[dish_id][status] += 1
            for item in result["reasons"]:
                if item["hard"]:
                    reason_counts[dish_id][(item["dimension"], item["detail"])] += 1
            (allowed if status == "allowed" else modified if status == "modified"
             else quota if status == "quota" else excluded).append(dish_id)
        choices = allowed + modified
        resident_rows.append({
            "resident": resident["id"],
            "name": resident.get("nickname") or resident.get("name"),
            "room": resident.get("room", ""),
            "unit": resident.get("care_unit", ""),
            "capability": resident.get("capability", ""),
            "tube": is_tube,
            "special": resident["id"] in special_residents,
            "choices": len(choices),
            "allowed": len(allowed),
            "modified": len(modified),
            "quota": len(quota),
            "excluded": len(excluded),
            "choice_ids": choices,
            "quota_ids": quota,
            "excluded_ids": excluded,
            "top_reasons": [
                {"detail": detail, "count": count}
                for (dimension, detail), count in _top_counts(
                    Counter((r["dimension"], r["detail"]) for dish_id in excluded
                            for r in evals[dish_id]["hard_reasons"])
                )[:3]
            ],
        })

    dishes = []
    for dish_id in dish_ids:
        dish = CATALOG[dish_id]
        counts = dish_counts[dish_id]
        dishes.append({
            **dish,
            "suitability": {
                "allowed": counts["allowed"],
                "modified": counts["modified"],
                "quota": counts["quota"],
                "excluded": counts["excluded"],
                "eaters": counts["allowed"] + counts["modified"],
                "top_reasons": [
                    {"detail": detail, "count": count}
                    for (dimension, detail), count in _top_counts(reason_counts[dish_id])[:4]
                ],
            },
        })

    oral = [row for row in resident_rows if not row["tube"]]
    covered = [row for row in oral if row["choices"] > 0 and not row["special"]]
    uncovered = [row for row in oral if row["choices"] == 0 and not row["special"]]
    quota_only = [row for row in oral if row["choices"] == 0 and row["quota"] > 0]
    average = round(sum(row["choices"] for row in oral) / len(oral), 1) if oral else 0
    warnings = _menu_warnings(residents, resident_rows, dish_ids, special_residents)
    return {
        "items": dish_ids,
        "dishes": dishes,
        "residents": resident_rows,
        "coverage": {
            "oral": len(oral),
            "covered": len(covered),
            "uncovered": uncovered,
            "quota_only": quota_only,
            "average_choices": average,
            "tube": [row for row in resident_rows if row["tube"]],
        },
        "warnings": warnings,
        "evaluations": evaluations,
    }


def _top_counts(counter: Counter, limit: int = 4) -> list[tuple[Any, int]]:
    return [(key, count) for key, count in counter.most_common(limit)]


def _menu_warnings(residents: list[dict[str, Any]], rows: list[dict[str, Any]],
                   dish_ids: list[int], special_residents: set[int]) -> list[dict[str, Any]]:
    warnings: list[dict[str, Any]] = []
    uncovered = [row for row in rows if not row["tube"] and not row["special"] and row["choices"] == 0]
    for row in uncovered:
        reason = row["top_reasons"][0]["detail"] if row["top_reasons"] else "无适配菜品"
        warnings.append({
            "code": "uncovered", "level": "high",
            "text": f"{row['name']}（{row['room']}）在本餐没有可选菜品：{reason}",
            "residents": [row["resident"]],
        })
    for row in rows:
        if row["tube"] and row["resident"] not in special_residents:
            warnings.append({
                "code": "tube_no_special", "level": "high",
                "text": f"{row['name']}（{row['room']}）为管饲，尚未下特殊餐医嘱",
                "residents": [row["resident"]],
            })
    thin = [row for row in rows if not row["tube"] and not row["special"] and 0 < row["choices"] < 2]
    if thin:
        warnings.append({
            "code": "thin_choice", "level": "medium",
            "text": f"{len(thin)} 位长者的可选菜品不足 2 道，选择空间过窄",
            "residents": [row["resident"] for row in thin],
        })
    quota_only = [row for row in rows if not row["tube"] and row["choices"] == 0 and row["quota"] > 0]
    for row in quota_only:
        warnings.append({
            "code": "quota_only", "level": "medium",
            "text": f"{row['name']}仅能通过弹性配额选餐，请确认配额与护理记录",
            "residents": [row["resident"]],
        })
    categories = Counter(CATALOG[dish_id]["category"] for dish_id in dish_ids)
    for category in CATEGORIES:
        if categories[category] == 0:
            warnings.append({
                "code": f"missing_{category}", "level": "medium",
                "text": f"本餐缺少「{category}」，请补充",
                "residents": [],
            })
    if len(dish_ids) < 5:
        warnings.append({"code": "short_menu", "level": "medium",
                         "text": "本餐菜品少于 5 道，建议增加选择", "residents": []})
    protein = [dish_id for dish_id in dish_ids if CATALOG[dish_id]["protein"] >= 12]
    if not protein:
        warnings.append({"code": "low_protein", "level": "medium",
                         "text": "本餐缺少明确的优质蛋白主菜", "residents": []})
    total_choices = sum(row["choices"] for row in rows)
    total_modified = sum(row["modified"] for row in rows)
    if total_choices and total_modified / total_choices > 0.6:
        warnings.append({
            "code": "texture_load", "level": "medium",
            "text": f"{round(100 * total_modified / total_choices)}% 的可选菜品需要质地改良，请确认配餐工作量",
            "residents": [],
        })
    return warnings


def nutrition_totals(dishes: Iterable[dict[str, Any]]) -> dict[str, float]:
    fields = ("grams", "kcal", "protein", "fat", "carbs", "fiber", "sodium", "potassium",
              "phosphorus", "calcium", "iron", "zinc", "vit_a", "vit_c", "vit_d",
              "vit_b12", "folate", "sugar", "fluid")
    totals = {field: 0.0 for field in fields}
    count = 0
    for dish in dishes:
        count += 1
        for field in fields:
            totals[field] += float(dish.get(field, 0))
    totals = {key: round(value, 1) for key, value in totals.items()}
    totals["dishes"] = count
    return totals


def nutrition_review(resident: dict[str, Any], dishes: list[dict[str, Any]]) -> dict[str, Any]:
    totals = nutrition_totals(dishes)
    targets = target_nutrition(resident)
    checks = []
    for key in ("kcal", "protein", "fiber", "sodium", "calcium", "vit_d", "vit_b12", "folate"):
        target = targets.get(key)
        value = totals.get(key, 0)
        if not target:
            continue
        if key == "sodium":
            ratio = value / target
            status = "high" if ratio > 1 else "ok"
            text = f"钠 {value:.0f}mg / 上限 {target:.0f}mg"
        else:
            ratio = value / target
            status = "low" if ratio < 0.7 else "ok"
            text = f"{NUTRIENTS.get(key, {}).get('label', key)} {value:g} / 目标 {target:g}"
        checks.append({"key": key, "value": value, "target": target, "ratio": round(ratio, 2),
                       "status": status, "text": text})
    return {"totals": totals, "targets": targets, "checks": checks}


# ---------------------------------------------------------------------------
# Fuzzy nutrition need translation
# ---------------------------------------------------------------------------

NUTRITION_WORDS: list[tuple[str, tuple[str, ...]]] = [
    ("vit_d", ("维生素d", "维d", "晒太阳", "骨头", "骨质疏松")),
    ("vit_b12", ("b12", "维生素b12", "贫血", "手麻", "记忆力")),
    ("vit_c", ("维生素c", "维c", "抵抗力", "免疫力", "牙龈")),
    ("folate", ("叶酸",)),
    ("calcium", ("补钙", "钙", "骨质疏松", "抽筋")),
    ("iron", ("补铁", "铁", "贫血", "气血")),
    ("protein", ("蛋白", "肌肉", "没力气", "乏力", "虚弱", "消瘦")),
    ("fiber", ("纤维", "便秘", "通便", "肠道")),
    ("potassium", ("钾", "电解质")),
    ("vit_a", ("维生素a", "维a", "眼睛", "视力")),
    ("hydration", ("喝水", "口干", "脱水", "上火")),
]
NUTRITION_VIDEO = {
    "vit_d": "vitamin-in-meal", "vit_b12": "vitamin-in-meal", "vit_c": "vitamin-in-meal",
    "folate": "vitamin-in-meal", "calcium": "vitamin-in-meal", "iron": "protein-enough",
    "protein": "protein-enough", "fiber": "greens-for-teeth", "hydration": "drink-water",
    "potassium": "drink-water", "vit_a": "greens-for-teeth",
}


def detect_nutrients(text: str) -> list[str]:
    clean = re.sub(r"\s+", "", text.lower())
    found: list[str] = []
    for key, words in NUTRITION_WORDS:
        if any(word in clean for word in words):
            found.append(key)
    if "维生素" in clean and not found:
        found.extend(["vit_d", "vit_b12", "vit_c", "folate"])
    return list(dict.fromkeys(found))


def _recent_stats(recent_dishes: list[dict[str, Any]]) -> dict[str, float]:
    stats = Counter()
    for dish in recent_dishes:
        stats["dishes"] += 1
        stats["animal"] += int(bool((dish.get("flags") or {}).get("fish")
                                    or (dish.get("flags") or {}).get("poultry")
                                    or (dish.get("flags") or {}).get("pork")
                                    or (dish.get("flags") or {}).get("beef")
                                    or (dish.get("flags") or {}).get("egg")))
        stats["veg"] += int(bool((dish.get("flags") or {}).get("vegetarian")))
        stats["fish"] += int(bool((dish.get("flags") or {}).get("fish")))
        stats["dairy"] += int(bool((dish.get("flags") or {}).get("dairy")))
        for key in ("protein", "fiber", "calcium", "vit_d", "vit_b12", "folate", "iron", "vit_c"):
            stats[key] += float(dish.get(key, 0))
    return dict(stats)


def nutrition_gaps(resident: dict[str, Any], recent_dishes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rule-based likely deficiencies with transparent evidence."""
    stats = _recent_stats(recent_dishes)
    meds = " ".join(resident.get("meds") or [])
    gaps: list[dict[str, Any]] = []
    target = target_nutrition(resident)
    recent_days = max(1, len(recent_dishes) / 3)
    if (int(resident.get("frailty") or 0) >= 2 or resident.get("weight_loss")
            or stats.get("protein", 0) / recent_days < target["protein"] * 0.8):
        evidence = []
        if int(resident.get("frailty") or 0) >= 2:
            evidence.append("虚弱评估为中度及以上")
        if resident.get("weight_loss"):
            evidence.append("近三月有非自愿体重下降")
        if stats.get("dishes"):
            evidence.append(f"近 7 天记录蛋白约 {stats.get('protein', 0):.0f}g")
        gaps.append({"nutrient": "protein", "risk": "high" if len(evidence) >= 2 else "medium",
                     "evidence": evidence or ["高龄与食欲下降使蛋白摄入风险升高"]})
    if ("二甲双胍" in meds or "奥美拉唑" in meds or int(resident.get("age") or 0) >= 70) and \
            stats.get("animal", 0) < 3:
        evidence = []
        if "二甲双胍" in meds:
            evidence.append("长期服用二甲双胍可能影响维生素B12吸收")
        if "奥美拉唑" in meds:
            evidence.append("长期使用质子泵抑制剂可能影响B12吸收")
        if stats.get("animal", 0) < 3:
            evidence.append("近期动物性食物记录偏少")
        gaps.append({"nutrient": "vit_b12", "risk": "high", "evidence": evidence})
    if float(resident.get("outdoor_minutes") or 0) < 20 and stats.get("fish", 0) < 2:
        evidence = ["户外活动少于20分钟/天", "鱼类与蛋黄摄入偏少"]
        gaps.append({"nutrient": "vit_d", "risk": "high", "evidence": evidence})
    if int(resident.get("age") or 0) >= 70 and stats.get("dairy", 0) < 2:
        gaps.append({"nutrient": "calcium", "risk": "medium",
                     "evidence": ["高龄且奶类/豆制品记录偏少", "女性绝经后骨量流失风险更高"]
                     if resident.get("sex") == "女" else ["高龄且奶类/豆制品记录偏少"]})
    if resident.get("bowel") == "便秘" or stats.get("fiber", 0) / recent_days < 15:
        gaps.append({"nutrient": "fiber", "risk": "medium",
                     "evidence": ["便秘记录" if resident.get("bowel") == "便秘" else "膳食纤维摄入偏低",
                                  "咀嚼受限会减少蔬果摄入"]})
    if resident.get("anemia") or (resident.get("sex") == "女" and stats.get("iron", 0) / recent_days < 8):
        gaps.append({"nutrient": "iron", "risk": "medium",
                     "evidence": ["贫血/铁储备偏低记录" if resident.get("anemia") else "红肉与深色蔬菜记录偏少"]})
    if int(resident.get("chewing") or 0) >= 2 or stats.get("veg", 0) < 4:
        gaps.append({"nutrient": "vit_c", "risk": "medium",
                     "evidence": ["咀嚼受限，蔬果摄入可能不足" if int(resident.get("chewing") or 0) >= 2
                                  else "近期蔬果记录偏少"]})
    if "呋塞米" in meds or "氢氯噻嗪" in meds:
        gaps.append({"nutrient": "potassium", "risk": "medium",
                     "evidence": ["使用利尿剂，电解质需复查；肾病患者请遵医嘱"]})
    if resident.get("fever") or resident.get("fluid_low"):
        gaps.append({"nutrient": "hydration", "risk": "medium",
                     "evidence": ["发热/入量不足记录"]})
    priority = {"high": 0, "medium": 1}
    gaps.sort(key=lambda item: priority.get(item["risk"], 2))
    return gaps


def _safe_candidates(evals: dict[int, dict[str, Any]]) -> list[int]:
    return [dish_id for dish_id, result in evals.items()
            if result["status"] in {"allowed", "modified"}]


def translate_nutrition(
    resident: dict[str, Any],
    nutrients: list[str],
    evals: dict[int, dict[str, Any]],
    *,
    meal_label: str = "明天午餐",
    preferences: Iterable[str] = (),
    gaps: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Match abstract nutrient needs to concrete, texture-safe menu dishes."""
    preferences = set(preferences)
    priority = {gap["nutrient"] for gap in (gaps or [])}
    nutrients = sorted(nutrients, key=lambda nutrient: (0 if nutrient in priority else 1,
                                                        nutrients.index(nutrient)))
    matches: list[dict[str, Any]] = []
    used: set[int] = set()
    gap_notes: list[str] = []
    for nutrient in nutrients:
        if nutrient not in NUTRIENTS:
            continue
        info = NUTRIENTS[nutrient]
        ranked = []
        for dish_id in _safe_candidates(evals):
            dish = CATALOG[dish_id]
            amount = dish_nutrient(dish, nutrient)
            if amount <= 0:
                continue
            target = info["target"] if isinstance(info["target"], (int, float)) else 15
            density = amount / max(float(target) * 0.25, 1)
            pref = 0.2 if preferences & set(dish["tags"]) else 0
            texture = 0.1 if evals[dish_id]["status"] == "allowed" else 0
            ranked.append((density + pref + texture, dish, amount, evals[dish_id]))
        ranked.sort(key=lambda item: (-item[0], item[1]["id"]))
        if not ranked:
            suggestion = {
                "protein": "本周安排一次鱼类或蛋类软食，必要时增加口服营养补充",
                "vit_b12": "本周安排一次鱼类或蛋类软食，并请医生复查B12",
                "vit_d": "天气允许时增加户外活动，菜单中安排鱼类或蛋黄",
                "calcium": "增加豆腐、奶类或芝麻酱等含钙食物",
                "fiber": "增加煮软的绿叶菜、南瓜或燕麦类主食",
                "iron": "增加瘦肉、动物血或深色蔬菜，并搭配维生素C",
                "vit_c": "增加番茄、菜心等可做软烂处理的蔬果",
                "folate": "增加绿叶菜、豆类等叶酸来源",
                "potassium": "请医生复查电解质后再调整，不自行补钾",
                "hydration": "分次少量饮水，汤羹计入液体总量",
            }.get(nutrient, "请营养师会诊")
            gap_notes.append(f"菜单中缺少适合的{info['label']}来源，建议：{suggestion}")
            continue
        for _, dish, amount, result in ranked:
            if dish["id"] in used:
                continue
            used.add(dish["id"])
            texture_text = ""
            if result["status"] == "modified" and result.get("modification"):
                texture_text = f"可做{result['texture_label']}（{result['texture_note']}）"
            reason = (
                f"{dish['name']}每份含{info['label']} {amount:g}{info['unit']}"
                + (f"，{texture_text}" if texture_text else "")
            )
            matches.append({
                "dish": dish,
                "nutrient": nutrient,
                "nutrient_label": info["label"],
                "amount": amount,
                "unit": info["unit"],
                "evaluation": result,
                "reason": reason,
            })
            break
    top = matches[0] if matches else None
    if top:
        gap = next((item for item in (gaps or []) if item["nutrient"] == top["nutrient"]), None)
        evidence = gap["evidence"][0] if gap and gap.get("evidence") else ""
        texture_phrase = ""
        if top["evaluation"]["status"] == "modified" and top["evaluation"].get("modification"):
            texture_phrase = f"，已按您的咀嚼能力做{top['evaluation']['texture_label']}处理"
        one_liner = (
            f"{meal_label}给您安排{top['dish']['name']}，"
            f"每份含{top['nutrient_label']} {top['amount']:g}{top['unit']}"
            + (f"；{evidence}" if evidence else "；这道菜质地合适，也适合您的档案")
            + texture_phrase + "。"
        )
        if gaps:
            gap_labels = [NUTRIENTS[gap["nutrient"]]["label"] for gap in gaps if gap["nutrient"] in NUTRIENTS]
            message = f"根据档案，您可能需要关注{ '、'.join(gap_labels) }，下面按这个方向找菜。"
        else:
            message = f"您想补充的{ '、'.join(NUTRIENTS[m]['label'] for m in nutrients if m in NUTRIENTS) }，明天菜单里可以这样安排。"
    else:
        one_liner = "这次菜单没有完全合适的菜，已生成备注给配餐端。"
        message = "菜单暂时凑不出合适的组合，已建议配餐端本周调整。"
    return {
        "nutrients": [m for m in nutrients if m in NUTRIENTS],
        "matches": matches,
        "message": message,
        "one_liner": one_liner,
        "gap_notes": gap_notes,
        "video": NUTRITION_VIDEO.get(nutrients[0], "vitamin-in-meal") if nutrients else None,
    }


# ---------------------------------------------------------------------------
# Search: three response tiers
# ---------------------------------------------------------------------------

SYNONYMS = {
    "西红柿": "番茄", "蕃茄": "番茄", "青菜": "菜心", "蔬菜": "蔬食", "素的": "素食",
    "软一点": "软食", "软一些": "软食", "烂一点": "软食", "好嚼": "软食",
    "硬的": "普食", "米饭": "米饭", "白饭": "米饭", "粥": "粥", "汤": "汤",
    "水饺": "饺子", "蒸饺": "饺子", "云吞": "馄饨", "抄手": "馄饨",
}
POLITE = re.compile(
    r"^(我|今天|明天|中午|晚上|早上|早饭|午饭|晚饭|有没有|有什么|想要|想|给我|来|要|吃|喝|点|一碗|一份|一些|道)+"
)
SUFFIX = re.compile(r"(吗|吧|呢|的菜|的东西|一点|一点儿|可以吗|行吗|谢谢)+$")


def normalize_query(text: str) -> str:
    clean = re.sub(r"[\s。？?！!，,、；;：:]+", "", str(text or "")).lower()
    for old, new in SYNONYMS.items():
        clean = clean.replace(old, new)
    clean = POLITE.sub("", clean)
    clean = SUFFIX.sub("", clean)
    return clean


def _dish_match_score(query: str, dish: dict[str, Any]) -> int:
    name = dish["name"]
    if query == name:
        return 100
    if name in query or query in name:
        return 88
    tags = set(dish["tags"])
    if query in tags:
        return 72
    if dish["category"] == query:
        return 68
    if any(query and query in tag for tag in tags):
        return 64
    if query and any(query in ingredient for ingredient in dish["ingredients"]):
        return 58
    if query and any(word in dish["search_text"] for word in _query_words(query)):
        return 42
    return 0


def _query_words(query: str) -> list[str]:
    words = re.split(r"[和、与跟]", query)
    return [word for word in words if len(word) >= 1]


CATEGORY_HINTS = {
    "主食": ("饭", "面", "粥", "饺", "馄饨", "包", "馒头", "面包", "米线", "粉"),
    "汤羹": ("汤", "羹", "煲", "炖"),
    "配菜": ("菜", "蔬", "瓜", "豆腐", "菇", "木耳", "笋"),
    "主菜": ("肉", "鱼", "鸡", "牛", "羊", "虾", "排骨", "蛋", "鸭"),
}


def _guess_category(text: str) -> str:
    for category, words in CATEGORY_HINTS.items():
        if any(word in text for word in words):
            return category
    return "主菜"


def _alternative_rows(resident: dict[str, Any], dish: dict[str, Any], evals: dict[int, dict[str, Any]],
                      limit: int = 3) -> list[dict[str, Any]]:
    scored = []
    target_flags = dish.get("flags") or {}
    for dish_id, result in evals.items():
        if result["status"] not in {"allowed", "modified"}:
            continue
        candidate = CATALOG[dish_id]
        score = 0.0
        if candidate["category"] == dish["category"]:
            score += 40
        score += 6 * len(set(candidate["tags"]) & set(dish["tags"]))
        for key in ("protein", "fiber", "calcium", "vit_d", "vit_b12"):
            if dish.get(key, 0) and candidate.get(key, 0):
                score += min(8, 8 * candidate[key] / max(dish[key], 1))
        score += 4 * len(set(candidate.get("nutrition_tags", [])) & set(dish.get("nutrition_tags", [])))
        if result["status"] == "allowed":
            score += 5
        if target_flags.get("pork") and (candidate.get("flags") or {}).get("pork"):
            score += 2
        scored.append((score, candidate, result))
    scored.sort(key=lambda item: (-item[0], item[1]["id"]))
    return [{"dish": candidate, "evaluation": result, "score": round(score, 1)}
            for score, candidate, result in scored[:limit]]


def safe_alternatives(resident: dict[str, Any], dish: dict[str, Any],
                      evals: dict[int, dict[str, Any]], limit: int = 3) -> list[dict[str, Any]]:
    """Public wrapper used by the API to explain a safe replacement."""
    return _alternative_rows(resident, dish, evals, limit)


def assist_search(
    resident: dict[str, Any],
    text: str,
    *,
    meal: str,
    date_label: str,
    menu_ids: list[int],
    quota_available: dict[str, int] | None = None,
    recent_dishes: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Translate a natural-language wish into a safe, actionable three-tier result."""
    query = normalize_query(text)
    nutrients = detect_nutrients(text)
    texture_request = any(word in text for word in
                          ("软", "烂", "好嚼", "咬不动", "嚼不动", "牙口", "吞咽", "糊", "碎", "流食"))
    food_query = query
    for phrase in ("牙口不好", "咬不动", "嚼不动", "吞咽不好", "想吃", "软食", "流食",
                   "糊化", "细碎", "好嚼", "一点", "一些", "的"):
        food_query = food_query.replace(phrase, "")
    food_query = food_query.strip()
    match_query = food_query if (texture_request and food_query) else query
    menu_ids = [dish_id for dish_id in menu_ids if dish_id in CATALOG]
    evals = evaluate_menu(resident, menu_ids, quota_available=quota_available)
    meal_label = f"{date_label}{MEALS.get(meal, {}).get('label', '')}"

    if nutrients:
        gaps = nutrition_gaps(resident, recent_dishes or [])
        relevant_gaps = [gap for gap in gaps if gap["nutrient"] in nutrients]
        translated = translate_nutrition(resident, nutrients, evals, meal_label=meal_label,
                                         preferences=resident.get("preferences", []),
                                         gaps=relevant_gaps)
        gap_note = None
        if translated["gap_notes"]:
            gap_note = "；".join(translated["gap_notes"])
        return {
            "query": text, "normalized": query, "intent": "nutrition",
            "tier": (1 if translated["matches"] and all(
                match["evaluation"]["status"] == "allowed" for match in translated["matches"])
                else 2 if translated["matches"] else 3),
            "title": "把营养需求翻译成明天能吃的菜",
            "message": translated["message"],
            "one_liner": translated["one_liner"],
            "matches": translated["matches"],
            "alternatives": [],
            "nutrition": {"nutrients": nutrients, "gaps": relevant_gaps,
                          "gap_notes": translated["gap_notes"]},
            "request": None,
            "gap_note": gap_note,
            "video": translated["video"],
            "video_reason": "您搜索了模糊营养需求，按事件触发小课堂",
        }

    if not query:
        return {
            "query": text, "normalized": "", "intent": "empty", "tier": 1,
            "title": "请说出想吃的菜", "message": "可以说“想吃红烧肉”“想喝点汤”或“想补维生素”。",
            "one_liner": "", "matches": [], "alternatives": [], "nutrition": None,
            "request": None, "gap_note": None, "video": None, "video_reason": "",
        }

    ranked = sorted(
        ((_dish_match_score(match_query, dish), dish) for dish in CATALOG.values()),
        key=lambda item: (-item[0], item[1]["id"]),
    )
    ranked = [(score, dish) for score, dish in ranked if score > 0]
    direct = [(score, dish) for score, dish in ranked if dish["id"] in evals]
    missing = [(score, dish) for score, dish in ranked if dish["id"] not in evals]

    matches: list[dict[str, Any]] = []
    safe_alternatives: list[dict[str, Any]] = []
    tier = 1
    if direct:
        best_score = direct[0][0]
        top = [dish for score, dish in direct if score >= max(40, best_score - 20)][:4]
        for dish in top:
            result = evals[dish["id"]]
            matches.append({"dish": dish, "evaluation": result, "score": _dish_match_score(match_query, dish)})
            if result["status"] == "quota":
                tier = max(tier, 2)
            elif result["status"] == "modified":
                tier = max(tier, 2)
            elif result["status"] == "excluded":
                tier = max(tier, 2)
                safe_alternatives.extend(_alternative_rows(resident, dish, evals))
        if any(match["evaluation"]["status"] == "excluded" for match in matches):
            tier = 3 if not safe_alternatives else 2
        elif any(match["evaluation"]["status"] == "quota" for match in matches):
            tier = 2
        elif any(match["evaluation"]["status"] == "modified" for match in matches):
            tier = 2
        else:
            tier = 1
    else:
        tier = 3

    if not matches and missing:
        dish = missing[0][1]
        result = evaluate_dish(resident, dish, quota_available=quota_available)
        matches.append({"dish": dish, "evaluation": result, "score": missing[0][0], "off_menu": True})
        safe_alternatives = _alternative_rows(resident, dish, evals)
        tier = 3
    if not matches and texture_request:
        candidates = [dish_id for dish_id, result in evals.items()
                      if result["status"] in {"allowed", "modified"}]
        candidates.sort(key=lambda dish_id: (
            evals[dish_id]["status"] != "modified",
            CATALOG[dish_id]["texture"] not in {"soft", "minced", "pureed", "liquid"},
            dish_id,
        ))
        for dish_id in candidates[:4]:
            matches.append({"dish": CATALOG[dish_id], "evaluation": evals[dish_id], "score": 30,
                            "texture_filter": True})
        tier = 2 if matches else 3
    if not matches:
        # Unknown dish/category: keep the request and offer same-category safe substitutes.
        category = _guess_category(food_query or query or text)
        safe_alternatives = [
            {"dish": CATALOG[dish_id], "evaluation": result, "score": 20}
            for dish_id, result in evals.items()
            if result["status"] in {"allowed", "modified"}
            and CATALOG[dish_id]["category"] == category
        ][:3]
        tier = 3

    if safe_alternatives:
        seen: set[int] = set()
        unique = []
        for item in safe_alternatives:
            if item["dish"]["id"] not in seen and all(
                    item["dish"]["id"] != match["dish"]["id"] for match in matches):
                seen.add(item["dish"]["id"])
                unique.append(item)
        safe_alternatives = unique[:3]

    request = None
    quota_info = None
    quota_matches = [match for match in matches if match["evaluation"]["status"] == "quota"]
    if quota_matches:
        evaluation = quota_matches[0]["evaluation"]
        diet = evaluation.get("quota_diet")
        quota_info = {
            "diet": diet,
            "label": DIET_TYPES.get(diet, {}).get("label", diet or ""),
            "available": int((quota_available or {}).get(diet or "", 0)),
            "note": "选择后需护理确认并记录，使用本周一次弹性配额",
        }
    if tier == 3 and not quota_info:
        desired = (food_query or query or str(text)).strip()
        category = matches[0]["dish"]["category"] if matches else _guess_category(desired)
        request = {
            "resident": resident["id"], "text": str(text).strip(), "desired": desired,
            "category": category, "meal": meal,
            "reason": (matches[0]["evaluation"]["hard_reasons"][0]["detail"]
                       if matches and matches[0]["evaluation"]["hard_reasons"]
                       else "明日菜单没有这道菜"),
            "alternatives": [item["dish"]["id"] for item in safe_alternatives],
        }
    messages = {
        1: "菜单里有这道菜，也适合您，可以直接加入餐单。",
        2: "菜单里有这道菜，不过需要做质地改良或由护理确认。",
        3: "菜单里暂时没有完全合适的选项，可以请配餐端安排或回复替代方案。",
    }
    if quota_info:
        messages[2] = (f"这道菜触及{quota_info['label']}限制，但您本周还有 "
                       f"{quota_info['available']} 次弹性配额，需护理确认后可选。")
    if matches and matches[0]["evaluation"]["status"] == "excluded":
        detail = matches[0]["evaluation"]["hard_reasons"][0]["detail"] if matches[0]["evaluation"]["hard_reasons"] else ""
        messages[2] = f"这道菜不适合您：{detail}。下面是为您优先找到的安全替代。"
    if texture_request and tier == 2:
        messages[2] = "已按您的咀嚼/吞咽能力筛出可改良的菜品，确认后配餐端会收到质地标记。"
    video, video_reason = None, ""
    if texture_request:
        video = "soft-not-mush"
        video_reason = "您提到咀嚼/吞咽困难"
    elif resident.get("taboos") and tier >= 2:
        video = "soft-not-mush"
    return {
        "query": text, "normalized": query, "intent": "texture" if texture_request else "dish",
        "tier": tier, "title": "为您找到这些选择",
        "message": messages[tier],
        "one_liner": messages[tier],
        "matches": matches,
        "alternatives": safe_alternatives,
        "nutrition": None,
        "request": request,
        "quota": quota_info,
        "gap_note": None,
        "video": video,
        "video_reason": video_reason,
    }


# ---------------------------------------------------------------------------
# Menu planning helpers
# ---------------------------------------------------------------------------

def suggest_menu(
    residents: list[dict[str, Any]],
    *,
    meal: str,
    existing: Iterable[int] = (),
    recent: Iterable[int] = (),
    limit: int = 12,
) -> dict[str, Any]:
    """Greedy menu builder that preserves safety coverage before popularity."""
    pool = [dish for dish in CATALOG.values() if meal in dish["meals"]]
    if not pool:
        return {"items": [], "annotations": menu_annotations(residents, [])}
    pool_ids = [dish["id"] for dish in pool]
    evals: dict[int, dict[int, dict[str, Any]]] = {
        resident["id"]: evaluate_menu(resident, pool_ids) for resident in residents
    }
    selected: set[int] = {dish_id for dish_id in existing if dish_id in CATALOG}
    recent = set(recent)
    preferences = Counter()
    for resident in residents:
        preferences.update(resident.get("preferences", []))

    def coverage(dish_id: int) -> int:
        return sum(1 for resident in residents
                   if evals[resident["id"]][dish_id]["status"] in {"allowed", "modified"})

    def score(dish_id: int) -> float:
        dish = CATALOG[dish_id]
        value = coverage(dish_id) * 10
        value += 2.5 * sum(preferences[tag] for tag in dish["tags"])
        value += 8 if dish["protein"] >= 15 else 4 if dish["protein"] >= 10 else 0
        value += 3 if dish["fiber"] >= 2.5 else 0
        value += 3 if dish["vit_d"] >= 2 or dish["vit_b12"] >= 0.8 else 0
        value -= 12 if dish_id in recent else 0
        value -= 0.4 * dish["cost"]
        if dish["category"] == "主食":
            value += 2
        return value

    def add(dish_id: int) -> bool:
        if dish_id in selected or len(selected) >= limit:
            return False
        selected.add(dish_id)
        return True

    for category, target in CATEGORY_TARGETS.items():
        current = sum(1 for dish_id in selected if CATALOG[dish_id]["category"] == category)
        candidates = [dish_id for dish_id in pool_ids
                      if CATALOG[dish_id]["category"] == category and dish_id not in selected]
        candidates.sort(key=lambda dish_id: (-score(dish_id), dish_id))
        for dish_id in candidates[:max(0, target - current)]:
            add(dish_id)

    def covered_residents() -> set[int]:
        covered = set()
        for resident in residents:
            if resident.get("tube_feeding") or resident.get("texture") == "nil":
                continue
            if any(evals[resident["id"]][dish_id]["status"] in {"allowed", "modified"}
                   for dish_id in selected):
                covered.add(resident["id"])
        return covered

    covered = covered_residents()
    oral = [resident for resident in residents
            if not resident.get("tube_feeding") and resident.get("texture") != "nil"]
    for resident in oral:
        if resident["id"] in covered or len(selected) >= limit:
            continue
        candidates = [dish_id for dish_id in pool_ids if dish_id not in selected
                      and evals[resident["id"]][dish_id]["status"] in {"allowed", "modified"}]
        candidates.sort(key=lambda dish_id: (-coverage(dish_id), -score(dish_id), dish_id))
        if candidates:
            add(candidates[0])
            covered = covered_residents()

    items = sorted(selected, key=lambda dish_id: (
        CATEGORIES.index(CATALOG[dish_id]["category"]), -score(dish_id), dish_id))
    return {
        "items": items,
        "annotations": menu_annotations(residents, items),
        "notes": [
            "已优先保证每位经口长者至少有一道安全菜品。",
            "质地改良菜品会在配餐汇总中单独列出工作量。",
        ],
    }


def label_code(date_text: str, meal: str, resident_id: int, diet: str | None, texture: str) -> str:
    day = re.sub(r"\D", "", date_text)[2:8]
    meal_code = {"breakfast": "B", "lunch": "L", "dinner": "D"}.get(meal, "X")
    diet_code = DIET_TYPES.get(diet or "", {}).get("code", "N")
    texture_code = TEXTURES.get(texture, {}).get("code", "R")
    return f"SP{day}{meal_code}{resident_id:03d}{diet_code}{texture_code}"
