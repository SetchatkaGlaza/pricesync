"""Коннектор OpenCart 2.x / 3.x / 4.x через прямое подключение к БД (MySQL).
У OpenCart нет штатного REST API для товаров, поэтому работаем с таблицами oc_product / oc_product_description."""
from __future__ import annotations

import re
from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from .base import BaseConnector, ConnectorError, RemoteProduct, Result, Update


class OpenCartConnector(BaseConnector):
    def __init__(self, db_url: str, table_prefix: str = "oc_", language_id: int = 1, match_field: str = "sku"):
        if not db_url:
            raise ConnectorError("Не указана строка подключения к БД OpenCart")
        if not re.fullmatch(r"[A-Za-z0-9_]*", table_prefix or ""):
            raise ConnectorError("Префикс таблиц может содержать только латиницу, цифры и _")
        if match_field not in ("sku", "model"):
            raise ConnectorError("Поле сопоставления: sku или model")
        self.p = table_prefix
        self.lang = int(language_id)
        self.match_field = match_field
        try:
            self.engine = create_engine(db_url, pool_pre_ping=True)
        except Exception as e:
            raise ConnectorError(f"Неверная строка подключения: {e}") from e

    def test(self) -> dict:
        try:
            with self.engine.connect() as c:
                n = c.execute(text(f"SELECT COUNT(*) FROM {self.p}product")).scalar()
            return {"ok": True, "products_total": int(n or 0)}
        except SQLAlchemyError as e:
            raise ConnectorError(f"Не удалось подключиться к БД OpenCart: {e.__class__.__name__}: {str(e)[:200]}") from e

    def fetch_products(self) -> Iterator[RemoteProduct]:
        q = text(
            f"SELECT p.product_id, p.model, p.sku, p.price, p.quantity, p.status, pd.name "
            f"FROM {self.p}product p LEFT JOIN {self.p}product_description pd "
            f"ON pd.product_id = p.product_id AND pd.language_id = :lang ORDER BY p.product_id"
        )
        try:
            with self.engine.connect() as c:
                for row in c.execute(q, {"lang": self.lang}):
                    m = row._mapping
                    yield RemoteProduct(
                        external_id=str(m["product_id"]), parent_id=None, kind="simple",
                        sku=str(m[self.match_field] or ""), name=m["name"] or m["model"] or "",
                        price=float(m["price"]) if m["price"] is not None else None,
                        stock=int(m["quantity"]) if m["quantity"] is not None else None,
                        status="publish" if m["status"] else "disabled",
                    )
        except SQLAlchemyError as e:
            raise ConnectorError(f"Ошибка чтения каталога OpenCart: {str(e)[:200]}") from e

    def update(self, updates: list[Update]) -> dict[int, Result]:
        results: dict[int, Result] = {}
        try:
            with self.engine.begin() as c:  # одна транзакция на пакет
                for u in updates:
                    sets, params = [], {"id": int(u.external_id)}
                    if u.price is not None:
                        sets.append("price = :price")
                        params["price"] = round(u.price, 4)
                    if u.stock is not None:
                        sets.append("quantity = :qty")
                        params["qty"] = int(u.stock)
                    if not sets:
                        results[u.key] = Result(True)
                        continue
                    sets.append("date_modified = CURRENT_TIMESTAMP")
                    res = c.execute(text(f"UPDATE {self.p}product SET {', '.join(sets)} WHERE product_id = :id"), params)
                    results[u.key] = Result(res.rowcount > 0, None if res.rowcount else "Товар не найден в БД")
        except SQLAlchemyError as e:
            raise ConnectorError(f"Ошибка записи в БД OpenCart: {str(e)[:200]}") from e
        return results

    def close(self) -> None:
        self.engine.dispose()
