from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..connectors import STORE_TYPES, get_connector
from ..connectors.base import ConnectorError
from ..db import get_db
from ..models import Store, StoreProduct
from ..services import catalog
from .common import get_or_404, store_out

router = APIRouter(prefix="/api/stores", tags=["Магазины"])

SECRET_KEYS = ("consumer_key", "consumer_secret", "db_url")


class StoreIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    type: str
    config: dict = {}


def _validate(body: StoreIn) -> None:
    if body.type not in STORE_TYPES or body.type == "demo":
        raise HTTPException(400, "Тип магазина: woocommerce или opencart")


@router.get("")
def list_stores(db: Session = Depends(get_db)):
    return [store_out(s) for s in db.scalars(select(Store).order_by(Store.id)).all()]


@router.post("/test")
def test_unsaved(body: StoreIn):
    _validate(body)
    conn = None
    try:
        conn = get_connector(Store(name=body.name, type=body.type, config=body.config))
        return conn.test()
    except ConnectorError as e:
        raise HTTPException(400, str(e)) from e
    finally:
        if conn:
            conn.close()


@router.post("")
def create_store(body: StoreIn, db: Session = Depends(get_db)):
    _validate(body)
    s = Store(name=body.name, type=body.type, config=body.config)
    db.add(s)
    db.commit()
    return store_out(s)


@router.put("/{store_id}")
def update_store(store_id: int, body: StoreIn, db: Session = Depends(get_db)):
    s = get_or_404(db, Store, store_id, "Магазин")
    if s.type == "demo":
        s.name = body.name
    else:
        _validate(body)
        cfg = dict(s.config or {})
        for k, v in body.config.items():
            if k in SECRET_KEYS and not v:
                continue  # пустое поле секрета = оставить прежнее значение
            cfg[k] = v
        s.name, s.type, s.config = body.name, body.type, cfg
    db.commit()
    return store_out(s)


@router.delete("/{store_id}")
def delete_store(store_id: int, db: Session = Depends(get_db)):
    s = get_or_404(db, Store, store_id, "Магазин")
    db.delete(s)
    db.commit()
    return {"ok": True}


@router.post("/{store_id}/test")
def test_store(store_id: int, db: Session = Depends(get_db)):
    s = get_or_404(db, Store, store_id, "Магазин")
    conn = None
    try:
        conn = get_connector(s)
        return conn.test()
    except ConnectorError as e:
        raise HTTPException(400, str(e)) from e
    finally:
        if conn:
            conn.close()


@router.post("/{store_id}/sync")
def sync(store_id: int, db: Session = Depends(get_db)):
    s = get_or_404(db, Store, store_id, "Магазин")
    try:
        n = catalog.sync_store(db, s)
    except ConnectorError as e:
        raise HTTPException(400, str(e)) from e
    return {"ok": True, "products": n, "store": store_out(s)}


@router.get("/{store_id}/products")
def products(store_id: int, q: str = "", page: int = 1, per_page: int = 50, stock: str = "", db: Session = Depends(get_db)):
    get_or_404(db, Store, store_id, "Магазин")
    stmt = select(StoreProduct).where(StoreProduct.store_id == store_id, StoreProduct.kind != "variable")
    if q:
        stmt = stmt.where(or_(StoreProduct.name.ilike(f"%{q}%"), StoreProduct.sku.ilike(f"%{q}%")))
    if stock == "zero":
        stmt = stmt.where(or_(StoreProduct.stock == 0, StoreProduct.stock.is_(None)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    per_page = max(1, min(per_page, 200))
    rows = db.scalars(stmt.order_by(StoreProduct.id).offset((max(page, 1) - 1) * per_page).limit(per_page)).all()
    return {"total": total, "page": page, "per_page": per_page, "items": [
        {"id": p.id, "external_id": p.external_id, "parent_id": p.parent_id, "kind": p.kind, "sku": p.sku, "name": p.name,
         "price": p.price, "stock": p.stock, "status": p.status} for p in rows]}
