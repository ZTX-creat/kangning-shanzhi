"""SQLite persistence for a single-institution demonstration.

Rows are stored as JSON documents with a few indexed columns for filtering.
This keeps the schema small while allowing the care, kitchen and dietitian
workflows to evolve without a migration for every field.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import date as Date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable

from .domain import CATALOG, MEALS, care_unit, now, slot_phase, today

DEFAULT_SETTINGS: dict[str, Any] = {
    "institution": {"name": "康宁颐养院", "units": ["颐养一区", "颐养二区"], "beds": 13},
    "model": {
        "enabled": True, "ranker": "hybrid", "min_events": 5,
        "scope": "autonomous", "updated_at": "", "updated_by": "",
    },
    "quota": {"diabetes": 1, "low_salt": 0, "low_purine": 0},
    "menu": {"days": 3, "target_per_meal": 10, "allow_override": True},
    "cutoffs": {
        "breakfast": {"cutoff": "21:00（前一天）", "serve": "07:30"},
        "lunch": {"cutoff": "09:00", "serve": "11:30"},
        "dinner": {"cutoff": "13:30", "serve": "17:30"},
    },
    "version": 1,
}

TABLES = {
    "residents", "events", "menus", "orders", "specials", "feedback", "favorites",
    "searches", "requests", "adjustments", "outreach", "quotas", "video_events",
    "family_inputs", "rules", "notes", "settings", "audit", "inventory",
    "knowledge_articles", "content_favorites", "content_history",
    "content_assignments", "content_sources",
    "assistant_messages", "assistant_feedback", "care_messages",
    "web_imports",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS daily_entries (
    person INTEGER, day TEXT, meal TEXT, kind TEXT, revision INTEGER, data TEXT,
    PRIMARY KEY(person, day, meal, kind)
);
CREATE TABLE IF NOT EXISTS daily_history (
    id INTEGER PRIMARY KEY, person INTEGER, actor INTEGER, day TEXT, meal TEXT,
    kind TEXT, revision INTEGER, data TEXT
);
CREATE TABLE IF NOT EXISTS daily_links (
    owner INTEGER, helper INTEGER, status TEXT, scopes TEXT,
    PRIMARY KEY(owner, helper)
);
CREATE TABLE IF NOT EXISTS daily_relations (
    owner INTEGER, helper INTEGER, relation TEXT NOT NULL, PRIMARY KEY(owner,helper)
);
CREATE TABLE IF NOT EXISTS residents (
    id INTEGER PRIMARY KEY, data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, resident INTEGER, dish INTEGER, kind TEXT,
    weight REAL, created_at TEXT, data TEXT
);
CREATE INDEX IF NOT EXISTS events_resident ON events(resident, created_at);
CREATE TABLE IF NOT EXISTS menus (
    date TEXT, meal TEXT, data TEXT NOT NULL, PRIMARY KEY(date, meal)
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT, resident INTEGER, date TEXT, meal TEXT,
    status TEXT, source TEXT, created_at TEXT, data TEXT
);
CREATE INDEX IF NOT EXISTS orders_slot ON orders(date, meal, status);
CREATE UNIQUE INDEX IF NOT EXISTS one_live_order
    ON orders(resident, date, meal) WHERE status != 'cancelled';
CREATE TABLE IF NOT EXISTS specials (
    id INTEGER PRIMARY KEY AUTOINCREMENT, resident INTEGER, date TEXT, meal TEXT,
    status TEXT, created_at TEXT, data TEXT
);
CREATE INDEX IF NOT EXISTS specials_slot ON specials(date, meal, status);
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER, resident INTEGER, dish INTEGER,
    created_at TEXT, data TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS feedback_unique ON feedback(order_id, dish);
CREATE INDEX IF NOT EXISTS feedback_resident ON feedback(resident, created_at);
CREATE TABLE IF NOT EXISTS favorites (
    resident INTEGER, dish INTEGER, created_at TEXT, PRIMARY KEY(resident, dish)
);
CREATE TABLE IF NOT EXISTS searches (
    id INTEGER PRIMARY KEY AUTOINCREMENT, resident INTEGER, created_at TEXT, data TEXT
);
CREATE TABLE IF NOT EXISTS requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT, resident INTEGER, date TEXT, meal TEXT,
    status TEXT, created_at TEXT, data TEXT
);
CREATE INDEX IF NOT EXISTS requests_status ON requests(status, created_at);
CREATE TABLE IF NOT EXISTS adjustments (
    id INTEGER PRIMARY KEY AUTOINCREMENT, resident INTEGER, date TEXT, meal TEXT,
    status TEXT, created_at TEXT, data TEXT
);
CREATE TABLE IF NOT EXISTS outreach (
    id INTEGER PRIMARY KEY AUTOINCREMENT, resident INTEGER, date TEXT, meal TEXT,
    created_at TEXT, data TEXT
);
CREATE TABLE IF NOT EXISTS quotas (
    id INTEGER PRIMARY KEY AUTOINCREMENT, resident INTEGER, week TEXT, diet TEXT,
    status TEXT, created_at TEXT, data TEXT
);
CREATE INDEX IF NOT EXISTS quotas_lookup ON quotas(resident, week, diet, status);
CREATE TABLE IF NOT EXISTS video_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, resident INTEGER, video TEXT, trigger TEXT,
    action TEXT, created_at TEXT, data TEXT
);
CREATE TABLE IF NOT EXISTS family_inputs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, resident INTEGER, status TEXT,
    created_at TEXT, data TEXT
);
CREATE TABLE IF NOT EXISTS rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT, status TEXT, created_at TEXT, data TEXT
);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, meal TEXT, status TEXT,
    created_at TEXT, data TEXT
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY, data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, actor TEXT, action TEXT, data TEXT
);
CREATE TABLE IF NOT EXISTS inventory (
    date TEXT, meal TEXT, dish INTEGER, data TEXT NOT NULL, PRIMARY KEY(date, meal, dish)
);
CREATE TABLE IF NOT EXISTS knowledge_articles (
    id INTEGER PRIMARY KEY, status TEXT, category TEXT, created_at TEXT, data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS articles_status ON knowledge_articles(status, category);
CREATE TABLE IF NOT EXISTS content_favorites (
    resident INTEGER, kind TEXT, content_id TEXT, created_at TEXT,
    PRIMARY KEY(resident, kind, content_id)
);
CREATE TABLE IF NOT EXISTS content_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, resident INTEGER, kind TEXT, content_id TEXT,
    action TEXT, created_at TEXT, data TEXT
);
CREATE INDEX IF NOT EXISTS content_history_resident ON content_history(resident, created_at);
CREATE TABLE IF NOT EXISTS content_assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT, resident INTEGER, kind TEXT, content_id TEXT,
    status TEXT, created_at TEXT, data TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS content_assignment_unique
    ON content_assignments(resident, kind, content_id);
CREATE TABLE IF NOT EXISTS content_sources (
    id TEXT PRIMARY KEY, data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS assistant_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, resident INTEGER, role TEXT, sender TEXT,
    content TEXT, data TEXT, created_at TEXT
);
CREATE INDEX IF NOT EXISTS assistant_messages_scope
    ON assistant_messages(resident, role, created_at);
CREATE TABLE IF NOT EXISTS assistant_feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT, message_id INTEGER, resident INTEGER,
    role TEXT, value TEXT, created_at TEXT, data TEXT
);
CREATE TABLE IF NOT EXISTS care_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, resident INTEGER, author_role TEXT,
    author_name TEXT, text TEXT, created_at TEXT, read_by TEXT, data TEXT
);
CREATE INDEX IF NOT EXISTS care_messages_resident
    ON care_messages(resident, created_at);
CREATE TABLE IF NOT EXISTS web_imports (
    id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT, domain TEXT, article_id INTEGER,
    status TEXT, created_at TEXT, data TEXT
);
CREATE INDEX IF NOT EXISTS web_imports_created ON web_imports(created_at);
"""


