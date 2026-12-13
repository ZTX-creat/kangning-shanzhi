"""Domain constants, dish catalog and clinical reference standards.

The nutrient values and diet classifications in this demo are deliberately
conservative estimates. They are **not** a clinical prescription: every value
must be verified by the institution's dietitian before production use. The
catalog is shaped after open recipe collections (HowToCook) and the meal-plan
concepts used by Mealie / Tandoor Recipes, while texture levels follow the
IDDSI framework.
"""
from __future__ import annotations

from datetime import date as Date, datetime, time, timedelta, timezone
from typing import Any

SHANGHAI = timezone(timedelta(hours=8), "Asia/Shanghai")

# ---------------------------------------------------------------------------
# Texture / IDDSI reference
# ---------------------------------------------------------------------------

TEXTURES: dict[str, dict[str, Any]] = {
    "regular": {
        "label": "普食", "short": "普", "code": "R", "iddsi": 7, "order": 0,
        "desc": "常规质地，需正常咀嚼与吞咽能力",
    },
    "soft": {
        "label": "软食", "short": "软", "code": "S", "iddsi": 6, "order": 1,
        "desc": "切小、煮软、湿润，易咀嚼；对应 IDDSI 6",
    },
    "minced": {
        "label": "细碎餐", "short": "碎", "code": "M", "iddsi": 5, "order": 2,
        "desc": "4 毫米碎末、湿润抱团；对应 IDDSI 5",
    },
    "pureed": {
        "label": "糊化餐", "short": "糊", "code": "P", "iddsi": 4, "order": 3,
        "desc": "均质泥状、无颗粒、可塑形；对应 IDDSI 4",
    },
    "liquid": {
        "label": "流食", "short": "流", "code": "L", "iddsi": 3, "order": 4,
        "desc": "顺滑液体、可缓慢饮用；对应 IDDSI 3",
    },
}
TEXTURE_ORDER = tuple(TEXTURES)
TEXTURE_BY_ORDER = {item["order"]: key for key, item in TEXTURES.items()}

RISK_LABELS = {
    "hard": "质地坚硬",
    "bones": "含骨/刺",
    "fibrous": "粗纤维难嚼",
    "mixed": "混合质地（汤中带固体）",
    "sticky": "粘稠易粘口",
    "spicy": "辛辣刺激",
    "fried": "油炸",
    "shellfish": "带壳海鲜",
    "nuts": "整粒坚果",
}

# ---------------------------------------------------------------------------
# Therapeutic diets and assessment dimensions
# ---------------------------------------------------------------------------

DIET_TYPES: dict[str, dict[str, Any]] = {
    "diabetes": {"label": "糖尿病餐", "code": "D", "desc": "控糖、定量碳水，限制高 GI 与高糖菜品"},
    "low_purine": {"label": "低嘌呤餐", "code": "P", "desc": "高尿酸/痛风，限制内脏、浓肉汤与高嘌呤食材"},
    "low_salt": {"label": "低盐餐", "code": "S", "desc": "高血压/心衰，钠摄入需控制"},
    "renal": {"label": "肾病餐", "code": "R", "desc": "限制钾、磷、钠与蛋白质质量需个体化"},
    "low_fat": {"label": "低脂餐", "code": "F", "desc": "限制脂肪与油炸食品"},
    "enteral": {"label": "肠内营养", "code": "E", "desc": "管饲，不经口进食，由护理下医嘱"},
}
DIET_KEYS = tuple(DIET_TYPES)

CHEWING_LEVELS = (
    {"value": 0, "label": "正常", "desc": "可咀嚼常规食物"},
    {"value": 1, "label": "轻度受限", "desc": "需切小、偏软"},
    {"value": 2, "label": "明显受限", "desc": "只能吃软烂、细碎食物"},
    {"value": 3, "label": "严重受限", "desc": "无法有效咀嚼，需糊化或流食"},
)
SWALLOWING_LEVELS = (
    {"value": 0, "label": "正常", "desc": "无吞咽困难"},
    {"value": 1, "label": "轻度", "desc": "偶有呛咳，需软食、慢食"},
    {"value": 2, "label": "中度", "desc": "需软食/细碎，避免混合质地"},
    {"value": 3, "label": "重度", "desc": "需糊化或流食，禁止固体"},
    {"value": 4, "label": "不能经口", "desc": "管饲，禁止经口选餐"},
)
DIGESTION_LEVELS = (
    {"value": 0, "label": "正常", "desc": "无消化不适"},
    {"value": 1, "label": "轻度", "desc": "易腹胀，少油少辣"},
    {"value": 2, "label": "明显", "desc": "需低脂、少渣、少刺激"},
)
FRAILTY_LEVELS = (
    {"value": 0, "label": "无", "desc": "活动能力正常"},
    {"value": 1, "label": "前期", "desc": "易疲劳，需关注蛋白摄入"},
    {"value": 2, "label": "中度", "desc": "肌少症风险，优先高蛋白软食"},
    {"value": 3, "label": "重度", "desc": "卧床/极虚弱，少量多餐"},
)
SEVERITY_LEVELS = (
    {"value": 0, "label": "稳定", "desc": "病情稳定"},
    {"value": 1, "label": "轻度", "desc": "需常规监测"},
    {"value": 2, "label": "中度", "desc": "多病共存，饮食限制较多"},
    {"value": 3, "label": "重度", "desc": "高风险，需营养师会诊"},
)

