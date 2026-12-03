"""Сердце продукта: сопоставление строк прайса с каталогом и расчет изменений (diff)."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from rapidfuzz import fuzz, process, utils

from ..models import StoreProduct
from .mapping import resolve
from .normalizer import clean_text, norm_sku, parse_price, parse_qty
from .pricing import calc_price
from .tables import Table

APPLYABLE = ("changed", "warning", "suggested", "new", "missing")

STATUS_LABELS = {
    "changed": "Будет изменено",
    "unchanged": "Без изменений",
    "warning": "Резкое изменение цены",
    "suggested": "Похожий товар (по названию)",
    "new": "Нет на сайте",
    "missing": "Нет в прайсе",
    "invalid": "Ошибка в строке",
}


@dataclass
class SrcRow:
    row_no: int
    sku_raw: str
    sku: str
    name: str
    price: float | None
    purchase: float | None
    qty: int | None
    currency: str | None
    raw_price: str


def extract_rows(table: Table, mapping: dict, rules: dict) -> tuple[list[SrcRow], int]:
    idx = resolve(mapping, table.headers)
    if idx["sku"] is None and idx["name"] is None:
        raise ValueError("Не выбрана колонка с артикулом или наименованием")
    if rules["update_price"]:
        need = "purchase_price" if rules["price_source"] == "purchase" else "price"
        if idx[need] is None and idx["price"] is None and idx["purchase_price"] is None:
            raise ValueError("Не выбрана колонка с ценой")
    if rules["update_stock"] and idx["quantity"] is None:
        rules["update_stock"] = False  # нет колонки остатков - обновляем только цены

    def get(row: list, field: str):
        i = idx[field]
        return row[i] if i is not None and i < len(row) else None

    out, skipped = [], 0
    for row_no, row in table.data_rows:
        filled = [c for c in row if clean_text(c)]
        if len(filled) <= 1:  # пустая строка или заголовок раздела («ПЕРФОРАТОРЫ»)
            skipped += 1
            continue
        sku_raw = clean_text(get(row, "sku"))
        out.append(SrcRow(
            row_no=row_no, sku_raw=sku_raw, sku=norm_sku(sku_raw), name=clean_text(get(row, "name")),
            price=parse_price(get(row, "price")), purchase=parse_price(get(row, "purchase_price")),
            qty=parse_qty(get(row, "quantity"), int(rules.get("stock_text_available") or 10)),
            currency=(clean_text(get(row, "currency")).upper() or None), raw_price=clean_text(get(row, "price")),
        ))
    return out, skipped


def build_items(rows: list[SrcRow], products: list[StoreProduct], rules: dict,
                rate_fn: Callable[[str], float]) -> tuple[list[dict], dict]:
    index: dict[str, StoreProduct] = {}
    for p in products:
        if p.kind != "variable" and p.sku_norm and p.sku_norm not in index:
            index[p.sku_norm] = p
    matched: set[int] = set()
    seen: dict[str, int] = {}
    items: list[dict] = []
    unmatched: list[tuple[SrcRow, dict]] = []
    max_change = float(rules.get("max_change_percent") or 0)

    for r in rows:
        base = {"row_no": r.row_no, "sku": r.sku_raw or None, "name": r.name, "source_price": None,
                "source_currency": None, "selected": False}
        if not r.sku and not r.name:
            items.append({**base, "status": "invalid", "message": "Нет ни артикула, ни наименования"})
            continue
        if r.sku and r.sku in seen:
            items.append({**base, "status": "invalid", "message": f"Дубль артикула в прайсе (первое вхождение: строка {seen[r.sku]})"})
            continue
        if r.sku:
            seen[r.sku] = r.row_no

        new_price = None
        if rules["update_price"]:
            cur = (r.currency or rules.get("currency") or "RUB").upper()
            try:
                rate = rate_fn(cur)
            except ValueError as e:
                items.append({**base, "status": "invalid", "message": str(e)})
                continue
            src = r.purchase if rules["price_source"] == "purchase" else (r.price if r.price is not None else r.purchase)
            base["source_price"], base["source_currency"] = src, cur
            new_price, err = calc_price(r.price, r.purchase, rate, rules)
            if err:
                msg = f"{err}" + (f": «{r.raw_price}»" if r.raw_price and r.price is None else "")
                items.append({**base, "status": "invalid", "message": msg})
                continue
        new_stock = r.qty if rules["update_stock"] else None
        base["new_price"], base["new_stock"] = new_price, new_stock

        p = index.get(r.sku) if r.sku else None
        if p is None or p.id in matched:
            unmatched.append((r, base))
            continue
        matched.add(p.id)
        items.append(_compare(base, p, rules, max_change, "sku", None))

    # нечеткое сопоставление по названию для строк без совпадения по артикулу
    pool = {p.id: p for p in products if p.kind != "variable" and p.id not in matched}
    for r, base in unmatched:
        hit = None
        if rules.get("fuzzy_enabled") and r.name and pool:
            hit = process.extractOne(r.name, {pid: p.name for pid, p in pool.items()}, scorer=fuzz.token_sort_ratio,
                                     processor=utils.default_process, score_cutoff=float(rules.get("fuzzy_threshold") or 88))
        if hit:
            _, score, pid = hit
            p = pool.pop(pid)
            matched.add(p.id)
            item = _compare(base, p, rules, max_change, "fuzzy", round(score, 1))
            item["status"] = "suggested"
            item["selected"] = False
            item["message"] = f"Найден по названию ({round(score)}%): «{p.name}». Проверьте и отметьте для применения"
            items.append(item)
        else:
            can_create = bool(rules.get("create_new")) and bool(r.sku) and base.get("new_price") is not None
            items.append({**base, "status": "new", "selected": can_create,
                          "message": "Нет на сайте" + (": будет создан черновик товара" if can_create else "")})

    # товары сайта, которых нет в прайсе
    zero = rules.get("missing_action") == "zero_stock"
    for p in products:
        if p.kind == "variable" or p.id in matched:
            continue
        sel = zero and (p.stock or 0) > 0
        items.append({"row_no": None, "sku": p.sku, "name": p.name, "site_name": p.name, "external_id": p.external_id,
                      "parent_id": p.parent_id, "old_price": p.price, "new_price": None, "old_stock": p.stock,
                      "new_stock": 0 if sel else None, "status": "missing", "selected": sel,
                      "message": "Нет в прайсе: остаток будет обнулен" if sel else "Нет в прайсе"})

    return items, compute_stats(items, len(rows))


def _compare(base: dict, p: StoreProduct, rules: dict, max_change: float, match_type: str, score) -> dict:
    item = {**base, "site_name": p.name, "external_id": p.external_id, "parent_id": p.parent_id,
            "old_price": p.price, "old_stock": p.stock, "match_type": match_type, "match_score": score}
    new_price, new_stock = base.get("new_price"), base.get("new_stock")
    price_changed = rules["update_price"] and new_price is not None and (p.price is None or abs(new_price - p.price) > 0.004)
    stock_changed = rules["update_stock"] and new_stock is not None and new_stock != p.stock
    if not price_changed:
        item["new_price"] = p.price if rules["update_price"] else None
    if not stock_changed:
        item["new_stock"] = p.stock if rules["update_stock"] and new_stock is not None else None
    if not price_changed and not stock_changed:
        item.update(status="unchanged", selected=False, message=None)
        return item
    item.update(status="changed", selected=True, message=None)
    if price_changed and p.price and max_change > 0:
        delta = (new_price - p.price) / p.price * 100
        if abs(delta) > max_change:
            item.update(status="warning", selected=False,
                        message=f"Цена меняется на {delta:+.0f}% (порог {max_change:.0f}%). Возможна опечатка в прайсе")
    return item


def price_changed(it) -> bool:
    g = it.get if isinstance(it, dict) else lambda k: getattr(it, k)
    return g("new_price") is not None and g("old_price") is not None and abs(g("new_price") - g("old_price")) > 0.004


def stock_changed(it) -> bool:
    g = it.get if isinstance(it, dict) else lambda k: getattr(it, k)
    return g("new_stock") is not None and g("new_stock") != g("old_stock")


def compute_stats(items: list, total_rows: int) -> dict:
    g = (lambda it, k: it.get(k)) if items and isinstance(items[0], dict) else (lambda it, k: getattr(it, k))
    st = {k: 0 for k in STATUS_LABELS}
    up = down = stock = 0
    deltas = []
    selected = 0
    for it in items:
        st[g(it, "status")] = st.get(g(it, "status"), 0) + 1
        if g(it, "selected"):
            selected += 1
        if g(it, "status") in ("changed", "warning", "suggested"):
            if price_changed(it):
                o, n = g(it, "old_price"), g(it, "new_price")
                if n > o:
                    up += 1
                else:
                    down += 1
                if o:
                    deltas.append((n - o) / o * 100)
            if stock_changed(it):
                stock += 1
    return {
        "total_rows": total_rows, **st, "price_up": up, "price_down": down, "stock_changed": stock,
        "avg_change_percent": round(sum(deltas) / len(deltas), 2) if deltas else 0, "selected": selected,
        "matched": st["changed"] + st["unchanged"] + st["warning"] + st["suggested"],
    }
