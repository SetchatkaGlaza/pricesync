"""Оркестрация запуска: анализ -> предпросмотр -> применение пакетами -> отчет -> уведомление -> откат."""
from __future__ import annotations

import logging
import time
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..connectors import get_connector
from ..connectors.base import ConnectorError, Create, Update, with_retry
from ..db import SessionLocal
from ..models import Profile, Run, RunItem, Store, StoreProduct, utcnow
from . import catalog, currency, jobs, notifier, uploads
from .differ import APPLYABLE, build_items, compute_stats, extract_rows, price_changed, stock_changed
from .pricing import merge_rules
from .reports import RUN_STATUS

log = logging.getLogger("pricesync.pipeline")
APPLY_BATCH = 100
CATALOG_TTL = timedelta(minutes=10)


def create_run(db: Session, store: Store, token: str, mapping: dict, rules: dict, source_name: str,
               profile_id: int | None = None, trigger: str = "manual") -> Run:
    run = Run(store_id=store.id, profile_id=profile_id, source_name=source_name, trigger=trigger, status="analyzing",
              mapping=mapping, rules=merge_rules(rules), source_token=token)
    db.add(run)
    db.commit()
    jobs.submit(analyze_job, run.id)
    return run


def analyze_job(run_id: int) -> None:
    t0 = time.monotonic()
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        store = db.get(Store, run.store_id)
        try:
            rules = merge_rules(run.rules)
            table, _ = uploads.load(run.source_token)
            if rules.get("refresh_catalog") or not store.last_sync_at or utcnow() - store.last_sync_at > CATALOG_TTL:
                catalog.sync_store(db, store)
            rows, skipped = extract_rows(table, run.mapping, rules)
            rate_info: dict = {}

            def rate_fn(cur: str) -> float:
                if cur not in rate_info:
                    rate, info = currency.rate_for(db, cur, rules)
                    rate_info[cur] = info
                return rate_info[cur]["rate"]

            products = db.scalars(select(StoreProduct).where(StoreProduct.store_id == store.id)).all()
            items, stats = build_items(rows, products, rules, rate_fn)
            stats["skipped_rows"] = skipped
            db.add_all([RunItem(run_id=run.id, **it) for it in items])
            run.rules = rules
            run.stats = stats
            run.rate_info = {k: v for k, v in rate_info.items() if k != "RUB"}
            run.status = "preview"
            run.analyzed_at = utcnow()
            run.duration_ms = int((time.monotonic() - t0) * 1000)
            db.commit()
        except Exception as e:
            db.rollback()
            run = db.get(Run, run_id)
            run.status, run.error = "failed", str(e)
            db.commit()
            log.exception("Анализ запуска %s завершился ошибкой", run_id)
            return
        profile = db.get(Profile, run.profile_id) if run.profile_id else None
        if run.trigger in ("schedule", "1c") and profile and profile.auto_apply:
            apply_job(run.id)
        elif run.trigger in ("schedule", "1c"):
            notifier.notify(db, f"🔎 <b>PriceSync</b>: прайс «{run.source_name}» проанализирован, к изменению {stats.get('selected', 0)} поз. "
                                f"Ожидает подтверждения (запуск №{run.id}).")


def _item_update(it: RunItem, revert: bool = False) -> Update:
    price = stock = None
    if price_changed(it):
        price = it.old_price if revert else it.new_price
    if stock_changed(it):
        stock = it.old_stock if revert else it.new_stock
    return Update(key=it.id, external_id=it.external_id, parent_id=it.parent_id, price=price, stock=stock)


