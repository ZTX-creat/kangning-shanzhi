"""Content-hub business layer: reviewed articles, recipe encyclopedia, favorites,
history and care assignments. No medication lookup exists in this module.
"""
from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from . import health_content, safety, storage, web_import
from .content import VIDEO_BY_ID, VIDEOS
from .domain import CATALOG, TEXTURES, now, today

PERSONAL_ROLES = {"elder", "family"}
CLINICAL_ROLES = {"care", "dietitian", "admin"}
STAFF_ROLES = {"care", "kitchen", "dietitian", "admin"}
CONTENT_KINDS = {"article", "dish", "video"}


def _norm(value: str) -> str:
    return re.sub(r"[\s。？?！!，,、；;：:]+", "", str(value or "")).lower()


def _query_terms(value: str) -> set[str]:
    cleaned = _norm(value)
    for stop in ("什么", "怎么", "可以", "适合", "哪些", "如何", "为什么", "能不能",
                 "我", "的", "吗", "呢", "吃", "有", "是", "和", "与", "了", "这", "那",
                 "想", "要", "该", "请问", "一下", "推荐", "菜"):
        cleaned = cleaned.replace(stop, "")
    if not cleaned:
        return set()
    terms = {cleaned}
    for size in (2, 3, 4):
        terms.update(cleaned[index:index + size]
                     for index in range(max(0, len(cleaned) - size + 1)))
    return {term for term in terms if len(term) >= 2}


def _matches(haystack: str, terms: set[str]) -> bool:
    return bool(terms) and any(term in haystack for term in terms)


def _favorite_set(db, resident: int) -> set[tuple[str, str]]:
    return {(row["kind"], str(row["content_id"])) for row in storage.get_content_favorites(db, resident)}


def _assignment_map(db, resident: int) -> dict[tuple[str, str], dict[str, Any]]:
    return {(row["kind"], str(row["content_id"])): row
            for row in storage.get_content_assignments(db, resident)}


def _video_summary(video: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": video["id"], "title": video["title"], "summary": video["summary"],
        "duration": video["duration"], "source_type": video["source_type"],
        "tone": video["tone"], "presenter": video["presenter"], "topics": video["topics"],
    }


def _article_summaries(db, role: str) -> list[dict[str, Any]]:
    if role == "kitchen":
        return []
    articles = storage.get_articles(db)
    return [
        health_content.article_summary(article)
        for article in articles if health_content.visible_to(article, role)
    ]


def _article_visible(db, article_id: int, role: str) -> dict[str, Any] | None:
    article = storage.get_article(db, article_id)
    if not article or not health_content.visible_to(article, role):
        return None
    return article


def _favorite_item(db, favorite: dict[str, Any], article_map: dict[int, dict[str, Any]]) -> dict[str, Any] | None:
    kind, content_id = favorite["kind"], str(favorite["content_id"])
    if kind == "article":
        article = article_map.get(int(content_id)) if content_id.isdigit() else None
        return {"kind": kind, "content_id": content_id, "title": article["title"],
                "summary": article["summary"], "image": "", "art": article["art"],
                "tone": article["tone"], "created_at": favorite["created_at"]} if article else None
    if kind == "dish":
        dish = CATALOG.get(int(content_id)) if content_id.isdigit() else None
        return {"kind": kind, "content_id": content_id, "title": dish["name"],
                "summary": f"{dish['category']} · {dish['kcal']} kcal · 蛋白 {dish['protein']}g",
                "image": dish["image"], "art": "utensils", "tone": "green",
                "created_at": favorite["created_at"]} if dish else None
    if kind == "video":
        video = VIDEO_BY_ID.get(content_id)
        return {"kind": kind, "content_id": content_id, "title": video["title"],
                "summary": video["summary"], "image": "", "art": "video",
                "tone": video["tone"], "created_at": favorite["created_at"]} if video else None
    return None


