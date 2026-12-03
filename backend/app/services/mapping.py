"""Сопоставление колонок прайса с полями магазина. Шаблоны хранят названия колонок, а не индексы,
поэтому переживают перестановку колонок у поставщика."""
from __future__ import annotations

from .normalizer import clean_text

FIELDS = ("sku", "name", "price", "purchase_price", "quantity", "currency")

FIELD_LABELS = {
    "sku": "Артикул (SKU)",
    "name": "Наименование",
    "price": "Цена продажи / РРЦ",
    "purchase_price": "Цена закупки",
    "quantity": "Остаток",
    "currency": "Валюта",
}

# порядок важен: закупочная цена проверяется раньше розничной
_SYNONYMS: list[tuple[str, tuple[str, ...]]] = [
    ("purchase_price", ("закуп", "входн", "опт", "дилер", "себесто", "cost", "purchase", "wholesale")),
    ("currency", ("валюта", "currency")),
    ("sku", ("артикул", "арт.", "sku", "код товара", "vendor code", "article", "код", "модель", "model", "part")),
    ("name", ("наименование", "название", "номенклатура", "товар", "name", "product", "описание")),
    ("price", ("ррц", "розн", "цена", "price", "стоимость", "мрц")),
    ("quantity", ("остат", "налич", "кол-во", "количество", "qty", "stock", "склад")),
]


def suggest_mapping(headers: list[str]) -> dict[str, str | None]:
    result: dict[str, str | None] = {f: None for f in FIELDS}
    used: set[int] = set()
    for field, words in _SYNONYMS:
        best_idx, best_score = None, 0
        for idx, h in enumerate(headers):
            if idx in used:
                continue
            hl = clean_text(h).lower()
            if not hl or hl.startswith("колонка "):
                continue
            score = 0
            for rank, w in enumerate(words):
                if hl == w:
                    score = max(score, 100 - rank)
                elif w in hl:
                    score = max(score, 60 - rank)
            if field == "price" and any(x in hl for x in ("закуп", "опт", "входн", "usd", "cost")) and "ррц" not in hl:
                score = 0
            if score > best_score:
                best_idx, best_score = idx, score
        if best_idx is not None:
            result[field] = headers[best_idx]
            used.add(best_idx)
    # если розничной цены нет, а закупочная есть, но с валютой в названии - ок; если вообще есть
    # только одна «цена» вида «Цена, USD», считаем ее ценой источника
    if result["price"] is None and result["purchase_price"] is None:
        for idx, h in enumerate(headers):
            if idx not in used and "цен" in h.lower():
                result["price"] = h
                break
    return result


def resolve(mapping: dict, headers: list[str]) -> dict[str, int | None]:
    """Название колонки -> индекс (без учета регистра). Допускается и прямой индекс (int)."""
    lower = [clean_text(h).lower() for h in headers]
    out: dict[str, int | None] = {}
    for f in FIELDS:
        v = mapping.get(f)
        if v is None or v == "":
            out[f] = None
        elif isinstance(v, int):
            out[f] = v if v < len(headers) else None
        else:
            key = clean_text(v).lower()
            out[f] = lower.index(key) if key in lower else None
    return out
