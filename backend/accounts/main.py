"""Attach account, nutrition and meal services directly to the Shanzhi API."""
from .db import SessionLocal, engine
from .migrate import ensure_schema
from .models import Base
from .routers import (adjustments, admin, auth, dicts, dishes, elders, menus, nurse,
                      orders, recommend, summary, dining, personal, institutions,
                      family, library, supplier, nutrition, governance)
from .seed import seed_all
from .dining_seed import seed_dining
from .services.nutrition import seed_knowledge
from .institution_seed import seed_institutions
from .catalog import import_recipes


def initialize():
    Base.metadata.create_all(bind=engine)
    ensure_schema()
    with SessionLocal() as db:
        seed_all(db)
        seed_dining(db)
        seed_institutions(db)
        seed_knowledge(db)
        import_recipes(db)


def register(api):
    for module in (nutrition, governance, supplier, library, family, institutions,
                   personal, dining, auth, elders, dishes, menus, recommend,
                   orders, summary, adjustments, admin, dicts, nurse):
        api.include_router(module.router)