def _history_item(db, item: dict[str, Any], article_map: dict[int, dict[str, Any]]) -> dict[str, Any] | None:
    kind, content_id = item["kind"], str(item["content_id"])
    if kind == "article":
        article = article_map.get(int(content_id)) if content_id.isdigit() else None
        return {"kind": kind, "content_id": content_id, "title": article["title"],
                "summary": article["summary"], "art": article["art"], "tone": article["tone"],
                "action": item["action"], "created_at": item["created_at"]} if article else None
    if kind == "dish":
        dish = CATALOG.get(int(content_id)) if content_id.isdigit() else None
        return {"kind": kind, "content_id": content_id, "title": dish["name"],
                "summary": f"{dish['category']} · 菜谱详情", "image": dish["image"],
                "art": "utensils", "tone": "green", "action": item["action"],
                "created_at": item["created_at"]} if dish else None
    if kind == "video":
        video = VIDEO_BY_ID.get(content_id)
        return {"kind": kind, "content_id": content_id, "title": video["title"],
                "summary": video["summary"], "art": "video", "tone": video["tone"],
                "action": item["action"], "created_at": item["created_at"]} if video else None
    return None


def _assignment_item(db, item: dict[str, Any], article_map: dict[int, dict[str, Any]]) -> dict[str, Any] | None:
    kind, content_id = item["kind"], str(item["content_id"])
    if kind == "article":
        article = article_map.get(int(content_id)) if content_id.isdigit() else None
        if not article:
            return None
        return {**item, "title": article["title"], "summary": article["summary"],
                "art": article["art"], "tone": article["tone"], "image": ""}
    if kind == "video":
        video = VIDEO_BY_ID.get(content_id)
        if not video:
            return None
        return {**item, "title": video["title"], "summary": video["summary"],
                "art": "video", "tone": video["tone"], "image": ""}
    return None


def build_content_state(db, *, role: str, resident: dict[str, Any], day) -> dict[str, Any]:
    """Return compact summaries; full article/recipe bodies are lazy-loaded."""
    if role == "kitchen":
        recipes = [health_content.recipe_summary(dish) for dish in CATALOG.values()]
        return {
            "categories": health_content.CONTENT_CATEGORIES,
            "knowledge": [], "recipes": recipes, "featured": None,
            "favorites": [], "history": [], "assignments": [],
            "review_queue": [], "sources": [], "stats": {
                "published": 0, "draft": 0, "expired": 0, "recipes": len(recipes),
                "favorites": 0, "history": 0, "assignments": 0,
            },
        }
    articles = _article_summaries(db, role)
    article_map = {article["id"]: article for article in articles}
    favorites_raw = storage.get_content_favorites(db, resident["id"])
    known_favorites = {(row["kind"], str(row["content_id"])) for row in favorites_raw}
    for dish_id in storage.get_favorites(db, resident["id"]):
        key = ("dish", str(dish_id))
        if key not in known_favorites:
            favorites_raw.append({"kind": "dish", "content_id": str(dish_id),
                                  "created_at": ""})
            known_favorites.add(key)
    favorites = [item for item in (_favorite_item(db, row, article_map) for row in favorites_raw) if item]
    history_raw = storage.get_content_history(db, resident["id"], 30)
    history = [item for item in (_history_item(db, row, article_map) for row in history_raw) if item]
    assignments_raw = storage.get_content_assignments(db, resident["id"])
    assignments = [item for item in (_assignment_item(db, row, article_map) for row in assignments_raw) if item]
    favorite_keys = {(row["kind"], str(row["content_id"])) for row in favorites_raw}
    assignment_keys = {(row["kind"], str(row["content_id"])) for row in assignments_raw}
    for article in articles:
        article["favorite"] = ("article", str(article["id"])) in favorite_keys
        article["assigned"] = ("article", str(article["id"])) in assignment_keys
    quota = storage.quota_available(db, resident["id"], day)
    recipes = []
    for dish in CATALOG.values():
        summary = health_content.recipe_summary(dish)
        if role != "kitchen":
            summary["my"] = safety.evaluate_dish(resident, dish, quota_available=quota)
        recipes.append(summary)
    categories = []
    for category in health_content.CONTENT_CATEGORIES:
        items = [article for article in articles if article["category"] == category["id"]]
        categories.append({**category, "count": len(items)})
    stats = {
        "published": sum(1 for article in articles if article["status"] == "published"),
        "draft": sum(1 for article in articles if article["status"] == "draft"),
        "expired": sum(1 for article in articles if article["status"] == "expired"),
        "recipes": len(recipes), "favorites": len(favorites), "history": len(history),
        "assignments": len(assignments),
    }
    review_queue = []
    sources = []
    if role in {"dietitian", "admin"}:
        review_queue = [article for article in articles if article["status"] in {"draft", "expired"}]
        sources = storage.get_content_sources(db) if role == "admin" else []
    return {
        "categories": categories,
        "knowledge": articles,
        "recipes": recipes,
        "featured": next((article["id"] for article in articles if article["featured"]), None),
        "favorites": favorites,
        "history": history,
        "assignments": assignments,
        "review_queue": review_queue,
        "sources": sources,
        "stats": stats,
        "import_policy": web_import.policy() if role in {"dietitian", "admin"} else None,
    }