def pack(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def unpact(value: str | None) -> Any:
    return json.loads(value) if value else None


@contextmanager
def session(path: str | Path, *, write: bool = False):
    db = sqlite3.connect(str(path), timeout=15)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


def initialize(path: str | Path, *, seed: bool = True) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with session(path, write=True) as db:
        db.executescript(SCHEMA)
        ensure_settings(db)
        if seed and not db.execute("SELECT 1 FROM residents LIMIT 1").fetchone():
            from .seed import seed as seed_database
            seed_database(db)
        if seed and not db.execute("SELECT 1 FROM knowledge_articles LIMIT 1").fetchone():
            from .seed import seed_content
            seed_content(db)


def _table(name: str) -> str:
    if name not in TABLES:
        raise ValueError(f"Unknown table {name}")
    return name


def fetch(db: sqlite3.Connection, table: str, *, where: str = "", args: Iterable = (),
          order: str = "", limit: int | None = None) -> list[dict[str, Any]]:
    table = _table(table)
    sql = f"SELECT data FROM {table}"
    if where:
        sql += f" WHERE {where}"
    if order:
        sql += f" ORDER BY {order}"
    if limit:
        sql += f" LIMIT {int(limit)}"
    return [json.loads(row["data"]) for row in db.execute(sql, tuple(args))]


def insert(db: sqlite3.Connection, table: str, data: dict[str, Any],
           columns: Iterable[str]) -> dict[str, Any]:
    table = _table(table)
    columns = list(columns)
    payload = dict(data)
    values = [payload.get(column) for column in columns]
    sql = (f"INSERT INTO {table}({','.join(columns)}, data) "
           f"VALUES({','.join('?' * len(columns))}, ?)")
    cursor = db.execute(sql, (*values, pack(payload)))
    if "id" in payload:
        return payload
    payload["id"] = cursor.lastrowid
    db.execute(f"UPDATE {table} SET data=? WHERE rowid=?", (pack(payload), cursor.lastrowid))
    return payload


def upsert(db: sqlite3.Connection, table: str, data: dict[str, Any],
           columns: Iterable[str], keys: Iterable[str]) -> dict[str, Any]:
    table = _table(table)
    columns = list(columns)
    keys = list(keys)
    values = [data.get(column) for column in columns]
    updates = ",".join(f"{column}=excluded.{column}" for column in columns + ["data"]
                       if column not in keys)
    sql = (f"INSERT INTO {table}({','.join(columns)}, data) "
           f"VALUES({','.join('?' * len(columns))}, ?) "
           f"ON CONFLICT({','.join(keys)}) DO UPDATE SET {updates or 'data=excluded.data'}")
    db.execute(sql, (*values, pack(data)))
    return data


# ---------------------------------------------------------------------------
# Residents
# ---------------------------------------------------------------------------

def get_residents(db: sqlite3.Connection) -> list[dict[str, Any]]:
    residents = fetch(db, "residents", order="id")
    for resident in residents:
        resident.setdefault("care_unit", care_unit(resident.get("room", "")))
    return residents


def get_resident(db: sqlite3.Connection, resident_id: int) -> dict[str, Any] | None:
    rows = fetch(db, "residents", where="id=?", args=(resident_id,))
    if not rows:
        return None
    rows[0].setdefault("care_unit", care_unit(rows[0].get("room", "")))
    return rows[0]


def save_resident(db: sqlite3.Connection, resident: dict[str, Any]) -> dict[str, Any]:
    resident["care_unit"] = care_unit(resident.get("room", ""))
    upsert(db, "residents", resident, ("id",), ("id",))
    return resident


# ---------------------------------------------------------------------------
# Events, favorites
# ---------------------------------------------------------------------------

def add_event(db: sqlite3.Connection, resident: int, dish: int | None, kind: str,
              weight: float = 1.0, *, at: str | None = None,
              meta: dict[str, Any] | None = None) -> dict[str, Any]:
    data = {
        "resident": resident, "dish": dish, "kind": kind, "weight": weight,
        "created_at": at or now().isoformat(), **(meta or {}),
    }
    return insert(db, "events", data,
                  ("resident", "dish", "kind", "weight", "created_at"))


def get_events(db: sqlite3.Connection, *, resident: int | None = None,
               since: str | None = None) -> list[dict[str, Any]]:
    where, args = [], []
    if resident is not None:
        where.append("resident=?")
        args.append(resident)
    if since:
        where.append("created_at>=?")
        args.append(since)
    return fetch(db, "events", where=" AND ".join(where), args=args, order="created_at")


def get_favorites(db: sqlite3.Connection, resident: int | None = None) -> list[int]:
    if resident is None:
        rows = db.execute("SELECT dish FROM favorites ORDER BY created_at DESC, dish").fetchall()
        return [row["dish"] for row in rows]
    rows = db.execute(
        "SELECT dish FROM favorites WHERE resident=? ORDER BY created_at DESC, dish",
        (resident,)).fetchall()
    return [row["dish"] for row in rows]


def toggle_favorite(db: sqlite3.Connection, resident: int, dish: int, active: bool) -> None:
    if active:
        db.execute("INSERT OR IGNORE INTO favorites VALUES(?,?,?)",
                   (resident, dish, now().isoformat()))
    else:
        db.execute("DELETE FROM favorites WHERE resident=? AND dish=?", (resident, dish))


# ---------------------------------------------------------------------------
# Menus
# ---------------------------------------------------------------------------

def get_menu(db: sqlite3.Connection, day: str | Date, meal: str) -> dict[str, Any] | None:
    text = day.isoformat() if isinstance(day, Date) else str(day)
    rows = fetch(db, "menus", where="date=? AND meal=?", args=(text, meal))
    return rows[0] if rows else None


def get_menus(db: sqlite3.Connection, start: str | Date, days: int = 7) -> list[dict[str, Any]]:
    begin = start if isinstance(start, str) else start.isoformat()
    end = (Date.fromisoformat(begin[:10]) + timedelta(days=days - 1)).isoformat()
    return fetch(db, "menus", where="date BETWEEN ? AND ?", args=(begin, end),
                 order="date, CASE meal WHEN 'breakfast' THEN 0 WHEN 'lunch' THEN 1 ELSE 2 END")


def save_menu(db: sqlite3.Connection, menu: dict[str, Any]) -> dict[str, Any]:
    upsert(db, "menus", menu, ("date", "meal"), ("date", "meal"))
    return menu


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------

def get_orders(db: sqlite3.Connection, *, resident: int | None = None,
               day: str | None = None, meal: str | None = None,
               statuses: Iterable[str] | None = None) -> list[dict[str, Any]]:
    where, args = [], []
    if resident is not None:
        where.append("resident=?")
        args.append(resident)
    if day:
        where.append("date=?")
        args.append(day)
    if meal:
        where.append("meal=?")
        args.append(meal)
    if statuses:
        statuses = list(statuses)
        where.append("status IN (" + ",".join("?" * len(statuses)) + ")")
        args.extend(statuses)
    return fetch(db, "orders", where=" AND ".join(where), args=args,
                 order="date, CASE meal WHEN 'breakfast' THEN 0 WHEN 'lunch' THEN 1 ELSE 2 END, id")


def get_order(db: sqlite3.Connection, order_id: int) -> dict[str, Any] | None:
    rows = fetch(db, "orders", where="id=?", args=(order_id,))
    return rows[0] if rows else None


def active_order(db: sqlite3.Connection, resident: int, day: str, meal: str) -> dict[str, Any] | None:
    rows = fetch(db, "orders",
                 where="resident=? AND date=? AND meal=? AND status!='cancelled'",
                 args=(resident, day, meal), order="id DESC")
    return rows[0] if rows else None


def save_order(db: sqlite3.Connection, order: dict[str, Any]) -> dict[str, Any]:
    order["updated_at"] = now().isoformat()
    columns = ("resident", "date", "meal", "status", "source", "created_at")
    if order.get("id"):
        db.execute(
            "UPDATE orders SET status=?, source=?, data=? WHERE id=?",
            (order["status"], order["source"], pack(order), order["id"]))
        return order
    order.setdefault("created_at", now().isoformat())
    return insert(db, "orders", order, columns)


def set_order_status(db: sqlite3.Connection, order: dict[str, Any], status: str) -> dict[str, Any]:
    order["status"] = status
    order["updated_at"] = now().isoformat()
    db.execute("UPDATE orders SET status=?, data=? WHERE id=?", (status, pack(order), order["id"]))
    return order


# ---------------------------------------------------------------------------
# Special meal orders
# ---------------------------------------------------------------------------

def get_specials(db: sqlite3.Connection, *, resident: int | None = None,
                 day: str | None = None, meal: str | None = None,
                 statuses: Iterable[str] | None = None) -> list[dict[str, Any]]:
    where, args = [], []
    if resident is not None:
        where.append("resident=?")
        args.append(resident)
    if day:
        where.append("date=?")
        args.append(day)
    if meal:
        where.append("meal=?")
        args.append(meal)
    if statuses:
        statuses = list(statuses)
        where.append("status IN (" + ",".join("?" * len(statuses)) + ")")
        args.extend(statuses)
    return fetch(db, "specials", where=" AND ".join(where), args=args,
                 order="date, CASE meal WHEN 'breakfast' THEN 0 WHEN 'lunch' THEN 1 ELSE 2 END, id")


def get_special(db: sqlite3.Connection, special_id: int) -> dict[str, Any] | None:
    rows = fetch(db, "specials", where="id=?", args=(special_id,))
    return rows[0] if rows else None


def save_special(db: sqlite3.Connection, special: dict[str, Any]) -> dict[str, Any]:
    special["updated_at"] = now().isoformat()
    if special.get("id"):
        db.execute("UPDATE specials SET status=?, data=? WHERE id=?",
                   (special["status"], pack(special), special["id"]))
        return special
    special.setdefault("created_at", now().isoformat())
    return insert(db, "specials", special, ("resident", "date", "meal", "status", "created_at"))


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------

def get_feedback(db: sqlite3.Connection, *, resident: int | None = None,
                 since: str | None = None) -> list[dict[str, Any]]:
    where, args = [], []
    if resident is not None:
        where.append("resident=?")
        args.append(resident)
    if since:
        where.append("created_at>=?")
        args.append(since)
    return fetch(db, "feedback", where=" AND ".join(where), args=args, order="created_at DESC, id DESC")


def save_feedback(db: sqlite3.Connection, feedback: dict[str, Any]) -> dict[str, Any]:
    feedback.setdefault("created_at", now().isoformat())
    upsert(db, "feedback", feedback,
           ("order_id", "resident", "dish", "created_at"), ("order_id", "dish"))
    return feedback


# ---------------------------------------------------------------------------
# Searches, requests, adjustments, outreach
# ---------------------------------------------------------------------------

def add_search(db: sqlite3.Connection, search: dict[str, Any]) -> dict[str, Any]:
    search.setdefault("created_at", now().isoformat())
    return insert(db, "searches", search, ("resident", "created_at"))


def get_searches(db: sqlite3.Connection, resident: int | None = None,
                 limit: int = 20) -> list[dict[str, Any]]:
    where = "resident=?" if resident is not None else ""
    args = (resident,) if resident is not None else ()
    return fetch(db, "searches", where=where, args=args, order="created_at DESC, id DESC",
                 limit=limit)


def add_request(db: sqlite3.Connection, request: dict[str, Any]) -> dict[str, Any]:
    request.setdefault("status", "pending")
    request.setdefault("created_at", now().isoformat())
    request.setdefault("reply", "")
    return insert(db, "requests", request, ("resident", "date", "meal", "status", "created_at"))


def get_requests(db: sqlite3.Connection, *, resident: int | None = None,
                 statuses: Iterable[str] | None = None) -> list[dict[str, Any]]:
    where, args = [], []
    if resident is not None:
        where.append("resident=?")
        args.append(resident)
    if statuses:
        statuses = list(statuses)
        where.append("status IN (" + ",".join("?" * len(statuses)) + ")")
        args.extend(statuses)
    return fetch(db, "requests", where=" AND ".join(where), args=args,
                 order="created_at DESC, id DESC")


def get_request(db: sqlite3.Connection, request_id: int) -> dict[str, Any] | None:
    rows = fetch(db, "requests", where="id=?", args=(request_id,))
    return rows[0] if rows else None


def save_request(db: sqlite3.Connection, request: dict[str, Any]) -> dict[str, Any]:
    db.execute("UPDATE requests SET status=?, data=? WHERE id=?",
               (request["status"], pack(request), request["id"]))
    return request


def add_adjustment(db: sqlite3.Connection, adjustment: dict[str, Any]) -> dict[str, Any]:
    adjustment.setdefault("status", "pending")
    adjustment.setdefault("created_at", now().isoformat())
    adjustment.setdefault("reply", "")
    return insert(db, "adjustments", adjustment,
                  ("resident", "date", "meal", "status", "created_at"))


def get_adjustments(db: sqlite3.Connection, *, resident: int | None = None,
                    statuses: Iterable[str] | None = None) -> list[dict[str, Any]]:
    where, args = [], []
    if resident is not None:
        where.append("resident=?")
        args.append(resident)
    if statuses:
        statuses = list(statuses)
        where.append("status IN (" + ",".join("?" * len(statuses)) + ")")
        args.extend(statuses)
    return fetch(db, "adjustments", where=" AND ".join(where), args=args,
                 order="created_at DESC, id DESC")


def get_adjustment(db: sqlite3.Connection, adjustment_id: int) -> dict[str, Any] | None:
    rows = fetch(db, "adjustments", where="id=?", args=(adjustment_id,))
    return rows[0] if rows else None


def save_adjustment(db: sqlite3.Connection, adjustment: dict[str, Any]) -> dict[str, Any]:
    db.execute("UPDATE adjustments SET status=?, data=? WHERE id=?",
               (adjustment["status"], pack(adjustment), adjustment["id"]))
    return adjustment


def add_outreach(db: sqlite3.Connection, event: dict[str, Any]) -> dict[str, Any]:
    event.setdefault("created_at", now().isoformat())
    return insert(db, "outreach", event, ("resident", "date", "meal", "created_at"))


def get_outreach(db: sqlite3.Connection, *, resident: int | None = None,
                 day: str | None = None, meal: str | None = None) -> list[dict[str, Any]]:
    where, args = [], []
    if resident is not None:
        where.append("resident=?")
        args.append(resident)
    if day:
        where.append("date=?")
        args.append(day)
    if meal:
        where.append("meal=?")
        args.append(meal)
    return fetch(db, "outreach", where=" AND ".join(where), args=args,
                 order="created_at DESC, id DESC")


# ---------------------------------------------------------------------------
# Quotas
# ---------------------------------------------------------------------------

def week_key(day: str | Date | None = None) -> str:
    value = day if isinstance(day, Date) else (Date.fromisoformat(day[:10]) if day else today())
    year, week, _ = value.isocalendar()
    return f"{year}-W{week:02d}"


def get_quotas(db: sqlite3.Connection, resident: int | None = None) -> list[dict[str, Any]]:
    where = "resident=?" if resident is not None else ""
    args = (resident,) if resident is not None else ()
    return fetch(db, "quotas", where=where, args=args, order="created_at DESC, id DESC")


def quota_available(db: sqlite3.Connection, resident: int, day: str | Date | None = None) -> dict[str, int]:
    week = week_key(day)
    rows = db.execute(
        "SELECT diet, count(*) AS n FROM quotas WHERE resident=? AND week=? AND status='available' GROUP BY diet",
        (resident, week)).fetchall()
    return {row["diet"]: row["n"] for row in rows}


def grant_quota(db: sqlite3.Connection, resident: int, diet: str,
                *, granted_by: str = "care", note: str = "",
                day: str | Date | None = None) -> dict[str, Any]:
    data = {
        "resident": resident, "diet": diet, "week": week_key(day),
        "status": "available", "granted_by": granted_by,
        "created_at": now().isoformat(), "used_at": "", "order": None, "note": note,
    }
    return insert(db, "quotas", data, ("resident", "week", "diet", "status", "created_at"))


def consume_quota(db: sqlite3.Connection, resident: int, diet: str,
                  order_id: int, key: str | None = None) -> dict[str, Any] | None:
    week = key or week_key()
    row = db.execute(
        "SELECT id, data FROM quotas WHERE resident=? AND week=? AND diet=? AND status='available' "
        "ORDER BY id LIMIT 1", (resident, week, diet)).fetchone()
    if not row:
        return None
    data = json.loads(row["data"])
    data.update({"status": "used", "used_at": now().isoformat(), "order": order_id})
    db.execute("UPDATE quotas SET status='used', data=? WHERE id=?", (pack(data), row["id"]))
    return data


# ---------------------------------------------------------------------------
# Video events, family inputs, rules, notes
# ---------------------------------------------------------------------------

def add_video_event(db: sqlite3.Connection, event: dict[str, Any]) -> dict[str, Any]:
    event.setdefault("created_at", now().isoformat())
    return insert(db, "video_events", event, ("resident", "video", "trigger", "action", "created_at"))


def get_video_events(db: sqlite3.Connection, resident: int | None = None) -> list[dict[str, Any]]:
    where = "resident=?" if resident is not None else ""
    args = (resident,) if resident is not None else ()
    return fetch(db, "video_events", where=where, args=args, order="created_at DESC, id DESC")


def add_family_input(db: sqlite3.Connection, item: dict[str, Any]) -> dict[str, Any]:
    item.setdefault("status", "pending")
    item.setdefault("created_at", now().isoformat())
    return insert(db, "family_inputs", item, ("resident", "status", "created_at"))


def get_family_inputs(db: sqlite3.Connection, *, resident: int | None = None,
                      statuses: Iterable[str] | None = None) -> list[dict[str, Any]]:
    where, args = [], []
    if resident is not None:
        where.append("resident=?")
        args.append(resident)
    if statuses:
        statuses = list(statuses)
        where.append("status IN (" + ",".join("?" * len(statuses)) + ")")
        args.extend(statuses)
    return fetch(db, "family_inputs", where=" AND ".join(where), args=args,
                 order="created_at DESC, id DESC")


def save_family_input(db: sqlite3.Connection, item: dict[str, Any]) -> dict[str, Any]:
    db.execute("UPDATE family_inputs SET status=?, data=? WHERE id=?",
               (item["status"], pack(item), item["id"]))
    return item


def add_rule(db: sqlite3.Connection, rule: dict[str, Any]) -> dict[str, Any]:
    rule.setdefault("status", "draft")
    rule.setdefault("created_at", now().isoformat())
    return insert(db, "rules", rule, ("status", "created_at"))


def get_rules(db: sqlite3.Connection, statuses: Iterable[str] | None = None) -> list[dict[str, Any]]:
    where, args = "", ()
    if statuses:
        statuses = list(statuses)
        where = "status IN (" + ",".join("?" * len(statuses)) + ")"
        args = tuple(statuses)
    return fetch(db, "rules", where=where, args=args, order="created_at DESC, id DESC")


def save_rule(db: sqlite3.Connection, rule: dict[str, Any]) -> dict[str, Any]:
    db.execute("UPDATE rules SET status=?, data=? WHERE id=?",
               (rule["status"], pack(rule), rule["id"]))
    return rule


def add_note(db: sqlite3.Connection, note: dict[str, Any]) -> dict[str, Any]:
    note.setdefault("status", "open")
    note.setdefault("created_at", now().isoformat())
    return insert(db, "notes", note, ("date", "meal", "status", "created_at"))


def get_notes(db: sqlite3.Connection, statuses: Iterable[str] | None = None) -> list[dict[str, Any]]:
    where, args = "", ()
    if statuses:
        statuses = list(statuses)
        where = "status IN (" + ",".join("?" * len(statuses)) + ")"
        args = tuple(statuses)
    return fetch(db, "notes", where=where, args=args, order="created_at DESC, id DESC")


def save_note(db: sqlite3.Connection, note: dict[str, Any]) -> dict[str, Any]:
    db.execute("UPDATE notes SET status=?, data=? WHERE id=?",
               (note["status"], pack(note), note["id"]))
    return note


# ---------------------------------------------------------------------------
# Settings, audit, inventory
# ---------------------------------------------------------------------------

def ensure_settings(db: sqlite3.Connection) -> None:
    if not db.execute("SELECT 1 FROM settings WHERE key='root'").fetchone():
        db.execute("INSERT OR REPLACE INTO settings VALUES('root', ?)", (pack(DEFAULT_SETTINGS),))


def get_settings(db: sqlite3.Connection) -> dict[str, Any]:
    row = db.execute("SELECT data FROM settings WHERE key='root'").fetchone()
    stored = json.loads(row["data"]) if row else {}
    merged = json.loads(json.dumps(DEFAULT_SETTINGS))
    for key, value in stored.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key].update(value)
        else:
            merged[key] = value
    return merged


