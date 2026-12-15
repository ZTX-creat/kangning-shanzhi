"""FastAPI application for 康宁膳知 · 智慧康养膳食与照护协同."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager, contextmanager
from datetime import date as Date, timedelta
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from . import assistant, care_messages, content_service, daily, service, storage, web_import
from .domain import CATALOG, MEALS, now, today

DIR = Path(__file__).resolve().parent
DIST = DIR.parent / "dist"
DEFAULT_DB = DIR.parent / "data" / "kangning.sqlite3"
Role = Literal["elder", "family", "care", "kitchen", "dietitian", "admin"]
Meal = Literal["breakfast", "lunch", "dinner"]


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    role: Role
    resident: StrictInt


class Booking(Action):
    date: Date
    meal: Meal
    items: list[StrictInt] = Field(min_length=1, max_length=8)
    textures: dict[int, str] = Field(default_factory=dict)
    note: str = Field(default="", max_length=120)
    quota_confirm: bool = False
    intent_note: str = Field(default="", max_length=120)


class OrderAction(Action):
    pass


class Advance(Action):
    status: Literal["cooking", "ready", "delivered"]


class Feedback(Action):
    order_id: StrictInt
    dish: StrictInt
    rating: StrictInt = Field(ge=-1, le=1)
    intake: StrictInt = Field(ge=0, le=100, multiple_of=25)
    reason: str = Field(default="", max_length=80)
    note: str = Field(default="", max_length=120)


class Favorite(Action):
    dish: StrictInt
    active: bool


class Profile(Action):
    capability: str | None = None
    texture: str | None = None
    allergies: list[str] | None = None
    diet_orders: list[str] | None = None
    taboos: list[str] | None = None
    chewing: StrictInt | None = Field(default=None, ge=0, le=4)
    swallowing: StrictInt | None = Field(default=None, ge=0, le=4)
    digestion: StrictInt | None = Field(default=None, ge=0, le=4)
    frailty: StrictInt | None = Field(default=None, ge=0, le=4)
    severity: StrictInt | None = Field(default=None, ge=0, le=4)
    tube_feeding: bool | None = None
    meds: list[str] | None = None
    outdoor_minutes: StrictInt | None = Field(default=None, ge=0, le=1440)
    bowel: str | None = None
    appetite: str | None = None
    weight: float | None = Field(default=None, ge=25, le=200)
    height: float | None = Field(default=None, ge=100, le=220)
    preferences: list[str] | None = None
    notes: str | None = Field(default=None, max_length=300)
    cognition: str | None = None
    mobility: str | None = None
    weight_loss: bool | None = None
    anemia: bool | None = None
    fever: bool | None = None
    fluid_low: bool | None = None


class Preferences(Action):
    preferences: list[str] = Field(default_factory=list, max_length=20)


class FamilyInput(Action):
    text: str = Field(min_length=1, max_length=300)
    tags: list[str] = Field(default_factory=list, max_length=8)
    author: str = Field(default="", max_length=30)
    relation: str = Field(default="", max_length=20)


class FamilyReview(Action):
    status: Literal["accepted", "rejected"]


class SearchBody(Action):
    text: str = Field(min_length=1, max_length=120)
    date: Date
    meal: Meal


class RequestBody(Action):
    text: str = Field(default="", max_length=120)
    desired: str = Field(min_length=1, max_length=40)
    category: str = Field(default="其他", max_length=10)
    date: Date
    meal: Meal
    reason: str = Field(default="", max_length=160)
    alternatives: list[StrictInt] = Field(default_factory=list, max_length=5)
    source: str = Field(default="search", max_length=10)


class RequestReply(Action):
    status: Literal["accepted", "substituted", "rejected"]
    reply: str = Field(min_length=1, max_length=200)
    alternative_dish: StrictInt | None = None
    alternative_date: str = Field(default="", max_length=10)
    add_to_menu: bool = False


class AdjustmentBody(Action):
    order_id: StrictInt
    items: list[StrictInt] = Field(min_length=1, max_length=8)
    textures: dict[int, str] = Field(default_factory=dict)
    reason: str = Field(min_length=1, max_length=160)


class AdjustmentDecision(Action):
    status: Literal["accepted", "rejected"]
    reply: str = Field(min_length=1, max_length=200)


class SpecialItem(BaseModel):
    dish: StrictInt
    texture: str
    note: str = Field(default="", max_length=80)


class SpecialBody(Action):
    date: Date
    meal: Meal
    diet: str
    texture: str
    items: list[SpecialItem] = Field(default_factory=list, max_length=8)
    note: str = Field(default="", max_length=160)


class SpecialAdvance(Action):
    status: Literal["cooking", "ready", "checked", "delivered"]


class SpecialCheck(Action):
    code: str = Field(min_length=1, max_length=40)


class MenuBody(Action):
    date: Date
    meal: Meal
    items: list[StrictInt] = Field(min_length=1, max_length=40)


class MenuPublish(MenuBody):
    token: str = Field(min_length=16)
    acknowledge: bool = False
    override_reason: str = Field(default="", max_length=200)


class MenuSuggest(Action):
    date: Date
    meal: Meal


class OutreachBody(Action):
    date: Date
    meal: Meal
    status: Literal["contacted", "refused", "ill", "forgot", "skip"]
    note: str = Field(default="", max_length=200)


class QuotaBody(Action):
    diet: str
    note: str = Field(default="", max_length=120)
    date: Date | None = None


class VideoBody(Action):
    video: str
    action: Literal["play", "complete", "dismiss"]
    trigger: str = Field(default="", max_length=40)


class VideoPush(Action):
    video: str
    trigger: str = Field(default="care_push", max_length=40)
    note: str = Field(default="", max_length=120)


class RuleBody(Action):
    kind: Literal["texture", "nutrition"]
    from_dish: StrictInt
    to_dish: StrictInt
    nutrient: str = Field(default="", max_length=20)
    rationale: str = Field(min_length=1, max_length=300)


class RuleDecision(Action):
    status: Literal["approved", "disabled"]


class NoteBody(Action):
    date: Date
    meal: Meal
    text: str = Field(min_length=1, max_length=400)


class SettingsBody(Action):
    model: dict | None = None
    quota: dict | None = None
    menu: dict | None = None


class ContentFavorite(Action):
    kind: Literal["article", "dish", "video"]
    content_id: str = Field(min_length=1, max_length=80)
    active: bool


class ContentView(Action):
    kind: Literal["article", "dish", "video"]
    content_id: str = Field(min_length=1, max_length=80)
    action: Literal["view", "read", "complete"] = "view"


class ContentAssign(Action):
    kind: Literal["article", "video"]
    content_id: str = Field(min_length=1, max_length=80)
    note: str = Field(default="", max_length=120)


class ContentStatus(Action):
    status: Literal["assigned", "read", "completed", "dismissed"]


class ContentReview(Action):
    status: Literal["published", "draft", "expired"]


class AssistantChat(Action):
    message: str = Field(min_length=1, max_length=600)
    date: Date | None = None
    meal: Meal = "lunch"


class AssistantFeedback(Action):
    message_id: StrictInt
    value: Literal["up", "down"]


class CareMessageBody(Action):
    text: str = Field(min_length=1, max_length=300)


class WebImportBody(Action):
    url: str = Field(min_length=8, max_length=1000)
    category: str = Field(default="nutrition", max_length=30)


def create_app(database: str | Path | None = None) -> FastAPI:
    path = database or os.getenv("KANGNING_DB") or os.getenv("SHANZHI_DB") or DEFAULT_DB
    platform = None
    if database is None and os.getenv("SHANZHI_ACCOUNT_PORTAL","1") == "1":
        os.environ.setdefault("SHANZHI_DATABASE_URL", "sqlite:///" + Path(path).resolve().as_posix())
        from .accounts import main as platform
        from . import unified

    @asynccontextmanager
    async def lifespan(_):
        storage.initialize(path)
        if platform:
            if platform.engine.url.database == Path(path).resolve().as_posix():
                unified.import_accounts(path, DIR.parent / "yishan" / "var" / "yishan.db")
            platform.initialize()
        yield

    api = FastAPI(title="康宁膳知 · 智慧康养膳食与照护协同", lifespan=lifespan)
    if platform:
        from fastapi.responses import RedirectResponse
        unified.library.additional_articles = lambda: unified.care_articles(path)
        @api.get("/dishes/{photo_id:int}.webp", include_in_schema=False)
        def catalog_image(photo_id: int):
            service.require(photo_id in CATALOG, "图片不存在", 404)
            return FileResponse(DIST / "dishes" / f"{photo_id}.webp")

        platform.register(api)
        api.include_router(unified.router)

        @api.get("/app/{legacy:path}")
        def old_bookmark(legacy: str):
            return RedirectResponse("/")

    @contextmanager
    def action(body: Action, *roles: str, allow_home=False):
        service.require(body.role in roles, "当前角色无权执行此操作", 403)
        with storage.session(path, write=True) as db:
            resident = consultation_profile(db, body.role, body.resident) if allow_home else service.resident_or_404(db, body.resident)
            yield db, resident

    def consultation_profile(db, role, person):
        if person in daily.HOME:
            service.require(role == "elder", "请使用本人身份", 403)
            return daily.profile(db, person) | {"nickname": daily.HOME[person], "home": True}
        return service.resident_or_404(db, person)

    @api.get("/api/daily/knowledge")
    def home_knowledge(person:int=-1):
        with storage.session(path) as db:
            service.require(person in daily.HOME,"请选择居家身份",404)
            marks = {(r["kind"],r["content_id"]) for r in storage.get_content_favorites(db,person)}
            return [dict(a,liked=("like",str(a["id"])) in marks,favorite=("article",str(a["id"])) in marks)
                    for a in content_service._article_summaries(db, "elder")]

    @api.post("/api/daily/article/{article_id}")
    def mark_article(article_id:int, person:int, kind:Literal["like","article"], active:bool):
        with storage.session(path,write=True) as db:
            consultation_profile(db,"elder",person)
            service.require(content_service._article_visible(db,article_id,"elder"),"文章已下架",404)
            storage.toggle_content_favorite(db,person,kind,str(article_id),active)
        return {"ok":True}

    @api.exception_handler(RequestValidationError)
    async def invalid_request(_, error):
        field = str(error.errors()[0]["loc"][-1])
        return JSONResponse({"detail": f"请检查提交内容、长度及格式（{field}）"}, status_code=422)

    @api.get("/api/health")
    def health():
        return {"ok": True, "app": "康宁膳知", "version": "2.0.0", "now": now().isoformat(),
                "today": today().isoformat(), "catalog": len(CATALOG), "accounts": bool(platform)}

    @api.get("/api/daily")
    def daily_view(actor: int, person: int):
        with storage.session(path) as db:
            return daily.dashboard(db, actor, person)

    @api.post("/api/daily")
    def daily_change(body: daily.Change):
        with storage.session(path, write=True) as db:
            daily.change(db, body)
        return {"ok": True}

    @api.get("/api/daily/supply")
    def supply(day: Date, provider: str, role: Role):
        service.require(role == "kitchen", "仅配餐端可处理", 403)
        with storage.session(path) as db:
            return daily.supply(db, day, provider)

    @api.post("/api/daily/supply")
    def progress(body: daily.Progress):
        with storage.session(path, write=True) as db:
            daily.progress(db, body)
        return {"ok": True}

    @api.get("/api/state")
    def state(resident: int = 1, date: Date | None = None, meal: Meal = "lunch",
              role: Role = "elder"):
        day = date or today() + timedelta(days=1)
        with storage.session(path) as db:
            return JSONResponse(service.build_state(
                db, role=role, resident_id=resident, day=day, meal=meal),
                headers={"Cache-Control": "no-store"})

    @api.get("/api/experiment")
    def experiment():
        report = DIR / "experiment_report.json"
        service.require(report.is_file(), "尚未生成实验报告", 404)
        return FileResponse(report, media_type="application/json",
                            headers={"Cache-Control": "no-store"})

    @api.get("/credits/photos", include_in_schema=False)
    def photos():
        credits = DIR.parent / "docs" / "photos.md"
        service.require(credits.is_file(), "暂时无法读取图片来源", 404)
        return FileResponse(credits, media_type="text/plain; charset=utf-8")

    @api.post("/api/order")
    def order(body: Booking):
        with action(body, "elder", "care", "admin") as (db, resident):
            result = service.place_order(
                db, role=body.role, resident=resident, day=body.date, meal=body.meal,
                dish_ids=body.items, textures=body.textures, note=body.note,
                quota_confirm=body.quota_confirm, intent_note=body.intent_note)
        return result

    @api.post("/api/orders/{order_id}/confirm")
    def confirm(order_id: int, body: OrderAction):
        with action(body, "care", "admin") as (db, resident):
            return service.confirm_order(db, order_id=order_id, role=body.role,
                                         actor_resident=resident["id"])

    @api.post("/api/orders/{order_id}/cancel")
    def cancel(order_id: int, body: OrderAction):
        with action(body, "elder", "care", "admin") as (db, resident):
            return service.cancel_order(db, order_id=order_id, role=body.role,
                                        actor_resident=resident["id"])

    @api.post("/api/orders/{order_id}/advance")
    def advance(order_id: int, body: Advance):
        with action(body, "kitchen", "admin") as (db, resident):
            return service.advance_order(db, order_id=order_id, status=body.status,
                                         role=body.role, actor_resident=resident["id"])

    @api.post("/api/feedback")
    def feedback(body: Feedback):
        with action(body, "elder", "care", "admin") as (db, resident):
            return service.record_feedback(
                db, role=body.role, actor_resident=resident["id"], order_id=body.order_id,
                dish_id=body.dish, rating=body.rating, intake=body.intake,
                reason=body.reason, note=body.note)

    @api.post("/api/favorite")
    def favorite(body: Favorite):
        with action(body, "elder", "care") as (db, resident):
            service.require(body.dish in CATALOG, "菜品不存在", 404)
            storage.toggle_favorite(db, resident["id"], body.dish, body.active)
            storage.toggle_content_favorite(db, resident["id"], "dish", str(body.dish), body.active)
            if body.active and resident.get("capability") == "autonomous":
                storage.add_event(db, resident["id"], body.dish, "favorite", 4.0,
                                  meta={"source": "elder"})
            storage.log(db, f"{body.role}:{resident['id']}", "收藏菜品",
                        {"dish": body.dish, "active": body.active})
        return {"ok": True}

    @api.post("/api/profile")
    def profile(body: Profile):
        with action(body, "care", "dietitian", "admin") as (db, resident):
            changes = body.model_dump(exclude_none=True, exclude={"role", "resident"})
            return service.update_profile(db, resident=resident, role=body.role,
                                          actor_resident=resident["id"], changes=changes)

    @api.post("/api/preferences")
    def preferences(body: Preferences):
        with action(body, "elder", "care", "dietitian", "admin") as (db, resident):
            return service.update_preferences(db, resident=resident, role=body.role,
                                              preferences=body.preferences)

    @api.post("/api/family-input")
    def family_input(body: FamilyInput):
        with action(body, "family", "care", "admin") as (db, resident):
            family = resident.get("family", {})
            return service.add_family_input(
                db, resident=resident, role=body.role,
                author=body.author or family.get("name", "家属"),
                relation=body.relation or family.get("relation", ""),
                text=body.text, tags=body.tags)

    @api.post("/api/family-input/{item_id}/review")
    def family_review(item_id: int, body: FamilyReview):
        with action(body, "care", "dietitian", "admin") as (db, resident):
            return service.review_family_input(db, item_id=item_id, role=body.role,
                                               actor_resident=resident["id"], status=body.status)

    @api.post("/api/search")
    def search(body: SearchBody):
        with action(body, "elder", "family", "care", "admin") as (db, resident):
            return service.search(db, resident=resident, role=body.role, text=body.text,
                                  day=body.date, meal=body.meal)

    @api.post("/api/request")
    def request(body: RequestBody):
        with action(body, "elder", "family", "care", "admin") as (db, resident):
            return service.create_request(
                db, resident=resident, role=body.role, desired=body.desired, text=body.text,
                category=body.category, day=body.date, meal=body.meal, reason=body.reason,
                alternatives=body.alternatives, source=body.source)

    @api.post("/api/requests/{request_id}/reply")
    def request_reply(request_id: int, body: RequestReply):
        with action(body, "kitchen", "admin", "dietitian") as (db, resident):
            return service.reply_request(
                db, request_id=request_id, role=body.role, actor_resident=resident["id"],
                status=body.status, reply=body.reply,
                alternative_dish=body.alternative_dish,
                alternative_date=body.alternative_date, add_to_menu=body.add_to_menu)

    @api.post("/api/adjustment")
    def adjustment(body: AdjustmentBody):
        with action(body, "care", "dietitian", "admin") as (db, resident):
            return service.create_adjustment(
                db, resident=resident, role=body.role, order_id=body.order_id,
                dish_ids=body.items, textures=body.textures, reason=body.reason)

    @api.post("/api/adjustments/{adjustment_id}/decide")
    def adjustment_decide(adjustment_id: int, body: AdjustmentDecision):
        with action(body, "kitchen", "admin") as (db, resident):
            return service.decide_adjustment(
                db, adjustment_id=adjustment_id, role=body.role,
                actor_resident=resident["id"], status=body.status, reply=body.reply)

    @api.post("/api/special")
    def special(body: SpecialBody):
        with action(body, "care", "dietitian", "admin") as (db, resident):
            return service.create_special(
                db, resident=resident, role=body.role, day=body.date, meal=body.meal,
                diet=body.diet, texture=body.texture,
                items=[item.model_dump() for item in body.items], note=body.note)

    @api.post("/api/specials/{special_id}/advance")
    def special_advance(special_id: int, body: SpecialAdvance):
        with action(body, "kitchen", "admin") as (db, resident):
            return service.advance_special(db, special_id=special_id, role=body.role,
                                           actor_resident=resident["id"], status=body.status)

    @api.post("/api/specials/{special_id}/check")
    def special_check(special_id: int, body: SpecialCheck):
        with action(body, "kitchen", "admin") as (db, resident):
            return service.check_special(db, special_id=special_id, role=body.role,
                                         actor_resident=resident["id"], code=body.code)

    @api.post("/api/menu/preview")
    def menu_preview(body: MenuBody):
        with action(body, "kitchen", "dietitian", "admin") as (db, _):
            return service.preview_menu(db, body.date.isoformat(), body.meal, body.items)

    @api.post("/api/menu/publish")
    def menu_publish(body: MenuPublish):
        with action(body, "kitchen", "dietitian", "admin") as (db, resident):
            return service.publish_menu(
                db, role=body.role, actor_resident=resident["id"], day=body.date,
                meal=body.meal, items=body.items, token=body.token,
                acknowledge=body.acknowledge, override_reason=body.override_reason)

    @api.post("/api/menu/suggest")
    def menu_suggest(body: MenuSuggest):
        with action(body, "kitchen", "dietitian", "admin") as (db, _):
            return service.suggest_menu(db, day=body.date, meal=body.meal)

    @api.post("/api/outreach")
    def outreach(body: OutreachBody):
        with action(body, "care", "admin") as (db, resident):
            return service.record_outreach(db, resident=resident, role=body.role,
                                           day=body.date, meal=body.meal,
                                           status=body.status, note=body.note)

    @api.post("/api/quota")
    def quota(body: QuotaBody):
        with action(body, "care", "dietitian", "admin") as (db, resident):
            return service.grant_quota(db, resident=resident, role=body.role,
                                       diet=body.diet, note=body.note, day=body.date)

    @api.post("/api/video")
    def video(body: VideoBody):
        with action(body, "elder", "family", "care", "admin") as (db, resident):
            return service.video_event(db, resident=resident, role=body.role,
                                       video_id=body.video, action=body.action,
                                       trigger=body.trigger)

    @api.post("/api/video/push")
    def video_push(body: VideoPush):
        with action(body, "care", "dietitian", "admin") as (db, resident):
            return service.push_video(db, resident=resident, role=body.role,
                                      video_id=body.video, trigger=body.trigger,
                                      note=body.note)

    @api.post("/api/rules")
    def rules(body: RuleBody):
        with action(body, "dietitian", "admin") as (db, resident):
            return service.create_rule(
                db, role=body.role, actor_resident=resident["id"], kind=body.kind,
                from_dish=body.from_dish, to_dish=body.to_dish,
                nutrient=body.nutrient, rationale=body.rationale)

    @api.post("/api/rules/{rule_id}")
    def rule_decision(rule_id: int, body: RuleDecision):
        with action(body, "dietitian", "admin") as (db, resident):
            return service.decide_rule(db, rule_id=rule_id, role=body.role,
                                       actor_resident=resident["id"], status=body.status)

    @api.post("/api/notes")
    def notes(body: NoteBody):
        with action(body, "elder", "family", "care", "dietitian", "admin") as (db, resident):
            return service.create_note(db, role=body.role, actor_resident=resident["id"],
                                       day=body.date, meal=body.meal, text=body.text)

    @api.post("/api/notes/{note_id}/done")
    def note_done(note_id: int, body: Action):
        with action(body, "care", "dietitian", "admin") as (db, resident):
            return service.complete_note(db, note_id=note_id, role=body.role,
                                         actor_resident=resident["id"])

    @api.get("/api/content/article/{article_id}")
    def content_article(article_id: int, role: Role = "elder", resident: int = 1):
        with storage.session(path) as db:
            consultation_profile(db, role, resident)
            try:
                result = content_service.article_detail(db, article_id, role, resident)
                result["liked"] = storage.is_content_favorite(db,resident,"like",str(article_id))
                return result
            except ValueError as error:
                raise HTTPException(status_code=404, detail=str(error)) from error

    @api.get("/api/content/recipe/{dish_id}")
    def content_recipe(dish_id: int, role: Role = "elder", resident: int = 1,
                       date: Date | None = None, meal: Meal = "lunch"):
        day = date or today() + timedelta(days=1)
        with storage.session(path) as db:
            resident_row = service.resident_or_404(db, resident)
            try:
                return content_service.recipe_detail(db, dish_id, role, resident_row, day, meal)
            except ValueError as error:
                raise HTTPException(status_code=404, detail=str(error)) from error

    @api.get("/api/content/search")
    def content_search(q: str = "", role: Role = "elder", resident: int = 1,
                       date: Date | None = None):
        day = date or today() + timedelta(days=1)
        with storage.session(path) as db:
            resident_row = service.resident_or_404(db, resident)
            if role == "kitchen":
                return {"query": q, "articles": [], "recipes": [], "videos": []}
            return content_service.search_content(db, q, role, resident_row, day)

    @api.post("/api/content/favorite")
    def content_favorite(body: ContentFavorite):
        with action(body, "elder", "family", "care", "dietitian", "admin") as (db, resident):
            try:
                return content_service.toggle_favorite(
                    db, resident=resident, role=body.role, kind=body.kind,
                    content_id=body.content_id, active=body.active)
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error

    @api.post("/api/content/view")
    def content_view(body: ContentView):
        with action(body, "elder", "family", "care", "dietitian", "admin") as (db, resident):
            try:
                return content_service.record_view(
                    db, resident=resident, role=body.role, kind=body.kind,
                    content_id=body.content_id, action=body.action)
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error

    @api.post("/api/content/assign")
    def content_assign(body: ContentAssign):
        with action(body, "care", "dietitian", "admin") as (db, resident):
            try:
                return content_service.assign_content(
                    db, resident=resident, role=body.role, kind=body.kind,
                    content_id=body.content_id, note=body.note)
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error

    @api.post("/api/content/assignments/{assignment_id}/status")
    def content_assignment_status(assignment_id: int, body: ContentStatus):
        with action(body, "elder", "family", "care", "dietitian", "admin") as (db, resident):
            try:
                return content_service.set_assignment_status(
                    db, resident=resident, role=body.role, assignment_id=assignment_id,
                    status=body.status)
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error

    @api.post("/api/content/article/{article_id}/review")
    def content_review(article_id: int, body: ContentReview):
        with action(body, "dietitian", "admin") as (db, resident):
            try:
                return content_service.review_article(
                    db, role=body.role, actor_resident=resident["id"],
                    article_id=article_id, status=body.status)
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error

    @api.post("/api/content/import-url")
    def content_import_url(body: WebImportBody):
        with action(body, "dietitian", "admin") as (db, resident):
            try:
                return web_import.import_url(
                    db, role=body.role, url=body.url, category=body.category)
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error

    @api.post("/api/assistant/chat")
    def assistant_chat(body: AssistantChat):
        with action(body, "elder", "family", "care", "dietitian", "admin", allow_home=True) as (db, resident):
            day = body.date or today() + timedelta(days=1)
            try:
                return assistant.chat(
                    db, role=body.role, resident=resident, day=day, meal=body.meal,
                    message=body.message)
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error

    @api.get("/api/assistant/history")
    def assistant_history(role: Role = "elder", resident: int = 1):
        with storage.session(path) as db:
            consultation_profile(db, role, resident)
            service.require(role != "kitchen", "配餐端不能使用 AI 膳食助手", 403)
            try:
                return assistant.history(db, role=role, resident_id=resident)
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error

    @api.post("/api/assistant/clear")
    def assistant_clear(body: Action):
        with action(body, "elder", "family", "care", "dietitian", "admin", allow_home=True) as (db, resident):
            try:
                return assistant.clear_history(db, role=body.role, resident_id=resident["id"])
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error

    @api.post("/api/assistant/feedback")
    def assistant_feedback(body: AssistantFeedback):
        with action(body, "elder", "family", "care", "dietitian", "admin") as (db, resident):
            try:
                return assistant.feedback(
                    db, role=body.role, resident_id=resident["id"],
                    message_id=body.message_id, value=body.value)
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error

    @api.get("/api/care-messages")
    def care_message_list(role: Role = "elder", resident: int = 1):
        with storage.session(path) as db:
            resident_row = service.resident_or_404(db, resident)
            service.require(role in care_messages.ALLOWED_ROLES, "该角色不能查看私密关怀留言", 403)
            try:
                return care_messages.list_messages(db, resident=resident_row, role=role)
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error

    @api.post("/api/care-messages")
    def care_message_send(body: CareMessageBody):
        with action(body, "elder", "family", "care", "admin") as (db, resident):
            try:
                return care_messages.send_message(
                    db, resident=resident, role=body.role, text=body.text)
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error

    @api.post("/api/care-messages/read")
    def care_message_read(body: Action):
        with action(body, "elder", "family", "care", "admin") as (db, resident):
            try:
                return care_messages.list_messages(db, resident=resident, role=body.role)
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error

    @api.post("/api/settings")
    def settings(body: SettingsBody):
        with action(body, "admin") as (db, resident):
            changes = body.model_dump(exclude_none=True, exclude={"role", "resident"})
            return service.update_settings(db, role=body.role,
                                           actor_resident=resident["id"], changes=changes)

    if platform:
        # The original offline fixtures accept simulated actors. Keep them out of account mode.
        def keep_route(route):
            path = getattr(route, "path", None)
            if path is None:
                # Newer FastAPI wraps routers included via include_router in objects without .path.
                # In account mode those wrappers only contain account routes, so keep them.
                return True
            return not path.startswith("/api/") or path == "/api/health" or path.startswith("/api/account/")

        api.router.routes[:] = [route for route in api.router.routes if keep_route(route)]

    @api.get("/{path:path}")
    def frontend(path: str):
        service.require(path != "api" and not path.startswith("api/"), "未找到此接口", 404)
        asset = (DIST / path).resolve()
        service.require(asset.is_relative_to(DIST.resolve()), "未找到此文件", 404)
        if asset.is_file():
            return FileResponse(asset)
        service.require(not asset.suffix and (DIST / "index.html").is_file(), "未找到此页面", 404)
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})

    return api


app = create_app()