def article_detail(db, article_id: int, role: str, resident_id: int) -> dict[str, Any]:
    article = _article_visible(db, article_id, role)
    if not article:
        raise ValueError("找不到这篇已审核内容")
    data = health_content.article_detail(article)
    data["favorite"] = storage.is_content_favorite(db, resident_id, "article", str(article_id))
    data["assigned"] = any(
        row["kind"] == "article" and str(row["content_id"]) == str(article_id)
        for row in storage.get_content_assignments(db, resident_id)
    )
    data["related_dishes"] = [
        {
            "dish": dish["id"], "name": dish["name"], "image": dish["image"],
            "category": dish["category"], "kcal": dish["kcal"],
        }
        for dish_id in article.get("related_dishes", [])
        if (dish := CATALOG.get(dish_id))
    ]
    data["video"] = _video_summary(VIDEO_BY_ID[article["related_video"]]) \
        if article.get("related_video") in VIDEO_BY_ID else None
    return data


def recipe_detail(db, dish_id: int, role: str, resident: dict[str, Any], day, meal: str) -> dict[str, Any]:
    dish = CATALOG.get(dish_id)
    if not dish:
        raise ValueError("找不到这道菜")
    data = health_content.recipe_detail(dish)
    if role != "kitchen":
        quota = storage.quota_available(db, resident["id"], day)
        data["safety"] = safety.evaluate_dish(resident, dish, quota_available=quota)
    menu = storage.get_menu(db, day.isoformat(), meal)
    data["in_menu"] = bool(menu and dish_id in menu.get("items", []))
    data["menu_date"] = day.isoformat()
    data["menu_meal"] = meal
    return data


def search_content(db, query: str, role: str, resident: dict[str, Any], day) -> dict[str, Any]:
    text = _norm(query)
    if not text:
        return {"query": query, "articles": [], "recipes": [], "videos": []}
    terms = _query_terms(query)
    articles = [article for article in _article_summaries(db, role)
                if _matches(_norm(article["title"] + article["summary"] + " ".join(article["tags"])), terms)]
    recipes = []
    for dish in CATALOG.values():
        haystack = _norm(dish["name"] + " ".join(dish["tags"]) + " ".join(dish["ingredients"])
                         + " ".join(dish.get("nutrition_tags", []))
                         + " ".join(TEXTURES.get(level, {}).get("label", "")
                                    for level in dish.get("textures", [])))
        if _matches(haystack, terms):
            summary = health_content.recipe_summary(dish)
            if role != "kitchen":
                summary["my"] = safety.evaluate_dish(resident, dish,
                                                     quota_available=storage.quota_available(db, resident["id"], day))
            recipes.append(summary)
    videos = [ _video_summary(video) for video in VIDEOS
               if _matches(_norm(video["title"] + video["summary"] + " ".join(video["topics"])), terms) ]
    return {"query": query, "articles": articles[:12], "recipes": recipes[:12], "videos": videos[:8]}


def toggle_favorite(db, *, resident: dict[str, Any], role: str, kind: str, content_id: str,
                    active: bool) -> dict[str, Any]:
    if kind not in CONTENT_KINDS:
        raise ValueError("不支持的内容类型")
    if kind == "article":
        article = _article_visible(db, int(content_id), role) if str(content_id).isdigit() else None
        if not article:
            raise ValueError("找不到这篇已审核内容")
    elif kind == "dish":
        dish = CATALOG.get(int(content_id)) if str(content_id).isdigit() else None
        if not dish:
            raise ValueError("找不到这道菜")
    elif kind == "video":
        if content_id not in VIDEO_BY_ID:
            raise ValueError("找不到这个视频")
    storage.toggle_content_favorite(db, resident["id"], kind, str(content_id), active)
    if kind == "dish":
        storage.toggle_favorite(db, resident["id"], int(content_id), active)
        if active and role == "elder" and resident.get("capability") == "autonomous":
            storage.add_event(db, resident["id"], int(content_id), "favorite", 4.0,
                              meta={"source": "elder"})
    storage.log(db, f"{role}:{resident['id']}", "收藏内容" if active else "取消收藏内容",
                {"kind": kind, "content_id": str(content_id)})
    return {"ok": True, "active": active}