def save_settings(db: sqlite3.Connection, settings: dict[str, Any]) -> dict[str, Any]:
    merged = get_settings(db)
    for key, value in settings.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key].update(value)
        else:
            merged[key] = value
    db.execute("INSERT OR REPLACE INTO settings VALUES('root', ?)", (pack(merged),))
    return merged


def log(db: sqlite3.Connection, actor: str, action: str,
        detail: dict[str, Any] | None = None) -> dict[str, Any]:
    data = {"actor": actor, "action": action, "detail": detail or {},
            "created_at": now().isoformat()}
    return insert(db, "audit", data, ("created_at", "actor", "action"))


def get_audit(db: sqlite3.Connection, limit: int = 100) -> list[dict[str, Any]]:
    return fetch(db, "audit", order="created_at DESC, id DESC", limit=limit)


def get_inventory(db: sqlite3.Connection, day: str, meal: str) -> list[dict[str, Any]]:
    return fetch(db, "inventory", where="date=? AND meal=?", args=(day, meal), order="dish")


def save_inventory(db: sqlite3.Connection, item: dict[str, Any]) -> dict[str, Any]:
    upsert(db, "inventory", item, ("date", "meal", "dish"), ("date", "meal", "dish"))
    return item


def get_articles(db: sqlite3.Connection, statuses: Iterable[str] | None = None) -> list[dict[str, Any]]:
    where, args = "", ()
    if statuses:
        statuses = list(statuses)
        where = "status IN (" + ",".join("?" * len(statuses)) + ")"
        args = tuple(statuses)
    return fetch(db, "knowledge_articles", where=where, args=args, order="id")


