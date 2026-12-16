"""Optional local notifications on the Windows computer running Shanzhi."""
import logging
import os
import subprocess
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from threading import Event, Thread

from sqlalchemy import select
from .accounts.db import SessionLocal
from .accounts.models import User, MealOrder, OrderStatus, Menu, MenuStatus
from .accounts.dining_models import DiningOrder, DiningOffer
from .accounts.personal_models import PersonalMealPlan, PersonalFoodRecord
from .accounts.services.dining import context
from .accounts.services.supplier import effective_menu
from .accounts.services.care import CareMeal
from .domain import slot_serve

MESSAGES = {"test":"膳知桌面提醒测试", "meal":"快到用餐时间了，请打开膳知查看安排。",
            "deadline":"选餐即将截止，请打开膳知核对。", "timer":"厨房计时结束，请查看。",
            "task":"您有一项到期提醒，请打开膳知查看。"}


def notify(kind):
    # Keep private text and user input out of the shell and the lock screen.
    script = """
$ErrorActionPreference='Stop'
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType=WindowsRuntime] | Out-Null
$xml = [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType=WindowsRuntime]::new()
$xml.LoadXml('<toast><visual><binding template="ToastGeneric"><text>膳知</text><text>MESSAGE</text></binding></visual></toast>')
$toast=[Windows.UI.Notifications.ToastNotification]::new($xml)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Microsoft.Windows.PowerShell').Show($toast)
""".replace("MESSAGE", MESSAGES[kind])
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                   timeout=10, capture_output=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW)


def due(db, book, now):
    person = book.person
    user = db.get(User, book.account)
    if not user or not user.is_active or not user.elder or user.elder.id != person:
        return
    for t in book.content.get("tasks", []):
        if t.get("due") and not t.get("done"):
            when = datetime.fromisoformat(t["due"]).astimezone().replace(tzinfo=None)
            if when <= now < when + timedelta(minutes=5):
                yield ("timer" if t["text"].startswith("厨房计时") else "task", t["due"])
    day = now.date()
    orders = db.scalars(select(MealOrder).filter_by(elder_id=person, menu_date=day)
                        .where(MealOrder.status != OrderStatus.cancelled)).all()
    recorded = set(db.scalars(select(PersonalFoodRecord.meal_type).filter_by(profile_id=person, record_date=day)))
    for o in orders:
        serve = slot_serve(day, o.meal_type.value).replace(tzinfo=None)
        if o.meal_type.value in recorded or not serve - timedelta(minutes=10) <= now < serve:
            continue
        delivery, care = db.get(DiningOrder, o.id), db.get(CareMeal, o.id)
        if (delivery and delivery.status in ("cancelled", "completed")) or (care and care.hold):
            continue
        yield ("meal", serve.isoformat())
    ctx = context(db, person)
    if not ctx["active"] or not ctx["bound"]:
        return
    for date in (day, day + timedelta(days=1)):
        taken = set(db.scalars(select(MealOrder.meal_type).filter_by(elder_id=person, menu_date=date)
                              .where(MealOrder.status != OrderStatus.cancelled)))
        planned = set(db.scalars(select(PersonalMealPlan.meal_type).filter_by(profile_id=person, plan_date=date)))
        menus = db.scalars(select(Menu).join(DiningOffer, DiningOffer.menu_id == Menu.id).where(
            DiningOffer.institution_id == ctx["institution_id"], DiningOffer.active.is_(True), Menu.menu_date == date))
        for menu in menus:
            if menu.meal_type in taken or menu.meal_type.value in planned or (date == day and menu.meal_type.value in recorded):
                continue
            m = effective_menu(db, menu, ctx["institution_id"])
            if (m.status == MenuStatus.published and not m.locked_at and
                    now < m.deadline_at <= now + timedelta(minutes=30) and
                    any(not i.removed_at and i.remain != 0 for i in m.items)):
                yield ("deadline", m.deadline_at.isoformat())


def monitor(stop):
    from .companion import Notebook
    sent = {}
    while not stop.wait(15):
        now = datetime.now()
        sent = {key: value for key, value in sent.items() if now - value < timedelta(days=1)}
        try:
            with SessionLocal() as db:
                pending = {(book.account, *event) for book in db.scalars(
                    select(Notebook).where(Notebook.content["desktop"].as_boolean().is_(True)))
                    for event in due(db, book, now)}
            for key in pending - sent.keys():
                notify(key[1])
                sent[key] = now
        except Exception:
            logging.exception("Meal notification failed")
            stop.wait(45)


@asynccontextmanager
async def lifespan(app):
    stop = Event()
    if os.name == "nt":
        worker = Thread(target=monitor, args=(stop,), daemon=True)
        worker.start()
    try:
        yield
    finally:
        stop.set()
        if os.name == "nt":
            worker.join(2)