def apply_job(run_id: int) -> None:
    t0 = time.monotonic()
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        store = db.get(Store, run.store_id)
        items = db.scalars(select(RunItem).where(RunItem.run_id == run.id, RunItem.selected.is_(True),
                                                 RunItem.applied.is_(False), RunItem.status.in_(APPLYABLE))).all()
        updates = [it for it in items if it.external_id and (price_changed(it) or stock_changed(it))]
        creates = [it for it in items if not it.external_id and it.status == "new" and it.sku]
        run.status, run.progress, run.total_to_apply, run.error = "applying", 0, len(updates) + len(creates), None
        db.commit()
        errors = 0
        try:
            conn = get_connector(store)
            try:
                for i in range(0, len(updates), APPLY_BATCH):
                    chunk = updates[i:i + APPLY_BATCH]
                    res = with_retry(conn.update, [_item_update(it) for it in chunk])
                    for it in chunk:
                        r = res.get(it.id)
                        if r and r.ok:
                            it.applied, it.apply_error = True, None
                        else:
                            errors += 1
                            it.apply_error = (r.message if r else None) or "Неизвестная ошибка"
                    run.progress += len(chunk)
                    db.commit()
                if creates:
                    if not conn.supports_create:
                        for it in creates:
                            it.apply_error = "Создание товаров не поддерживается для этого магазина"
                        errors += len(creates)
                    else:
                        for i in range(0, len(creates), APPLY_BATCH):
                            chunk = creates[i:i + APPLY_BATCH]
                            res = with_retry(conn.create, [Create(it.id, it.sku, it.name, it.new_price, it.new_stock) for it in chunk])
                            for it in chunk:
                                r = res.get(it.id)
                                if r and r.ok:
                                    it.applied, it.external_id = True, r.external_id
                                else:
                                    errors += 1
                                    it.apply_error = (r.message if r else None) or "Ошибка создания"
                            run.progress += len(chunk)
                            db.commit()
            finally:
                conn.close()
        except ConnectorError as e:
            run.error = str(e)
            errors += 1
            log.warning("Применение запуска %s прервано: %s", run_id, e)
        _refresh_cache(db, store.id, [it for it in items if it.applied])
        applied = sum(1 for it in items if it.applied)
        run.status = "applied" if errors == 0 else ("applied_with_errors" if applied else "failed")
        run.applied_at = utcnow()
        run.stats = {**(run.stats or {}), "applied": applied, "apply_errors": errors,
                     "apply_ms": int((time.monotonic() - t0) * 1000)}
        db.commit()
        st = run.stats
        notifier.notify(db, f"✅ <b>PriceSync</b>: {store.name}\nИсточник: {run.source_name}\n"
                            f"Применено: {applied}, ошибок: {errors}\n↑ цена: {st.get('price_up', 0)}, ↓ цена: {st.get('price_down', 0)}, "
                            f"остатки: {st.get('stock_changed', 0)}\nСтатус: {RUN_STATUS.get(run.status)}")


def _refresh_cache(db: Session, store_id: int, items: list[RunItem], revert: bool = False) -> None:
    for it in items:
        if not it.external_id:
            continue
        values = {}
        if price_changed(it):
            values["price"] = it.old_price if revert else it.new_price
        if stock_changed(it):
            values["stock"] = it.old_stock if revert else it.new_stock
        if values:
            db.execute(update(StoreProduct).where(StoreProduct.store_id == store_id,
                                                  StoreProduct.external_id == it.external_id).values(**values))
    db.commit()


def rollback_job(run_id: int) -> None:
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        store = db.get(Store, run.store_id)
        items = db.scalars(select(RunItem).where(RunItem.run_id == run.id, RunItem.applied.is_(True),
                                                 RunItem.rolled_back.is_(False))).all()
        run.status, run.progress, run.total_to_apply = "rolling_back", 0, len(items)
        db.commit()
        conn = get_connector(store)
        errors = 0
        try:
            updates = [it for it in items if it.status != "new"]
            created = [it for it in items if it.status == "new" and it.external_id]
            for i in range(0, len(updates), APPLY_BATCH):
                chunk = updates[i:i + APPLY_BATCH]
                res = with_retry(conn.update, [_item_update(it, revert=True) for it in chunk])
                for it in chunk:
                    r = res.get(it.id)
                    if r and r.ok:
                        it.rolled_back = True
                    else:
                        errors += 1
                run.progress += len(chunk)
                db.commit()
            if created:
                with_retry(conn.delete, [it.external_id for it in created])
                for it in created:
                    it.rolled_back = True
                run.progress += len(created)
            _refresh_cache(db, store.id, [it for it in updates if it.rolled_back], revert=True)
            run.status = "rolled_back"
            run.rolled_back_at = utcnow()
            run.stats = {**(run.stats or {}), "rollback_errors": errors}
        except ConnectorError as e:
            run.status, run.error = "applied_with_errors", f"Откат прерван: {e}"
        finally:
            conn.close()
        db.commit()
        notifier.notify(db, f"↩️ <b>PriceSync</b>: запуск №{run.id} откачен ({len(items)} поз., ошибок: {errors})")


def refresh_stats(db: Session, run: Run) -> None:
    items = db.scalars(select(RunItem).where(RunItem.run_id == run.id)).all()
    keep = {k: v for k, v in (run.stats or {}).items() if k in ("skipped_rows", "applied", "apply_errors", "apply_ms")}
    run.stats = {**compute_stats(items, (run.stats or {}).get("total_rows", 0)), **keep}
    db.commit()