def get_article(db: sqlite3.Connection, article_id: int) -> dict[str, Any] | None:
    rows = fetch(db, "knowledge_articles", where="id=?", args=(article_id,))
    return rows[0] if rows else None


def save_article(db: sqlite3.Connection, article: dict[str, Any]) -> dict[str, Any]:
    upsert(db, "knowledge_articles", article,
           ("id", "status", "category", "created_at"), ("id",))
    return article


def get_content_sources(db: sqlite3.Connection) -> list[dict[str, Any]]:
    return fetch(db, "content_sources", order="id")


def save_content_source(db: sqlite3.Connection, source: dict[str, Any]) -> dict[str, Any]:
    upsert(db, "content_sources", source, ("id",), ("id",))
    return source


def get_content_favorites(db: sqlite3.Connection, resident: int) -> list[dict[str, Any]]:
    rows = db.execute(
        "SELECT resident, kind, content_id, created_at FROM content_favorites "
        "WHERE resident=? ORDER BY created_at DESC", (resident,)).fetchall()
    return [dict(row) for row in rows]


def is_content_favorite(db: sqlite3.Connection, resident: int, kind: str, content_id: str) -> bool:
    return bool(db.execute(
        "SELECT 1 FROM content_favorites WHERE resident=? AND kind=? AND content_id=?",
        (resident, kind, str(content_id))).fetchone())


