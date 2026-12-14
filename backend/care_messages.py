"""Private care-circle messages: family <-> care team, never a public feed."""
from __future__ import annotations

from typing import Any

from . import storage

ALLOWED_ROLES = {"elder", "family", "care", "admin"}


def _viewer(role: str, resident_id: int) -> str:
    return f"{role}:{resident_id}"


def _author(role: str, resident: dict[str, Any]) -> str:
    if role == "elder":
        return resident.get("nickname") or resident.get("name") or "长者"
    if role == "family":
        return "家属"
    if role == "care":
        return "护理团队"
    return "院方"


def list_messages(db, *, resident: dict[str, Any], role: str) -> dict[str, Any]:
    if role not in ALLOWED_ROLES:
        raise ValueError("该角色不能查看私密关怀留言")
    viewer = _viewer(role, resident["id"])
    rows = storage.get_care_messages(db, resident["id"])
    unread_before = storage.care_unread_count(db, resident["id"], viewer)
    changed = storage.mark_care_messages_read(db, resident["id"], viewer)
    messages = []
    for item in rows:
        messages.append({
            "id": item.get("id"), "author_role": item.get("author_role"),
            "author_name": item.get("author_name"), "text": item.get("text"),
            "created_at": item.get("created_at"),
            "read": viewer in (item.get("read_by") or []),
            "mine": item.get("author_role") == role,
        })
    return {
        "resident": resident["id"], "messages": messages,
        "unread": unread_before,
        "marked_read": changed, "can_post": True,
        "notice": "仅长者、家属、护理和管理员可见；不是公开分享墙。",
    }


def send_message(db, *, resident: dict[str, Any], role: str, text: str) -> dict[str, Any]:
    if role not in ALLOWED_ROLES:
        raise ValueError("该角色不能发送私密关怀留言")
    text = (text or "").strip()
    if not text:
        raise ValueError("留言不能为空")
    if len(text) > 300:
        raise ValueError("留言最多 300 字")
    item = storage.add_care_message(
        db, resident["id"], role, _author(role, resident), text)
    storage.log(db, f"{role}:{resident['id']}", "发送私密关怀留言",
                {"message": item.get("id")})
    item["mine"] = True
    return {"ok": True, "message": item}
