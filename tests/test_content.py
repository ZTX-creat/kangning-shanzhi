"""Tests for the HealthGuard-inspired content hub (no medication lookup)."""
from __future__ import annotations

from pathlib import Path
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app import create_app

ROOT = Path(__file__).resolve().parents[1]
TMP = ROOT / ".tmp"
TMP.mkdir(exist_ok=True)


class ContentApiTests(unittest.TestCase):
    def setUp(self):
        folder = TMP / f"content-{uuid4().hex}"
        folder.mkdir(parents=True, exist_ok=True)
        self.db = folder / "test.sqlite3"
        self.client = self.enterContext(TestClient(create_app(self.db)))
        self.base = self.state()
        self.day = self.base["date"]

    def state(self, role="elder", resident=1, meal="lunch", date=None):
        params = {"role": role, "resident": resident, "meal": meal}
        if date or getattr(self, "day", None):
            params["date"] = date or self.day
        response = self.client.get("/api/state", params=params)
        self.assertEqual(response.status_code, 200, response.text[:600])
        return response.json()

    def get(self, path, code=200, **params):
        response = self.client.get("/api/" + path, params=params)
        self.assertEqual(response.status_code, code, response.text[:800])
        return response.json()

    def post(self, path, role="elder", resident=1, code=200, **payload):
        response = self.client.post("/api/" + path, json={
            "role": role, "resident": resident, **payload,
        })
        self.assertEqual(response.status_code, code, response.text[:800])
        return response.json()

    def article(self, article_id, role="elder", resident=1, code=200):
        return self.get(f"content/article/{article_id}", code, role=role, resident=resident)

    def test_visibility_by_role_and_status(self):
        elder = self.state("elder")
        care = self.state("care")
        kitchen = self.state("kitchen")
        dietitian = self.state("dietitian")
        admin = self.state("admin")

        self.assertEqual(len(elder["content"]["knowledge"]), 15)
        self.assertEqual({item["status"] for item in elder["content"]["knowledge"]}, {"published"})
        self.assertEqual(len(care["content"]["knowledge"]), 15)
        self.assertEqual(kitchen["content"]["knowledge"], [])
        self.assertEqual({item["status"] for item in dietitian["content"]["knowledge"]},
                         {"published", "draft", "expired"})
        self.assertEqual(len(admin["content"]["knowledge"]), 17)
        self.assertEqual(len(admin["content"]["sources"]), 5)
        self.assertEqual(dietitian["content"]["sources"], [])

        self.article(4, "elder")
        self.article(4, "family")
        self.article(4, "care")
        self.article(15, "elder", code=404)       # draft hidden from residents
        self.article(15, "care", code=404)
        self.article(15, "dietitian")              # staff can preview drafts
        self.article(16, "elder", code=404)        # expired hidden
        self.article(16, "admin")
        self.article(4, "kitchen", code=404)

    def test_article_detail_source_and_no_medication_data(self):
        detail = self.article(4)
        self.assertIn("blocks", detail)
        self.assertGreater(len(detail["blocks"]), 3)
        self.assertEqual(detail["source_detail"]["id"], "nhc")
        self.assertTrue(detail["source_detail"]["name"])
        self.assertIn("video", detail)
        self.assertIn("related_dishes", detail)
        self.assertIn("disclaimer", detail)
        self.assertNotIn("medications", detail)
        self.assertNotIn("interactions", detail)
        self.assertNotIn("barcode", detail)

    def test_recipe_detail_safety_and_kitchen_scope(self):
        recipe = self.get("content/recipe/19", role="care", resident=8)
        self.assertIn(recipe["safety"]["status"], {"allowed", "modified", "quota", "excluded"})
        self.assertIn("steps", recipe)
        self.assertIn("texture_variants", recipe)
        self.assertIn("disclaimer", recipe)
        self.assertNotIn("medications", recipe)

        kitchen = self.get("content/recipe/19", role="kitchen", resident=1)
        self.assertNotIn("safety", kitchen)
        self.assertIn("steps", kitchen)

        family = self.get("content/recipe/1", role="family", resident=1)
        self.assertIn("safety", family)

    def test_favorites_history_and_assignment_read(self):
        before = self.state("elder")["content"]
        self.assertTrue(before["favorites"])
        self.assertTrue(before["assignments"])

        self.post("content/favorite", kind="article", content_id="2", active=True)
        after = self.state("elder")["content"]
        self.assertIn(("article", "2"), {(item["kind"], item["content_id"]) for item in after["favorites"]})
        self.assertTrue(self.article(2)["favorite"])

        self.post("content/view", kind="article", content_id="2", action="read")
        history = self.state("elder")["content"]["history"]
        self.assertTrue(any(item["content_id"] == "2" for item in history))

        # Article 1 was seeded as assigned to resident 1; viewing marks it read.
        self.post("content/view", kind="article", content_id="1", action="read")
        assignments = self.state("elder")["content"]["assignments"]
        article_one = next(item for item in assignments if item["content_id"] == "1")
        self.assertEqual(article_one["status"], "read")

        self.post("content/favorite", kind="article", content_id="2", active=False)
        self.assertNotIn(("article", "2"), {(item["kind"], item["content_id"])
                                           for item in self.state("elder")["content"]["favorites"]})

    def test_care_assigns_and_review_publishes_draft(self):
        self.post("content/assign", role="care", resident=3,
                  kind="article", content_id="2", note="近期咀嚼评估偏弱")
        care = self.state("care", 3)["content"]
        assigned = next(item for item in care["assignments"] if item["content_id"] == "2")
        self.assertEqual(assigned["status"], "assigned")

        self.post("content/assign", role="care", resident=3,
                  kind="article", content_id="15", code=422)  # draft cannot be assigned

        self.post("content/article/15/review", role="care", resident=1,
                  status="published", code=403)
        review = self.post("content/article/15/review", role="dietitian", resident=1,
                           status="published")
        self.assertEqual(review["article"]["status"], "published")
        self.article(15, "elder")  # now visible
        self.post("content/article/15/review", role="admin", resident=1, status="expired")
        self.article(15, "elder", code=404)

    def test_kitchen_and_review_permissions(self):
        self.post("content/favorite", role="kitchen", kind="article", content_id="2", active=True,
                  code=403)
        self.post("content/assign", role="kitchen", kind="article", content_id="2",
                  code=403)
        self.post("content/view", role="kitchen", kind="article", content_id="2", code=403)
        self.post("content/article/4/review", role="care", resident=1,
                  status="published", code=403)

    def test_expired_article_can_be_reviewed_back_to_published(self):
        self.article(16, "elder", code=404)
        reviewed = self.post("content/article/16/review", role="admin", resident=1,
                             status="published")
        self.assertEqual(reviewed["article"]["status"], "published")
        detail = self.article(16, "elder")
        self.assertGreater(detail["expires_at"][:10], self.base["today"])

    def test_content_search_scope(self):
        result = self.get("content/search", role="elder", resident=1, q="软食", date=self.day)
        self.assertTrue(result["articles"])
        self.assertTrue(result["recipes"])
        self.assertNotIn("medications", result)
        kitchen = self.get("content/search", role="kitchen", resident=1, q="软食", date=self.day)
        self.assertEqual(kitchen["articles"], [])
        self.assertEqual(kitchen["recipes"], [])
        self.assertEqual(kitchen["videos"], [])