def toggle_content_favorite(db: sqlite3.Connection, resident: int, kind: str,
                            content_id: str, active: bool) -> None:
    if active:
        db.execute("INSERT OR IGNORE INTO content_favorites VALUES(?,?,?,?)",
                   (resident, kind, str(content_id), now().isoformat()))
    else:
        db.execute("DELETE FROM content_favorites WHERE resident=? AND kind=? AND content_id=?",
                   (resident, kind, str(content_id)))


def add_content_history(db: sqlite3.Connection, resident: int, kind: str, content_id: str,
                        action: str = "view", meta: dict[str, Any] | None = None) -> dict[str, Any]:
    data = {"resident": resident, "kind": kind, "content_id": str(content_id),
            "action": action, "created_at": now().isoformat(), **(meta or {})}
    return insert(db, "content_history", data,
                  ("resident", "kind", "content_id", "action", "created_at"))


def get_content_history(db: sqlite3.Connection, resident: int,
                        limit: int = 30) -> list[dict[str, Any]]:
    return fetch(db, "content_history", where="resident=?", args=(resident,),
                 order="created_at DESC, id DESC", limit=limit)


def get_content_assignments(db: sqlite3.Connection, resident: int | None = None,
                            statuses: Iterable[str] | None = None) -> list[dict[str, Any]]:
    where, args = [], []
    if resident is not None:
        where.append("resident=?")
        args.append(resident)
    if statuses:
        statuses = list(statuses)
        where.append("status IN (" + ",".join("?" * len(statuses)) + ")")
        args.extend(statuses)
    return fetch(db, "content_assignments", where=" AND ".join(where), args=args,
                 order="created_at DESC, id DESC")


