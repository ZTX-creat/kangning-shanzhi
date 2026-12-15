"""Daily planning for the local demo. Actor selection is not authentication."""
import json
import secrets
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from . import health_content, safety, service, storage
from .domain import ALLERGENS, CATALOG, TABOOS, now, today

HOME = {-1: "林女士", -2: "陈阿姨"}
PROVIDERS = {"邻里暖心助餐中心": "春晖社区食堂", "幸福里助餐站": "幸福里社区食堂"}
STEPS = ["已预订", "已接单", "备餐中", "已出餐"]


def stages(scene):
    return STEPS + (["配送中", "已送达"] if scene == "送餐到家" else ["已取餐"])
Scope = Literal["plan", "record", "order", "cancel", "limit"]


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    actor: StrictInt
    person: StrictInt
    kind: Literal["invite", "grant", "revoke", "leave", "plan", "record", "order", "cancel", "limit", "clear"]
    relation: Literal["子女", "配偶", "父母", "其他亲属"] = "其他亲属"
    provider: str = "邻里暖心助餐中心"
    scopes: list[Scope] = Field(default_factory=list, max_length=5)
    day: date = Field(default_factory=today)
    meal: Literal["breakfast", "lunch", "dinner"] = "lunch"
    revision: int = Field(default=0, ge=0)
    ids: list[StrictInt] = Field(default_factory=list, max_length=8)
    text: str = Field(default="", max_length=100)
    scene: Literal["自做", "家人做", "外出", "社区就餐", "送餐到家"] = "自做"
    portion: Literal["全部", "大半", "一半", "少量", "没吃", "不确定"] = "全部"
    limit_type: Literal["过敏", "禁忌"] = "过敏"


def people(db):
    return {**HOME, **{p["id"]: p["nickname"] for p in storage.get_residents(db)}}


def links(db, actor):
    return [dict(owner=r["owner"], helper=r["helper"], status=r["status"], relation=r["relation"] or "家属",
                 scopes=json.loads(r["scopes"])) for r in db.execute(
        "SELECT * FROM daily_links LEFT JOIN daily_relations USING(owner,helper) WHERE owner=? OR helper=?", (actor, actor))]


def access(db, actor, person, scope=None):
    names = people(db)
    service.require(actor in names and person in names, "找不到用餐人", 404)
    if actor == person:
        return
    grant = next((r for r in links(db, actor) if r["owner"] == person
                  and r["helper"] == actor and r["status"] == "active"), None)
    service.require(grant and (not scope or scope in grant["scopes"]), "请先获得本人授权", 403)


def entries(db, person):
    return [json.loads(r[0]) for r in db.execute(
        "SELECT data FROM daily_entries WHERE person=? ORDER BY day DESC", (person,))]


def profile(db, person):
    if person > 0:
        return service.resident_or_404(db, person)
    p = dict(id=person, allergies=[], taboos=[], diet_orders=[], texture="regular",
             capability="autonomous", chewing=0, swallowing=0)
    for row in entries(db, person):
        if row["kind"] == "limit":
            p["allergies" if row["limit_type"] == "过敏" else "taboos"].append(row["text"])
    return p


def allowed(p):
    if p["capability"] != "autonomous":
        return []
    return [i for i, dish in CATALOG.items()
            if safety.evaluate_dish(p, dish)["status"] == "allowed"]


def dashboard(db, actor, person):
    access(db, actor, person)
    p = profile(db, person)
    data = entries(db, person)
    if person > 0:
        for order in storage.get_orders(db, resident=person):
            if order["status"] != "cancelled":
                data.append(dict(day=order["date"], meal=order["meal"], kind="institution",
                                 scene="院内选餐", ids=[i["dish"] for i in order["items"]],
                                 text="", status=service.ORDER_STATUSES[order["status"]]["label"]))
        for item in storage.get_specials(db, resident=person, statuses=service.ACTIVE_SPECIAL_STATUSES):
            data.append(dict(day=item["date"], meal=item["meal"], kind="institution",
                             scene="院内特殊餐", ids=[], text="请联系护理人员", status="已安排"))
    reviews = [dict(value=r["value"], status=r["status"], author=r["author"],
                    time=r.get("reviewed_at") or r.get("created_at"))
               for r in storage.get_family_inputs(db, resident=person) if r.get("restriction")]
    return dict(today=today(), now=now(), people=people(db), links=links(db, actor), providers=PROVIDERS, reviews=reviews,
                person=person, actor=actor, entries=data, allowed=allowed(p),
                allergies=p["allergies"], taboos=p["taboos"], allergens=ALLERGENS,
                pending=list(p.get("pending_limits", {}).values()),
                options=list(TABOOS), preferences=p.get("preferences", []),
                recipes=[health_content.recipe_detail(d) | {"meals": d["meals"]} for d in CATALOG.values()])