ALLERGENS = ("鸡蛋", "牛奶", "鱼类", "虾蟹", "小麦", "大豆", "花生", "坚果", "芝麻")
ALLERGEN_KEYWORDS = {
    "鸡蛋": ("鸡蛋", "蛋花", "皮蛋", "咸蛋", "蛋液", "蛋羹", "滑蛋", "蛋糕"),
    "牛奶": ("牛奶", "奶油", "黄油", "奶酪", "奶粉", "炼乳"),
    "鱼类": ("鱼", "鲈", "鳕", "鲫", "带鱼", "三文鱼"),
    "虾蟹": ("虾", "蟹", "贝", "蛤", "蚝", "鱿鱼"),
    "小麦": ("小麦", "面粉", "挂面", "面条", "面包", "馄饨皮", "饺子皮"),
    "大豆": ("大豆", "豆腐", "豆浆", "生抽", "酱油", "豉油", "豆豉", "腐竹"),
    "花生": ("花生",),
    "坚果": ("核桃", "杏仁", "腰果", "榛子", "松子", "开心果"),
    "芝麻": ("芝麻", "香油", "麻酱"),
}

TABOOS: dict[str, dict[str, Any]] = {
    "清真": {"label": "清真（不含猪肉/酒精）", "desc": "后厨需清真灶具与供应链确认", "code": "H"},
    "素食": {"label": "素食（不含肉禽鱼）", "desc": "蛋奶素需另行确认", "code": "V"},
    "纯素": {"label": "纯素（不含蛋奶）", "desc": "严格植物性饮食", "code": "VG"},
    "不吃猪肉": {"label": "不吃猪肉", "code": "NP"},
    "不吃牛肉": {"label": "不吃牛肉", "code": "NB"},
    "不吃海鲜": {"label": "不吃海鲜", "code": "NSF"},
    "不吃鱼": {"label": "不吃鱼", "code": "NF"},
    "不吃鸡蛋": {"label": "不吃鸡蛋", "code": "NE"},
    "不吃牛奶": {"label": "不吃牛奶", "code": "ND"},
    "不吃花生": {"label": "不吃花生", "code": "NPN"},
    "不吃坚果": {"label": "不吃坚果", "code": "NN"},
    "不吃香菜": {"label": "不吃香菜", "code": "NC"},
    "不吃葱蒜": {"label": "不吃葱蒜", "code": "NO"},
}

CAPABILITIES = {
    "autonomous": {"label": "完全自主", "short": "自主", "desc": "认知正常，可自行浏览、选餐与反馈"},
    "assisted": {"label": "半自主", "short": "陪同", "desc": "可表达意愿，需护理陪同并确认"},
    "proxy": {"label": "代选", "short": "代选", "desc": "由护理人员代选，保留偏好与意愿记录"},
}
ASSESSMENT_OPTIONS: dict[str, Any] = {
    "chewing": list(CHEWING_LEVELS),
    "swallowing": list(SWALLOWING_LEVELS),
    "digestion": list(DIGESTION_LEVELS),
    "frailty": list(FRAILTY_LEVELS),
    "severity": list(SEVERITY_LEVELS),
    "textures": [{"value": key, **value} for key, value in TEXTURES.items()],
    "diets": [{"value": key, **value} for key, value in DIET_TYPES.items()],
    "taboos": [{"value": key, **value} for key, value in TABOOS.items()],
    "capabilities": [{"value": key, **value} for key, value in CAPABILITIES.items()],
}
ORDER_SOURCES = {
    "elder": {"label": "本人自选", "short": "自选"},
    "family": {"label": "家属提交", "short": "家属"},
    "care_escort": {"label": "护理陪同选餐", "short": "陪同"},
    "care_proxy": {"label": "护理代选", "short": "代选"},
    "care_confirm": {"label": "护理确认本人意愿", "short": "确认"},
}
ORDER_STATUSES = {
    "pending": {"label": "待护理确认", "short": "待确认"},
    "confirmed": {"label": "待备餐", "short": "待备餐"},
    "cooking": {"label": "制作中", "short": "制作中"},
    "ready": {"label": "待配送", "short": "待配送"},
    "delivered": {"label": "已送达", "short": "已送达"},
    "cancelled": {"label": "已取消", "short": "已取消"},
}
SPECIAL_STATUSES = {
    "confirmed": {"label": "待制作", "short": "待制作"},
    "cooking": {"label": "制作中", "short": "制作中"},
    "ready": {"label": "待核对", "short": "待核对"},
    "checked": {"label": "已核对", "short": "已核对"},
    "delivered": {"label": "已送达", "short": "已送达"},
    "cancelled": {"label": "已取消", "short": "已取消"},
}

# ---------------------------------------------------------------------------
# Meal schedule. Cutoff is the latest time to change a choice directly.
# ---------------------------------------------------------------------------

MEALS: dict[str, dict[str, Any]] = {
    "breakfast": {
        "label": "早餐", "serve": time(7, 30), "cutoff": time(21, 0), "cutoff_day_offset": -1,
        "cart": "早餐车", "icon": "sunrise",
    },
    "lunch": {
        "label": "午餐", "serve": time(11, 30), "cutoff": time(9, 0), "cutoff_day_offset": 0,
        "cart": "午餐车", "icon": "sun",
    },
    "dinner": {
        "label": "晚餐", "serve": time(17, 30), "cutoff": time(13, 30), "cutoff_day_offset": 0,
        "cart": "晚餐车", "icon": "sunset",
    },
}
MEAL_ORDER = tuple(MEALS)
CATEGORIES = ("主菜", "配菜", "主食", "汤羹")
CATEGORY_TARGETS = {"主菜": 3, "配菜": 3, "主食": 2, "汤羹": 2}


def now() -> datetime:
    return datetime.now(SHANGHAI).replace(microsecond=0)


def today() -> Date:
    return now().date()