def get_content_assignment(db: sqlite3.Connection, assignment_id: int) -> dict[str, Any] | None:
    rows = fetch(db, "content_assignments", where="id=?", args=(assignment_id,))
    return rows[0] if rows else None


def save_content_assignment(db: sqlite3.Connection, assignment: dict[str, Any]) -> dict[str, Any]:
    if assignment.get("id"):
        db.execute("UPDATE content_assignments SET status=?, data=? WHERE id=?",
                   (assignment["status"], pack(assignment), assignment["id"]))
        return assignment
    existing = db.execute(
        "SELECT id, data FROM content_assignments WHERE resident=? AND kind=? AND content_id=?",
        (assignment["resident"], assignment["kind"], str(assignment["content_id"]))).fetchone()
    if existing:
        data = json.loads(existing["data"])
        data.update(assignment)
        data["id"] = existing["id"]
        db.execute("UPDATE content_assignments SET status=?, data=? WHERE id=?",
                   (data["status"], pack(data), existing["id"]))
        return data
    return insert(db, "content_assignments", assignment,
                  ("resident", "kind", "content_id", "status", "created_at"))


def add_assistant_message(db: sqlite3.Connection, resident: int, role: str, sender: str,
                          content: str, meta: dict[str, Any] | None = None) -> dict[str, Any]:
    data = {
        "resident": resident, "role": role, "sender": sender, "content": content,
        "created_at": now().isoformat(), **(meta or {}),
    }
    return insert(db, "assistant_messages", data,
                  ("resident", "role", "sender", "content", "created_at"))


