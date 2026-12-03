"""Встроенный эмулятор WooCommerce REST API v3 (подмножество): позволяет полностью проверить продукт
без установки WordPress. Формат запросов и ответов совпадает с настоящим WooCommerce."""
from __future__ import annotations

import base64
import math
import random
import time

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import MockProduct, utcnow

router = APIRouter(prefix="/mock/woo/wp-json/wc/v3", tags=["Эмулятор WooCommerce"])

DEMO_CK = "ck_demo_7f3a9c2e"
DEMO_CS = "cs_demo_51b8d0aa"


def check_auth(request: Request) -> None:
    ck = request.query_params.get("consumer_key") or request.query_params.get("oauth_consumer_key")
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("basic "):
        try:
            ck = base64.b64decode(auth[6:]).decode().split(":", 1)[0]
        except Exception:
            ck = None
    if ck != DEMO_CK:
        raise HTTPException(401, detail={"code": "woocommerce_rest_cannot_view", "message": "Неверный consumer_key"})


def _maybe_fail() -> None:
    if settings.mock_fail_rate and random.random() < settings.mock_fail_rate:
        raise HTTPException(503, "Временная ошибка эмулятора (MOCK_FAIL_RATE)")


def _price(v: str) -> str:
    return v or ""


def to_json(p: MockProduct, fields: set[str] | None = None) -> dict:
    data = {
        "id": p.id, "name": p.name, "sku": p.sku, "type": p.type, "status": p.status,
        "parent_id": p.parent_id, "regular_price": _price(p.regular_price), "sale_price": _price(p.sale_price),
        "price": _price(p.sale_price or p.regular_price), "manage_stock": p.manage_stock,
        "stock_quantity": p.stock_quantity, "stock_status": "instock" if (p.stock_quantity or 0) > 0 else "outofstock",
        "categories": [{"name": p.category}] if p.category else [],
        "attributes": [{"name": "Размер", "option": p.attribute}] if p.attribute else [],
        "date_modified": p.date_modified.isoformat(timespec="seconds"),
    }
    if fields:
        data = {k: v for k, v in data.items() if k in fields}
    return data


def _list(db: Session, request: Request, response: Response, base_filter) -> list[dict]:
    q = request.query_params
    per_page = max(1, min(int(q.get("per_page", 10)), 100))
    page = max(1, int(q.get("page", 1)))
    stmt = select(MockProduct).where(*base_filter)
    if q.get("sku"):
        stmt = stmt.where(MockProduct.sku == q["sku"])
    if q.get("search"):
        stmt = stmt.where(or_(MockProduct.name.ilike(f"%{q['search']}%"), MockProduct.sku.ilike(f"%{q['search']}%")))
    status = q.get("status", "publish")
    if status != "any":
        stmt = stmt.where(MockProduct.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(MockProduct.id).offset((page - 1) * per_page).limit(per_page)).all()
    response.headers["X-WP-Total"] = str(total)
    response.headers["X-WP-TotalPages"] = str(max(1, math.ceil(total / per_page)))
    fields = set(q["_fields"].split(",")) if q.get("_fields") else None
    return [to_json(p, fields) for p in rows]


@router.get("/products", dependencies=[Depends(check_auth)])
def list_products(request: Request, response: Response, db: Session = Depends(get_db)):
    _maybe_fail()
    return _list(db, request, response, [MockProduct.parent_id == 0])


@router.get("/products/{pid}/variations", dependencies=[Depends(check_auth)])
def list_variations(pid: int, request: Request, response: Response, db: Session = Depends(get_db)):
    return _list(db, request, response, [MockProduct.parent_id == pid, MockProduct.type == "variation"])


@router.get("/products/{pid}", dependencies=[Depends(check_auth)])
def get_product(pid: int, db: Session = Depends(get_db)):
    p = db.get(MockProduct, pid)
    if not p or p.type == "variation":
        raise HTTPException(404, {"code": "woocommerce_rest_product_invalid_id", "message": "Неверный ID."})
    return to_json(p)


def _apply_update(p: MockProduct, body: dict) -> dict | None:
    if "regular_price" in body:
        try:
            val = float(body["regular_price"])
            if val < 0:
                raise ValueError
        except (TypeError, ValueError):
            return {"code": "woocommerce_rest_invalid_price", "message": "Некорректная цена"}
        p.regular_price = str(body["regular_price"])
    if "stock_quantity" in body:
        p.stock_quantity = int(body["stock_quantity"])
        p.manage_stock = True
    if "status" in body:
        p.status = body["status"]
    p.date_modified = utcnow()
    return None


def _batch(db: Session, body: dict, parent: int | None) -> dict:
    time.sleep(settings.mock_latency_ms / 1000)
    _maybe_fail()
    out: dict = {}
    if "update" in body:
        res = []
        for u in body["update"][:100]:
            p = db.get(MockProduct, int(u.get("id", 0)))
            if p is None or (parent is not None and p.parent_id != parent):
                res.append({"id": u.get("id", 0), "error": {"code": "woocommerce_rest_product_invalid_id", "message": "Неверный ID.", "data": {"status": 400}}})
                continue
            err = _apply_update(p, u)
            res.append({"id": p.id, "error": {**err, "data": {"status": 400}}} if err else to_json(p))
        out["update"] = res
    if "create" in body:
        res = []
        for c in body["create"][:100]:
            sku = c.get("sku", "")
            if sku and db.scalar(select(MockProduct.id).where(MockProduct.sku == sku)):
                res.append({"id": 0, "error": {"code": "product_invalid_sku", "message": "Недопустимый или дублированный артикул.", "data": {"status": 400}}})
                continue
            p = MockProduct(name=c.get("name", ""), sku=sku, type="simple", status=c.get("status", "draft"),
                            regular_price=str(c.get("regular_price", "")), manage_stock=bool(c.get("manage_stock")),
                            stock_quantity=c.get("stock_quantity"), category="Новые товары", parent_id=parent or 0)
            db.add(p)
            db.flush()
            res.append(to_json(p))
        out["create"] = res
    if "delete" in body:
        res = []
        for pid in body["delete"][:100]:
            p = db.get(MockProduct, int(pid))
            if p:
                res.append(to_json(p))
                db.delete(p)
        out["delete"] = res
    db.commit()
    return out


@router.post("/products/batch", dependencies=[Depends(check_auth)])
def batch_products(body: dict = Body(...), db: Session = Depends(get_db)):
    return _batch(db, body, None)


@router.post("/products/{pid}/variations/batch", dependencies=[Depends(check_auth)])
def batch_variations(pid: int, body: dict = Body(...), db: Session = Depends(get_db)):
    return _batch(db, body, pid)
