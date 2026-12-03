"""Курсы валют ЦБ РФ (cbr-xml-daily.ru), кэш на 6 часов, запасные значения при недоступности сети."""
from __future__ import annotations

import time

import httpx
from sqlalchemy.orm import Session

from . import settings_store

CBR_URL = "https://www.cbr-xml-daily.ru/daily_json.js"
FALLBACK = {"USD": 92.0, "EUR": 99.0, "CNY": 12.7, "KZT": 0.18, "BYN": 28.0}
TTL = 6 * 3600


def get_rates(db: Session, force: bool = False) -> dict:
    cached = settings_store.get(db, "cbr_rates")
    if cached and not force and time.time() - cached.get("fetched_ts", 0) < TTL:
        return cached
    try:
        r = httpx.get(CBR_URL, timeout=8)
        r.raise_for_status()
        data = r.json()
        rates = {code: round(v["Value"] / v["Nominal"], 4) for code, v in data["Valute"].items()}
        result = {"rates": rates, "date": data.get("Date", "")[:10], "source": "ЦБ РФ", "fetched_ts": time.time()}
        settings_store.set_(db, "cbr_rates", result)
        return result
    except Exception:  # сеть недоступна - используем кэш или запасные значения
        if cached:
            return {**cached, "source": cached.get("source", "ЦБ РФ") + " (кэш)"}
        return {"rates": FALLBACK, "date": "", "source": "резервные значения (нет связи с ЦБ)", "fetched_ts": 0}


def rate_for(db: Session, currency: str, rules: dict) -> tuple[float, dict]:
    cur = (currency or "RUB").upper()
    if cur in ("RUB", "RUR", "РУБ"):
        return 1.0, {"currency": "RUB", "rate": 1.0, "source": "-"}
    if rules.get("rate_mode") == "manual" and rules.get("manual_rate"):
        rate = float(rules["manual_rate"])
        return rate, {"currency": cur, "rate": rate, "source": "задан вручную"}
    info = get_rates(db)
    rate = info["rates"].get(cur)
    if rate is None:
        raise ValueError(f"Нет курса для валюты {cur}")
    return float(rate), {"currency": cur, "rate": rate, "source": info["source"], "date": info.get("date")}
