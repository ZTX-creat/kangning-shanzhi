"""Realistic single-institution seed data for the demonstration.

All names, clinical values and orders are fictional. The dataset is shaped to
exercise the safety filter, capability tiers, kitchen coordination and the
event-driven classroom, not to represent a real facility's census.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from . import health_content, safety, storage
from .content import VIDEOS
from .domain import CATALOG, DIET_TYPES, TEXTURES, care_unit, now, today

NOW = now()
D0 = today()
D1 = D0 + timedelta(days=1)
D2 = D0 + timedelta(days=2)
DM1 = D0 - timedelta(days=1)
DM2 = D0 - timedelta(days=2)

BREAKFAST_MENU = [23, 20, 19, 18, 6, 12, 17, 28]
LUNCH_MENU = [1, 2, 3, 4, 7, 10, 12, 13, 14, 15, 21, 24, 25, 26, 29]
DINNER_MENU = [1, 2, 5, 6, 8, 9, 11, 13, 14, 16, 18, 22, 24, 27]
MENU_ROTATION: dict[int, tuple[list[int], list[int]]] = {
    -1: ([1, 2, 3, 4, 7, 10, 11, 13, 14, 15, 21, 25, 27, 29],
         [2, 5, 6, 8, 9, 11, 13, 14, 16, 18, 22, 24, 27]),
    0: ([1, 2, 4, 5, 7, 10, 12, 13, 14, 16, 21, 24, 25, 26, 29],
        [1, 2, 5, 6, 8, 9, 11, 13, 14, 16, 18, 22, 24, 27]),
    1: (LUNCH_MENU, DINNER_MENU),
    2: ([2, 3, 4, 5, 6, 7, 10, 12, 13, 14, 15, 21, 25, 27, 29],
        [1, 2, 5, 6, 8, 9, 13, 14, 16, 18, 22, 24, 27, 28]),
}
HISTORY: dict[int, list[int]] = {
    1: [1, 6, 7, 13, 14, 21, 29, 2],
    4: [4, 7, 10, 14, 25, 29, 2],
    5: [7, 10, 14, 17, 21, 23, 28],
    6: [6, 8, 10, 13, 15, 18],
    8: [2, 7, 10, 14, 15, 23, 28],
    11: [1, 2, 7, 10, 13, 14, 29],
}


def _resident(
    rid: int, name: str, nickname: str, age: int, sex: str, room: str,
    capability: str, texture: str, allergies: list[str], diet_orders: list[str],
    taboos: list[str], chewing: int, swallowing: int, digestion: int,
    frailty: int, severity: int, tube: bool, weight: float, height: float,
    meds: list[str], outdoor: int, bowel: str, appetite: str,
    preferences: list[str], family: tuple[str, str], note: str,
    cognition: str = "正常", mobility: str = "可自主行走",
    weight_loss: bool = False, anemia: bool = False, fever: bool = False,
    fluid_low: bool = False, admission: str = "2024-03-12",
) -> dict[str, Any]:
    return {
        "id": rid, "name": name, "nickname": nickname, "age": age, "sex": sex,
        "room": room, "care_unit": care_unit(room), "capability": capability,
        "texture": texture, "allergies": allergies, "diet_orders": diet_orders,
        "taboos": taboos, "chewing": chewing, "swallowing": swallowing,
        "digestion": digestion, "frailty": frailty, "severity": severity,
        "tube_feeding": tube, "weight": weight, "height": height,
        "bmi": round(weight / ((height / 100) ** 2), 1),
        "meds": meds, "outdoor_minutes": outdoor, "bowel": bowel,
        "appetite": appetite, "weight_loss": weight_loss, "anemia": anemia,
        "fever": fever, "fluid_low": fluid_low, "preferences": preferences,
        "dislikes": [], "family": {"name": family[0], "relation": family[1]},
        "notes": note, "cognition": cognition, "mobility": mobility,
        "admission_date": admission, "status": "在住",
        "assessed_at": (NOW - timedelta(days=3)).isoformat(), "assessed_by": "护理主管 刘敏",
    }


RESIDENTS: list[dict[str, Any]] = [
    _resident(1, "王秀兰", "王奶奶", 72, "女", "201-1", "autonomous", "regular", [],
              ["low_salt"], [], 0, 0, 1, 1, 1, False, 58, 158,
              ["苯磺酸氨氯地平"], 25, "正常", "一般", ["清淡", "清蒸", "鲜香", "蔬食"],
              ("王女士", "女儿"), "血压偏高；口味偏咸，配餐需注意少盐。认知正常，自主选餐。"),
    _resident(2, "李建国", "李爷爷", 76, "男", "201-2", "assisted", "soft", ["虾蟹"],
              ["diabetes"], [], 1, 2, 0, 1, 2, False, 66, 170,
              ["二甲双胍", "胰岛素"], 15, "便秘", "一般", ["鲜香", "清蒸", "禽肉"],
              ("李先生", "儿子"), "轻度吞咽困难，需软食；糖尿病，主食需定量。"),
    _resident(3, "赵淑芬", "赵奶奶", 81, "女", "202-1", "proxy", "soft", [],
              ["low_salt"], [], 2, 2, 1, 2, 2, False, 49, 152,
              ["奥美拉唑"], 5, "便秘", "差", ["软糯", "炖煮", "清淡"],
              ("赵女士", "女儿"), "轻度认知障碍，由护理代选；咀嚼吞咽均受限，需软食。",
              cognition="轻度认知障碍", mobility="助行器辅助"),
    _resident(4, "张桂芝", "张奶奶", 69, "女", "202-2", "autonomous", "regular",
              ["花生"], ["low_purine"], [], 0, 0, 0, 0, 1, False, 61, 160,
              ["非布司他"], 40, "正常", "好", ["鲜香", "家常", "禽肉"],
              ("张女士", "女儿"), "高尿酸，低嘌呤饮食；花生过敏。认知正常。"),
    _resident(5, "孙明远", "孙爷爷", 78, "男", "203-1", "autonomous", "soft", ["鱼类"],
              ["renal"], ["素食"], 1, 1, 0, 1, 2, False, 57, 168,
              ["碳酸钙", "复方α-酮酸"], 20, "正常", "一般", ["菌菇", "炖煮", "蔬食"],
              ("孙先生", "儿子"), "CKD 3期，素食，鱼类过敏；需低钾低磷并保证优质植物蛋白。"),
    _resident(6, "陈丽华", "陈奶奶", 75, "女", "203-2", "autonomous", "soft", [],
              [], [], 2, 1, 0, 1, 1, False, 52, 156,
              [], 30, "正常", "差", ["酸甜", "家常", "蔬食"],
              ("陈女士", "女儿"), "近三月体重下降 2kg，咀嚼受限但可自主表达，需高能量软食。",
              weight_loss=True),
    _resident(7, "刘志强", "刘爷爷", 80, "男", "205-1", "proxy", "nil", [],
              ["enteral"], [], 3, 4, 2, 3, 3, True, 55, 172,
              ["肠内营养混悬液"], 0, "正常", "鼻饲", [],
              ("刘先生", "儿子"), "脑卒中后管饲，不能经口进食；由护理按医嘱执行肠内营养。",
              cognition="无法表达", mobility="卧床"),
    _resident(8, "周玉兰", "周奶奶", 73, "女", "205-2", "autonomous", "regular", [],
              ["diabetes"], [], 0, 0, 0, 1, 1, False, 63, 158,
              ["二甲双胍", "达格列净"], 30, "正常", "好", ["清淡", "蔬食", "清蒸"],
              ("周女士", "女儿"), "2型糖尿病，饮食控制稳定；可自主选餐。"),
    _resident(9, "吴德海", "吴爷爷", 84, "男", "206-1", "proxy", "pureed", ["牛奶"],
              ["low_purine"], [], 3, 3, 1, 3, 2, False, 50, 165,
              ["别嘌醇"], 0, "便秘", "差", ["软糯", "鲜香"],
              ("吴女士", "女儿"), "帕金森，吞咽重度受限，糊化餐；低嘌呤；牛奶过敏。",
              cognition="反应迟缓", mobility="轮椅"),
    _resident(10, "马秀英", "马奶奶", 79, "女", "206-2", "assisted", "soft", [],
              ["diabetes"], ["清真"], 2, 2, 0, 2, 2, False, 54, 155,
              ["二甲双胍"], 10, "正常", "一般", ["清蒸", "禽肉", "牛肉"],
              ("马先生", "儿子"), "回族，清真饮食，不含猪肉/酒精；糖尿病；需软食陪同选餐。",
              cognition="轻度减退", mobility="助行器辅助"),
    _resident(11, "郑国栋", "郑爷爷", 77, "男", "207-1", "autonomous", "soft", ["牛奶"],
              [], [], 1, 1, 1, 2, 2, False, 62, 174,
              ["噻托溴铵"], 10, "正常", "一般", ["鲜香", "鱼鲜", "清蒸"],
              ("郑先生", "儿子"), "COPD，体重下降，肌少症风险；需高蛋白软食，牛奶过敏。",
              weight_loss=True),
    _resident(12, "黄金娣", "黄阿婆", 88, "女", "207-2", "proxy", "soft", [],
              ["low_salt"], [], 2, 2, 1, 3, 2, False, 45, 150,
              ["多奈哌齐", "呋塞米"], 0, "便秘", "差", ["软糯", "清甜"],
              ("黄女士", "女儿"), "阿尔茨海默病，由护理代选；低盐软食，家属已提交偏好。",
              cognition="中度认知障碍", mobility="轮椅"),
    _resident(13, "林秋月", "林奶奶", 70, "女", "208-1", "autonomous", "regular", [],
              [], [], 0, 0, 0, 0, 0, False, 59, 159,
              [], 40, "正常", "好", ["清淡", "鲜香"],
              ("林女士", "女儿"), "今日新入住，无历史选餐记录；先按档案和院内人气推荐。",
              admission=D0.isoformat()),
]


def _evals_for(resident: dict[str, Any], menu: list[int]) -> dict[int, dict[str, Any]]:
    return safety.evaluate_menu(resident, menu, quota_available={})


def _pick_items(resident: dict[str, Any], menu: list[int], count: int = 4) -> list[dict[str, Any]]:
    evals = _evals_for(resident, menu)
    chosen: list[int] = []
    for category in ("主菜", "配菜", "主食", "汤羹"):
        options = [dish_id for dish_id, result in evals.items()
                   if result["status"] in {"allowed", "modified"}
                   and CATALOG[dish_id]["category"] == category and dish_id not in chosen]
        options.sort(key=lambda dish_id: (
            -len(set(CATALOG[dish_id]["tags"]) & set(resident.get("preferences", []))),
            dish_id))
        if options:
            chosen.append(options[0])
        if len(chosen) >= count:
            break
    if len(chosen) < count:
        options = [dish_id for dish_id, result in evals.items()
                   if result["status"] in {"allowed", "modified"} and dish_id not in chosen]
        options.sort(key=lambda dish_id: dish_id)
        chosen.extend(options[:count - len(chosen)])
    return [
        {
            "dish": dish_id,
            "texture": evals[dish_id]["texture"],
            "note": (evals[dish_id]["texture_note"]
                     if evals[dish_id]["status"] == "modified" else ""),
        }
        for dish_id in chosen[:count]
    ]


def _order(resident: dict[str, Any], day: str, meal: str, menu: list[int], *,
           status: str, source: str, count: int = 4, note: str = "",
           intent: dict[str, Any] | None = None, created_days: int = 1) -> dict[str, Any]:
    items = _pick_items(resident, menu, count)
    origin = {
        "elder": {"expressed_by": "本人", "assisted_by": "", "proxy_reason": ""},
        "care_escort": {"expressed_by": "本人（口头表达）", "assisted_by": "护理员 小刘", "proxy_reason": ""},
        "care_proxy": {"expressed_by": "护理观察/家属", "assisted_by": "护理员 小陈",
                       "proxy_reason": "认知或表达受限，由护理代选"},
        "care_confirm": {"expressed_by": "本人", "assisted_by": "护理员 小刘", "proxy_reason": ""},
        "family": {"expressed_by": "家属转述", "assisted_by": "", "proxy_reason": ""},
    }.get(source, {"expressed_by": "本人", "assisted_by": "", "proxy_reason": ""})
    order = {
        "resident": resident["id"], "date": day, "meal": meal, "items": items,
        "note": note, "source": source, "status": status,
        "intent": intent or origin,
        "created_at": (NOW - timedelta(days=created_days)).isoformat(),
        "updated_at": (NOW - timedelta(days=created_days)).isoformat(),
        "created_by": source,
    }
    return storage.save_order(storage_db, order)


def _special(resident: dict[str, Any], day: str, meal: str, diet: str, texture: str,
             *, items: list[dict[str, Any]] | None = None, status: str = "confirmed",
             note: str = "", checked: bool = False) -> dict[str, Any]:
    label = safety.label_code(day, meal, resident["id"], diet, texture)
    special = {
        "resident": resident["id"], "date": day, "meal": meal, "diet": diet,
        "texture": texture, "items": items or [], "note": note, "status": status,
        "label": label, "checked": checked,
        "checked_at": (NOW - timedelta(hours=2)).isoformat() if checked else "",
        "created_at": (NOW - timedelta(days=1)).isoformat(),
        "created_by": "护理主管 刘敏", "kitchen_note": "",
    }
    return storage.save_special(storage_db, special)


def seed(db) -> None:
    global storage_db
    storage_db = db
    storage.ensure_settings(db)

    for resident in RESIDENTS:
        storage.save_resident(db, resident)

    menus: dict[tuple[str, str], list[int]] = {}
    for offset, (lunch, dinner) in MENU_ROTATION.items():
        day = (D0 + timedelta(days=offset)).isoformat()
        for meal, items in (("breakfast", BREAKFAST_MENU), ("lunch", lunch), ("dinner", dinner)):
            menu = {
                "date": day, "meal": meal, "items": items, "status": "published",
                "published_at": (NOW - timedelta(days=1, hours=3)).isoformat(),
                "published_by": "营养师 陈静", "version": 1, "override_reason": "",
            }
            storage.save_menu(db, menu)
            menus[(day, meal)] = items

    by_id = {resident["id"]: resident for resident in RESIDENTS}

    # Orders for the last two days: delivered meals, including two without feedback
    # so the elder UI can demonstrate the feedback loop.
    delivered_plan = [
        (1, DM1, "lunch"), (2, DM1, "lunch"), (3, DM1, "lunch"), (4, DM1, "lunch"),
        (5, DM1, "lunch"), (6, DM1, "lunch"), (1, DM1, "dinner"), (2, DM1, "dinner"),
        (4, DM1, "dinner"), (8, DM1, "dinner"), (10, DM1, "dinner"), (11, DM1, "dinner"),
        (1, D0, "breakfast"), (2, D0, "breakfast"), (3, D0, "breakfast"),
        (4, D0, "breakfast"), (5, D0, "breakfast"), (6, D0, "breakfast"),
        (8, D0, "breakfast"), (10, D0, "breakfast"), (11, D0, "breakfast"),
        (12, D0, "breakfast"), (1, D0, "lunch"), (2, D0, "lunch"), (3, D0, "lunch"),
        (4, D0, "lunch"), (5, D0, "lunch"), (6, D0, "lunch"), (8, D0, "lunch"),
        (10, D0, "lunch"), (11, D0, "lunch"), (12, D0, "lunch"),
    ]
    delivered_orders: list[dict[str, Any]] = []
    for rid, day, meal in delivered_plan:
        resident = by_id[rid]
        if resident.get("tube_feeding"):
            continue
        source = ("elder" if resident["capability"] == "autonomous"
                  else "care_escort" if resident["capability"] == "assisted" else "care_proxy")
        menu = menus[(day.isoformat(), meal)]
        order = _order(resident, day.isoformat(), meal, menu, status="delivered",
                       source=source, count=3, created_days=2)
        delivered_orders.append(order)

    # A week of history keeps the operational charts and leftover rate meaningful.
    historical_reasons = ["味道不错", "软硬合适", "有点咸", "吃腻了", "温度合适", "分量合适"]
    for offset in range(7, 1, -1):
        day = D0 - timedelta(days=offset)
        for rid in (1, 2, 4, 5, 8, 10, 11):
            resident = by_id[rid]
            source = ("elder" if resident["capability"] == "autonomous"
                      else "care_escort" if resident["capability"] == "assisted" else "care_proxy")
            order = _order(resident, day.isoformat(), "lunch", LUNCH_MENU, status="delivered",
                           source=source, count=3, created_days=offset + 1)
            delivered_orders.append(order)
            item = order["items"][0]
            rating = 1 if (offset + rid) % 3 else 0
            intake = 100 - ((offset * 3 + rid) % 3) * 25
            storage.save_feedback(db, {
                "order_id": order["id"], "resident": rid, "dish": item["dish"],
                "source": "care" if resident["capability"] != "autonomous" else "elder",
                "rating": rating, "intake": intake, "leftover": 100 - intake,
                "reason": historical_reasons[(offset + rid) % len(historical_reasons)],
                "note": "", "created_at": (NOW - timedelta(days=offset)).isoformat(),
            })

    # Today's dinner is after cutoff: confirmed, with one adjustment pending.
    today_orders: dict[tuple[int, str], dict[str, Any]] = {}
    for rid in (2, 3, 4, 5, 8, 10, 11, 12):
        resident = by_id[rid]
        source = ("elder" if resident["capability"] == "autonomous"
                  else "care_escort" if resident["capability"] == "assisted" else "care_proxy")
        today_orders[(rid, "dinner")] = _order(
            resident, D0.isoformat(), "dinner", menus[(D0.isoformat(), "dinner")],
            status="confirmed", source=source, count=3, created_days=1,
            note="晚餐请软烂少盐" if rid in (3, 12) else "")

    # Tomorrow's meals: one assisted order is pending care confirmation.
    tomorrow_orders: dict[tuple[int, str], dict[str, Any]] = {}
    for meal in ("breakfast", "lunch", "dinner"):
        menu = menus[(D1.isoformat(), meal)]
        for rid in (2, 3, 4, 5, 6, 8, 9, 10, 11, 12):
            resident = by_id[rid]
            if rid in (3, 9) and meal == "lunch":
                continue
            if resident.get("tube_feeding"):
                continue
            if rid == 2 and meal == "lunch":
                order = _order(resident, D1.isoformat(), meal, menu, status="pending",
                               source="elder", count=3, created_days=0,
                               intent={"expressed_by": "本人（口头表达）", "assisted_by": "护理员 小刘",
                                       "proxy_reason": ""})
                tomorrow_orders[(rid, meal)] = order
                continue
            source = ("elder" if resident["capability"] == "autonomous"
                      else "care_escort" if resident["capability"] == "assisted" else "care_proxy")
            tomorrow_orders[(rid, meal)] = _order(
                resident, D1.isoformat(), meal, menu, status="confirmed", source=source,
                count=3, created_days=0)

    # Special diets bypass collaborative filtering and are ordered like a medical diet.
    _special(by_id[7], D1.isoformat(), "breakfast", "enteral", "liquid",
             note="肠内营养混悬液 500ml，分次泵入；床头抬高 30°")
    _special(by_id[7], D1.isoformat(), "lunch", "enteral", "liquid",
             note="肠内营养混悬液 500ml，分次泵入")
    _special(by_id[7], D1.isoformat(), "dinner", "enteral", "liquid",
             note="肠内营养混悬液 500ml，分次泵入")
    _special(by_id[7], D0.isoformat(), "dinner", "enteral", "liquid",
             note="肠内营养混悬液 500ml，分次泵入")
    _special(by_id[7], D0.isoformat(), "lunch", "enteral", "liquid",
             note="今日午餐已执行，标签核对无误", status="delivered", checked=True)
    _special(by_id[3], D1.isoformat(), "lunch", "low_salt", "soft",
             items=[{"dish": 1, "texture": "soft", "note": "去刺蒸软，少盐"},
                    {"dish": 7, "texture": "soft", "note": "煮软切段"},
                    {"dish": 14, "texture": "soft", "note": "软饭"}],
             note="低盐软食；少放豉油，汤菜单独盛放")
    _special(by_id[9], D1.isoformat(), "lunch", "low_purine", "pureed",
             items=[{"dish": 1, "texture": "pureed", "note": "去刺打泥过筛"},
                    {"dish": 21, "texture": "pureed", "note": "豆腐打泥"},
                    {"dish": 24, "texture": "pureed", "note": "去骨打泥过筛"}],
             note="糊化餐，无颗粒；低嘌呤；牛奶过敏")

    # Feedback from delivered meals; 1's breakfast and lunch remain unrated on purpose.
    feedback_plan = [
        (1, DM1, "lunch", 1, 1, 100, "味道不错"), (1, DM1, "dinner", 7, -1, 25, "太硬了"),
        (2, DM1, "lunch", 2, 1, 75, "味道不错"), (3, DM1, "lunch", 1, 0, 50, "分量太多"),
        (4, DM1, "lunch", 4, 1, 100, "味道不错"), (5, DM1, "lunch", 21, 1, 75, "口味清淡"),
        (6, DM1, "lunch", 6, 0, 50, "吃腻了"), (8, DM1, "dinner", 2, 1, 100, "味道不错"),
        (10, DM1, "dinner", 2, 0, 50, "太咸了"), (11, DM1, "dinner", 1, 1, 75, "味道不错"),
        (2, D0, "breakfast", 20, 1, 100, "温度合适"), (3, D0, "breakfast", 18, 0, 50, "太淡了"),
        (4, D0, "breakfast", 23, 1, 75, "清甜好入口"), (5, D0, "breakfast", 17, 1, 100, "软糯"),
        (6, D0, "breakfast", 18, -1, 0, "吃不下"), (8, D0, "breakfast", 19, 1, 75, "不错"),
        (10, D0, "breakfast", 18, 0, 50, "一般"), (11, D0, "breakfast", 6, 1, 100, "好吃"),
        (12, D0, "breakfast", 17, 0, 25, "太稠了"), (2, D0, "lunch", 2, 1, 100, "软硬合适"),
        (3, D0, "lunch", 1, 0, 50, "刺处理得干净"), (4, D0, "lunch", 4, 1, 75, "味道好"),
        (5, D0, "lunch", 21, 1, 100, "合适"), (6, D0, "lunch", 6, 0, 50, "分量合适"),
        (8, D0, "lunch", 7, 1, 100, "清爽"), (10, D0, "lunch", 2, 0, 50, "有点咸"),
        (11, D0, "lunch", 1, 1, 75, "喜欢"), (12, D0, "lunch", 17, 0, 25, "吃不动"),
    ]
    index = {(order["resident"], order["date"], order["meal"]): order for order in delivered_orders}
    for rid, day, meal, dish, rating, intake, reason in feedback_plan:
        order = index.get((rid, day.isoformat(), meal))
        if not order or dish not in [item["dish"] for item in order["items"]]:
            continue
        source = "care" if by_id[rid]["capability"] != "autonomous" else "elder"
        storage.save_feedback(db, {
            "order_id": order["id"], "resident": rid, "dish": dish, "source": source,
            "rating": rating, "intake": intake, "leftover": 100 - intake,
            "reason": reason, "note": "",
            "created_at": (NOW - timedelta(days=1)).isoformat(),
        })

    # Collaborative-filtering history for autonomous residents only.
    for rid, dishes in HISTORY.items():
        resident = by_id[rid]
        evals = safety.evaluate_menu(resident, dishes)
        for position, dish in enumerate(dishes):
            if evals.get(dish, {}).get("status") not in {"allowed", "modified"}:
                continue
            at = (NOW - timedelta(days=24 - position * 2)).isoformat()
            storage.add_event(db, rid, dish, "choose", 2.0, at=at,
                              meta={"source": "elder", "context": "历史选餐"})
        if rid == 1:
            for dish in (1, 6, 21):
                storage.add_event(db, rid, dish, "favorite", 4.0,
                                  at=(NOW - timedelta(days=5)).isoformat(),
                                  meta={"source": "elder"})
            for days in (2, 4, 6):
                storage.add_event(db, rid, 7, "reject", -3.0,
                                  at=(NOW - timedelta(days=days)).isoformat(),
                                  meta={"source": "elder", "reason": "咬不动，连续换掉"})
            storage.add_event(db, rid, 4, "tired", 0.6,
                              at=(NOW - timedelta(days=3)).isoformat(),
                              meta={"source": "elder", "reason": "吃腻了"})
        if rid == 4:
            storage.add_event(db, rid, 4, "favorite", 4.0,
                              at=(NOW - timedelta(days=6)).isoformat(), meta={"source": "elder"})
        if rid == 5:
            storage.add_event(db, rid, 21, "favorite", 4.0,
                              at=(NOW - timedelta(days=7)).isoformat(), meta={"source": "elder"})
        if rid == 8:
            storage.add_event(db, rid, 15, "favorite", 4.0,
                              at=(NOW - timedelta(days=8)).isoformat(), meta={"source": "elder"})
        if rid == 11:
            storage.add_event(db, rid, 1, "favorite", 4.0,
                              at=(NOW - timedelta(days=4)).isoformat(), meta={"source": "elder"})

    for rid, dishes in {1: [1, 6, 21], 4: [4, 7], 5: [21, 17], 6: [6, 10],
                        8: [15, 23], 11: [1, 2]}.items():
        for dish in dishes:
            storage.toggle_favorite(db, rid, dish, True)

    # Family submissions and care review.
    family_items = [
        (12, "黄女士", "女儿", "妈妈爱吃软烂的南瓜和清蒸鱼，但怕鱼刺，麻烦处理细一点。",
         ["软糯", "鱼鲜"], "pending"),
        (2, "李先生", "儿子", "爸爸喜欢饺子，但别太咸，血糖也要注意。", ["面食", "清淡"], "accepted"),
        (13, "林女士", "女儿", "妈妈刚入住，喜欢清淡，不吃辣；有需要请随时联系我。",
         ["清淡"], "pending"),
    ]
    for rid, author, relation, text, tags, status in family_items:
        item = {
            "resident": rid, "author": author, "relation": relation, "text": text,
            "tags": tags, "status": status, "channel": "家属端",
            "created_at": (NOW - timedelta(days=2 if status == "accepted" else 1)).isoformat(),
            "reviewed_by": "护理主管 刘敏" if status == "accepted" else "",
            "reviewed_at": (NOW - timedelta(days=1)).isoformat() if status == "accepted" else "",
        }
        storage.add_family_input(db, item)

    # Add-dish requests from search/family.
    request_specs = [
        (2, "想吃手工香菇饺子", "饺子", "主食", "pending", "",
         "明日菜单没有饺子，已记录加菜请求", [26], D1, "search"),
        (4, "想喝一碗红枣小米粥", "红枣小米粥", "主食", "accepted",
         "已安排在明天早餐，做软烂版；小米粥升糖较慢。",
         "菜单内有同类粥品，可替换早餐主食", [28], D1, "search"),
        (6, "下周能不能加一道家常南瓜饼？", "南瓜饼", "主食", "pending", "",
         "菜单没有南瓜饼，已记录", [], D2, "elder"),
        (12, "妈妈想吃软烂的红烧肉", "红烧肉", "主菜", "accepted",
         "明天午餐安排红烧肉软烂版，去肥油、切小块，护理确认。",
         "家属偏好提交，护理已确认可做软烂版", [25], D1, "family"),
        (1, "有没有饺子", "饺子", "主食", "pending", "",
         "明日菜单没有饺子，已记录加菜请求", [26], D1, "search"),
    ]
    for rid, text, desired, category, status, reply, reason, alternatives, day, source in request_specs:
        item = {
            "resident": rid, "date": day.isoformat(), "meal": "lunch", "text": text,
            "desired": desired, "category": category, "reason": reason,
            "status": status, "reply": reply, "alternative_dish": alternatives[0] if alternatives else None,
            "alternative_date": day.isoformat() if alternatives else "",
            "alternatives": alternatives, "source": source,
            "created_at": (NOW - timedelta(days=1)).isoformat(),
            "resolved_at": (NOW - timedelta(hours=6)).isoformat() if status != "pending" else "",
            "handled_by": "配餐主管 赵师傅" if status != "pending" else "",
        }
        stored = storage.add_request(db, item)

    # Post-cutoff adjustment channel: one pending, one accepted, one rejected.
    dinner_order = today_orders.get((2, "dinner"))
    if dinner_order:
        proposed = [
            {"dish": 1, "texture": "soft", "note": "去刺蒸软"},
            {"dish": 7, "texture": "soft", "note": "煮软切段"},
            {"dish": 14, "texture": "soft", "note": "软饭"},
        ]
        storage.add_adjustment(db, {
            "order": dinner_order["id"], "resident": 2, "date": D0.isoformat(),
            "meal": "dinner", "items": proposed, "previous_items": dinner_order["items"],
            "reason": "老人临时说想吃鱼，换掉馄饨", "status": "pending", "reply": "",
            "impact": {"delta": {"1": 1, "26": -1}, "stock": "鲈鱼库存充足", "schedule": "尚未开始制作"},
            "requested_by": "护理员 小刘",
            "created_at": (NOW - timedelta(minutes=25)).isoformat(), "resolved_at": "",
        })
    order4 = today_orders.get((4, "dinner"))
    if order4:
        proposed = order4["items"][:]
        proposed[-1] = {"dish": 13, "texture": "regular", "note": "汤少盐"}
        previous = order4["items"]
        order4["items"] = proposed
        storage.save_order(db, order4)
        storage.add_adjustment(db, {
            "order": order4["id"], "resident": 4, "date": D0.isoformat(), "meal": "dinner",
            "items": proposed, "previous_items": previous,
            "reason": "原汤品缺货，改为番茄牛肉汤", "status": "accepted",
            "reply": "已换为番茄牛肉汤，低嘌呤份量不变。",
            "impact": {"delta": {str(proposed[-1]["dish"]): 1}, "stock": "库存充足", "schedule": "已完成换菜"},
            "requested_by": "护理员 小陈",
            "created_at": (NOW - timedelta(hours=2)).isoformat(),
            "resolved_at": (NOW - timedelta(hours=1, minutes=30)).isoformat(),
        })
    order6 = tomorrow_orders.get((6, "lunch"))
    if order6:
        storage.add_adjustment(db, {
            "order": order6["id"], "resident": 6, "date": D1.isoformat(), "meal": "lunch",
            "items": order6["items"], "previous_items": order6["items"],
            "reason": "想增加一份蒸蛋", "status": "rejected",
            "reply": "午餐已进入备餐排程，无法加单；晚餐已预留鸡蛋羹。",
            "impact": {"delta": {}, "stock": "蒸蛋已排产", "schedule": "备餐已锁定"},
            "requested_by": "护理员 小刘",
            "created_at": (NOW - timedelta(hours=3)).isoformat(),
            "resolved_at": (NOW - timedelta(hours=2, minutes=30)).isoformat(),
        })

    # Unselected outreach for today's dinner and tomorrow's lunch.
    outreach = [
        (1, D0, "dinner", "contacted", "老人说今晚没胃口，已通知家属，晚些送粥观察"),
        (6, D0, "dinner", "contacted", "去女儿家吃饭，已请假"),
        (9, D0, "dinner", "ill", "下午发热，已联系医生，暂停经口进食"),
        (13, D0, "dinner", "forgot", "新入住不熟悉流程，已口头说明并演示"),
        (2, D0, "dinner", "contacted", "已确认用餐，等待换菜"),
    ]
    for rid, day, meal, status, note in outreach:
        storage.add_outreach(db, {
            "resident": rid, "date": day.isoformat(), "meal": meal, "status": status,
            "note": note, "by": "护理员 小刘",
            "created_at": (NOW - timedelta(hours=2)).isoformat(),
        })

    # Elastic quotas: exactly one available in the target week, plus one used
    # historical row. Keeping this independent of "today" avoids a week-boundary
    # flake when the demo is seeded on a Sunday/Monday.
    for rid in (2, 8, 10):
        storage.grant_quota(db, rid, "diabetes", granted_by="护理主管 刘敏",
                            note="本周一次中高升糖菜品，需护理确认", day=D1)
    storage.insert(db, "quotas", {
        "resident": 8, "diet": "diabetes", "week": storage.week_key(D0 - timedelta(days=7)),
        "status": "used", "granted_by": "护理主管 刘敏",
        "created_at": (NOW - timedelta(days=9)).isoformat(),
        "used_at": (NOW - timedelta(days=7)).isoformat(), "order": 0,
        "note": "上周已用于生日面",
    }, ("resident", "week", "diet", "status", "created_at"))

    # Event-driven classroom pushes, one completed to show the loop.
    video_events = [
        (1, "greens-for-teeth", "reject:蔬食", "push", 2),
        (1, "vitamin-in-meal", "nutrition", "push", 1),
        (2, "rice-and-sugar", "nutrition:diabetes", "push", 3),
        (2, "rice-and-sugar", "nutrition:diabetes", "complete", 2),
        (10, "vitamin-in-meal", "nutrition", "push", 1),
    ]
    for rid, video, trigger, action, days in video_events:
        storage.add_video_event(db, {
            "resident": rid, "video": video, "trigger": trigger, "action": action,
            "by": "elder" if rid in (1, 2) else "care",
            "created_at": (NOW - timedelta(days=days)).isoformat(),
        })

    # Clinical substitution rules: approved and draft examples.
    rules = [
        (1, 29, "protein", "同为低脂高蛋白鱼类，均可做去刺软食/鱼泥；用于鱼类过敏或供应不足时替代。",
         "approved", "营养师 陈静"),
        (25, 27, "protein", "软烂禽肉替代高脂猪肉，适合低脂、清真或咀嚼受限长者。",
         "approved", "营养师 陈静"),
        (19, 28, "calcium", "牛奶过敏时的早餐替代；钙需通过豆腐、芝麻酱等其他来源补足。",
         "approved", "营养师 陈静"),
        (7, 8, "folate", "绿叶菜之间的叶酸替代，需评估维生素K与用药。",
         "draft", ""),
    ]
    for source_dish, target_dish, nutrient, rationale, status, approver in rules:
        storage.add_rule(db, {
            "kind": "nutrition", "from": source_dish, "to": target_dish,
            "nutrient": nutrient, "rationale": rationale, "status": status,
            "approved_by": approver, "created_by": "营养师 陈静",
            "created_at": (NOW - timedelta(days=3)).isoformat(),
        })

    # Menu gap notes and one completed note.
    storage.add_note(db, {
        "date": D1.isoformat(), "meal": "lunch", "kind": "nutrition_gap",
        "text": "王秀兰、孙明远、李建国的维生素D/B12来源偏少；明天午餐的清蒸鱼可覆盖，"
                "但需确保软食/去刺版本，孙明远鱼类过敏需改用蛋黄与日晒。",
        "status": "open", "created_by": "营养师 陈静",
        "created_at": (NOW - timedelta(hours=4)).isoformat(),
    })
    storage.add_note(db, {
        "date": D0.isoformat(), "meal": "dinner", "kind": "nutrition_gap",
        "text": "李建国晚餐蛋白偏低，建议加一份豆腐或鸡蛋羹。",
        "status": "done", "created_by": "注册营养师 陈静",
        "created_at": (NOW - timedelta(days=1)).isoformat(),
    })

    # Inventory for tomorrow; a couple of low-stock lines demonstrate kitchen impact.
    stock = {1: 12, 2: 18, 3: 10, 4: 8, 5: 15, 6: 16, 7: 9, 8: 14, 9: 8,
             10: 12, 11: 20, 12: 24, 13: 18, 14: 60, 15: 24, 16: 20, 17: 26,
             18: 18, 19: 22, 20: 20, 21: 20, 22: 12, 23: 30, 24: 16, 25: 6,
             26: 20, 27: 12, 28: 26, 29: 8}
    for meal in ("breakfast", "lunch", "dinner"):
        for dish_id in menus[(D1.isoformat(), meal)]:
            storage.save_inventory(db, {
                "date": D1.isoformat(), "meal": meal, "dish": dish_id,
                "stock": stock.get(dish_id, 20), "unit": "份",
                "updated_at": (NOW - timedelta(hours=5)).isoformat(),
            })

    # Settings and audit trail.
    storage.save_settings(db, {
        "model": {"enabled": True, "ranker": "hybrid", "min_events": 5,
                  "scope": "autonomous", "updated_at": (NOW - timedelta(days=2)).isoformat(),
                  "updated_by": "管理员 周明"},
        "quota": {"diabetes": 1, "low_salt": 0, "low_purine": 0},
    })
    for actor, action, detail, hours in [
        ("营养师 陈静", "发布菜单", {"date": D1.isoformat(), "meal": "all", "warnings": 1}, 5),
        ("配餐主管 赵师傅", "特殊餐核对", {"special": "刘志强 肠内营养", "result": "通过"}, 3),
        ("护理主管 刘敏", "弹性配额授予", {"resident": 2, "diet": "diabetes"}, 26),
        ("管理员 周明", "模型配置", {"ranker": "hybrid", "min_events": 5}, 48),
        ("护理主管 刘敏", "家属偏好审核", {"resident": 2, "result": "已并入档案"}, 24),
    ]:
        storage.log(db, actor, action, detail)
    # Backdate audit rows for a readable timeline.
    rows = db.execute("SELECT id FROM audit ORDER BY id").fetchall()
    for row, (_, _, _, hours) in zip(rows, [
        ("", "", "", 5), ("", "", "", 3), ("", "", "", 26), ("", "", "", 48), ("", "", "", 24)]):
        data = storage.fetch(db, "audit", where="id=?", args=(row["id"],))[0]
        data["created_at"] = (NOW - timedelta(hours=hours)).isoformat()
        db.execute("UPDATE audit SET created_at=?, data=? WHERE id=?",
                   (data["created_at"], storage.pack(data), row["id"]))

    seed_content(db)


def seed_content(db) -> None:
    """Seed the reviewed knowledge library independently of the meal census."""
    if db.execute("SELECT 1 FROM knowledge_articles LIMIT 1").fetchone():
        return

    for source in health_content.CONTENT_SOURCES:
        storage.save_content_source(db, dict(source))

    for article in health_content.ARTICLES:
        item = dict(article)
        days = int(item.pop("days_ago", 30))
        status = item.get("status", "draft")
        if status == "published":
            item["published_at"] = (NOW - timedelta(days=days)).isoformat()
            item["expires_at"] = (NOW + timedelta(days=365)).isoformat()
        elif status == "expired":
            item["published_at"] = (NOW - timedelta(days=400)).isoformat()
            item["expires_at"] = (NOW - timedelta(days=10)).isoformat()
        else:
            item["published_at"] = ""
            item["expires_at"] = ""
        item["reviewed_at"] = item["published_at"]
        item["updated_at"] = (NOW - timedelta(days=max(0, days - 2))).isoformat()
        item["created_at"] = (NOW - timedelta(days=days + 3)).isoformat()
        storage.save_article(db, item)

    assignments = [
        (1, "article", "4", "read", 3),
        (1, "article", "1", "assigned", 1),
        (3, "article", "7", "assigned", 2),
        (10, "article", "9", "read", 4),
        (12, "article", "14", "assigned", 2),
    ]
    for resident_id, kind, content_id, status, days in assignments:
        item = {
            "resident": resident_id, "kind": kind, "content_id": content_id,
            "status": status, "assigned_by": "护理主管 刘敏",
            "note": "按近期评估推送" if status == "assigned" else "长者已阅读",
            "created_at": (NOW - timedelta(days=days)).isoformat(),
            "read_at": (NOW - timedelta(days=max(0, days - 1))).isoformat()
            if status == "read" else "",
        }
        storage.save_content_assignment(db, item)

    favorites = [
        (1, "article", "4"), (1, "dish", "1"), (1, "video", "vitamin-in-meal"),
        (3, "article", "7"), (10, "article", "9"), (12, "dish", "23"),
    ]
    for resident_id, kind, content_id in favorites:
        storage.toggle_content_favorite(db, resident_id, kind, content_id, True)

    history = [
        (1, "article", "4", "read"), (1, "dish", "1", "view"),
        (1, "video", "vitamin-in-meal", "complete"), (3, "article", "7", "view"),
        (10, "article", "9", "read"), (12, "dish", "23", "view"),
    ]
    for resident_id, kind, content_id, action in history:
        storage.add_content_history(db, resident_id, kind, content_id, action)

    storage.log(db, "营养师 陈静", "发布健康知识", {
        "count": sum(1 for article in health_content.ARTICLES if article["status"] == "published"),
        "sources": len(health_content.CONTENT_SOURCES),
    })

    db.commit()