def get_assistant_messages(db: sqlite3.Connection, resident: int, role: str,
                           limit: int = 20) -> list[dict[str, Any]]:
    rows = db.execute(
        "SELECT data FROM assistant_messages WHERE resident=? AND role=? "
        "ORDER BY created_at DESC, id DESC LIMIT ?", (resident, role, limit)).fetchall()
    return [json.loads(row["data"]) for row in reversed(rows)]


def clear_assistant_messages(db: sqlite3.Connection, resident: int, role: str) -> None:
    db.execute("DELETE FROM assistant_messages WHERE resident=? AND role=?", (resident, role))


def add_assistant_feedback(db: sqlite3.Connection, message_id: int, resident: int,
                           role: str, value: str) -> dict[str, Any]:
    data = {"message_id": message_id, "resident": resident, "role": role,
            "value": value, "created_at": now().isoformat()}
    return insert(db, "assistant_feedback", data,
                  ("message_id", "resident", "role", "value", "created_at"))


def add_care_message(db: sqlite3.Connection, resident: int, author_role: str,
                     author_name: str, text: str) -> dict[str, Any]:
    data = {
        "resident": resident, "author_role": author_role, "author_name": author_name,
        "text": text, "created_at": now().isoformat(), "read_by": [],
    }
    return insert(db, "care_messages", {**data, "read_by": pack([])},
                  ("resident", "author_role", "author_name", "text", "created_at", "read_by"))


