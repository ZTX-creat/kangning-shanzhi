"""Preserve existing order IDs and add missing Shanzhi home recipes once."""
from sqlalchemy import select
from ..domain import DISHES
from .models import Dish, DishNutrition, DishAllergen
from .supplier_models import SupplierProduct
from .dining_models import DiningMigration
from .nutrition_models import KnowledgeContent

ALLERGEN = {"小麦":"gluten","鸡蛋":"egg","大豆":"soybean","芝麻":"sesame",
            "牛奶":"milk","鱼类":"fish","虾蟹":"crustacean"}


def import_recipes(db):
    key = "shanzhi-recipes-v1"
    if db.get(DiningMigration, key):
        return
    for lesson in ("lesson-plan", "lesson-record"):
        content = db.get(KnowledgeContent, lesson)
        if content and content.source == "颐膳使用课堂":
            content.source = "膳知小课堂"
    names = set(db.scalars(select(Dish.name).where(~Dish.id.in_(select(SupplierProduct.dish_id)))))
    for d in DISHES:
        if d["name"] in names:
            continue
        category = {"汤羹":"soup","主食":"staple"}.get(d["category"],"meat")
        if "粥" in d["name"]:
            category = "porridge"
        elif d["name"] == "白灼菜心":
            category = "vegetable"
        elif d["name"] in ("菠菜炒鸡蛋","鸡蛋羹","虾仁滑蛋"):
            category = "egg"
        elif d["name"] == "红烧豆腐":
            category = "bean"
        dish = Dish(name=d["name"], code=f"sz-{d['id']}", category=category,
                    image_url=d["image"], description="、".join(d["ingredients"]),
                    texture_level={"regular":7,"soft":6,"minced":5,"pureed":4,"liquid":3}.get(d["texture"]),
                    allergen_checked=False)
        dish.allergens = [DishAllergen(allergen_code=ALLERGEN[a], source="catalog") for a in d["allergens"]]
        dish.nutrition = DishNutrition(serving_size_g=d["grams"], energy_kcal=d["kcal"],
            protein_g=d["protein"], fat_g=d["fat"], carb_g=d["carbs"], sugar_g=d["sugar"],
            sodium_mg=d["sodium"], potassium_mg=d["potassium"], purine_mg=d["purine"],
            calcium_mg=d["calcium"], fiber_g=d["fiber"], is_estimated=True, data_source="catalog")
        db.add(dish)
    db.add(DiningMigration(name=key))
    db.commit()