def change(db, c):
    names = people(db)
    a, p = c.actor, c.person
    check = service.require
    check(a in names and p in names, "找不到用餐人", 404)
    if c.kind in ("invite", "grant", "revoke", "leave"):
        check(a != p, "请选择一位家人")
        owner, helper = (p, a) if c.kind in ("invite","leave") else (a, p)
        old = db.execute("SELECT status FROM daily_links WHERE owner=? AND helper=?",
                         (owner, helper)).fetchone()
        if c.kind == "invite":
            check(not old or old[0] == "revoked", "已提交申请或已获得授权")
            db.execute("INSERT OR REPLACE INTO daily_relations VALUES(?,?,?)", (owner,helper,c.relation))
        else:
            check(old and old[0] != "revoked", "没有可处理的申请")
        status = {"invite": "pending", "grant": "active", "revoke": "revoked", "leave":"revoked"}[c.kind]
        db.execute("INSERT OR REPLACE INTO daily_links VALUES (?,?,?,?)",
                   (owner, helper, status, json.dumps(c.scopes if status == "active" else [])))
        return
    kind = {"cancel": "order", "clear": "plan"}.get(c.kind, c.kind)
    access(db, a, p, "plan" if c.kind == "clear" else c.kind)
    person = profile(db, p)
    day, meal = c.day.isoformat(), c.meal
    if kind == "limit":
        allergy = c.limit_type == "过敏"
        check(c.text in (ALLERGENS if allergy else TABOOS), "请选择列表中的限制")
        day, meal = "", c.limit_type + c.text
        field = "allergies" if allergy else "taboos"
        check(c.text not in person[field], "该限制已存在")
        if p > 0:
            pending = person.setdefault("pending_limits", {})
            check(c.text not in pending.values(), "该限制正在审核")
            item = storage.add_family_input(db, dict(
                resident=p, author=names[a], relation="本人" if a == p else "授权家属",
                text=f"{names[p]} · 待核实{c.limit_type}：{c.text}", tags=[],
                restriction=field, value=c.text, channel="三餐", reviewed_by="", reviewed_at=""))
            pending[str(item["id"])] = c.text
            storage.save_resident(db, person)
            storage.log(db, f"daily:{a}", "提交限制复核", {"resident": p, "input": item["id"]})
            return
    elif kind == "record":
        check(0 <= (today() - c.day).days <= 365, "只能记录今天及过去一年的饮食")
        check(c.text or c.portion == "没吃", "请填写实际吃过的食物")
    else:
        service.check_work_day(c.day)
    key = (p, day, meal, kind)
    row = db.execute("SELECT revision,data FROM daily_entries WHERE person=? AND day=? AND meal=? AND kind=?",
                     key).fetchone()
    check(c.revision == (row[0] if row else 0), "这顿饭刚被修改，请刷新后再确认")
    previous = json.loads(row[1]) if row else {}
    value = dict(day=day, meal=meal, kind=kind, actor=a, revision=c.revision + 1,
                 updated=now().isoformat(), ids=[], text=c.text)
    if kind == "limit":
        value.update(limit_type=c.limit_type)
    elif kind == "record":
        value.update(portion=c.portion, text="" if c.portion == "没吃" else c.text)
    elif c.kind in ("cancel", "clear"):
        check(previous and not previous.get("removed"), "没有可取消的安排")
        if c.kind == "cancel":
            check(previous.get("status","已预订") == "已预订", "机构已接单，请联系供餐机构")
        value.update(removed=True)
    else:
        check(c.ids and len(set(c.ids)) == len(c.ids) and set(c.ids) <= set(allowed(person)),
              "请重新检查所选菜品与饮食限制")
        check(not storage.get_specials(db, resident=p, day=day, meal=meal,
                                       statuses=service.ACTIVE_SPECIAL_STATUSES), "本餐已安排特殊餐")
        check((kind == "order") == (c.scene in ("社区就餐", "送餐到家")), "用餐方式有误")
        value.update(ids=c.ids, scene=c.scene, text="")
        if kind == "order":
            check(p in HOME, "院内用户请使用院内选餐")
            check(not previous or previous.get("removed"), "本餐已有预订")
            check(c.scene != "送餐到家" or c.text, "请选择演示地址")
            check(c.text in ("", "春晖苑 1 号楼", "幸福里 2 号楼"), "请选择演示地址")
            check(c.provider in PROVIDERS, "请选择助餐机构")
            value.update(provider=c.provider, status="已预订", code=f"{secrets.randbelow(1000000):06}" if c.scene=="社区就餐" else "",
                         text=c.text if c.scene == "送餐到家" else PROVIDERS[c.provider],
                         total=6 * len(c.ids) + (3 if c.scene == "送餐到家" else 0))
    args = (*key, value["revision"], json.dumps(value, ensure_ascii=False))
    db.execute("INSERT OR REPLACE INTO daily_entries VALUES (?,?,?,?,?,?)", args)
    db.execute("INSERT INTO daily_history(person,actor,day,meal,kind,revision,data) VALUES (?,?,?,?,?,?,?)",
               (p, a, *args[1:]))