def get_care_messages(db: sqlite3.Connection, resident: int, limit: int = 50) -> list[dict[str, Any]]:
    rows = db.execute(
        "SELECT data FROM care_messages WHERE resident=? ORDER BY created_at ASC, id ASC LIMIT ?",
        (resident, limit)).fetchall()
    return [json.loads(row["data"]) for row in rows]


def mark_care_messages_read(db: sqlite3.Connection, resident: int, viewer: str) -> int:
    rows = db.execute("SELECT id, data FROM care_messages WHERE resident=?", (resident,)).fetchall()
    changed = 0
    for row in rows:
        data = json.loads(row["data"])
        readers = list(data.get("read_by") or [])
        if viewer not in readers:
            readers.append(viewer)
            data["read_by"] = readers
            db.execute("UPDATE care_messages SET data=? WHERE id=?", (pack(data), row["id"]))
            changed += 1
    return changed


def care_unread_count(db: sqlite3.Connection, resident: int, viewer: str) -> int:
    rows = db.execute("SELECT data FROM care_messages WHERE resident=?", (resident,)).fetchall()
    count = 0
    for row in rows:
        data = json.loads(row["data"])
        if data.get("author_role") != viewer and viewer not in (data.get("read_by") or []):
            count += 1
    return count


def add_web_import(db: sqlite3.Connection, item: dict[str, Any]) -> dict[str, Any]:
    return insert(db, "web_imports", item,
                  ("url", "domain", "article_id", "status", "created_at"))


def get_web_imports(db: sqlite3.Connection, limit: int = 30) -> list[dict[str, Any]]:
    return fetch(db, "web_imports", order="created_at DESC, id DESC", limit=limit)


def days_between(start: str, end: str) -> int:
    return (Date.fromisoformat(end[:10]) - Date.fromisoformat(start[:10])).days


def slot_info(day: str, meal: str) -> dict[str, Any]:
    return slot_phase(Date.fromisoformat(day[:10]), meal)
