"""Синхронизация локального кэша каталога магазина."""
from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..connectors import get_connector
from ..connectors.base import with_retry
from ..models import Store, StoreProduct, utcnow
from .normalizer import norm_sku


def sync_store(db: Session, store: Store) -> int:
    conn = get_connector(store)
    try:
        products = with_retry(lambda: list(conn.fetch_products()))
    except Exception as e:
        store.last_error = str(e)
        db.commit()
        raise
    finally:
        conn.close()
    db.execute(delete(StoreProduct).where(StoreProduct.store_id == store.id))
    db.add_all([
        StoreProduct(store_id=store.id, external_id=p.external_id, parent_id=p.parent_id, kind=p.kind,
                     sku=p.sku or None, sku_norm=norm_sku(p.sku) or None, name=p.name or "",
                     price=p.price, stock=p.stock, status=p.status)
        for p in products
    ])
    store.products_count = sum(1 for p in products if p.kind != "variable")
    store.last_sync_at = utcnow()
    store.last_error = None
    db.commit()
    return store.products_count


def warmup_demo_catalogs(delay: float = 0.0) -> None:
    """Загрузка каталога встроенного магазина в локальный кэш (после старта сервера или сброса стенда).
    Эмулятор магазина работает в этом же процессе, поэтому ждем, пока uvicorn начнет принимать запросы."""
    import logging
    import time

    from ..db import SessionLocal

    time.sleep(delay)
    log = logging.getLogger("pricesync")
    with SessionLocal() as db:
        for store in db.scalars(select(Store).where(Store.type == "demo", Store.last_sync_at.is_(None))).all():
            try:
                log.info("Каталог «%s» загружен: %s позиций", store.name, sync_store(db, store))
            except Exception as e:  # pragma: no cover
                log.warning("Не удалось загрузить каталог встроенного магазина: %s", e)