def record_view(db, *, resident: dict[str, Any], role: str, kind: str, content_id: str,
                action: str = "view") -> dict[str, Any]:
    if kind not in CONTENT_KINDS:
        raise ValueError("不支持的内容类型")
    if role == "kitchen":
        raise ValueError("配餐端不能访问健康教育内容")
    if kind == "article":
        if not str(content_id).isdigit():
            raise ValueError("找不到这篇已审核内容")
        if not _article_visible(db, int(content_id), role):
            raise ValueError("找不到这篇已审核内容")
    if kind == "dish":
        if not str(content_id).isdigit() or int(content_id) not in CATALOG:
            raise ValueError("找不到这道菜")
    if kind == "video" and content_id not in VIDEO_BY_ID:
        raise ValueError("找不到这个视频")
    item = storage.add_content_history(db, resident["id"], kind, str(content_id), action)
    for assignment in storage.get_content_assignments(db, resident["id"]):
        if assignment["kind"] == kind and str(assignment["content_id"]) == str(content_id) \
                and assignment["status"] == "assigned":
            assignment["status"] = "read"
            assignment["read_at"] = now().isoformat()
            storage.save_content_assignment(db, assignment)
    return {"ok": True, "history": item}


def assign_content(db, *, resident: dict[str, Any], role: str, kind: str, content_id: str,
                   note: str = "") -> dict[str, Any]:
    if kind not in {"article", "video"}:
        raise ValueError("只能推送知识文章或视频")
    if kind == "article":
        article = _article_visible(db, int(content_id), role) if str(content_id).isdigit() else None
        if not article or health_content.article_status(article) != "published":
            raise ValueError("只能推送已审核发布的内容")
    elif content_id not in VIDEO_BY_ID:
        raise ValueError("找不到这个视频")
    assignment = {
        "resident": resident["id"], "kind": kind, "content_id": str(content_id),
        "status": "assigned", "assigned_by": f"{role}:{resident['id']}",
        "note": note[:120], "created_at": now().isoformat(), "read_at": "",
    }
    item = storage.save_content_assignment(db, assignment)
    storage.log(db, f"{role}:{resident['id']}", "推送健康教育", {
        "kind": kind, "content_id": str(content_id), "assignment": item["id"],
    })
    return {"ok": True, "assignment": item}


def set_assignment_status(db, *, resident: dict[str, Any], role: str, assignment_id: int,
                          status: str) -> dict[str, Any]:
    if status not in {"assigned", "read", "completed", "dismissed"}:
        raise ValueError("推送状态无效")
    item = storage.get_content_assignment(db, assignment_id)
    if not item:
        raise ValueError("找不到这条推送")
    if role in {"elder", "family"} and item["resident"] != resident["id"]:
        raise ValueError("只能处理自己的内容")
    item["status"] = status
    if status == "read":
        item["read_at"] = now().isoformat()
    storage.save_content_assignment(db, item)
    return {"ok": True, "assignment": item}


def review_article(db, *, role: str, actor_resident: int, article_id: int,
                   status: str) -> dict[str, Any]:
    if status not in {"published", "draft", "expired"}:
        raise ValueError("审核状态无效")
    article = storage.get_article(db, article_id)
    if not article:
        raise ValueError("找不到这篇文章")
    article["status"] = status
    article["reviewed_by"] = f"{role}:{actor_resident}"
    article["reviewed_at"] = now().isoformat()
    article["updated_at"] = now().isoformat()
    if status == "published":
        article["published_at"] = article.get("published_at") or now().isoformat()
        if not article.get("expires_at") or str(article["expires_at"]) <= now().isoformat():
            article["expires_at"] = (now() + timedelta(days=365)).isoformat()
    if status == "expired":
        article["expires_at"] = now().isoformat()
    storage.save_article(db, article)
    storage.log(db, f"{role}:{actor_resident}", "审核健康知识", {
        "article": article_id, "status": status,
    })
    return {"ok": True, "article": health_content.article_summary(article)}
