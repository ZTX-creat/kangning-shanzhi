"""Controlled import of official health pages into the review queue.

This is deliberately not a general-purpose crawler: only HTTPS URLs on a small
official-domain allowlist are fetched, only a short excerpt is stored, and the
result is always a draft that a dietitian/admin must review before publication.
"""
from __future__ import annotations

import hashlib
import html as html_lib
import ipaddress
import re
import socket
from datetime import datetime
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx

from . import health_content, storage
from .domain import now

ALLOWED_DOMAINS = (
    "nhc.gov.cn",
    "cnsoc.org",
    "chinacdc.cn",
    "cncaprc.gov.cn",
    "lndx.edu.cn",
)
MAX_BYTES = 2_000_000
MAX_TEXT = 12_000
EXCERPT = 1_800
TIMEOUT = 18.0


def policy() -> dict[str, Any]:
    return {"domains": list(ALLOWED_DOMAINS), "max_bytes": MAX_BYTES,
            "note": "仅支持官方 HTTPS 链接；导入后先进入待审核草稿，不会直接对老人展示。"}


def _host_allowed(host: str) -> bool:
    host = (host or "").lower().strip(".")
    return any(host == domain or host.endswith("." + domain) for domain in ALLOWED_DOMAINS)


def _validate_url(url: str) -> tuple[str, str]:
    raw = (url or "").strip()
    if not raw:
        raise ValueError("请粘贴官方文章链接")
    parts = urlsplit(raw)
    if parts.scheme != "https":
        raise ValueError("只支持 HTTPS 官方链接")
    if parts.username or parts.password:
        raise ValueError("链接不能包含账号信息")
    host = (parts.hostname or "").lower()
    if not host or not _host_allowed(host):
        raise ValueError("该域名不在官方来源白名单中")
    if parts.port not in (None, 443):
        raise ValueError("只支持 443 端口的 HTTPS 链接")
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except OSError as error:
        raise ValueError("无法解析该官方域名") from error
    for address in addresses:
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            continue
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError("该链接解析到非公网地址，已拒绝")
    return raw, host


def _fetch_html(url: str) -> tuple[str, str]:
    """Fetch one allowlisted page, following only allowlisted redirects."""
    current = url
    for _ in range(4):
        current, host = _validate_url(current)
        with httpx.Client(follow_redirects=False, timeout=TIMEOUT,
                          headers={"User-Agent": "KangningShanzhi/1.0 (+care demo)"}) as client:
            response = client.get(current)
        if response.status_code in {301, 302, 303, 307, 308}:
            location = response.headers.get("location", "")
            if not location:
                raise ValueError("官方页面重定向缺少地址")
            current = urljoin(current, location)
            continue
        response.raise_for_status()
        content_type = response.headers.get("content-type", "").lower()
        if "html" not in content_type:
            raise ValueError("该链接不是 HTML 文章页")
        content = response.content
        if len(content) > MAX_BYTES:
            raise ValueError("页面过大，无法导入")
        return response.text, current
    raise ValueError("官方页面重定向次数过多")


def _clean_text(value: str) -> str:
    value = html_lib.unescape(value or "")
    value = re.sub(r"\s+", " ", value).strip()
    return value


def _meta(html: str, key: str) -> str:
    patterns = [
        rf'<meta[^>]+(?:property|name)=["\']{re.escape(key)}["\'][^>]+content=["\']([^"\']*)["\']',
        rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']{re.escape(key)}["\']',
    ]
    for pattern in patterns:
        match = re.search(pattern, html, re.I | re.S)
        if match:
            return _clean_text(match.group(1))
    return ""


def _title(html: str) -> str:
    for key in ("og:title", "twitter:title"):
        value = _meta(html, key)
        if value:
            return value
    match = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    return _clean_text(re.sub(r"<[^>]+>", "", match.group(1))) if match else ""


def _canonical(html: str, base: str) -> str:
    match = re.search(r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)["\']',
                      html, re.I | re.S)
    if not match:
        return ""
    try:
        url, _ = _validate_url(urljoin(base, match.group(1)))
        return url
    except ValueError:
        return ""