class Progress(BaseModel):
    role: Literal["kitchen"]
    provider: str
    day: date
    meal: Literal["breakfast","lunch","dinner"]
    person: StrictInt
    revision: StrictInt
    code: str = Field(default="",max_length=6)


def supply(db, day, provider):
    service.require(provider in PROVIDERS, "机构不存在", 404)
    orders = []
    for person, raw in db.execute("SELECT person,data FROM daily_entries WHERE day=? AND kind='order'", (day.isoformat(),)):
        order = json.loads(raw)
        if order.get("removed") or order.get("provider",next(iter(PROVIDERS))) != provider:
            continue
        steps = stages(order["scene"])
        status = order.get("status",steps[0])
        idx = steps.index(status)
        orders.append(dict(person=person, name=HOME[person], meal=order["meal"], scene=order["scene"],
                           dishes=[CATALOG[i]["name"] for i in order["ids"]], address=order["text"],
                           revision=order["revision"], status=status, verify=bool(order.get("code")),
                           next=steps[idx+1] if idx+1<len(steps) else ""))
    return orders


def progress(db, c):
    key = (c.person,c.day.isoformat(),c.meal)
    row = db.execute("SELECT data FROM daily_entries WHERE person=? AND day=? AND meal=? AND kind='order'",key).fetchone()
    order = json.loads(row[0]) if row else {}
    service.require(order and not order.get("removed") and c.provider in PROVIDERS and
                    order.get("provider",next(iter(PROVIDERS))) == c.provider, "找不到本机构订单",404)
    steps = stages(order["scene"])
    index = steps.index(order.get("status",steps[0])) + 1
    service.require(order["revision"] == c.revision and index<len(steps), "订单已更新，请刷新",409)
    service.require(set(order["ids"]) <= set(allowed(profile(db,c.person))), "饮食限制有变化，请先核实",409)
    if steps[index]=="已取餐" and order.get("code"):
        service.require(c.code == order["code"], "取餐码不正确", 400)
    order.update(status=steps[index], revision=c.revision+1, updated=now().isoformat())
    raw = json.dumps(order,ensure_ascii=False)
    db.execute("UPDATE daily_entries SET revision=?,data=? WHERE person=? AND day=? AND meal=? AND kind='order'",
               (c.revision+1,raw,*key))
    db.execute("INSERT INTO daily_history(person,actor,day,meal,kind,revision,data) VALUES (?,0,?,?,'order',?,?)",
               (*key,c.revision+1,raw))
    storage.log(db,"kitchen:"+c.provider,steps[index],dict(person=c.person,day=key[1],meal=c.meal))
