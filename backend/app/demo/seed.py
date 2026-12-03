"""Первичное наполнение: магазин инструмента «ИнструментПро» (встроенный эмулятор WooCommerce на 1 560 позиций),
4 шаблона поставщиков и история запусков за последние две недели, чтобы дашборд и история выглядели как в рабочем проекте.
История отключается переменной SEED_HISTORY=0 (так работают автотесты)."""
from __future__ import annotations

import os
import random
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..mock_store.router import DEMO_CK, DEMO_CS
from ..models import MockProduct, Profile, Run, RunItem, Store, StoreProduct, utcnow
from ..services import settings_store
from ..services.differ import compute_stats
from .catalog import generate_catalog

STORE_NAME = "ИнструментПро · интернет-магазин"

DEMO_PROFILES = [
    {
        "name": "ТехноСнаб: основной прайс (РРЦ + остатки)",
        "source_type": "file",
        "mapping": {"sku": "Артикул", "name": "Наименование товара", "price": "РРЦ, руб.",
                    "purchase_price": "Цена закупки, руб.", "quantity": "Наличие", "currency": None},
        "rules": {"price_source": "price", "round_mode": "none", "max_change_percent": 50, "min_margin_percent": 15},
    },
    {
        "name": "ГлобалТулс: импорт, цены в USD",
        "source_type": "file",
        "mapping": {"sku": "Код товара", "name": "Номенклатура", "price": None, "purchase_price": "Цена, USD",
                    "quantity": "Остаток на складе", "currency": None},
        "rules": {"price_source": "purchase", "currency": "USD", "markup_percent": 45, "currency_buffer_percent": 2,
                  "round_mode": "end90", "min_margin_percent": 25, "max_change_percent": 60},
    },
    {
        "name": "1С:УТ 11: обмен цен и остатков",
        "source_type": "commerceml",
        "mapping": {"sku": "Артикул", "name": "Наименование", "price": "Цена", "purchase_price": None,
                    "quantity": "Остаток", "currency": "Валюта"},
        "rules": {"price_source": "price", "round_mode": "none", "max_change_percent": 40},
    },
    {
        "name": "Склад-Партнер: прайс по ссылке",
        "source_type": "url",
        "source_url": "/feeds/sklad-partner/price.xlsx",
        "schedule_cron": "0 6 * * *",
        "mapping": {"sku": "Артикул", "name": "Наименование товара", "price": "РРЦ, руб.",
                    "purchase_price": "Цена закупки, руб.", "quantity": "Наличие", "currency": None},
        "rules": {"price_source": "purchase", "markup_percent": 40, "round_mode": "10", "max_change_percent": 50,
                  "min_margin_percent": 20},
    },
]


def fill_mock_products(db: Session) -> int:
    db.execute(delete(MockProduct))
    parents: dict[str, MockProduct] = {}
    count = 0
    for it in generate_catalog():
        if it.kind == "variable":
            p = MockProduct(type="variable", name=it.name, sku=it.sku, category=it.category, manage_stock=False)
            db.add(p)
            db.flush()
            parents[it.sku] = p
            continue
        parent = parents.get(it.parent_sku) if it.parent_sku else None
        db.add(MockProduct(type="variation" if parent else "simple", parent_id=parent.id if parent else 0,
                           name=it.name, sku=it.sku, category=it.category, regular_price=str(int(it.price)),
                           stock_quantity=it.stock, manage_stock=True, attribute=it.attribute))
        count += 1
    db.commit()
    return count


def seed(db: Session) -> None:
    if db.scalar(select(Store.id).limit(1)) is not None:
        return
    fill_mock_products(db)
    store = Store(name=STORE_NAME, type="demo",
                  config={"consumer_key": DEMO_CK, "consumer_secret": DEMO_CS})
    db.add(store)
    db.flush()
    onec_id = None
    for p in DEMO_PROFILES:
        prof = Profile(store_id=store.id, **p)
        db.add(prof)
        db.flush()
        if p["source_type"] == "commerceml":
            onec_id = prof.id
    db.commit()
    settings_store.set_(db, "onec_profile_id", onec_id)
    seed_history(db)


def reset_demo(db: Session) -> None:
    """Возвращает демо-магазин в исходное состояние (цены, остатки), очищает историю запусков."""
    db.execute(delete(Run))
    fill_mock_products(db)
    for s in db.scalars(select(Store).where(Store.type == "demo")).all():
        db.execute(delete(StoreProduct).where(StoreProduct.store_id == s.id))
        s.last_sync_at, s.products_count = None, 0
    db.commit()
    seed_history(db)


# --- история запусков ----------------------------------------------------------------------------------------------
# (профиль, дней назад, час по Москве, триггер, позиций к изменению, итог)
HISTORY_PLAN = [
    (1, 13, 10, "manual", 1180, "applied"), (3, 12, 19, "1c", 240, "applied"), (2, 11, 15, "manual", 210, "applied"),
    (1, 6, 11, "manual", 1240, "applied"), (3, 9, 19, "1c", 186, "applied"), (3, 7, 19, "1c", 205, "applied"),
    (2, 4, 16, "manual", 220, "applied_with_errors"), (3, 3, 19, "1c", 231, "applied"), (2, 2, 12, "manual", 214, "rolled_back"),
    (3, 1, 19, "1c", 198, "applied"),
] + [(4, d, 6, "schedule", 0, "applied" if d not in (8, 5) else "preview") for d in range(13, 0, -1)]
FILES = {1: "Прайс_ТехноСнаб_{d}.xlsx", 2: "GlobalTools_price_USD_{d}.csv", 3: "import.xml, offers.xml", 4: "price.xlsx (по ссылке)"}
APPLY_ERRORS = ["Сайт не ответил за 30 с (504 Gateway Timeout), 3 попытки", "WooCommerce: product_invalid_id, товар удален на сайте"]


