"""Deterministic tests for the safety-scoped collaborative ranking layer."""
from __future__ import annotations

from datetime import timedelta
import unittest

from backend import recommender
from backend.domain import CATALOG, SHANGHAI, now

CANDIDATES = [1, 2, 7, 10, 14, 15, 21, 29]
NOW = now()


def events(uid, dish_ids, days=5, kind="choose", weight=2.0, source="elder"):
    return [
        {"resident": uid, "dish": dish, "kind": kind, "weight": weight, "source": source,
         "created_at": (NOW - timedelta(days=days)).isoformat()}
        for dish in dish_ids
    ]


def resident(uid=1, capability="autonomous"):
    return {
        "id": uid, "name": f"长者{uid}", "nickname": f"长者{uid}", "capability": capability,
        "texture": "regular", "allergies": [], "diet_orders": [], "taboos": [],
        "chewing": 0, "swallowing": 0, "frailty": 0, "weight_loss": False,
        "preferences": ["清淡", "鲜香"], "bowel": "正常",
    }


def allowed_evals(ids=CANDIDATES):
    return {dish_id: {"dish": dish_id, "status": "allowed", "safe": True} for dish_id in ids}


def settings(**changes):
    base = {"enabled": True, "ranker": "hybrid", "min_events": 5}
    base.update(changes)
    return {"model": base}


class RecommenderTests(unittest.TestCase):
    def setUp(self):
        self.events = (
            events(1, [1, 2, 7, 14, 21]) +
            events(2, [1, 7, 10, 14, 15]) +
            events(3, [2, 7, 10, 21, 29])
        )

    def rank(self, **changes):
        kwargs = {
            "evaluations": allowed_evals(),
            "events": self.events,
            "feedback": [],
            "favorites": [],
            "rules": [],
            "settings": settings(**changes.pop("model", {})),
        }
        kwargs.update(changes)
        return recommender.rank(resident(), [CATALOG[dish_id] for dish_id in CANDIDATES], **kwargs)

    def test_hybrid_only_sorts_safe_candidates(self):
        result = self.rank()
        self.assertEqual(result["model"]["mode"], "hybrid")
        self.assertTrue(result["model"]["eligible"])
        self.assertEqual(result["model"]["safety_violations"], 0)
        self.assertEqual(len(result["ranked"]), len(CANDIDATES))
        self.assertTrue(all(row["evaluation"]["status"] in {"allowed", "modified"}
                            for row in result["ranked"]))
        self.assertTrue(any(row["contributions"]["itemcf"] > 0 for row in result["ranked"]))
        self.assertTrue(any(row["contributions"]["usercf"] > 0 for row in result["ranked"]))
        self.assertTrue(all(row["reason"] for row in result["ranked"]))

    def test_safety_boundary_drops_a_candidate_and_reports_violation(self):
        evaluations = allowed_evals()
        evaluations[1] = {"dish": 1, "status": "excluded", "safe": False,
                          "hard_reasons": [{"dimension": "allergy", "detail": "含过敏原", "hard": True}]}
        result = recommender.rank(
            resident(), [CATALOG[dish_id] for dish_id in CANDIDATES],
            evaluations=evaluations, events=self.events, settings=settings())
        self.assertEqual(result["model"]["safety_violations"], 1)
        self.assertNotIn(1, {row["id"] for row in result["ranked"]})

    def test_cold_start_and_proxy_do_not_use_collaboration(self):
        cold = recommender.rank(resident(9), [CATALOG[i] for i in CANDIDATES],
                                evaluations=allowed_evals(), events=self.events,
                                settings=settings())
        self.assertEqual(cold["model"]["mode"], "cold")
        self.assertTrue(cold["model"]["cold"])
        self.assertTrue(all(row["contributions"]["itemcf"] == 0 for row in cold["ranked"]))

        proxy = recommender.rank(resident(10, "proxy"), [CATALOG[i] for i in CANDIDATES],
                                 evaluations=allowed_evals(), events=self.events,
                                 settings=settings())
        self.assertEqual(proxy["model"]["mode"], "proxy")
        self.assertTrue(all(row["contributions"]["itemcf"] == 0 for row in proxy["ranked"]))
        assisted = recommender.rank(resident(11, "assisted"), [CATALOG[i] for i in CANDIDATES],
                                    evaluations=allowed_evals(), events=self.events,
                                    settings=settings())
        self.assertEqual(assisted["model"]["mode"], "assisted")

    def test_disabled_model_falls_back_to_rules(self):
        result = self.rank(model={"enabled": False})
        self.assertEqual(result["model"]["mode"], "disabled")
        self.assertFalse(result["model"]["eligible"])

    def test_switching_rankers_changes_contributions(self):
        itemcf = self.rank(model={"ranker": "itemcf"})
        usercf = self.rank(model={"ranker": "usercf"})
        popular = self.rank(model={"ranker": "popular"})
        self.assertTrue(any(row["contributions"]["itemcf"] > 0 for row in itemcf["ranked"]))
        self.assertTrue(all(row["contributions"]["usercf"] == 0 for row in itemcf["ranked"]))
        self.assertTrue(any(row["contributions"]["usercf"] > 0 for row in usercf["ranked"]))
        self.assertTrue(all(row["contributions"]["itemcf"] == 0 for row in usercf["ranked"]))
        self.assertTrue(any(row["contributions"]["popularity"] > 0 for row in popular["ranked"]))

    def test_negative_evidence_reduces_ranking_and_fatigue_is_explained(self):
        disliked = events(1, [21], days=1, kind="reject", weight=-6)
        tired = events(1, [21], days=1, kind="tired", weight=0.7)
        normal = self.rank()
        rejected = self.rank(events=self.events + disliked)
        self.assertLess(
            next(row["score"] for row in rejected["ranked"] if row["id"] == 21),
            next(row["score"] for row in normal["ranked"] if row["id"] == 21),
        )
        fatigued = self.rank(events=self.events + tired)
        self.assertLess(
            next(row["score"] for row in fatigued["ranked"] if row["id"] == 21),
            next(row["score"] for row in normal["ranked"] if row["id"] == 21),
        )

    def test_approved_rule_boosts_replacement(self):
        rules = [{"kind": "nutrition", "from": 21, "to": 1, "status": "approved",
                  "rationale": "同为低脂高蛋白菜品"}]
        with_rule = self.rank(rules=rules)
        row = next(item for item in with_rule["ranked"] if item["id"] == 1)
        self.assertGreater(row["contributions"]["rules"], 0)
        self.assertIn("替代", row["reason"])

    def test_empty_candidates_are_safe_and_explicit(self):
        result = recommender.rank(resident(), [], evaluations={}, events=self.events,
                                  settings=settings())
        self.assertEqual(result["ranked"], [])
        self.assertEqual(result["model"]["mode"], "empty")
        self.assertEqual(result["model"]["safety_violations"], 0)


if __name__ == "__main__":
    unittest.main()
