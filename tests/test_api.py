"""End-to-end API tests for the safety-first care coordination demo."""
from __future__ import annotations

from pathlib import Path
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.domain import CATALOG, now

ROOT = Path(__file__).resolve().parents[1]
TMP = ROOT / ".tmp"
TMP.mkdir(exist_ok=True)


class CareApiTests(unittest.TestCase):
    def setUp(self):
        # Avoid TemporaryDirectory: its Windows cleanup calls chmod on files that
        # the confined DSH sandbox may not own. The workspace .tmp folder is fine.
        folder = TMP / f"api-{uuid4().hex}"
        folder.mkdir(parents=True, exist_ok=True)
        self.db = folder / "test.sqlite3"
        self.client = self.enterContext(TestClient(create_app(self.db)))
        self.base = self.state()
        self.day = self.base["date"]
        self.today = self.base["today"]

    def state(self, role="elder", resident=1, date=None, meal="lunch"):
        params = {"role": role, "resident": resident, "meal": meal}
        if date:
            params["date"] = date
        response = self.client.get("/api/state", params=params)
        self.assertEqual(response.status_code, 200, response.text[:500])
        return response.json()

    def post(self, path, role="elder", resident=1, code=200, **payload):
        response = self.client.post("/api/" + path, json={
            "role": role, "resident": resident, **payload,
        })
        self.assertEqual(response.status_code, code, response.text[:800])
        if code == 200:
            payload = response.json()
            if isinstance(payload, dict) and "ok" in payload:
                self.assertTrue(payload["ok"], response.text[:400])
        return response.json()

    def raw(self, path, body):
        return self.client.post("/api/" + path, json=body)

    def advance(self, order_id, statuses=("cooking", "ready", "delivered")):
        for status in statuses:
            self.post(f"orders/{order_id}/advance", role="kitchen", status=status)

    def test_state_scoping_and_zero_safety_violations(self):
        elder = self.state()
        self.assertEqual(elder["resident"]["name"], "王秀兰")
        self.assertEqual(len(elder["residents"]), 13)
        self.assertNotIn("meds", elder["residents"][1])
        self.assertNotIn("allergies", elder["residents"][1])
        self.assertEqual({order["resident"] for order in elder["orders"]}, {1})
        self.assertTrue(elder["menu"]["dishes"])
        self.assertTrue(all("my" in dish for dish in elder["menu"]["dishes"]))
        safe_ids = {dish["id"] for dish in elder["ranked"]}
        excluded_ids = {item["dish"]["id"] for item in elder["excluded"]}
        self.assertFalse(safe_ids & excluded_ids)
        for row in elder["ranked"]:
            self.assertIn(row["evaluation"]["status"], {"allowed", "modified"})
            self.assertIn(row["id"], elder["menu"]["items"])
        self.assertEqual(elder["model"]["safety_violations"], 0)
        self.assertIsNone(elder["alerts"])
        self.assertEqual(elder["kpis"], None)

        kitchen = self.state("kitchen")
        self.assertEqual(kitchen["ranked"], [])
        self.assertIsNone(kitchen["model"])
        self.assertEqual(kitchen["feedback"], [])
        self.assertIsNone(kitchen["alerts"])
        self.assertNotIn("meds", kitchen["residents"][0])
        self.assertIn("diet_orders", kitchen["residents"][0])
        self.assertTrue(kitchen["demand"]["by_type"])
        self.assertTrue(kitchen["labels"])
        self.assertEqual(kitchen["catalog"][0].get("purine"), None)

        care = self.state("care")
        self.assertIsNotNone(care["alerts"])
        self.assertGreater(care["alerts"]["total"], 0)
        self.assertTrue(care["kpis"])
        self.assertTrue(care["residents"][0].get("meds") is not None)
        self.assertTrue(care["menu"]["dishes"][0].get("my"))

        admin = self.state("admin")
        self.assertTrue(admin["audit"])
        self.assertIsNotNone(admin["experiment"])
        self.assertEqual(admin["experiment"]["safety"]["violations"], 0)
        self.assertTrue(admin["settings"]["model"])

        family = self.state("family")
        self.assertNotIn("meds", family["residents"][1])
        self.assertIn("family", family["resident"])

    @patch("backend.domain.now", return_value=now().replace(hour=10, minute=0, second=0, microsecond=0))
    def test_order_kitchen_feedback_and_assisted_confirmation(self, _fixed_now):
        booking = self.post("order", date=self.day, meal="lunch", items=[1, 7, 14], note="少盐")
        order_id = booking["id"]
        self.assertEqual(booking["status"], "confirmed")
        self.post("order", date=self.day, meal="lunch", items=[1, 7, 14, 21])
        self.assertEqual(self.state()["order"]["items"].__len__(), 4)
        for status in ("cooking", "ready", "delivered"):
            self.post(f"orders/{order_id}/advance", role="kitchen", status=status)
        self.post("feedback", order_id=order_id, dish=1, rating=1, intake=75, reason="味道不错")
        feedback = self.state()["feedback"]
        self.assertTrue(any(item["order_id"] == order_id and item["dish"] == 1 for item in feedback))
        self.assertIn("video_prompts", self.state())

        assisted = self.post("order", resident=2, date=self.day, meal="lunch",
                             items=[2, 7, 14])
        self.assertEqual(assisted["status"], "pending")
        self.post(f"orders/{assisted['id']}/confirm", role="care", resident=2)
        confirmed = self.state("care", resident=2)["order"]
        self.assertEqual(confirmed["status"], "confirmed")
        self.assertEqual(confirmed["source"], "care_confirm")

        self.post("order", role="family", resident=1, date=self.day, meal="lunch",
                  items=[1], code=403)
        self.post("order", resident=3, date=self.day, meal="breakfast", items=[18], code=403)
        self.post("order", date=self.day, meal="lunch", items=[25], resident=10, code=409)
        self.post("order", date=self.day, meal="lunch", items=[9999], code=409)
        self.post("order", date=self.day, meal="lunch", items=[1, 1], code=422)
        self.post("order", date=self.day, meal="lunch", items=[], code=422)

    def test_cutoff_adjustment_and_special_double_label(self):
        self.enterContext(patch("backend.domain.now", return_value=now().replace(hour=14, minute=0)))
        today_dinner = self.state("care", resident=2, date=self.today, meal="dinner")
        self.assertIn(today_dinner["phase"]["phase"], {"locked", "served"})
        order = today_dinner["order"]
        self.assertIsNotNone(order)
        self.post("order", date=self.today, meal="dinner", items=[1, 2, 14], code=409)
        adjustment = self.post("adjustment", role="care", resident=2,
                               order_id=order["id"], items=[1, 6, 14], reason="老人临时想吃鱼")
        self.assertTrue(adjustment["adjustment"]["impact"]["schedule"])
        self.post(f"adjustments/{adjustment['adjustment']['id']}/decide", role="kitchen",
                  resident=2, status="accepted", reply="可以调整，已换清蒸鱼")
        updated = self.state("care", resident=2, date=self.today, meal="dinner")["order"]
        self.assertEqual([item["dish"] for item in updated["items"]], [1, 6, 14])

        special = self.post("special", role="care", resident=4, date=self.day, meal="lunch",
                            diet="low_salt", texture="soft",
                            items=[{"dish": 1, "texture": "soft"},
                                   {"dish": 7, "texture": "soft"},
                                   {"dish": 14, "texture": "soft"}],
                            note="低盐软食")["special"]
        self.assertTrue(special["label"].startswith("SP"))
        self.post(f"specials/{special['id']}/advance", role="kitchen", resident=4, status="cooking")
        self.post(f"specials/{special['id']}/advance", role="kitchen", resident=4, status="ready")
        wrong = self.raw(f"specials/{special['id']}/check",
                         {"role": "kitchen", "resident": 4, "code": "WRONG"})
        self.assertEqual(wrong.status_code, 409)
        checked = self.raw(f"specials/{special['id']}/check",
                           {"role": "kitchen", "resident": 4, "code": special["label"]})
        self.assertEqual(checked.status_code, 200, checked.text[:400])
        self.assertTrue(checked.json()["special"]["checked"])
        self.post(f"specials/{special['id']}/advance", role="kitchen", resident=4, status="delivered")
        self.assertTrue(any(row["action"] == "特殊餐核对失败" for row in self.state("admin")["audit"]))
        self.post("special", role="care", resident=4, date=self.day, meal="lunch",
                  diet="low_salt", texture="soft",
                  items=[{"dish": 1, "texture": "soft"}], code=409)

    def test_search_three_tiers_and_nutrition_translation(self):
        nutrition = self.post("search", text="想补维生素", date=self.day, meal="lunch")
        self.assertEqual(nutrition["intent"], "nutrition")
        self.assertIn(nutrition["tier"], {2, 3})
        self.assertTrue(nutrition["matches"])
        self.assertTrue(nutrition["nutrition"]["nutrients"])
        self.assertIn("gaps", nutrition["nutrition"])
        self.assertEqual(nutrition["video"], "vitamin-in-meal")
        self.assertTrue(nutrition["one_liner"])
        self.assertNotIn("protein", nutrition["one_liner"])

        direct = self.post("search", text="想吃红烧肉", date=self.day, meal="lunch")
        self.assertEqual(direct["intent"], "dish")
        self.assertEqual(direct["tier"], 2)
        self.assertEqual(direct["matches"][0]["dish"]["name"], "红烧肉")
        self.assertEqual(direct["matches"][0]["evaluation"]["status"], "modified")

        taboo = self.post("search", resident=10, text="想吃红烧肉", date=self.day, meal="lunch")
        self.assertEqual(taboo["tier"], 2)
        self.assertEqual(taboo["matches"][0]["evaluation"]["status"], "excluded")
        self.assertTrue(taboo["alternatives"])
        self.assertTrue(all(alt["evaluation"]["status"] in {"allowed", "modified"}
                            for alt in taboo["alternatives"]))

        texture = self.post("search", resident=2, text="牙口不好想吃软一点的青菜",
                            date=self.day, meal="lunch")
        self.assertEqual(texture["intent"], "texture")
        self.assertEqual(texture["tier"], 2)
        self.assertTrue(texture["matches"])
        self.assertTrue(all(match["dish"]["name"] != "红烧肉" for match in texture["matches"]))

        unavailable = self.post("search", text="想吃饺子", date=self.day, meal="lunch")
        self.assertEqual(unavailable["tier"], 3)
        self.assertTrue(unavailable["request"])
        request = self.post("request", date=self.day, meal="lunch",
                            **{key: unavailable["request"][key] for key in
                               ("text", "desired", "category", "reason", "alternatives")},
                            source="search")["request"]
        reply = self.post(f"requests/{request['id']}/reply", role="kitchen", resident=1,
                          status="substituted", reply="明天没有饺子，周五安排；明天先给您馄饨。",
                          alternative_dish=26, alternative_date=self.day)
        self.assertEqual(reply["request"]["status"], "substituted")
        self.assertTrue(reply["request"]["alternative_dish_name"])

    @patch("backend.domain.now", return_value=now().replace(hour=10, minute=0, second=0, microsecond=0))
    def test_quota_requires_care_confirmation_and_family_review(self, _fixed_now):
        breakfast = self.state("care", resident=8, date=self.day, meal="breakfast")
        order = breakfast["order"]
        if order:
            self.post(f"orders/{order['id']}/cancel", role="care", resident=8)
        no_confirm = self.post("order", role="care", resident=8, date=self.day,
                               meal="breakfast", items=[19], code=409)
        self.assertIn("护理", no_confirm["detail"])
        booked = self.post("order", role="care", resident=8, date=self.day,
                           meal="breakfast", items=[19], quota_confirm=True)
        self.assertIn("diabetes", booked["order"]["quota_used"])
        self.assertEqual(self.state("care", resident=8, date=self.day,
                                    meal="breakfast")["quota_available"].get("diabetes", 0), 0)
        self.post("order", role="care", resident=8, date=self.day, meal="breakfast",
                  items=[19], quota_confirm=True, code=409)
        self.post("quota", role="care", resident=3, diet="low_salt", code=409)
        self.assertEqual(self.state("admin")["kpis"]["safety_violations"], 0)

        item = self.post("family-input", role="family", resident=1, text="妈妈爱吃软烂的鱼",
                         tags=["清淡"])["item"]
        reviewed = self.post(f"family-input/{item['id']}/review", role="care", resident=1,
                             status="accepted")
        self.assertEqual(reviewed["item"]["status"], "accepted")
        self.assertIn("清淡", self.state()["resident"]["preferences"])

    def test_menu_preview_publish_override_and_profile_safety_cancel(self):
        current = self.state("dietitian")["menu"]["items"]
        preview = self.post("menu/preview", role="dietitian", resident=1,
                            date=self.day, meal="lunch", items=current)
        self.assertTrue(preview["token"])
        self.assertFalse([warning for warning in preview["warnings"] if warning["level"] == "high"])
        self.post("menu/publish", role="dietitian", resident=1, date=self.day, meal="lunch",
                  items=current, token="stale-token-value", acknowledge=True, code=409)
        published = self.post("menu/publish", role="dietitian", resident=1, date=self.day,
                              meal="lunch", items=current, token=preview["token"],
                              acknowledge=True)
        self.assertEqual(published["menu"]["status"], "published")

        risky = self.post("menu/preview", role="dietitian", resident=1,
                          date=self.day, meal="lunch", items=[25])
        self.assertTrue([warning for warning in risky["warnings"] if warning["level"] == "high"])
        self.post("menu/publish", role="dietitian", resident=1, date=self.day, meal="lunch",
                  items=[25], token=risky["token"], acknowledge=False, code=409)
        self.post("menu/publish", role="dietitian", resident=1, date=self.day, meal="lunch",
                  items=[25], token=risky["token"], acknowledge=True,
                  override_reason="", code=422)
        self.post("menu/publish", role="dietitian", resident=1, date=self.day, meal="lunch",
                  items=[25], token=risky["token"], acknowledge=True,
                  override_reason="演示：单人菜单放行并记录审计")

        changed = self.post("profile", role="care", resident=5, tube_feeding=True,
                            swallowing=4)
        self.assertTrue(changed["resident"]["tube_feeding"])
        self.assertEqual(changed["resident"]["texture"], "nil")
        self.assertTrue(changed["cancelled"])
        self.assertEqual(self.state("care", resident=5)["ranked"], [])
        self.post("profile", role="care", resident=5, diet_orders=["unknown"], code=422)
        self.post("profile", role="kitchen", resident=5, notes="x", code=403)

    def test_video_events_outreach_and_permissions(self):
        prompts = self.state()["video_prompts"]
        self.assertTrue(prompts)
        video_id = prompts[0]["video"]["id"]
        self.post("video", video=video_id, action="complete", trigger="test")
        self.post("outreach", role="care", resident=1, date=self.day, meal="lunch",
                  status="contacted", note="老人说晚点再选")
        care = self.state("care", date=self.day, meal="lunch")
        row = next(row for unit in care["alerts"]["units"] for row in unit["rows"]
                   if row["resident"] == 1)
        self.assertTrue(row["outreach"])
        self.post("outreach", role="elder", date=self.day, meal="lunch",
                  status="contacted", code=403)
        self.post("settings", role="care", model={"ranker": "itemcf"}, code=403)
        self.post("settings", role="admin", model={"ranker": "itemcf", "min_events": 5})
        admin = self.state("admin")
        self.assertEqual(admin["settings"]["model"]["ranker"], "itemcf")
        self.assertEqual(admin["kpis"]["safety_violations"], 0)

        rule = self.post("rules", role="dietitian", kind="nutrition", from_dish=29,
                         to_dish=1, nutrient="protein", rationale="鱼类替代")["rule"]
        self.post(f"rules/{rule['id']}", role="dietitian", status="approved")
        self.assertTrue(any(item["id"] == rule["id"] and item["status"] == "approved"
                            for item in self.state("admin")["rules"]))
        note = self.post("notes", role="care", date=self.day, meal="lunch",
                         text="维生素D来源偏少")["note"]
        self.post(f"notes/{note['id']}/done", role="dietitian")

    def test_health_and_unknown_routes(self):
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["catalog"], len(CATALOG))
        self.assertEqual(self.client.get("/api/unknown").status_code, 404)
        credits = self.client.get("/credits/photos")
        self.assertEqual(credits.status_code, 200)
        self.assertIn("Wikimedia", credits.text)
        self.assertIn("howto", credits.text.lower())


if __name__ == "__main__":
    unittest.main()
