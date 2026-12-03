"""Правила формирования цены: валюта -> наценка -> минимальная маржа -> минимальная цена -> округление."""
from __future__ import annotations

import math

DEFAULT_RULES: dict = {
    "update_price": True,
    "update_stock": True,
    "price_source": "price",          # price (РРЦ из прайса) | purchase (закупка + наценка)
    "markup_percent": 0.0,
    "markup_fixed": 0.0,
    "currency": "RUB",                # валюта прайса, если нет колонки «Валюта»
    "rate_mode": "cbr",               # cbr | manual
    "manual_rate": None,
    "currency_buffer_percent": 0.0,   # запас на скачки курса
    "round_mode": "none",             # none | 1 | 10 | 50 | 100 | end9 | end90 | end99
    "min_price": 0.0,
    "min_margin_percent": 0.0,
    "max_change_percent": 50.0,       # защита от опечаток в прайсе, 0 = выключено
    "stock_text_available": 10,       # сколько ставить для «много», «есть»
    "missing_action": "ignore",       # ignore | zero_stock - что делать с товарами, которых нет в прайсе
    "create_new": False,              # создавать новые товары (черновики) для артикулов, которых нет на сайте
    "fuzzy_enabled": True,
    "fuzzy_threshold": 88,
    "refresh_catalog": True,
    "notify": True,
}

ROUND_MODES = {
    "none": "Без округления (до копеек)",
    "1": "До рубля",
    "10": "До 10 ₽",
    "50": "До 50 ₽",
    "100": "До 100 ₽",
    "end9": "Красивая цена …9 (1 249)",
    "end90": "Красивая цена …90 (1 290)",
    "end99": "Красивая цена …99 (1 299)",
}


def merge_rules(rules: dict | None) -> dict:
    out = dict(DEFAULT_RULES)
    for k, v in (rules or {}).items():
        if k in DEFAULT_RULES and v is not None:
            out[k] = v
    return out


def round_price(value: float, mode: str) -> float:
    if mode in (None, "", "none"):
        return round(value + 1e-9, 2)
    if mode in ("1", "10", "50", "100"):
        step = int(mode)
        return float(math.ceil(round(value, 4) / step) * step)
    if mode == "end9":
        return float(math.ceil((round(value, 4) + 1) / 10) * 10 - 1)
    if mode == "end90":
        return float(math.ceil((round(value, 4) + 10) / 100) * 100 - 10)
    if mode == "end99":
        return float(math.ceil((round(value, 4) + 1) / 100) * 100 - 1)
    raise ValueError(f"Неизвестный режим округления: {mode}")


def calc_price(price: float | None, purchase: float | None, rate: float, rules: dict) -> tuple[float | None, str | None]:
    """Возвращает (новая цена в рублях, причина ошибки)."""
    if rules["price_source"] == "purchase":
        base = purchase if purchase is not None else None
        if base is None:
            return None, "Нет цены закупки"
    else:
        base = price if price is not None else purchase
        if base is None:
            return None, "Нет цены"
    buffer = 1 + float(rules.get("currency_buffer_percent") or 0) / 100 if rate != 1.0 else 1.0
    rub = base * rate * buffer
    value = rub * (1 + float(rules.get("markup_percent") or 0) / 100) + float(rules.get("markup_fixed") or 0)
    if purchase is not None and float(rules.get("min_margin_percent") or 0) > 0:
        floor = purchase * rate * buffer * (1 + float(rules["min_margin_percent"]) / 100)
        value = max(value, floor)
    value = max(value, float(rules.get("min_price") or 0))
    if value <= 0:
        return None, "Цена получилась нулевой"
    return round_price(value, rules.get("round_mode", "none")), None
