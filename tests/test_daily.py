import unittest
from unittest.mock import patch
from backend import assistant
from pathlib import Path
from uuid import uuid4
from fastapi.testclient import TestClient
from backend.app import create_app


class DailyTests(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(create_app(Path(".tmp") / f"{uuid4()}.db")))

    def change(self, kind, actor=-1, person=-1, code=200, **params):
        res = self.client.post("/api/daily", json=dict(kind=kind, actor=actor, person=person, **params))
        self.assertEqual(res.status_code, code, res.text)

    def read(self, person=-1):
        return self.client.get(f"/api/daily?actor={person}&person={person}").json()

    def test_home_services(self):
        articles = self.client.get("/api/daily/knowledge").json()
        article = self.client.get(f"/api/content/article/{articles[0]['id']}?resident=-1").json()
        self.assertTrue(article["blocks"])
        body = dict(role="elder", resident=-1)
        with patch.object(assistant, "_call_deepseek", side_effect=assistant.AssistantUnavailable):
            response = self.client.post("/api/assistant/chat", json=body | {"message":"明天吃什么"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("家常菜谱", response.json()["answer"])
        for person, count in [(-1, 2), (-2, 0), (1, 0)]:
            history = self.client.get(f"/api/assistant/history?resident={person}").json()
            self.assertEqual(len(history["messages"]), count)
        self.assertEqual(self.client.get("/api/assistant/history?resident=-1&role=care").status_code,403)
        self.assertEqual(self.client.get("/api/assistant/history?resident=-99").status_code,404)
        self.assertTrue(self.client.post("/api/assistant/clear",json=body).json()["ok"])

    def test_distinct_entries_and_conflicts(self):
        self.change("plan", ids=[1])
        self.change("plan", ids=[2], code=409)
        self.change("order", ids=[2], scene="社区就餐")
        self.change("order", ids=[3], scene="社区就餐", revision=1, code=409)
        self.change("record", text="菜心", portion="一半")
        entries = {e["kind"]: e for e in self.read()["entries"]}
        self.assertEqual(entries["plan"]["ids"], [1])
        self.assertEqual(entries["order"]["ids"], [2])
        self.assertEqual(entries["record"]["text"], "菜心")
        self.change("cancel", revision=1)
        self.change("order", ids=[3], scene="送餐到家", revision=2, text="幸福里 2 号楼")

    def test_supply_workflow(self):
        provider = "幸福里助餐站"
        self.change("order",ids=[1],scene="社区就餐",provider=provider)
        data = self.read()
        code = data["entries"][0]["code"]
        url = "/api/daily/supply"
        params = dict(role="kitchen",day=data["today"],provider=provider)
        self.assertNotIn("code",self.client.get(url,params=params).json()[0])
        body = dict(params,person=-1,meal="lunch",revision=1)
        self.assertEqual(self.client.post(url,json=body | {"provider":"邻里暖心助餐中心"}).status_code,404)
        for n in range(1,4):
            self.assertEqual(self.client.post(url,json=body | {"revision":n}).status_code,200)
        self.change("cancel",revision=4,code=409)
        self.assertEqual(self.client.post(url,json=body | {"revision":4}).status_code,400)
        self.assertEqual(self.client.post(url,json=body | {"revision":4,"code":code}).status_code,200)
        self.assertEqual(self.read()["entries"][0]["status"],"已取餐")

    def test_withdraw_and_marks(self):
        self.change("invite",person=-2,relation="子女")
        self.assertEqual(self.read(-2)["links"][0]["relation"],"子女")
        self.change("leave",person=-2)
        self.change("grant",actor=-2,code=409)
        url="/api/daily/knowledge"
        article=self.client.get(url).json()[0]["id"]
        for kind in ["like","article"]:
            self.assertEqual(self.client.post(f"/api/daily/article/{article}?person=-1&kind={kind}&active=true").status_code,200)
        self.assertTrue(self.client.get(url).json()[0]["liked"])
        self.assertFalse(self.client.get(url+"?person=-2").json()[0]["favorite"])

    def test_delegation(self):
        self.change("invite", person=-2)
        self.change("record", person=-2, text="米饭", code=403)
        self.change("grant", actor=-2, scopes=["record","limit"])
        self.change("record", person=-2, text="米饭")
        self.change("plan", person=-2, ids=[1], code=403)
        self.change("limit", person=-2, text="鱼类")
        self.assertNotIn(1, self.read(-2)["allowed"])
        self.change("plan", -2, -2, ids=[1], code=409)
        self.change("revoke", actor=-2)
        self.change("record", person=-2, text="菜心", revision=1, code=403)
        self.assertEqual(self.client.get("/api/daily?actor=-1&person=-2").status_code, 403)

    def test_review(self):
        self.change("invite", person=1)
        self.change("grant", actor=1, scopes=["limit"])
        for status in ("rejected", "accepted"):
            self.change("limit", person=1, text="鸡蛋")
            self.assertNotIn(6, self.read(1)["allowed"])
            items = self.client.get("/api/state?role=care").json()["family_inputs"]
            item = next(x for x in items if x.get("restriction") and x["status"]=="pending")
            res = self.client.post(f"/api/family-input/{item['id']}/review",
                                   json=dict(role="care", resident=1, status=status))
            self.assertEqual(res.status_code, 200)
            self.assertEqual(self.read(1)["pending"], [])
            self.assertEqual(6 in self.read(1)["allowed"], status=="rejected")