def _pretty(v: float) -> float:
    return float(int(v / 10) * 10 + 9) if v < 1000 else float(int(v / 100) * 100 + 90)


def seed_history(db: Session) -> None:
    """Правдоподобная история за 2 недели: цены «до» рассчитываются от текущих цен каталога, поэтому откат любого
    запуска возвращает реалистичные значения."""
    if os.getenv("SEED_HISTORY", "1") in ("0", "false", "no"):
        return
    store = db.scalar(select(Store).where(Store.type == "demo"))
    if not store:
        return
    profiles = {i + 1: p for i, p in enumerate(db.scalars(select(Profile).where(Profile.store_id == store.id).order_by(Profile.id)).all())}
    products = db.scalars(select(MockProduct).where(MockProduct.type != "variable")).all()
    rnd = random.Random(35)
    now = utcnow()
    today_msk = (now + timedelta(hours=3)).replace(hour=0, minute=0, second=0, microsecond=0)
    for prof_no, days, hour, trigger, n_changed, outcome in sorted(HISTORY_PLAN, key=lambda x: (-x[1], x[2])):
        prof = profiles.get(prof_no)
        if not prof:
            continue
        created = today_msk - timedelta(days=days) + timedelta(hours=hour - 3, minutes=rnd.randint(0, 40))
        n_changed = n_changed or rnd.randint(60, 320)
        pool = products if prof_no in (1, 4) else [p for p in products if p.type == "simple"]
        chosen = rnd.sample(pool, min(n_changed, len(pool)))
        items: list[RunItem] = []
        row = 6
        for p in chosen:
            cur, stock = float(p.regular_price or 0), p.stock_quantity
            delta = max(-0.18, min(0.25, rnd.gauss(0.035, 0.06)))
            old = _pretty(cur / (1 + delta)) if rnd.random() < 0.8 else cur
            old_stock = stock if rnd.random() < 0.15 else max(0, (stock or 0) + rnd.randint(-12, 15))
            if old == cur and old_stock == stock:
                old_stock = (stock or 0) + 3
            row += rnd.randint(1, 2)
            items.append(RunItem(row_no=row, sku=p.sku, name=p.name, site_name=p.name, external_id=str(p.id),
                                 parent_id=str(p.parent_id) if p.parent_id else None, old_price=old, new_price=cur,
                                 old_stock=old_stock, new_stock=stock, status="changed", match_type="sku", match_score=100,
                                 selected=True, applied=outcome != "preview"))
        limit = (prof.rules or {}).get("max_change_percent", 50)
        for p in rnd.sample(pool, rnd.randint(0, 3)):  # опечатки поставщика: не применялись
            cur = float(p.regular_price or 0)
            new = round(cur * rnd.choice([10, 0.1, 3.2]))
            items.append(RunItem(row_no=row + 1, sku=p.sku, name=p.name, site_name=p.name, external_id=str(p.id), old_price=cur,
                                 new_price=new, old_stock=p.stock_quantity, new_stock=p.stock_quantity, status="warning",
                                 match_type="sku", match_score=100,
                                 message=f"Цена меняется на {(new - cur) / cur * 100:+.0f}% (порог {limit:.0f}%). Возможна опечатка в прайсе"))
        n_new = rnd.randint(0, 12) if prof_no in (1, 4) else 0
        for i in range(n_new):
            items.append(RunItem(row_no=row + 2 + i, sku=f"NEW-{rnd.randint(70100, 79999)}", name=f"Аккумулятор {rnd.choice(['Bosch', 'Makita', 'Metabo', 'Зубр'])} 18V {rnd.randint(2, 6)}.0 Ач",
                                 new_price=_pretty(rnd.uniform(2500, 9000)), new_stock=rnd.randint(1, 20), status="new", message="Нет на сайте"))
        stats = compute_stats(items, len(items) + rnd.randint(60, 180))
        rate = {"USD": {"rate": round(rnd.uniform(80.9, 83.6), 4), "source": "ЦБ РФ", "date": (created + timedelta(hours=3)).strftime("%Y-%m-%d")}} if prof_no == 2 else {}
        applied_n = sum(1 for it in items if it.applied)
        run = Run(store_id=store.id, profile_id=prof.id, trigger=trigger, mapping=prof.mapping, rules=prof.rules, rate_info=rate,
                  source_name=FILES[prof_no].format(d=(created + timedelta(hours=3)).strftime("%d.%m.%Y")),
                  created_at=created, analyzed_at=created + timedelta(seconds=2), duration_ms=rnd.randint(600, 2400),
                  progress=applied_n, total_to_apply=applied_n, status=outcome)
        if outcome != "preview":
            run.applied_at = created + timedelta(minutes=rnd.randint(3, 25) if trigger != "1c" else 0, seconds=8)
            errors = 0
            if outcome == "applied_with_errors":
                for it in items[:2]:
                    it.applied, it.apply_error = False, APPLY_ERRORS[items.index(it)]
                errors = 2
                run.error = "2 позиции не обновлены, подробности на вкладке с ошибками"
            if outcome == "rolled_back":
                run.rolled_back_at = run.applied_at + timedelta(minutes=14)
                run.error = None
                for it in items:
                    it.rolled_back = it.applied
            applied_n = sum(1 for it in items if it.applied)
            stats.update(applied=applied_n, apply_errors=errors, apply_ms=int(applied_n * rnd.uniform(4.2, 5.1)))
        run.stats = stats
        run.items = items
        db.add(run)
        prof.last_run_at = created
    db.commit()
