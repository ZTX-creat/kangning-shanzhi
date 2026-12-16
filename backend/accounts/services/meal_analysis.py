from sqlalchemy import select
from ..models import Dish, ElderlyProfile, MealOrder, OrderStatus
from ..personal_models import PersonalFoodRecord, PersonalMealPlan
from .combos import check_combo
from .restrictions import check_dish, compile_for
from .serialize import nutrition_dict


FIELDS = ('energy_kcal', 'protein_g', 'fat_g', 'carb_g', 'sodium_mg')


def analyze(db, profile_id, day):
    health = db.get(ElderlyProfile, profile_id).health
    targets = {key: getattr(health, 'target_' + key, None)
               for key in ('energy_kcal', 'protein_g', 'sodium_mg')}
    rules = compile_for(db, profile_id)
    rows = []

    def summarize(source, meal, entries):
        totals = dict.fromkeys(FIELDS, 0.0)
        foods, warnings, dishes = [], [], []
        for dish, name, qty, nutrition in entries:
            foods.append(dict(name=name, qty=qty))
            if qty==0:
                continue
            if dish:
                dishes.append(dish)
                _, reasons = check_dish(rules, dish)
                warnings.extend(f'{name} · {reason}' for reason in reasons)
            for field in FIELDS:
                value = (nutrition or {}).get(field)
                if value is None:
                    totals[field] = None
                elif totals[field] is not None:
                    totals[field] += float(value) * qty
        warnings.extend(check_combo(dishes, meal))
        rows.append(dict(source=source, meal=meal, foods=foods, warnings=warnings,
                         totals={k: round(v, 2) if v is not None else None for k,v in totals.items()}))

    def entry(did, qty=1, name='未匹配菜品'):
        dish = db.get(Dish, did) if did else None
        return dish, dish.name if dish else name, qty, nutrition_dict(dish.nutrition) if dish else None

    for record in db.scalars(select(PersonalFoodRecord).filter_by(profile_id=profile_id, record_date=day)):
        summarize('actual', record.meal_type, [entry(i.get('dish_id'), i['servings'], i['name']) for i in record.items])
        rows[-1]['estimated']=record.note.startswith(('快速估算','按口述估算','图片或手动输入')) if record.note else False
    for order in db.scalars(select(MealOrder).filter_by(elder_id=profile_id, menu_date=day)
                            .where(MealOrder.status != OrderStatus.cancelled)):
        if order.items:
            summarize('order', order.meal_type.value,
                      [(i.dish, i.dish.name, i.qty, i.snapshot_nutrition) for i in order.items])
    for plan in db.scalars(select(PersonalMealPlan).filter_by(profile_id=profile_id, plan_date=day)):
        if plan.dish_ids:
            summarize('plan', plan.meal_type, [entry(i) for i in plan.dish_ids])
    return dict(targets=targets, rows=rows)
