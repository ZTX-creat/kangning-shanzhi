"""Unit tests for the hard-constraint filter, menu audit and nutrition translation."""
from __future__ import annotations

import unittest

from backend import safety
from backend.domain import CATALOG, NUTRIENTS


def person(**changes):
    base = {
        "id": 1, "nickname": "测试长者", "name": "测试长者", "room": "201-1",
        "care_unit": "颐养一区", "capability": "autonomous", "texture": "regular",
        "allergies": [], "diet_orders": [], "taboos": [], "chewing": 0,
        "swallowing": 0, "digestion": 0, "frailty": 0, "severity": 0,
        "tube_feeding": False, "preferences": [],
    }
    base.update(changes)
    return base


class SafetyFilterTests(unittest.TestCase):
    def test_missing_data_fails_closed(self):
        self.assertEqual(safety.evaluate_dish({"texture": "regular"}, CATALOG[1])["status"], "excluded")
        incomplete = {key: value for key, value in CATALOG[1].items() if key != "allergens"}
        result = safety.evaluate_dish(person(), incomplete)
        self.assertEqual(result["status"], "excluded")
        self.assertTrue(result["hard_reasons"])
        self.assertIn("数据", result["hard_reasons"][0]["detail"])

    def test_allergen_is_always_hard(self):
        result = safety.evaluate_dish(person(allergies=["虾蟹"]), CATALOG[22])
        self.assertEqual(result["status"], "excluded")
        self.assertTrue(any("虾蟹" in reason["detail"] for reason in result["hard_reasons"]))

    def test_swallowing_and_chewing_choose_safer_texture(self):
        soft = person(texture="soft", swallowing=2, chewing=1)
        fish = safety.evaluate_dish(soft, CATALOG[1])
        self.assertIn(fish["status"], {"allowed", "modified"})
        self.assertEqual(fish["texture"], "soft")
        self.assertTrue(fish["modification"])
        soup = safety.evaluate_dish(soft, CATALOG[11])
        self.assertIn(soup["status"], {"allowed", "modified"})
        self.assertEqual(soup["texture"], "pureed")
        self.assertTrue(soup["modification"])

    def test_tube_and_special_order_exclude_every_oral_dish(self):
        tube = person(texture="nil", tube_feeding=True, swallowing=4)
        for dish in CATALOG.values():
            self.assertEqual(safety.evaluate_dish(tube, dish)["status"], "excluded")
        special = safety.evaluate_dish(person(), CATALOG[1], special_active=True)
        self.assertEqual(special["status"], "excluded")
        self.assertTrue(any("特殊餐" in reason["detail"] for reason in special["hard_reasons"]))

    def test_diabetes_quota_is_explicit_and_finite(self):
        resident = person(diet_orders=["diabetes"], texture="regular")
        blocked = safety.evaluate_dish(resident, CATALOG[19], quota_available={})
        self.assertEqual(blocked["status"], "excluded")
        self.assertTrue(any("配额" in reason["detail"] for reason in blocked["hard_reasons"]))
        available = safety.evaluate_dish(resident, CATALOG[19], quota_available={"diabetes": 1})
        self.assertEqual(available["status"], "quota")
        self.assertTrue(available["requires_quota"])
        self.assertEqual(available["quota_diet"], "diabetes")

    def test_low_salt_caution_is_soft_and_not_exclusion(self):
        resident = person(diet_orders=["low_salt"])
        result = safety.evaluate_dish(resident, CATALOG[1])
        self.assertEqual(result["status"], "modified")
        self.assertFalse(result["hard_reasons"])
        self.assertTrue(result["soft_reasons"])
        self.assertIsNone(result["modification"])

    def test_religious_and_ethical_taboos_are_hard(self):
        self.assertEqual(safety.evaluate_dish(person(taboos=["清真"]), CATALOG[25])["status"], "excluded")
        self.assertEqual(safety.evaluate_dish(person(taboos=["素食"]), CATALOG[2])["status"], "excluded")
        self.assertNotEqual(safety.evaluate_dish(person(taboos=["素食"]), CATALOG[21])["status"], "excluded")

    def test_menu_audit_reports_uncovered_and_tube_warnings(self):
        residents = [
            person(id=1, nickname="王奶奶", room="201-1"),
            person(id=2, nickname="马奶奶", room="206-2", taboos=["清真"], texture="soft"),
            person(id=3, nickname="刘爷爷", room="205-1", texture="nil", tube_feeding=True,
                   swallowing=4, diet_orders=["enteral"]),
        ]
        annotations = safety.menu_annotations(residents, [25], special_residents=set())
        codes = {warning["code"] for warning in annotations["warnings"]}
        self.assertIn("uncovered", codes)
        self.assertIn("tube_no_special", codes)
        self.assertEqual(annotations["coverage"]["oral"], 2)
        self.assertEqual(annotations["coverage"]["covered"], 1)
        safe = safety.menu_annotations(residents, [14, 21], special_residents={3})
        self.assertFalse([warning for warning in safe["warnings"] if warning["code"] == "uncovered"])

    def test_nutrition_gaps_and_translation_are_explainable(self):
        resident = person(age=78, sex="女", texture="soft", chewing=2, swallowing=1,
                          meds=["二甲双胍", "奥美拉唑"], outdoor_minutes=5,
                          bowel="便秘", weight_loss=True)
        gaps = safety.nutrition_gaps(resident, [])
        nutrients = {gap["nutrient"] for gap in gaps}
        self.assertIn("vit_b12", nutrients)
        self.assertIn("vit_d", nutrients)
        self.assertIn("fiber", nutrients)
        self.assertTrue(all(gap["evidence"] for gap in gaps))
        evals = safety.evaluate_menu(resident, [1, 2, 7, 14, 21, 29])
        translated = safety.translate_nutrition(
            resident, ["vit_d", "vit_b12", "fiber"], evals,
            meal_label="明天午餐", preferences=resident["preferences"], gaps=gaps)
        self.assertTrue(translated["matches"])
        self.assertTrue(translated["one_liner"])
        self.assertTrue(all("每份含" in match["reason"] for match in translated["matches"]))
        self.assertIn(translated["video"], {"vitamin-in-meal", "greens-for-teeth"})

    def test_search_returns_three_tiers(self):
        resident = person()
        menu = [1, 2, 7, 14, 21]
        direct = safety.assist_search(resident, "想吃米饭", meal="lunch",
                                      date_label="明天", menu_ids=menu)
        self.assertEqual(direct["tier"], 1)
        self.assertEqual(direct["matches"][0]["evaluation"]["status"], "allowed")
        missing = safety.assist_search(resident, "想吃饺子", meal="lunch",
                                       date_label="明天", menu_ids=menu)
        self.assertEqual(missing["tier"], 3)
        self.assertIsNotNone(missing["request"])
        nutrition = safety.assist_search(resident, "想补维生素", meal="lunch",
                                         date_label="明天", menu_ids=menu)
        self.assertEqual(nutrition["intent"], "nutrition")
        self.assertTrue(nutrition["matches"])

    def test_menu_suggestion_covers_oral_residents(self):
        residents = [
            person(id=1, nickname="王奶奶", room="201-1"),
            person(id=2, nickname="马奶奶", room="206-2", taboos=["清真"], texture="soft"),
            person(id=3, nickname="孙爷爷", room="203-1", taboos=["素食"], texture="soft",
                   allergies=["鱼类"], diet_orders=["renal"]),
        ]
        result = safety.suggest_menu(residents, meal="lunch")
        self.assertGreaterEqual(len(result["items"]), 5)
        self.assertFalse(result["annotations"]["coverage"]["uncovered"])
        self.assertTrue(all(item in CATALOG for item in result["items"]))

    def test_label_code_is_deterministic_and_readable(self):
        code = safety.label_code("2026-12-14", "lunch", 7, "diabetes", "soft")
        self.assertEqual(code, "SP261214L007DS")
        self.assertIn("L", code)


if __name__ == "__main__":
    unittest.main()