def _published(html: str) -> str:
    for key in ("article:published_time", "date", "pubdate", "publishdate"):
        value = _meta(html, key)
        if value:
            return value[:40]
    match = re.search(r"<time[^>]+datetime=[\"']([^\"']+)", html, re.I)
    return match.group(1)[:40] if match else ""


def _body_text(html: str) -> str:
    text = re.sub(r"(?is)<(script|style|noscript|svg|iframe|form|nav|footer|header|aside)[^>]*>.*?</\1>",
                  " ", html)
    text = re.sub(r"(?i)<br\s*/?>|</p>|</h[1-6]>|</li>|</div>", "\n", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = html_lib.unescape(text)
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)[:MAX_TEXT]


def extract(html: str, base_url: str) -> dict[str, str]:
    title = _title(html)[:120]
    if not title:
        raise ValueError("未从官方页面识别到标题")
    description = (_meta(html, "og:description") or _meta(html, "description")
                   or _meta(html, "twitter:description"))[:300]
    body = _body_text(html)
    if not body and description:
        body = description
    if not body:
        raise ValueError("未从官方页面识别到可读摘要")
    canonical = _canonical(html, base_url) or base_url
    summary = description or body[:220]
    excerpt = body[:EXCERPT]
    return {
        "title": title, "summary": summary, "excerpt": excerpt,
        "canonical": canonical, "published_at": _published(html),
    }


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:20]


def import_url(db, *, role: str, url: str, category: str = "nutrition") -> dict[str, Any]:
    if role not in {"dietitian", "admin"}:
        raise ValueError("只有营养师/管理员可以导入官方内容")
    if category not in health_content.CATEGORY_BY_ID:
        category = "nutrition"
    raw, host = _validate_url(url)
    canonical_hint = raw.split("#", 1)[0]
    existing = next((item for item in storage.get_articles(db)
                     if item.get("external_url") in {raw, canonical_hint}), None)
    if existing:
        return {"ok": True, "existing": True, "article": health_content.article_summary(existing)}
    html, final_url = _fetch_html(raw)
    data = extract(html, final_url)
    external = data["canonical"] or final_url
    existing = next((item for item in storage.get_articles(db)
                     if item.get("external_url") == external), None)
    if existing:
        return {"ok": True, "existing": True, "article": health_content.article_summary(existing)}
    meta = health_content.CATEGORY_BY_ID.get(category, health_content.CATEGORY_BY_ID["nutrition"])
    stamp = now().isoformat()
    article = {
        "title": data["title"],
        "summary": data["summary"],
        "category": category,
        "tags": ["官方来源", "摘要导入"],
        "art": meta.get("art", "book"),
        "tone": meta.get("tone", "green"),
        "read_minutes": max(2, min(12, len(data["excerpt"]) // 300)),
        "source": host,
        "source_url": external,
        "external_url": external,
        "source_domain": host,
        "body_mode": "excerpt_link",
        "status": "draft",
        "reviewer": "",
        "published_at": "",
        "expires_at": "",
        "reviewed_at": "",
        "imported_at": stamp,
        "updated_at": stamp,
        "created_at": stamp,
        "import_hash": _hash(data["title"] + external + data["excerpt"]),
        "legacy_published_at": data["published_at"],
        "related_dishes": [],
        "related_video": "",
        "featured": False,
        "blocks": [
            {"type": "p", "text": data["summary"]},
            {"type": "p", "text": data["excerpt"]},
            {"type": "note", "text": "本文为官方页面摘要，完整内容请阅读原文；已进入待审核队列，未审核前不会对老人展示。"},
        ],
        "disclaimer": "内容来自官方页面摘要，需营养师/护理审核；不替代个体化医疗建议。",
    }
    saved = storage.insert(db, "knowledge_articles", article,
                           ("status", "category", "created_at"))
    imported = storage.add_web_import(db, {
        "url": raw, "domain": host, "article_id": saved.get("id"), "status": "draft",
        "created_at": stamp, "title": data["title"], "external_url": external,
        "published_at": data["published_at"], "hash": article["import_hash"],
    })
    storage.log(db, role, "导入官方健康内容", {
        "domain": host, "article": saved.get("id"), "import": imported.get("id"),
    })
    return {"ok": True, "existing": False, "article": health_content.article_summary(saved),
            "import": imported, "policy": policy()}