def iso(value: datetime | Date | None = None) -> str:
    value = value or now()
    return value.isoformat()


def parse_date(value: str | Date) -> Date:
    if isinstance(value, Date):
        return value
    return Date.fromisoformat(value[:10])


def slot_cutoff(day: Date, meal: str) -> datetime:
    spec = MEALS[meal]
    base = day + timedelta(days=spec["cutoff_day_offset"])
    return datetime.combine(base, spec["cutoff"], SHANGHAI)


def slot_serve(day: Date, meal: str) -> datetime:
    return datetime.combine(day, MEALS[meal]["serve"], SHANGHAI)


def slot_phase(day: Date, meal: str, at: datetime | None = None) -> dict[str, Any]:
    at = at or now()
    cutoff, serve = slot_cutoff(day, meal), slot_serve(day, meal)
    minutes = int((cutoff - at).total_seconds() // 60)
    if at >= serve + timedelta(minutes=45):
        phase = "served"
    elif at >= cutoff:
        phase = "locked"
    else:
        phase = "open"
    return {
        "phase": phase,
        "cutoff_at": cutoff.isoformat(),
        "serve_at": serve.isoformat(),
        "minutes_left": minutes,
        "minutes_to_serve": int((serve - at).total_seconds() // 60),
    }


def care_unit(room: str) -> str:
    try:
        number = int(str(room).split("-")[0])
    except (TypeError, ValueError):
        return "颐养一区"
    return "颐养一区" if number <= 203 else "颐养二区"


# ---------------------------------------------------------------------------
# Catalog
# ---------------------------------------------------------------------------

ALL_MEALS = ("breakfast", "lunch", "dinner")
LUNCH_DINNER = ("lunch", "dinner")
BREAKFAST = ("breakfast",)


def _dish(
    key: int,
    name: str,
    category: str,
    tags: str,
    ingredients: str,
    allergens: str,
    texture: str,
    textures: tuple[str, ...],
    nutrition: dict[str, float],
    cost: float,
    meals: tuple[str, ...] = LUNCH_DINNER,
    texture_notes: dict[str, str] | None = None,
    risks: tuple[str, ...] = (),
    texture_risks: dict[str, tuple[str, ...]] | None = None,
    flags: dict[str, bool] | None = None,
    diet_overrides: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Build one catalog entry with safe defaults and derived search tags."""
    nutrition = {
        "fiber": 0, "sodium": 0, "potassium": 0, "phosphorus": 0, "calcium": 0,
        "iron": 0, "zinc": 0, "vit_a": 0, "vit_c": 0, "vit_d": 0, "vit_b12": 0,
        "folate": 0, "gi": 0, "purine": 0, "sugar": 0, "fluid": 0,
        **nutrition,
    }
    textures = tuple(dict.fromkeys((texture, *textures)))
    notes = {"soft": "煮软、切小并保持湿润", "minced": "剁成 4mm 碎末并拌入汤汁",
             "pureed": "打泥过筛，均质无颗粒", "liquid": "过滤成顺滑液体"}
    notes.update(texture_notes or {})
    if texture != "regular":
        notes.setdefault(texture, "按本院标准制作")
    risk_map: dict[str, list[str]] = {}
    for level in textures:
        if level == texture:
            risk_map[level] = list(risks)
        else:
            # Texture modification is assumed to remove physical hazards.
            risk_map[level] = [r for r in risks if r in ("spicy", "fried", "shellfish")]
    for level, extra in (texture_risks or {}).items():
        risk_map[level] = list(extra)
    flags = {
        "pork": False, "beef": False, "poultry": False, "fish": False,
        "shellfish": False, "egg": False, "dairy": False, "gluten": False,
        "soy": False, "nuts": False, "sesame": False, "vegetarian": False,
        "vegan": False, "alcohol": False, **flags,
    }
    declared = [x for x in allergens.split() if x]
    inferred = set(declared)
    for allergen, words in ALLERGEN_KEYWORDS.items():
        if any(word in " ".join(ingredients.split()) for word in words):
            inferred.add(allergen)
    item = {
        "id": key,
        "name": name,
        "category": category,
        "tags": tags.split(),
        "ingredients": ingredients.split(),
        "allergens": sorted(inferred, key=ALLERGENS.index),
        "declared_allergens": declared,
        "texture": texture,
        "texture_label": TEXTURES[texture]["label"],
        "textures": list(textures),
        "texture_notes": {level: notes.get(level, "按标准制作") for level in textures},
        "risks": list(risks),
        "texture_risks": risk_map,
        "flags": flags,
        "meals": list(meals),
        "cost": cost,
        "image": f"/dishes/{key}.webp",
        **nutrition,
    }
    item["nutrition_tags"] = _nutrition_tags(item)
    item["diet_overrides"] = diet_overrides or {}
    item["search_text"] = " ".join([name, category, *item["tags"], *item["ingredients"],
                                    *item["nutrition_tags"]])
    if flags.get("vegan"):
        item["flags"]["vegetarian"] = True
    return item


def _nutrition_tags(d: dict[str, Any]) -> list[str]:
    tags: list[str] = []
    if d["protein"] >= 12:
        tags.append("高蛋白")
    if d["fiber"] >= 2.5:
        tags.append("膳食纤维")
    if d["vit_c"] >= 15:
        tags.append("维生素C")
    if d["vit_d"] >= 2:
        tags.append("维生素D")
    if d["vit_b12"] >= 0.8:
        tags.append("维生素B12")
    if d["calcium"] >= 100:
        tags.append("钙")
    if d["iron"] >= 1.5:
        tags.append("铁")
    if d["folate"] >= 50:
        tags.append("叶酸")
    if d["potassium"] >= 350:
        tags.append("钾")
    if d["sodium"] < 200:
        tags.append("低钠")
    if 0 < d["gi"] < 55:
        tags.append("低GI")
    if d["kcal"] <= 150:
        tags.append("低能量")
    return tags


DISHES: list[dict[str, Any]] = [
    _dish(
        1, "清蒸鲈鱼", "主菜", "清淡 鲜香 清蒸 鱼鲜", "鲈鱼 姜 葱 蒸鱼豉油 植物油", "鱼类 大豆 小麦",
        "regular", ("regular", "soft", "minced", "pureed"),
        {"grams": 150, "kcal": 182, "protein": 26, "fat": 8, "carbs": 1.5, "fiber": 0,
         "sodium": 305, "potassium": 330, "phosphorus": 220, "calcium": 45, "iron": 1.1,
         "zinc": 0.8, "vit_a": 20, "vit_d": 9.5, "vit_b12": 2.8, "folate": 8,
         "purine": 110, "fluid": 30},
        8.5, ALL_MEALS,
        {"soft": "去刺后蒸软，淋少盐豉油", "minced": "去刺剁碎，拌入蒸鱼汁", "pureed": "去刺打泥并过筛"},
        ("bones",), {"regular": ("bones",), "soft": (), "minced": (), "pureed": ()},
        {"fish": True, "gluten": True, "soy": True},
    ),
    _dish(
        2, "香菇滑鸡", "主菜", "鲜香 家常 菌菇 禽肉 清蒸", "鸡腿肉 鲜香菇 姜 葱 生抽", "大豆 小麦",
        "regular", ("regular", "soft", "minced"),
        {"grams": 160, "kcal": 218, "protein": 22, "fat": 11, "carbs": 8, "fiber": 1.2,
         "sodium": 320, "potassium": 380, "phosphorus": 210, "calcium": 30, "iron": 1.4,
         "zinc": 1.6, "vit_d": 0.3, "vit_b12": 0.5, "folate": 12, "purine": 130},
        6.8, ALL_MEALS,
        {"soft": "鸡腿肉去骨切小块，香菇切末炖软", "minced": "去骨剁碎，与香菇末同蒸"},
        ("bones",), {"regular": ("bones",), "soft": (), "minced": ()},
        {"poultry": True, "gluten": True, "soy": True},
    ),
    _dish(
        3, "冬瓜酿肉", "主菜", "清淡 家常 清蒸 软糯", "冬瓜 猪肉末 鸡蛋 生姜 葱 盐", "鸡蛋",
        "soft", ("soft", "minced", "pureed"),
        {"grams": 160, "kcal": 166, "protein": 13, "fat": 10, "carbs": 6, "fiber": 1.0,
         "sodium": 256, "potassium": 300, "phosphorus": 150, "calcium": 35, "iron": 1.2,
         "zinc": 1.0, "vit_a": 15, "vit_c": 12, "vit_b12": 0.4, "folate": 18, "purine": 90},
        5.1,
        texture_notes={"minced": "冬瓜与肉馅压碎拌匀", "pureed": "整体打泥过筛"},
        flags={"pork": True, "egg": True},
    ),
    _dish(
        4, "萝卜炖牛腩", "主菜", "浓香 炖煮 牛肉", "牛腩 白萝卜 姜 葱 生抽", "大豆 小麦",
        "regular", ("regular", "soft", "minced"),
        {"grams": 180, "kcal": 256, "protein": 20, "fat": 15, "carbs": 10, "fiber": 2.0,
         "sodium": 385, "potassium": 420, "phosphorus": 190, "calcium": 35, "iron": 2.4,
         "zinc": 3.2, "vit_b12": 1.4, "folate": 20, "purine": 140},
        9.5, LUNCH_DINNER,
        {"soft": "牛腩炖至酥烂，萝卜切小块", "minced": "牛腩剁碎，萝卜压泥"},
        ("fibrous",), {"regular": ("fibrous",), "soft": (), "minced": ()},
        {"beef": True, "gluten": True, "soy": True},
    ),
    _dish(
        5, "土豆炖排骨", "主菜", "家常 炖煮 浓香", "猪排骨 土豆 姜 葱 生抽", "大豆 小麦",
        "regular", ("regular", "soft", "minced"),
        {"grams": 180, "kcal": 268, "protein": 17, "fat": 15, "carbs": 16, "fiber": 1.8,
         "sodium": 372, "potassium": 450, "phosphorus": 200, "calcium": 25, "iron": 1.8,
         "zinc": 2.2, "vit_b12": 0.8, "vit_c": 12, "folate": 15, "purine": 130},
        7.2, LUNCH_DINNER,
        {"soft": "排骨去骨，土豆压成粗泥", "minced": "去骨剁碎，与土豆泥拌匀"},
        ("bones",), {"regular": ("bones",), "soft": (), "minced": ()},
        {"pork": True, "gluten": True, "soy": True},
    ),
    _dish(
        6, "番茄炒蛋", "配菜", "家常 酸甜 蛋香", "番茄 鸡蛋 葱 植物油 盐", "鸡蛋",
        "soft", ("soft", "minced", "pureed"),
        {"grams": 140, "kcal": 146, "protein": 9, "fat": 9, "carbs": 7, "fiber": 1.4,
         "sodium": 218, "potassium": 310, "phosphorus": 150, "calcium": 45, "iron": 1.2,
         "zinc": 0.8, "vit_a": 90, "vit_c": 18, "vit_d": 1.2, "vit_b12": 0.6,
         "folate": 30, "purine": 40},
        3.2, ALL_MEALS,
        {"minced": "番茄去皮切碎，与炒蛋拌匀", "pureed": "番茄与蛋打泥过筛"},
        flags={"egg": True},
    ),
    _dish(
        7, "白灼菜心", "配菜", "清淡 鲜香 蔬食", "菜心 蒜 植物油 盐", "",
        "regular", ("regular", "soft", "minced", "pureed"),
        {"grams": 130, "kcal": 68, "protein": 3, "fat": 4, "carbs": 5, "fiber": 2.6,
         "sodium": 156, "potassium": 320, "phosphorus": 45, "calcium": 110, "iron": 1.2,
         "zinc": 0.4, "vit_a": 180, "vit_c": 40, "folate": 90, "purine": 20},
        2.5, LUNCH_DINNER,
        {"soft": "菜心去梗煮软，切段", "minced": "切碎后拌少量汤汁", "pureed": "打泥过筛"},
        ("fibrous",), {"regular": ("fibrous",), "soft": (), "minced": (), "pureed": ()},
        {"vegetarian": True, "vegan": True},
    ),
    _dish(
        8, "菠菜炒鸡蛋", "配菜", "家常 蔬食 蛋香", "菠菜 鸡蛋 植物油 盐", "鸡蛋",
        "regular", ("regular", "soft", "minced"),
        {"grams": 140, "kcal": 139, "protein": 9, "fat": 9, "carbs": 5, "fiber": 2.2,
         "sodium": 215, "potassium": 420, "phosphorus": 130, "calcium": 90, "iron": 2.2,
         "zinc": 0.7, "vit_a": 320, "vit_c": 25, "vit_d": 1.0, "vit_b12": 0.6,
         "folate": 110, "purine": 30},
        3.6, LUNCH_DINNER,
        {"soft": "菠菜切碎煮软，与嫩蛋拌匀", "minced": "全部切碎，保持湿润"},
        ("fibrous",), {"regular": ("fibrous",), "soft": (), "minced": ()},
        {"egg": True, "vegetarian": True},
    ),
    _dish(
        9, "上汤娃娃菜", "配菜", "鲜香 炖煮 蔬食", "娃娃菜 皮蛋 火腿 蒜 鸡汤 盐", "鸡蛋 大豆 小麦",
        "regular", ("regular", "soft", "minced"),
        {"grams": 155, "kcal": 93, "protein": 5, "fat": 5, "carbs": 7, "fiber": 1.8,
         "sodium": 310, "potassium": 280, "phosphorus": 80, "calcium": 70, "iron": 0.9,
         "vit_a": 120, "vit_c": 20, "vit_b12": 0.4, "folate": 55, "purine": 35},
        3.5, LUNCH_DINNER,
        {"soft": "娃娃菜煮软切段，少盐上汤", "minced": "切碎并减少汤汁"},
        flags={"egg": True, "pork": True, "gluten": True, "soy": True},
    ),
    _dish(
        10, "蒜蓉西兰花", "配菜", "清淡 家常 蔬食", "西兰花 蒜 植物油 盐", "",
        "regular", ("regular", "soft", "minced"),
        {"grams": 130, "kcal": 78, "protein": 4, "fat": 4, "carbs": 7, "fiber": 2.8,
         "sodium": 168, "potassium": 370, "phosphorus": 75, "calcium": 60, "iron": 1.0,
         "vit_a": 60, "vit_c": 65, "folate": 70, "purine": 25},
        3.2, LUNCH_DINNER,
        {"soft": "西兰花煮软，切小朵", "minced": "切碎成湿润碎末"},
        ("fibrous",), {"regular": ("fibrous",), "soft": (), "minced": ()},
        {"vegetarian": True, "vegan": True},
    ),
    _dish(
        11, "玉米排骨汤", "汤羹", "鲜香 家常 炖煮", "玉米 猪排骨 胡萝卜 姜 盐", "",
        "regular", ("regular", "pureed"),
        {"grams": 220, "kcal": 126, "protein": 8, "fat": 6, "carbs": 10, "fiber": 1.2,
         "sodium": 198, "potassium": 300, "phosphorus": 120, "calcium": 20, "iron": 0.8,
         "zinc": 0.9, "vit_b12": 0.4, "folate": 20, "purine": 80, "fluid": 190},
        4.2, LUNCH_DINNER,
        {"pureed": "去骨去玉米芯，整体打泥过筛"},
        risks=("bones", "mixed"),
        flags={"pork": True},
    ),
    _dish(
        12, "葱花蛋花汤", "汤羹", "清淡 鲜香 蛋香", "鸡蛋 香油 葱 盐", "鸡蛋 芝麻",
        "regular", ("regular", "soft", "liquid"),
        {"grams": 200, "kcal": 57, "protein": 4, "fat": 3, "carbs": 3.5, "fiber": 0.2,
         "sodium": 175, "potassium": 80, "phosphorus": 60, "calcium": 30, "iron": 0.4,
         "vit_a": 40, "vit_d": 0.6, "vit_b12": 0.3, "folate": 12, "purine": 15, "fluid": 190},
        1.9, ALL_MEALS,
        {"soft": "蛋花打散，汤温稍降", "liquid": "过滤蛋花，仅保留顺滑清汤"},
        ("mixed",), {"regular": ("mixed",), "soft": ("mixed",), "liquid": ()},
        {"egg": True, "sesame": True, "vegetarian": True},
    ),
    _dish(
        13, "番茄牛肉汤", "汤羹", "酸甜 炖煮 牛肉", "番茄 牛肉 洋葱 姜 盐", "",
        "regular", ("regular", "soft", "pureed"),
        {"grams": 210, "kcal": 117, "protein": 10, "fat": 5, "carbs": 8, "fiber": 1.8,
         "sodium": 230, "potassium": 380, "phosphorus": 150, "calcium": 30, "iron": 1.8,
         "zinc": 2.0, "vit_a": 70, "vit_c": 16, "vit_b12": 1.0, "folate": 22,
         "purine": 100, "fluid": 180},
        4.6, LUNCH_DINNER,
        {"soft": "牛肉炖烂切小丁", "pureed": "整体打泥过筛"},
        ("mixed",), {"regular": ("mixed",), "soft": (), "pureed": ()},
        {"beef": True},
    ),
    _dish(
        14, "香米饭", "主食", "清淡 米饭", "大米 水", "",
        "regular", ("regular", "soft"),
        {"grams": 150, "kcal": 174, "protein": 3.9, "fat": 0.4, "carbs": 38.7, "fiber": 0.6,
         "sodium": 3, "potassium": 55, "phosphorus": 45, "calcium": 10, "iron": 0.4,
         "zinc": 0.5, "folate": 8, "gi": 72, "purine": 15, "sugar": 0.1},
        1.2, ALL_MEALS,
        {"soft": "增加水量煮成软饭"},
        flags={"vegetarian": True, "vegan": True},
    ),
    _dish(
        15, "番茄鸡蛋面", "主食", "酸甜 面食 家常", "挂面 番茄 鸡蛋 葱 盐", "小麦 鸡蛋",
        "regular", ("regular", "soft", "minced"),
        {"grams": 260, "kcal": 248, "protein": 11, "fat": 6, "carbs": 37.5, "fiber": 2.0,
         "sodium": 354, "potassium": 300, "phosphorus": 140, "calcium": 40, "iron": 1.4,
         "vit_a": 60, "vit_c": 14, "vit_d": 0.7, "vit_b12": 0.5, "folate": 30,
         "gi": 58, "purine": 30, "sugar": 4},
        3.8, ALL_MEALS,
        {"soft": "面条煮软剪短，汤宽", "minced": "面条与配料切碎，汤汁浸润"},
        flags={"egg": True, "gluten": True, "vegetarian": True},
    ),
    _dish(
        16, "扬州炒饭", "主食", "米饭 鲜香 蛋香", "大米 鸡蛋 虾仁 胡萝卜 豌豆 火腿 植物油 盐",
        "鸡蛋 虾蟹 大豆 小麦",
        "regular", ("regular", "soft"),
        {"grams": 180, "kcal": 284, "protein": 11, "fat": 8, "carbs": 42, "fiber": 1.5,
         "sodium": 339, "potassium": 220, "phosphorus": 150, "calcium": 35, "iron": 1.2,
         "zinc": 1.0, "vit_a": 80, "vit_c": 8, "vit_d": 0.8, "vit_b12": 0.8,
         "folate": 20, "gi": 70, "purine": 70, "sugar": 2},
        4.5, LUNCH_DINNER,
        {"soft": "米饭煮软，配料切细"},
        flags={"egg": True, "shellfish": True, "pork": True, "soy": True, "gluten": True},
    ),
    _dish(
        17, "银耳莲子粥", "主食", "清甜 软糯 炖煮 粥品", "银耳 莲子 大米 红枣 水", "",
        "soft", ("soft", "pureed", "liquid"),
        {"grams": 220, "kcal": 137, "protein": 3, "fat": 1, "carbs": 29, "fiber": 2.2,
         "sodium": 8, "potassium": 180, "phosphorus": 50, "calcium": 20, "iron": 0.6,
         "vit_c": 2, "folate": 10, "gi": 62, "purine": 10, "sugar": 8, "fluid": 180},
        2.8, ALL_MEALS,
        {"pureed": "银耳打碎过筛，保持均质", "liquid": "过滤成顺滑米汤"},
        flags={"vegetarian": True, "vegan": True},
    ),
    _dish(
        18, "鸡蛋羹", "主菜", "清蒸 蛋香 软糯", "鸡蛋 水 盐 香油", "鸡蛋 芝麻",
        "soft", ("soft", "minced", "pureed"),
        {"grams": 120, "kcal": 97, "protein": 7, "fat": 7, "carbs": 1.5, "fiber": 0,
         "sodium": 154, "potassium": 90, "phosphorus": 80, "calcium": 30, "iron": 0.7,
         "vit_a": 90, "vit_d": 1.1, "vit_b12": 0.6, "folate": 15, "purine": 5},
        2.2, ALL_MEALS,
        {"minced": "蒸老一点后压碎", "pureed": "蒸熟打泥过筛"},
        flags={"egg": True, "sesame": True, "vegetarian": True},
    ),
    _dish(
        19, "牛奶面包", "主食", "清甜 面食 奶香", "小麦粉 牛奶 黄油 鸡蛋 酵母 糖",
        "小麦 牛奶 鸡蛋",
        "regular", ("regular", "soft"),
        {"grams": 85, "kcal": 232, "protein": 7, "fat": 6, "carbs": 37.5, "fiber": 1.2,
         "sodium": 235, "potassium": 110, "phosphorus": 90, "calcium": 80, "iron": 0.6,
         "vit_d": 0.6, "vit_b12": 0.3, "folate": 20, "gi": 75, "sugar": 12, "purine": 10},
        2.6, BREAKFAST,
        {"soft": "面包去边，用温牛奶浸软"},
        ("sticky",), {"regular": ("sticky",), "soft": ("sticky",)},
        {"gluten": True, "dairy": True, "egg": True, "vegetarian": True},
    ),
    _dish(
        20, "皮蛋瘦肉粥", "主食", "鲜香 家常 粥品", "大米 皮蛋 猪瘦肉 姜 葱 盐", "鸡蛋",
        "soft", ("soft", "minced", "pureed"),
        {"grams": 230, "kcal": 156, "protein": 8, "fat": 4, "carbs": 22, "fiber": 0.6,
         "sodium": 238, "potassium": 120, "phosphorus": 80, "calcium": 20, "iron": 0.7,
         "vit_b12": 0.4, "folate": 6, "gi": 65, "purine": 45},
        3.2, BREAKFAST,
        {"minced": "皮蛋与瘦肉切细碎", "pureed": "整体打泥过筛"},
        flags={"egg": True, "pork": True},
    ),
    _dish(
        21, "红烧豆腐", "主菜", "家常 豆香 软糯", "豆腐 生抽 姜 葱 植物油 盐", "大豆 小麦",
        "soft", ("soft", "minced", "pureed"),
        {"grams": 145, "kcal": 159, "protein": 12, "fat": 9, "carbs": 7.5, "fiber": 1.5,
         "sodium": 283, "potassium": 220, "phosphorus": 120, "calcium": 160, "iron": 1.8,
         "zinc": 1.0, "folate": 25, "gi": 15, "purine": 65},
        3.3, LUNCH_DINNER,
        {"minced": "豆腐压碎与汤汁拌匀", "pureed": "豆腐打泥过筛"},
        flags={"soy": True, "gluten": True, "vegetarian": True, "vegan": True},
    ),
    _dish(
        22, "虾仁滑蛋", "主菜", "鲜香 蛋香 鱼鲜", "虾仁 鸡蛋 葱 植物油 盐", "鸡蛋 虾蟹",
        "regular", ("regular", "soft", "minced"),
        {"grams": 140, "kcal": 173, "protein": 19, "fat": 9, "carbs": 4, "fiber": 0.2,
         "sodium": 286, "potassium": 260, "phosphorus": 210, "calcium": 70, "iron": 1.0,
         "zinc": 1.4, "vit_a": 80, "vit_d": 1.0, "vit_b12": 1.0, "folate": 20,
         "purine": 120},
        7.6, LUNCH_DINNER,
        {"soft": "虾仁切小丁，与嫩蛋同炒", "minced": "虾仁剁碎后与蛋拌匀"},
        ("shellfish",), {"regular": ("shellfish",), "soft": (), "minced": ()},
        {"shellfish": True, "egg": True},
    ),
    _dish(
        23, "南瓜粥", "主食", "清甜 软糯 粥品", "南瓜 大米 水", "",
        "soft", ("soft", "pureed", "liquid"),
        {"grams": 220, "kcal": 119, "protein": 3, "fat": 0.6, "carbs": 25.5, "fiber": 1.6,
         "sodium": 7, "potassium": 250, "phosphorus": 35, "calcium": 20, "iron": 0.5,
         "vit_a": 350, "vit_c": 8, "folate": 15, "gi": 68, "sugar": 6, "fluid": 180},
        1.9, BREAKFAST,
        {"pureed": "南瓜与米打泥过筛", "liquid": "过滤成顺滑南瓜米汤"},
        flags={"vegetarian": True, "vegan": True},
    ),
    _dish(
        24, "西洋菜排骨汤", "汤羹", "清淡 炖煮", "西洋菜 猪排骨 生姜 葱 盐", "",
        "regular", ("regular", "pureed"),
        {"grams": 220, "kcal": 106, "protein": 9, "fat": 6, "carbs": 4, "fiber": 1.5,
         "sodium": 218, "potassium": 330, "phosphorus": 100, "calcium": 90, "iron": 1.0,
         "vit_a": 200, "vit_c": 30, "folate": 45, "purine": 90, "fluid": 180},
        4.5, LUNCH_DINNER,
        {"pureed": "去骨后整体打泥过筛"},
        ("bones", "mixed"), {"regular": ("bones", "mixed"), "pureed": ()},
        {"pork": True},
    ),
    _dish(
        25, "红烧肉", "主菜", "浓香 家常 炖煮 软糯", "五花肉 生抽 老抽 冰糖 姜 葱 料酒", "大豆 小麦",
        "regular", ("regular", "soft", "minced", "pureed"),
        {"grams": 140, "kcal": 338, "protein": 14, "fat": 30, "carbs": 6, "fiber": 0.2,
         "sodium": 426, "potassium": 230, "phosphorus": 140, "calcium": 15, "iron": 1.4,
         "zinc": 1.8, "vit_b12": 0.8, "folate": 4, "purine": 120, "sugar": 6},
        8.8, LUNCH_DINNER,
        {"soft": "炖至酥烂，切小块并撇去浮油", "minced": "去肥油后剁碎，拌入少量肉汁",
         "pureed": "去肥油打泥过筛"},
        flags={"pork": True, "gluten": True, "soy": True},
        diet_overrides={"low_fat": "avoid"},
    ),
    _dish(
        26, "鲜肉小馄饨", "主食", "鲜香 面食 家常", "小麦粉 猪肉末 鸡蛋 葱 姜 生抽 盐",
        "小麦 鸡蛋 大豆",
        "regular", ("regular", "soft", "minced"),
        {"grams": 240, "kcal": 286, "protein": 13, "fat": 9, "carbs": 38, "fiber": 1.2,
         "sodium": 468, "potassium": 240, "phosphorus": 150, "calcium": 30, "iron": 1.2,
         "zinc": 1.1, "vit_b12": 0.5, "folate": 18, "gi": 55, "purine": 80, "fluid": 160},
        4.9, ALL_MEALS,
        {"soft": "馄饨煮软，汤宽少盐", "minced": "馄饨剪碎，汤汁浸润"},
        flags={"pork": True, "egg": True, "gluten": True, "soy": True},
        diet_overrides={"low_salt": "caution"},
    ),
    _dish(
        27, "山药炖鸡", "主菜", "清淡 炖煮 禽肉 软糯", "鸡腿肉 山药 枸杞 姜 葱 盐", "",
        "soft", ("soft", "minced", "pureed"),
        {"grams": 180, "kcal": 196, "protein": 20, "fat": 9, "carbs": 9, "fiber": 1.0,
         "sodium": 228, "potassium": 420, "phosphorus": 190, "calcium": 25, "iron": 1.3,
         "zinc": 1.7, "vit_b12": 0.7, "folate": 10, "purine": 110},
        6.4, LUNCH_DINNER,
        {"soft": "去骨后炖至酥烂", "minced": "去骨鸡肉与山药剁碎", "pureed": "去骨后整体打泥过筛"},
        ("bones",), {"soft": (), "minced": (), "pureed": ()},
        {"poultry": True},
    ),
    _dish(
        28, "红枣小米粥", "主食", "清甜 软糯 粥品", "小米 红枣 大米 水", "",
        "soft", ("soft", "pureed", "liquid"),
        {"grams": 230, "kcal": 142, "protein": 3.6, "fat": 0.8, "carbs": 31, "fiber": 2.0,
         "sodium": 6, "potassium": 190, "phosphorus": 55, "calcium": 18, "iron": 0.9,
         "folate": 12, "gi": 60, "sugar": 8, "fluid": 180},
        2.0, BREAKFAST,
        {"pureed": "小米与红枣打泥过筛", "liquid": "过滤成顺滑米汤"},
        flags={"vegetarian": True, "vegan": True},
    ),
    _dish(
        29, "清蒸鳕鱼", "主菜", "清淡 鲜香 清蒸 鱼鲜", "鳕鱼 姜 葱 蒸鱼豉油 植物油", "鱼类 大豆 小麦",
        "regular", ("regular", "soft", "minced", "pureed"),
        {"grams": 150, "kcal": 168, "protein": 24, "fat": 7, "carbs": 1.2, "fiber": 0,
         "sodium": 288, "potassium": 340, "phosphorus": 230, "calcium": 50, "iron": 0.9,
         "zinc": 0.7, "vit_a": 15, "vit_d": 12.5, "vit_b12": 3.2, "folate": 10,
         "purine": 105, "fluid": 25},
        10.5, ALL_MEALS,
        {"soft": "去刺蒸软，淋少盐豉油", "minced": "去刺剁碎拌汁", "pureed": "去刺打泥过筛"},
        ("bones",), {"regular": ("bones",), "soft": (), "minced": (), "pureed": ()},
        {"fish": True, "gluten": True, "soy": True},
    ),
]

CATALOG: dict[int, dict[str, Any]] = {dish["id"]: dish for dish in DISHES}
DISH_BY_NAME = {dish["name"]: dish for dish in DISHES}
CATALOG_VERSION = "2026.12-catalog-29"

# Foods rich in a given nutrient. Used by the fuzzy nutrition translator.
NUTRIENTS: dict[str, dict[str, Any]] = {
    "protein": {"label": "蛋白质", "unit": "g", "field": "protein", "target": "per_kg_1.1"},
    "fiber": {"label": "膳食纤维", "unit": "g", "field": "fiber", "target": 25},
    "calcium": {"label": "钙", "unit": "mg", "field": "calcium", "target": 1000},
    "iron": {"label": "铁", "unit": "mg", "field": "iron", "target": 12},
    "vit_c": {"label": "维生素C", "unit": "mg", "field": "vit_c", "target": 100},
    "vit_d": {"label": "维生素D", "unit": "μg", "field": "vit_d", "target": 15},
    "vit_b12": {"label": "维生素B12", "unit": "μg", "field": "vit_b12", "target": 2.4},
    "folate": {"label": "叶酸", "unit": "μg", "field": "folate", "target": 400},
    "potassium": {"label": "钾", "unit": "mg", "field": "potassium", "target": 2000},
    "zinc": {"label": "锌", "unit": "mg", "field": "zinc", "target": 10},
    "vit_a": {"label": "维生素A", "unit": "μgRAE", "field": "vit_a", "target": 800},
}

NUTRIENT_LABELS = {key: value["label"] for key, value in NUTRIENTS.items()}


def dish_nutrient(dish: dict[str, Any], nutrient: str, texture: str | None = None) -> float:
    """Return per-serving nutrient amount; texture modifications keep the food."""
    return float(dish.get(NUTRIENTS[nutrient]["field"], 0))


def target_nutrition(resident: dict[str, Any]) -> dict[str, float]:
    """Individualised demo targets. Not a clinical prescription."""
    weight = float(resident.get("weight") or 60)
    age = int(resident.get("age") or 75)
    kcal = min(2300, max(1500, 27 * weight))
    protein = min(95, max(50, 1.1 * weight))
    renal = "renal" in resident.get("diet_orders", [])
    return {
        "kcal": round(kcal),
        "protein": round(protein, 1),
        "fat": round(kcal * 0.25 / 9, 1),
        "carbs": round(kcal * 0.50 / 4, 1),
        "fiber": 25 if not renal else 20,
        "sodium": 2000 if "low_salt" in resident.get("diet_orders", []) else 2400,
        "potassium": 2000 if renal else 2600,
        "phosphorus": 800 if renal else 1000,
        "calcium": 1000 if age >= 70 else 800,
        "iron": 12,
        "zinc": 10,
        "vit_a": 800,
        "vit_c": 100,
        "vit_d": 15,
        "vit_b12": 2.4,
        "folate": 400,
        "fluid": 1500,
    }
