"""Tests for controlled official-page import (A1, no general web search)."""
from __future__ import annotations

import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from backend import storage, web_import
from backend.app import create_app

ROOT = Path(__file__).resolve().parents[1]
TMP = ROOT / ".tmp"
TMP.mkdir(exist_ok=True)

HTML = """<!doctype html><html><head>
<title>老年人如何科学补钙</title>
<meta name="description" content="官方科普摘要：奶类、豆制品和户外活动。" />
<link rel="canonical" href="https://www.nhc.gov.cn/lljks/2026/calcium.html" />
<meta property="article:published_time" content="2026-01-02" />
</head><body>
<nav>导航不要</nav>
<article><p>补钙首先看日常饮食，奶类和豆制品是重要来源。</p>
<p>正文第二段：不能只靠骨头汤，具体方案请咨询医生或营养师。</p></article>
<footer>页脚不要</footer></body></html>"""


class WebImportTests(unittest.TestCase):
    def setUp(self):
        folder = TMP / f"web-import-{uuid4().hex}"
        folder.mkdir(parents=True, exist_ok=True)
        self.db = folder / "test.sqlite3"
        self.client = self.enterContext(TestClient(create_app(self.db)))

    def state(self, role="dietitian", resident=1):
        response = self.client.get("/api/state", params={
            "role": role, "resident": resident, "meal": "lunch",
        })
        self.assertEqual(response.status_code, 200, response.text[:500])
        return response.json()

    def test_allowlist_and_ssrf_guards(self):
        for bad in (
            "https://evil.example.com/x",
            "http://www.nhc.gov.cn/lljks/x.html",
            "https://www.nhc.gov.cn.evil.example/x",
            "https://127.0.0.1/x",
        ):
            with self.assertRaises(ValueError):
                web_import._validate_url(bad)
        with patch("backend.web_import.socket.getaddrinfo",
                   return_value=[(2, 1, 6, "", ("127.0.0.1", 443))]):
            with self.assertRaises(ValueError):
                web_import._validate_url("https://www.nhc.gov.cn/lljks/x.html")

    def test_import_creates_draft_and_review_publishes(self):
        url = "https://www.nhc.gov.cn/lljks/2026/calcium.html"
        with patch.object(web_import, "_validate_url", return_value=(url, "www.nhc.gov.cn")), \
                patch.object(web_import, "_fetch_html", return_value=(HTML, url)):
            response = self.client.post("/api/content/import-url", json={
                "role": "dietitian", "resident": 1, "url": url, "category": "nutrition",
            })
        self.assertEqual(response.status_code, 200, response.text[:800])
        body = response.json()
        self.assertFalse(body["existing"])
        article = body["article"]
        self.assertEqual(article["status"], "draft")
        self.assertEqual(article["external_url"], url)
        self.assertIn("官方", article["summary"] + article["source"])
        queue = self.state()["content"]["review_queue"]
        self.assertTrue(any(item["id"] == article["id"] for item in queue))
        elder_before = self.state("elder")["content"]["knowledge"]
        self.assertNotIn(article["id"], [item["id"] for item in elder_before])
        published = self.client.post(f"/api/content/article/{article['id']}/review", json={
            "role": "dietitian", "resident": 1, "status": "published",
        })
        self.assertEqual(published.status_code, 200, published.text[:600])
        elder_after = self.state("elder")["content"]["knowledge"]
        self.assertIn(article["id"], [item["id"] for item in elder_after])
        detail = self.client.get(f"/api/content/article/{article['id']}", params={
            "role": "elder", "resident": 1,
        }).json()
        self.assertIn("补钙", detail["title"])
        self.assertEqual(detail["external_url"], url)
        self.assertNotIn("导航不要", str(detail["blocks"]))
        self.assertNotIn("页脚不要", str(detail["blocks"]))

    def test_duplicate_url_does_not_create_twice(self):
        url = "https://www.nhc.gov.cn/lljks/2026/calcium.html"
        with patch.object(web_import, "_validate_url", return_value=(url, "www.nhc.gov.cn")), \
                patch.object(web_import, "_fetch_html", return_value=(HTML, url)):
            first = self.client.post("/api/content/import-url", json={
                "role": "admin", "resident": 1, "url": url,
            }).json()
            second = self.client.post("/api/content/import-url", json={
                "role": "admin", "resident": 1, "url": url,
            }).json()
        self.assertTrue(second["existing"])
        self.assertEqual(first["article"]["id"], second["article"]["id"])
        with storage.session(self.db) as db:
            self.assertEqual(len(storage.get_articles(db)), 17 + 1)

    def test_only_dietitian_or_admin_can_import(self):
        url = "https://www.nhc.gov.cn/lljks/2026/calcium.html"
        for role in ("elder", "family", "care", "kitchen"):
            response = self.client.post("/api/content/import-url", json={
                "role": role, "resident": 1, "url": url,
            })
            self.assertEqual(response.status_code, 403, f"{role}: {response.text[:300]}")

    def test_policy_exposed_to_staff_only(self):
        staff = self.state("admin")["content"]["import_policy"]
        self.assertIn("nhc.gov.cn", staff["domains"])
        self.assertIsNone(self.state("elder")["content"].get("import_policy"))


if __name__ == "__main__":
    unittest.main()
